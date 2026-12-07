"""Smoke test giao diện "Học cùng trợ lý": cửa sổ thật, luồng nền thật, model giả."""
import threading

import pytest
from PySide6.QtCore import Signal, Slot

from study_assistant.storage import db
from study_assistant.ui.main_window import MainWindow
from study_assistant.ui.tutor_pane import TutorPane
from study_assistant.ui.workers import AskWorker
from tests.fake_tutor_llm import FakeTutorLLM, seed_document

pytestmark = pytest.mark.ui


class FakeModels:
    def release_all(self):
        pass

    def loaded(self):
        return []


class TutorTestWorker(AskWorker):
    """AskWorker thật (máy trạng thái thật), cộng phần nạp tài liệu rỗng để chạy một luồng."""
    ingest_done = Signal(dict)

    @Slot(int, str)
    def ingest(self, notebook_id, path):
        pass

    def shutdown(self):
        pass


def build_window(qtbot, path, llm):
    worker = TutorTestWorker(db_path=path, models=FakeModels(), tutor_complete=llm)
    w = MainWindow(worker=worker, db_path=path, warmup=False)
    qtbot.addWidget(w)
    w._refresh_documents()
    w.documents.setCurrentRow(0)
    return w


@pytest.fixture
def window(qtbot, tmp_path):
    path = tmp_path / "app.db"
    conn = db.connect(path)
    seed_document(conn)
    conn.close()
    w = build_window(qtbot, path, FakeTutorLLM())
    yield w
    w.close()


def _wait_phase(qtbot, window, phase):
    qtbot.waitUntil(lambda: window.tutor_pane.snapshot.get("phase") == phase
                    and window.tutor_state.state == "content", timeout=5000)


def _answer_all(qtbot, window, phase):
    pane = window.tutor_pane
    for _ in range(10):
        if pane.snapshot.get("phase") != phase:
            return
        pane.choice_buttons[0].click()
        qtbot.waitUntil(lambda: pane.snapshot.get("feedback") is not None, timeout=5000)
        assert pane.feedback.isVisibleTo(pane) and not pane.choice_buttons[0].isEnabled()
        pane.next_btn.click()
        qtbot.waitUntil(lambda: pane.snapshot.get("feedback") is None
                        and window.tutor_state.state == "content", timeout=5000)


def test_tutor_tab_runs_whole_session(window, qtbot):
    pane = window.tutor_pane
    assert window.tutor_btn.isEnabled()
    pane.goal.setText("")
    window.tutor_btn.click()
    assert window.current_view() == "tutor"
    _wait_phase(qtbot, window, "probe")
    assert pane.current_page == "question"
    assert pane.phase_labels["probe"].objectName() == "PhaseActive"
    assert pane.prompt.text()
    _answer_all(qtbot, window, "probe")
    _wait_phase(qtbot, window, "plan")
    assert pane.current_page == "plan" and len(pane.plan_checks) == 3
    pane.plan_checks[1].setChecked(False)          # bỏ một ý
    pane.confirm_btn.click()
    _wait_phase(qtbot, window, "teach")
    assert pane.lesson.isVisibleTo(pane) and "Căn cứ" in pane.lesson.text()
    assert window.citations.count() == 1           # nguồn của lời giảng ở panel phải
    for _ in range(10):
        if pane.snapshot["phase"] != "teach":
            break
        pane.choice_buttons[pane_answer(window)].click()
        qtbot.waitUntil(lambda: pane.snapshot.get("feedback") is not None, timeout=5000)
        pane.next_btn.click()
        qtbot.waitUntil(lambda: window.tutor_state.state == "content"
                        and pane.snapshot.get("feedback") is None, timeout=5000)
    assert pane.snapshot["phase"] in ("practice", "done")
    for _ in range(10):
        if pane.snapshot["phase"] != "practice":
            break
        pane.unknown_btn.click()
        qtbot.waitUntil(lambda: pane.snapshot.get("feedback") is not None, timeout=5000)
        pane.next_btn.click()
        qtbot.waitUntil(lambda: pane.snapshot.get("feedback") is None, timeout=5000)
    _wait_phase(qtbot, window, "done")
    assert pane.current_page == "done" and "%" in pane.done_text.text()


