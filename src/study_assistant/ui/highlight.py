"""Tô đoạn được trích trên một bản sao PDF.

File gốc không bị sửa. PyMuPDF search_for tìm hình chữ nhật. Không thấy thì
chỉ giữ trang, không vẽ gì.
"""
from pathlib import Path

import pymupdf

WINDOW = 6       # số từ mỗi cụm tìm
MAX_WORDS = 48   # chỉ tô phần đầu đoạn, đủ để mắt thấy chỗ bắt đầu


def _windows(quote: str) -> list[str]:
    """Cắt phần đầu đoạn thành các cụm 6 từ.

    Cụm nào vắt qua chỗ xuống dòng của PDF thì search_for không thấy, nhưng các cụm
    nằm gọn trên một dòng vẫn thấy. Nhờ vậy vẫn tô được vài dòng đầu của đoạn.
    """
    words = quote.split()[:MAX_WORDS]
    return [" ".join(words[i:i + WINDOW]) for i in range(0, len(words), WINDOW)
            if len(words[i:i + WINDOW]) >= 3]


def _needle(quote: str) -> str:
    words = quote.split()
    if not words:
        return ""
    # Câu đầy đủ trong chunk thường không khớp vì xuống dòng trong PDF.
    # Một cụm ngắn ở đầu đoạn vẫn đủ để tô.
    return " ".join(words[:12])


def highlight_copy_range(
    source: Path | str,
    dest: Path | str,
    page_start: int,
    page_end: int | None,
    quote: str,
) -> int | None:
    """Tìm và tô đoạn trích trong khoảng trang page_start..page_end. Trả về số trang 1-based khớp."""
    source_path = Path(source)
    dest_path = Path(dest)
    document = pymupdf.open(source_path)
    matched_page: int | None = None
    try:
        start = max(1, page_start)
        end = min(document.page_count, max(start, page_end or start))
        needle = _needle(quote)
        windows = _windows(quote)
        if document.page_count >= 1 and start <= end:
            # Ưu tiên tìm cụm dài trước trên cả khoảng trang; chưa thấy mới tìm từng cửa sổ 6 từ.
            for pno in range(start, end + 1):
                page = document[pno - 1]
                rects = page.search_for(needle) if needle else []
                if rects:
                    for rect in rects:
                        page.add_highlight_annot(rect)
                    matched_page = pno
                    break
            if matched_page is None and windows:
                for pno in range(start, end + 1):
                    page = document[pno - 1]
                    rects = []
                    for part in windows:
                        rects.extend(page.search_for(part))
                    if rects:
                        for rect in rects:
                            page.add_highlight_annot(rect)
                        matched_page = pno
                        break
        if matched_page is not None:
            # QtPdf (QPdfView) không vẽ annotation, nên trước đây chữ không hề được tô trong app.
            # bake() chuyển highlight thành nội dung trang: trình xem nào cũng thấy màu vàng.
            document.bake()
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        document.save(dest_path)
    finally:
        document.close()
    return matched_page


def highlight_copy(source: Path | str, dest: Path | str, page_1based: int, quote: str) -> bool:
    """Ghi dest. Trả về True nếu đã thêm ít nhất một highlight."""
    return highlight_copy_range(source, dest, page_1based, page_1based, quote) is not None
