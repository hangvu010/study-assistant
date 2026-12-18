"""Ngữ pháp GBNF và prompt của chế độ dạy. Prompt tự viết, không lấy từ LearnHarness.

Mỗi lần gọi model chỉ làm một việc hẹp và trả đúng một đối tượng JSON:
- CONCEPT: rút MỘT ý chính từ MỘT đoạn (tên, tóm tắt, cụm nguyên văn, ý tiền đề nếu có).
- EXPLAIN: giải thích MỘT ý từ vài đoạn đã đánh số [1]..[3], kèm cụm nguyên văn làm căn cứ.
- Câu hỏi đo / kiểm tra / luyện dùng lại QUIZ_GBNF của quiz.
"""
import re

from study_assistant.llm.prompts import chatml
from study_assistant.study.brief import extract_json_object
from study_assistant.study.quiz import (
    _COMMON,
    MAX_CHUNK_CHARS,
    grounded,
    matches_language,
    placeholder,
)

_SYSTEM = "Bạn chỉ trả về một đối tượng JSON, không markdown, không giải thích."
MIN_RUN_WORDS = 6        # ít nhất 6 từ liền nhau, bằng cửa sổ 6 từ mà bộ tô PDF dùng để tìm cụm
_LABEL = re.compile(r"^\s*[\w\s]{0,20}:\s*")   # "Nguyên văn: ..." -> bỏ nhãn


def salvage_citation(citation: str, chunks: list[str]) -> str | None:
    """Model 1.7B hay bọc cụm căn cứ ("Nguyên văn: '...'") hoặc bỏ sót một chữ trong ngoặc.

    Lần đo 07/12 trên vi_sample.pdf: cả 4 lời giảng bị loại vì lý do này. Ở đây bỏ nhãn và dấu
    nháy, rồi nếu vẫn chưa khớp thì lấy đoạn DÀI NHẤT gồm ít nhất 6 từ liền nhau thật sự có trong
    tài liệu. Kết quả luôn là chữ có nguyên văn trong đoạn, nên vẫn tô được trên PDF.
    """
    text = " ".join(str(citation).split())
    for candidate in (text, _LABEL.sub("", text, count=1).strip(" '\"\u201c\u201d.")):
        if grounded(candidate, chunks):
            return candidate
    words = _LABEL.sub("", text, count=1).strip(" '\"\u201c\u201d.").split()
    best = None
    for chunk in chunks:
        hay = f" {' '.join(chunk.split()).casefold()} "   # khớp trọn từ, không khớp nửa chữ
        for start in range(len(words)):
            # Mở rộng tới khi không còn khớp; chỉ giữ cụm dài nhất.
            end = start + MIN_RUN_WORDS
            while end <= len(words) and f" {' '.join(words[start:end]).casefold()} " in hay:
                end += 1
            run = words[start:end - 1]
            if len(run) >= MIN_RUN_WORDS and (best is None or len(run) > len(best)):
                best = run
    return " ".join(best) if best else None

CONCEPT_GBNF = (
    r'root ::= "{" ws "\"name\"" ws ":" ws name "," ws "\"summary\"" ws ":" ws long "," ws '
    r'"\"citation\"" ws ":" ws long "," ws "\"prereq\"" ws ":" ws opt ws "}"'
    "\n" r'name ::= "\"" [^"\\\n]{2,60} "\""'
    "\n" r'opt ::= "\"" [^"\\\n]{0,60} "\""' + _COMMON
)

EXPLAIN_GBNF = (
    r'root ::= "{" ws "\"source\"" ws ":" ws [1-3] "," ws "\"citation\"" ws ":" ws long "," ws '
    r'"\"explanation\"" ws ":" ws expl "," ws "\"example\"" ws ":" ws long ws "}"'
    "\n" r'expl ::= "\"" [^"\\\n]{20,700} "\""' + _COMMON
)


def _tutor_lang(lang: str) -> str:
    if lang == "source":
        return "theo đúng ngôn ngữ gốc của đoạn tài liệu trên"
    return "bằng tiếng Việt (giữ nguyên tên nút/thuật ngữ chuyên ngành gốc nếu tài liệu là tiếng Anh)"


def concept_prompt(chunk: str, goal: str, known: list[str], lang: str = "vi") -> str:
    goal_line = f"\nMục tiêu của người học: {goal[:200]}" if goal.strip() else ""
    known_line = ("\nCác ý đã có (đừng lặp lại, nhưng có thể chọn một làm tiền đề): "
                  + " | ".join(known[-8:])) if known else ""
    user = (
        f"Đoạn tài liệu:\n{chunk[:MAX_CHUNK_CHARS]}\n\n"
        f"Rút ra MỘT ý chính cần hiểu trong đoạn trên, {_tutor_lang(lang)}. JSON gồm: "
        "name (tên ý, 2 đến 8 từ), summary (một câu phát biểu chính xác ý đó theo đoạn), "
        "citation (một cụm 8 đến 20 từ chép y hệt từ đoạn minh họa đúng ý name/summary trên, "
        "không thêm nhãn hay dấu nháy), prereq (tên một ý đã có cần hiểu trước, hoặc chuỗi rỗng)."
        + goal_line + known_line
    )
    return chatml(_SYSTEM, user)


