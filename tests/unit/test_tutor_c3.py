"""C3: hủy giữa chừng, khôi phục buổi học, gắn ý cho quiz/thẻ, câu luyện mới, ô nghĩ thành lời."""
import datetime as dt
import json

import pytest

from study_assistant.storage import db
from study_assistant.tutor import prompts, store
from study_assistant.tutor.machine import CANCEL_NOTICE, Tutor
from tests.fake_tutor_llm import TEXTS, FakeTutorLLM, _chunk_of, seed_document

TODAY = dt.date(2026, 12, 8)


def make(conn, llm=None, **kw):
    return Tutor(conn, llm or FakeTutorLLM(), today=lambda: TODAY, **kw)


def wrong(tutor) -> int:
    return (tutor.questions[tutor.index]["answer"] + 1) % 4


def right(tutor) -> int:
    return tutor.questions[tutor.index]["answer"]


def finish_probe(tutor, snap, pick=right):
    while snap["phase"] == "probe":
        tutor.answer(pick(tutor))
        snap = tutor.next()
    return snap


def to_teach(conn, llm=None, **kw):
    tutor = make(conn, llm, **kw)
    doc = seed_document(conn)
    snap = finish_probe(tutor, tutor.start(doc, ""))
    snap = tutor.confirm_plan(None)
    assert snap["phase"] == "teach"
    return tutor, doc, snap


# ---------- 1. Hủy ----------

def test_cancel_next_restores_exact_state_and_db(conn):
    flag = {"stop": False}
    llm = FakeTutorLLM()
    tutor, doc, _ = to_teach(conn, llm, stop=lambda: flag["stop"])
    tutor.answer(right(tutor))
    before = tutor.snapshot()
    saved = store.load_session(conn, doc)
    flag["stop"] = True                      # bấm Hủy ngay trước khi sang ý sau
    snap = tutor.next()
    assert snap["notice"] == CANCEL_NOTICE
    assert {**snap, "notice": ""} == {**before, "notice": ""}      # y hệt trước khi bấm Tiếp
    assert store.load_session(conn, doc) == saved                   # DB không đổi
    flag["stop"] = False
    after = tutor.next()                      # bấm lại thì chạy bình thường
    assert after["lesson"]["name"] != before["lesson"]["name"] and after["notice"] == ""


def test_cancel_confirm_plan_returns_to_plan(conn):
    flag = {"stop": False}
    tutor = make(conn, stop=lambda: flag["stop"])
    doc = seed_document(conn)
    snap = finish_probe(tutor, tutor.start(doc, ""))
    plan = snap["plan"]
    flag["stop"] = True
    snap = tutor.confirm_plan([plan[0]["id"]])
    assert snap["phase"] == "plan" and snap["plan"] == plan and snap["notice"] == CANCEL_NOTICE
    assert tutor.queue == [] and tutor.lesson is None
    assert store.load_session(conn, doc)["phase"] == "plan"
    flag["stop"] = False
    assert tutor.confirm_plan([plan[0]["id"]])["phase"] == "teach"


def test_cancel_during_practice_generation_keeps_teach_state(conn):
    flag = {"stop": False}
    tutor, _doc, snap = to_teach(conn, stop=lambda: flag["stop"])
    while snap["phase"] == "teach":            # sai hết để có ý yếu cần sinh câu mới
        tutor.answer(wrong(tutor))
        flag["stop"] = len(tutor.queue) == 1 and tutor.lesson["retry"]
        before = tutor.snapshot()
        snap = tutor.next()
        if flag["stop"]:
            break
    assert snap["notice"] == CANCEL_NOTICE and snap["phase"] == "teach"
    assert {**snap, "notice": ""} == {**before, "notice": ""}


# ---------- 2. Khôi phục ----------

