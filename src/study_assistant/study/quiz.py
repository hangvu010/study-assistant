"""Quiz và flashcard bám đúng chữ trong chunk.

Cách sinh (06/12/2026): mỗi lần gọi model chỉ xin MỘT mục từ MỘT đoạn, rải đều khắp tài liệu.
Model 1.7B xin một lúc 4 câu thì hay ra thiếu. Mỗi mục được kiểm: JSON đúng lược đồ
(ép bằng ngữ pháp GBNF của llama.cpp), citation nằm nguyên văn trong chính đoạn đó,
không chép chữ mẫu, không trùng mục đã có. Lặp đến khi đủ N hoặc chạm trần số lần gọi.

complete(prompt, grammar=None) -> str do người gọi đưa vào, nên test không cần LLM.
Không gọi mạng.
"""
import random
import re
from collections.abc import Callable

from study_assistant.llm.prompts import chatml
from study_assistant.study.brief import extract_json_object

MAX_CHUNK_CHARS = 1500   # phần đầu mỗi đoạn đưa cho model
MIN_CHUNK_CHARS = 60     # đoạn quá ngắn (tiêu đề, số trang) không đáng hỏi
ATTEMPTS_PER_ITEM = 3    # trần số lần gọi model = 3N + 2 (còn dừng sớm khi tài liệu cạn ý)
LANGUAGES = ("vi", "source")

# Ngữ pháp GBNF: đặt question/front/back TRƯỚC citation để đoạn trích tiếng Anh không kéo model
# trôi sang tiếng Anh khi đang chọn chế độ tiếng Việt.
# {1,N} giới hạn độ dài chuỗi, tránh model lặp vô hạn.
_COMMON = r"""
ws ::= [ \n]{0,2}
short ::= "\"" [^"\\\n]{1,120} "\""
long ::= "\"" [^"\\\n]{1,300} "\""
choices ::= "[" ws short "," ws short "," ws short "," ws short ws "]"
"""

QUIZ_GBNF = (
    r'root ::= "{" ws "\"question\"" ws ":" ws long "," ws '
    r'"\"choices\"" ws ":" ws choices "," ws "\"answer\"" ws ":" ws [0-3] "," ws '
    r'"\"explanation\"" ws ":" ws long "," ws "\"citation\"" ws ":" ws long ws "}"' + _COMMON
)
CARD_GBNF = (
    r'root ::= "{" ws "\"front\"" ws ":" ws short "," ws '
    r'"\"back\"" ws ":" ws long "," ws "\"citation\"" ws ":" ws long ws "}"' + _COMMON
)

_SYSTEM = "Bạn chỉ trả về một đối tượng JSON, không markdown, không giải thích."
_VI_CHARS = re.compile(
    r"[áàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ]",
    re.IGNORECASE,
)
_EN_WORDS = {
    "the", "is", "are", "what", "which", "how", "that", "with", "from", "this",
    "for", "and", "to", "of", "in", "allows", "used", "can", "will", "let", "us",
}
_CHOICE_LETTER_NOTE = re.compile(
    r"(?:(?:do\s*đó|vì\s*vậy)[,\s]*)?(?:đáp\s*án|câu\s*trả\s*lời)\s*đúng\s*là\s*[A-Da-d]"
    r"(?:\s*(?:vì|do)\b|\s*[.,:;])?"
    r"|(?:đáp\s*án|lựa\s*chọn)\s*[A-Da-d]\s*(?:là\s*)?(?:đúng|chính\s*xác)(?:\s*(?:vì|do)\b|\s*[.,:;])?"
    r"|chọn\s*[A-Da-d]\s*(?:là\s*)?(?:đúng|chính\s*xác)(?:\s*(?:vì|do)\b|\s*[.,:;])?"
    r"|(?:do\s*đó|vì\s*vậy)[,\s]*[A-Da-d]\s*là\s*(?:đáp\s*án\s*)?đúng[.,:;]?"
    r"|(?:therefore[,\s]*)?(?:the\s+)?correct\s+answer\s+is\s+[A-Da-d]\.?",
    re.IGNORECASE,
)


