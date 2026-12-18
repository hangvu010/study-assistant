"""Chế độ Học cùng trợ lý: SM-2, bảng SQLite + migration, GBNF, máy trạng thái (model giả)."""
import datetime as dt
import json

import pytest

from study_assistant.storage import db
from study_assistant.tutor import prompts, srs, store
from study_assistant.tutor.machine import CANCEL_NOTICE, CARD_GRADES, Tutor
from tests.fake_tutor_llm import TEXTS, FakeTutorLLM, right_choice, seed_document

TODAY = dt.date(2026, 12, 7)


# ---------- SM-2 ----------

def test_sm2_intervals_grow_1_6_then_times_ease():
    state = srs.Review()
    state = srs.review(state, 5, TODAY)
    assert (state.reps, state.interval, state.due) == (1, 1, TODAY + dt.timedelta(days=1))
    state = srs.review(state, 5, TODAY)
    assert state.interval == 6
    state = srs.review(state, 5, TODAY)
    assert state.interval == round(6 * state.ease)
    assert state.ease == pytest.approx(2.8)


def test_sm2_failure_resets_and_ease_has_floor():
    state = srs.Review(ease=1.4, interval=20, reps=4)
    state = srs.review(state, 0, TODAY)
    assert (state.reps, state.interval) == (0, 1)
    assert state.ease == srs.MIN_EASE
    with pytest.raises(ValueError):
        srs.review(state, 6, TODAY)


def test_quality_mapping():
    assert srs.quality(True) == 5
    assert srs.quality(True, hard=True) == 3
    assert srs.quality(False) == 1
    assert srs.quality(False, unknown=True) == 0


# ---------- Bảng và migration ----------

def test_migration_adds_tutor_tables_to_old_database(tmp_path):
    path = tmp_path / "old.db"
    conn = db.connect(path)
    doc = seed_document(conn)
    for table in ("srs_items", "mastery", "concept_edges", "concepts", "tutor_sessions"):
        conn.execute(f"DROP TABLE {table}")       # giả lập CSDL tạo trước C2
    conn.commit()
    conn.close()
    conn = db.connect(path)
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"concepts", "concept_edges", "mastery", "srs_items", "tutor_sessions"} <= names
    assert db.chunk_texts(conn, doc, limit=None) == TEXTS
    db.connect(path).close()                      # chạy migration lần nữa không lỗi
    conn.close()


def test_concepts_edges_and_mastery(conn):
    doc = seed_document(conn)
    ids = store.save_concepts(conn, doc, [
        {"name": "Ngăn xếp", "summary": "s", "citation": "c", "prereqs": []},
        {"name": "Đệ quy", "summary": "s", "citation": "c", "prereqs": ["ngăn xếp", "không có"]},
    ])
    assert store.edges(conn, doc) == [(ids[0], ids[1])]
    assert store.record_answer(conn, ids[0], True) == pytest.approx(0.4)
    assert store.record_answer(conn, ids[0], True) == pytest.approx(0.64)
    assert store.record_answer(conn, ids[0], False) == pytest.approx(0.384)
    assert [c["level"] for c in store.list_concepts(conn, doc)] == [pytest.approx(0.384), 0]
    db.delete_document(conn, doc)                 # xoá tài liệu dọn luôn ý và mức nắm vững
    assert conn.execute("SELECT COUNT(*) FROM concepts").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM mastery").fetchone()[0] == 0


def test_srs_links_to_latest_study_sets(conn):
    doc = seed_document(conn)
    quiz = [{"question": "q", "choices": ["a1", "b1", "c1", "d1"], "answer": 0,
             "explanation": "e", "citation": "c"}]
    db.save_study_set(conn, doc, "quiz", quiz)
    db.save_study_set(conn, doc, "cards", [{"front": "f", "back": "b", "citation": "c"}] * 2)
    assert store.sync_srs(conn, doc, TODAY) == 3
    assert store.sync_srs(conn, doc, TODAY) == 0  # không thêm trùng
    due = store.due_items(conn, doc, TODAY)
    assert [d["kind"] for d in due] == ["quiz", "cards", "cards"]
    store.save_review(conn, due[0]["srs_id"], srs.review(due[0]["review"], 5, TODAY))
    assert len(store.due_items(conn, doc, TODAY)) == 2
    assert len(store.due_items(conn, doc, TODAY + dt.timedelta(days=1))) == 3


