import unicodedata

from study_assistant.core.types import Page
from study_assistant.ingest.loaders.pdf import load_pdf
from study_assistant.ingest.normalize import normalize_pages, normalize_text


def test_pdf_has_4_pages_with_correct_numbers(sample_pdf):
    pages, warnings = load_pdf(sample_pdf)
    assert [p.number for p in pages] == [1, 2, 3, 4]
    assert warnings == []
    assert pages[0].text.startswith("Chương 1. Ngăn xếp")
    assert "Hàng đợi" in pages[1].text


def test_header_and_footer_removed(sample_pdf):
    pages, _ = load_pdf(sample_pdf)
    for p in pages:
        assert "tài liệu mẫu tự soạn" not in p.text   # tiêu đề đầu trang
        assert f"Trang {p.number}" not in p.text        # số trang ở chân trang


def test_nfd_becomes_nfc():
    nfd = unicodedata.normalize("NFD", "Kiểm thử tiếng Việt")
    assert nfd != "Kiểm thử tiếng Việt"
    assert normalize_text(nfd) == "Kiểm thử tiếng Việt"


def test_short_documents_keep_repeated_lines():
    # Chỉ 2 trang thì không đủ căn cứ để coi dòng lặp là header -> giữ nguyên.
    pages = [Page(1, "Tiêu đề\n\nNội dung một"), Page(2, "Tiêu đề\n\nNội dung hai")]
    assert normalize_pages(pages)[0].text.startswith("Tiêu đề")


def test_clean_duplicated_pdf_heading():
    from study_assistant.ingest.loaders.pdf import clean_pdf_line

    assert (
        clean_pdf_line(
            "Step 3 − Adding Exceptions to Calendar Step 3 − Adding Exceptions to Calendar"
        )
        == "Step 3 − Adding Exceptions to Calendar"
    )
    assert (
        clean_pdf_line(
            "Step 5 − Change Working times for Each Resource Step 5 − Change Working times for Each Resource"
        )
        == "Step 5 − Change Working times for Each Resource"
    )
    assert clean_pdf_line("Part Part 1: 1: MS Project UI MS Project UI") == "Part 1: MS Project UI"
    assert (
        clean_pdf_line("Switching Task Switching Task – Manual to Automatic Manual to Automatic")
        == "Switching Task – Manual to Automatic"
    )
    assert clean_pdf_line("Create Summary Create Summary Task Task") == "Create Summary Task"
    normal = "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước."
    assert clean_pdf_line(normal) == normal


def test_extract_block_paragraphs_splits_fake_bold_headings():
    from study_assistant.ingest.loaders.pdf import extract_block_paragraphs

    raw_step4 = (
        "Step 4 − Setting up Resource Calendar\n"
        "Step 4 − Setting up Resource Calendar \n"
        "Just like you can change a Standard Base Calendar, you can change the work time.\n"
        "Also remember, Resource Calendar can only be applied to work resources.\n"
    )
    assert extract_block_paragraphs(raw_step4) == [
        "Step 4 − Setting up Resource Calendar",
        (
            "Just like you can change a Standard Base Calendar, you can change the work time. "
            "Also remember, Resource Calendar can only be applied to work resources."
        ),
    ]

    raw_dim = (
        "Change Default Time Dimensions\n"
        "Change Default Time Dimensions \n"
        "Click Project tab → Properties Group → Click Change Working Time → Click Options.\n"
    )
    assert extract_block_paragraphs(raw_dim) == [
        "Change Default Time Dimensions",
        "Click Project tab → Properties Group → Click Change Working Time → Click Options.",
    ]

    raw_step6 = (
        " \nStep 6 − Create Non\n"
        "Step 6 − Create Non-working Days\n"
        "working Days \n"
        "• Click Project tab → Properties group → Click Change Working Time.\n"
    )
    assert extract_block_paragraphs(raw_step6) == [
        "Step 6 − Create Non-working Days",
        "• Click Project tab → Properties group → Click Change Working Time.",
    ]


def test_normalize_separates_vietnamese_word_and_digit():
    assert normalize_text("Ví dụ1: tân số3,8Ghz và Bài1") == "Ví dụ 1: tân số 3,8Ghz và Bài 1"
    assert normalize_text("GSM900, DCS1800, 5G, H2O") == "GSM900, DCS1800, 5G, H2O"


def test_load_pdf_warns_on_low_text_image_slide(tmp_path):
    import pymupdf

    pdf_path = tmp_path / "slide_img.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Dai tan so nha mang Viet Nam")
    pix = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 20, 20), False)
    pix.clear_with(200)
    page.insert_image(pymupdf.Rect(72, 100, 200, 200), pixmap=pix)
    doc.save(str(pdf_path))
    doc.close()

    pages, warnings = load_pdf(pdf_path)
    assert len(pages) == 1
    assert any("ảnh/sơ đồ ít chữ" in w and "trang 1" in w for w in warnings)
