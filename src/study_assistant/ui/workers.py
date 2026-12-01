"""Hai luồng nền: một luồng nạp tài liệu, một luồng hỏi.

VÌ SAO tách hai luồng: một luồng chung khóa nút Hỏi suốt thời gian đọc PDF.
Mỗi luồng tự mở một kết nối SQLite (kết nối chỉ dùng được ở luồng tạo ra nó).

VÌ SAO vẫn an toàn với llama.cpp: hai luồng không gọi model cùng lúc. ModelManager.hold()
giữ khóa suốt một lần embed hoặc một lần sinh chữ. e5 vẫn được coi là model nhẹ.
"""
import threading

from PySide6.QtCore import QObject, Signal, Slot

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_file
from study_assistant.llm.warmup import warm_llm
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db
from study_assistant.study.brief import summarize_document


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
    brief_ready = Signal(object)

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

    @Slot()
    def warmup(self):
        # Cùng luồng với ask(): llama.cpp không an toàn nếu khởi động ở luồng khác.
        try:
            self.warmup_done.emit(warm_llm(self._models))
        except Exception as exc:  # noqa: BLE001 - thiếu model không được làm sập cửa sổ
            self.warmup_done.emit(f"Không khởi động được mô hình: {exc}")

    @Slot(int)
    def summarize(self, document_id: int):
        # Cùng luồng với ask để Llama không bị gọi từ luồng nạp.
        try:
            def complete(prompt: str) -> str:
                text, _stats = self._models.get_llm().generate(prompt, max_tokens=400)
                return text

            with self._models.hold():
                brief = summarize_document(self._connection(), document_id, complete)
            self.brief_ready.emit(brief or {"summary": "", "questions": []})
        except Exception as exc:  # noqa: BLE001
            self.brief_ready.emit({"summary": "", "questions": [], "error": str(exc)})

    @Slot(int, str)
    def ask(self, notebook_id: int, question: str):
        self._cancel.clear()
        try:
            pipeline = self._pipeline_factory(self._connection(), self._models)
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