def test_session_roundtrip(conn):
    doc = seed_document(conn)
    store.save_session(conn, doc, "mục tiêu", "plan", [{"id": 1}])
    store.save_session(conn, doc, "mục tiêu", "teach", [{"id": 1}])
    assert store.load_session(conn, doc) == {
        "goal": "mục tiêu", "phase": "teach", "plan": [{"id": 1}], "concept_id": None,
        "pending": None, "state": None}


# ---------- GBNF và bộ đọc JSON ----------

@pytest.mark.parametrize("grammar", [prompts.CONCEPT_GBNF, prompts.EXPLAIN_GBNF])
def test_tutor_grammars_compile(grammar):
    from llama_cpp import LlamaGrammar

    assert LlamaGrammar.from_string(grammar, verbose=False)


def test_parse_concept_requires_grounded_citation():
    raw = json.dumps({"citation": TEXTS[0][:30], "name": "Ngăn xếp", "summary": "vào sau ra trước",
                      "prereq": ""}, ensure_ascii=False)
    assert prompts.parse_concept(raw, TEXTS[0])["prereqs"] == []
    assert prompts.parse_concept(raw, TEXTS[1]) is None               # căn cứ không có trong đoạn
    bad = raw.replace("Ngăn xếp\"", "thuật ngữ\"")
    assert prompts.parse_concept(bad, TEXTS[0]) is None              # chép chữ mẫu


def test_parse_explain_fixes_wrong_source_number():
    raw = json.dumps({"source": 1, "citation": TEXTS[1][:30], "explanation": "x" * 30,
                      "example": "ví dụ"}, ensure_ascii=False)
    assert prompts.parse_explain(raw, TEXTS)["source"] == 2
    assert prompts.parse_explain(raw.replace(TEXTS[1][:30], "không có ở đâu cả"), TEXTS) is None
    assert prompts.parse_explain(raw.replace('"source": 1', '"source": 7'), TEXTS) is None


# ---------- Máy trạng thái ----------

def _tutor(conn, llm=None, **kw):
    return Tutor(conn, llm or FakeTutorLLM(), today=lambda: TODAY, **kw)


def test_full_session_probe_plan_teach_practice(conn):
    doc = seed_document(conn)
    llm = FakeTutorLLM()
    tutor = _tutor(conn, llm)
    snap = tutor.start(doc, "")
    assert snap["phase"] == "probe" and snap["total"] == 3
    assert llm.calls.count("concept") == 3
    # Đo: đúng câu 1, sai câu 2, "Không biết" câu 3.
    snap = tutor.answer(right_choice(snap, tutor))
    assert snap["feedback"]["correct"] and snap["feedback"]["level"] == pytest.approx(0.4)
    assert tutor.answer(0)["feedback"]["correct"]  # đã trả lời thì bấm lại không đổi gì
    snap = tutor.next()
    snap = tutor.answer((right_choice(snap, tutor) + 1) % 4)
    assert not snap["feedback"]["correct"]
    tutor.next()
    tutor.answer(None)
    snap = tutor.next()
    assert snap["phase"] == "plan"
    names = [item["name"] for item in snap["plan"]]
    assert names.index("Ngăn xếp") < names.index("Ngăn xếp lời gọi")   # tiền đề đứng trước
    prereqs = {item["name"]: item["prereqs"] for item in snap["plan"]}
    assert prereqs["Ngăn xếp lời gọi"] == ["Ngăn xếp"]
    assert prereqs["Hàng đợi"] == []      # model nói có tiền đề nhưng đoạn không nhắc tới: bỏ
    assert all(item["selected"] for item in snap["plan"])           # chưa ý nào đạt 0.7
    # Kế hoạch: bỏ "Hàng đợi".
    keep = [item["id"] for item in snap["plan"] if item["name"] != "Hàng đợi"]
    snap = tutor.confirm_plan(keep)
    assert snap["phase"] == "teach"
    assert snap["lesson"]["name"] == "Ngăn xếp" and snap["lesson"]["chunk_ids"]
    assert snap["lesson"]["citation"] in TEXTS[0]
    # Dạy ý 1: đúng -> sang ý 2.
    tutor.answer(right_choice(snap, tutor))
    snap = tutor.next()
    assert snap["lesson"]["name"] == "Ngăn xếp lời gọi"
    # Ý 2: sai -> giảng lại một lần, rồi sai tiếp -> đi tiếp (sang luyện).
    tutor.answer((right_choice(snap, tutor) + 1) % 4)
    snap = tutor.next()
    assert snap["phase"] == "teach" and snap["lesson"]["retry"]
    tutor.answer((right_choice(snap, tutor) + 1) % 4)
    snap = tutor.next()
    assert snap["phase"] == "practice"
    assert snap["total"] >= 1
    while snap["phase"] == "practice":
        tutor.answer(right_choice(snap, tutor))
        snap = tutor.next()
    assert snap["phase"] == "done"
    assert {row["name"] for row in snap["summary"]} == set(names)
    assert store.load_session(conn, doc)["phase"] == "done"