def parse_concept(raw: str, chunk: str, lang: str = "vi") -> dict | None:
    data = extract_json_object(raw)
    if not isinstance(data, dict):
        return None
    name, summary = data.get("name"), data.get("summary")
    citation, prereq = data.get("citation"), data.get("prereq", "")
    if not isinstance(name, str) or len(name.strip()) < 2 or placeholder(name):
        return None
    if not isinstance(summary, str) or not summary.strip() or placeholder(summary):
        return None
    if not matches_language(summary, lang):
        return None
    citation = salvage_citation(citation, [chunk]) if isinstance(citation, str) else None
    if citation is None:
        return None
    return {"name": " ".join(name.split()), "summary": summary.strip(),
            "citation": citation,
            "prereqs": [prereq.strip()] if isinstance(prereq, str) and prereq.strip() else []}


MAX_THOUGHT = 400


def clean_thought(text: str) -> str:
    """Chữ người học viết đưa vào prompt: gộp khoảng trắng, bỏ ký tự điều khiển, cắt gọn."""
    flat = "".join(ch if ch.isprintable() else " " for ch in str(text))
    return " ".join(flat.split())[:MAX_THOUGHT]


def explain_prompt(name: str, summary: str, chunks: list[str], previous: str = "",
                   thought: str = "", chosen: str = "", lang: str = "vi") -> str:
    """previous: lời giảng lần trước (khi giảng lại). thought: người học tự giải thích ("nghĩ
    thành lời"). chosen: lựa chọn sai họ vừa bấm. Có thought hoặc chosen thì lời giảng lại phải
    chỉ đúng chỗ hiểu sai đó, vẫn chỉ dựa vào các đoạn."""
    numbered = "\n\n".join(f"[{i}] {text[:900]}" for i, text in enumerate(chunks, start=1))
    extra = ""
    if previous:
        extra += "\nNgười học vừa trả lời sai. Giải thích lại cách khác, ngắn hơn."
    thought = clean_thought(thought)
    if thought:
        extra += (f"\nNgười học viết ra cách hiểu của họ: \u201c{thought}\u201d. "
                  "Hãy nói rõ chỗ nào trong đó chưa đúng theo các đoạn và sửa lại.")
    if chosen:
        extra += f"\nLựa chọn sai họ vừa bấm: \u201c{clean_thought(chosen)[:200]}\u201d."
    user = (
        f"Các đoạn tài liệu:\n{numbered}\n\n"
        f"Giảng cho người mới học ý \"{name}\" ({summary[:200]}), {_tutor_lang(lang)}, "
        "chỉ dựa vào các đoạn trên. JSON gồm: source (số đoạn dùng nhiều nhất), "
        "citation (một cụm 8 đến 20 từ chép y hệt từ đoạn đó, không thêm nhãn hay dấu nháy), explanation (2 đến 4 câu, "
        "một bước một ý, không thêm điều đoạn không nói), example (một ví dụ hoặc so sánh đời thường "
        "ngắn)." + extra
    )
    return chatml(_SYSTEM, user)


def parse_explain(raw: str, chunks: list[str], lang: str = "vi") -> dict | None:
    data = extract_json_object(raw)
    if not isinstance(data, dict):
        return None
    source, citation = data.get("source"), data.get("citation")
    explanation, example = data.get("explanation"), data.get("example", "")
    if isinstance(source, bool) or not isinstance(source, int) or not 1 <= source <= len(chunks):
        return None
    if not isinstance(explanation, str) or len(explanation.strip()) < 20:
        return None
    if not matches_language(explanation, lang):
        return None
    if not isinstance(citation, str):
        return None
    # Căn cứ phải nằm nguyên văn trong đoạn được nêu; nếu model ghi nhầm số đoạn thì tìm đoạn đúng.
    fixed = salvage_citation(citation, [chunks[source - 1]])
    if fixed is None:
        hits = [(i, salvage_citation(citation, [chunk])) for i, chunk in enumerate(chunks, 1)]
        hits = [(i, c) for i, c in hits if c]
        if not hits:
            return None
        source, fixed = hits[0]
    return {"source": source, "citation": fixed,
            "explanation": explanation.strip(),
            "example": example.strip() if isinstance(example, str) else ""}
