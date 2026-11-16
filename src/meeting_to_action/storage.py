"""SQLite database schema and health checks for the local capstone application.

No database records are uploaded or synced externally.
Schema version 1 is additive; existing databases are never deleted or reset.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1

DDL = """
CREATE TABLE IF NOT EXISTS meetings (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source_filename TEXT,
    source_type TEXT CHECK (source_type IN ('txt', 'docx', 'pdf')),
    meeting_date TEXT,
    transcript_text TEXT NOT NULL DEFAULT '',
    content_sha256 TEXT,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    statement TEXT NOT NULL,
    confirmed INTEGER NOT NULL DEFAULT 1 CHECK (confirmed IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_decisions_meeting ON decisions(meeting_id);

CREATE TABLE IF NOT EXISTS action_items (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    owner TEXT,
    due_date TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'completed')),
    completed_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (status = 'open' AND completed_at IS NULL) OR
        (status = 'completed' AND completed_at IS NOT NULL)
    )
);
CREATE INDEX IF NOT EXISTS idx_actions_meeting ON action_items(meeting_id);
CREATE INDEX IF NOT EXISTS idx_actions_status ON action_items(status);

CREATE TABLE IF NOT EXISTS action_status_events (
    id TEXT PRIMARY KEY,
    action_id TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
    old_status TEXT CHECK (old_status IN ('open', 'completed') OR old_status IS NULL),
    new_status TEXT NOT NULL CHECK (new_status IN ('open', 'completed')),
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT
);
CREATE INDEX IF NOT EXISTS idx_action_events_action ON action_status_events(action_id);

CREATE TABLE IF NOT EXISTS blockers (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_blockers_meeting ON blockers(meeting_id);

CREATE TABLE IF NOT EXISTS open_questions (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0 CHECK (resolved IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_questions_meeting ON open_questions(meeting_id);

CREATE TABLE IF NOT EXISTS evidence_spans (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    decision_id TEXT REFERENCES decisions(id) ON DELETE CASCADE,
    action_id TEXT REFERENCES action_items(id) ON DELETE CASCADE,
    blocker_id TEXT REFERENCES blockers(id) ON DELETE CASCADE,
    question_id TEXT REFERENCES open_questions(id) ON DELETE CASCADE,
    quotation TEXT NOT NULL,
    start_char INTEGER,
    end_char INTEGER,
    CHECK (start_char IS NULL OR (start_char >= 0 AND end_char > start_char)),
    CHECK (
        (CASE WHEN decision_id IS NULL THEN 0 ELSE 1 END) +
        (CASE WHEN action_id IS NULL THEN 0 ELSE 1 END) +
        (CASE WHEN blocker_id IS NULL THEN 0 ELSE 1 END) +
        (CASE WHEN question_id IS NULL THEN 0 ELSE 1 END) = 1
    )
);
CREATE INDEX IF NOT EXISTS idx_evidence_meeting ON evidence_spans(meeting_id);
CREATE INDEX IF NOT EXISTS idx_evidence_action ON evidence_spans(action_id);

CREATE TABLE IF NOT EXISTS transcript_chunks (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    content TEXT NOT NULL,
    start_char INTEGER NOT NULL CHECK (start_char >= 0),
    end_char INTEGER NOT NULL CHECK (end_char > start_char),
    UNIQUE(meeting_id, chunk_index)
);
CREATE INDEX IF NOT EXISTS idx_chunks_meeting ON transcript_chunks(meeting_id);

CREATE TABLE IF NOT EXISTS chunk_embeddings (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
    model_id TEXT NOT NULL,
    dimensions INTEGER NOT NULL CHECK (dimensions > 0),
    vector BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(chunk_id, model_id)
);
CREATE INDEX IF NOT EXISTS idx_embeddings_model ON chunk_embeddings(model_id);

CREATE TABLE IF NOT EXISTS app_health (
    id INTEGER PRIMARY KEY,
    checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def initialize_database(path: str | Path) -> Path:
    """Initialize an empty database, or validate an existing schema.

    Refuses databases with a future schema version; no destructive migration.
    """
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target, timeout=5) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if version > SCHEMA_VERSION:
            raise RuntimeError(f"Database version {version} is newer than supported {SCHEMA_VERSION}")
        if version < SCHEMA_VERSION:
            conn.executescript(DDL)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        missing = set(table_names()) - set(
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        )
        if missing:
            raise RuntimeError(f"Database schema missing tables: {sorted(missing)}")
        conn.commit()
    return target


def table_names() -> tuple[str, ...]:
    return (
        "meetings", "decisions", "action_items", "action_status_events",
        "blockers", "open_questions", "evidence_spans",
        "transcript_chunks", "chunk_embeddings", "app_health",
    )


def database_health(path: str | Path) -> dict[str, object]:
    """Check the existing database, integrity, schema and actual write access.

    Does not silently create a missing database or persist a health-check row.
    """
    target = Path(path).expanduser().resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Database not found: {target}. Select Initialize Database.")
    uri = target.as_uri() + "?mode=rw"
    with sqlite3.connect(uri, uri=True, timeout=5) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if version != SCHEMA_VERSION:
            raise RuntimeError(f"Schema version mismatch: {version} (expected {SCHEMA_VERSION})")
        actual_tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        missing = set(table_names()) - actual_tables
        if missing:
            raise RuntimeError(f"Required tables missing: {sorted(missing)}")
        integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("SQLite foreign key check failed")
        # Test actual database writes, then explicitly roll them back.
        conn.execute("SAVEPOINT health_check")
        try:
            conn.execute("INSERT INTO app_health DEFAULT VALUES")
            conn.execute("ROLLBACK TO health_check")
        finally:
            conn.execute("RELEASE health_check")
        counts = {
            name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in ("meetings", "decisions", "action_items", "blockers", "open_questions")
        }
        counts["open_actions"] = conn.execute(
            "SELECT COUNT(*) FROM action_items WHERE status='open'"
        ).fetchone()[0]
    return {"path": str(target), "schema_version": version, "tables": len(table_names()), "counts": counts}
