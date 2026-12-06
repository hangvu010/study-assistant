"""Quiz và flashcard bám đúng chữ trong chunk.

Câu có citation không nằm trong tài liệu thì bị bỏ. JSON hỏng hoặc không còn
câu nào thì thử lại một lần. Không gọi mạng. complete do người gọi đưa vào.
"""
from study_assistant.llm.prompts import chatml
from study_assistant.study.brief import extract_json_object

_SYSTEM = "Bạn chỉ trả về một đối tượng JSON, không markdown, không giải thích."


# Chữ mẫu trong prompt. Model nhỏ hay chép y nguyên khuôn mẫu thay vì viết câu thật
# (lần chạy ui_smoke 06/12 ra câu "câu hỏi" với bốn lựa chọn "a", "b", "c", "d").
PLACEHOLDERS = {"câu hỏi", "a", "b", "c", "d", "vì sao", "thuật ngữ", "nghĩa ngắn"}


def placeholder(text: str) -> bool:
    cleaned = str(text).strip()
    if cleaned.startswith("<") and cleaned.endswith(">"):
        return True  # còn nguyên chỗ trống trong ngoặc nhọn của prompt
    return " ".join(str(text).split()).casefold().strip(" .?:") in PLACEHOLDERS


def grounded(citation: str, chunks: list[str]) -> bool:
    needle = " ".join(str(citation).split()).casefold()
    if len(needle) < 8:
        return False
    return any(needle in chunk.casefold() for chunk in chunks)


def parse_quiz(raw: str, chunks: list[str], n: int) -> list[dict] | None:
    data = extract_json_object(raw)
    if data is None or not isinstance(data.get("items"), list):
        return None
    kept = []
    for item in data["items"]:
        parsed = _quiz_item(item, chunks)
        if parsed is None:
            continue
        kept.append(parsed)
        if len(kept) >= n:
            break
    return kept or None


def parse_cards(raw: str, chunks: list[str], n: int) -> list[dict] | None:
    data = extract_json_object(raw)
    if data is None or not isinstance(data.get("cards"), list):
        return None
    kept = []
    for item in data["cards"]:
        parsed = _card_item(item, chunks)
        if parsed is None:
            continue
        kept.append(parsed)
        if len(kept) >= n:
            break
    return kept or None


def build_quiz(chunks: list[str], n: int, complete, retries: int = 1) -> list[dict] | None:
    if not chunks or n < 1:
        return None
    prompt = _quiz_prompt(chunks, n)
    for _ in range(retries + 1):
        parsed = parse_quiz(complete(prompt), chunks, n)
        if parsed:
            return parsed
    return None


def build_cards(chunks: list[str], n: int, complete, retries: int = 1) -> list[dict] | None:
    if not chunks or n < 1:
        return None
    prompt = _cards_prompt(chunks, n)
    for _ in range(retries + 1):
        parsed = parse_cards(complete(prompt), chunks, n)
        if parsed:
            return parsed
    return None


def _quiz_item(item, chunks: list[str]) -> dict | None:
    if not isinstance(item, dict):
        return None
    question = item.get("question")
    choices = item.get("choices")
    answer = item.get("answer")
    explanation = item.get("explanation")
    citation = item.get("citation")
    if not isinstance(question, str) or not question.strip():
        return None
    if not isinstance(choices, list) or len(choices) != 4:
        return None
    if not all(isinstance(choice, str) and choice.strip() for choice in choices):
        return None
    if isinstance(answer, bool) or not isinstance(answer, int) or not 0 <= answer <= 3:
        return None
    if not isinstance(explanation, str) or not explanation.strip():
        return None
    if not isinstance(citation, str) or not grounded(citation, chunks):
        return None
    if placeholder(question) or any(placeholder(choice) for choice in choices):
        return None
    if len({choice.strip().casefold() for choice in choices}) != 4:
        return None  # bốn lựa chọn phải khác nhau
    return {
        "question": question.strip(),
        "choices": [choice.strip() for choice in choices],
        "answer": answer,
        "explanation": explanation.strip(),
        "citation": " ".join(citation.split()),
    }


def _card_item(item, chunks: list[str]) -> dict | None:
    if not isinstance(item, dict):
        return None
    front = item.get("front")
    back = item.get("back")
    citation = item.get("citation")
    if not isinstance(front, str) or not front.strip():
        return None
    if not isinstance(back, str) or not back.strip():
        return None
    if not isinstance(citation, str) or not grounded(citation, chunks):
        return None
    if placeholder(front) or placeholder(back):
        return None
    return {
        "front": front.strip(),
        "back": back.strip(),
        "citation": " ".join(citation.split()),
    }


def _quiz_prompt(chunks: list[str], n: int) -> str:
    body = "\n\n".join(text[:400] for text in chunks[:8])
    user = (
        f"Tài liệu:\n{body}\n\n"
        f'Viết JSON {{"items": [{{"question": "<câu hỏi về một ý trong tài liệu>", '
        f'"choices": ["<lựa chọn 1>", "<lựa chọn 2>", "<lựa chọn 3>", "<lựa chọn 4>"], '
        f'"answer": 0, "explanation": "<vì sao đáp án đúng>", '
        f'"citation": "cụm nguyên văn trong tài liệu, ít nhất 8 ký tự"}}]}} '
        f"với đúng {n} câu. Thay mọi chỗ trong ngoặc nhọn bằng nội dung thật lấy từ tài liệu. "
        f"Bốn lựa chọn khác nhau, chỉ một lựa chọn đúng. answer là số từ 0 đến 3. Chỉ JSON."
    )
    return chatml(_SYSTEM, user)


def _cards_prompt(chunks: list[str], n: int) -> str:
    body = "\n\n".join(text[:400] for text in chunks[:8])
    user = (
        f"Tài liệu:\n{body}\n\n"
        f'Viết JSON {{"cards": [{{"front": "<thuật ngữ trong tài liệu>", '
        f'"back": "<nghĩa ngắn theo tài liệu>", '
        f'"citation": "cụm nguyên văn trong tài liệu, ít nhất 8 ký tự"}}]}} '
        f"với đúng {n} thẻ. Thay mọi chỗ trong ngoặc nhọn bằng nội dung thật. Chỉ JSON."
    )
    return chatml(_SYSTEM, user)
