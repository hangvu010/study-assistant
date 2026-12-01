"""Đọc PPTX. Một slide là một đơn vị trích dẫn, đếm từ 1 như lúc chiếu."""

from __future__ import annotations

from pathlib import Path

from study_assistant.types import Block, LoadedDocument


def _shape_text(shape) -> str:
    if not getattr(shape, "has_text_frame", False):
        return ""
    return shape.text_frame.text.strip()


def load_pptx(path: Path) -> LoadedDocument:
    from pptx import Presentation

    presentation = Presentation(str(path))
    blocks: list[Block] = []
    for index, slide in enumerate(presentation.slides, start=1):
        parts = [text for shape in slide.shapes if (text := _shape_text(shape))]
        if not parts:
            continue
        blocks.append(Block(text="\n".join(parts), page=index, label=f"slide {index}"))
    return LoadedDocument(
        path=str(path),
        name=path.name,
        kind="pptx",
        blocks=tuple(blocks),
    )
