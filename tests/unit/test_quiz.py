from study_assistant.storage import db
from study_assistant.study.quiz import build_cards, build_quiz

CHUNK = "Ngăn xếp là LIFO: phần tử vào sau được lấy ra trước."
QUIZ = (
    '{"items": ['
    '{"question": "LIFO nghĩa là gì?", "choices": ["vào sau ra trước", "vào trước ra trước", "cây", "hàng"], '
    '"answer": 0, "explanation": "Lấy phần mới nhất.", "citation": "Ngăn xếp là LIFO"}, '
    '{"question": "Câu bịa", "choices": ["a", "b", "c", "d"], "answer": 1, '
    '"explanation": "không có trong bài", "citation": "thuật toán lượng tử"}'
    "]}"
)
CARDS = (
    '{"cards": [{"front": "LIFO", "back": "vào sau ra trước", "citation": "Ngăn xếp là LIFO"}, '
    '{"front": "bịa", "back": "không có", "citation": "không nằm trong bài giảng"}]}'
)


def test_drops_ungrounded_and_retries(conn):
    calls = {"n": 0}

    def complete(_prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            return "không phải json"
        return QUIZ

    items = build_quiz([CHUNK], 2, complete)
    assert calls["n"] == 2
    assert len(items) == 1
    assert items[0]["answer"] == 0
    nb = db.create_notebook(conn, "CTDL")
    doc = db.add_document(conn, nb, "bai", "bai.pdf", "abc", 1, "pdf")
    db.save_study_set(conn, doc, "quiz", items)
    assert db.latest_study_set(conn, doc, "quiz")[0]["question"].startswith("LIFO")


def test_cards_drop_ungrounded():
    cards = build_cards([CHUNK], 2, lambda _prompt: CARDS)
    assert len(cards) == 1
    assert cards[0]["front"] == "LIFO"
