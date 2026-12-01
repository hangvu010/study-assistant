"""Ghép các đoạn tìm được thành phần NGUỒN trong prompt, đánh số [1], [2]...

VÌ SAO đánh số: LLM trích dẫn bằng số [k]; ta tra số k ra đoạn nào, trang mấy
từ danh sách này. Số trang không bao giờ lấy từ chữ LLM tự viết.
VÌ SAO có ngân sách token: prompt + câu trả lời phải lọt trong 4096 token của Qwen.
Đoạn hạng thấp bị bỏ trước; không cắt giữa đoạn.
"""
from collections.abc import Callable

from study_assistant import config
from study_assistant.core.types import Source


def build_context(sources: list[Source], count: Callable[[str], int],
                  budget: int = config.CONTEXT_BUDGET) -> tuple[str, list[Source]]:
    """sources đã xếp từ liên quan nhất. Trả về (chữ ngữ cảnh, các nguồn thật sự được dùng)."""
    blocks, used, total = [], [], 0
    for src in sources:
        marker = len(used) + 1
        block = f"[Nguồn {marker}] ({src.document_title} – {src.page_label()})\n{src.text}"
        n = count(block)
        if total + n > budget:
            continue  # đoạn này quá dài so với chỗ còn lại -> bỏ, thử đoạn sau (ngắn hơn)
        blocks.append(block)
        used.append(Source(
            marker, src.chunk_id, src.document_title, src.page_start, src.page_end, src.text,
            src.path, src.locator,
        ))
        total += n
    return "\n\n".join(blocks), used