def test_resume_teach_with_pending_question_and_feedback(conn):
    tutor, doc, _snap = to_teach(conn)
    tutor.answer(wrong(tutor), thought="Tôi nghĩ ngăn xếp vào trước ra trước")
    expected = tutor.snapshot()
    row = conn.execute("SELECT concept_id, pending_json, state_json FROM tutor_sessions"
                       " WHERE document_id = ?", (doc,)).fetchone()
    assert row["concept_id"] == tutor.queue[0]           # ý đang dạy
    assert json.loads(row["pending_json"])["text"] == expected["question"]["text"]
    fresh = make(conn)                                   # "mở lại app": máy mới, không nhớ gì
    got = fresh.resume(doc)
    assert got.pop("resumed") is True
    assert got == expected
    assert fresh.thought == "Tôi nghĩ ngăn xếp vào trước ra trước"
    assert fresh.next()["lesson"]["retry"]               # tiếp tục đúng nhánh giảng lại


@pytest.mark.parametrize("stage", ["probe", "plan", "practice"])
def test_resume_every_phase(conn, stage):
    tutor = make(conn)
    doc = seed_document(conn)
    db.save_study_set(conn, doc, "quiz", [{
        "question": "Ngăn xếp là gì?", "choices": ["LIFO", "FIFO", "Cây", "Đồ thị"], "answer": 0,
        "explanation": "LIFO", "citation": TEXTS[0][:40]}])
    snap = tutor.start(doc, "mục tiêu thử")
    if stage != "probe":
        snap = finish_probe(tutor, snap)
        if stage == "practice":
            snap = tutor.confirm_plan([])
    assert snap["phase"] == stage
    expected = tutor.snapshot()
    got = make(conn).resume(doc)
    assert got.pop("resumed") is True and got == expected
    assert got["goal"] == "mục tiêu thử"


def test_resumed_practice_item_still_updates_srs_and_mastery(conn):
    tutor = make(conn)
    doc = seed_document(conn)
    db.save_study_set(conn, doc, "quiz", [{
        "question": "Ngăn xếp hoạt động theo nguyên tắc nào?",
        "choices": ["Vào sau ra trước", "FIFO", "Cây", "Đồ thị"], "answer": 0,
        "explanation": "LIFO", "citation": TEXTS[0][:40]}])
    finish_probe(tutor, tutor.start(doc, ""))
    tutor.confirm_plan([])
    fresh = make(conn)
    snap = fresh.resume(doc)
    assert snap["phase"] == "practice" and snap["question"]["text"].startswith("Ngăn xếp hoạt")
    fresh.answer(0)                                     # Review phải sống lại sau JSON
    assert store.due_items(conn, doc, TODAY) == []
    assert fresh.feedback["level"] is not None


def test_resume_without_or_with_stale_session(conn):
    doc = seed_document(conn)
    snap = make(conn).resume(doc)
    assert snap["phase"] == "idle" and "Không có buổi học" in snap["notice"]
    tutor = make(conn)
    finish_probe(tutor, tutor.start(doc, ""))
    conn.execute("DELETE FROM concepts WHERE id = ?", (tutor.plan[0]["id"],))
    conn.commit()
    snap = make(conn).resume(doc)
    assert snap["phase"] == "idle" and "không còn khớp" in snap["notice"]


def test_done_session_is_not_resumable(conn):
    tutor = make(conn)
    doc = seed_document(conn)
    finish_probe(tutor, tutor.start(doc, ""))
    tutor.confirm_plan([])
    assert tutor.phase == "done"
    assert make(conn).resume(doc)["phase"] == "idle"


def test_migration_adds_session_columns_and_old_rows_are_not_resumable(tmp_path):
    path = tmp_path / "c2.db"
    conn = db.connect(path)
    doc = seed_document(conn)
    conn.execute("DROP TABLE tutor_sessions")
    conn.execute("CREATE TABLE tutor_sessions (document_id INTEGER PRIMARY KEY REFERENCES"
                 " documents(id) ON DELETE CASCADE, goal TEXT NOT NULL DEFAULT '', phase TEXT"
                 " NOT NULL, plan_json TEXT NOT NULL DEFAULT '[]', updated_at TEXT NOT NULL"
                 " DEFAULT (datetime('now')))")
    conn.execute("INSERT INTO tutor_sessions(document_id, goal, phase) VALUES (?, 'cũ', 'teach')",
                 (doc,))
    conn.commit()
    conn.close()
    conn = db.connect(path)                              # mở lại: migration chạy
    cols = {row[1] for row in conn.execute("PRAGMA table_info(tutor_sessions)")}
    assert {"concept_id", "pending_json", "state_json"} <= cols
    old = store.load_session(conn, doc)
    assert old["phase"] == "teach" and old["state"] is None
    assert "Không có buổi học" in make(conn).resume(doc)["notice"]
    conn.close()
    db.connect(path).close()                             # chạy lần nữa không lỗi