# Chữ mẫu trong prompt. Model nhỏ hay chép y nguyên khuôn mẫu thay vì viết câu thật
# (lần chạy ui_smoke 06/12 ra câu "câu hỏi" với bốn lựa chọn "a", "b", "c", "d").
PLACEHOLDERS = {"câu hỏi", "a", "b", "c", "d", "vì sao", "thuật ngữ", "nghĩa ngắn"}


_LETTER_PREFIX = re.compile(r"^\(?[A-Da-d1-4][.):]\s+")


def strip_label(choice: str) -> str:
    """Model hay viết "A. nội dung". App tự xáo và đánh số, nên bỏ nhãn chữ cái ở đầu."""
    return _LETTER_PREFIX.sub("", choice.strip())


def placeholder(text: str) -> bool:
    cleaned = str(text).strip()
    if cleaned.startswith("<") and cleaned.endswith(">"):
        return True  # còn nguyên chỗ trống trong ngoặc nhọn của prompt
    return " ".join(str(text).split()).casefold().strip(" .?:") in PLACEHOLDERS


def grounded(citation: str, chunks: list[str]) -> bool:
    needle = " ".join(str(citation).split()).casefold()
    if len(needle) < 8:
        return False
    return any(needle in " ".join(chunk.split()).casefold() for chunk in chunks)


def clean_explanation(text: str) -> str:
    """Bỏ cụm 'đáp án đúng là B' vì app sẽ xáo vị trí 4 lựa chọn."""
    raw = str(text).strip()
    if not _CHOICE_LETTER_NOTE.search(raw):
        return raw
    cleaned = _CHOICE_LETTER_NOTE.sub("", raw).strip()
    cleaned = " ".join(cleaned.split()).strip(" ,;:")
    return cleaned or "Giải thích theo đoạn trích trong tài liệu."


def matches_language(text: str, lang: str = "vi") -> bool:
    """Ở chế độ tiếng Việt, loại các câu dài bị trôi hoàn toàn sang tiếng Anh."""
    if lang != "vi":
        return True
    if _VI_CHARS.search(text):
        return True
    words = [w.casefold() for w in re.findall(r"[A-Za-z]+", text)]
    return not (len(words) >= 6 and sum(1 for w in words if w in _EN_WORDS) >= 2)


def _quiz_item(item, chunks: list[str], lang: str = "vi") -> dict | None:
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
    if not matches_language(question, lang):
        return None
    if len({choice.strip().casefold() for choice in choices}) != 4:
        return None  # bốn lựa chọn phải khác nhau
    return {
        "question": question.strip(),
        "choices": [strip_label(choice) for choice in choices],
        "answer": answer,
        "explanation": clean_explanation(explanation),
        "citation": " ".join(citation.split()),
    }


def _card_item(item, chunks: list[str], lang: str = "vi") -> dict | None:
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
    if not matches_language(back, lang):
        return None
    return {
        "front": front.strip(),
        "back": back.strip(),
        "citation": " ".join(citation.split()),
    }




def _items_of(raw: str, list_key: str) -> list:
    """Chấp nhận cả {"items": [...]} (kiểu cũ) lẫn một đối tượng đơn (kiểu mới, có ngữ pháp)."""
    data = extract_json_object(raw)
    if data is None:
        return []
    if isinstance(data.get(list_key), list):
        return data[list_key]
    return [data]


def parse_quiz(raw: str, chunks: list[str], n: int, lang: str = "vi") -> list[dict] | None:
    kept = []
    for item in _items_of(raw, "items"):
        parsed = _quiz_item(item, chunks, lang=lang)
        if parsed is not None:
            kept.append(parsed)
        if len(kept) >= n:
            break
    return kept or None


