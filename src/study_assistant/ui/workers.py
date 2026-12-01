"""Luồng nền (QThread) làm mọi việc nặng: nạp PDF, tìm kiếm, gọi LLM.

VÌ SAO cần luồng nền: nếu luồng giao diện đứng chờ LLM 20 giây thì cửa sổ "đơ",
Windows báo "Not Responding". Ta đưa việc nặng sang luồng khác; luồng giao diện chỉ
nhận kết quả qua signal (tín hiệu) và vẽ lên màn hình.

VÌ SAO chỉ MỘT luồng nền cho cả nạp PDF lẫn hỏi đáp: llama.cpp không an toàn khi bị gọi
từ nhiều luồng, và SQLite cũng thích mỗi luồng một kết nối. Một luồng = việc nào xong việc đó,
đơn giản và không bao giờ tranh nhau model.
"""
from PySide6.QtCore import QObject, Signal, Slot

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_pdf
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db


class BackendWorker(QObject):
    progress = Signal(int, str)      # phần trăm, thông báo
    token = Signal(str)              # từng mẩu chữ LLM vừa sinh
    ingest_done = Signal(dict)
    answer_ready = Signal(object)    # core.types.Answer
    failed = Signal(str)

    def __init__(self, db_path=None, models: ModelManager | None = None, pipeline_factory=None):
        super().__init__()
        self._db_path = db_path or config.db_path()
        self._models = models or ModelManager()
        self._pipeline_factory = pipeline_factory or RAGPipeline
        self._conn = None

    def _connection(self):
        # Mở kết nối NGAY TRONG luồng nền (lần đầu được gọi), vì kết nối SQLite chỉ dùng
        # được ở luồng đã tạo ra nó.
        if self._conn is None:
            self._conn = db.connect(self._db_path)
        return self._conn

    @Slot(int, str)
    def ingest(self, notebook_id: int, path: str):
        try:
            result = ingest_pdf(self._connection(), self._models, notebook_id, path,
                                progress=self.progress.emit)
            self.ingest_done.emit(result)
        except Exception as exc:  # noqa: BLE001 - báo mọi lỗi lên giao diện thay vì làm sập app
            self.failed.emit(f"Lỗi khi nạp PDF: {exc}")

    @Slot(int, str)
    def ask(self, notebook_id: int, question: str):
        try:
            pipeline = self._pipeline_factory(self._connection(), self._models)
            answer = pipeline.ask(notebook_id, question, on_token=self.token.emit)
            self.answer_ready.emit(answer)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"Lỗi khi trả lời: {exc}")

    @Slot()
    def shutdown(self):
        self._models.release_all()
