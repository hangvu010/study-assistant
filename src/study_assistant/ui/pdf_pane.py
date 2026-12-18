"""Mở PDF đúng trang bằng QPdfView.

Khi có đoạn trích, một bản sao tạm được tô highlight. File người dùng không đổi.
Không tìm thấy chữ thì mở đúng trang của file gốc.

QPdfView đếm trang từ 0. Trích dẫn trong giáo trình đếm từ 1.
Lệch một đơn vị là mở nhầm trang khi sinh viên bấm trích dẫn.
"""
import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF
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
        self._buffer: QBuffer | None = None
        self._temp_dir: Path | None = None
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

    def cleanup_temp(self) -> None:
        """Đóng tài liệu đang mở, giải phóng bộ đệm và dọn thư mục tạm nếu còn."""
        self._document.close()
        if self._buffer is not None:
            self._buffer.close()
            self._buffer = None
        if self._temp_dir is not None:
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None

    def open_at(
        self,
        path: str,
        page_1based: int,
        quote: str = "",
        *,
        page_end: int | None = None,
    ) -> None:
        self.cleanup_temp()
        load_path = path
        target_page = page_1based
        pdf_bytes: bytes | None = None
        if quote:
            folder = Path(tempfile.mkdtemp(prefix="sa-pdf-"))
            try:
                copy = folder / "xem.pdf"
                matched = highlight_copy_range(path, copy, page_1based, page_end, quote)
                if matched is not None:
                    # Đọc vào RAM qua QBuffer để QtPdf không giữ khóa file tạm trên Windows.
                    pdf_bytes = copy.read_bytes()
                    target_page = matched
            finally:
                shutil.rmtree(folder, ignore_errors=True)
        if pdf_bytes is not None:
            buf = QBuffer(self)
            buf.setData(QByteArray(pdf_bytes))
            buf.open(QIODevice.OpenModeFlag.ReadOnly)
            self._buffer = buf
            # Overload load(QIODevice) của PySide6 trả None thay vì Error -> đọc self._document.error().
            self._document.load(buf)
        else:
            self._document.load(load_path)
        error = self._document.error()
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
