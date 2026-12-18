"""Kết nối SQLite và các hàm đọc/ghi notebook, tài liệu, đoạn văn, lịch sử chat.

VÌ SAO SQLite: chỉ là 1 file, có sẵn trong Python, không cần cài server, chạy offline.
VÌ SAO viết SQL trực tiếp (không dùng ORM): ít "phép thuật", đọc code là thấy câu lệnh chạy gì.
"""
import json
import sqlite3
from pathlib import Path

from study_assistant.core.types import Chunk, Source

SCHEMA_FILE = Path(__file__).parent / "migrations" / "0001_init.sql"


def connect(path: Path | str) -> sqlite3.Connection:
    """Mở CSDL và tạo bảng nếu chưa có. Mỗi luồng (thread) nên tự mở kết nối riêng."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row            # cho phép đọc cột theo tên: row["text"]
    conn.execute("PRAGMA foreign_keys = ON")  # bật để xoá notebook thì xoá luôn tài liệu, đoạn
    if str(path) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")  # luồng UI đọc được trong khi luồng nền đang ghi
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    _migrate(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    """Cột và bảng thêm sau MVP. Chạy lại nhiều lần không được lỗi."""
    chunk_cols = {row["name"] for row in conn.execute("PRAGMA table_info(chunks)")}
    if "locator" not in chunk_cols:
        conn.execute("ALTER TABLE chunks ADD COLUMN locator TEXT NOT NULL DEFAULT ''")
    doc_cols = {row["name"] for row in conn.execute("PRAGMA table_info(documents)")}
    if "kind" not in doc_cols:
        conn.execute("ALTER TABLE documents ADD COLUMN kind TEXT NOT NULL DEFAULT 'pdf'")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY,
            notebook_id INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            citations_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_messages_notebook ON messages(notebook_id);
        CREATE TABLE IF NOT EXISTS document_briefs (
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            lang TEXT NOT NULL DEFAULT 'vi',
            summary TEXT NOT NULL,
            questions_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            PRIMARY KEY (document_id, lang)
        );
        CREATE TABLE IF NOT EXISTS study_sets (
            id INTEGER PRIMARY KEY,
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK (kind IN ('quiz', 'cards')),
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    # Nâng cấp bảng document_briefs cũ (khóa chính chỉ document_id) sang (document_id, lang).
    brief_cols = {row["name"] for row in conn.execute("PRAGMA table_info(document_briefs)")}
    if "lang" not in brief_cols:
        conn.executescript(
            """
            CREATE TABLE document_briefs_v2 (
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                lang TEXT NOT NULL DEFAULT 'vi',
                summary TEXT NOT NULL,
                questions_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (document_id, lang)
            );
            INSERT INTO document_briefs_v2(document_id, lang, summary, questions_json, created_at)
            SELECT document_id, 'vi', summary, questions_json, created_at FROM document_briefs;
            DROP TABLE document_briefs;
            ALTER TABLE document_briefs_v2 RENAME TO document_briefs;
            """
        )
    from study_assistant.tutor.store import ensure_schema  # bảng của chế độ dạy (C2)

    ensure_schema(conn)
    conn.commit()


# ---------- Notebook ----------

def create_notebook(conn: sqlite3.Connection, name: str) -> int:
    """Tạo notebook mới, hoặc trả về id nếu tên đã tồn tại."""
    row = conn.execute("SELECT id FROM notebooks WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    cur = conn.execute("INSERT INTO notebooks(name) VALUES (?)", (name,))
    conn.commit()
    return cur.lastrowid


def list_notebooks(conn: sqlite3.Connection) -> list[tuple[int, str]]:
    return [(r["id"], r["name"]) for r in conn.execute("SELECT id, name FROM notebooks ORDER BY id")]


def delete_notebook(conn: sqlite3.Connection, notebook_id: int) -> None:
    conn.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))
    conn.commit()


# ---------- Tài liệu ----------

def find_document(conn: sqlite3.Connection, notebook_id: int, sha256: str) -> int | None:
    row = conn.execute(
        "SELECT id FROM documents WHERE notebook_id = ? AND sha256 = ?", (notebook_id, sha256)
    ).fetchone()
    return row["id"] if row else None


def add_document(conn, notebook_id: int, title: str, path: str, sha256: str, n_pages: int,
                 kind: str = "pdf") -> int:
    cur = conn.execute(
        "INSERT INTO documents(notebook_id, title, path, sha256, n_pages, kind)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (notebook_id, title, path, sha256, n_pages, kind),
    )
    return cur.lastrowid


def set_document_status(conn, document_id: int, status: str) -> None:
    conn.execute("UPDATE documents SET status = ? WHERE id = ?", (status, document_id))


def list_documents(conn, notebook_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, title, n_pages, status, kind, path FROM documents"
        " WHERE notebook_id = ? ORDER BY id",
        (notebook_id,),
    ).fetchall()


def document_chunk_ids(conn, document_id: int) -> list[int]:
    rows = conn.execute("SELECT id FROM chunks WHERE document_id = ?", (document_id,)).fetchall()
    return [row["id"] for row in rows]


def delete_document(conn, document_id: int) -> None:
    """Xoá tài liệu. Chunk, tóm tắt, quiz, thẻ đi theo (ON DELETE CASCADE); trigger dọn FTS5."""
    conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    conn.commit()


# ---------- Đoạn văn (chunk) ----------

def insert_chunks(conn, notebook_id: int, document_id: int,
                  chunks: list[Chunk], segmented: list[str]) -> list[int]:
    """Lưu các đoạn, trả về danh sách id (dùng làm id vector trong FAISS)."""
    ids = []
    for i, (ch, seg) in enumerate(zip(chunks, segmented)):
        cur = conn.execute(
            "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg,"
            " page_start, page_end, n_tokens, locator)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (notebook_id, document_id, i, ch.text, seg, ch.page_start, ch.page_end, ch.n_tokens,
             ch.label),
        )
        ids.append(cur.lastrowid)
    return ids


def get_sources(conn, chunk_ids: list[int]) -> dict[int, Source]:
    """Lấy chữ + tên tài liệu + số trang của các đoạn. marker tạm để 0, ContextBuilder đánh số sau."""
    if not chunk_ids:
        return {}
    marks = ",".join("?" * len(chunk_ids))
    rows = conn.execute(
        f"SELECT c.id, c.text, c.page_start, c.page_end, c.locator, d.title, d.path FROM chunks c"
        f" JOIN documents d ON d.id = c.document_id WHERE c.id IN ({marks})",
        chunk_ids,
    ).fetchall()
    return {
        r["id"]: Source(
            0, r["id"], r["title"], r["page_start"], r["page_end"], r["text"], r["path"], r["locator"],
        )
        for r in rows
    }


def add_message(conn, notebook_id: int, role: str, content: str, citations: list[dict]) -> None:
    conn.execute(
        "INSERT INTO messages(notebook_id, role, content, citations_json) VALUES (?, ?, ?, ?)",
        (notebook_id, role, content, json.dumps(citations, ensure_ascii=False)),
    )
    conn.commit()


def list_messages(conn, notebook_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, role, content, citations_json, created_at FROM messages"
        " WHERE notebook_id = ? ORDER BY id",
        (notebook_id,),
    ).fetchall()


def chunk_texts(conn, document_id: int, limit: int | None = 6) -> list[str]:
    """limit=None lấy mọi đoạn của tài liệu (quiz và thẻ rải đều khắp tài liệu)."""
    rows = conn.execute(
        "SELECT text FROM chunks WHERE document_id = ? ORDER BY ord LIMIT ?",
        (document_id, -1 if limit is None else limit),
    ).fetchall()
    return [row["text"] for row in rows]


def chunk_rows(conn, document_id: int) -> list[tuple[int, str]]:
    """Trả về [(chunk_id, text)] theo đúng thứ tự đoạn trong tài liệu."""
    rows = conn.execute(
        "SELECT id, text FROM chunks WHERE document_id = ? ORDER BY ord",
        (document_id,),
    ).fetchall()
    return [(int(row["id"]), row["text"]) for row in rows]


def get_brief(conn, document_id: int, lang: str = "vi") -> dict | None:
    row = conn.execute(
        "SELECT summary, questions_json FROM document_briefs WHERE document_id = ? AND lang = ?",
        (document_id, lang),
    ).fetchone()
    if row is None:
        return None
    return {"summary": row["summary"], "questions": json.loads(row["questions_json"])}


def save_brief(
    conn, document_id: int, summary: str, questions: list[str], lang: str = "vi",
) -> None:
    payload = json.dumps(questions, ensure_ascii=False)
    conn.execute(
        "INSERT INTO document_briefs(document_id, lang, summary, questions_json)"
        " VALUES (?, ?, ?, ?)"
        " ON CONFLICT(document_id, lang) DO UPDATE SET summary = excluded.summary,"
        " questions_json = excluded.questions_json, created_at = datetime('now')",
        (document_id, lang, summary, payload),
    )
    conn.commit()


def save_study_set(conn, document_id: int, kind: str, payload: list) -> int:
    cur = conn.execute(
        "INSERT INTO study_sets(document_id, kind, payload_json) VALUES (?, ?, ?)",
        (document_id, kind, json.dumps(payload, ensure_ascii=False)),
    )
    conn.commit()
    return cur.lastrowid


def latest_study_set_row(conn, document_id: int, kind: str) -> tuple[int, list] | None:
    row = conn.execute(
        "SELECT id, payload_json FROM study_sets WHERE document_id = ? AND kind = ?"
        " ORDER BY id DESC LIMIT 1",
        (document_id, kind),
    ).fetchone()
    if row is None:
        return None
    return int(row["id"]), json.loads(row["payload_json"])


def latest_study_set(conn, document_id: int, kind: str) -> list | None:
    found = latest_study_set_row(conn, document_id, kind)
    return None if found is None else found[1]


def count_chunks(conn, notebook_id: int) -> int:
    return conn.execute("SELECT COUNT(*) FROM chunks WHERE notebook_id = ?", (notebook_id,)).fetchone()[0]
