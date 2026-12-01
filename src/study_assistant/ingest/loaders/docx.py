"""Đọc DOCX. Word không có số trang ổn định nếu không render, nên trích bằng heading và số đoạn."""
from pathlib import Path

from study_assistant.core.types import Page


def load_docx(path: Path | str) -> tuple[list[Page], list[str]]:
    from docx import Document

    document = Document(str(path))
    pages: list[Page] = []
    warnings: list[str] = []
    heading = ""
    number = 0
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = paragraph.style.name if paragraph.style is not None else ""
        if style.startswith("Heading"):
            heading = text
        number += 1
        # Sinh viên cần chỉ đúng mục, không chỉ "đoạn 12" của cả file.
        label = f"{heading} · đoạn {number}" if heading else f"đoạn {number}"
        pages.append(Page(number, text, label))
    if not pages:
        warnings.append("DOCX không có đoạn chữ.")
    return pages, warnings