def test_practice_uses_due_quiz_and_cards_with_sm2(conn):
    doc = seed_document(conn)
    db.save_study_set(conn, doc, "quiz", [{"question": "Ngăn xếp là gì?",
                                           "choices": ["LIFO", "FIFO", "Cây", "Đồ thị"],
                                           "answer": 0, "explanation": "LIFO", "citation": "c"}])
    db.save_study_set(conn, doc, "cards", [{"front": "Hàng đợi", "back": "FIFO", "citation": "c"}])
    tutor = _tutor(conn)
    snap = tutor.start(doc, "")
    for _ in range(snap["total"]):                      # trả lời đúng hết phần đo
        tutor.answer(right_choice(snap, tutor))
        snap = tutor.next()
    snap = tutor.confirm_plan([])                         # không học ý nào -> luyện ngay
    assert snap["phase"] == "practice" and snap["total"] == 2
    kinds = set()
    while snap["phase"] == "practice":
        q = snap["question"]
        kinds.add(q["kind"])
        if q["kind"] == "card":
            assert q["choices"] == list(CARD_GRADES)
            snap = tutor.answer(1)                       # nhớ nhưng khó -> q = 3
            assert "FIFO" in snap["feedback"]["text"]
        else:
            snap = tutor.answer(0)
        assert "Ôn lại sau 1 ngày" in snap["feedback"]["text"]
        snap = tutor.next()
    assert kinds == {"quiz", "card"}
    assert store.due_items(conn, doc, TODAY) == []
    assert len(store.due_items(conn, doc, TODAY + dt.timedelta(days=1))) == 2


def test_known_concepts_are_unselected_in_plan(conn):
    doc = seed_document(conn)
    tutor = _tutor(conn)
    tutor.start(doc, "")
    first = tutor.concepts[0]["id"]
    for _ in range(3):
        store.record_answer(conn, first, True)          # 0.784 >= 0.7
    snap = tutor.start(doc, "")                          # buổi sau: dùng lại ý đã lưu
    assert tutor.questions[0]["concept_id"] != first     # đo ý yếu trước, ý vững sau cùng
    while snap["phase"] == "probe":
        tutor.answer(right_choice(snap, tutor))         # ý vững: 0.784 -> 0.870; ý khác: 0.4
        snap = tutor.next()
    plan = {item["id"]: item for item in snap["plan"]}
    assert plan[first]["mastered"] and not plan[first]["selected"]
    assert [item["selected"] for item in snap["plan"]].count(False) == 1


