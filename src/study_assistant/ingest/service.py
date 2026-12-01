"""Điều phối việc nạp một file PDF: đọc -> chia đoạn -> tách từ -> lưu SQLite -> embedding -> FAISS.

VÌ SAO tách thành "service": giao diện (UI) và dòng lệnh (CLI) cùng gọi một hàm này,
nên logic chỉ viết một lần và test được mà không cần mở cửa sổ.
"""
import hashlib
from collections.abc import Callable
from pathlib import Path

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.index import faiss_store
from study_assistant.ingest.chunker import chunk_pages
from study_assistant.ingest.loaders.pdf import load_pdf
from study_assistant.nlp.token_counter import make_e5_counter
from study_assistant.nlp.vi_tokenize import segment
from study_assistant.storage import db


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ingest_pdf(conn, models: ModelManager, notebook_id: int, path: Path | str,
               progress: Callable[[int, str], None] = lambda pct, msg: None,
               faiss_dir: Path | None = None) -> dict:
    """Nạp 1 PDF vào notebook. Trả về dict tóm tắt (để in ra hoặc hiện lên UI)."""
    path = Path(path)
    sha = file_sha256(path)
    if db.find_document(conn, notebook_id, sha):
        return {"skipped": True, "reason": "File này đã có trong notebook."}

    progress(5, "Đang đọc PDF...")
    pages, warnings = load_pdf(path)

    progress(20, "Đang chia đoạn...")
    chunks = chunk_pages(pages, make_e5_counter())
    if not chunks:
        raise ValueError("Không trích được đoạn văn nào từ PDF.")

    progress(35, "Đang tách từ tiếng Việt...")
    segmented = [segment(c.text) for c in chunks]

    # Ghi SQLite trong một transaction: lỗi giữa chừng thì rollback, không để dữ liệu dở dang.
    with conn:
        doc_id = db.add_document(conn, notebook_id, path.stem, str(path), sha, len(pages))
        chunk_ids = db.insert_chunks(conn, notebook_id, doc_id, chunks, segmented)

    progress(50, f"Đang tạo embedding cho {len(chunks)} đoạn...")
    try:
        embedder = models.get_embedder()
        vectors = embedder.encode_passages([c.text for c in chunks])
        # Chỉ ghi FAISS sau khi SQLite đã lưu xong, để id trong FAISS luôn trỏ tới chunk có thật.
        faiss_store.add(faiss_dir or config.faiss_dir(), notebook_id, chunk_ids, vectors)
    except Exception:
        with conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))  # xoá dây chuyền chunk
        raise
    with conn:
        db.set_document_status(conn, doc_id, "indexed")

    progress(100, "Xong.")
    return {"skipped": False, "document_id": doc_id, "pages": len(pages),
            "chunks": len(chunks), "warnings": warnings}
