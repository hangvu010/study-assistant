import numpy as np

from study_assistant.index import faiss_store


def _vectors(n, dim=384, seed=0):
    v = np.random.default_rng(seed).normal(size=(n, dim)).astype(np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_save_load_same_results_and_unicode_path(tmp_path):
    folder = tmp_path / "Dữ liệu Hà Nội"   # đường dẫn có dấu (lỗi hay gặp trên Windows)
    vecs = _vectors(20)
    faiss_store.add(folder, 1, list(range(100, 120)), vecs)
    hits = faiss_store.search(folder, 1, vecs[5], k=3)
    assert hits[0].chunk_id == 105 and abs(hits[0].score - 1.0) < 1e-5
    again = faiss_store.search(folder, 1, vecs[5], k=3)   # đọc lại từ file
    assert [h.chunk_id for h in again] == [h.chunk_id for h in hits]


def test_remove_and_notebook_separation(tmp_path):
    vecs = _vectors(4)
    faiss_store.add(tmp_path, 1, [1, 2], vecs[:2])
    faiss_store.add(tmp_path, 2, [3, 4], vecs[2:])
    assert {h.chunk_id for h in faiss_store.search(tmp_path, 1, vecs[2], k=10)} == {1, 2}
    faiss_store.remove(tmp_path, 1, [1])
    assert [h.chunk_id for h in faiss_store.search(tmp_path, 1, vecs[0], k=10)] == [2]
    assert faiss_store.search(tmp_path, 99, vecs[0]) == []   # notebook chưa có gì
