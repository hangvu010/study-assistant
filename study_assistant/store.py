"""SQLite: sổ tay, đoạn, FTS5 BM25, vector và lịch sử chat.

FAISS được dựng lại từ blob trong SQLite mỗi lần tìm, dưới cùng một khóa.
Chỉ mục FAISS sống lâu không an toàn khi một luồng đang nạp và một luồng đang hỏi.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from study_assistant.paths import normalize_path
from study_assistant.segment import to_fts_query
from study_assistant.types import Chunk, Citation, LoadedDocument

_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS notebooks (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id),
    path TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    UNIQUE (notebook_id, path)
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    notebook_id INTEGER NOT NULL,
    ordinal INTEGER NOT NULL,
    text TEXT NOT NULL,
    text_seg TEXT NOT NULL,
    page_start INTEGER,
    page_end INTEGER,
    label TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text_seg,
    content='chunks',
    content_rowid='id',
    tokenize = "unicode61 remove_diacritics 0 tokenchars '_'"
);

CREATE TABLE IF NOT EXISTS vectors (
    chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
    dim INTEGER NOT NULL,
    data BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id),
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

_TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text_seg) VALUES (new.id, new.text_seg);
END;

CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text_seg)
    VALUES ('delete', old.id, old.text_seg);
END;

CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text_seg)
    VALUES ('delete', old.id, old.text_seg);
    INSERT INTO chunks_fts(rowid, text_seg) VALUES (new.id, new.text_seg);
END;
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = normalize_path(path)
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.executescript(_TRIGGERS)
        self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def create_notebook(self, name: str) -> int:
        with self._lock:
            cursor = self._conn.execute(
                "INSERT INTO notebooks(name, created_at) VALUES (?, ?)",
                (name.strip(), _now()),
            )
            self._conn.commit()
            return int(cursor.lastrowid)

    def get_or_create_notebook(self, name: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT id FROM notebooks WHERE name = ?",
                (name.strip(),),
            ).fetchone()
            if row is not None:
                return int(row["id"])
        return self.create_notebook(name)

    def list_notebooks(self) -> list[sqlite3.Row]:
        with self._lock:
            return list(
                self._conn.execute("SELECT id, name, created_at FROM notebooks ORDER BY id")
            )

    def list_documents(self, notebook_id: int) -> list[sqlite3.Row]:
        with self._lock:
            return list(
                self._conn.execute(
                    "SELECT id, path, name, kind FROM documents WHERE notebook_id = ? ORDER BY id",
                    (notebook_id,),
                )
            )

    def replace_document(
        self,
        notebook_id: int,
        loaded: LoadedDocument,
        chunks: list[Chunk],
    ) -> int:
        """Nạp lại cùng một path thì xóa đoạn cũ. Sinh viên sửa file rồi nạp lại không được giữ chỉ mục cũ."""
        with self._lock:
            self._conn.execute("BEGIN")
            try:
                row = self._conn.execute(
                    "SELECT id FROM documents WHERE notebook_id = ? AND path = ?",
                    (notebook_id, loaded.path),
                ).fetchone()
                if row is None:
                    cursor = self._conn.execute(
                        "INSERT INTO documents(notebook_id, path, name, kind) VALUES (?, ?, ?, ?)",
                        (notebook_id, loaded.path, loaded.name, loaded.kind),
                    )
                    document_id = int(cursor.lastrowid)
                else:
                    document_id = int(row["id"])
                    self._conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
                for ordinal, chunk in enumerate(chunks):
                    self._conn.execute(
                        """
                        INSERT INTO chunks(
                            document_id, notebook_id, ordinal, text, text_seg,
                            page_start, page_end, label
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            document_id,
                            notebook_id,
                            ordinal,
                            chunk.text,
                            chunk.text_seg,
                            chunk.page_start,
                            chunk.page_end,
                            chunk.label,
                        ),
                    )
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise
            return document_id

    def chunk_ids_for_document(self, document_id: int) -> list[int]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id FROM chunks WHERE document_id = ? ORDER BY ordinal",
                (document_id,),
            ).fetchall()
        return [int(row["id"]) for row in rows]

    def save_vectors(self, chunk_ids: list[int], matrix: np.ndarray) -> None:
        with self._lock:
            for chunk_id, vector in zip(chunk_ids, matrix, strict=True):
                array = np.asarray(vector, dtype=np.float32)
                self._conn.execute(
                    """
                    INSERT INTO vectors(chunk_id, dim, data) VALUES (?, ?, ?)
                    ON CONFLICT(chunk_id) DO UPDATE SET dim = excluded.dim, data = excluded.data
                    """,
                    (chunk_id, int(array.shape[0]), array.tobytes()),
                )
            self._conn.commit()

    def search_bm25(self, notebook_id: int, query: str, limit: int = 8) -> list[int]:
        match = to_fts_query(query)
        if not match:
            return []
        sql = """
            SELECT c.id AS id
            FROM chunks_fts
            JOIN chunks c ON c.id = chunks_fts.rowid
            WHERE chunks_fts MATCH ? AND c.notebook_id = ?
            ORDER BY bm25(chunks_fts)
            LIMIT ?
        """
        with self._lock:
            try:
                rows = self._conn.execute(sql, (match, notebook_id, limit)).fetchall()
            except sqlite3.OperationalError:
                return []
        return [int(row["id"]) for row in rows]

    def search_dense(self, notebook_id: int, query_vector: np.ndarray, limit: int = 8) -> list[tuple[int, float]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT v.chunk_id AS chunk_id, v.data AS data, v.dim AS dim
                FROM vectors v
                JOIN chunks c ON c.id = v.chunk_id
                WHERE c.notebook_id = ?
                """,
                (notebook_id,),
            ).fetchall()
        if not rows:
            return []
        import faiss

        matrix = np.vstack(
            [np.frombuffer(row["data"], dtype=np.float32).copy() for row in rows]
        )
        query = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        if query.shape[1] != matrix.shape[1]:
            return []
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        scores, indices = index.search(query, min(limit, len(rows)))
        found: list[tuple[int, float]] = []
        for score, position in zip(scores[0], indices[0], strict=True):
            if int(position) < 0:
                continue
            found.append((int(rows[int(position)]["chunk_id"]), float(score)))
        return found

    def citations_for(self, chunk_ids: list[int]) -> list[Citation]:
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        sql = f"""
            SELECT c.id AS id, c.text AS text, c.page_start AS page_start, c.label AS label,
                   d.path AS path, d.name AS name, d.kind AS kind
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.id IN ({placeholders})
        """
        with self._lock:
            rows = self._conn.execute(sql, chunk_ids).fetchall()
        by_id = {int(row["id"]): row for row in rows}
        citations: list[Citation] = []
        for chunk_id in chunk_ids:
            row = by_id.get(chunk_id)
            if row is None:
                continue
            quote = row["text"]
            if len(quote) > 400:
                quote = quote[:400] + "…"
            citations.append(
                Citation(
                    chunk_id=chunk_id,
                    path=row["path"],
                    name=row["name"],
                    kind=row["kind"],
                    page=row["page_start"],
                    label=row["label"],
                    quote=quote,
                )
            )
        return citations

    def chunk_text(self, chunk_id: int) -> str:
        with self._lock:
            row = self._conn.execute("SELECT text FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
        if row is None:
            return ""
        return str(row["text"])

    def add_message(
        self,
        notebook_id: int,
        role: str,
        content: str,
        citations: list[Citation] | tuple[Citation, ...],
    ) -> None:
        payload = json.dumps(
            [
                {
                    "chunk_id": item.chunk_id,
                    "path": item.path,
                    "name": item.name,
                    "kind": item.kind,
                    "page": item.page,
                    "label": item.label,
                    "quote": item.quote,
                }
                for item in citations
            ],
            ensure_ascii=False,
        )
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO messages(notebook_id, role, content, citations_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (notebook_id, role, content, payload, _now()),
            )
            self._conn.commit()

    def list_messages(self, notebook_id: int) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT role, content, citations_json, created_at
                FROM messages WHERE notebook_id = ? ORDER BY id
                """,
                (notebook_id,),
            ).fetchall()
        messages: list[dict] = []
        for row in rows:
            raw = json.loads(row["citations_json"])
            citations = tuple(Citation(**item) for item in raw)
            messages.append(
                {
                    "role": row["role"],
                    "content": row["content"],
                    "citations": citations,
                    "created_at": row["created_at"],
                }
            )
        return messages

    def recent_dialogue(self, notebook_id: int, limit: int = 6) -> list[dict[str, str]]:
        messages = self.list_messages(notebook_id)
        dialogue: list[dict[str, str]] = []
        for item in messages[-limit:]:
            content = item["content"]
            if len(content) > 500:
                content = content[:500] + "…"
            dialogue.append({"role": item["role"], "content": content})
        return dialogue
