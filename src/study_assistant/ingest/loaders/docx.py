"""Đọc DOCX. Word không có số trang ổn định nếu không render, nên trích bằng heading và số đoạn."""
from pathlib import Path

from study_assistant.core.types import Page
from study_assistant.ingest.normalize import normalize_text


def load_docx(path: Path | str) -> tuple[list[Page], list[str]]:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    pages: list[Page] = []
    warnings: list[str] = []
    heading = ""
    number = 0
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            paragraph = Paragraph(child, document)
            text = normalize_text(paragraph.text)
            if not text:
                continue
            style = paragraph.style.name if paragraph.style is not None else ""
            if style.startswith("Heading"):
                heading = text
            number += 1
            # Sinh viên cần chỉ đúng mục, không chỉ "đoạn 12" của cả file.
            label = f"{heading} · đoạn {number}" if heading else f"đoạn {number}"
            pages.append(Page(number, text, label))
        elif child.tag == qn("w:tbl"):
            table = Table(child, document)
            rows_text = []
            for row in table.rows:
                cells = [normalize_text(cell.text).replace("\n", " ") for cell in row.cells]
                if any(cells):
                    rows_text.append(" | ".join(cells))
            if not rows_text:
                continue
            number += 1
            label = f"{heading} · bảng {number}" if heading else f"bảng {number}"
            pages.append(Page(number, "\n".join(rows_text), label))
    if not pages:
        warnings.append("DOCX không có đoạn chữ.")
    return pages, warnings
