"""Nhãn trích dẫn ngắn cho danh sách.

Tên file đầy đủ và chữ 'document' làm thanh ngang. Người đọc chỉ cần tên file
và vị trí: trang PDF, slide, hoặc mục/đoạn DOCX. Mã chunk nằm ở tooltip.
"""
from pathlib import Path


def short_file_name(path: str = "", title: str = "") -> str:
    raw = (path or title or "tài liệu").replace("\\", "/")
    name = Path(raw).name
    return name or "tài liệu"


def citation_caption(
    *,
    path: str = "",
    title: str = "",
    locator: str = "",
    page_start: int = 1,
    page_end: int | None = None,
) -> str:
    name = short_file_name(path, title)
    end = page_start if page_end is None else page_end
    suffix = Path(path).suffix.lower() if path else ""
    place = (locator or "").replace("document", "").strip(" ·")
    if suffix == ".pptx" or place.startswith("slide"):
        shown = place if place.startswith("slide") else f"slide {page_start}"
        return f"{name} · {shown}"
    if suffix == ".docx" or (place and not place.startswith("trang") and suffix != ".pdf"):
        shown = place or f"đoạn {page_start}"
        return f"{name} · {shown}"
    if page_start == end:
        return f"{name} · trang {page_start}"
    return f"{name} · trang {page_start}–{end}"


def citation_tip(chunk_id: int | None) -> str:
    if not chunk_id:
        return ""
    return f"chunk {chunk_id}"
