"""Mở PDF đúng trang bằng QPdfView.

Khi có đoạn trích, một bản sao tạm được tô highlight. File người dùng không đổi.
Không tìm thấy chữ thì mở đúng trang của file gốc.

QPdfView đếm trang từ 0. Trích dẫn trong giáo trình đếm từ 1.
Lệch một đơn vị là mở nhầm trang khi sinh viên bấm trích dẫn.
"""
import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import QTextEdit, QVBoxLayout, QWidget

from study_assistant.ui.highlight import highlight_copy_range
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
        self._view.setZoomMode(QPdfView.ZoomMode.FitToWidth)  # vừa bề ngang panel, khỏi cuộn ngang
        self._note = QTextEdit()
        self._note.setReadOnly(True)
        wrap_text_edit(self._note)
        self._note.setPlaceholderText("Bấm một trích dẫn để mở trang hoặc đoạn nguồn.")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._note)
        layout.addWidget(self._view, stretch=1)
        self._view.hide()

    def open_at(
        self,
        path: str,
        page_1based: int,
        quote: str = "",
        *,
        page_end: int | None = None,
    ) -> None:
        load_path = path
        target_page = page_1based
        if quote:
            folder = Path(tempfile.mkdtemp(prefix="sa-pdf-"))
            copy = folder / "xem.pdf"
            matched = highlight_copy_range(path, copy, page_1based, page_end, quote)
            if matched is not None:
                load_path = str(copy)
                target_page = matched
        self._document.close()
        error = self._document.load(load_path)
        if error != QPdfDocument.Error.None_ or self._document.pageCount() < 1:
            self.show_text("Không mở được PDF", path)
            return
        index = min(qt_page_index(target_page), self._document.pageCount() - 1)
        self._note.hide()
        self._view.show()
        self._view.pageNavigator().jump(index, QPointF(0, 0), 0)

    def show_text(self, title: str, body: str) -> None:
        self._view.hide()
        self._note.show()
        self._note.setPlainText(f"{title}\n\n{body}")

    def current_page_index(self) -> int:
        return int(self._view.pageNavigator().currentPage())
