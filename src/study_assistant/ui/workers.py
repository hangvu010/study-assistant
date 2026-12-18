"""Hai luồng nền: một luồng nạp tài liệu, một luồng hỏi.

VÌ SAO tách hai luồng: một luồng chung khóa nút Hỏi suốt thời gian đọc PDF.
Mỗi luồng tự mở một kết nối SQLite (kết nối chỉ dùng được ở luồng tạo ra nó).

VÌ SAO vẫn an toàn với llama.cpp: hai luồng không gọi model cùng lúc. ModelManager.hold()
giữ khóa suốt một lần embed hoặc một lần sinh chữ. e5 vẫn được coi là model nhẹ.
"""
import datetime as dt
import threading

from PySide6.QtCore import QObject, Signal, Slot

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_file
from study_assistant.llm.warmup import warm_llm
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db
from study_assistant.study.brief import summarize_document
from study_assistant.study.quiz import build_cards, build_quiz
from study_assistant.tutor import store as tutor_store
from study_assistant.tutor.machine import Tutor

TUTOR_MAX_TOKENS = 700   # lời giảng dài hơn một câu quiz (tối đa 700 + 300 ký tự)


class IngestWorker(QObject):
    progress = Signal(int, str)
    ingest_done = Signal(dict)
    failed = Signal(str)

    def __init__(self, db_path=None, models: ModelManager | None = None):
        super().__init__()
        self._db_path = db_path or config.db_path()
        self._models = models or ModelManager()
        self._conn = None
        self._cancel = threading.Event()

    def request_cancel(self) -> None:
        # Event đặt được từ luồng UI. Không đụng widget và không đụng llama từ đây.
        self._cancel.set()

    def _connection(self):
        if self._conn is None:
            self._conn = db.connect(self._db_path)
        return self._conn

    @Slot(int, str)
    def ingest(self, notebook_id: int, path: str):
        self._cancel.clear()
        try:
            result = ingest_file(
                self._connection(), self._models, notebook_id, path,
                progress=self.progress.emit, cancel=self._cancel,
            )
            self.ingest_done.emit(result)
        except Exception as exc:  # noqa: BLE001 - báo mọi lỗi lên giao diện thay vì làm sập app
            self.failed.emit(f"Lỗi khi nạp tài liệu: {exc}")


