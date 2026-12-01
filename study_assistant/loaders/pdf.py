"""Đọc PDF bằng PyMuPDF. Số trang lấy từ chính trang, không đoán từ text."""

from __future__ import annotations

from pathlib import Path

from study_assistant.types import Block, LoadedDocument


def load_pdf(path: Path) -> LoadedDocument:
    import pymupdf

    document = pymupdf.open(str(path))
    try:
        blocks: list[Block] = []
        for index, page in enumerate(document, start=1):
            text = page.get_text().strip()
            if not text:
                continue
            blocks.append(Block(text=text, page=index, label=f"trang {index}"))
    finally:
        document.close()
    return LoadedDocument(
        path=str(path),
        name=path.name,
        kind="pdf",
        blocks=tuple(blocks),
    )
