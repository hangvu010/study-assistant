from docx import Document
from pptx import Presentation

from study_assistant.ingest.loaders import load_document
from study_assistant.storage import db


def test_docx_cites_heading_and_paragraph(tmp_path):
    path = tmp_path / "bài.docx"
    document = Document()
    document.add_heading("Chương 1", level=1)
    document.add_paragraph("RSA là mật mã khóa công khai.")
    document.save(path)
    pages, warnings = load_document(path)
    assert warnings == []
    body = next(page for page in pages if "RSA" in page.text)
    assert body.label.startswith("Chương 1")
    assert "đoạn" in body.label


def test_pptx_cites_slide(tmp_path):
    path = tmp_path / "bài.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "Buổi 1"
    slide.placeholders[1].text = "Nội dung về AES"
    presentation.save(path)
    pages, _warnings = load_document(path)
    assert pages[0].number == 1
    assert pages[0].label == "slide 1"
    assert "AES" in pages[0].text


def test_chat_is_per_notebook(conn):
    first = db.create_notebook(conn, "Một")
    second = db.create_notebook(conn, "Hai")
    db.add_message(conn, first, "user", "Câu ở sổ một", [])
    db.add_message(conn, first, "assistant", "Trả lời", [{"marker": 1, "page_start": 2, "page_end": 2}])
    db.add_message(conn, second, "user", "Câu ở sổ hai", [])
    assert len(db.list_messages(conn, first)) == 2
    assert len(db.list_messages(conn, second)) == 1


def test_reject_unknown_suffix(tmp_path):
    odd = tmp_path / "ghi.txt"
    odd.write_text("xin chào", encoding="utf-8")
    try:
        load_document(odd)
    except ValueError as exc:
        assert "Chưa đọc được" in str(exc)
    else:
        raise AssertionError("phải từ chối đuôi lạ")
