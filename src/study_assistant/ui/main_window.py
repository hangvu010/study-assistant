"""Cửa sổ chính: thanh bên (notebook, tài liệu), các tab học, panel nguồn, thanh trạng thái.

Bố cục (docs/12-giao-dien.md):
    [thanh bên] | [tab Hỏi đáp · Tóm tắt · Quiz · Flashcard · Học cùng trợ lý] | [Nguồn + PDF]
    [thanh trạng thái: việc đang làm · model · thiết bị · thời gian câu trả lời cuối]

Cách luồng UI nói chuyện với luồng nền: UI phát signal -> Qt chuyển lời gọi
sang luồng nền -> worker làm xong phát signal -> Qt chuyển về luồng UI để vẽ.
"""
import datetime as dt
import html
import json
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest import service
from study_assistant.ingest.loaders import supported_suffixes
from study_assistant.storage import db
from study_assistant.study.brief import clean_question, is_valid_brief
from study_assistant.tutor import srs
from study_assistant.tutor import store as tutor_store
from study_assistant.ui.chat_view import ChatView, timing_line
from study_assistant.ui.icons import icon
from study_assistant.ui.labels import citation_caption, citation_tip
from study_assistant.ui.pdf_pane import PdfPane
from study_assistant.ui.states import StatePanel
from study_assistant.ui.study_pane import StudyPane
from study_assistant.ui.theme import apply_theme, saved_theme
from study_assistant.ui.tokens import FONT, SPACE, Palette, palette
from study_assistant.ui.tutor_pane import TutorPane
from study_assistant.ui.workers import AskWorker, BackendWorker, IngestWorker
from study_assistant.ui.wrapping import WrappingList

VIEWS = ("chat", "summary", "quiz", "cards", "tutor")
STATUS_TEXT = {"indexed": "đã lập chỉ mục", "pending": "đang nạp", "error": "lỗi khi nạp"}
UNIT = {"pdf": "trang", "docx": "đoạn", "pptx": "slide"}


