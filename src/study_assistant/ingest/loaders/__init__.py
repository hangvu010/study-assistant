"""Mọi định dạng đi qua load_document để pipeline không rẽ nhánh theo đuôi file."""
from pathlib import Path

from study_assistant.core.types import Page
from study_assistant.ingest.loaders.docx import load_docx
from study_assistant.ingest.loaders.pdf import load_pdf
from study_assistant.ingest.loaders.pptx import load_pptx

_LOADERS = {
    ".pdf": load_pdf,
    ".docx": load_docx,
    ".pptx": load_pptx,
}


def supported_suffixes() -> tuple[str, ...]:
    return tuple(sorted(_LOADERS))


def load_document(path: Path | str) -> tuple[list[Page], list[str]]:
    path = Path(path)
    loader = _LOADERS.get(path.suffix.lower())
    if loader is None:
        raise ValueError(
            f"Chưa đọc được đuôi '{path.suffix}'. Hỗ trợ: {', '.join(supported_suffixes())}"
        )
    return loader(path)
