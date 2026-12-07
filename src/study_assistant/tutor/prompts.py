"""Ngữ pháp GBNF và prompt của chế độ dạy. Prompt tự viết, không lấy từ LearnHarness.

Mỗi lần gọi model chỉ làm một việc hẹp và trả đúng một đối tượng JSON:
- CONCEPT: rút MỘT ý chính từ MỘT đoạn (tên, tóm tắt, cụm nguyên văn, ý tiền đề nếu có).
- EXPLAIN: giải thích MỘT ý từ vài đoạn đã đánh số [1]..[3], kèm cụm nguyên văn làm căn cứ.
- Câu hỏi đo / kiểm tra / luyện dùng lại QUIZ_GBNF của quiz.
"""
from study_assistant.llm.prompts import chatml
from study_assistant.study.brief import extract_json_object
from study_assistant.study.quiz import _COMMON, MAX_CHUNK_CHARS, grounded, placeholder

_SYSTEM = "Bạn chỉ trả về một đối tượng JSON, không markdown, không giải thích."

CONCEPT_GBNF = (
    r'root ::= "{" ws "\"citation\"" ws ":" ws long "," ws "\"name\"" ws ":" ws name "," ws '
    r'"\"summary\"" ws ":" ws long "," ws "\"prereq\"" ws ":" ws opt ws "}"'
    "\n" r'name ::= "\"" [^"\\\n]{2,60} "\""'
    "\n" r'opt ::= "\"" [^"\\\n]{0,60} "\""' + _COMMON
)

EXPLAIN_GBNF = (
    r'root ::= "{" ws "\"source\"" ws ":" ws [1-3] "," ws "\"citation\"" ws ":" ws long "," ws '
    r'"\"explanation\"" ws ":" ws expl "," ws "\"example\"" ws ":" ws long ws "}"'
    "\n" r'expl ::= "\"" [^"\\\n]{20,700} "\""' + _COMMON
)


def concept_prompt(chunk: str, goal: str, known: list[str]) -> str:
    goal_line = f"\nMục tiêu của người học: {goal[:200]}" if goal.strip() else ""
    known_line = ("\nCác ý đã có (đừng lặp lại, nhưng có thể chọn một làm tiền đề): "
                  + " | ".join(known[-8:])) if known else ""
    user = (
        f"Đoạn tài liệu:\n{chunk[:MAX_CHUNK_CHARS]}\n\n"
        "Rút ra MỘT ý chính cần hiểu trong đoạn trên, bằng tiếng Việt. JSON gồm: "
        "citation (cụm chép NGUYÊN VĂN từ đoạn, ít nhất 8 ký tự), name (tên ý, 2 đến 8 từ), "
        "summary (một câu phát biểu ý đó theo đoạn), prereq (tên một ý đã có cần hiểu trước, "
        "hoặc chuỗi rỗng)." + goal_line + known_line
    )
    return chatml(_SYSTEM, user)


def parse_concept(raw: str, chunk: str) -> dict | None:
    data = extract_json_object(raw)
    if not isinstance(data, dict):
        return None
    name, summary = data.get("name"), data.get("summary")
    citation, prereq = data.get("citation"), data.get("prereq", "")
    if not isinstance(name, str) or len(name.strip()) < 2 or placeholder(name):
        return None
    if not isinstance(summary, str) or not summary.strip() or placeholder(summary):
        return None
    if not isinstance(citation, str) or not grounded(citation, [chunk]):
        return None
    return {"name": " ".join(name.split()), "summary": summary.strip(),
            "citation": " ".join(citation.split()),
            "prereqs": [prereq.strip()] if isinstance(prereq, str) and prereq.strip() else []}


def explain_prompt(name: str, summary: str, chunks: list[str], note: str = "") -> str:
    numbered = "\n\n".join(f"[{i}] {text[:900]}" for i, text in enumerate(chunks, start=1))
    extra = f"\nNgười học vừa trả lời sai. Giải thích lại cách khác, ngắn hơn: {note[:200]}" \
        if note else ""
    user = (
        f"Các đoạn tài liệu:\n{numbered}\n\n"
        f"Giảng cho người mới học ý \"{name}\" ({summary[:200]}), bằng tiếng Việt, "
        "chỉ dựa vào các đoạn trên. JSON gồm: source (số đoạn dùng nhiều nhất), "
        "citation (cụm chép NGUYÊN VĂN từ đoạn đó, ít nhất 8 ký tự), explanation (2 đến 4 câu, "
        "một bước một ý, không thêm điều đoạn không nói), example (một ví dụ hoặc so sánh đời thường "
        "ngắn)." + extra
    )
    return chatml(_SYSTEM, user)


def parse_explain(raw: str, chunks: list[str]) -> dict | None:
    data = extract_json_object(raw)
    if not isinstance(data, dict):
        return None
    source, citation = data.get("source"), data.get("citation")
    explanation, example = data.get("explanation"), data.get("example", "")
    if isinstance(source, bool) or not isinstance(source, int) or not 1 <= source <= len(chunks):
        return None
    if not isinstance(explanation, str) or len(explanation.strip()) < 20:
        return None
    if not isinstance(citation, str):
        return None
    # Căn cứ phải nằm nguyên văn trong đoạn được nêu; nếu model ghi nhầm số đoạn thì tìm đoạn đúng.
    if not grounded(citation, [chunks[source - 1]]):
        hits = [i for i, chunk in enumerate(chunks, start=1) if grounded(citation, [chunk])]
        if not hits:
            return None
        source = hits[0]
    return {"source": source, "citation": " ".join(citation.split()),
            "explanation": explanation.strip(),
            "example": example.strip() if isinstance(example, str) else ""}
