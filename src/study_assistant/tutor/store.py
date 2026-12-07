"""Bảng SQLite của chế độ dạy: ý (concept), cạnh tiền đề, mức nắm vững, lịch ôn SM-2, phiên dạy.

Tạo bằng CREATE TABLE IF NOT EXISTS khi mở CSDL (storage.db._migrate gọi ensure_schema),
nên CSDL cũ chỉ được thêm bảng, không mất dữ liệu.
"""
import datetime as dt
import json
import sqlite3

from study_assistant.tutor.srs import Review

SCHEMA = """
CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    summary TEXT NOT NULL,
    citation TEXT NOT NULL,          -- cụm nguyên văn trong đoạn nguồn
    chunk_id INTEGER REFERENCES chunks(id) ON DELETE SET NULL,
    ord INTEGER NOT NULL DEFAULT 0,
    UNIQUE (document_id, name)
);
CREATE TABLE IF NOT EXISTS concept_edges (   -- src là tiền đề của dst
    src INTEGER NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    dst INTEGER NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    PRIMARY KEY (src, dst)
);
CREATE TABLE IF NOT EXISTS mastery (         -- mỗi ý một dòng; tài liệu suy ra từ concepts
    concept_id INTEGER PRIMARY KEY REFERENCES concepts(id) ON DELETE CASCADE,
    level REAL NOT NULL DEFAULT 0,   -- 0..1
    attempts INTEGER NOT NULL DEFAULT 0,
    correct INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS srs_items (       -- lịch ôn SM-2 cho từng câu quiz / thẻ trong study_sets
    id INTEGER PRIMARY KEY,
    study_set_id INTEGER NOT NULL REFERENCES study_sets(id) ON DELETE CASCADE,
    item_index INTEGER NOT NULL,
    concept_id INTEGER REFERENCES concepts(id) ON DELETE SET NULL,
    ease REAL NOT NULL DEFAULT 2.5,
    interval INTEGER NOT NULL DEFAULT 0,
    reps INTEGER NOT NULL DEFAULT 0,
    due TEXT NOT NULL,
    UNIQUE (study_set_id, item_index)
);
CREATE TABLE IF NOT EXISTS tutor_sessions (
    document_id INTEGER PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    goal TEXT NOT NULL DEFAULT '',
    phase TEXT NOT NULL,
    plan_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

MIN_OVERLAP = 0.3   # tỉ lệ từ chung tối thiểu khi gắn câu vào ý mà không dựa vào đoạn
ALPHA = 0.4   # mỗi câu trả lời kéo mức nắm vững 40% về phía kết quả (1 = đúng, 0 = sai)
MASTERED = 0.7


# Cột thêm sau C2 (C3, 07/12): đủ để khôi phục đúng buổi học khi mở lại app.
SESSION_COLUMNS = {
    "concept_id": "INTEGER",                       # ý đang dạy (rỗng ngoài pha Dạy)
    "pending_json": "TEXT NOT NULL DEFAULT ''",    # câu đang chờ trả lời
    "state_json": "TEXT NOT NULL DEFAULT ''",      # toàn bộ trạng thái máy, để khôi phục
}


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    have = {row[1] for row in conn.execute("PRAGMA table_info(tutor_sessions)")}
    for name, ddl in SESSION_COLUMNS.items():
        if name not in have:
            conn.execute(f"ALTER TABLE tutor_sessions ADD COLUMN {name} {ddl}")
    cols = {row[1] for row in conn.execute("PRAGMA table_info(srs_items)")}
    if "concept_id" not in cols:                   # CSDL tạo trước khi cột này có
        conn.execute("ALTER TABLE srs_items ADD COLUMN concept_id INTEGER"
                     " REFERENCES concepts(id) ON DELETE SET NULL")


def save_concepts(conn, document_id: int, concepts: list[dict]) -> list[int]:
    """concepts: [{name, summary, citation, chunk_id, prereqs: [tên]}]. Trả id theo thứ tự."""
    ids = []
    for order, item in enumerate(concepts):
        conn.execute(
            "INSERT OR IGNORE INTO concepts(document_id, name, summary, citation, chunk_id, ord)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (document_id, item["name"], item["summary"], item["citation"], item.get("chunk_id"),
             order),
        )
        row = conn.execute("SELECT id FROM concepts WHERE document_id = ? AND name = ?",
                           (document_id, item["name"])).fetchone()
        ids.append(row[0])
    by_name = {item["name"].casefold(): cid for item, cid in zip(concepts, ids)}
    for item, cid in zip(concepts, ids):
        for pre in item.get("prereqs", []):
            src = by_name.get(str(pre).casefold())
            if src and src != cid:
                conn.execute("INSERT OR IGNORE INTO concept_edges(src, dst) VALUES (?, ?)",
                             (src, cid))
    conn.commit()
    return ids


def list_concepts(conn, document_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT c.id, c.name, c.summary, c.citation, c.chunk_id, COALESCE(m.level, 0) AS level"
        " FROM concepts c LEFT JOIN mastery m ON m.concept_id = c.id"
        " WHERE c.document_id = ? ORDER BY c.ord, c.id", (document_id,)).fetchall()
    return [dict(row) for row in rows]


def edges(conn, document_id: int) -> list[tuple[int, int]]:
    rows = conn.execute(
        "SELECT e.src, e.dst FROM concept_edges e JOIN concepts c ON c.id = e.dst"
        " WHERE c.document_id = ?", (document_id,)).fetchall()
    return [(row[0], row[1]) for row in rows]


def record_answer(conn, concept_id: int, correct: bool) -> float:
    row = conn.execute("SELECT level, attempts, correct FROM mastery WHERE concept_id = ?",
                       (concept_id,)).fetchone()
    level, attempts, right = (row[0], row[1], row[2]) if row else (0.0, 0, 0)
    level = round(level + ALPHA * ((1.0 if correct else 0.0) - level), 3)
    conn.execute(
        "INSERT INTO mastery(concept_id, level, attempts, correct) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(concept_id) DO UPDATE SET level = excluded.level,"
        " attempts = excluded.attempts, correct = excluded.correct, updated_at = datetime('now')",
        (concept_id, level, attempts + 1, right + (1 if correct else 0)),
    )
    conn.commit()
    return level


def _dump(value) -> str:
    def default(obj):
        if isinstance(obj, Review):
            return {"__review__": [obj.ease, obj.interval, obj.reps]}
        if isinstance(obj, set):
            return sorted(obj)
        raise TypeError(type(obj).__name__)
    return json.dumps(value, ensure_ascii=False, default=default)


def _load(text: str):
    def hook(obj):
        if "__review__" in obj:
            return Review(*obj["__review__"])
        return obj
    return json.loads(text, object_hook=hook)


def save_session(conn, document_id: int, goal: str, phase: str, plan: list[dict],
                 concept_id: int | None = None, pending: dict | None = None,
                 state: dict | None = None) -> None:
    conn.execute(
        "INSERT INTO tutor_sessions(document_id, goal, phase, plan_json, concept_id,"
        " pending_json, state_json) VALUES (?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(document_id) DO UPDATE SET goal = excluded.goal, phase = excluded.phase,"
        " plan_json = excluded.plan_json, concept_id = excluded.concept_id,"
        " pending_json = excluded.pending_json, state_json = excluded.state_json,"
        " updated_at = datetime('now')",
        (document_id, goal, phase, json.dumps(plan, ensure_ascii=False), concept_id,
         _dump(pending) if pending else "", _dump(state) if state else ""),
    )
    conn.commit()


def load_session(conn, document_id: int) -> dict | None:
    row = conn.execute(
        "SELECT goal, phase, plan_json, concept_id, pending_json, state_json"
        " FROM tutor_sessions WHERE document_id = ?", (document_id,)).fetchone()
    if row is None:
        return None
    return {"goal": row[0], "phase": row[1], "plan": json.loads(row[2]), "concept_id": row[3],
            "pending": _load(row[4]) if row[4] else None,
            "state": _load(row[5]) if row[5] else None}


# ---------- Lịch ôn SM-2 gắn với study_sets ----------

def sync_srs(conn, document_id: int, today: dt.date) -> int:
    """Mỗi câu quiz / thẻ của bộ mới nhất chưa có lịch thì thêm, tới hạn ngay hôm nay."""
    added = 0
    for kind in ("quiz", "cards"):
        row = conn.execute(
            "SELECT id, payload_json FROM study_sets WHERE document_id = ? AND kind = ?"
            " ORDER BY id DESC LIMIT 1", (document_id, kind)).fetchone()
        if row is None:
            continue
        for index in range(len(json.loads(row[1]))):
            cur = conn.execute(
                "INSERT OR IGNORE INTO srs_items(study_set_id, item_index, due) VALUES (?, ?, ?)",
                (row[0], index, today.isoformat()))
            added += cur.rowcount
    conn.commit()
    link_concepts(conn, document_id)
    return added


def _words(text: str) -> set[str]:
    return set("".join(ch if ch.isalnum() else " " for ch in str(text).casefold()).split())


def _overlap(words: set[str], concept) -> float:
    cw = _words(f"{concept['name']} {concept['summary']}")
    return len(words & cw) / min(len(words), len(cw)) if words and cw else 0.0


def link_concepts(conn, document_id: int) -> int:
    """Gắn concept_id cho câu quiz / thẻ chưa có ý. Trả số dòng vừa gắn được.

    Cách gắn: câu có citation nằm trong đoạn nào thì lấy ý của đoạn đó (đoạn có nhiều ý thì chọn
    ý chung nhiều từ nhất với câu, và phải chung ít nhất một từ). Không ý nào thuộc đoạn đó thì
    chọn ý chung từ nhiều nhất trên cả tài liệu, nhưng phải chung ít nhất MIN_OVERLAP của tập từ
    ngắn hơn. Không đạt thì để trống: không đoán bừa để khỏi làm sai mức nắm vững.
    """
    concepts = conn.execute(
        "SELECT id, name, summary, chunk_id FROM concepts WHERE document_id = ?",
        (document_id,)).fetchall()
    if not concepts:
        return 0
    chunks = conn.execute("SELECT id, text FROM chunks WHERE document_id = ?",
                          (document_id,)).fetchall()
    rows = conn.execute(
        "SELECT s.id, s.item_index, t.kind, t.payload_json FROM srs_items s"
        " JOIN study_sets t ON t.id = s.study_set_id"
        " WHERE t.document_id = ? AND s.concept_id IS NULL", (document_id,)).fetchall()
    linked = 0
    for row in rows:
        payload = json.loads(row["payload_json"])
        if row["item_index"] >= len(payload):
            continue
        item = payload[row["item_index"]]
        text = " ".join(str(item.get(key, "")) for key in ("question", "front", "back", "citation"))
        cite = " ".join(str(item.get("citation", "")).split()).casefold()
        home = {c["id"] for c in chunks if len(cite) >= 8 and cite in " ".join(c["text"].split()).casefold()}
        words = _words(text)

        pool = [c for c in concepts if c["chunk_id"] in home]
        best = None
        if pool:      # câu nằm trong đoạn của (các) ý này
            top = max(pool, key=lambda c: _overlap(words, c))
            if len(pool) == 1 or _overlap(words, top) > 0:
                best = top["id"]
        else:         # không ý nào thuộc đoạn đó: chỉ gắn khi giống đủ nhiều
            top = max(concepts, key=lambda c: _overlap(words, c))
            if _overlap(words, top) >= MIN_OVERLAP:
                best = top["id"]
        if best is not None:
            conn.execute("UPDATE srs_items SET concept_id = ? WHERE id = ?", (best, row["id"]))
            linked += 1
    conn.commit()
    return linked


def due_items(conn, document_id: int, today: dt.date, limit: int = 5) -> list[dict]:
    rows = conn.execute(
        "SELECT s.id, s.item_index, s.concept_id, s.ease, s.interval, s.reps, s.due, t.kind,"
        " t.payload_json FROM srs_items s JOIN study_sets t ON t.id = s.study_set_id"
        " WHERE t.document_id = ? AND s.due <= ? ORDER BY s.due, s.id LIMIT ?",
        (document_id, today.isoformat(), limit)).fetchall()
    result = []
    for row in rows:
        payload = json.loads(row["payload_json"])
        if row["item_index"] < len(payload):
            result.append({"srs_id": row["id"], "kind": row["kind"], "concept_id": row["concept_id"],
                           "item": payload[row["item_index"]],
                           "review": Review(row["ease"], row["interval"], row["reps"])})
    return result


def save_review(conn, srs_id: int, state: Review) -> None:
    conn.execute("UPDATE srs_items SET ease = ?, interval = ?, reps = ?, due = ? WHERE id = ?",
                 (state.ease, state.interval, state.reps, state.due.isoformat(), srs_id))
    conn.commit()