def _section(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("SectionLabel")
    return label


def _tool(tip: str) -> QToolButton:
    button = QToolButton()
    button.setObjectName("Flat")
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.setIconSize(QSize(16, 16))
    return button


class MainWindow(QMainWindow):
    ingest_requested = Signal(int, str)
    ask_requested = Signal(int, str)
    warmup_requested = Signal()
    summarize_requested = Signal(int)
    resummarize_requested = Signal(int)
    language_changed = Signal(str)
    selected_sources_changed = Signal(object)
    quiz_requested = Signal(int, int)
    cards_requested = Signal(int, int)
    tutor_start_requested = Signal(int, str)
    tutor_answer_requested = Signal(int, str)
    tutor_resume_requested = Signal(int)
    tutor_next_requested = Signal()
    tutor_confirm_requested = Signal(list)

    def __init__(self, worker: BackendWorker | None = None, db_path=None, warmup: bool = True):
        super().__init__()
        self.setWindowTitle("Trợ lý học tập")
        self.resize(1280, 800)
        self.conn = db.connect(db_path or config.db_path())  # kết nối riêng cho luồng UI
        self._db_path = db_path or config.db_path()
        self._streaming = False
        self._ingesting = False
        self._palette: Palette = palette("light")
        self._brief_doc: int | None = None
        self._tutor_doc: int | None = None   # tài liệu của buổi học đang hiện ở tab trợ lý
        self._unchecked_docs: set[int] = set()

        self._build_sidebar()
        self._build_views()
        self._build_right_panel()
        self._build_status_bar()
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(self.right_panel)
        self.splitter.setCollapsible(1, False)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([250, 640, 390])
        self.setCentralWidget(self.splitter)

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
        self._wire_ui()
        self._theme = apply_theme(self, saved_theme())
        self.language_changed.emit(self.output_language())
        self._refresh_notebooks()
        if self._models is not None and warmup:
            # Khởi động model trên luồng hỏi, không trên luồng vẽ cửa sổ.
            self.warmup_requested.connect(self.ask_worker.warmup)
            self.status.setText("Đang khởi động mô hình...")
            self.device_label.setText("Thiết bị: đang dò")
            self.warmup_requested.emit()

    # ---------- Dựng giao diện ----------
    def _build_sidebar(self) -> None:
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setMinimumWidth(220)
        self.notebook_box = QComboBox()
        self.notebook_box.setAccessibleName("Notebook đang mở")
        self.new_notebook_btn = _tool("Tạo notebook")
        self.delete_notebook_btn = _tool("Xoá notebook đang mở")
        self.add_pdf_btn = QPushButton("Thêm tài liệu")
        self.add_pdf_btn.setToolTip("PDF, DOCX hoặc PPTX")
        self.documents = WrappingList()
        self.documents.setAccessibleName("Tài liệu trong notebook")
        self.docs_empty = QLabel("Chưa có tài liệu. Thêm PDF, DOCX hoặc PPTX để bắt đầu hỏi.")
        self.docs_empty.setObjectName("Muted")
        self.docs_empty.setWordWrap(True)
        self.ingest_label = QLabel("")
        self.ingest_label.setObjectName("Muted")
        self.ingest_label.setWordWrap(True)
        self.ingest_bar = QProgressBar()
        self.ingest_bar.setRange(0, 100)
        self.ingest_bar.setTextVisible(False)
        self.ingest_label.hide()
        self.ingest_bar.hide()
        self.delete_doc_btn = QPushButton("Xoá tài liệu đã chọn")
        self.delete_doc_btn.setObjectName("Danger")
        self.delete_doc_btn.setEnabled(False)
        self.lang_box = QComboBox()
        self.lang_box.setAccessibleName("Ngôn ngữ tạo nội dung")
        self.lang_box.setToolTip("Chọn ngôn ngữ cho Tóm tắt, Quiz, Flashcard và Trợ lý")
        self.lang_box.addItem("Tiếng Việt", "vi")
        self.lang_box.addItem("Ngôn ngữ gốc tài liệu", "source")
        saved_lang = QSettings("StudyAssistant", "StudyAssistant").value("output_language", "vi")
        lang_index = self.lang_box.findData(saved_lang)
        if lang_index >= 0:
            self.lang_box.setCurrentIndex(lang_index)

        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(SPACE.md, SPACE.md, SPACE.md, SPACE.md)
        layout.setSpacing(SPACE.sm)
        layout.addWidget(_section("Notebook"))
        row = QHBoxLayout()
        row.setSpacing(SPACE.xs)
        row.addWidget(self.notebook_box, 1)
        row.addWidget(self.new_notebook_btn)
        row.addWidget(self.delete_notebook_btn)
        layout.addLayout(row)
        layout.addWidget(_section("Tài liệu"))
        layout.addWidget(self.add_pdf_btn)
        layout.addWidget(self.ingest_label)
        layout.addWidget(self.ingest_bar)
        docs_area = QWidget()
        docs_layout = QVBoxLayout(docs_area)
        docs_layout.setContentsMargins(0, 0, 0, 0)
        docs_layout.addWidget(self.docs_empty)
        docs_layout.addWidget(self.documents, 1)
        docs_layout.addStretch(0)
        layout.addWidget(docs_area, 1)
        layout.addWidget(_section("Ngôn ngữ tạo nội dung"))
        layout.addWidget(self.lang_box)
        layout.addWidget(self.delete_doc_btn)

    def _build_views(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setMinimumWidth(420)

        # Hỏi đáp
        self.question = QLineEdit()
        self.question.setPlaceholderText("Hỏi về tài liệu trong notebook, ví dụ: LIFO là gì?")
        self.ask_btn = QPushButton("Hỏi")
        self.ask_btn.setObjectName("Primary")
        self.cancel_btn = QPushButton("Hủy")
        self.cancel_btn.setToolTip("Dừng câu trả lời hoặc việc nạp tài liệu")
        self.chat = ChatView()
        self.answer_view = self.chat  # test cũ đọc answer_view: cùng một khung
        self.error_banner = QLabel("")
        self.error_banner.setObjectName("ErrorBanner")
        self.error_banner.setWordWrap(True)
        self.error_banner.hide()
        self.suggest_label = _section("Câu hỏi gợi ý")
        self.suggest_label.hide()
        self.suggest_buttons = []
        for _index in range(3):
            button = QPushButton()
            button.setObjectName("Suggestion")
            button.hide()
            self.suggest_buttons.append(button)
        chat_page = QWidget()
        chat = QVBoxLayout(chat_page)
        chat.setContentsMargins(SPACE.lg, SPACE.md, SPACE.lg, SPACE.md)
        chat.setSpacing(SPACE.sm)
        chat.addWidget(self.error_banner)
        chat.addWidget(self.chat, 1)
        chat.addWidget(self.suggest_label)
        for button in self.suggest_buttons:
            chat.addWidget(button)
        ask_row = QHBoxLayout()
        ask_row.addWidget(self.question, 1)
        ask_row.addWidget(self.ask_btn)
        ask_row.addWidget(self.cancel_btn)
        chat.addLayout(ask_row)
        self.chat_state = StatePanel(chat_page)

        # Tóm tắt
        self.summary_title = QLabel("")
        self.summary_title.setObjectName("ViewTitle")
        self.summary_title.setWordWrap(True)
        self.summary_refresh_btn = QPushButton("Viết lại tóm tắt")
        self.summary_refresh_btn.setToolTip("Tạo lại bản tóm tắt và 3 câu hỏi gợi ý từ đầu")
        self.summary_label = QLabel("")
        self.summary_label.setObjectName("Summary")
        self.summary_label.setWordWrap(True)
        self.summary_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.summary_question_buttons = []
        summary_page = QWidget()
        summary = QVBoxLayout(summary_page)
        summary.setContentsMargins(SPACE.xl, SPACE.lg, SPACE.xl, SPACE.lg)
        summary.setSpacing(SPACE.md)
        summary_head = QHBoxLayout()
        summary_head.addWidget(self.summary_title, 1)
        summary_head.addWidget(self.summary_refresh_btn)
        summary.addLayout(summary_head)
        summary.addWidget(self.summary_label)
        summary.addWidget(_section("Hỏi tiếp từ tóm tắt"))
        for _index in range(3):
            button = QPushButton()
            button.setObjectName("Suggestion")
            button.hide()
            self.summary_question_buttons.append(button)
            summary.addWidget(button)
        summary.addStretch(1)
        self.summary_state = StatePanel(_scroll(summary_page))

        # Quiz và thẻ: StudyPane giữ logic, hai trang của nó vào hai tab.
        self.study_pane = StudyPane(self)
        self.study_pane.hide()
        self.quiz_btn = QPushButton("Tạo quiz")
        self.quiz_btn.setObjectName("Primary")
        self.cards_btn = QPushButton("Tạo thẻ")
        self.cards_btn.setObjectName("Primary")
        self.quiz_doc = QLabel("")
        self.quiz_doc.setObjectName("Muted")
        self.cards_doc = QLabel("")
        self.cards_doc.setObjectName("Muted")
        self.quiz_state = StatePanel(_scroll(self.study_pane.quiz_page))
        self.cards_state = StatePanel(_scroll(self.study_pane.cards_page))
        quiz_view = _with_header("Quiz", self.quiz_doc, self.quiz_btn, self.quiz_state)
        cards_view = _with_header("Flashcard", self.cards_doc, self.cards_btn, self.cards_state)

        # Học cùng trợ lý (C2): Đo → Kế hoạch → Dạy → Luyện, máy trạng thái chạy ở luồng hỏi.
        self.tutor_pane = TutorPane()
        self.tutor_doc = QLabel("")
        self.tutor_doc.setObjectName("Muted")
        self.tutor_btn = QPushButton("Bắt đầu buổi học")
        self.tutor_btn.setObjectName("Primary")
        self.tutor_btn.setEnabled(False)
        self.tutor_cancel_btn = QPushButton("Hủy")
        self.tutor_cancel_btn.setToolTip("Dừng việc trợ lý đang soạn. Buổi học về đúng chỗ trước đó")
        self.tutor_cancel_btn.hide()
        tutor_actions = QWidget()
        tutor_row = QHBoxLayout(tutor_actions)
        tutor_row.setContentsMargins(0, 0, 0, 0)
        tutor_row.setSpacing(SPACE.sm)
        tutor_row.addWidget(self.tutor_cancel_btn)
        tutor_row.addWidget(self.tutor_btn)
        self.tutor_state = StatePanel(_scroll(self.tutor_pane))
        self.tutor_state.set_empty("Chưa chọn tài liệu",
                                   "Chọn một tài liệu ở thanh bên trái để học cùng trợ lý.")
        tutor_view = _with_header("Học cùng trợ lý", self.tutor_doc, tutor_actions,
                                  self.tutor_state)

        self.tabs.addTab(self.chat_state, "Hỏi đáp")
        self.tabs.addTab(self.summary_state, "Tóm tắt")
        self.tabs.addTab(quiz_view, "Quiz")
        self.tabs.addTab(cards_view, "Flashcard")
        self.tabs.addTab(tutor_view, "Học cùng trợ lý")

        self.panel_btn = _tool("Ẩn hoặc hiện panel nguồn")
        self.panel_btn.setCheckable(True)
        self.panel_btn.setChecked(True)
        self.theme_btn = _tool("Đổi giao diện sáng/tối")
        corner = QWidget()
        corner_row = QHBoxLayout(corner)
        corner_row.setContentsMargins(0, 0, SPACE.sm, 0)
        corner_row.addWidget(self.theme_btn)
        corner_row.addWidget(self.panel_btn)
        self.tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)

    def _build_right_panel(self) -> None:
        self.right_panel = QFrame()
        self.right_panel.setObjectName("RightPanel")
        self.right_panel.setMinimumWidth(300)
        self.citations = WrappingList()
        self.citations.setAccessibleName("Trích dẫn của câu trả lời")
        self.citations.setCursor(Qt.CursorShape.PointingHandCursor)
        self.citations_empty = QLabel("Câu trả lời có trích dẫn sẽ hiện nguồn ở đây. "
                                      "Bấm một nguồn để mở đúng trang.")
        self.citations_empty.setObjectName("Muted")
        self.citations_empty.setWordWrap(True)
        self.pdf_pane = PdfPane()
        top = QWidget()
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(SPACE.md, SPACE.md, SPACE.md, SPACE.sm)
        top_layout.setSpacing(SPACE.sm)
        top_layout.addWidget(_section("Nguồn"))
        top_layout.addWidget(self.citations_empty)
        top_layout.addWidget(self.citations, 1)
        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(top)
        split.addWidget(self.pdf_pane)
        split.setSizes([200, 560])
        layout = QVBoxLayout(self.right_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)

    def _build_status_bar(self) -> None:
        self.status = QLabel("Sẵn sàng.")
        self.status.setWordWrap(True)
        self.model_label = QLabel(f"Model: {Path(config.LLM_PATH).stem}")
        self.device_label = QLabel("Thiết bị: chưa khởi động")
        self.timing_label = QLabel("Câu trả lời cuối: chưa có")
        bar = self.statusBar()
        bar.setSizeGripEnabled(False)
        bar.addWidget(self.status, 1)
        for label in (self.model_label, self.device_label, self.timing_label):
            bar.addPermanentWidget(label)

    # ---------- Nối signal ----------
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
        if hasattr(self.ask_worker, "warmup_done"):
            self.ask_worker.warmup_done.connect(self._on_warmup)
            self.ask_worker.device_ready.connect(self._on_device)
        if hasattr(self.ask_worker, "brief_ready"):
            self.summarize_requested.connect(self.ask_worker.summarize)
            if hasattr(self.ask_worker, "resummarize"):
                self.resummarize_requested.connect(self.ask_worker.resummarize)
            else:
                self.resummarize_requested.connect(self.ask_worker.summarize)
            self.ask_worker.brief_ready.connect(self._show_brief)
        if hasattr(self.ask_worker, "quiz_ready"):
            self.quiz_requested.connect(self.ask_worker.make_quiz)
            self.cards_requested.connect(self.ask_worker.make_cards)
            self.ask_worker.quiz_ready.connect(self._on_quiz)
            self.ask_worker.cards_ready.connect(self._on_cards)
            self.ask_worker.study_progress.connect(self._on_study_progress)
        if hasattr(self.ask_worker, "set_language"):
            self.language_changed.connect(self.ask_worker.set_language)
        if hasattr(self.ask_worker, "set_document_ids"):
            self.selected_sources_changed.connect(self.ask_worker.set_document_ids)
        if hasattr(self.ask_worker, "tutor_ready"):
            self.tutor_start_requested.connect(self.ask_worker.tutor_start)
            self.tutor_answer_requested.connect(self.ask_worker.tutor_answer)
            self.tutor_resume_requested.connect(self.ask_worker.tutor_resume)
            self.tutor_next_requested.connect(self.ask_worker.tutor_next)
            self.tutor_confirm_requested.connect(self.ask_worker.tutor_confirm)
            self.ask_worker.tutor_ready.connect(self._on_tutor)
            self.ask_worker.tutor_step.connect(self._on_tutor_step)

    def _wire_ui(self) -> None:
        self.new_notebook_btn.clicked.connect(self._new_notebook)
        self.delete_notebook_btn.clicked.connect(self._delete_notebook)
        self.add_pdf_btn.clicked.connect(self._add_pdf)
        self.delete_doc_btn.clicked.connect(self._delete_document)
        self.quiz_btn.clicked.connect(self._request_quiz)
        self.tutor_btn.clicked.connect(self._request_tutor)
        self.tutor_cancel_btn.clicked.connect(self._cancel_tutor)
        self.tutor_pane.resume_requested.connect(self._resume_tutor)
        self.tutor_pane.start_requested.connect(lambda _goal: self._request_tutor())
        self.tutor_pane.answer_chosen.connect(self._tutor_answer)
        self.tutor_pane.next_requested.connect(self._tutor_next)
        self.tutor_pane.plan_confirmed.connect(self._tutor_confirm)
        self.tutor_pane.source_requested.connect(self._show_tutor_source)
        self.tutor_state.action_clicked.connect(self._request_tutor)
        self.cards_btn.clicked.connect(self._request_cards)
        self.study_pane.source_requested.connect(self._show_study_source)
        self.study_pane.card_rated.connect(self._rate_card)
        self.documents.itemClicked.connect(self._load_saved_study)
        self.documents.currentItemChanged.connect(self._on_document_changed)
        self.documents.itemChanged.connect(self._on_document_check_changed)
        self.ask_btn.clicked.connect(self._ask)
        self.cancel_btn.clicked.connect(self._cancel)
        self.theme_btn.clicked.connect(self._toggle_theme)
        self.panel_btn.toggled.connect(self.right_panel.setVisible)
        self.question.returnPressed.connect(self._ask)
        self.notebook_box.currentIndexChanged.connect(self._refresh_documents)
        self.lang_box.currentIndexChanged.connect(self._on_language_changed)
        self.citations.itemClicked.connect(self._open_citation)
        self.chat.citation_clicked.connect(self._open_citation_by_marker)
        for index, button in enumerate(self.suggest_buttons):
            button.clicked.connect(lambda _checked=False, n=index: self._ask_suggestion(n))
        for button in self.summary_question_buttons:
            button.clicked.connect(lambda _checked=False, b=button: self._ask_text(b.text()))
        self.chat_state.action_clicked.connect(self._empty_action)
        self.summary_state.action_clicked.connect(self._request_summary)
        self.summary_refresh_btn.clicked.connect(self._request_resummary)
        self.quiz_state.action_clicked.connect(self._request_quiz)
        self.cards_state.action_clicked.connect(self._request_cards)

    # ---------- Tiện ích công khai (test và scripts/ui_smoke.py dùng) ----------
    def show_view(self, name: str) -> None:
        self.tabs.setCurrentIndex(VIEWS.index(name))

    def current_view(self) -> str:
        return VIEWS[self.tabs.currentIndex()]

    def apply_theme_name(self, name: str) -> None:
        self._theme = apply_theme(self, name)

    def on_palette_changed(self, p: Palette) -> None:
        """theme.apply_theme gọi hàm này: vẽ lại icon và khung chat theo màu mới."""
        self._palette = p
        self.chat.set_palette(p)
        self.new_notebook_btn.setIcon(icon("folder-plus", p.text))
        self.delete_notebook_btn.setIcon(icon("trash-2", p.muted))
        self.add_pdf_btn.setIcon(icon("file-plus", p.text))
        self.delete_doc_btn.setIcon(icon("trash-2", p.danger))
        self.ask_btn.setIcon(icon("send", p.accent_text))
        self.cancel_btn.setIcon(icon("square", p.text))
        self.panel_btn.setIcon(icon("panel-right", p.text))
        self.theme_btn.setIcon(icon("sun" if p.name == "dark" else "moon", p.text))
        self.quiz_btn.setIcon(icon("list-checks", p.accent_text))
        self.cards_btn.setIcon(icon("layers", p.accent_text))
        self.tutor_btn.setIcon(icon("graduation-cap", p.accent_text))
        self.tutor_cancel_btn.setIcon(icon("square", p.text))
        self.summary_refresh_btn.setIcon(icon("refresh-cw", p.text))
        self.tutor_pane.source_btn.setIcon(icon("book-open", p.text))
        for index, name in enumerate(("message-square", "file-text", "list-checks", "layers",
                                      "graduation-cap")):
            self.tabs.setTabIcon(index, icon(name, p.muted))
        if self.notebook_box.count():
            self._refresh_documents()  # dòng phụ của tài liệu vẽ bằng màu token
            if self.current_view() == "tutor" and self.tutor_pane.snapshot.get("lesson"):
                self._show_tutor_source()   # vẽ lại danh sách đã đổ nguồn chat vào panel phải

    # ---------- Hành động của người dùng ----------
    def output_language(self) -> str:
        return str(self.lang_box.currentData() or "vi")

    def checked_document_ids(self) -> list[int]:
        ids: list[int] = []
        for index in range(self.documents.count()):
            item = self.documents.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                doc_id = item.data(Qt.ItemDataRole.UserRole)
                if doc_id is not None:
                    ids.append(int(doc_id))
        return ids

    def _emit_selected_sources(self) -> None:
        total = self.documents.count()
        checked = self.checked_document_ids()
        payload = None if (total == 0 or len(checked) == total) else checked
        self.selected_sources_changed.emit(payload)

    def _on_document_check_changed(self, item: QListWidgetItem) -> None:
        doc_id = item.data(Qt.ItemDataRole.UserRole)
        if doc_id is not None:
            if item.checkState() == Qt.CheckState.Checked:
                self._unchecked_docs.discard(int(doc_id))
            else:
                self._unchecked_docs.add(int(doc_id))
        self._emit_selected_sources()

    def _on_language_changed(self) -> None:
        lang = self.output_language()
        QSettings("StudyAssistant", "StudyAssistant").setValue("output_language", lang)
        self.language_changed.emit(lang)
        document_id = self._selected_document()
        if document_id is not None:
            brief = db.get_brief(self.conn, int(document_id), lang=lang)
            if is_valid_brief(brief, lang=lang):
                self._show_brief(brief)
            else:
                self._brief_doc = None
                self.summary_state.set_empty(
                    "Chưa có tóm tắt",
                    "Chưa có bản tóm tắt theo ngôn ngữ vừa chọn. Bấm Viết lại tóm tắt để tạo.",
                    "Viết lại tóm tắt",
                )

    def current_notebook(self) -> int | None:
        return self.notebook_box.currentData()

    def _new_notebook(self):
        name, ok = QInputDialog.getText(self, "Notebook mới", "Tên notebook:")
        if ok and name.strip():
            nb_id = db.create_notebook(self.conn, name.strip())
            self._refresh_notebooks(select=nb_id)

    def _delete_notebook(self, confirm: bool = True):
        nb_id = self.current_notebook()
        if nb_id is None or self._ingesting:
            return
        if confirm and QMessageBox.question(
            self, "Xoá notebook",
            f"Xoá notebook \"{self.notebook_box.currentText()}\" cùng mọi tài liệu, lịch sử "
            "hỏi đáp, quiz và thẻ của nó? File gốc trên máy không bị xoá.",
        ) != QMessageBox.StandardButton.Yes:
            return
        service.delete_notebook(self.conn, nb_id)
        self.status.setText("Đã xoá notebook.")
        self._refresh_notebooks()

    def _add_pdf(self):
        if self.current_notebook() is None:
            self.status.setText("Hãy tạo notebook trước.")
            self._new_notebook()
            if self.current_notebook() is None:
                return
        pattern = " ".join(f"*{item}" for item in supported_suffixes())
        path, _ = QFileDialog.getOpenFileName(self, "Chọn tài liệu", "", f"Tài liệu ({pattern})")
        if path:
            self.start_ingest(path)

    def start_ingest(self, path: str) -> None:
        # Không khóa nút Hỏi: nạp và hỏi là hai luồng.
        self._ingesting = True
        self.add_pdf_btn.setEnabled(False)
        self.delete_doc_btn.setEnabled(False)
        self.ingest_label.setText(f"Đang nạp {Path(path).name}")
        self.ingest_label.show()
        self.ingest_bar.setValue(0)
        self.ingest_bar.show()
        self.status.setText("Đang nạp tài liệu...")
        self.ingest_requested.emit(self.current_notebook(), path)

    def _delete_document(self, confirm: bool = True):
        document_id = self._selected_document()
        if document_id is None or self._ingesting:
            return
        title = self.documents.currentItem().text()
        if confirm and QMessageBox.question(
            self, "Xoá tài liệu",
            f"Xoá \"{title}\" khỏi notebook? Tóm tắt, quiz và thẻ của tài liệu này cũng bị xoá. "
            "File gốc trên máy không bị xoá.",
        ) != QMessageBox.StandardButton.Yes:
            return
        removed = service.delete_document(self.conn, self.current_notebook(), int(document_id))
        self.status.setText(f"Đã xoá tài liệu ({removed} đoạn).")
        self._refresh_documents()

    def _empty_action(self):
        if self.current_notebook() is None:
            self._new_notebook()
        else:
            self._add_pdf()

    def _show_brief(self, brief: dict):
        self.summary_refresh_btn.setEnabled(self._selected_document() is not None)
        if brief.get("error"):
            self.summary_state.set_error(f"Không viết được tóm tắt: {brief['error']}", retry=True)
            self.summary_label.setText("")
            return
        questions = brief.get("questions") or []
        self.summary_label.setText(brief.get("summary") or "")
        has_any = False
        for index in range(3):
            raw_q = questions[index] if index < len(questions) else ""
            text = clean_question(raw_q) if raw_q else ""
            for buttons in (self.suggest_buttons, self.summary_question_buttons):
                buttons[index].setText(text)
                buttons[index].setVisible(bool(text))
            has_any = has_any or bool(text)
        self.suggest_label.setVisible(has_any)
        if brief.get("summary"):
            self.summary_state.show_content()
        else:
            self.summary_state.set_empty(
                "Chưa có tóm tắt", "Model chưa trả về tóm tắt hợp lệ cho tài liệu này.",
                "Viết lại tóm tắt")

    def _ask_suggestion(self, index: int):
        self._ask_text(self.suggest_buttons[index].text())

    def _ask_text(self, text: str):
        self.question.setText(text)
        self.show_view("chat")
        self._ask()

    def _selected_document(self) -> int | None:
        item = self.documents.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _selected_title(self) -> str:
        item = self.documents.currentItem()
        if item is None:
            return ""
        return item.data(Qt.ItemDataRole.UserRole + 1) or item.text()

    def _request_summary(self):
        document_id = self._selected_document()
        if document_id is None:
            return
        self.summary_refresh_btn.setEnabled(False)
        self.summary_state.set_loading(f"Đang viết tóm tắt cho {self._selected_title()}...")
        self.summarize_requested.emit(int(document_id))

    def _request_resummary(self):
        document_id = self._selected_document()
        if document_id is None:
            return
        self.summary_refresh_btn.setEnabled(False)
        self.summary_state.set_loading(f"Đang viết lại tóm tắt cho {self._selected_title()}...")
        self.resummarize_requested.emit(int(document_id))

    def _request_quiz(self):
        document_id = self._selected_document()
        if document_id is None:
            self.status.setText("Hãy chọn một tài liệu.")
            return
        self.show_view("quiz")
        self.quiz_state.set_loading(
            f"Đang tạo quiz từ {self._selected_title()}. Mỗi mục mất vài giây tới vài chục giây tùy máy.")
        self.status.setText("Đang tạo quiz...")
        self.quiz_btn.setEnabled(False)
        self.quiz_requested.emit(int(document_id), 4)

    def _request_cards(self):
        document_id = self._selected_document()
        if document_id is None:
            self.status.setText("Hãy chọn một tài liệu.")
            return
        self.show_view("cards")
        self.cards_state.set_loading(
            f"Đang tạo thẻ từ {self._selected_title()}. Mỗi mục mất vài giây tới vài chục giây tùy máy.")
        self.status.setText("Đang tạo thẻ...")
        self.cards_btn.setEnabled(False)
        self.cards_requested.emit(int(document_id), 6)

    # ---------- Học cùng trợ lý ----------
    def _request_tutor(self):
        document_id = self._selected_document()
        if document_id is None:
            self.status.setText("Hãy chọn một tài liệu.")
            return
        self.show_view("tutor")
        self.tutor_btn.setEnabled(False)
        self.tutor_cancel_btn.setEnabled(True)
        self.tutor_cancel_btn.show()
        self.tutor_state.set_loading(
            f"Đang đọc {self._selected_title()} để rút ý chính và soạn câu đo. "
            "Mỗi bước mất vài giây tới vài chục giây tùy máy.")
        self.status.setText("Đang chuẩn bị buổi học...")
        self.tutor_start_requested.emit(int(document_id), self.tutor_pane.goal.text().strip())

    def _reset_tutor(self, document_id: int) -> None:
        # Đổi giao diện sáng/tối cũng vẽ lại danh sách tài liệu và chọn lại đúng tài liệu cũ.
        # Khi đó không được xoá buổi học đang dở.
        if document_id == self._tutor_doc:
            return
        self._tutor_doc = document_id
        self.tutor_btn.setText("Bắt đầu buổi học")
        session = tutor_store.load_session(self.conn, document_id)
        self.tutor_pane.reset(_tutor_hint(session, self.conn, document_id),
                              bool(session and session.get("state")))
        self.tutor_state.show_content()

    def _tutor_answer(self, choice: int):
        self.tutor_answer_requested.emit(int(choice), self.tutor_pane.thought_text())

    def _tutor_busy(self, text: str) -> None:
        self.tutor_state.set_loading(text)
        self.tutor_cancel_btn.setEnabled(True)
        self.tutor_cancel_btn.show()

    def _tutor_next(self):
        # Sang ý mới hoặc vào pha Luyện thì model phải viết, nên hiện trạng thái đang làm.
        if self.tutor_pane.snapshot.get("phase") in ("teach", "probe", "practice"):
            self._tutor_busy("Đang chuẩn bị bước tiếp theo...")
        self.tutor_next_requested.emit()

    def _tutor_confirm(self, selected: list):
        self._tutor_busy(f"Đang soạn lời giảng cho {len(selected)} ý...")
        self.tutor_confirm_requested.emit(list(selected))

    def _resume_tutor(self):
        document_id = self._selected_document()
        if document_id is not None:
            self.tutor_resume_requested.emit(int(document_id))

    def _cancel_tutor(self):
        """Dừng giữa hai lần gọi model. Lần gọi đang chạy (vài giây tới vài chục giây) phải xong
        rồi máy trạng thái mới hoàn tác, nên nút tắt đi và status báo đang hủy."""
        self.tutor_cancel_btn.setEnabled(False)
        self.status.setText("Đang hủy, chờ lần soạn hiện tại xong...")
        if self.tutor_state.state == "loading":
            self.tutor_state.loading_text.setText("Đang hủy, chờ lần soạn hiện tại xong...")
        self.ask_worker.request_cancel()

    def _on_tutor_step(self, text: str):
        if self.tutor_state.state == "loading":
            self.tutor_state.loading_text.setText(f"{text}...")
        self.status.setText(f"{text}...")

    def _on_tutor(self, snap: dict):
        self.tutor_cancel_btn.hide()
        self.tutor_btn.setEnabled(self._selected_document() is not None)
        self.tutor_btn.setText("Bắt đầu lại" if snap["phase"] not in ("idle", "done")
                               else "Bắt đầu buổi học")
        if snap["document_id"] is not None and snap["document_id"] != self._selected_document():
            return  # người học đã chọn tài liệu khác trong lúc chờ
        self.tutor_pane.render(snap)
        self.tutor_state.show_content()
        lesson = snap.get("lesson")
        if lesson and (snap.get("resumed") or (snap.get("feedback") is None and snap["step"] == 1)):
            self._show_tutor_source()
        names = {"idle": "Sẵn sàng.", "probe": "Trả lời vài câu đo.",
                 "plan": "Duyệt lộ trình.", "teach": "Đang học.", "practice": "Đang luyện.",
                 "done": "Xong buổi học."}
        self.status.setText(snap.get("notice") or names[snap["phase"]])

    def _show_tutor_source(self):
        """Đưa nguồn của lời giảng vào panel phải, tô đúng cụm căn cứ như trích dẫn hỏi đáp."""
        lesson = self.tutor_pane.snapshot.get("lesson")
        if not lesson:
            return
        sources = db.get_sources(self.conn, lesson["chunk_ids"])
        self.citations.clear()
        for chunk_id in lesson["chunk_ids"]:
            src = sources.get(chunk_id)
            if src is None:
                continue
            self._add_citation_item(
                citation_caption(path=src.path, title=src.document_title, locator=src.locator,
                                 page_start=src.page_start, page_end=src.page_end),
                src.path, src.page_start, lesson["citation"], citation_tip(src.chunk_id))
        self._update_citations_hint()
        if self.citations.count():
            self.citations.setCurrentRow(0)
            self._open_citation(self.citations.item(0))

    def _load_saved_study(self, _item=None):
        document_id = self._selected_document()
        if document_id is None:
            return
        quiz = db.latest_study_set(self.conn, int(document_id), "quiz")
        if quiz:
            self.study_pane.show_quiz(quiz)
            self.quiz_state.show_content()
        cards = db.latest_study_set(self.conn, int(document_id), "cards")
        if cards:
            self.study_pane.show_cards(cards)
            self.cards_state.show_content()

    def _on_document_changed(self, current, _previous=None):
        has_doc = current is not None
        self.delete_doc_btn.setEnabled(has_doc and not self._ingesting)
        self.quiz_btn.setEnabled(has_doc)
        self.cards_btn.setEnabled(has_doc)
        self.tutor_btn.setEnabled(has_doc)
        self.summary_refresh_btn.setEnabled(has_doc)
        title = self._selected_title()
        for label in (self.quiz_doc, self.cards_doc, self.tutor_doc):
            label.setText(f"Từ: {title}" if has_doc else "")
        if not has_doc:
            for state in (self.summary_state, self.quiz_state, self.cards_state, self.tutor_state):
                state.set_empty("Chưa chọn tài liệu",
                                "Chọn một tài liệu ở thanh bên trái để xem phần này.")
            return
        document_id = int(self._selected_document())
        self._reset_tutor(document_id)
        self.summary_title.setText(title)
        lang = self.output_language()
        brief = db.get_brief(self.conn, document_id, lang=lang)
        if is_valid_brief(brief, lang=lang):
            self._show_brief(brief)
        elif self._brief_doc != document_id:
            self.summary_state.set_empty(
                "Chưa có tóm tắt",
                "Tóm tắt và ba câu hỏi gợi ý được viết ngay sau khi nạp tài liệu.",
                "Viết lại tóm tắt")
        if not db.latest_study_set(self.conn, document_id, "quiz"):
            self.quiz_state.set_empty("Chưa có quiz",
                                      "Bấm Tạo quiz để có câu trắc nghiệm bám đúng chữ trong "
                                      "tài liệu, có chấm điểm.")
        if not db.latest_study_set(self.conn, document_id, "cards"):
            self.cards_state.set_empty("Chưa có thẻ",
                                       "Bấm Tạo thẻ để có flashcard thuật ngữ và nghĩa, "
                                       "bấm Lật thẻ để xem mặt sau.")
        self._load_saved_study()

    def _ask(self):
        q = self.question.text().strip()
        if not q or self.current_notebook() is None:
            return
        self.error_banner.hide()
        self.chat.begin_user(q)
        self.citations.clear()
        self._update_citations_hint()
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
        if message.startswith(("Không", "Chưa")):
            self.device_label.setText("Thiết bị: chưa có model")

    def _on_device(self, label: str):
        self.device_label.setText(f"Thiết bị: {label}")
        self.device_label.setToolTip(label)

    def _on_progress(self, pct: int, message: str):
        self.status.setText(f"{pct}% {message}")
        self.ingest_bar.setValue(int(pct))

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
            line = timing_line(answer.stats)
            if line:
                self.timing_label.setText(f"Câu trả lời cuối: {line}")
        self._update_citations_hint()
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
        self._ingesting = False
        self.ingest_bar.hide()
        self.ingest_label.hide()
        if result.get("cancelled"):
            self.status.setText(result.get("reason", "Đã hủy nạp tài liệu."))
        elif result.get("skipped"):
            self.status.setText(result["reason"])
        else:
            unit = UNIT.get(result.get("kind", "pdf"), "phần")
            self.status.setText(f"Đã nạp {result['pages']} {unit}, {result['chunks']} đoạn.")
        self.add_pdf_btn.setEnabled(True)
        document_id = result.get("document_id")
        self._refresh_documents(select_document=document_id)
        if document_id and not result.get("cancelled") and not result.get("skipped"):
            self._brief_doc = int(document_id)
            self.summary_state.set_loading("Đang viết tóm tắt và ba câu hỏi gợi ý...")
            self.summarize_requested.emit(int(document_id))

    def _on_study_progress(self, kind: str, done: int, total: int):
        state = self.quiz_state if kind == "quiz" else self.cards_state
        noun = "câu" if kind == "quiz" else "thẻ"
        if state.state == "loading":
            state.loading_text.setText(f"Đã có {done}/{total} {noun} bám đúng tài liệu. "
                                       "Đang viết tiếp...")
        self.status.setText(f"Đã có {done}/{total} {noun}...")

    def _on_quiz(self, items):
        self.quiz_btn.setEnabled(self._selected_document() is not None)
        self.study_pane.show_quiz(items or [])
        if items:
            self.quiz_state.show_content()
            self.status.setText(f"Đã tạo {len(items)} câu quiz.")
        else:
            self.quiz_state.set_empty(
                "Không có câu nào bám đúng tài liệu",
                "Model trả về câu không trích được nguyên văn từ tài liệu nên app đã bỏ. "
                "Thử tạo lại.", "Tạo lại")
            self.status.setText("Quiz trống.")

    def _on_cards(self, cards):
        self.cards_btn.setEnabled(self._selected_document() is not None)
        self.study_pane.show_cards(cards or [])
        if cards:
            self.cards_state.show_content()
            self.status.setText(f"Đã tạo {len(cards)} thẻ.")
        else:
            self.cards_state.set_empty(
                "Không có thẻ nào bám đúng tài liệu",
                "Model trả về thẻ không trích được nguyên văn từ tài liệu nên app đã bỏ. "
                "Thử tạo lại.", "Tạo lại")
            self.status.setText("Không có thẻ.")

    def _show_study_source(self, item: dict) -> None:
        """Mở đúng đoạn/trang nguồn cho câu quiz hoặc flashcard đang xem."""
        document_id = self._selected_document()
        if document_id is None or not isinstance(item, dict):
            return
        chunk_id = item.get("chunk_id")
        src = None
        if chunk_id:
            src = db.get_sources(self.conn, [int(chunk_id)]).get(int(chunk_id))
        if src is None:
            cite = " ".join(str(item.get("citation", "")).split()).casefold()
            if len(cite) >= 8:
                rows = self.conn.execute(
                    "SELECT id, text FROM chunks WHERE document_id = ? ORDER BY ord",
                    (int(document_id),),
                ).fetchall()
                for row in rows:
                    if cite in " ".join(str(row["text"]).split()).casefold():
                        src = db.get_sources(self.conn, [int(row["id"])]).get(int(row["id"]))
                        break
        if src is None:
            self.status.setText("Không tìm thấy đoạn nguồn của mục này.")
            return
        caption = citation_caption(
            path=src.path, title=src.document_title, locator=src.locator,
            page_start=src.page_start, page_end=src.page_end,
        )
        quote = str(item.get("citation") or src.text)
        self._show_source_location(
            caption, src.path, src.page_start, quote, page_end=src.page_end,
        )

    def _rate_card(self, card_index: int, quality: int) -> None:
        """Chấm mức nhớ SM-2 trực tiếp từ tab Flashcard (dùng chung bảng srs_items)."""
        document_id = self._selected_document()
        if document_id is None:
            return
        latest = db.latest_study_set_row(self.conn, int(document_id), "cards")
        if latest is None:
            return
        study_set_id, _cards = latest
        today = dt.date.today()
        tutor_store.sync_srs(self.conn, int(document_id), today)
        row = self.conn.execute(
            "SELECT id, ease, interval, reps FROM srs_items"
            " WHERE study_set_id = ? AND item_index = ?",
            (study_set_id, card_index),
        ).fetchone()
        if row is None:
            return
        updated = srs.review(
            srs.Review(row["ease"], row["interval"], row["reps"]),
            int(quality),
            today,
        )
        tutor_store.save_review(self.conn, int(row["id"]), updated)
        msg = f"Đã lưu SM-2: ôn lại sau {updated.interval} ngày (ease {updated.ease})."
        self.study_pane.set_card_review_status(msg)
        self.status.setText(msg)

    def _on_failed(self, message: str):
        """Lỗi hiện ngay tại chỗ đang làm, không bật hộp thoại chặn màn hình."""
        self.status.setText(message)
        self.ask_btn.setEnabled(True)
        self.add_pdf_btn.setEnabled(True)
        if "quiz" in message:
            self.quiz_btn.setEnabled(True)
            self.quiz_state.set_error(message, retry=True)
        elif "trợ lý" in message:
            self.tutor_btn.setEnabled(True)
            self.tutor_cancel_btn.hide()
            self.tutor_state.set_error(message, retry=True)
        elif "thẻ" in message:
            self.cards_btn.setEnabled(True)
            self.cards_state.set_error(message, retry=True)
        elif "nạp" in message:
            self._ingesting = False
            self.ingest_bar.hide()
            self.ingest_label.setText(message)
            self.ingest_label.show()
            self._refresh_documents()
        else:
            self._streaming = False
            self.error_banner.setText(message)
            self.error_banner.show()

    def _open_citation(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole) or ""
        page = item.data(Qt.ItemDataRole.UserRole + 1)
        quote = item.data(Qt.ItemDataRole.UserRole + 2) or ""
        page_end = item.data(Qt.ItemDataRole.UserRole + 4)
        self._show_source_location(item.text(), str(path), page, quote, page_end=page_end)

    def _show_source_location(
        self,
        caption: str,
        path: str,
        page,
        quote: str,
        *,
        page_end: int | None = None,
    ) -> None:
        if not self.right_panel.isVisible():
            self.panel_btn.setChecked(True)
        # File gốc đã bị dời hoặc xoá thì hiện chữ của đoạn, không để lỗi làm hỏng vòng sự kiện.
        if str(path).lower().endswith(".pdf") and page and Path(path).is_file():
            self.pdf_pane.open_at(str(path), int(page), quote, page_end=page_end)
        else:
            self.pdf_pane.show_text(caption, quote)

    def _open_citation_by_marker(self, marker: int) -> None:
        """Mở đúng nguồn khi người học bấm [k] ngay trong khung chat."""
        for index in range(self.citations.count()):
            item = self.citations.item(index)
            if item.data(Qt.ItemDataRole.UserRole + 3) == marker:
                self.citations.setCurrentItem(item)
                self._open_citation(item)
                return
        nb_id = self.current_notebook()
        if nb_id is not None:
            rows = db.list_messages(self.conn, nb_id)
            for row in reversed(rows):
                if row["role"] == "assistant" and row["citations_json"] not in ("", "[]"):
                    for raw in json.loads(row["citations_json"]):
                        if raw.get("marker") == marker:
                            caption = citation_caption(
                                path=raw.get("path", ""),
                                title=raw.get("title", ""),
                                locator=raw.get("locator", ""),
                                page_start=raw.get("page_start") or 1,
                                page_end=raw.get("page_end"),
                            )
                            self._show_source_location(
                                caption,
                                raw.get("path", ""),
                                raw.get("page_start"),
                                raw.get("quote", ""),
                                page_end=raw.get("page_end"),
                            )
                            return
        self.status.setText(f"Không tìm thấy nguồn [{marker}] trong danh sách hiện tại.")

    def _fill_citations(self, sources) -> None:
        self.citations.clear()
        for src in sources:
            self._add_citation_item(
                citation_caption(
                    path=src.path, title=src.document_title, locator=src.locator,
                    page_start=src.page_start, page_end=src.page_end,
                ),
                src.path, src.page_start, src.text, citation_tip(src.chunk_id),
                marker=src.marker, page_end=src.page_end,
            )

    def _add_citation_item(
        self,
        text: str,
        path: str,
        page,
        quote: str,
        tip: str = "",
        *,
        marker: int | None = None,
        page_end: int | None = None,
    ) -> None:
        # Giữ item.text() là caption thuần để tương thích test cũ; chỉ hiện [k] trong nhãn HTML.
        display = (
            f"<b style='color:{self._palette.accent}'>[{marker}]</b> {html.escape(text)}"
            if marker
            else ""
        )
        item = self.citations.add_wrapped(text, tip, display)
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setData(Qt.ItemDataRole.UserRole + 1, page)
        item.setData(Qt.ItemDataRole.UserRole + 2, quote)
        item.setData(Qt.ItemDataRole.UserRole + 3, marker)
        item.setData(Qt.ItemDataRole.UserRole + 4, page_end)

    def _update_citations_hint(self) -> None:
        self.citations_empty.setVisible(self.citations.count() == 0)

    def _reload_history(self) -> None:
        if self._streaming or self.current_notebook() is None:
            return
        rows = db.list_messages(self.conn, self.current_notebook())
        self.chat.load_rows(rows)
        self.citations.clear()
        for row in reversed(rows):
            if row["role"] == "assistant" and row["citations_json"] not in ("", "[]"):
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
                        marker=raw.get("marker"),
                        page_end=raw.get("page_end"),
                    )
                break
        self._update_citations_hint()

    def _refresh_notebooks(self, select: int | None = None):
        self.notebook_box.blockSignals(True)
        self.notebook_box.clear()
        for nb_id, name in db.list_notebooks(self.conn):
            self.notebook_box.addItem(name, nb_id)
        if select is not None:
            self.notebook_box.setCurrentIndex(self.notebook_box.findData(select))
        self.notebook_box.blockSignals(False)
        self.delete_notebook_btn.setEnabled(self.notebook_box.count() > 0)
        self._refresh_documents()

    def _refresh_documents(self, _index=None, select_document: int | None = None):
        keep = select_document or self._selected_document()
        # clear() tạm bỏ chọn tài liệu và đưa mọi tab về "Chưa chọn tài liệu". Nhớ trạng thái
        # tab trợ lý để trả lại nếu vẫn là tài liệu cũ (đổi sáng/tối, nạp xong tài liệu khác).
        tutor_saved = (self.tutor_state.state, self.tutor_state.loading_text.text())
        self.documents.blockSignals(True)
        self.documents.clear()
        docs = []
        if self.current_notebook() is not None:
            docs = db.list_documents(self.conn, self.current_notebook())
        p = self._palette
        selected_item = None
        for d in docs:
            unit = UNIT.get(d["kind"], "phần")
            status = STATUS_TEXT.get(d["status"], d["status"])
            color = p.danger if d["status"] == "error" else p.muted
            display = (f"{html.escape(d['title'])}<br><span style='color:{color}; "
                       f"font-size:{FONT.caption}pt'>{d['n_pages']} {unit} · {status}</span>")
            item = self.documents.add_wrapped(f"{d['title']} ({d['n_pages']} {unit})",
                                              d["path"], display)
            item.setData(Qt.ItemDataRole.UserRole, d["id"])
            item.setData(Qt.ItemDataRole.UserRole + 1, d["title"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Unchecked
                if d["id"] in self._unchecked_docs
                else Qt.CheckState.Checked
            )
            label = self.documents.itemWidget(item)
            if label is not None:
                self.documents._fit(item, label)
            if keep is not None and d["id"] == keep:
                selected_item = item
        self.documents.blockSignals(False)
        if selected_item is not None:
            self.documents.setCurrentItem(selected_item)
        self.docs_empty.setVisible(not docs)
        self.documents.setVisible(bool(docs))
        self._emit_selected_sources()
        if self._tutor_doc is not None and self._selected_document() == self._tutor_doc:
            if tutor_saved[0] == "loading":
                self.tutor_state.set_loading(tutor_saved[1])
            elif tutor_saved[0] == "content":
                self.tutor_state.show_content()
        if self.documents.currentItem() is None:
            self._on_document_changed(None)
        if self.current_notebook() is None:
            self.chat_state.set_empty("Chưa có notebook",
                                      "Notebook gom tài liệu của một môn học. Tạo một notebook "
                                      "rồi thêm giáo trình hoặc bài giảng.", "Tạo notebook")
        elif not docs:
            self.chat_state.set_empty("Notebook chưa có tài liệu",
                                      "Thêm PDF, DOCX hoặc PPTX. App đọc, chia đoạn và lập chỉ "
                                      "mục ngay trên máy, không gửi lên mạng.", "Thêm tài liệu")
        else:
            self.chat_state.show_content()
        self._reload_history()

    def closeEvent(self, event):
        self.pdf_pane.cleanup_temp()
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


def _tutor_hint(session: dict | None, conn=None, document_id: int | None = None) -> str:
    if not session or session["phase"] in ("idle", "done"):
        return ""
    names = {"probe": "Đo", "plan": "Kế hoạch", "teach": "Dạy", "practice": "Luyện"}
    where = f"Buổi trước dừng ở pha {names.get(session['phase'], session['phase'])}"
    if session.get("concept_id") is not None and conn is not None:
        for concept in tutor_store.list_concepts(conn, document_id):
            if concept["id"] == session["concept_id"]:
                where += f", ý \u201c{concept['name']}\u201d"
    pending = session.get("pending")
    if pending:
        where += f", đang chờ câu: {pending['text'][:80]}"
    if session.get("state"):
        return where + ". Bấm Tiếp tục để quay lại đúng chỗ đó, hoặc Bắt đầu buổi học để làm lại từ đầu."
    return where + ". Buổi này lưu từ bản cũ nên chưa khôi phục được; bắt đầu lại sẽ dùng các ý đã rút."


def _scroll(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(widget)
    return area


def _with_header(title: str, subtitle: QLabel, action: QWidget, body: QWidget) -> QWidget:
    view = QWidget()
    layout = QVBoxLayout(view)
    layout.setContentsMargins(SPACE.xl, SPACE.lg, SPACE.xl, SPACE.lg)
    layout.setSpacing(SPACE.md)
    head = QHBoxLayout()
    name = QLabel(title)
    name.setObjectName("ViewTitle")
    head.addWidget(name)
    head.addWidget(subtitle, 1)
    head.addWidget(action)
    layout.addLayout(head)
    layout.addWidget(body, 1)
    return view
