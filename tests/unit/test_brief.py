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
