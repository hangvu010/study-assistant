"""Cửa sổ chính: sổ tay, hội thoại, trang PDF."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from study_assistant.jobs import AskJob, IngestJob
from study_assistant.jobs_token import CancelToken
from study_assistant.loaders import supported_suffixes
from study_assistant.model_manager import ModelManager
from study_assistant.runtime import embedder_factory, llm_factory
from study_assistant.store import Store
from study_assistant.types import Answer, Citation
from study_assistant.ui.pdf_pane import PdfPane
from study_assistant.ui.workers import AskWorker, IngestWorker


class MainWindow(QWidget):
    def __init__(
        self,
        store: Store,
        manager: ModelManager | None = None,
        embedder_factory_fn=None,
        llm_factory_fn=None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Trợ lý học tập")
        self.resize(1100, 720)
        self.store = store
        self.manager = manager or ModelManager()
        self._embedder_factory = embedder_factory if embedder_factory_fn is None else embedder_factory_fn
        self._llm_factory = llm_factory if llm_factory_fn is None else llm_factory_fn
        self._notebook_id: int | None = None
        self._ingest_token: CancelToken | None = None
        self._ask_token: CancelToken | None = None
        self._ingest_worker: IngestWorker | None = None
        self._ask_worker: AskWorker | None = None
        self._ingest_running = False
        self._ask_running = False

        self.notebooks = QListWidget()
        self.documents = QListWidget()
        self.new_notebook = QPushButton("Tạo sổ")
        self.add_files = QPushButton("Thêm tài liệu")
        self.chat_host = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_host)
        self.chat_layout.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.chat_host)
        self.question = QLineEdit()
        self.question.setPlaceholderText("Hỏi theo tài liệu trong sổ…")
        self.ask_button = QPushButton("Hỏi")
        self.cancel_button = QPushButton("Hủy")
        self.status = QLabel("Sẵn sàng")
        self.status.setWordWrap(True)
        self.pdf_pane = PdfPane()
        self.quote_view = QTextEdit()
        self.quote_view.setReadOnly(True)
        self.quote_view.setPlaceholderText("Bấm một trích dẫn để xem đoạn hoặc trang PDF.")

        self._build_layout()
        self._bind()
        self.reload_notebooks()

    def _build_layout(self) -> None:
        left = QVBoxLayout()
        left.addWidget(QLabel("Sổ tay"))
        left.addWidget(self.notebooks, stretch=1)
        left.addWidget(self.new_notebook)
        left.addWidget(QLabel("Tài liệu"))
        left.addWidget(self.documents, stretch=1)
        left.addWidget(self.add_files)
        left_wrap = QWidget()
        left_wrap.setLayout(left)

        buttons = QHBoxLayout()
        buttons.addWidget(self.ask_button)
        buttons.addWidget(self.cancel_button)
        center = QVBoxLayout()
        center.addWidget(self.scroll, stretch=1)
        center.addWidget(self.question)
        center.addLayout(buttons)
        center.addWidget(self.status)
        center_wrap = QWidget()
        center_wrap.setLayout(center)

        right = QVBoxLayout()
        right.addWidget(QLabel("Nguồn"))
        right.addWidget(self.pdf_pane, stretch=3)
        right.addWidget(self.quote_view, stretch=2)
        right_wrap = QWidget()
        right_wrap.setLayout(right)

        splitter = QSplitter()
        splitter.addWidget(left_wrap)
        splitter.addWidget(center_wrap)
        splitter.addWidget(right_wrap)
        splitter.setStretchFactor(1, 2)
        root = QHBoxLayout(self)
        root.addWidget(splitter)

    def _bind(self) -> None:
        self.new_notebook.clicked.connect(self.create_notebook)
        self.add_files.clicked.connect(self.choose_files)
        self.ask_button.clicked.connect(self.submit_question)
        self.cancel_button.clicked.connect(self.cancel_work)
        self.question.returnPressed.connect(self.submit_question)
        self.notebooks.currentRowChanged.connect(self._notebook_changed)

    def reload_notebooks(self) -> None:
        self.notebooks.clear()
        rows = self.store.list_notebooks()
        if not rows:
            self.status.setText("Chưa có sổ tay. Bấm Tạo sổ.")
            self._show_empty_chat("Hãy tạo một sổ, rồi nạp bài học.")
            return
        for row in rows:
            self.notebooks.addItem(row["name"])
            self.notebooks.item(self.notebooks.count() - 1).setData(Qt.UserRole, int(row["id"]))
        self.notebooks.setCurrentRow(0)

    def create_notebook(self) -> None:
        name, ok = QInputDialog.getText(self, "Sổ tay mới", "Tên sổ:")
        if not ok or not name.strip():
            return
        try:
            self.store.create_notebook(name)
        except Exception as exc:
            QMessageBox.warning(self, "Không tạo được sổ", str(exc))
            return
        self.reload_notebooks()
        for index in range(self.notebooks.count()):
            if self.notebooks.item(index).text() == name.strip():
                self.notebooks.setCurrentRow(index)
                break

    def _notebook_changed(self, row: int) -> None:
        if row < 0:
            self._notebook_id = None
            return
        self._notebook_id = int(self.notebooks.item(row).data(Qt.UserRole))
        self.reload_documents()
        self.reload_chat()

    def reload_documents(self) -> None:
        self.documents.clear()
        if self._notebook_id is None:
            return
        rows = self.store.list_documents(self._notebook_id)
        if not rows:
            self.documents.addItem("Sổ này chưa có tài liệu.")
            return
        for row in rows:
            self.documents.addItem(f"{row['name']} ({row['kind']})")

    def reload_chat(self) -> None:
        self._clear_chat()
        if self._notebook_id is None:
            self._show_empty_chat("Chưa chọn sổ.")
            return
        messages = self.store.list_messages(self._notebook_id)
        if not messages:
            self._show_empty_chat("Hỏi một câu dựa trên tài liệu đã nạp.")
            return
        for item in messages:
            self._append_message(item["role"], item["content"], item["citations"])

    def choose_files(self) -> None:
        if self._notebook_id is None:
            self.status.setText("Hãy tạo sổ trước khi nạp tài liệu.")
            return
        suffixes = " ".join(f"*{item}" for item in supported_suffixes())
        paths, _selected = QFileDialog.getOpenFileNames(
            self,
            "Chọn bài học",
            "",
            f"Tài liệu ({suffixes})",
        )
        if not paths:
            return
        self.start_ingest(paths)

    def start_ingest(self, paths: list[str]) -> None:
        if self._notebook_id is None:
            return
        if self._ingest_worker is not None and self._ingest_worker.isRunning():
            self.status.setText("Đang nạp một lô khác. Hủy lô đó trước.")
            return
        self._ingest_token = CancelToken()
        job = IngestJob(self.store, self.manager, self._embedder_factory)
        self._ingest_worker = IngestWorker(job, self._notebook_id, paths, self._ingest_token)
        self._ingest_worker.succeeded.connect(self._ingest_done)
        self._ingest_worker.failed.connect(self._ingest_failed)
        self._ingest_running = True
        self._refresh_status()
        self._ingest_worker.start()

    def submit_question(self) -> None:
        if self._notebook_id is None:
            self.status.setText("Hãy chọn một sổ trước khi hỏi.")
            return
        text = self.question.text().strip()
        if not text:
            self.status.setText("Bạn chưa nhập câu hỏi.")
            return
        if self._ask_worker is not None and self._ask_worker.isRunning():
            self.status.setText("Câu trước vẫn đang chạy. Bấm Hủy nếu muốn dừng.")
            return
        self._ask_token = CancelToken()
        job = AskJob(self.store, self.manager, self._embedder_factory, self._llm_factory)
        self._ask_worker = AskWorker(job, self._notebook_id, text, self._ask_token)
        self._ask_worker.succeeded.connect(self._ask_done)
        self._ask_worker.failed.connect(self._ask_failed)
        self.question.clear()
        self._ask_running = True
        self._refresh_status()
        self._ask_worker.start()

    def cancel_work(self) -> None:
        # Một nút hủy cả hai việc đang chạy. Mỗi việc có cờ riêng nên nạp không nuốt cờ của câu hỏi.
        if self._ingest_token is not None:
            self._ingest_token.cancel()
        if self._ask_token is not None:
            self._ask_token.cancel()
        if not self._ingest_running and not self._ask_running:
            self.status.setText("Không có việc nào để hủy.")

    def open_citation(self, citation: Citation) -> None:
        self.quote_view.setPlainText(f"{citation.name}\n{citation.label}\n\n{citation.quote}")
        if citation.kind == "pdf" and citation.page is not None:
            self.pdf_pane.open_at(citation.path, citation.page)

    def _ingest_done(self, result) -> None:
        self._ingest_running = False
        self.reload_documents()
        self.status.setText(result.detail)
        self._refresh_status()

    def _ingest_failed(self, message: str) -> None:
        self._ingest_running = False
        self.status.setText(f"Nạp lỗi: {message}")

    def _ask_done(self, answer: Answer) -> None:
        self._ask_running = False
        self.reload_chat()
        if answer.cancelled:
            self.status.setText("Đã hủy câu hỏi.")
        elif answer.refused:
            self.status.setText("Đã từ chối câu này.")
        else:
            self.status.setText("Đã trả lời. Bấm trích dẫn để mở nguồn.")
        self._refresh_status()

    def _ask_failed(self, message: str) -> None:
        self._ask_running = False
        self.status.setText(f"Hỏi lỗi: {message}")

    def _refresh_status(self) -> None:
        parts = []
        if self._ingest_running:
            parts.append("Đang nạp tài liệu")
        if self._ask_running:
            parts.append("Đang trả lời")
        if parts:
            self.status.setText(" · ".join(parts))

    def _show_empty_chat(self, text: str) -> None:
        self._clear_chat()
        label = QLabel(text)
        label.setWordWrap(True)
        self.chat_layout.insertWidget(0, label)

    def _append_message(self, role: str, content: str, citations: tuple[Citation, ...]) -> None:
        who = "Bạn" if role == "user" else "Trợ lý"
        label = QLabel(f"{who}: {content}")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # stretch nằm cuối layout
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, label)
        for citation in citations:
            button = QPushButton(citation.label)
            button.clicked.connect(lambda _checked=False, item=citation: self.open_citation(item))
            self.chat_layout.insertWidget(self.chat_layout.count() - 1, button)

    def _clear_chat(self) -> None:
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()


def launch(db_path: str | Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(Store(db_path))
    window.show()
    app.exec()
