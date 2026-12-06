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


def test_template_copies_are_rejected():
    from study_assistant.study.quiz import parse_cards, parse_quiz

    chunk = "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước, viết tắt là LIFO."
    copied = ('{"items": [{"question": "câu hỏi", "choices": ["a", "b", "c", "d"], "answer": 0,'
              ' "explanation": "vì sao", "citation": "vào sau ra trước"}]}')
    assert parse_quiz(copied, [chunk], 4) is None
    brackets = ('{"items": [{"question": "<câu hỏi về một ý trong tài liệu>", "choices": '
                '["LIFO", "FIFO", "Ngẫu nhiên", "Theo khóa"], "answer": 0,'
                ' "explanation": "Vì vào sau ra trước.", "citation": "vào sau ra trước"}]}')
    assert parse_quiz(brackets, [chunk], 4) is None
    same = ('{"items": [{"question": "Ngăn xếp theo nguyên tắc nào?", "choices": '
            '["LIFO", "LIFO", "FIFO", "Theo khóa"], "answer": 0,'
            ' "explanation": "Vì vào sau ra trước.", "citation": "vào sau ra trước"}]}')
    assert parse_quiz(same, [chunk], 4) is None
    good = same.replace('["LIFO", "LIFO"', '["LIFO", "Ngẫu nhiên"')
    assert parse_quiz(good, [chunk], 4)[0]["choices"][1] == "Ngẫu nhiên"
    card = '{"cards": [{"front": "thuật ngữ", "back": "nghĩa ngắn", "citation": "vào sau ra trước"}]}'
    assert parse_cards(card, [chunk], 2) is None
