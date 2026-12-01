"""Đọc PPTX. Một slide là một đơn vị trích dẫn, đếm từ 1 như lúc chiếu."""
from pathlib import Path

from study_assistant.core.types import Page


def _shape_text(shape) -> str:
    if not getattr(shape, "has_text_frame", False):
        return ""
    return shape.text_frame.text.strip()


def load_pptx(path: Path | str) -> tuple[list[Page], list[str]]:
    from pptx import Presentation

    presentation = Presentation(str(path))
    pages: list[Page] = []
    warnings: list[str] = []
    for index, slide in enumerate(presentation.slides, start=1):
        parts = [text for shape in slide.shapes if (text := _shape_text(shape))]
        if not parts:
            warnings.append(f"Slide {index} không có chữ.")
            continue
        pages.append(Page(index, "\n\n".join(parts), f"slide {index}"))
    if not pages:
        raise ValueError("PPTX không có chữ trên slide nào.")
    return pages, warnings