class AskWorker(QObject):
    progress = Signal(int, str)
    token = Signal(str)
    answer_ready = Signal(object)
    failed = Signal(str)
    warmup_done = Signal(str)
    device_ready = Signal(str)
    brief_ready = Signal(object)
    quiz_ready = Signal(object)
    cards_ready = Signal(object)
    study_progress = Signal(str, int, int)  # (quiz|cards, đã có, cần)
    tutor_ready = Signal(object)            # snapshot() của máy trạng thái dạy học
    tutor_step = Signal(str)                # "Đang soạn câu hỏi"...

    def __init__(self, db_path=None, models: ModelManager | None = None, pipeline_factory=None,
                 tutor_complete=None):
        super().__init__()
        self._db_path = db_path or config.db_path()
        self._models = models or ModelManager()
        self._pipeline_factory = pipeline_factory or RAGPipeline
        self._conn = None
        self._cancel = threading.Event()
        self._tutor: Tutor | None = None
        self._tutor_complete = tutor_complete   # test đưa model giả vào đây
        self._lang = "vi"
        self._doc_ids: list[int] | None = None

    @Slot(str)
    def set_language(self, lang: str) -> None:
        if lang in ("vi", "source"):
            self._lang = lang

    @Slot(object)
    def set_document_ids(self, doc_ids) -> None:
        self._doc_ids = None if doc_ids is None else [int(i) for i in doc_ids]

    def request_cancel(self) -> None:
        self._cancel.set()

    def _connection(self):
        if self._conn is None:
            self._conn = db.connect(self._db_path)
        return self._conn

    @Slot()
    def warmup(self):
        # Cùng luồng với ask(): llama.cpp không an toàn nếu khởi động ở luồng khác.
        try:
            self.warmup_done.emit(warm_llm(self._models))
            if "llm" in self._models.loaded():
                plan = getattr(self._models.get_llm(), "plan", None)
                if plan is not None:
                    self.device_ready.emit(str(plan.label))
        except Exception as exc:  # noqa: BLE001 - thiếu model không được làm sập cửa sổ
            self.warmup_done.emit(f"Không khởi động được mô hình: {exc}")

    def _summarize(self, document_id: int, *, force: bool = False):
        # Giữ khóa model từng lần gọi để luồng nạp có thể chen giữa các lần retry; hỗ trợ hủy.
        self._cancel.clear()
        try:
            def complete(prompt: str, grammar: str | None = None) -> str:
                if self._cancel.is_set():
                    return ""
                with self._models.hold():
                    text, _stats = self._models.get_llm().generate(
                        prompt, max_tokens=500, grammar=grammar, cancel=self._cancel)
                return text

            brief = summarize_document(
                self._connection(), document_id, complete, force=force, lang=self._lang)
            if self._cancel.is_set():
                return
            self.brief_ready.emit(brief or {"summary": "", "questions": []})
        except Exception as exc:  # noqa: BLE001
            self.brief_ready.emit({"summary": "", "questions": [], "error": str(exc)})

    @Slot(int)
    def summarize(self, document_id: int):
        self._summarize(document_id, force=False)

    @Slot(int)
    def resummarize(self, document_id: int):
        self._summarize(document_id, force=True)

    def _complete(self, prompt: str, grammar: str | None = None, max_tokens: int = 450) -> str:
        # Giữ khóa model từng lần gọi (vài giây), không giữ suốt cả bộ quiz: luồng nạp tài liệu
        # vẫn chen vào embed được giữa hai lần gọi.
        with self._models.hold():
            text, _stats = self._models.get_llm().generate(
                prompt, max_tokens=max_tokens, grammar=grammar)
        return text

    # ---------- Học cùng trợ lý ----------
    # Máy trạng thái sống trong luồng này (cùng luồng với Llama). Giao diện chỉ gửi lệnh
    # và nhận lại snapshot, không chạm vào Tutor trực tiếp.

    def _retrieve(self, document_id: int, query: str) -> list[int]:
        row = self._connection().execute(
            "SELECT notebook_id FROM documents WHERE id = ?", (document_id,)).fetchone()
        if row is None:
            return []
        pipeline = self._pipeline_factory(self._connection(), self._models)
        try:
            fused, _bm25, _dense = pipeline.retrieve(
                row[0], query, document_ids=[int(document_id)],
            )
        except TypeError:
            fused, _bm25, _dense = pipeline.retrieve(row[0], query)
        return [hit.chunk_id for hit in fused]

    def _tutor_machine(self) -> Tutor:
        if self._tutor is None:
            complete = self._tutor_complete or (
                lambda prompt, grammar=None: self._complete(prompt, grammar, TUTOR_MAX_TOKENS))
            retrieve = None if self._tutor_complete else self._retrieve
            self._tutor = Tutor(self._connection(), complete, retrieve,
                                stop=self._cancel.is_set, on_step=self.tutor_step.emit,
                                lang=lambda: self._lang)
        return self._tutor

    def _tutor_run(self, action) -> None:
        self._cancel.clear()
        try:
            self.tutor_ready.emit(action(self._tutor_machine()))
        except Exception as exc:  # noqa: BLE001 - lỗi model không được làm sập cửa sổ
            self.failed.emit(f"Lỗi ở chế độ học cùng trợ lý: {exc}")

    @Slot(int, str)
    def tutor_start(self, document_id: int, goal: str):
        self._tutor_run(lambda tutor: tutor.start(document_id, goal))

    @Slot(int, str)
    def tutor_answer(self, choice: int, thought: str):
        self._tutor_run(lambda tutor: tutor.answer(None if choice < 0 else choice, thought))

    @Slot(int)
    def tutor_resume(self, document_id: int):
        self._tutor_run(lambda tutor: tutor.resume(document_id))

    @Slot()
    def tutor_next(self):
        self._tutor_run(lambda tutor: tutor.next())

    @Slot(list)
    def tutor_confirm(self, selected: list):
        self._tutor_run(lambda tutor: tutor.confirm_plan([int(i) for i in selected]))

    def _run_study(self, kind: str, document_id: int, n: int, build):
        self._cancel.clear()
        rows = db.chunk_rows(self._connection(), document_id)
        chunk_ids = [cid for cid, _ in rows]
        chunks = [text for _, text in rows]
        stats: dict = {}
        items = build(
            chunks, n, self._complete, stop=self._cancel.is_set,
            progress=lambda done, total: self.study_progress.emit(kind, done, total),
            stats=stats, lang=self._lang, chunk_ids=chunk_ids,
        )
        cancelled = self._cancel.is_set()
        if items and not cancelled:
            db.save_study_set(self._connection(), document_id, kind, items)
            tutor_store.sync_srs(self._connection(), document_id, dt.date.today())
        return items or [], stats

    @Slot(int, int)
    def make_quiz(self, document_id: int, n: int):
        try:
            items, _stats = self._run_study("quiz", document_id, n, build_quiz)
            self.quiz_ready.emit(items)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"Lỗi khi tạo quiz: {exc}")

    @Slot(int, int)
    def make_cards(self, document_id: int, n: int):
        try:
            cards, _stats = self._run_study("cards", document_id, n, build_cards)
            self.cards_ready.emit(cards)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"Lỗi khi tạo thẻ: {exc}")

    @Slot(int, str)
    def ask(self, notebook_id: int, question: str):
        self._cancel.clear()
        try:
            pipeline = self._pipeline_factory(self._connection(), self._models)
            try:
                answer = pipeline.ask(
                    notebook_id, question, on_token=self.token.emit, cancel=self._cancel,
                    document_ids=self._doc_ids,
                )
            except TypeError:
                answer = pipeline.ask(
                    notebook_id, question, on_token=self.token.emit, cancel=self._cancel,
                )
            self.answer_ready.emit(answer)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"Lỗi khi trả lời: {exc}")


