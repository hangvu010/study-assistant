from study_assistant.chunker import chunk_blocks
from study_assistant.types import Block


def _page(page: int, count: int, prefix: str) -> Block:
    text = " ".join(f"{prefix}{i}" for i in range(count))
    return Block(text=text, page=page, label=f"trang {page}")


def test_do_dai_mac_dinh_va_overlap():
    block = _page(1, 500, "t")
    chunks = chunk_blocks([block], size=450, overlap=60)
    assert chunks[0].token_count == 450
    assert chunks[1].token_count == 110
    # 500 - 450 = 50 token mới, cộng 60 token gối.
    assert chunks[1].text.split()[0] == "t390"


def test_page_start_khong_truot_ve_trang_truoc():
    blocks = [_page(1, 50, "a"), _page(2, 50, "b")]
    chunks = chunk_blocks(blocks, size=60, overlap=20)
    assert chunks[0].page_start == 1
    assert chunks[0].page_end == 2
    # Đoạn sau bắt đầu bằng tiếng của trang 1 (phần gối) nhưng nội dung mới ở trang 2.
    assert chunks[1].text.split()[0] == "a40"
    assert "b0" in chunks[1].text.split()
    assert chunks[1].page_start == 2
    assert chunks[1].label == "trang 2"


def test_overlap_cung_trang_giu_page_start():
    chunks = chunk_blocks([_page(1, 100, "c")], size=60, overlap=20)
    assert chunks[1].page_start == 1
    assert chunks[1].page_end == 1


def test_tu_choi_overlap_lon_hon_size():
    try:
        chunk_blocks([_page(1, 10, "z")], size=10, overlap=10)
    except ValueError as exc:
        assert "overlap" in str(exc)
    else:
        raise AssertionError("phải báo overlap không hợp lệ")


def test_block_rong():
    assert chunk_blocks([Block("   ", 1, "trang 1")]) == []
