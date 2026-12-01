"""Các bản ghi đi giữa loader, chỉ mục và giao diện."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Block:
    """Một đơn vị nguồn trước khi cắt đoạn.

    `page` là số trang PDF hoặc số slide, đếm từ 1. DOCX không có trang ổn định
    nên để None và trích bằng heading + số đoạn.
    """

    text: str
    page: int | None
    label: str


@dataclass(frozen=True)
class Chunk:
    text: str
    text_seg: str
    page_start: int | None
    page_end: int | None
    label: str
    token_count: int


@dataclass(frozen=True)
class LoadedDocument:
    path: str
    name: str
    kind: str
    blocks: tuple[Block, ...]


@dataclass(frozen=True)
class Citation:
    chunk_id: int
    path: str
    name: str
    kind: str
    page: int | None
    label: str
    quote: str


@dataclass(frozen=True)
class Answer:
    text: str
    citations: tuple[Citation, ...]
    refused: bool
    layer: int | None = None
    cancelled: bool = False


@dataclass(frozen=True)
class ScoredId:
    chunk_id: int
    score: float
