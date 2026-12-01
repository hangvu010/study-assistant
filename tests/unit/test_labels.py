from study_assistant.ui.labels import citation_caption, citation_tip


def test_pdf_uses_file_name_and_page():
    text = citation_caption(
        path=r"D:\Tài liệu\bai giang dai.pdf",
        title="bai giang dai document",
        page_start=4,
        page_end=4,
    )
    assert text == "bai giang dai.pdf · trang 4"
    assert "document" not in text


def test_pdf_page_range():
    text = citation_caption(path="a.pdf", page_start=2, page_end=3)
    assert text == "a.pdf · trang 2–3"


def test_pptx_uses_slide():
    text = citation_caption(path="chuong.pptx", locator="slide 2", page_start=2)
    assert text == "chuong.pptx · slide 2"


def test_docx_keeps_section_not_long_title():
    text = citation_caption(
        path="giao-trinh.docx",
        title="một tiêu đề rất dài document",
        locator="Chương 1 · đoạn 4",
        page_start=4,
    )
    assert text == "giao-trinh.docx · Chương 1 · đoạn 4"
    assert "document" not in text


def test_chunk_id_is_only_the_tip():
    assert citation_tip(12) == "chunk 12"
    assert "12" not in citation_caption(path="a.pdf", page_start=1)