def pane_answer(window) -> int:
    """Đáp án đúng của câu đang hiện, đọc từ máy trạng thái trong worker (chỉ test mới làm)."""
    tutor = window.ask_worker._tutor
    return tutor.questions[tutor.index]["answer"]


def test_unknown_button_and_card_render(qtbot):
    pane = TutorPane()
    qtbot.addWidget(pane)
    chosen = []
    pane.answer_chosen.connect(chosen.append)
    snap = {"phase": "practice", "step": 1, "total": 1, "lesson": None, "feedback": None,
            "question": {"kind": "card", "text": "Hàng đợi", "concept": "",
                         "choices": ["Nhớ rõ", "Nhớ nhưng phải nghĩ lâu", "Không nhớ"]}}
    pane.render(snap)
    assert pane.prompt.text().startswith("Thẻ: Hàng đợi")
    assert pane.choice_buttons[2].isVisibleTo(pane) and not pane.choice_buttons[3].isVisibleTo(pane)
    assert not pane.unknown_btn.isVisibleTo(pane)
    pane.choice_buttons[1].click()
    assert chosen == [1]
    assert not pane.next_btn.isEnabled()           # chưa chấm thì chưa được bấm Tiếp


def test_theme_switch_keeps_session_but_new_document_resets(window, qtbot):
    window.tutor_pane.render({"phase": "plan", "plan": []})
    window.tutor_state.show_content()
    window.apply_theme_name("dark")                 # vẽ lại danh sách, chọn lại cùng tài liệu
    assert window.tutor_pane.current_page == "plan"
    assert window.tutor_state.state == "content"    # không bị thay bằng "Chưa chọn tài liệu"
    window.tutor_state.set_loading("Đang soạn lời giảng")
    window.apply_theme_name("light")
    assert window.tutor_state.state == "loading"
    other = db.add_document(window.conn, window.current_notebook(), "khác", "khác.pdf", "x", 1)
    window._refresh_documents(select_document=other)
    assert window.tutor_pane.current_page == "start"


def test_citation_with_missing_pdf_shows_text(window):
    window._add_citation_item("Bài giảng · trang 1", "/không/có/file.pdf", 1, "ngăn xếp")
    window._open_citation(window.citations.item(window.citations.count() - 1))  # không ném lỗi


def _wrong_index(window) -> int:
    tutor = window.ask_worker._tutor
    return (tutor.questions[tutor.index]["answer"] + 1) % 4


def _to_teach(qtbot, window):
    pane = window.tutor_pane
    window.tutor_btn.click()
    _wait_phase(qtbot, window, "probe")
    _answer_all(qtbot, window, "probe")
    _wait_phase(qtbot, window, "plan")
    pane.confirm_btn.click()
    _wait_phase(qtbot, window, "teach")


def test_cancel_button_returns_to_clean_state(qtbot, tmp_path):
    path = tmp_path / "app.db"
    conn = db.connect(path)
    seed_document(conn)
    conn.close()
    gate = threading.Event()
    llm = FakeTutorLLM(on_call=lambda n, _kind: gate.wait(10) if n == 2 else None)
    window = build_window(qtbot, path, llm)
    try:
        assert not window.tutor_cancel_btn.isVisibleTo(window)
        window.tutor_btn.click()
        qtbot.waitUntil(lambda: len(llm.calls) >= 2, timeout=5000)     # model đang "nghĩ"
        assert window.tutor_state.state == "loading"
        assert window.tutor_cancel_btn.isVisibleTo(window) and window.tutor_cancel_btn.isEnabled()
        window.tutor_cancel_btn.click()
        assert not window.tutor_cancel_btn.isEnabled()                  # bấm một lần là đủ
        assert "hủy" in window.status.text()
        gate.set()                                                       # lần gọi hiện tại xong
        qtbot.waitUntil(lambda: window.tutor_state.state == "content", timeout=5000)
        pane = window.tutor_pane
        assert pane.current_page == "start" and "Đã hủy" in pane.start_hint.text()
        assert not window.tutor_cancel_btn.isVisibleTo(window)
        assert window.tutor_btn.isEnabled() and window.tutor_btn.text() == "Bắt đầu buổi học"
        calls_at_cancel = len(llm.calls)
        qtbot.wait(150)
        assert len(llm.calls) == calls_at_cancel                         # không còn gọi model nữa
        window.tutor_btn.click()                                         # bắt đầu lại bình thường
        _wait_phase(qtbot, window, "probe")
    finally:
        gate.set()
        window.close()


