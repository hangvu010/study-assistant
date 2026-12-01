"""Sinh một token lúc mở app để câu hỏi đầu không trả tiền khởi động Vulkan.

Lần đo trên máy Vũ Hà: câu Vulkan đầu có total_ms 11,2 giây, các câu sau khoảng 1–5 giây.
Việc này phải đi qua ModelManager để không nạp thêm một LLM thứ hai.
"""
from pathlib import Path

from study_assistant import config
from study_assistant.llm.prompts import chatml

_PROMPT = chatml("Bạn là trợ lý học tập.", ".")


def warm_llm(models, model_path: Path = config.LLM_PATH) -> str:
    if not Path(model_path).exists():
        return "Chưa có file GGUF, bỏ qua khởi động mô hình."
    with models.hold():
        engine = models.get_llm()
        engine.generate(_PROMPT, max_tokens=1)
    note = "Mô hình đã sẵn sàng"
    plan = getattr(engine, "plan", None)
    if plan is not None:
        note += f" ({plan.label})"
    if getattr(engine, "fell_back_to_cpu", False):
        note += ", đã chuyển CPU vì Vulkan lỗi"
    return note + "."
