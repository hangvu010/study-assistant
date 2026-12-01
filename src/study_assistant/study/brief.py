"""Tóm tắt ngắn và đúng ba câu hỏi gợi ý sau khi nạp tài liệu.

Model nhỏ hay bọc JSON trong chữ thừa. Ta cắt từ dấu ngoặc đầu tới ngoặc cuối
và thử lại một lần. Không gọi mạng. Hàm complete do người gọi đưa vào để test không cần LLM.
"""
import json

from study_assistant.llm.prompts import chatml
from study_assistant.storage import db

_SYSTEM = "Bạn chỉ trả về một đối tượng JSON, không markdown, không giải thích."


def extract_json_object(raw: str) -> dict | None:
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def parse_brief(raw: str) -> dict | None:
    data = extract_json_object(raw)
    if data is None:
        return None
    summary = data.get("summary")
    questions = data.get("questions")
    if not isinstance(summary, str) or not summary.strip():
        return None
    if not isinstance(questions, list) or len(questions) != 3:
        return None
    cleaned = []
    for item in questions:
        if not isinstance(item, str) or not item.strip():
            return None
        cleaned.append(item.strip())
    return {"summary": summary.strip(), "questions": cleaned}


def brief_prompt(chunks: list[str]) -> str:
    body = "\n\n".join(text[:500] for text in chunks[:6])
    user = (
        "Đoạn tài liệu:\n" + body
        + '\n\nViết JSON {"summary": "2 đến 4 câu tiếng Việt", '
        '"questions": ["câu hỏi 1", "câu hỏi 2", "câu hỏi 3"]}.'
    )
    return chatml(_SYSTEM, user)


def build_brief(chunks: list[str], complete, retries: int = 1) -> dict | None:
    if not chunks:
        return None
    prompt = brief_prompt(chunks)
    for _ in range(retries + 1):
        parsed = parse_brief(complete(prompt))
        if parsed is not None:
            return parsed
    return None


def summarize_document(conn, document_id: int, complete) -> dict | None:
    """Dùng bản đã lưu nếu có. Nếu không, gọi complete và ghi SQLite."""
    cached = db.get_brief(conn, document_id)
    if cached is not None:
        return cached
    brief = build_brief(db.chunk_texts(conn, document_id), complete)
    if brief is None:
        return None
    db.save_brief(conn, document_id, brief["summary"], brief["questions"])
    return brief