def test_goal_ranks_chunks_with_retriever(conn):
    doc = seed_document(conn)
    ids = db.document_chunk_ids(conn, doc)
    asked = []

    def retrieve(document_id, query):
        asked.append(query)
        return [ids[1]]
    tutor = _tutor(conn, retrieve=retrieve)
    tutor.start(doc, "hàng đợi")
    assert asked[0] == "hàng đợi"
    assert tutor.concepts[0]["name"] == "Hàng đợi"


def test_retries_bad_json_then_reports_honestly(conn):
    doc = seed_document(conn)
    llm = FakeTutorLLM(bad_first=1)
    tutor = _tutor(conn, llm)
    snap = tutor.start(doc, "")
    assert snap["phase"] == "probe" and len(tutor.concepts) == 3   # lần gọi lại đã cứu được

    def junk(prompt, grammar=None):
        return "{}"
    doc2 = db.add_document(conn, 1, "khác.pdf", "khác.pdf", "sha-2", 1, "pdf")
    db.insert_chunks(conn, 1, doc2, [], [])
    snap = Tutor(conn, junk, today=lambda: TODAY).start(doc2, "")
    assert snap["phase"] == "idle" and "chưa có đoạn" in snap["notice"]
    from study_assistant.core.types import Chunk
    db.insert_chunks(conn, 1, doc2, [Chunk(text=TEXTS[0], page_start=1, page_end=1,
                                           n_tokens=9)], [TEXTS[0]])
    snap = Tutor(conn, junk, today=lambda: TODAY).start(doc2, "")
    assert snap["phase"] == "idle" and "chưa rút được" in snap["notice"]


def test_cancel_rolls_back_start_and_saves_nothing(conn):
    doc = seed_document(conn)
    llm = FakeTutorLLM()
    tutor = _tutor(conn, llm, stop=lambda: len(llm.calls) >= 2)
    snap = tutor.start(doc, "")
    assert len(llm.calls) == 2
    assert snap["phase"] == "idle" and snap["notice"] == CANCEL_NOTICE
    assert store.list_concepts(conn, doc) == []       # danh sách ý dở dang không được lưu
    assert store.load_session(conn, doc) is None


def test_salvage_citation_from_real_failure():
    # Nguyên văn đầu ra của Qwen3-1.7B ngày 07/12 (scripts/bench_tutor.py, vi_sample.pdf).
    chunk = ("Ngăn xếp (stack) là một cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc "
             "vào sau ra trước (LIFO).")
    raw = "Nguyên văn: 'Ngăn xếp là một cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước'"
    fixed = prompts.salvage_citation(raw, [chunk])
    assert fixed == "là một cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước"
    assert prompts.salvage_citation("Trích: 'Ngăn xếp (stack) là một'", [chunk]) == \
        "Ngăn xếp (stack) là một"
    assert prompts.salvage_citation("hàng đợi vào trước ra trước", [chunk]) is None
    assert prompts.salvage_citation("x: một cấu trúc dữ liệu phi tuyến", [chunk]) is None  # 5 từ


def test_concept_gbnf_generates_name_and_summary_before_citation():
    name_pos = prompts.CONCEPT_GBNF.index('\\"name\\"')
    summary_pos = prompts.CONCEPT_GBNF.index('\\"summary\\"')
    citation_pos = prompts.CONCEPT_GBNF.index('\\"citation\\"')
    assert name_pos < summary_pos < citation_pos


def test_probe_and_teach_prompts_focus_on_concept_name_and_summary(conn):
    doc = seed_document(conn)
    llm = FakeTutorLLM()
    tutor = _tutor(conn, llm)
    snap = tutor.start(doc, "")
    probe_prompts = [p for p, k in zip(llm.prompts, llm.calls, strict=True) if k == "quiz"]
    assert probe_prompts
    assert "Ngăn xếp" in probe_prompts[0]
    assert TEXTS[0] in probe_prompts[0]
    while snap["phase"] == "probe":
        tutor.answer(right_choice(snap, tutor))
        snap = tutor.next()
    tutor.confirm_plan([snap["plan"][0]["id"]])
    explain_prompt = [p for p, k in zip(llm.prompts, llm.calls, strict=True) if k == "explain"][-1]
    assert "[3]" not in explain_prompt
