import json

import pytest

from study_assistant.storage import db
from study_assistant.study.quiz import (
    CARD_GBNF,
    QUIZ_GBNF,
    build_cards,
    build_quiz,
    shuffle_choices,
    similar,
    spread_order,
)

CHUNKS = [
    f"Phần {i}: ngăn xếp số {i} hoạt động theo nguyên tắc vào sau ra trước, mục {i} của bài giảng "
    f"cấu trúc dữ liệu nói về khái niệm thứ {i}."
    for i in range(12)
]


def quiz_json(chunk_no, question=None, answer=0):
    return json.dumps({
        "citation": f"ngăn xếp số {chunk_no} hoạt động",
        "question": question or f"Khái niệm thứ {chunk_no} nói về gì?",
        "choices": [f"đúng {chunk_no}", f"sai {chunk_no} a", f"sai {chunk_no} b", f"sai {chunk_no} c"],
        "answer": answer,
        "explanation": f"Theo mục {chunk_no}.",
    }, ensure_ascii=False)


def chunk_no_of(prompt):
    for i in range(12):
        if f"Phần {i}:" in prompt:
            return i
    raise AssertionError("prompt không chứa đoạn nào")


class FakeLLM:
    """Giả model: trả đúng mục cho đoạn có trong prompt. Ghi lại số lần gọi và ngữ pháp."""

    def __init__(self, reply=None):
        self.calls = []
        self.reply = reply

    def __call__(self, prompt, grammar=None):
        self.calls.append((chunk_no_of(prompt), grammar))
        n = self.calls[-1][0]
        return self.reply(n, len(self.calls)) if self.reply else quiz_json(n)


def test_spread_order_covers_the_whole_document():
    assert spread_order(100, 4) == sorted(spread_order(100, 4)[:4]) + [
        i for i in range(100) if i not in spread_order(100, 4)[:4]]
    first = spread_order(100, 4)[:4]
    assert first[0] < 25 <= first[1] < 50 <= first[2] < 75 <= first[3]
    assert spread_order(3, 10) == [0, 1, 2]
    assert spread_order(0, 4) == []


def test_quiz_one_call_per_item_spread_and_grammar():
    llm = FakeLLM()
    stats = {}
    seen = []
    items = build_quiz(CHUNKS, 4, llm, progress=lambda d, t: seen.append((d, t)), stats=stats)
    assert len(items) == 4
    assert stats == {"attempts": 4, "valid": 4, "requested": 4, "chunks_available": 12}
    chunks_asked = [c for c, _g in llm.calls]
    assert max(chunks_asked) > 6 and min(chunks_asked) < 3   # không dồn vào vài đoạn đầu
    assert {g for _c, g in llm.calls} == {QUIZ_GBNF}
    assert seen == [(1, 4), (2, 4), (3, 4), (4, 4)]


def test_quiz_drops_bad_items_dedupes_and_stops_at_cap():
    def reply(n, call_no):
        if call_no == 1:
            return "không phải json"
        if call_no == 2:   # citation không có trong đoạn
            return quiz_json(n).replace(f"ngăn xếp số {n} hoạt động", "thuật toán lượng tử rối")
        return quiz_json(0, question="Câu hỏi y hệt nhau về ngăn xếp?")  # luôn cùng một câu

    llm = FakeLLM(reply)
    stats = {}
    items = build_quiz(CHUNKS, 4, llm, stats=stats)
    assert len(items) == 1                       # các câu sau trùng câu đầu nên bị bỏ
    assert stats["attempts"] == 3 * 4 + 2        # chạm trần, không lặp vô hạn
    assert stats["valid"] == 1


def test_quiz_more_items_than_chunks_asks_each_chunk_again_with_avoid_list():
    prompts = []

    def complete(prompt, grammar=None):
        prompts.append(prompt)
        n = chunk_no_of(prompt)
        return quiz_json(n, question=f"Câu số {len(prompts)} về mục {n}?")

    items = build_quiz(CHUNKS[:2], 4, complete)
    assert len(items) == 4
    assert chunk_no_of(prompts[2]) == chunk_no_of(prompts[0])
    assert "đừng lặp lại" in prompts[2] and "Câu số 1" in prompts[2]


