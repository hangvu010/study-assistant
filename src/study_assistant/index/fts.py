"""Tìm kiếm theo từ khoá bằng BM25 của SQLite FTS5.

BM25 cho điểm cao khi: đoạn chứa từ của câu hỏi, chứa nhiều lần, và từ đó HIẾM
trong cả kho (từ hiếm như "quicksort" quan trọng hơn từ phổ biến như "dữ_liệu").
Chỉ mục FTS5 được tạo và tự cập nhật bởi trigger trong 0001_init.sql.
"""
import re
import sqlite3

from study_assistant.core.types import Hit
from study_assistant.nlp.vi_tokenize import (
    has_vietnamese_diacritics,
    query_terms,
    segment,
    to_fts_query,
)

LABEL_REF_RE = re.compile(
    r"\b(ví\s+dụ|bài\s+tập|bài|mục|chương|phần|hình|bảng|câu|step|part|section|example|figure|table)"
    r"\s+(\d+(?:\.\d+)*)\b",
    re.IGNORECASE,
)


def _scope_filter(notebook_id: int, document_ids: list[int] | None) -> tuple[str, list]:
    params: list = [notebook_id]
    doc_filter = ""
    if document_ids is not None:
        marks = ",".join("?" * len(document_ids))
        doc_filter = f" AND c.document_id IN ({marks})"
        params.extend(document_ids)
    return doc_filter, params


def _run_fts(
    conn: sqlite3.Connection,
    notebook_id: int,
    fts_query: str,
    k: int,
    document_ids: list[int] | None,
) -> list[Hit]:
    if not fts_query:
        return []
    doc_filter, scope_params = _scope_filter(notebook_id, document_ids)
    params = [fts_query, *scope_params, k]
    rows = conn.execute(
        f"""SELECT c.id, bm25(chunks_fts) AS score
            FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid
            WHERE chunks_fts MATCH ? AND c.notebook_id = ?{doc_filter}
            ORDER BY score LIMIT ?""",
        params,
    ).fetchall()
    return [Hit(r["id"], -r["score"], rank) for rank, r in enumerate(rows, 1)]


def _term_df(
    conn: sqlite3.Connection,
    term: str,
    notebook_id: int,
    doc_filter: str,
    scope_params: list,
) -> int:
    row = conn.execute(
        f"""SELECT COUNT(*) FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid
            WHERE chunks_fts MATCH ? AND c.notebook_id = ?{doc_filter}""",
        [f'"{term}"', *scope_params],
    ).fetchone()
    return int(row[0]) if row else 0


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
    return _run_fts(conn, notebook_id, query, k, document_ids)


def contextual_search(
    conn: sqlite3.Connection,
    notebook_id: int,
    question: str,
    k: int = 15,
    document_ids: list[int] | None = None,
) -> tuple[list[Hit], float]:
    """Tìm BM25 kèm trọng số thích ứng cho RRF, tránh từ nền làm nhiễu truy vấn Việt–Anh."""
    if document_ids is not None and not document_ids:
        return [], 0.0
    terms = query_terms(question)
    if not terms:
        return [], 0.0

    doc_filter, scope_params = _scope_filter(notebook_id, document_ids)
    total_row = conn.execute(
        f"SELECT COUNT(*) FROM chunks c WHERE c.notebook_id = ?{doc_filter}",
        scope_params,
    ).fetchone()
    total_chunks = int(total_row[0]) if total_row else 0
    if total_chunks == 0:
        return [], 0.0

    df: dict[str, int] = {
        t: _term_df(conn, t, notebook_id, doc_filter, scope_params) for t in terms
    }

    def is_boilerplate(term: str, ratio: float) -> bool:
        if total_chunks < 6:
            return False
        limit = max(2, int(total_chunks * ratio))
        if df.get(term, 0) > limit:
            return True
        if "_" in term:
            parts = [p for p in term.split("_") if p and not p.isdigit() and len(p) > 2]
            if parts and all(_term_df(conn, p, notebook_id, doc_filter, scope_params) > limit for p in parts):
                return True
        return False

    vi_terms = [t for t in terms if has_vietnamese_diacritics(t)]
    matched_vi = [t for t in vi_terms if df[t] > 0]

    # Truy vấn tiếng Việt trên tài liệu không có chữ Việt -> chỉ giữ thuật ngữ chuyên biệt hiếm.
    if len(vi_terms) >= 2 and not matched_vi:
        specific_terms = [
            t for t in terms
            if df[t] > 0 and not t.isdigit() and not is_boilerplate(t, 0.35)
        ]
        if not specific_terms:
            return [], 0.0
        query = " OR ".join(f'"{t}"' for t in specific_terms)
        return _run_fts(conn, notebook_id, query, k, document_ids), 0.75

    # Cùng ngôn ngữ: ưu tiên bỏ các từ nền quá phổ biến nếu vẫn còn từ khóa phân biệt.
    specific_same_lang = [t for t in terms if df[t] > 0 and not is_boilerplate(t, 0.50)]
    chosen = specific_same_lang if specific_same_lang else terms
    query = " OR ".join(f'"{t}"' for t in chosen)
    return _run_fts(conn, notebook_id, query, k, document_ids), 1.0


def phrase_search(
    conn: sqlite3.Connection,
    notebook_id: int,
    question: str,
    k: int = 5,
    document_ids: list[int] | None = None,
) -> list[Hit]:
    """Khớp chính xác cụm nhãn + số (vd 'ví_dụ 1', 'bài 2', 'mục 6.4') để không bị lẫn số phổ biến."""
    if document_ids is not None and not document_ids:
        return []
    phrases: list[str] = []
    seen: set[str] = set()
    for match in LABEL_REF_RE.finditer(question):
        tokens = re.findall(r"\w+", segment(f"{match.group(1)} {match.group(2)}"))
        if len(tokens) < 2:
            continue
        phrase = " ".join(tokens)
        if phrase not in seen:
            seen.add(phrase)
            phrases.append(f'"{phrase}"')
    if not phrases:
        return []
    return _run_fts(conn, notebook_id, " OR ".join(phrases), k, document_ids)
