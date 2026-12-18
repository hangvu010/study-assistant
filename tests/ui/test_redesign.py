"""Giao diện mới: token, icon, bố cục tab, panel nguồn, trạng thái trống/đang tải/lỗi, xoá."""
import re

import pytest
from PySide6.QtWidgets import QApplication

from study_assistant.storage import db
from study_assistant.ui import icons
from study_assistant.ui.main_window import VIEWS, MainWindow
from study_assistant.ui.qss import build_qss
from study_assistant.ui.tokens import DARK, LIGHT, as_dict
from study_assistant.ui.workers import BackendWorker

pytestmark = pytest.mark.ui
HEX = re.compile(r"^#[0-9a-f]{6}$")


class _Models:
    def release_all(self):
        pass


def _window(qtbot, path, notebook=True, document=False):
    conn = db.connect(path)
    if notebook:
        nb = db.create_notebook(conn, "Môn")
        if document:
            db.add_document(conn, nb, "Bài 1", "bai1.pdf", "sha1", 3, "pdf")
            db.set_document_status(conn, 1, "indexed")
            conn.commit()
    conn.close()
    worker = BackendWorker(db_path=path, models=_Models(), pipeline_factory=lambda *a: None)
    window = MainWindow(worker=worker, db_path=path, warmup=False)
    qtbot.addWidget(window)
    return window


def test_palettes_share_keys_and_use_hex_colors():
    light, dark = as_dict(LIGHT), as_dict(DARK)
    assert light.keys() == dark.keys()
    for colors in (light, dark):
        for key, value in colors.items():
            if key != "name":
                assert HEX.match(value), (key, value)


def test_qss_comes_from_tokens_without_gradients():
    for p in (LIGHT, DARK):
        qss = build_qss(p)
        assert p.bg in qss and p.accent in qss and p.border in qss
        assert "gradient" not in qss.lower()


def test_every_icon_renders():
    QApplication.instance() or QApplication([])
    names = icons.available()
    for needed in ("send", "file-plus", "trash-2", "panel-right", "sun", "moon", "layers"):
        assert needed in names
    for name in names:
        assert not icons.icon(name, "#123456").isNull()


