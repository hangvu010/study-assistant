from study_assistant.loaders import load_document
from tests.support import write_docx, write_pdf, write_pptx


def test_pdf_so_trang(tmp_path):
    path = write_pdf(
        tmp_path / "bài.pdf",
        ["Trang một nói về mật mã.", "Trang hai nói về RSA."],
    )
    loaded = load_document(path)
    assert loaded.kind == "pdf"
    assert [block.page for block in loaded.blocks] == [1, 2]
    assert loaded.blocks[1].label == "trang 2"
    assert "RSA" in loaded.blocks[1].text


def test_docx_trich_heading_va_doan(tmp_path):
    path = write_docx(tmp_path / "giáo trình.docx", "Chương 1", "RSA là mật mã khóa công khai.")
    loaded = load_document(path)
    assert loaded.kind == "docx"
    body = next(block for block in loaded.blocks if "RSA" in block.text)
    assert body.page is None
    assert body.label.startswith("Chương 1")
    assert "đoạn" in body.label


def test_pptx_trich_slide(tmp_path):
    path = write_pptx(tmp_path / "bài giảng.pptx", "Buổi 1", "Nội dung về AES")
    loaded = load_document(path)
    assert loaded.kind == "pptx"
    assert loaded.blocks[0].page == 1
    assert loaded.blocks[0].label == "slide 1"
    assert "AES" in loaded.blocks[0].text


def test_duong_dan_tieng_viet(tmp_path):
    folder = tmp_path / "Tài liệu ôn"
    folder.mkdir()
    path = write_pdf(folder / "chương 1.pdf", ["Mật mã cổ điển."])
    loaded = load_document(path)
    assert "chương 1.pdf" in loaded.name
    assert loaded.blocks[0].page == 1


def test_duoi_file_la(tmp_path):
    odd = tmp_path / "ghi.txt"
    odd.write_text("xin chào", encoding="utf-8")
    try:
        load_document(odd)
    except ValueError as exc:
        assert "Chưa đọc được" in str(exc)
    else:
        raise AssertionError("phải từ chối đuôi lạ")
