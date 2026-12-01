"""Tô đoạn được trích trên một bản sao PDF.

File gốc không bị sửa. PyMuPDF search_for tìm hình chữ nhật. Không thấy thì
chỉ giữ trang, không vẽ gì.
"""
from pathlib import Path

import pymupdf


def _needle(quote: str) -> str:
    words = quote.split()
    if not words:
        return ""
    # Câu đầy đủ trong chunk thường không khớp vì xuống dòng trong PDF.
    # Một cụm ngắn ở đầu đoạn vẫn đủ để tô.
    return " ".join(words[:12])


def highlight_copy(source: Path | str, dest: Path | str, page_1based: int, quote: str) -> bool:
    """Ghi dest. Trả về True nếu đã thêm ít nhất một highlight."""
    source_path = Path(source)
    dest_path = Path(dest)
    document = pymupdf.open(source_path)
    found = False
    try:
        if 1 <= page_1based <= document.page_count:
            page = document[page_1based - 1]
            needle = _needle(quote)
            rects = page.search_for(needle) if needle else []
            for rect in rects:
                page.add_highlight_annot(rect)
                found = True
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        document.save(dest_path)
    finally:
        document.close()
    return found
