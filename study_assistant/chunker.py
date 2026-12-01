"""Cắt tài liệu thành đoạn 450 token, gối 60 token.

Token ở đây là tiếng tách bằng khoảng trắng, không phải token BPE của LLM.
Đếm BPE phải tải tokenizer của model nặng ngay lúc nạp file. Máy 8 GB không
nên giữ model đó chỉ để cắt đoạn.
"""

from __future__ import annotations

from study_assistant.constants import CHUNK_OVERLAP, CHUNK_SIZE
from study_assistant.segment import segment
from study_assistant.types import Block, Chunk


def _syllables(text: str) -> list[str]:
    return [part for part in text.split() if part]


def chunk_blocks(
    blocks: list[Block] | tuple[Block, ...],
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    if overlap < 0 or size <= 0:
        raise ValueError("size phải dương và overlap không âm")
    if overlap >= size:
        raise ValueError("overlap phải nhỏ hơn size, nếu không cửa sổ không tiến")

    tokens: list[str] = []
    pages: list[int | None] = []
    labels: list[str] = []
    for block in blocks:
        words = _syllables(block.text)
        tokens.extend(words)
        pages.extend([block.page] * len(words))
        labels.extend([block.label] * len(words))
    if not tokens:
        return []

    chunks: list[Chunk] = []
    start = 0
    total = len(tokens)
    while start < total:
        end = min(start + size, total)
        # Phần gối chỉ để giữ ngữ cảnh cho câu bị cắt giữa hai đoạn.
        # page_start phải là trang của tiếng MỚI, không phải trang của phần gối.
        # Nếu lấy trang của token đầu đoạn, overlap kéo page_start về trang trước
        # và trích dẫn mở nhầm trang.
        body = start if start == 0 else min(start + overlap, end - 1)
        text = " ".join(tokens[start:end])
        chunks.append(
            Chunk(
                text=text,
                text_seg=" ".join(segment(text)),
                page_start=pages[body],
                page_end=pages[end - 1],
                label=labels[body],
                token_count=end - start,
            )
        )
        if end == total:
            break
        start = end - overlap
    return chunks