# ---------- 3. concept_id cho quiz / thẻ ----------

def _concepts(conn, doc):
    ids = db.document_chunk_ids(conn, doc)
    return store.save_concepts(conn, doc, [
        {"name": "Ngăn xếp", "summary": TEXTS[0], "citation": TEXTS[0][:30], "chunk_id": ids[0]},
        {"name": "Hàng đợi", "summary": TEXTS[1], "citation": TEXTS[1][:30], "chunk_id": ids[1]},
    ])


def test_srs_items_get_concept_from_citation_chunk(conn):
    doc = seed_document(conn)
    stack, queue = _concepts(conn, doc)
    db.save_study_set(conn, doc, "quiz", [
        {"question": "Điều gì đúng?", "choices": ["a1", "b1", "c1", "d1"], "answer": 0,
         "explanation": "e", "citation": TEXTS[1][:40]}])
    db.save_study_set(conn, doc, "cards", [
        {"front": "Push", "back": "Thêm ở đỉnh", "citation": TEXTS[0][:40]},
        {"front": "Lạ", "back": "Không liên quan đoạn nào", "citation": "không có trong tài liệu"},
    ])
    store.sync_srs(conn, doc, TODAY)
    got = {d["item"].get("front") or d["item"]["question"]: d["concept_id"]
           for d in store.due_items(conn, doc, TODAY)}
    assert got == {"Điều gì đúng?": queue, "Push": stack, "Lạ": None}


def test_link_by_word_overlap_needs_enough_overlap(conn):
    doc = seed_document(conn)
    stack, _ = _concepts(conn, doc)
    conn.execute("UPDATE concepts SET chunk_id = NULL")      # không ý nào gắn với đoạn
    db.save_study_set(conn, doc, "cards", [
        {"front": "ngăn xếp vào sau ra trước", "back": "LIFO", "citation": "x"},
        {"front": "thời tiết hôm nay", "back": "nắng", "citation": "x"}])
    store.sync_srs(conn, doc, TODAY)
    got = {d["item"]["front"]: d["concept_id"] for d in store.due_items(conn, doc, TODAY)}
    assert got == {"ngăn xếp vào sau ra trước": stack, "thời tiết hôm nay": None}


def test_backfill_links_rows_created_before_concepts_exist(conn):
    doc = seed_document(conn)
    db.save_study_set(conn, doc, "cards", [{"front": "Push", "back": "b", "citation": TEXTS[0][:40]}])
    store.sync_srs(conn, doc, TODAY)                          # chưa có ý nào
    assert store.due_items(conn, doc, TODAY)[0]["concept_id"] is None
    stack, _ = _concepts(conn, doc)
    store.sync_srs(conn, doc, TODAY)                          # lần sau gắn bù
    assert store.due_items(conn, doc, TODAY)[0]["concept_id"] == stack


