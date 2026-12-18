import pytest

from study_assistant.ui.chat_view import ChatView, markdown_fragment, timing_line

pytestmark = pytest.mark.ui


def test_timing_line_skips_missing_numbers():
    assert timing_line({}) == ""
    assert timing_line({"first_token_ms": 1000}) == "token đầu 1.0s"
    assert "tổng" not in timing_line({"first_token_ms": 1000})


def test_markdown_becomes_html():
    html = markdown_fragment("**đậm**")
    assert "đậm" in html
    assert "<b>" in html or "font-weight" in html


def test_finish_replaces_stream_without_duplicating(qtbot):
    view = ChatView()
    qtbot.addWidget(view)
    view.begin_user("Câu hỏi")
    view.append_token("một")
    view.append_token(" hai")
    view.finish_assistant("một hai")
    plain = view.toPlainText()
    assert plain.count("một hai") == 1
    assert "Câu hỏi" in plain
    assert "Bạn" in plain and "Trợ lý" in plain


def test_citation_markers_become_clickable_links(qtbot):
    from PySide6.QtCore import QUrl

    view = ChatView()
    qtbot.addWidget(view)
    view.finish_assistant("Ngăn xếp là LIFO [1] và FIFO [2].")
    html = view.toHtml()
    assert 'href="cite:1"' in html
    assert 'href="cite:2"' in html
    assert view.openLinks() is False
    clicked = []
    view.citation_clicked.connect(clicked.append)
    view.anchorClicked.emit(QUrl("cite:2"))
    assert clicked == [2]
    assert "Ngăn xếp là LIFO" in view.toPlainText()