def test_tabs_in_order_and_show_view(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db")
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    assert titles == ["Hỏi đáp", "Tóm tắt", "Quiz", "Flashcard", "Học cùng trợ lý"]
    for name in VIEWS:
        window.show_view(name)
        assert window.current_view() == name
    window.close()


def test_right_panel_collapses_and_reopens_on_citation(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db")
    window.show()
    assert window.right_panel.isVisible()
    window.panel_btn.click()
    assert not window.right_panel.isVisible()
    window._add_citation_item("a.docx · đoạn 2", "a.docx", 2, "trích")
    window._open_citation(window.citations.item(0))
    assert window.right_panel.isVisible()
    window.close()


def test_status_bar_shows_model_device_timing(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db")
    assert window.model_label.text().startswith("Model: ")
    assert "chưa khởi động" in window.device_label.text()
    window._on_device("CPU")
    assert window.device_label.text() == "Thiết bị: CPU"
    window.close()


def test_empty_states_follow_notebook_and_documents(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "none.db", notebook=False)
    assert window.chat_state.state == "empty"
    assert window.chat_state.empty_title.text() == "Chưa có notebook"
    window.close()
    window = _window(qtbot, tmp_path / "nodoc.db")
    assert window.chat_state.empty_title.text() == "Notebook chưa có tài liệu"
    assert not window.docs_empty.isHidden()
    for state in (window.summary_state, window.quiz_state, window.cards_state):
        assert state.state == "empty"
    assert window.tutor_state.state == "empty"
    window.close()
    window = _window(qtbot, tmp_path / "doc.db", document=True)
    assert window.chat_state.state == "content"
    assert window.docs_empty.isHidden()
    window.close()


def test_document_row_shows_ingest_status(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db", document=True)
    label = window.documents.itemWidget(window.documents.item(0))
    assert "đã lập chỉ mục" in label.text()
    assert window.documents.item(0).text() == "Bài 1 (3 trang)"
    window.close()


def test_selecting_document_sets_study_empty_states(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db", document=True)
    window.documents.setCurrentRow(0)
    assert window.delete_doc_btn.isEnabled()
    assert window.summary_state.empty_title.text() == "Chưa có tóm tắt"
    assert window.quiz_state.empty_title.text() == "Chưa có quiz"
    assert window.quiz_doc.text() == "Từ: Bài 1"
    window.close()


def test_quiz_loading_then_empty_result(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db", document=True)
    window.documents.setCurrentRow(0)
    window._request_quiz()
    assert window.current_view() == "quiz"
    assert window.quiz_state.state == "loading"
    assert not window.quiz_btn.isEnabled()
    window._on_quiz([])
    assert window.quiz_state.state == "empty"
    assert window.quiz_btn.isEnabled()
    window.close()


def test_errors_show_in_place_not_in_dialog(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db", document=True)
    window._on_failed("Lỗi khi tạo quiz: JSON hỏng")
    assert window.quiz_state.state == "error"
    window._on_failed("Lỗi khi tạo thẻ: hết bộ nhớ")
    assert window.cards_state.state == "error"
    window._on_failed("Lỗi khi trả lời: model chưa có")
    assert not window.error_banner.isHidden()
    assert "model chưa có" in window.error_banner.text()
    window.close()


def test_brief_error_shows_retry(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db", document=True)
    window._show_brief({"summary": "", "questions": [], "error": "hỏng"})
    assert window.summary_state.state == "error"
    assert not window.summary_state.error_action.isHidden()
    window._show_brief({"summary": "Tóm tắt.", "questions": ["A?", "B?", "C?"]})
    assert window.summary_state.state == "content"
    assert window.summary_question_buttons[1].text() == "B?"
    window.close()


def test_delete_document_without_chunks(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db", document=True)
    window.documents.setCurrentRow(0)
    window._delete_document(confirm=False)
    assert window.documents.count() == 0
    assert window.chat_state.empty_title.text() == "Notebook chưa có tài liệu"
    window.close()


def test_theme_toggle_recolors_chat(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "a.db")
    window.apply_theme_name("light")
    window.theme_btn.click()
    assert window._theme == "dark"
    assert window.chat._palette is DARK
    window.apply_theme_name("light")
    assert window.chat._palette is LIGHT
    window.close()


def test_corrupt_cached_brief_shows_empty_and_refresh_button(qtbot, tmp_path):
    path = tmp_path / "corrupt_brief.db"
    window = _window(qtbot, path, document=True)
    db.save_brief(
        window.conn, 1, "2 đến 4 câu tiếng Việt",
        ["Câu hỏi 1: A?", "Câu hỏi 2: B?", "Câu hỏi 3: C?"],
    )
    window.documents.setCurrentRow(0)
    assert window.summary_state.state == "empty"
    window._show_brief({"summary": "Tóm tắt thật về tài liệu.", "questions": ["A?", "B?", "C?"]})
    assert window.summary_state.state == "content"
    assert window.summary_refresh_btn.isEnabled()
    window.summary_refresh_btn.click()
    assert window.summary_state.state == "loading"
    window.close()


def test_language_selector_switches_between_vi_and_source(qtbot, tmp_path):
    window = _window(qtbot, tmp_path / "lang.db", document=True)
    values = [window.lang_box.itemData(i) for i in range(window.lang_box.count())]
    assert values == ["vi", "source"]
    seen = []
    window.language_changed.connect(seen.append)
    idx = window.lang_box.findData("source")
    window.lang_box.setCurrentIndex(idx)
    assert window.output_language() == "source"
    assert seen[-1] == "source"
    window.lang_box.setCurrentIndex(window.lang_box.findData("vi"))
    window.close()


def test_document_checkboxes_track_selected_sources(qtbot, tmp_path):
    from PySide6.QtCore import Qt

    path = tmp_path / "sources.db"
    window = _window(qtbot, path, document=True)
    db.add_document(window.conn, window.current_notebook(), "Bài 2", "bai2.pdf", "sha2", 2, "pdf")
    db.set_document_status(window.conn, 2, "indexed")
    window.conn.commit()
    window._refresh_documents()
    assert [
        window.documents.item(i).checkState() for i in range(window.documents.count())
    ] == [Qt.CheckState.Checked, Qt.CheckState.Checked]
    assert window.checked_document_ids() == [1, 2]
    seen = []
    window.selected_sources_changed.connect(seen.append)
    window.documents.item(1).setCheckState(Qt.CheckState.Unchecked)
    assert window.checked_document_ids() == [1]
    assert seen[-1] == [1]
    window.close()
