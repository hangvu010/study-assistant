from study_assistant.chunker import chunk_blocks
from study_assistant.loaders import load_document
from study_assistant.segment import segment, to_fts_query
from study_assistant.store import Store
from tests.support import write_pdf


def test_cum_tu_dung_dau_gach_duoi():
    tokens = segment("Học sinh học mật mã")
    assert any("_" in token for token in tokens)
    query = to_fts_query("mật mã là gì")
    assert '"mật_mã"' in query or '"mật"' in query


def test_fts_giu_dau_tieng_viet(tmp_path):
    store = Store(tmp_path / "s.sqlite")
    notebook = store.create_notebook("Mật mã")
    path = write_pdf(tmp_path / "a.pdf", ["Hệ mật mã khóa công khai dùng RSA."])
    loaded = load_document(path)
    chunks = chunk_blocks(loaded.blocks, size=50, overlap=5)
    store.replace_document(notebook, loaded, chunks)

    assert store.search_bm25(notebook, "mật mã")
    assert store.search_bm25(notebook, "mat ma") == []
    store.close()


def test_nap_lai_xoa_doan_cu(tmp_path):
    store = Store(tmp_path / "s.sqlite")
    notebook = store.create_notebook("Môn")
    path = tmp_path / "a.pdf"
    write_pdf(path, ["Từ khóa cũ là ZEBRAPATH."])
    loaded = load_document(path)
    store.replace_document(notebook, loaded, chunk_blocks(loaded.blocks, size=40, overlap=5))
    assert store.search_bm25(notebook, "ZEBRAPATH")

    write_pdf(path, ["Từ khóa mới là QUOKKAKEY."])
    loaded = load_document(path)
    store.replace_document(notebook, loaded, chunk_blocks(loaded.blocks, size=40, overlap=5))
    assert store.search_bm25(notebook, "ZEBRAPATH") == []
    assert store.search_bm25(notebook, "QUOKKAKEY")
    store.close()
