"""Tóm tắt ngắn và đúng ba câu hỏi gợi ý sau khi nạp tài liệu.

Model nhỏ hay bọc JSON trong chữ thừa hoặc chép y nguyên chữ mẫu trong prompt.
Ta ép đầu ra bằng ngữ pháp GBNF, lọc bỏ câu mẫu/tiền tố "Câu hỏi 1:", và thử lại.
Không gọi mạng. Hàm complete do người gọi đưa vào để test không cần LLM.
"""
import inspect
import json
import re

from study_assistant.llm.prompts import chatml
from study_assistant.storage import db

_SYSTEM = "Bạn chỉ trả về một đối tượng JSON, không markdown, không giải thích."

# Ngữ pháp GBNF ép đầu ra chỉ có {"summary": "...", "questions": ["...", "...", "..."]}.
BRIEF_GBNF = (
    r'root ::= "{" ws "\"summary\"" ws ":" ws summary "," ws '
    r'"\"questions\"" ws ":" ws questions ws "}"' "\n"
    r'ws ::= [ \n]{0,2}' "\n"
    r'summary ::= "\"" [^"\\\n]{15,700} "\""' "\n"
    r'question ::= "\"" [^"\\\n]{5,180} "\""' "\n"
    r'questions ::= "[" ws question "," ws question "," ws question ws "]"'
)

_SUMMARY_PLACEHOLDERS = {
    "2 đến 4 câu tiếng việt",
    "2-4 câu tiếng việt",
    "tóm tắt 2 đến 4 câu",
    "tóm tắt 2 đến 4 câu tiếng việt",
    "tóm tắt ngắn gọn",
    "tóm tắt nội dung chính",
    "tóm tắt tài liệu",
}
_QUESTION_PLACEHOLDERS = {
    "câu hỏi 1",
    "câu hỏi 2",
    "câu hỏi 3",
    "câu hỏi",
    "question 1",
    "question 2",
    "question 3",
}
_QUESTION_PREFIX = re.compile(r"^(?:câu\s*hỏi|question)\s*\d+\s*[:.)\-]\s*", re.IGNORECASE)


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


def is_placeholder_summary(text: str) -> bool:
    """Nhận biết khi model 1.7B chép lại dòng hướng dẫn thay vì tóm tắt thật."""
    cleaned = str(text).strip()
    if not cleaned:
        return True
    if cleaned.startswith("<") and cleaned.endswith(">"):
        return True
    norm = " ".join(cleaned.split()).casefold().strip(" .?:")
    if norm in _SUMMARY_PLACEHOLDERS:
        return True
    return len(norm) <= 45 and "câu tiếng việt" in norm


def clean_question(text: str) -> str:
    """Bỏ tiền tố thừa kiểu 'Câu hỏi 1: ' và gộp khoảng trắng."""
    stripped = _QUESTION_PREFIX.sub("", str(text).strip())
    return " ".join(stripped.split())


def is_placeholder_question(text: str) -> bool:
    cleaned = str(text).strip()
    if not cleaned:
        return True
    if cleaned.startswith("<") and cleaned.endswith(">"):
        return True
    norm = " ".join(cleaned.split()).casefold().strip(" .?:")
    return norm in _QUESTION_PLACEHOLDERS


def is_valid_brief(brief: dict | None, lang: str = "vi") -> bool:
    """Kiểm tra bản tóm tắt (kể cả bản lưu cũ trong CSDL) có phải nội dung thật không."""
    from study_assistant.study.quiz import matches_language

    if not isinstance(brief, dict):
        return False
    summary = brief.get("summary")
    questions = brief.get("questions")
    if not isinstance(summary, str) or is_placeholder_summary(summary):
        return False
    if not matches_language(summary, lang):
        return False
    if not isinstance(questions, list) or len(questions) != 3:
        return False
    cleaned = []
    for item in questions:
        if not isinstance(item, str):
            return False
        q = clean_question(item)
        if is_placeholder_question(q) or not matches_language(q, lang):
            return False
        cleaned.append(q)
    return len({q.casefold() for q in cleaned}) == 3


def parse_brief(raw: str, lang: str = "vi") -> dict | None:
    from study_assistant.study.quiz import matches_language

    data = extract_json_object(raw)
    if data is None:
        return None
    summary = data.get("summary")
    questions = data.get("questions")
    if not isinstance(summary, str) or is_placeholder_summary(summary):
        return None
    if not matches_language(summary, lang):
        return None
    if not isinstance(questions, list) or len(questions) != 3:
        return None
    cleaned = []
    for item in questions:
        if not isinstance(item, str):
            return None
        q = clean_question(item)
        if is_placeholder_question(q) or not matches_language(q, lang):
            return None
        cleaned.append(q)
    if len({q.casefold() for q in cleaned}) != 3:
        return None
    return {"summary": " ".join(summary.split()), "questions": cleaned}


def brief_prompt(chunks: list[str], lang: str = "vi") -> str:
    """Lấy tối đa 6 đoạn rải đều từ đầu đến cuối tài liệu; không ghi chữ mẫu dễ bị chép lại."""
    from study_assistant.study.quiz import spread_order

    indices = sorted(spread_order(len(chunks), 6)[:6])
    body = "\n\n".join(chunks[i][:500] for i in indices)
    lang_note = (
        "theo đúng ngôn ngữ gốc của tài liệu"
        if lang == "source"
        else "bằng tiếng Việt"
    )
    user = (
        "Các đoạn tiêu biểu của tài liệu:\n" + body
        + f"\n\nHãy viết một đối tượng JSON {lang_note} gồm đúng 2 khóa:\n"
        f"- summary: tóm tắt nội dung chính thật sự của tài liệu trên trong 2 đến 4 câu ({lang_note}).\n"
        f"- questions: danh sách đúng 3 câu hỏi gợi ý khác nhau bám sát tài liệu ({lang_note}), "
        "không ghi số thứ tự như Câu hỏi 1 ở đầu."
    )
    return chatml(_SYSTEM, user)


def _invoke(complete, prompt: str, grammar: str) -> str:
    """Gọi complete, truyền grammar nếu hàm nhận tham số grammar (tương thích test cũ)."""
    try:
        params = inspect.signature(complete).parameters
    except (TypeError, ValueError):
        return complete(prompt)
    if "grammar" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return complete(prompt, grammar=grammar)
    return complete(prompt)


def build_brief(chunks: list[str], complete, retries: int = 2, lang: str = "vi") -> dict | None:
    if not chunks:
        return None
    prompt = brief_prompt(chunks, lang=lang)
    for _ in range(retries + 1):
        parsed = parse_brief(_invoke(complete, prompt, BRIEF_GBNF), lang=lang)
        if parsed is not None:
            return parsed
    return None


def summarize_document(
    conn, document_id: int, complete, *, force: bool = False, lang: str = "vi",
) -> dict | None:
    """Dùng bản đã lưu theo ngôn ngữ nếu hợp lệ (trừ khi force=True). Nếu không, tạo và lưu SQLite."""
    if not force:
        cached = db.get_brief(conn, document_id, lang=lang)
        if is_valid_brief(cached, lang=lang):
            return {
                "summary": " ".join(cached["summary"].split()),
                "questions": [clean_question(q) for q in cached["questions"]],
            }
    brief = build_brief(db.chunk_texts(conn, document_id, limit=None), complete, lang=lang)
    if brief is None:
        return None
    db.save_brief(conn, document_id, brief["summary"], brief["questions"], lang=lang)
    return brief
