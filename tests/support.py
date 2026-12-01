"""Tạo file mẫu. Font Noto để chữ Việt trong PDF không mất dấu lúc test."""

from pathlib import Path

import pymupdf
from docx import Document
from pptx import Presentation

FONT = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"


def write_pdf(path: Path, pages: list[str]) -> Path:
    """Mỗi tiếng một dòng trên trang đủ cao.

    insert_text một dòng dài bị cắt khỏi trang, get_text chỉ còn vài từ đầu.
    Test trang và overlap cần đủ số tiếng đã ghi.
    """
    document = pymupdf.open()
    use_font = Path(FONT).is_file()
    for text in pages:
        words = text.split()
        height = max(842, 18 * (len(words) + 4))
        page = document.new_page(width=595, height=height)
        if use_font:
            page.insert_font(fontname="noto", fontfile=FONT)
        y = 36
        for word in words:
            kwargs = {"fontname": "noto", "fontsize": 11} if use_font else {}
            page.insert_text((72, y), word, **kwargs)
            y += 16
    document.save(str(path))
    document.close()
    return path


def write_docx(path: Path, heading: str, paragraph: str) -> Path:
    document = Document()
    document.add_heading(heading, level=1)
    document.add_paragraph(paragraph)
    document.save(str(path))
    return path


def write_pptx(path: Path, title: str, body: str) -> Path:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = title
    slide.placeholders[1].text = body
    presentation.save(str(path))
    return path