def parse_cards(raw: str, chunks: list[str], n: int, lang: str = "vi") -> list[dict] | None:
    kept = []
    for item in _items_of(raw, "cards"):
        parsed = _card_item(item, chunks, lang=lang)
        if parsed is not None:
            kept.append(parsed)
        if len(kept) >= n:
            break
    return kept or None


def spread_order(count: int, n: int) -> list[int]:
    """Thứ tự đoạn để hỏi: N đoạn cách đều nhau trước, rồi các đoạn còn lại theo thứ tự.

    Nhờ vậy 4 câu quiz của tài liệu 200 đoạn rải khắp tài liệu, không dồn vào vài đoạn đầu.
    """
    if count <= 0:
        return []
    first = list(range(count)) if n >= count else sorted({int((i + 0.5) * count / n)
                                                          for i in range(n)})
    rest = [i for i in range(count) if i not in first]
    return first + rest


def _norm(text: str) -> str:
    return re.sub(r"[^\w\s]", " ", str(text).casefold())


def _words(text: str) -> set[str]:
    return set(_norm(text).split())


def similar(a: str, b: str, threshold: float = 0.8) -> bool:
    """Hai câu coi là trùng nếu giống nhau sau khi bỏ dấu câu, hoặc chung từ trên 80%."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    if " ".join(_norm(a).split()) == " ".join(_norm(b).split()):
        return True
    return len(wa & wb) / len(wa | wb) >= threshold


def shuffle_choices(item: dict) -> dict:
    """Model hay đặt đáp án đúng ở vị trí 0. Xáo lại, giữ nguyên đáp án đúng. Xáo cố định theo câu."""
    order = list(range(4))
    random.Random(item["question"]).shuffle(order)
    return {**item, "choices": [item["choices"][i] for i in order],
            "answer": order.index(item["answer"])}


def sentences_of(chunk: str, min_chars: int = 30) -> list[str]:
    """Các câu đủ dài trong đoạn. Lần hỏi thứ hai trở đi về cùng một đoạn, mỗi lần tập trung
    vào một câu khác, vì model hay lặp lại đúng câu hỏi cũ dù đã được dặn đừng lặp."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", chunk)
    return [" ".join(part.split()) for part in parts if len(part.strip()) >= min_chars]


def _generate(chunks: list[str], n: int, complete, make_prompt, grammar: str, parse,
              key_of, stop: Callable[[], bool] | None, progress, stats: dict | None,
              post=lambda item: item, lang: str = "vi",
              chunk_ids: list[int] | None = None) -> list[dict] | None:
    if chunk_ids is not None:
        pairs = [(cid, text) for cid, text in zip(chunk_ids, chunks) if len(text.strip()) >= MIN_CHUNK_CHARS]
        if not pairs:
            pairs = list(zip(chunk_ids, chunks))
        usable_ids = [cid for cid, _ in pairs]
        usable = [text for _, text in pairs]
    else:
        usable_ids = None
        usable = [text for text in chunks if len(text.strip()) >= MIN_CHUNK_CHARS] or list(chunks)
    if not usable or n < 1:
        return None
    order = spread_order(len(usable), n)
    cap = ATTEMPTS_PER_ITEM * n + 2
    kept: list[dict] = []
    attempts = 0
    visits: dict[int, int] = {}
    misses = 0                       # số lần gọi liên tiếp không thêm được mục nào
    patience = max(6, len(usable) + 2)
    while len(kept) < n and attempts < cap and misses < patience:
        if stop is not None and stop():
            break
        index = order[attempts % len(order)]
        chunk = usable[index]
        seen = visits.get(index, 0)
        visits[index] = seen + 1
        focus = ""
        if seen:                     # lần thứ hai trở đi: buộc model nhìn một câu khác
            options = sentences_of(chunk)
            focus = options[(seen - 1) % len(options)] if options else ""
        avoid = [key_of(item) for item in kept]
        raw = complete(make_prompt(chunk, avoid, focus, lang=lang), grammar=grammar)
        attempts += 1
        added = False
        for item in (parse(raw, [chunk], 1, lang=lang) or []):
            if any(similar(key_of(item), old) for old in avoid):
                continue
            final_item = post(item)
            if usable_ids is not None:
                final_item = {**final_item, "chunk_id": int(usable_ids[index])}
            kept.append(final_item)
            added = True
            if progress is not None:
                progress(len(kept), n)
            break
        misses = 0 if added else misses + 1
    if stats is not None:
        stats.update({"attempts": attempts, "valid": len(kept), "requested": n,
                      "chunks_available": len(usable)})
    return kept or None


