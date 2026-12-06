"""Xoá tài liệu phải dọn cả SQLite, FTS5 và FAISS."""
import numpy as np

from study_assistant.core.types import Chunk
from study_assistant.index import faiss_store
from study_assistant.ingest import service
from study_assistant.storage import db


def _doc(conn, nb, name, faiss_dir):
    doc = db.add_document(conn, nb, name, f"{name}.pdf", name, 1, "pdf")
    chunk = Chunk(text=f"ngăn xếp {name}", page_start=1, page_end=1, n_tokens=3)
    ids = db.insert_chunks(conn, nb, doc, [chunk], [f"ngăn_xếp {name}"])
    vectors = np.eye(4, dtype=np.float32)[: len(ids)]
    faiss_store.add(faiss_dir, nb, ids, vectors)
    conn.commit()
    return doc, ids


def test_delete_document_cleans_every_index(conn, tmp_path):
    nb = db.create_notebook(conn, "Môn")
    keep, keep_ids = _doc(conn, nb, "giu", tmp_path)
    gone, gone_ids = _doc(conn, nb, "xoa", tmp_path)
    db.save_brief(conn, gone, "tóm tắt", ["a", "b", "c"])
    removed = service.delete_document(conn, nb, gone, faiss_dir=tmp_path)
    assert removed == 1
    assert [d["id"] for d in db.list_documents(conn, nb)] == [keep]
    assert db.get_brief(conn, gone) is None
    assert faiss_store.load(tmp_path, nb, 4).ntotal == 1
    def fts_ids(word):
        rows = conn.execute("SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ?", (word,))
        return [row[0] for row in rows]

    assert fts_ids("giu") == keep_ids
    assert fts_ids("xoa") == []
    assert gone_ids


def test_delete_notebook_removes_faiss_file(conn, tmp_path):
    nb = db.create_notebook(conn, "Môn")
    _doc(conn, nb, "a", tmp_path)
    assert (tmp_path / f"notebook_{nb}.faiss").exists()
    service.delete_notebook(conn, nb, faiss_dir=tmp_path)
    assert db.list_notebooks(conn) == []
    assert not (tmp_path / f"notebook_{nb}.faiss").exists()
