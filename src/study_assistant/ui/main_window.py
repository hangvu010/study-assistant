"""Cửa sổ chính: notebook, hội thoại, trích dẫn mở được.

Cách luồng UI nói chuyện với luồng nền: UI phát signal -> Qt chuyển lời gọi
sang luồng nền -> worker làm xong phát signal -> Qt chuyển về luồng UI để vẽ.
"""
import json

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.loaders import supported_suffixes
from study_assistant.storage import db
from study_assistant.ui.chat_view import ChatView, timing_line
from study_assistant.ui.labels import citation_caption, citation_tip
from study_assistant.ui.pdf_pane import PdfPane
from study_assistant.ui.study_pane import StudyPane
from study_assistant.ui.theme import apply_theme, saved_theme
from study_assistant.ui.workers import AskWorker, BackendWorker, IngestWorker
from study_assistant.ui.wrapping import WrappingList


class MainWindow(QMainWindow):
    ingest_requested = Signal(int, str)
    ask_requested = Signal(int, str)
    warmup_requested = Signal()
    summarize_requested = Signal(int)
    quiz_requested = Signal(int, int)
    cards_requested = Signal(int, int)

    def __init__(self, worker: BackendWorker | None = None, db_path=None, warmup: bool = True):
        super().__init__()
        self.setWindowTitle("Trợ lý học tập (MVP)")
        self.resize(1100, 720)
        self.conn = db.connect(db_path or config.db_path())  # kết nối riêng cho luồng UI (chỉ đọc)
        self._db_path = db_path or config.db_path()
        self._streaming = False

        # --- Cột trái: notebook và tài liệu ---
        self.notebook_box = QComboBox()
        self.new_notebook_btn = QPushButton("Tạo notebook")
        self.add_pdf_btn = QPushButton("Thêm tài liệu...")
        self.quiz_btn = QPushButton("Tạo quiz")
        self.cards_btn = QPushButton("Tạo thẻ")
        self.documents = WrappingList()
        left = QVBoxLayout()
        for w in (QLabel("Notebook"), self.notebook_box, self.new_notebook_btn,
                  self.add_pdf_btn, QLabel("Tài liệu"), self.documents,
                  self.quiz_btn, self.cards_btn):
            left.addWidget(w)

        # --- Cột phải: hỏi đáp, lịch sử, nguồn ---
        self.question = QLineEdit()
        self.question.setPlaceholderText("Nhập câu hỏi về tài liệu trong notebook...")
        self.ask_btn = QPushButton("Hỏi")
        self.cancel_btn = QPushButton("Hủy")
        self.chat = ChatView()
        # Test cũ đọc answer_view. Cùng một khung, không có ô trả lời thứ hai.
        self.answer_view = self.chat
        self.citations = WrappingList()
        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        self.suggest_buttons = []
        for _index in range(3):
            button = QPushButton()
            button.hide()
            button.setStyleSheet("text-align: left;")
            self.suggest_buttons.append(button)
        self.study_pane = StudyPane()
        self.pdf_pane = PdfPane()
        self.status = QLabel("Sẵn sàng.")
        self.status.setWordWrap(True)
        self.theme_btn = QPushButton("Sáng/Tối")
        ask_row = QHBoxLayout()
        ask_row.addWidget(self.question)
        ask_row.addWidget(self.ask_btn)
        ask_row.addWidget(self.cancel_btn)
        right = QVBoxLayout()
        right.addWidget(QLabel("Hội thoại"))
        right.addWidget(self.chat, 4)
        right.addWidget(self.summary_label)
        for button in self.suggest_buttons:
            right.addWidget(button)
        right.addLayout(ask_row)
        right.addWidget(self.study_pane)
        right.addWidget(QLabel("Trích dẫn"))
        right.addWidget(self.citations, 1)
        right.addWidget(self.pdf_pane, 3)
        right.addWidget(self.theme_btn)
        right.addWidget(self.status)

        root = QHBoxLayout()
        root.addLayout(left, 1)
        root.addLayout(right, 3)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        self._legacy_worker = worker
        if worker is not None:
            # Test tiêm một worker làm cả hai việc trên một luồng.
            self._models = None
            self.ingest_worker = worker
            self.ask_worker = worker
            self.ingest_thread = QThread(self)
            self.ask_thread = self.ingest_thread
            worker.moveToThread(self.ingest_thread)
            self.ingest_thread.start()
        else:
            # Hai luồng thật, chung một ModelManager để không nạp hai model nặng.
            self._models = ModelManager()
            self.ingest_worker = IngestWorker(self._db_path, self._models)
            self.ask_worker = AskWorker(self._db_path, self._models)
            self.ingest_thread = QThread(self)
            self.ask_thread = QThread(self)
            self.ingest_worker.moveToThread(self.ingest_thread)
            self.ask_worker.moveToThread(self.ask_thread)
            self.ingest_thread.start()
            self.ask_thread.start()
        # Test cũ đọc window.worker.answer_ready. Đó là luồng hỏi.
        self.worker = self.ask_worker

        self._wire_workers()
        if self._models is not None and warmup:
            # Khởi động model trên luồng hỏi, không trên luồng vẽ cửa sổ.
            self.warmup_requested.connect(self.ask_worker.warmup)
            self.ask_worker.warmup_done.connect(self._on_warmup)
            self.status.setText("Đang khởi động mô hình...")
            self.warmup_requested.emit()
        self.new_notebook_btn.clicked.connect(self._new_notebook)
        self.add_pdf_btn.clicked.connect(self._add_pdf)
        self.quiz_btn.clicked.connect(self._request_quiz)
        self.cards_btn.clicked.connect(self._request_cards)
        self.documents.itemClicked.connect(self._load_saved_study)
        self.ask_btn.clicked.connect(self._ask)
        self.cancel_btn.clicked.connect(self._cancel)
        self.theme_btn.clicked.connect(self._toggle_theme)
        self._theme = apply_theme(self, saved_theme())
        self.question.returnPressed.connect(self._ask)
        self.notebook_box.currentIndexChanged.connect(self._refresh_documents)
        self.citations.itemClicked.connect(self._open_citation)
        self._refresh_notebooks()

    def _wire_workers(self) -> None:
        self.ingest_requested.connect(self.ingest_worker.ingest)
        self.ask_requested.connect(self.ask_worker.ask)
        # Chỉ nối signal với phương thức của cửa sổ, không dùng lambda: lambda chạy trên luồng nền
        # và sửa widget từ sai luồng.
        self.ingest_worker.progress.connect(self._on_progress)
        self.ingest_worker.ingest_done.connect(self._on_ingest_done)
        self.ingest_worker.failed.connect(self._on_failed)
        if self.ask_worker is not self.ingest_worker:
            self.ask_worker.failed.connect(self._on_failed)
        self.ask_worker.token.connect(self._on_token)
        self.ask_worker.answer_ready.connect(self._on_answer)
        if hasattr(self.ask_worker, "brief_ready"):
            self.summarize_requested.connect(self.ask_worker.summarize)
            self.ask_worker.brief_ready.connect(self._show_brief)
        if hasattr(self.ask_worker, "quiz_ready"):
            self.quiz_requested.connect(self.ask_worker.make_quiz)
            self.cards_requested.connect(self.ask_worker.make_cards)
            self.ask_worker.quiz_ready.connect(self.study_pane.show_quiz)
            self.ask_worker.cards_ready.connect(self.study_pane.show_cards)
        for index, button in enumerate(self.suggest_buttons):
            button.clicked.connect(lambda _checked=False, n=index: self._ask_suggestion(n))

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
        pattern = " ".join(f"*{item}" for item in supported_suffixes())
        path, _ = QFileDialog.getOpenFileName(self, "Chọn tài liệu", "", f"Tài liệu ({pattern})")
        if path:
            # Không khóa nút Hỏi: nạp và hỏi là hai luồng.
            self.add_pdf_btn.setEnabled(False)
            self.status.setText("Đang nạp tài liệu...")
            self.ingest_requested.emit(self.current_notebook(), path)

    def _show_brief(self, brief: dict):
        questions = brief.get("questions") or []
        self.summary_label.setText(brief.get("summary") or "")
        for index, button in enumerate(self.suggest_buttons):
            if index < len(questions) and questions[index]:
                button.setText(questions[index])
                button.show()
            else:
                button.hide()

    def _ask_suggestion(self, index: int):
        button = self.suggest_buttons[index]
        self.question.setText(button.text())
        self._ask()

    def _selected_document(self) -> int | None:
        item = self.documents.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _request_quiz(self):
        document_id = self._selected_document()
        if document_id is None:
            self.status.setText("Hãy chọn một tài liệu.")
            return
        self.status.setText("Đang tạo quiz...")
        self.quiz_requested.emit(int(document_id), 4)

    def _request_cards(self):
        document_id = self._selected_document()
        if document_id is None:
            self.status.setText("Hãy chọn một tài liệu.")
            return
        self.status.setText("Đang tạo thẻ...")
        self.cards_requested.emit(int(document_id), 6)

    def _load_saved_study(self, _item=None):
        document_id = self._selected_document()
        if document_id is None:
            return
        quiz = db.latest_study_set(self.conn, int(document_id), "quiz")
        if quiz:
            self.study_pane.show_quiz(quiz)

    def _ask(self):
        q = self.question.text().strip()
        if not q or self.current_notebook() is None:
            return
        self.chat.begin_user(q)
        self.citations.clear()
        self._streaming = True
        self.status.setText("Đang tìm và trả lời...")
        self.ask_btn.setEnabled(False)
        self.ask_requested.emit(self.current_notebook(), q)

    def _toggle_theme(self):
        self._theme = apply_theme(self, "light" if self._theme == "dark" else "dark")

    def _cancel(self):
        self.ingest_worker.request_cancel()
        if self.ask_worker is not self.ingest_worker:
            self.ask_worker.request_cancel()
        self.status.setText("Đang hủy...")

    # ---------- Nhận kết quả từ luồng nền ----------
    def _on_warmup(self, message: str):
        self.status.setText(message)

    def _on_progress(self, pct: int, message: str):
        self.status.setText(f"{pct}% {message}")

    def _on_token(self, text: str):
        self.chat.append_token(text)

    def _on_answer(self, answer):
        self._streaming = False
        if answer.stats.get("cancelled"):
            self.chat.finish_assistant("Đã hủy.")
            self.citations.clear()
        else:
            rows = []
            if self.current_notebook() is not None:
                rows = db.list_messages(self.conn, self.current_notebook())
            if rows:
                self.chat.load_rows(rows)
                self.chat.add_footer(timing_line(answer.stats))
            else:
                footer = timing_line(answer.stats)
                text = answer.text if not footer else answer.text + "\n\n*" + footer + "*"
                self.chat.finish_assistant(text)
            self._fill_citations(answer.citations)
        if answer.stats.get("cancelled"):
            self.status.setText("Đã hủy câu hỏi.")
        else:
            warn = answer.stats.get("warning", "")
            took = answer.stats.get("total_ms")
            self.status.setText(("Từ chối: không đủ bằng chứng. " if answer.refused else "")
                                + (f"{warn} " if warn else "")
                                + (f"({took / 1000:.1f} giây)" if took else ""))
        self.ask_btn.setEnabled(True)

    def _on_ingest_done(self, result: dict):
        if result.get("cancelled"):
            self.status.setText(result.get("reason", "Đã hủy nạp tài liệu."))
        elif result.get("skipped"):
            self.status.setText(result["reason"])
        else:
            kind = result.get("kind", "pdf")
            unit = {"pdf": "trang", "docx": "đoạn", "pptx": "slide"}.get(kind, "phần")
            self.status.setText(f"Đã nạp {result['pages']} {unit}, {result['chunks']} đoạn.")
        self._refresh_documents()
        self.add_pdf_btn.setEnabled(True)
        document_id = result.get("document_id")
        if document_id and not result.get("cancelled") and not result.get("skipped"):
            self.summary_label.setText("Đang viết tóm tắt...")
            self.summarize_requested.emit(int(document_id))

    def _on_failed(self, message: str):
        self.status.setText(message)
        QMessageBox.warning(self, "Lỗi", message)
        self.ask_btn.setEnabled(True)
        self.add_pdf_btn.setEnabled(True)

    def _open_citation(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole) or ""
        page = item.data(Qt.ItemDataRole.UserRole + 1)
        quote = item.data(Qt.ItemDataRole.UserRole + 2) or ""
        if str(path).lower().endswith(".pdf") and page:
            self.pdf_pane.open_at(str(path), int(page), quote)
        else:
            self.pdf_pane.show_text(item.text(), quote)

    def _fill_citations(self, sources) -> None:
        self.citations.clear()
        for src in sources:
            self._add_citation_item(
                citation_caption(
                    path=src.path, title=src.document_title, locator=src.locator,
                    page_start=src.page_start, page_end=src.page_end,
                ),
                src.path, src.page_start, src.text, citation_tip(src.chunk_id),
            )

    def _add_citation_item(self, text: str, path: str, page, quote: str, tip: str = "") -> None:
        item = self.citations.add_wrapped(text, tip)
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setData(Qt.ItemDataRole.UserRole + 1, page)
        item.setData(Qt.ItemDataRole.UserRole + 2, quote)

    def _reload_history(self) -> None:
        if self._streaming or self.current_notebook() is None:
            return
        rows = db.list_messages(self.conn, self.current_notebook())
        self.chat.load_rows(rows)
        self.citations.clear()
        for row in reversed(rows):
            if row["role"] == "assistant" and row["citations_json"] not in ("", "[]"):
                self.citations.clear()
                for raw in json.loads(row["citations_json"]):
                    self._add_citation_item(
                        citation_caption(
                            path=raw.get("path", ""), title=raw.get("title", ""),
                            locator=raw.get("locator", ""),
                            page_start=raw.get("page_start") or 1,
                            page_end=raw.get("page_end"),
                        ),
                        raw.get("path", ""), raw.get("page_start"), raw.get("quote", ""),
                        citation_tip(raw.get("chunk_id")),
                    )
                break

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
                unit = {"pdf": "trang", "docx": "đoạn", "pptx": "slide"}.get(d["kind"], "phần")
                item = self.documents.add_wrapped(f"{d['title']} ({d['n_pages']} {unit})")
                item.setData(Qt.ItemDataRole.UserRole, d["id"])
        self._reload_history()

    def closeEvent(self, event):
        self.ingest_worker.request_cancel()
        if self.ask_worker is not self.ingest_worker:
            self.ask_worker.request_cancel()
        threads = []
        for thread in (self.ingest_thread, self.ask_thread):
            if thread not in threads:
                threads.append(thread)
                thread.quit()
        for thread in threads:
            thread.wait(60000)
        if self._legacy_worker is not None:
            self._legacy_worker.shutdown()
        elif self._models is not None:
            self._models.release_all()
        super().closeEvent(event)
