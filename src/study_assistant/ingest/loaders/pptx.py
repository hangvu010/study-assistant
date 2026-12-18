"""Đọc PPTX. Một slide là một đơn vị trích dẫn, đếm từ 1 như lúc chiếu."""
from pathlib import Path

from study_assistant.core.types import Page
from study_assistant.ingest.normalize import normalize_text


def _shape_parts(shape) -> list[str]:
    parts: list[str] = []
    if getattr(shape, "has_text_frame", False):
        text = normalize_text(shape.text_frame.text)
        if text:
            parts.append(text)
    if getattr(shape, "has_table", False):
        rows = []
        for row in shape.table.rows:
            cells = [normalize_text(cell.text).replace("\n", " ") for cell in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            parts.append("\n".join(rows))
    if hasattr(shape, "shapes"):
        for child in shape.shapes:
            parts.extend(_shape_parts(child))
    return parts


def load_pptx(path: Path | str) -> tuple[list[Page], list[str]]:
    from pptx import Presentation

    presentation = Presentation(str(path))
    pages: list[Page] = []
    warnings: list[str] = []
    for index, slide in enumerate(presentation.slides, start=1):
        parts: list[str] = []
        for shape in slide.shapes:
            parts.extend(_shape_parts(shape))
        if slide.has_notes_slide:
            notes = normalize_text(slide.notes_slide.notes_text_frame.text)
            if notes:
                parts.append(notes)
        if not parts:
            warnings.append(f"Slide {index} không có chữ.")
            continue
        pages.append(Page(index, "\n\n".join(parts), f"slide {index}"))
    if not pages:
        raise ValueError("PPTX không có chữ trên slide nào.")
    return pages, warnings
