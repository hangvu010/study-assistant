import pytest

from study_assistant.ui.study_pane import StudyPane

pytestmark = pytest.mark.ui

QUIZ = [{
    "question": "LIFO là gì?",
    "choices": ["vào sau ra trước", "FIFO", "cây", "hàng"],
    "answer": 0,
    "explanation": "Lấy phần mới nhất.",
    "citation": "ngăn xếp là LIFO",
}, {
    "question": "Push làm gì?",
    "choices": ["thêm", "xóa", "tìm", "sắp"],
    "answer": 0,
    "explanation": "Thêm lên đỉnh.",
    "citation": "push thêm",
}]


def test_quiz_score_and_card_flip(qtbot):
    pane = StudyPane()
    qtbot.addWidget(pane)
    pane.show_quiz(QUIZ)
    pane.choice_buttons[1].click()
    assert pane.score_label.text() == "Điểm 0/2"
    assert pane.explain.text().startswith("Sai.")
    pane.next_btn.click()
    pane.choice_buttons[0].click()
    assert pane.score_label.text() == "Điểm 1/2"
    pane.show_cards([{"front": "Push", "back": "Thêm vào đỉnh", "citation": "push"}])
    assert pane.card_label.text() == "Push"
    pane.flip_btn.click()
    assert pane.card_label.text() == "Thêm vào đỉnh"
    pane.flip_btn.click()
    assert pane.card_label.text() == "Push"
