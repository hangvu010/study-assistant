"""Điều phối việc nạp một file PDF: đọc -> chia đoạn -> tách từ -> lưu SQLite -> embedding -> FAISS.

VÌ SAO tách thành "service": giao diện (UI) và dòng lệnh (CLI) cùng gọi một hàm này,
nên logic chỉ viết một lần và test được mà không cần mở cửa sổ.
"""
import hashlib
import threading
from collections.abc import Callable
from pathlib import Path

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.index import faiss_store
from study_assistant.ingest.chunker import chunk_pages
from study_assistant.ingest.loaders import load_document
from study_assistant.nlp.token_counter import make_e5_counter
from study_assistant.nlp.vi_tokenize import segment
from study_assistant.storage import db


class IngestCancelled(Exception):
    """Người dùng bấm Hủy giữa chừng. Không phải lỗi dữ liệu."""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _stop_if_cancelled(cancel: threading.Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise IngestCancelled()


def ingest_pdf(conn, models: ModelManager, notebook_id: int, path: Path | str,
               progress: Callable[[int, str], None] = lambda pct, msg: None,
               faiss_dir: Path | None = None,
               cancel: threading.Event | None = None) -> dict:
    """Giữ tên cũ cho test và CLI. Mọi đuôi file đi qua ingest_file."""
    return ingest_file(conn, models, notebook_id, path, progress, faiss_dir, cancel)


def ingest_file(conn, models: ModelManager, notebook_id: int, path: Path | str,
                progress: Callable[[int, str], None] = lambda pct, msg: None,
                faiss_dir: Path | None = None,
                cancel: threading.Event | None = None) -> dict:
    """Nạp 1 tài liệu vào notebook. Trả về dict tóm tắt (để in ra hoặc hiện lên UI)."""
    path = Path(path)
    sha = file_sha256(path)
    if db.find_document(conn, notebook_id, sha):
        return {"skipped": True, "reason": "File này đã có trong notebook."}

    try:
        progress(5, "Đang đọc tài liệu...")
        _stop_if_cancelled(cancel)
        pages, warnings = load_document(path)

        progress(20, "Đang chia đoạn...")
        _stop_if_cancelled(cancel)
        chunks = chunk_pages(pages, make_e5_counter())
        if not chunks:
            raise ValueError("Không trích được đoạn văn nào từ tài liệu.")

        progress(35, "Đang tách từ tiếng Việt...")
        segmented = [segment(c.text) for c in chunks]
        _stop_if_cancelled(cancel)

        # Ghi SQLite trong một transaction: lỗi giữa chừng thì rollback, không để dữ liệu dở dang.
        kind = path.suffix.lower().lstrip(".")
        with conn:
            doc_id = db.add_document(
                conn, notebook_id, path.stem, str(path), sha, len(pages), kind,
            )
            chunk_ids = db.insert_chunks(conn, notebook_id, doc_id, chunks, segmented)

        progress(50, f"Đang tạo embedding cho {len(chunks)} đoạn...")
        try:
            _stop_if_cancelled(cancel)
            # Khóa model chỉ quanh embedding, không quanh lúc đọc file, để luồng hỏi vẫn chạy.
            with models.hold():
                _stop_if_cancelled(cancel)
                embedder = models.get_embedder()
                vectors = embedder.encode_passages([c.text for c in chunks])
                # Chỉ ghi FAISS sau khi SQLite đã lưu xong, để id trong FAISS luôn trỏ tới chunk có thật.
                faiss_store.add(faiss_dir or config.faiss_dir(), notebook_id, chunk_ids, vectors)
        except Exception:
            with conn:
                conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))  # xoá dây chuyền chunk
            raise
    except IngestCancelled:
        return {"skipped": True, "cancelled": True, "reason": "Đã hủy nạp tài liệu."}

    with conn:
        db.set_document_status(conn, doc_id, "indexed")

    progress(100, "Xong.")
    return {"skipped": False, "document_id": doc_id, "pages": len(pages),
            "chunks": len(chunks), "warnings": warnings, "kind": kind}


def delete_document(conn, notebook_id: int, document_id: int, faiss_dir: Path | None = None) -> int:
    """Xoá một tài liệu khỏi SQLite, FTS5 và FAISS. Trả về số đoạn đã xoá.

    Thứ tự: lấy id các đoạn trước, gỡ vector khỏi FAISS, rồi mới xoá hàng trong SQLite.
    Nếu làm ngược lại thì mất danh sách id và FAISS còn vector "mồ côi".
    """
    chunk_ids = db.document_chunk_ids(conn, document_id)
    if chunk_ids:
        faiss_store.remove(faiss_dir or config.faiss_dir(), notebook_id, chunk_ids)
    db.delete_document(conn, document_id)
    return len(chunk_ids)


def delete_notebook(conn, notebook_id: int, faiss_dir: Path | None = None) -> None:
    """Xoá notebook, mọi tài liệu và file FAISS riêng của nó."""
    db.delete_notebook(conn, notebook_id)
    index_file = Path(faiss_dir or config.faiss_dir()) / f"notebook_{notebook_id}.faiss"
    if index_file.exists():
        index_file.unlink()
