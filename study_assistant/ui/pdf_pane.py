"""Mở PDF đúng trang bằng QPdfView.

QPdfView đếm trang từ 0. Trích dẫn trong giáo trình đếm từ 1.
Lệch một đơn vị là mở nhầm trang lúc sinh viên bấm trích dẫn.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


def qt_page_index(page_1based: int) -> int:
    if page_1based < 1:
        raise ValueError("Số trang trích dẫn đếm từ 1")
    return page_1based - 1


class PdfPane(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._document = QPdfDocument(self)
        self._view = QPdfView(self)
        self._view.setDocument(self._document)
        self._error = QLabel("Chưa mở trang nào.")
        self._error.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._error)
        layout.addWidget(self._view, stretch=1)
        self._view.hide()

    def open_at(self, path: str, page_1based: int) -> None:
        self._document.close()
        error = self._document.load(path)
        if error != QPdfDocument.Error.None_ or self._document.pageCount() < 1:
            self._view.hide()
            self._error.setText(f"Không mở được PDF:\n{path}")
            self._error.show()
            return
        index = qt_page_index(page_1based)
        last = self._document.pageCount() - 1
        if index > last:
            index = last
        self._error.hide()
        self._view.show()
        self._view.pageNavigator().jump(index, QPointF(0, 0), 0)

    def current_page_index(self) -> int:
        return int(self._view.pageNavigator().currentPage())
