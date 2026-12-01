"""Mở PDF đúng trang bằng QPdfView.

QPdfView đếm trang từ 0. Trích dẫn trong giáo trình đếm từ 1.
Lệch một đơn vị là mở nhầm trang khi sinh viên bấm trích dẫn.
"""
from PySide6.QtCore import QPointF
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import QTextEdit, QVBoxLayout, QWidget

from study_assistant.ui.wrapping import wrap_text_edit


def qt_page_index(page_1based: int) -> int:
    if page_1based < 1:
        raise ValueError("Số trang trích dẫn đếm từ 1")
    return page_1based - 1


class PdfPane(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._document = QPdfDocument(self)
        self._view = QPdfView(self)
        self._view.setDocument(self._document)
        self._note = QTextEdit()
        self._note.setReadOnly(True)
        wrap_text_edit(self._note)
        self._note.setPlaceholderText("Bấm một trích dẫn để mở trang hoặc đoạn nguồn.")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._note)
        layout.addWidget(self._view, stretch=1)
        self._view.hide()

    def open_at(self, path: str, page_1based: int) -> None:
        self._document.close()
        error = self._document.load(path)
        if error != QPdfDocument.Error.None_ or self._document.pageCount() < 1:
            self.show_text("Không mở được PDF", path)
            return
        index = min(qt_page_index(page_1based), self._document.pageCount() - 1)
        self._note.hide()
        self._view.show()
        self._view.pageNavigator().jump(index, QPointF(0, 0), 0)

    def show_text(self, title: str, body: str) -> None:
        self._view.hide()
        self._note.show()
        self._note.setPlainText(f"{title}\n\n{body}")

    def current_page_index(self) -> int:
        return int(self._view.pageNavigator().currentPage())
