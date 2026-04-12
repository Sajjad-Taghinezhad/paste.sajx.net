"""
Run once to initialize the database schema and required directories.
Usage: python init_db.py
"""
import os
import sqlite3
import sys

BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.environ.get("DATA_FOLDER", os.path.join(BASE_DIR, "data"))
UPLOAD_DIR = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
DATABASE = os.path.join(DATA_DIR, "paste.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS pastes (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL CHECK(type IN ('text', 'file')),
    title TEXT,
    content TEXT,
    filename TEXT,
    filepath TEXT,
    filesize INTEGER,
    mimetype TEXT,
    password_hash TEXT,
    is_public INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    view_count INTEGER NOT NULL DEFAULT 0,
    download_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS access_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    event_type TEXT NOT NULL,
    paste_id TEXT,
    ip_address TEXT,
    user_agent TEXT,
    referrer TEXT,
    country TEXT,
    extra TEXT,
    FOREIGN KEY(paste_id) REFERENCES pastes(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_access_log_timestamp ON access_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_access_log_event_type ON access_log(event_type);
CREATE INDEX IF NOT EXISTS idx_access_log_paste_id ON access_log(paste_id);
CREATE INDEX IF NOT EXISTS idx_access_log_ip ON access_log(ip_address);
CREATE INDEX IF NOT EXISTS idx_pastes_created_at ON pastes(created_at);
"""


def init():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = sqlite3.connect(DATABASE)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    print(f"Database initialized at {DATABASE}")
    print(f"Upload directory ready at {UPLOAD_DIR}")


if __name__ == "__main__":
    init()
