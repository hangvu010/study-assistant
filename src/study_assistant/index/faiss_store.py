"""Lưu và tìm vector bằng FAISS. Mỗi notebook một file index riêng.

Hai luồng (nạp và hỏi) có thể đụng cùng một file index. Khóa module giữ thao tác
đọc/ghi nguyên vẹn; nếu không, file FAISS có thể ghi dở.

VÌ SAO mỗi notebook một file: tìm trong notebook "Toán" thì không bao giờ lẫn đoạn của
notebook "Lịch sử". Đây là cách tách notebook đơn giản và chắc chắn nhất.

VÌ SAO IndexFlatIP: so sánh câu hỏi với TẤT CẢ vector (không xấp xỉ). Vài nghìn đoạn
thì vẫn nhanh (mili giây). IP = tích vô hướng; vì vector đã chuẩn hoá độ dài = 1 nên
tích vô hướng chính là độ tương đồng cosine (1 = giống hệt).
IndexIDMap2: cho phép gắn id riêng cho vector -> dùng luôn chunk_id trong SQLite.
"""
import threading
from pathlib import Path

import faiss
import numpy as np

from study_assistant.core.types import Hit

_LOCK = threading.Lock()


def _file(folder: Path, notebook_id: int) -> Path:
    return Path(folder) / f"notebook_{notebook_id}.faiss"


def load(folder: Path, notebook_id: int, dim: int = 384):
    path = _file(folder, notebook_id)
    if not path.exists():
        return faiss.IndexIDMap2(faiss.IndexFlatIP(dim))
    # VÌ SAO đọc bằng Python rồi deserialize thay vì faiss.read_index(path):
    # trên Windows, faiss.read_index lỗi khi đường dẫn có ký tự tiếng Việt (vd C:\Users\Hà\...).
    data = np.frombuffer(path.read_bytes(), dtype=np.uint8)
    return faiss.deserialize_index(data)


def save(folder: Path, notebook_id: int, index) -> None:
    Path(folder).mkdir(parents=True, exist_ok=True)
    _file(folder, notebook_id).write_bytes(faiss.serialize_index(index).tobytes())


def add(folder: Path, notebook_id: int, chunk_ids: list[int], vectors: np.ndarray) -> None:
    with _LOCK:
        index = load(folder, notebook_id, vectors.shape[1])
        index.add_with_ids(np.asarray(vectors, dtype=np.float32), np.asarray(chunk_ids, dtype=np.int64))
        save(folder, notebook_id, index)


def remove(folder: Path, notebook_id: int, chunk_ids: list[int]) -> None:
    with _LOCK:
        index = load(folder, notebook_id)
        index.remove_ids(np.asarray(chunk_ids, dtype=np.int64))
        save(folder, notebook_id, index)


def search(folder: Path, notebook_id: int, query_vector: np.ndarray, k: int = 10) -> list[Hit]:
    with _LOCK:
        return _search_unlocked(folder, notebook_id, query_vector, k)


def _search_unlocked(folder: Path, notebook_id: int, query_vector: np.ndarray, k: int) -> list[Hit]:
    index = load(folder, notebook_id, query_vector.shape[-1])
    if index.ntotal == 0:
        return []
    scores, ids = index.search(np.asarray(query_vector, dtype=np.float32).reshape(1, -1), k)
    # FAISS trả id = -1 khi không đủ k kết quả -> bỏ đi.
    return [Hit(int(i), float(s), rank) for rank, (i, s) in enumerate(zip(ids[0], scores[0]), 1) if i != -1]
