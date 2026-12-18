import itertools
import re

import pytest

from study_assistant.core.types import Page
from study_assistant.ingest.chunker import chunk_pages, is_heading
from study_assistant.nlp.token_counter import word_counter
from tests.conftest import HAS_E5


def _long_pages():
    # 3 trang, mỗi trang 2 đoạn x 20 câu x 10 chữ = 400 chữ/trang
    pages = []
    for n in range(1, 4):
        paras = []
        for p in range(2):
            sentences = [f"Câu số {s} của đoạn {p} ở trang {n} có đúng mười chữ." for s in range(20)]
            paras.append(" ".join(sentences))
        pages.append(Page(n, "\n\n".join(paras)))
    return pages


def test_no_chunk_exceeds_size():
    chunks = chunk_pages(_long_pages(), word_counter, size=100, overlap=20)
    assert chunks
    assert all(c.n_tokens <= 100 for c in chunks)


def test_every_chunk_keeps_valid_page_range():
    chunks = chunk_pages(_long_pages(), word_counter, size=100, overlap=20)
    for c in chunks:
        assert 1 <= c.page_start <= c.page_end <= 3
    assert {c.page_start for c in chunks} == {1, 2, 3}


def test_consecutive_chunks_overlap():
    chunks = chunk_pages(_long_pages(), word_counter, size=100, overlap=20)
    for a, b in itertools.pairwise(chunks):
        last_sentence = re.split(r"(?<=\.)\s+", a.text)[-1]
        assert last_sentence in b.text  # câu cuối của đoạn trước được lặp ở đầu đoạn sau


def test_same_input_same_output():
    assert chunk_pages(_long_pages(), word_counter, 100, 20) == chunk_pages(_long_pages(), word_counter, 100, 20)


def test_heading_starts_new_chunk():
    body = " ".join(["Đây là một câu nội dung dài đủ mười chữ nhé."] * 15)  # 150 chữ
    pages = [Page(1, f"Chương 1. Mở đầu\n\n{body}\n\nChương 2. Nội dung\n\n{body}")]
    chunks = chunk_pages(pages, word_counter, size=400, overlap=20)
    assert len(chunks) == 2
    assert chunks[1].text.startswith("Chương 2. Nội dung")  # không lặp phần cuối chương 1 sang chương 2


def test_very_long_sentence_is_split():
    pages = [Page(1, " ".join(["chữ"] * 250))]  # một "câu" 250 chữ không có dấu chấm
    chunks = chunk_pages(pages, word_counter, size=100, overlap=10)
    assert all(c.n_tokens <= 100 for c in chunks)
    assert len(chunks) >= 3


def test_overlap_does_not_pull_page_start_backward():
    # Trang 1 khít một đoạn. Đoạn sau vẫn chứa vài chữ gối của trang 1,
    # nhưng nội dung mới nằm ở trang 2 nên page_start phải là 2.
    page1 = " ".join(f"p{i}." for i in range(10))
    page2 = "moi mot hai ba."
    chunks = chunk_pages([Page(1, page1), Page(2, page2)], word_counter, size=10, overlap=3)
    assert chunks[0].page_start == 1
    assert any(token.startswith("p") for token in chunks[1].text.split())
    assert "moi" in chunks[1].text
    assert chunks[1].page_start == 2


def test_heading_detection():
    assert is_heading("Chương 3. Tìm kiếm nhị phân")
    assert is_heading("1. Mở đầu")
    assert is_heading("2.3 Quicksort")
    assert not is_heading("45 minutes")
    assert not is_heading("8 hours (1 workday)")
    assert not is_heading("Tìm kiếm nhị phân là thuật toán tìm một giá trị trong mảng.")


def test_english_headings_start_new_chunk():
    assert is_heading("Part 1: MS Project UI")
    assert is_heading("Step 3 − Adding Exceptions to Calendar")
    assert is_heading("Chapter 2. Scheduling")
    assert is_heading("Method 1 − Inserting a Milestone")
    assert is_heading("Change Default Time Dimensions")
    assert is_heading("Change File Properties")
    assert not is_heading("Abbreviation")
    assert not is_heading("Value entered")
    assert not is_heading("Click Project tab → Properties Group → Click Change Working Time.")
    body = " ".join(["This is a sample English sentence with ten words total."] * 8)  # 80 từ
    pages = [
        Page(
            1,
            f"Part 1: MS Project UI\n\n{body}\n\nStep 3 − Adding Exceptions to Calendar\n\n{body}",
        )
    ]
    chunks = chunk_pages(pages, word_counter, size=400, overlap=20)
    assert len(chunks) == 2
    assert chunks[1].text.startswith("Step 3 − Adding Exceptions to Calendar")


def test_continuation_chunk_keeps_section_breadcrumb_and_token_limit():
    s1 = "This sentence explains default rules for work resources in the project schedule."
    s2 = "Another sentence about resource calendar exceptions not being overwritten by project updates."
    long_body = " ".join([s1, s2] * 6)
    pages = [
        Page(
            5,
            f"Step 4 − Setting up Resource Calendar\n\n{long_body}",
        )
    ]
    chunks = chunk_pages(pages, word_counter, size=60, overlap=10)
    assert len(chunks) >= 2
    assert chunks[0].text.startswith("Step 4 − Setting up Resource Calendar")
    assert not chunks[0].text.startswith("[Step 4")
    assert chunks[1].text.startswith("[Step 4 − Setting up Resource Calendar]\n")
    assert all(c.n_tokens <= 60 for c in chunks)


@pytest.mark.skipif(not HAS_E5, reason="chưa tải tokenizer e5 (scripts/download_models.py)")
def test_real_tokenizer_never_exceeds_512_with_prefix(sample_pdf):
    from study_assistant.ingest.loaders.pdf import load_pdf
    from study_assistant.nlp.token_counter import make_e5_counter
    count = make_e5_counter()
    pages, _ = load_pdf(sample_pdf)
    for size, overlap in [(450, 60), (120, 30)]:
        for c in chunk_pages(pages, count, size, overlap):
            assert count("passage: " + c.text) + 2 <= 512  # +2 cho token <s> và </s>
