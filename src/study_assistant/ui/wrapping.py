"""Xuống dòng cho danh sách và ô chữ.

QListWidget mặc định kéo thanh ngang khi câu dài. Nhãn con có wordWrap
và thanh ngang bị tắt, nên câu trả lời và trích dẫn nằm trong bề rộng cột.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QSizePolicy, QTextEdit


def wrap_text_edit(editor: QTextEdit) -> None:
    editor.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
    editor.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


class WrappingList(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setUniformItemSizes(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def add_wrapped(self, text: str, tip: str = "", display: str = "") -> QListWidgetItem:
        """text: chữ của mục (test đọc). display: chữ hiển thị, có thể là HTML; trống thì dùng text."""
        item = QListWidgetItem(text)
        # Nhãn con vẽ chữ; chữ của mục để trong suốt, nếu không hai lớp chữ đè lên nhau.
        item.setForeground(QBrush(Qt.GlobalColor.transparent))
        label = QLabel(display or text)
        label.setWordWrap(True)
        # Để click chuột đi thẳng xuống QListWidgetItem thay vì bị QLabel chặn lại.
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        label.setMargin(2)
        if tip:
            item.setToolTip(tip)
            label.setToolTip(tip)
        self.addItem(item)
        self.setItemWidget(item, label)
        self._fit(item, label)
        return item

    def _fit_all(self) -> None:
        for index in range(self.count()):
            item = self.item(index)
            label = self.itemWidget(item)
            if isinstance(label, QLabel):
                self._fit(item, label)

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_all()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_all()

    def _fit(self, item: QListWidgetItem, label: QLabel) -> None:
        margin = 32 if (item.flags() & Qt.ItemFlag.ItemIsUserCheckable) else 8
        width = max(48, self.viewport().width() - margin)
        label.setFixedWidth(width)
        height = label.heightForWidth(width)
        item.setSizeHint(QSize(width, max(height, label.sizeHint().height()) + 8))
