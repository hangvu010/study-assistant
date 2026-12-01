import pymupdf

from study_assistant.ui.highlight import highlight_copy


def _pdf(path, text: str) -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    document.save(path)
    document.close()


def test_highlight_is_on_the_copy_only(tmp_path):
    source = tmp_path / "goc.pdf"
    _pdf(source, "RSA la thuat toan khoa cong khai")
    dest = tmp_path / "xem.pdf"
    assert highlight_copy(source, dest, 1, "RSA la thuat toan")
    copy = pymupdf.open(dest)
    assert copy[0].first_annot is not None
    copy.close()
    original = pymupdf.open(source)
    assert original[0].first_annot is None
    original.close()


def test_missing_quote_keeps_page_without_annot(tmp_path):
    source = tmp_path / "goc.pdf"
    _pdf(source, "RSA la thuat toan")
    dest = tmp_path / "xem.pdf"
    assert highlight_copy(source, dest, 1, "khong co chu nay") is False
    copy = pymupdf.open(dest)
    assert copy.page_count == 1
    assert copy[0].first_annot is None
    copy.close()
