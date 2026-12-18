from study_assistant.storage import db
from study_assistant.study.brief import build_brief, parse_brief, summarize_document

GOOD = '{"summary": "Ngăn xếp là LIFO.", "questions": ["LIFO là gì?", "Push làm gì?", "Pop làm gì?"]}'


def test_parse_strips_extra_words():
    parsed = parse_brief("Đây là JSON:\n" + GOOD + "\n xong")
    assert parsed["summary"].startswith("Ngăn xếp")
    assert len(parsed["questions"]) == 3


def test_parse_rejects_wrong_count():
    assert parse_brief('{"summary": "a", "questions": ["chỉ một"]}') is None


def test_retry_then_accept(conn):
    calls = {"n": 0}

    def complete(_prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            return "không phải json"
        return GOOD

    nb = db.create_notebook(conn, "Môn")
    doc = db.add_document(conn, nb, "bai", "bai.pdf", "abc", 1, "pdf")
    conn.execute(
        "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg, page_start, page_end, n_tokens)"
        " VALUES (?, ?, 0, 'Ngăn xếp', 'ngan_xep', 1, 1, 2)",
        (nb, doc),
    )
    conn.commit()
    brief = summarize_document(conn, doc, complete)
    assert brief["questions"][0] == "LIFO là gì?"
    assert calls["n"] == 2
    again = summarize_document(conn, doc, complete)
    assert again["summary"] == brief["summary"]
    assert calls["n"] == 2  # lần hai đọc cache, không gọi model


def test_build_brief_stops_after_retry():
    def complete(_prompt):
        return "vẫn hỏng"

    assert build_brief(["đoạn"], complete) is None


def test_parse_rejects_placeholder_summary():
    assert parse_brief(
        '{"summary": "2 đến 4 câu tiếng Việt", '
        '"questions": ["LIFO là gì?", "Push là gì?", "Pop là gì?"]}'
    ) is None
    assert parse_brief(
        '{"summary": "Ngăn xếp là LIFO.", '
        '"questions": ["câu hỏi 1", "câu hỏi 2", "câu hỏi 3"]}'
    ) is None


def test_parse_strips_question_prefixes():
    parsed = parse_brief(
        '{"summary": "Ngăn xếp là LIFO.", '
        '"questions": ["Câu hỏi 1: LIFO là gì?", "Câu hỏi 2: Push làm gì?", '
        '"Question 3: Pop làm gì?"]}'
    )
    assert parsed is not None
    assert parsed["questions"] == ["LIFO là gì?", "Push làm gì?", "Pop làm gì?"]


def test_summarize_document_regenerates_corrupt_cached_brief(conn):
    nb = db.create_notebook(conn, "Môn")
    doc = db.add_document(conn, nb, "bai", "bai.pdf", "abc", 1, "pdf")
    conn.execute(
        "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg, page_start, page_end, n_tokens)"
        " VALUES (?, ?, 0, 'Ngăn xếp là cấu trúc LIFO.', 'ngan_xep', 1, 1, 6)",
        (nb, doc),
    )
    db.save_brief(
        conn, doc, "2 đến 4 câu tiếng Việt",
        ["Câu hỏi 1: A?", "Câu hỏi 2: B?", "Câu hỏi 3: C?"],
    )
    calls = {"n": 0}

    def complete(_prompt, grammar=None):
        calls["n"] += 1
        return GOOD

    brief = summarize_document(conn, doc, complete)
    assert calls["n"] == 1
    assert brief["summary"] == "Ngăn xếp là LIFO."
    cached = db.get_brief(conn, doc)
    assert cached["summary"] == "Ngăn xếp là LIFO."


def test_summarize_document_force_overwrites_cache(conn):
    nb = db.create_notebook(conn, "Môn")
    doc = db.add_document(conn, nb, "bai", "bai.pdf", "abc", 1, "pdf")
    conn.execute(
        "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg, page_start, page_end, n_tokens)"
        " VALUES (?, ?, 0, 'Ngăn xếp', 'ngan_xep', 1, 1, 2)",
        (nb, doc),
    )
    db.save_brief(conn, doc, "Bản cũ.", ["Q1?", "Q2?", "Q3?"])
    calls = {"n": 0}

    def complete(_prompt, grammar=None):
        calls["n"] += 1
        return GOOD

    brief = summarize_document(conn, doc, complete, force=True)
    assert calls["n"] == 1
    assert brief["summary"] == "Ngăn xếp là LIFO."
    assert db.get_brief(conn, doc)["summary"] == "Ngăn xếp là LIFO."


def test_brief_prompt_spreads_and_avoids_placeholder_trap():
    from study_assistant.study.brief import brief_prompt

    chunks = [f"Đoạn số {i}" for i in range(12)]
    prompt = brief_prompt(chunks)
    assert "Đoạn số 10" in prompt or "Đoạn số 11" in prompt
    assert '{"summary": "2 đến 4 câu tiếng Việt"' not in prompt


def test_brief_gbnf_compiles_if_llama_cpp_available():
    import pytest

    llama_cpp = pytest.importorskip("llama_cpp")
    from study_assistant.study.brief import BRIEF_GBNF

    assert llama_cpp.LlamaGrammar.from_string(BRIEF_GBNF, verbose=False) is not None