def build_quiz(chunks: list[str], n: int, complete, stop=None, progress=None,
               stats: dict | None = None, lang: str = "vi",
               chunk_ids: list[int] | None = None) -> list[dict] | None:
    return _generate(chunks, n, complete, _quiz_prompt, QUIZ_GBNF, parse_quiz,
                     lambda item: item["question"], stop, progress, stats,
                     post=shuffle_choices, lang=lang, chunk_ids=chunk_ids)


def build_cards(chunks: list[str], n: int, complete, stop=None, progress=None,
                stats: dict | None = None, lang: str = "vi",
                chunk_ids: list[int] | None = None) -> list[dict] | None:
    return _generate(chunks, n, complete, _cards_prompt, CARD_GBNF, parse_cards,
                     lambda item: item["front"], stop, progress, stats,
                     lang=lang, chunk_ids=chunk_ids)


def _avoid_text(avoid: list[str]) -> str:
    if not avoid:
        return ""
    return "\nĐã có, đừng lặp lại ý này: " + " | ".join(item[:120] for item in avoid[-6:])


def _focus_text(focus: str) -> str:
    return f"\nHãy hỏi về ý của câu này trong đoạn: {focus[:300]}" if focus else ""


def _lang_instruction(lang: str) -> str:
    if lang == "source":
        return (
            "bằng đúng ngôn ngữ gốc của đoạn tài liệu trên (không dịch sang ngôn ngữ khác)"
        )
    return "bằng tiếng Việt (giữ nguyên tên nút/thuật ngữ chuyên ngành gốc nếu tài liệu là tiếng Anh)"


def _quiz_prompt(chunk: str, avoid: list[str], focus: str = "", lang: str = "vi") -> str:
    user = (
        f"Đoạn tài liệu:\n{chunk[:MAX_CHUNK_CHARS]}\n\n"
        f"Viết MỘT câu hỏi trắc nghiệm về một ý trong đoạn trên, {_lang_instruction(lang)}. "
        "JSON gồm: question, choices (đúng 4 lựa chọn khác nhau, không đánh A B C D), "
        "answer (số 0 đến 3, vị trí của lựa chọn đúng), explanation (giải thích ngắn theo đoạn, "
        "KHÔNG viết chữ cái A/B/C/D), citation (cụm chép NGUYÊN VĂN từ đoạn, ít nhất 8 ký tự). "
        "Chỉ dùng nội dung trong đoạn."
        + _focus_text(focus) + _avoid_text(avoid)
    )
    return chatml(_SYSTEM, user)


def _cards_prompt(chunk: str, avoid: list[str], focus: str = "", lang: str = "vi") -> str:
    user = (
        f"Đoạn tài liệu:\n{chunk[:MAX_CHUNK_CHARS]}\n\n"
        "Viết MỘT thẻ ghi nhớ về một thuật ngữ hoặc khái niệm trong đoạn trên, "
        f"{_lang_instruction(lang)}. "
        "JSON gồm: front (thuật ngữ), back (nghĩa ngắn theo đoạn), "
        "citation (cụm chép NGUYÊN VĂN từ đoạn, ít nhất 8 ký tự). Chỉ dùng nội dung trong đoạn."
        + _focus_text(focus) + _avoid_text(avoid)
    )
    return chatml(_SYSTEM, user)