def test_old_srs_table_without_concept_column_is_migrated(tmp_path):
    path = tmp_path / "old.db"
    conn = db.connect(path)
    doc = seed_document(conn)
    db.save_study_set(conn, doc, "cards", [{"front": "f", "back": "b", "citation": "c"}])
    conn.execute("DROP TABLE srs_items")
    conn.execute("CREATE TABLE srs_items (id INTEGER PRIMARY KEY, study_set_id INTEGER NOT NULL"
                 " REFERENCES study_sets(id) ON DELETE CASCADE, item_index INTEGER NOT NULL,"
                 " ease REAL NOT NULL DEFAULT 2.5, interval INTEGER NOT NULL DEFAULT 0,"
                 " reps INTEGER NOT NULL DEFAULT 0, due TEXT NOT NULL,"
                 " UNIQUE (study_set_id, item_index))")
    conn.execute("INSERT INTO srs_items(study_set_id, item_index, due) VALUES (1, 0, '2026-12-01')")
    conn.commit()
    conn.close()
    conn = db.connect(path)
    assert "concept_id" in {row[1] for row in conn.execute("PRAGMA table_info(srs_items)")}
    assert conn.execute("SELECT due FROM srs_items").fetchone()[0] == "2026-12-01"  # dữ liệu còn
    conn.close()


def test_practice_from_quiz_and_cards_updates_mastery(conn):
    tutor = make(conn)
    doc = seed_document(conn)
    db.save_study_set(conn, doc, "quiz", [
        {"question": "Hàng đợi hoạt động theo nguyên tắc nào?",
         "choices": ["Vào trước ra trước", "LIFO", "Cây", "Đồ thị"], "answer": 0,
         "explanation": "FIFO", "citation": TEXTS[1][:40]}])
    db.save_study_set(conn, doc, "cards", [
        {"front": "Ngăn xếp", "back": "Vào sau ra trước", "citation": TEXTS[0][:40]}])
    finish_probe(tutor, tutor.start(doc, ""), pick=wrong)   # mọi ý xuống 0 sau đo
    levels0 = {c["name"]: c["level"] for c in store.list_concepts(conn, doc)}
    assert set(levels0.values()) == {0.0}
    tutor.confirm_plan([])
    assert tutor.phase == "practice"
    linked = [q for q in tutor.questions if q["srs_id"] is not None]
    assert {q["kind"] for q in linked} == {"quiz", "card"}
    assert all(q["concept_id"] is not None for q in linked)    # đã gắn ý
    gained = {}
    while tutor.phase == "practice":
        q = tutor.questions[tutor.index]
        if q["srs_id"] is None:
            tutor.answer(wrong(tutor))                        # câu model soạn mới: cố tình sai
        else:                                                 # câu từ quiz/thẻ: đúng, thẻ "Nhớ rõ"
            fb = tutor.answer(0 if q["kind"] == "card" else q["answer"])["feedback"]
            gained[q["concept_id"]] = fb["level"]
        tutor.next()
    names = {c["id"]: c["name"] for c in store.list_concepts(conn, doc)}
    assert {names[cid] for cid in gained} == {"Hàng đợi", "Ngăn xếp"}   # mỗi câu đúng ý của nó
    assert all(level > 0 for level in gained.values())        # trước đó 0: mức nắm vững đã tăng
    third = next(c for c in store.list_concepts(conn, doc) if c["name"] == "Ngăn xếp lời gọi")
    assert third["level"] == 0.0                              # ý không có câu nào: không đổi


# ---------- 4. Câu luyện mới cho ý yếu ----------

def _to_practice_with_one_weak(conn, llm):
    tutor, doc, snap = to_teach(conn, llm)
    first = tutor.queue[0]
    old = tutor.questions[tutor.index]["text"]
    tutor.answer(wrong(tutor))                              # sai ý đầu, đúng các ý sau
    snap = tutor.next()                                     # giảng lại ý đầu
    tutor.answer(wrong(tutor))                              # sai tiếp: ý đầu thành yếu
    snap = tutor.next()
    while snap["phase"] == "teach":
        tutor.answer(right(tutor))
        snap = tutor.next()
    return tutor, doc, snap, first, old


def test_weak_concept_gets_new_grounded_question(conn):
    llm = FakeTutorLLM()
    tutor, _doc, snap, first, old = _to_practice_with_one_weak(conn, llm)
    assert snap["phase"] == "practice"
    weak = [q for q in tutor.questions if q["concept_id"] == first]
    assert len(weak) == 1 and weak[0]["fresh"] is True
    assert weak[0]["text"] != old and not snap["notice"]
    chunk = dict(tutor._chunks())[tutor._concept(first)["chunk_id"]]
    assert weak[0]["citation"] in chunk                      # cụm căn cứ nguyên văn trong đoạn