class BackendWorker(QObject):
    """Một luồng làm cả nạp lẫn hỏi. Test giao diện cũ tiêm pipeline giả vào lớp này."""

    progress = Signal(int, str)
    token = Signal(str)
    ingest_done = Signal(dict)
    answer_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, db_path=None, models: ModelManager | None = None, pipeline_factory=None):
        super().__init__()
        self._db_path = db_path or config.db_path()
        self._models = models or ModelManager()
        self._pipeline_factory = pipeline_factory or RAGPipeline
        self._conn = None
        self._cancel = threading.Event()

    def request_cancel(self) -> None:
        self._cancel.set()

    def _connection(self):
        if self._conn is None:
            self._conn = db.connect(self._db_path)
        return self._conn

    @Slot(int, str)
    def ingest(self, notebook_id: int, path: str):
        self._cancel.clear()
        try:
            result = ingest_file(
                self._connection(), self._models, notebook_id, path,
                progress=self.progress.emit, cancel=self._cancel,
            )
            self.ingest_done.emit(result)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"Lỗi khi nạp tài liệu: {exc}")

    @Slot(int, str)
    def ask(self, notebook_id: int, question: str):
        self._cancel.clear()
        try:
            pipeline = self._pipeline_factory(self._connection(), self._models)
            # Pipeline giả trong test không nhận cancel. Pipeline thật thì có.
            try:
                answer = pipeline.ask(
                    notebook_id, question, on_token=self.token.emit, cancel=self._cancel,
                )
            except TypeError:
                answer = pipeline.ask(notebook_id, question, on_token=self.token.emit)
            self.answer_ready.emit(answer)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"Lỗi khi trả lời: {exc}")

    @Slot()
    def shutdown(self):
        self._models.release_all()
