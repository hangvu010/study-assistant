"""Tìm kiếm theo từ khoá bằng BM25 của SQLite FTS5.

BM25 cho điểm cao khi: đoạn chứa từ của câu hỏi, chứa nhiều lần, và từ đó HIẾM
trong cả kho (từ hiếm như "quicksort" quan trọng hơn từ phổ biến như "dữ_liệu").
Chỉ mục FTS5 được tạo và tự cập nhật bởi trigger trong 0001_init.sql.
"""
import sqlite3

from study_assistant.core.types import Hit
from study_assistant.nlp.vi_tokenize import to_fts_query


def search(
    conn: sqlite3.Connection,
    notebook_id: int,
    question: str,
    k: int = 10,
    document_ids: list[int] | None = None,
) -> list[Hit]:
    if document_ids is not None and not document_ids:
        return []
    query = to_fts_query(question)
    if not query:          # câu hỏi toàn từ dừng / ký tự đặc biệt -> không có gì để tìm
        return []
    # bm25() của SQLite trả số ÂM: càng nhỏ (càng âm) càng liên quan -> ORDER BY tăng dần.
    # JOIN chunks và lọc notebook_id: đây là chỗ đảm bảo không lẫn tài liệu giữa các notebook.
    params: list = [query, notebook_id]
    doc_filter = ""
    if document_ids is not None:
        marks = ",".join("?" * len(document_ids))
        doc_filter = f" AND c.document_id IN ({marks})"
        params.extend(document_ids)
    params.append(k)
    rows = conn.execute(
        f"""SELECT c.id, bm25(chunks_fts) AS score
            FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid
            WHERE chunks_fts MATCH ? AND c.notebook_id = ?{doc_filter}
            ORDER BY score LIMIT ?""",
        params,
    ).fetchall()
    return [Hit(r["id"], -r["score"], rank) for rank, r in enumerate(rows, 1)]
