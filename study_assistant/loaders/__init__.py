"""Mọi định dạng đi qua `load_document` để pipeline không rẽ nhánh theo đuôi file."""

from __future__ import annotations

from pathlib import Path

from study_assistant.loaders.docx_loader import load_docx
from study_assistant.loaders.pdf import load_pdf
from study_assistant.loaders.pptx_loader import load_pptx
from study_assistant.paths import normalize_path
from study_assistant.types import LoadedDocument

_LOADERS = {
    ".pdf": ("pdf", load_pdf),
    ".docx": ("docx", load_docx),
    ".pptx": ("pptx", load_pptx),
}


class UnsupportedFile(ValueError):
    pass


def supported_suffixes() -> tuple[str, ...]:
    return tuple(sorted(_LOADERS))


def load_document(path: str | Path) -> LoadedDocument:
    normalized = normalize_path(path)
    if not normalized.is_file():
        raise FileNotFoundError(str(normalized))
    entry = _LOADERS.get(normalized.suffix.lower())
    if entry is None:
        raise UnsupportedFile(
            f"Chưa đọc được '{normalized.suffix}'. Hỗ trợ: {', '.join(supported_suffixes())}"
        )
    return entry[1](normalized)
