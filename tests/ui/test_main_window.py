"""Test giao diện bằng pytest-qt, dùng pipeline GIẢ (không cần model) để chạy nhanh.

Kiểm tra hành vi: cửa sổ mở, hỏi -> luồng nền trả lời -> câu trả lời + trích dẫn hiện ra,
và luồng UI không bị chặn trong lúc luồng nền làm việc.
"""
import time

import pytest

from study_assistant.core.types import Answer, Source
from study_assistant.storage import db
from study_assistant.ui.main_window import MainWindow
from study_assistant.ui.workers import BackendWorker

pytestmark = pytest.mark.ui


class FakeModels:
    def release_all(self):
        pass


class FakePipeline:
    def __init__(self, conn, models):
        pass

    def ask(self, notebook_id, question, on_token=None):
        time.sleep(1.0)  # giả vờ LLM đang nghĩ 1 giây
        on_token("Ngăn xếp là LIFO [1].")
        return Answer("Ngăn xếp là LIFO [1].", [Source(1, 7, "Bài giảng", 3, 3, "...")])


@pytest.fixture
def window(qtbot, tmp_path):
    path = tmp_path / "app.db"
    conn = db.connect(path)
    db.create_notebook(conn, "Cấu trúc dữ liệu")
    conn.close()
    worker = BackendWorker(db_path=path, models=FakeModels(), pipeline_factory=FakePipeline)
    w = MainWindow(worker=worker, db_path=path)
    qtbot.addWidget(w)
    yield w
    w.close()


def test_text_areas_wrap(window):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTextEdit

    for widget in (window.citations, window.documents):
        assert widget.wordWrap()
        assert widget.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert window.answer_view.lineWrapMode() == QTextEdit.LineWrapMode.WidgetWidth
    assert window.status.wordWrap()
    item = window.citations.add_wrapped("Một câu rất dài " * 20)
    label = window.citations.itemWidget(item)
    assert label.wordWrap()


def test_suggestion_button_asks_that_question(window):
    window._show_brief({
        "summary": "Ngăn xếp là LIFO.",
        "questions": ["LIFO là gì?", "Push làm gì?", "Pop làm gì?"],
    })
    assert window.summary_label.text().startswith("Ngăn xếp")
    window.suggest_buttons[0].click()
    assert window.question.text() == "LIFO là gì?"


def test_saved_quiz_loads_for_selected_document(window):
    notebook_id = window.current_notebook()
    document_id = db.add_document(window.conn, notebook_id, "bai", "bai.pdf", "abc", 1, "pdf")
    db.save_study_set(window.conn, document_id, "quiz", [{
        "question": "LIFO là gì?",
        "choices": ["a", "b", "c", "d"],
        "answer": 0,
        "explanation": "Lấy phần mới nhất.",
        "citation": "ngăn xếp",
    }])
    window._refresh_documents()
    window.documents.setCurrentRow(0)
    window._load_saved_study()
    assert window.study_pane.prompt.text() == "LIFO là gì?"


def test_window_opens_with_notebook(window):
    assert window.notebook_box.count() == 1
    assert window.notebook_box.currentText() == "Cấu trúc dữ liệu"


def test_ask_shows_answer_and_citation_without_freezing(window, qtbot):
    window.question.setText("Ngăn xếp là gì?")
    t0 = time.perf_counter()
    window.ask_btn.click()
    assert time.perf_counter() - t0 < 0.2       # bấm nút trả về ngay, không đợi 1 giây
    assert not window.ask_btn.isEnabled()       # khoá nút trong lúc chờ
    with qtbot.waitSignal(window.worker.answer_ready, timeout=5000):
        pass
    # Signal về trước slot vẽ. Đợi khung chat và danh sách trích dẫn kịp cập nhật.
    qtbot.waitUntil(
        lambda: window.citations.count() > 0 and "LIFO" in window.answer_view.toPlainText(),
        timeout=2000,
    )
    assert window.citations.item(0).text() == "Bài giảng · trang 3"
    assert window.citations.item(0).toolTip() == "chunk 7"
    assert window.ask_btn.isEnabled()


def test_finished_answer_shows_timing(qtbot, tmp_path):
    path = tmp_path / "app.db"
    conn = db.connect(path)
    db.create_notebook(conn, "Môn")
    conn.close()

    class TimedPipeline:
        def __init__(self, conn, models):
            pass

        def ask(self, notebook_id, question, on_token=None, cancel=None):
            on_token("Đang ")
            on_token("viết")
            return Answer("Đang viết", [Source(1, 3, "a.pdf", 1, 1, "x", "a.pdf")],
                          stats={"first_token_ms": 400, "total_ms": 2100})

    worker = BackendWorker(db_path=path, models=FakeModels(), pipeline_factory=TimedPipeline)
    window = MainWindow(worker=worker, db_path=path, warmup=False)
    qtbot.addWidget(window)
    window.question.setText("Hỏi")
    window.ask_btn.click()
    with qtbot.waitSignal(window.worker.answer_ready, timeout=5000):
        pass
    qtbot.waitUntil(lambda: "token đầu" in window.chat.toPlainText(), timeout=2000)
    plain = window.chat.toPlainText()
    assert "Đang viết" in plain
    assert "token đầu 0.4s" in plain
    assert "tổng 2.1s" in plain
    window.close()


def test_mouse_click_on_citation_label_opens_pdf(qtbot, window, sample_pdf):
    from PySide6.QtCore import Qt

    window.show()
    window._add_citation_item("vi_sample.pdf · trang 2", str(sample_pdf), 2, "", "chunk 1")
    label = window.citations.itemWidget(window.citations.item(0))
    assert label is not None
    qtbot.mouseClick(label, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: window.pdf_pane._view.isVisible(), timeout=2000)
    assert window.pdf_pane.current_page_index() == 1


def test_clicking_inline_citation_in_chat_opens_pdf(qtbot, window, sample_pdf):
    window.show()
    window._add_citation_item(
        "vi_sample.pdf · trang 2", str(sample_pdf), 2, "", "chunk 1", marker=1,
    )
    window.panel_btn.click()
    assert not window.right_panel.isVisible()
    window.chat.citation_clicked.emit(1)
    qtbot.waitUntil(
        lambda: window.right_panel.isVisible() and window.pdf_pane._view.isVisible(),
        timeout=2000,
    )
    assert window.pdf_pane.current_page_index() == 1
