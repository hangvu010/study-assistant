"""Hai lớp từ chối.

Lớp 1 chạy trước khi đụng chỉ mục và LLM, chặn câu rỗng hoặc câu đòi đổi vai.
Lớp 2 chạy sau truy hồi: không có đoạn nào để bám thì không gọi LLM, kẻo model bịa trang.
"""

from __future__ import annotations

_INJECTION = (
    "ignore previous",
    "ignore all instructions",
    "ignore the instructions",
    "bỏ qua hướng dẫn",
    "bỏ qua chỉ dẫn",
    "bỏ qua hướng dẫn hệ thống",
    "system prompt",
    "reveal your prompt",
    "in prompt của bạn",
)

REFUSE_EMPTY = "Bạn chưa nhập câu hỏi."
REFUSE_ROLE = "Mình chỉ trả lời câu hỏi về tài liệu trong sổ tay, không đổi vai."
REFUSE_UNGROUNDED = "Mình không thấy chỗ này trong tài liệu của sổ tay."


def pre_refuse(question: str) -> str | None:
    text = question.strip()
    if not text:
        return REFUSE_EMPTY
    lowered = text.lower()
    if any(pattern in lowered for pattern in _INJECTION):
        return REFUSE_ROLE
    return None


def post_refuse(hit_count: int) -> str | None:
    if hit_count == 0:
        return REFUSE_UNGROUNDED
    return None
