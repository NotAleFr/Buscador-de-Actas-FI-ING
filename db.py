import os
import sqlite3

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    url        TEXT NOT NULL UNIQUE,
    added_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    last_error TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    url           TEXT NOT NULL UNIQUE,
    link_text     TEXT,
    page_url      TEXT,
    local_path    TEXT,
    sha256        TEXT,
    status        TEXT NOT NULL DEFAULT 'pending',
    error         TEXT,
    discovered_at TEXT DEFAULT CURRENT_TIMESTAMP,
    downloaded_at TEXT,
    indexed       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    page        INTEGER NOT NULL,
    chunk_no    INTEGER NOT NULL,
    text        TEXT NOT NULL,
    text_norm   TEXT NOT NULL,
    UNIQUE(document_id, page, chunk_no)
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id);
"""


def conectar():
    os.makedirs(config.PDF_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)

    if conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 0:
        for sourceUrl in config.INITIAL_SOURCES:
            conn.execute("INSERT INTO sources(url) VALUES (?)", (sourceUrl,))

    conn.commit()
    return conn


if __name__ == "__main__":
    conn = conectar()

    try:
        rows = conn.execute("SELECT id, url FROM sources ORDER BY id").fetchall()
        print(f"Database ready at {config.DB_PATH}")
        for row in rows:
            print(f"  [{row['id']}] {row['url']}")
            
    finally:
        conn.close()