def test_quiz_stop_returns_partial():
    calls = {"n": 0}

    def complete(prompt, grammar=None):
        calls["n"] += 1
        return quiz_json(chunk_no_of(prompt))

    items = build_quiz(CHUNKS, 4, complete, stop=lambda: calls["n"] >= 2)
    assert len(items) == 2


def test_quiz_returns_none_when_nothing_valid():
    assert build_quiz(CHUNKS, 2, lambda p, grammar=None: "xin lỗi") is None
    assert build_quiz([], 2, lambda p, grammar=None: "") is None


def test_shuffle_keeps_correct_answer_and_is_stable():
    item = json.loads(quiz_json(3))
    shuffled = shuffle_choices(item)
    assert sorted(shuffled["choices"]) == sorted(item["choices"])
    assert shuffled["choices"][shuffled["answer"]] == "đúng 3"
    assert shuffle_choices(item) == shuffled
    positions = {shuffle_choices(json.loads(quiz_json(i, question=f"Câu {i}")))["answer"]
                 for i in range(20)}
    assert len(positions) > 1                    # đáp án không luôn ở một vị trí


def test_similar_questions():
    assert similar("LIFO là gì?", "lifo là gì")
    assert similar("Ngăn xếp hoạt động theo nguyên tắc nào?",
                   "Nguyên tắc nào ngăn xếp hoạt động theo?")
    assert not similar("LIFO là gì?", "Hàng đợi có hai thao tác nào?")


def test_cards_per_chunk_dedupe_by_front():
    def reply(prompt, grammar=None):
        n = chunk_no_of(prompt)
        return json.dumps({"citation": f"ngăn xếp số {n} hoạt động", "front": f"Thuật ngữ {n}",
                           "back": f"nghĩa {n}"}, ensure_ascii=False)

    stats = {}
    cards = build_cards(CHUNKS, 6, reply, stats=stats)
    assert len(cards) == 6 and stats["attempts"] == 6
    assert len({card["front"] for card in cards}) == 6
    dup = build_cards(CHUNKS, 3, lambda p, grammar=None: json.dumps(
        {"citation": "ngăn xếp số 0 hoạt động", "front": "Cũ", "back": "x"}))
    assert dup is None or len(dup) <= 1


def test_saved_quiz_roundtrip(conn):
    items = build_quiz(CHUNKS, 2, FakeLLM())
    nb = db.create_notebook(conn, "CTDL")
    doc = db.add_document(conn, nb, "bai", "bai.pdf", "abc", 1, "pdf")
    db.save_study_set(conn, doc, "quiz", items)
    assert db.latest_study_set(conn, doc, "quiz")[0]["question"].startswith("Khái niệm")


@pytest.mark.parametrize("grammar", [QUIZ_GBNF, CARD_GBNF])
def test_gbnf_compiles_with_llama_cpp(grammar):
    from llama_cpp import LlamaGrammar

    assert LlamaGrammar.from_string(grammar, verbose=False)


def test_chunk_texts_without_limit_returns_all(conn):
    from study_assistant.core.types import Chunk

    nb = db.create_notebook(conn, "CTDL")
    doc = db.add_document(conn, nb, "bai", "bai.pdf", "abc", 1, "pdf")
    chunks = [Chunk(text=f"đoạn {i}", page_start=1, page_end=1, n_tokens=2) for i in range(12)]
    db.insert_chunks(conn, nb, doc, chunks, [c.text for c in chunks])
    assert len(db.chunk_texts(conn, doc, limit=None)) == 12
    assert len(db.chunk_texts(conn, doc)) == 6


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


def test_letter_prefix_is_stripped_from_choices():
    from study_assistant.study.quiz import parse_quiz, strip_label

    assert strip_label("A. Vào sau ra trước") == "Vào sau ra trước"
    assert strip_label("(b) FIFO") == "FIFO"
    assert strip_label("Ngăn xếp") == "Ngăn xếp"
    chunk = "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước, viết tắt là LIFO."
    raw = json.dumps({"citation": "vào sau ra trước", "question": "Nguyên tắc nào?",
                      "choices": ["A. LIFO", "B. FIFO", "C. Cây", "D. Đồ thị"], "answer": 0,
                      "explanation": "Vì theo đoạn."}, ensure_ascii=False)
    assert parse_quiz(raw, [chunk], 1)[0]["choices"] == ["LIFO", "FIFO", "Cây", "Đồ thị"]