def test_fallback_to_old_question_when_generation_fails(conn):
    # 3 câu đo + 4 câu kiểm tra (3 ý và một lần giảng lại) = 7 câu quiz đầu bình thường,
    # từ câu thứ 8 model chỉ trả rác: pha Luyện không soạn được câu mới.
    llm = FakeTutorLLM(quiz_fail_after=7)
    tutor, _doc, snap, first, _old = _to_practice_with_one_weak(conn, llm)
    assert snap["phase"] == "practice"
    reused = [q for q in tutor.questions if q["concept_id"] == first]
    assert len(reused) == 1 and reused[0]["fresh"] is False
    asked = tutor.asked[first][-1]
    assert reused[0]["text"] == asked["text"]
    assert reused[0]["choices"][reused[0]["answer"]] == asked["choices"][asked["answer"]]
    assert reused[0]["answer"] != asked["answer"]            # lựa chọn đã đảo vị trí
    assert "dùng lại câu cũ" in snap["notice"]


class RepeatQuestionLLM(FakeTutorLLM):
    """Sau `after` câu quiz, luôn trả lại ĐÚNG câu đã hỏi (để thử bộ lọc trùng) hoặc câu có căn
    cứ không có trong đoạn (để thử kiểm căn cứ)."""

    def __init__(self, mode: str, after: int):
        super().__init__()
        self.mode, self.after, self.quizzes = mode, after, 0
        self.first_question: dict[str, str] = {}

    def __call__(self, prompt, grammar=None):
        raw = super().__call__(prompt, grammar)
        if self.calls[-1] != "quiz":
            return raw
        self.quizzes += 1
        data = json.loads(raw)
        chunk = _chunk_of(prompt)
        if self.quizzes <= self.after:
            self.first_question[chunk] = data["question"]
            return raw
        if self.mode == "repeat":
            data["question"] = self.first_question.get(chunk, data["question"])
        else:
            data["citation"] = "một cụm hoàn toàn không có trong đoạn nào cả"
        return json.dumps(data, ensure_ascii=False)


@pytest.mark.parametrize("mode", ["repeat", "ungrounded"])
def test_new_practice_question_is_deduped_and_grounded(conn, mode):
    # 3 câu đo + 4 câu kiểm tra = 7 câu đầu bình thường; từ câu 8 trở đi lặp hoặc mất căn cứ.
    llm = RepeatQuestionLLM(mode, after=7)
    tutor, _doc, snap, first, _old = _to_practice_with_one_weak(conn, llm)
    assert snap["phase"] == "practice"
    weak = [q for q in tutor.questions if q["concept_id"] == first]
    assert len(weak) == 1 and weak[0]["fresh"] is False      # bị loại, rơi về câu cũ
    assert "dùng lại câu cũ" in snap["notice"]


# ---------- 5. Nghĩ thành lời ----------

def test_clean_thought():
    assert prompts.clean_thought("  a\n\tb \x00 c  ") == "a b c"
    assert len(prompts.clean_thought("x" * 1000)) == prompts.MAX_THOUGHT


def test_thought_targets_reexplanation(conn):
    llm = FakeTutorLLM()
    tutor, _doc, snap = to_teach(conn, llm)
    first = snap["lesson"]["name"]
    q = tutor.questions[tutor.index]
    bad = wrong(tutor)
    tutor.answer(bad, thought="Tôi nghĩ ngăn xếp là vào trước ra trước")
    snap = tutor.next()
    assert snap["lesson"]["name"] == first and snap["lesson"]["retry"]
    assert snap["lesson"]["targeted"] is True
    prompt = [p for p, k in zip(llm.prompts, llm.calls, strict=True) if k == "explain"][-1]
    assert "Tôi nghĩ ngăn xếp là vào trước ra trước" in prompt
    assert q["choices"][bad] in prompt                       # nêu cả lựa chọn sai đã bấm
    assert "chỗ nào trong đó chưa đúng" in prompt
    assert snap["lesson"]["explanation"].startswith("Chỗ bạn hiểu chưa đúng: Tôi nghĩ ngăn xếp")
    assert snap["lesson"]["citation"] in TEXTS[0]            # vẫn bám đúng chữ trong tài liệu
    assert tutor.thought == ""                               # dùng xong thì xoá