def test_resume_after_reopening_app(qtbot, tmp_path):
    path = tmp_path / "app.db"
    conn = db.connect(path)
    seed_document(conn)
    conn.close()
    first = build_window(qtbot, path, FakeTutorLLM())
    _to_teach(qtbot, first)
    first.tutor_pane.choice_buttons[_wrong_index(first)].click()
    qtbot.waitUntil(lambda: first.tutor_pane.snapshot.get("feedback") is not None, timeout=5000)
    expected = first.tutor_pane.snapshot
    first.close()                                                         # "đóng app"
    window = build_window(qtbot, path, FakeTutorLLM())                  # "mở lại app"
    try:
        pane = window.tutor_pane
        assert pane.current_page == "start" and pane.resume_btn.isVisibleTo(pane)
        assert "pha Dạy" in pane.start_hint.text() and expected["lesson"]["name"] in \
            pane.start_hint.text()
        pane.resume_btn.click()
        qtbot.waitUntil(lambda: pane.snapshot.get("phase") == "teach"
                        and window.tutor_state.state == "content", timeout=5000)
        assert pane.snapshot["lesson"] == expected["lesson"]
        assert pane.snapshot["feedback"] == expected["feedback"]
        assert pane.snapshot["question"] == expected["question"]
        assert pane.current_page == "question" and pane.next_btn.isEnabled()
        assert window.citations.count() == 1                            # nguồn lời giảng hiện lại
        assert not pane.resume_btn.isVisibleTo(pane)
    finally:
        window.close()


def test_thought_box_reaches_reexplanation(qtbot, window):
    llm = window.ask_worker._tutor_complete
    pane = window.tutor_pane
    _to_teach(qtbot, window)
    assert pane.thought.isVisibleTo(pane) and pane.thought_label.isVisibleTo(pane)
    pane.thought.setPlainText("Tôi nghĩ ngăn xếp là vào trước ra trước")
    pane.choice_buttons[_wrong_index(window)].click()
    qtbot.waitUntil(lambda: pane.snapshot.get("feedback") is not None, timeout=5000)
    assert not pane.thought.isVisibleTo(pane)                            # đã trả lời: ẩn ô
    pane.next_btn.click()
    qtbot.waitUntil(lambda: pane.snapshot.get("lesson", {}).get("retry") is True
                    and window.tutor_state.state == "content", timeout=5000)
    prompt = [p for p, k in zip(llm.prompts, llm.calls, strict=True) if k == "explain"][-1]
    assert "Tôi nghĩ ngăn xếp là vào trước ra trước" in prompt
    assert pane.lesson.text().startswith("Chỗ bạn hiểu chưa đúng: Tôi nghĩ ngăn xếp")
    assert pane.thought.toPlainText() == ""                              # ô trống lại cho lần sau
    assert pane.thought.isVisibleTo(pane)


def test_thought_box_hidden_outside_teach(qtbot, window):
    window.tutor_btn.click()
    _wait_phase(qtbot, window, "probe")
    assert not window.tutor_pane.thought.isVisibleTo(window.tutor_pane)
