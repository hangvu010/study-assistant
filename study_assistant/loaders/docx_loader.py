"""Đọc DOCX. Word không có số trang cố định nếu không render, nên trích bằng heading."""

from __future__ import annotations

from pathlib import Path

from study_assistant.types import Block, LoadedDocument


def load_docx(path: Path) -> LoadedDocument:
    from docx import Document

    document = Document(str(path))
    heading = ""
    blocks: list[Block] = []
    paragraph_no = 0
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = paragraph.style.name if paragraph.style is not None else ""
        if style.startswith("Heading"):
            heading = text
        paragraph_no += 1
        # Heading đi cùng số đoạn vì sinh viên cần chỉ đúng mục khi bảo vệ,
        # không chỉ "đoạn 12" của cả file.
        label = f"{heading} · đoạn {paragraph_no}" if heading else f"đoạn {paragraph_no}"
        blocks.append(Block(text=text, page=None, label=label))
    return LoadedDocument(
        path=str(path),
        name=path.name,
        kind="docx",
        blocks=tuple(blocks),
    )