def test_no_thought_means_plain_retry_and_correct_answer_ignores_it(conn):
    llm = FakeTutorLLM()
    tutor, _doc, _snap = to_teach(conn, llm)
    tutor.answer(wrong(tutor))                               # không viết gì
    tutor.next()
    prompt = [p for p, k in zip(llm.prompts, llm.calls, strict=True) if k == "explain"][-1]
    assert "cách hiểu của họ" not in prompt and "Lựa chọn sai" in prompt
    tutor2, _, _ = to_teach(db.connect(":memory:"), llm)
    tutor2.answer(right(tutor2), thought="viết cho vui")     # đúng thì không giảng lại
    nxt = tutor2.next()
    assert not nxt["lesson"]["retry"] and tutor2.thought == ""


def test_thought_is_ignored_outside_teach(conn):
    tutor = make(conn)
    doc = seed_document(conn)
    tutor.start(doc, "")
    tutor.answer(wrong(tutor), thought="ghi chú ở pha Đo")
    assert tutor.thought == ""


def test_ungrounded_reexplanation_is_still_rejected(conn):
    class Ungrounded(FakeTutorLLM):
        def __call__(self, prompt, grammar=None):
            raw = super().__call__(prompt, grammar)
            if self.calls[-1] == "explain" and "cách hiểu của họ" in prompt:
                data = json.loads(raw)
                data["citation"] = "câu bịa không có trong tài liệu nào hết"
                return json.dumps(data, ensure_ascii=False)
            return raw

    tutor, _doc, _snap = to_teach(conn, Ungrounded())
    tutor.answer(wrong(tutor), thought="hiểu sai")
    nxt = tutor.next()                                       # giảng lại bị loại: đi tiếp, không bịa
    assert not nxt["lesson"] or not nxt["lesson"]["retry"]


def test_practice_in_active_lesson_prioritizes_session_weak_and_filters_unrelated_srs(conn):
    doc = seed_document(conn)
    # Thêm 6 mục SRS cũ từ tab Quiz/Flashcard (gồm 1 mục không gắn ý, 5 mục của Hàng đợi).
    db.save_study_set(conn, doc, "cards", [
        {"front": "Mục lạc", "back": "không khớp", "citation": "không có trong tài liệu"},
    ])
    db.save_study_set(conn, doc, "quiz", [
        {
            "question": f"Câu hàng đợi số {i}?",
            "choices": ["A1", "B1", "C1", "D1"],
            "answer": 0,
            "explanation": "FIFO",
            "citation": TEXTS[1][:40],
        }
        for i in range(5)
    ])
    tutor = make(conn)
    snap = finish_probe(tutor, tutor.start(doc, ""))
    stack_id = next(item["id"] for item in snap["plan"] if item["name"] == "Ngăn xếp")
    snap = tutor.confirm_plan([stack_id])
    assert snap["phase"] == "teach"
    # Trả lời sai cả 2 lần để Ngăn xếp thành ý yếu.
    tutor.answer(wrong(tutor))
    tutor.next()
    tutor.answer(wrong(tutor))
    snap = tutor.next()
    assert snap["phase"] == "practice"
    # Ý yếu của buổi học phải có mặt, không bị 6 câu SRS cũ của ý khác đẩy ra ngoài.
    assert any(q.get("concept_id") == stack_id and q.get("srs_id") is None for q in tutor.questions)
    # Không kéo mục lạc (concept_id=None) hoặc ý không chọn trong Kế hoạch.
    assert all(q.get("concept_id") == stack_id for q in tutor.questions)