def test_stops_early_when_document_is_exhausted():
    """Mọi lần gọi đều trả lại đúng một câu: dừng sớm thay vì đốt hết 3N+2 lần gọi."""
    llm = FakeLLM(lambda n, call_no: quiz_json(0, question="Cùng một câu hỏi duy nhất?"))
    stats = {}
    items = build_quiz(CHUNKS, 10, llm, stats=stats)
    assert len(items) == 1
    assert stats["attempts"] == 1 + max(6, len(CHUNKS) + 2)
    assert stats["attempts"] < 3 * 10 + 2


def test_repeat_visit_focuses_on_a_different_sentence():
    from study_assistant.study.quiz import sentences_of

    text = ("Ngăn xếp là cấu trúc vào sau ra trước và rất hay gặp. "
            "Hàng đợi là cấu trúc vào trước ra trước và cũng hay gặp.\nNgắn.")
    assert sentences_of(text) == ["Ngăn xếp là cấu trúc vào sau ra trước và rất hay gặp.",
                                  "Hàng đợi là cấu trúc vào trước ra trước và cũng hay gặp."]
    prompts = []

    def complete(prompt, grammar=None):
        prompts.append(prompt)
        return "xin lỗi"

    build_quiz([text], 3, complete)
    assert "Hãy hỏi về ý của câu này" not in prompts[0]
    assert "câu này trong đoạn: Ngăn xếp là cấu trúc" in prompts[1]
    assert "câu này trong đoạn: Hàng đợi là cấu trúc" in prompts[2]
    assert "câu này trong đoạn: Ngăn xếp là cấu trúc" in prompts[3]


def test_clean_explanation_removes_choice_letter_references():
    from study_assistant.study.quiz import clean_explanation, parse_quiz

    assert clean_explanation("Đoạn văn mô tả thao tác này. Do đó, đáp án đúng là B.") == (
        "Đoạn văn mô tả thao tác này."
    )
    chunk = "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước, viết tắt là LIFO."
    raw = json.dumps(
        {
            "question": "Ngăn xếp hoạt động theo nguyên tắc nào?",
            "choices": ["LIFO", "FIFO", "Cây", "Đồ thị"],
            "answer": 0,
            "explanation": "Theo đoạn văn. Đáp án đúng là A.",
            "citation": "vào sau ra trước",
        },
        ensure_ascii=False,
    )
    parsed = parse_quiz(raw, [chunk], 1)
    assert parsed is not None
    assert "Đáp án đúng là A" not in parsed[0]["explanation"]


def test_vi_language_mode_rejects_english_drift_and_source_mode_allows_it():
    from study_assistant.study.quiz import parse_cards, parse_quiz

    en_chunk = (
        "Click any day (we have chosen Friday) and use the radio button "
        "Set days to nonworking time in Project Information."
    )
    en_quiz = json.dumps(
        {
            "question": "The step that allows setting nonworking days in the calendar is?",
            "choices": ["Click any day", "Click OK", "Click arrow", "Click cancel"],
            "answer": 0,
            "explanation": "Click any day to mark Friday as nonworking time.",
            "citation": "Click any day (we have chosen Friday)",
        }
    )
    assert parse_quiz(en_quiz, [en_chunk], 1, lang="vi") is None
    assert parse_quiz(en_quiz, [en_chunk], 1, lang="source") is not None

    en_card = json.dumps(
        {
            "front": "Project Information",
            "back": "Let us change the project start date and add some more information.",
            "citation": "Project Information",
        }
    )
    assert parse_cards(en_card, [en_chunk], 1, lang="vi") is None
    assert parse_cards(en_card, [en_chunk], 1, lang="source") is not None


def test_quiz_and_card_prompts_follow_selected_language():
    prompts = []

    def complete(prompt, grammar=None):
        prompts.append(prompt)
        return "invalid"

    en_chunk = "Click any day and use the radio button Set days to nonworking time in calendar."
    build_quiz([en_chunk], 1, complete, lang="source")
    build_cards([en_chunk], 1, complete, lang="source")
    assert any("ngôn ngữ gốc" in p.casefold() for p in prompts)
