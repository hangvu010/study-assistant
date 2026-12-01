"""Cửa sổ chính tối giản cho MVP: chọn notebook, thêm PDF, đặt câu hỏi, xem câu trả lời + trích dẫn.

Cách luồng UI nói chuyện với luồng nền: UI phát signal (ask_requested) -> Qt chuyển lời gọi
sang luồng nền -> worker làm xong phát signal (answer_ready) -> Qt chuyển về luồng UI để vẽ.
"""
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from study_assistant import config
from study_assistant.storage import db
from study_assistant.ui.workers import BackendWorker


class MainWindow(QMainWindow):
    ingest_requested = Signal(int, str)
    ask_requested = Signal(int, str)

    def __init__(self, worker: BackendWorker | None = None, db_path=None):
        super().__init__()
        self.setWindowTitle("Trợ lý học tập (MVP)")
        self.resize(1000, 700)
        self.conn = db.connect(db_path or config.db_path())  # kết nối riêng cho luồng UI (chỉ đọc)

        # --- Cột trái: notebook và tài liệu ---
        self.notebook_box = QComboBox()
        self.new_notebook_btn = QPushButton("Tạo notebook")
        self.add_pdf_btn = QPushButton("Thêm PDF...")
        self.documents = QListWidget()
        left = QVBoxLayout()
        for w in (QLabel("Notebook"), self.notebook_box, self.new_notebook_btn,
                  self.add_pdf_btn, QLabel("Tài liệu"), self.documents):
            left.addWidget(w)

        # --- Cột phải: hỏi đáp ---
        self.question = QLineEdit()
        self.question.setPlaceholderText("Nhập câu hỏi về tài liệu trong notebook...")
        self.ask_btn = QPushButton("Hỏi")
        self.answer_view = QTextBrowser()
        self.citations = QListWidget()
        self.status = QLabel("Sẵn sàng.")
        ask_row = QHBoxLayout()
        ask_row.addWidget(self.question)
        ask_row.addWidget(self.ask_btn)
        right = QVBoxLayout()
        right.addLayout(ask_row)
        right.addWidget(self.answer_view, 3)
        right.addWidget(QLabel("Trích dẫn"))
        right.addWidget(self.citations, 1)
        right.addWidget(self.status)

        root = QHBoxLayout()
        root.addLayout(left, 1)
        root.addLayout(right, 3)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        # --- Luồng nền ---
        self.thread = QThread(self)
        self.worker = worker or BackendWorker(db_path=db_path)
        self.worker.moveToThread(self.thread)  # từ giờ các slot của worker chạy trên luồng nền
        self.ingest_requested.connect(self.worker.ingest)
        self.ask_requested.connect(self.worker.ask)
        # Chỉ nối signal của worker với HÀM CỦA CỬA SỔ (không dùng lambda): như vậy Qt biết hàm
        # thuộc luồng UI và tự chuyển lời gọi về luồng UI. Lambda sẽ chạy ngay trên luồng nền,
        # mà widget chỉ được phép sửa từ luồng UI -> dễ crash ngẫu nhiên.
        self.worker.progress.connect(self._on_progress)
        self.worker.token.connect(self._on_token)
        self.worker.ingest_done.connect(self._on_ingest_done)
        self.worker.answer_ready.connect(self._on_answer)
        self.worker.failed.connect(self._on_failed)
        self.thread.start()

        self.new_notebook_btn.clicked.connect(self._new_notebook)
        self.add_pdf_btn.clicked.connect(self._add_pdf)
        self.ask_btn.clicked.connect(self._ask)
        self.question.returnPressed.connect(self._ask)
        self.notebook_box.currentIndexChanged.connect(self._refresh_documents)
        self._refresh_notebooks()

    # ---------- Hành động của người dùng ----------
    def current_notebook(self) -> int | None:
        return self.notebook_box.currentData()

    def _new_notebook(self):
        name, ok = QInputDialog.getText(self, "Notebook mới", "Tên notebook:")
        if ok and name.strip():
            nb_id = db.create_notebook(self.conn, name.strip())
            self._refresh_notebooks(select=nb_id)

    def _add_pdf(self):
        if self.current_notebook() is None:
            QMessageBox.information(self, "Chưa có notebook", "Hãy tạo notebook trước.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Chọn PDF", "", "PDF (*.pdf)")
        if path:
            self._set_busy(True)
            self.ingest_requested.emit(self.current_notebook(), path)

    def _ask(self):
        q = self.question.text().strip()
        if not q or self.current_notebook() is None:
            return
        self.answer_view.clear()
        self.citations.clear()
        self.status.setText("Đang tìm và trả lời...")
        self._set_busy(True)
        self.ask_requested.emit(self.current_notebook(), q)

    # ---------- Nhận kết quả từ luồng nền ----------
    def _on_progress(self, pct: int, message: str):
        self.status.setText(f"{pct}% {message}")

    def _on_token(self, text: str):
        self.answer_view.insertPlainText(text)  # hiện từng chữ khi LLM đang viết

    def _on_answer(self, answer):
        self.answer_view.setPlainText(answer.text)  # thay bằng bản đã kiểm tra trích dẫn
        for src in answer.citations:
            self.citations.addItem(f"[{src.marker}] {src.document_title} – {src.page_label()}")
        warn = answer.stats.get("warning", "")
        took = answer.stats.get("total_ms")
        self.status.setText(("Từ chối: không đủ bằng chứng. " if answer.refused else "")
                            + (f"{warn} " if warn else "")
                            + (f"({took / 1000:.1f} giây)" if took else ""))
        self._set_busy(False)

    def _on_ingest_done(self, result: dict):
        if result.get("skipped"):
            self.status.setText(result["reason"])
        else:
            self.status.setText(f"Đã nạp {result['pages']} trang, {result['chunks']} đoạn.")
        self._refresh_documents()
        self._set_busy(False)

    def _on_failed(self, message: str):
        self.status.setText(message)
        QMessageBox.warning(self, "Lỗi", message)
        self._set_busy(False)

    # ---------- Tiện ích ----------
    def _set_busy(self, busy: bool):
        for w in (self.ask_btn, self.add_pdf_btn, self.new_notebook_btn):
            w.setEnabled(not busy)

    def _refresh_notebooks(self, select: int | None = None):
        self.notebook_box.blockSignals(True)
        self.notebook_box.clear()
        for nb_id, name in db.list_notebooks(self.conn):
            self.notebook_box.addItem(name, nb_id)
        if select is not None:
            self.notebook_box.setCurrentIndex(self.notebook_box.findData(select))
        self.notebook_box.blockSignals(False)
        self._refresh_documents()

    def _refresh_documents(self):
        self.documents.clear()
        if self.current_notebook() is not None:
            for d in db.list_documents(self.conn, self.current_notebook()):
                self.documents.addItem(f"{d['title']} ({d['n_pages']} trang)")

    def closeEvent(self, event):
        # Dừng luồng nền trước (đợi việc đang làm xong), rồi mới giải phóng model,
        # để không giải phóng LLM trong lúc nó đang sinh chữ.
        self.thread.quit()
        self.thread.wait(60000)
        self.worker.shutdown()
        super().closeEvent(event)
