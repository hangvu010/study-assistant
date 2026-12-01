-- Lược đồ tối thiểu cho MVP. Bảng chat/quiz/flashcard sẽ thêm ở migration sau.

CREATE TABLE IF NOT EXISTS notebooks (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    path        TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    n_pages     INTEGER,
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending / indexed / error
    added_at    TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (notebook_id, sha256)                    -- cùng một file không nạp 2 lần vào 1 notebook
);

CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ord         INTEGER NOT NULL,      -- thứ tự đoạn trong tài liệu
    text        TEXT NOT NULL,         -- chữ gốc, để hiển thị và đưa cho LLM
    text_seg    TEXT NOT NULL,         -- chữ đã tách từ: "thuật_toán sắp_xếp", để BM25 tìm
    page_start  INTEGER NOT NULL,
    page_end    INTEGER NOT NULL,
    n_tokens    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_notebook ON chunks(notebook_id);

-- Bảng tìm kiếm toàn văn FTS5. "content=chunks" = không lưu chữ 2 lần, chỉ lưu chỉ mục.
-- remove_diacritics 0: GIỮ dấu, nếu không "ma", "mà", "má" bị coi là cùng một từ.
-- tokenchars '_': coi "_" là một phần của từ, để "thuật_toán" là 1 từ chứ không bị tách đôi.
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text_seg,
    content='chunks',
    content_rowid='id',
    tokenize="unicode61 remove_diacritics 0 tokenchars '_'"
);

-- Trigger: mỗi khi thêm/xoá chunk thì tự cập nhật chỉ mục FTS5, khỏi phải nhớ làm bằng tay.
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text_seg) VALUES (new.id, new.text_seg);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text_seg) VALUES ('delete', old.id, old.text_seg);
END;
