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
    # Highlight đã "nướng" vào nội dung trang (bake), nên bản sao có hình vẽ, bản gốc thì không.
    copy = pymupdf.open(dest)
    assert copy[0].get_drawings()
    copy.close()
    original = pymupdf.open(source)
    assert original[0].first_annot is None
    assert not original[0].get_drawings()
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


def test_highlight_is_visible_in_qt_pdf_render(tmp_path, qtbot):
    """QPdfView không vẽ annotation. Bản sao phải có màu vàng ngay trong nội dung trang."""
    from pathlib import Path

    from PySide6.QtCore import QSize
    from PySide6.QtPdf import QPdfDocument

    source = Path(__file__).resolve().parents[1] / "fixtures" / "vi_sample.pdf"
    with pymupdf.open(source) as original:
        quote = " ".join(original[0].get_text().split())
    dest = tmp_path / "copy.pdf"
    assert highlight_copy(source, dest, 1, quote)
    document = QPdfDocument()
    document.load(str(dest))
    image = document.render(0, QSize(595, 842))
    yellow = 0
    for x in range(0, image.width(), 3):
        for y in range(0, 120, 2):
            color = image.pixelColor(x, y)
            if color.red() > 200 and color.green() > 200 and color.blue() < 120:
                yellow += 1
    assert yellow > 50


def test_highlight_copy_range_finds_quote_on_second_page(tmp_path):
    from study_assistant.ui.highlight import highlight_copy_range

    source = tmp_path / "two_pages.pdf"
    document = pymupdf.open()
    page1 = document.new_page()
    page1.insert_text((72, 72), "Trang mot khong chua trich dan")
    page2 = document.new_page()
    page2.insert_text((72, 72), "RSA la thuat toan khoa cong khai")
    document.save(source)
    document.close()

    dest = tmp_path / "xem.pdf"
    matched_page = highlight_copy_range(source, dest, 1, 2, "RSA la thuat toan khoa cong khai")
    assert matched_page == 2
    copy = pymupdf.open(dest)
    assert not copy[0].get_drawings()
    assert copy[1].get_drawings()
    copy.close()
