"""Khung có bốn trạng thái: trống, đang tải, lỗi, có nội dung.

Mỗi màn hình (hỏi đáp, tóm tắt, quiz, thẻ) bọc nội dung trong StatePanel để người dùng
luôn biết app đang làm gì: chưa có gì, đang chạy, hay hỏng ở đâu. Không có "Oops".
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

EMPTY, LOADING, ERROR, CONTENT = "empty", "loading", "error", "content"


class StatePanel(QStackedWidget):
    action_clicked = Signal()   # nút trong trạng thái trống hoặc lỗi (ví dụ "Thử lại")

    def __init__(self, content: QWidget, parent=None):
        super().__init__(parent)
        self.empty_title = _label("EmptyTitle")
        self.empty_hint = _label("EmptyHint")
        self.empty_action = QPushButton()
        self.empty_action.setObjectName("Primary")
        self.empty_action.hide()
        self.loading_text = _label("Muted")
        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)   # chạy qua lại: không biết trước bao lâu
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedWidth(220)
        self.error_text = _label("ErrorBanner")
        self.error_action = QPushButton("Thử lại")
        self.error_action.hide()
        self._pages = {
            EMPTY: _page(self.empty_title, self.empty_hint, self.empty_action),
            LOADING: _page(self.loading_text, self.loading_bar),
            ERROR: _page(self.error_text, self.error_action),
            CONTENT: content,
        }
        for page in self._pages.values():
            self.addWidget(page)
        self.empty_action.clicked.connect(self.action_clicked)
        self.error_action.clicked.connect(self.action_clicked)
        self.state = CONTENT
        self.setCurrentWidget(content)

    def set_empty(self, title: str, hint: str = "", action: str = "") -> None:
        _set(self.empty_title, title)
        _set(self.empty_hint, hint)
        self.empty_action.setText(action)
        self.empty_action.setVisible(bool(action))
        self._go(EMPTY)

    def set_loading(self, text: str) -> None:
        _set(self.loading_text, text)
        self._go(LOADING)

    def set_error(self, text: str, retry: bool = False) -> None:
        _set(self.error_text, text)
        self.error_action.setVisible(retry)
        self._go(ERROR)

    def show_content(self) -> None:
        self._go(CONTENT)

    def _go(self, state: str) -> None:
        self.state = state
        self.setCurrentWidget(self._pages[state])


def _set(label: QLabel, text: str) -> None:
    """Đặt chữ và giữ đủ chiều cao cho số dòng sau khi xuống dòng (layout căn giữa hay ép thấp)."""
    label.setText(text)
    label.setMinimumHeight(label.heightForWidth(label.width()) if text else 0)


def _label(name: str) -> QLabel:
    label = QLabel()
    label.setObjectName(name)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    # Chiều rộng cố định: nhãn xuống dòng trong layout căn giữa mới tính đúng chiều cao.
    label.setFixedWidth(440)
    return label


def _page(*widgets) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.setSpacing(12)
    layout.addStretch(1)
    for widget in widgets:
        layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignHCenter)
    layout.addStretch(2)
    return page
