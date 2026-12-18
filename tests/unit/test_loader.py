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
    assert clean_pdf_line("Part Part 1: 1: MS Project UI MS Project UI") == "Part 1: MS Project UI"
    normal = "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước."
    assert clean_pdf_line(normal) == normal
