"""Prompt tiếng Việt và khuôn ChatML của Qwen3, TẮT chế độ suy nghĩ (thinking).

VÌ SAO tắt thinking: ở chế độ suy nghĩ, Qwen3 viết hàng trăm token "nháp" trước khi trả lời.
Trên máy yếu, việc đó làm người dùng đợi lâu gấp nhiều lần. Qwen3 quy ước: nếu phần trả lời
mở đầu bằng một khối <think></think> RỖNG thì model bỏ qua bước suy nghĩ (giống
enable_thinking=False trong tài liệu của Qwen).
"""
from study_assistant import config

SYSTEM_PROMPT = f"""Bạn là trợ lý học tập. Chỉ trả lời dựa trên các NGUỒN được cung cấp, không dùng hiểu biết bên ngoài.
Quy tắc:
1. Trả lời bằng tiếng Việt, ngắn gọn, đúng trọng tâm câu hỏi.
2. Giữ nguyên tên riêng, thuật ngữ chuyên ngành và tên nút/menu y hệt trong NGUỒN, không tự bịa bước.
3. Nếu câu hỏi hỏi tổng quan hoặc mục lục, liệt kê ngắn gọn các phần chính có trong NGUỒN.
4. Sau mỗi ý, ghi số nguồn đã dùng trong ngoặc vuông, ví dụ [1] hoặc [2].
5. Nếu các nguồn không có thông tin để trả lời, chỉ viết đúng một câu: "{config.REFUSAL_TEXT}\""""


def user_message(
    context: str,
    question: str,
    history: list[tuple[str, str]] | None = None,
) -> str:
    if not history:
        return f"NGUỒN:\n{context}\n\nCÂU HỎI: {question}"
    lines = []
    for role, content in history:
        who = "Người học" if role == "user" else "Trợ lý"
        lines.append(f"{who}: {content}")
    turns = "\n".join(lines)
    return (
        f"NGUỒN:\n{context}\n\n"
        "HỘI THOẠI GẦN ĐÂY (chỉ dùng để hiểu ý câu hỏi nối tiếp; mọi thông tin trả lời vẫn "
        f"phải lấy từ NGUỒN):\n{turns}\n\nCÂU HỎI: {question}"
    )


def chatml(system: str, user: str) -> str:
    """Khuôn hội thoại ChatML mà Qwen được huấn luyện. Dòng cuối là khối think rỗng."""
    return (
        f"<|im_start|>system\n{system}<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        f"<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )
