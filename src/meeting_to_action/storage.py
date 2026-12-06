"""SQLite database schema and health checks for the local capstone application.

No database records are uploaded or synced externally.
Schema migrations preserve existing records.
"""
from __future__ import annotations

import sqlite3
import hashlib
from contextlib import contextmanager
from uuid import uuid4
from pathlib import Path

SCHEMA_VERSION = 5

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
        if version == 0:
            conn.executescript(DDL)
            version = 1
        if version < 2:
            # Explicit, additive migration: never drop or overwrite a Week 4 table.
            conn.execute("BEGIN")
            try:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS meeting_processing (
                        meeting_id TEXT PRIMARY KEY REFERENCES meetings(id) ON DELETE CASCADE,
                        model_id TEXT,
                        status TEXT NOT NULL DEFAULT 'imported'
                            CHECK (status IN ('imported','processing','completed','partial','error')),
                        error_message TEXT,
                        processed_at TEXT
                    )
                """)
                conn.execute("PRAGMA user_version = 2")
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        if version < 3:
            # Rebuild constrained tables in one transaction; preserve all IDs and
            # dependent evidence. SQLite cannot alter an existing CHECK constraint.
            conn.execute("PRAGMA foreign_keys = OFF")
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("""CREATE TABLE projects (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL DEFAULT '')""")
                conn.execute("""CREATE TABLE sprints (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    name TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL,
                    goal TEXT NOT NULL DEFAULT '', CHECK(start_date <= end_date),
                    UNIQUE(project_id,name), UNIQUE(id,project_id))""")
                conn.execute("""CREATE TABLE action_items_v3 (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT REFERENCES meetings(id) ON DELETE SET NULL,
                    description TEXT NOT NULL,
                    owner TEXT, due_date TEXT,
                    status TEXT NOT NULL DEFAULT 'open'
                        CHECK(status IN ('open','in_progress','blocked','completed')),
                    completed_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    origin TEXT NOT NULL DEFAULT 'extracted' CHECK(origin IN ('manual','extracted')),
                    parent_id TEXT REFERENCES action_items(id) ON DELETE RESTRICT,
                    project_id TEXT REFERENCES projects(id),
                    sprint_id TEXT,
                    FOREIGN KEY(sprint_id,project_id) REFERENCES sprints(id,project_id),
                    CHECK(sprint_id IS NULL OR project_id IS NOT NULL),
                    CHECK(parent_id IS NULL OR parent_id != id),
                    CHECK((status='completed' AND completed_at IS NOT NULL)
                       OR (status!='completed' AND completed_at IS NULL)))""")
                conn.execute("""INSERT INTO action_items_v3
                    (id,meeting_id,description,owner,due_date,status,completed_at,created_at,updated_at)
                    SELECT id,meeting_id,description,owner,due_date,status,completed_at,created_at,updated_at
                    FROM action_items""")
                conn.execute("""CREATE TABLE action_status_events_v3 (
                    id TEXT PRIMARY KEY, action_id TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                    old_status TEXT CHECK(old_status IN ('open','in_progress','blocked','completed')),
                    new_status TEXT NOT NULL CHECK(new_status IN ('open','in_progress','blocked','completed')),
                    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, note TEXT)""")
                conn.execute("INSERT INTO action_status_events_v3 SELECT * FROM action_status_events")
                conn.execute("DROP TABLE action_status_events")
                conn.execute("DROP TABLE action_items")
                conn.execute("ALTER TABLE action_items_v3 RENAME TO action_items")
                conn.execute("ALTER TABLE action_status_events_v3 RENAME TO action_status_events")
                for statement in (
                    "CREATE INDEX idx_actions_meeting ON action_items(meeting_id)",
                    "CREATE INDEX idx_actions_status ON action_items(status)",
                    "CREATE INDEX idx_actions_parent ON action_items(parent_id)",
                    "CREATE INDEX idx_action_events_action ON action_status_events(action_id)",
                    """CREATE TABLE action_progress_notes (
                        id TEXT PRIMARY KEY, action_id TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                        note TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
                ):
                    conn.execute(statement)
                if conn.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Migration failed foreign-key validation")
                conn.execute("PRAGMA user_version = 3")
                conn.commit()
                version = 3
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.execute("PRAGMA foreign_keys = ON")
        if version < 4:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("""ALTER TABLE action_progress_notes ADD COLUMN kind TEXT
                    NOT NULL DEFAULT 'progress' CHECK(kind IN ('progress','plan'))""")
                conn.execute("""CREATE TABLE action_assignment_events (
                    id TEXT PRIMARY KEY,
                    action_id TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                    old_project_id TEXT REFERENCES projects(id),
                    old_sprint_id TEXT REFERENCES sprints(id),
                    new_project_id TEXT REFERENCES projects(id),
                    new_sprint_id TEXT REFERENCES sprints(id),
                    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                conn.execute("CREATE INDEX idx_assignment_events_action ON action_assignment_events(action_id)")
                conn.execute("PRAGMA user_version = 4")
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        if version < 5:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("""CREATE TABLE action_details_events (
                    id TEXT PRIMARY KEY,
                    action_id TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                    old_description TEXT NOT NULL, new_description TEXT NOT NULL,
                    old_owner TEXT, new_owner TEXT,
                    old_due_date TEXT, new_due_date TEXT,
                    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                conn.execute("CREATE INDEX idx_action_details ON action_details_events(action_id,changed_at)")
                conn.execute("PRAGMA user_version = 5")
                conn.commit()
            except Exception:
                conn.rollback()
                raise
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
        "transcript_chunks", "chunk_embeddings", "app_health", "meeting_processing",
        "projects", "sprints", "action_progress_notes", "action_assignment_events", "action_details_events",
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


@contextmanager
def _connection(path: str | Path):
    """Manage transaction and close an initialized SQLite connection."""
    db = Path(path).expanduser().resolve()
    if not db.is_file():
        raise FileNotFoundError(f"Database not initialized: {db}")
    conn = sqlite3.connect(db.as_uri() + "?mode=rw", uri=True, timeout=10)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            yield conn
    finally:
        conn.close()


def import_meeting(path: str | Path, transcript) -> tuple[str, bool]:
    """Insert meeting or return its existing ID if identical content was imported."""
    digest = hashlib.sha256(transcript.transcript_text.encode("utf-8")).hexdigest()
    # Only read a clearly labeled, valid ISO date from the transcript header.
    import re
    from datetime import date
    meeting_date = None
    match = re.search(r"(?im)^(?:Meeting date|Date):[ \t]*(\d{4}-\d{2}-\d{2})[ \t]*$", transcript.transcript_text[:1500])
    if match:
        try:
            meeting_date = date.fromisoformat(match.group(1)).isoformat()
        except ValueError:
            pass
    with _connection(path) as conn:
        existing = conn.execute(
            "SELECT id FROM meetings WHERE content_sha256 = ? LIMIT 1", (digest,)
        ).fetchone()
        if existing:
            return existing[0], False
        meeting_id = str(uuid4())
        conn.execute(
            """INSERT INTO meetings
            (id, title, source_filename, source_type, transcript_text, content_sha256, meeting_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (meeting_id, transcript.source_filename, transcript.source_filename,
             transcript.source_type, transcript.transcript_text, digest, meeting_date)
        )
        conn.execute(
            "INSERT INTO meeting_processing (meeting_id, status) VALUES (?, 'imported')",
            (meeting_id,)
        )
    return meeting_id, True


def list_meetings(path: str | Path) -> list[dict]:
    with _connection(path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            """SELECT m.id, m.source_filename, m.imported_at,
                      COALESCE(p.status,'imported') AS status, p.model_id, p.error_message
               FROM meetings m LEFT JOIN meeting_processing p ON p.meeting_id=m.id
               ORDER BY m.imported_at DESC, m.rowid DESC"""
        )]


def get_meeting(path: str | Path, meeting_id: str) -> dict:
    with _connection(path) as conn:
        conn.row_factory = sqlite3.Row
        record = conn.execute("""SELECT m.*,p.status AS processing_status,p.error_message AS processing_notes
            FROM meetings m LEFT JOIN meeting_processing p ON p.meeting_id=m.id WHERE m.id=?""", (meeting_id,)).fetchone()
        if record is None:
            raise KeyError(f"Unknown meeting: {meeting_id}")
        return dict(record)


def set_processing_status(path: str | Path, meeting_id: str, status: str,
                          model_id: str | None = None, error: str | None = None) -> None:
    if status not in {"processing", "error"}:
        raise ValueError("Invalid transient processing status")
    with _connection(path) as conn:
        conn.execute(
            """INSERT INTO meeting_processing(meeting_id,status,model_id,error_message)
               VALUES (?,?,?,?)
               ON CONFLICT(meeting_id) DO UPDATE SET
               status=excluded.status, model_id=excluded.model_id,
               error_message=excluded.error_message""",
            (meeting_id, status, model_id, error)
        )


def save_extraction(path: str | Path, meeting_id: str, result: dict) -> None:
    """Replace one meeting's extraction atomically; preserve unrelated meetings."""
    mapping = (("decisions", "decisions", "statement", "decision_id"),
               ("action_items", "action_items", "description", "action_id"),
               ("blockers", "blockers", "description", "blocker_id"),
               ("unresolved_questions", "open_questions", "question", "question_id"))
    with _connection(path) as conn:
        if conn.execute("SELECT 1 FROM meetings WHERE id=?", (meeting_id,)).fetchone() is None:
            raise KeyError(f"Unknown meeting: {meeting_id}")
        # Lock before reconciliation so a concurrent status update cannot be lost.
        conn.execute("BEGIN IMMEDIATE")
        from collections import Counter
        def key(description, owner, due, quote, start, end):
            return (description, owner, due, quote, start, end)
        old = {}
        for row in conn.execute("""SELECT a.id,a.description,a.owner,a.due_date,
                   e.quotation,e.start_char,e.end_char FROM action_items a
                   LEFT JOIN evidence_spans e ON e.action_id=a.id WHERE a.meeting_id=? AND a.origin='extracted'""",
                   (meeting_id,)):
            old.setdefault(key(*row[1:]), []).append(row[0])
        incoming = Counter(key(i["description"], i["owner"], i["due_date"],
                               i["evidence"], i["start_char"], i["end_char"])
                           for i in result["verified"]["action_items"])
        retained = {k: ids[0] for k, ids in old.items()
                    if len(ids) == 1 and incoming[k] == 1}
        # Refuse ambiguous replacement of user-managed records rather than erase history.
        keep = set(retained.values())
        for ids in old.values():
            for action_id in ids:
                if action_id not in keep and conn.execute(
                    "SELECT 1 FROM action_items WHERE id=? AND (status!='open' OR project_id IS NOT NULL OR sprint_id IS NOT NULL OR EXISTS (SELECT 1 FROM action_items WHERE parent_id=?) OR EXISTS (SELECT 1 FROM action_progress_notes WHERE action_id=?) OR EXISTS (SELECT 1 FROM action_assignment_events WHERE action_id=?) OR EXISTS (SELECT 1 FROM action_details_events WHERE action_id=?) OR EXISTS "
                    "(SELECT 1 FROM action_status_events WHERE action_id=?))",
                    (action_id, action_id, action_id, action_id, action_id, action_id)).fetchone():
                    raise ValueError("Reprocessing would replace a tracked commitment; previous extraction preserved.")
        conn.execute("DELETE FROM evidence_spans WHERE meeting_id=?", (meeting_id,))
        for _, table, _, _ in mapping:
            if table == "action_items":
                for ids in old.values():
                    for action_id in ids:
                        if action_id not in keep:
                            conn.execute("DELETE FROM action_items WHERE id=?", (action_id,))
            else:
                conn.execute(f"DELETE FROM {table} WHERE meeting_id=?", (meeting_id,))
        for kind, table, field, evidence_field in mapping:
            for item in result["verified"][kind]:
                item_id = str(uuid4())
                if kind == "action_items":
                    match = retained.get(key(item[field], item["owner"], item["due_date"],
                                             item["evidence"], item["start_char"], item["end_char"]))
                    if match:
                        item_id = match
                    else:
                        conn.execute(
                            """INSERT INTO action_items(id, meeting_id, description, owner, due_date)
                               VALUES (?,?,?,?,?)""",
                            (item_id, meeting_id, item[field], item["owner"], item["due_date"])
                        )
                else:
                    conn.execute(
                        f"INSERT INTO {table} (id, meeting_id, {field}) VALUES (?,?,?)",
                        (item_id, meeting_id, item[field])
                    )
                conn.execute(
                    f"""INSERT INTO evidence_spans
                        (id, meeting_id, {evidence_field}, quotation, start_char, end_char)
                        VALUES (?,?,?,?,?,?)""",
                    (str(uuid4()), meeting_id, item_id, item["evidence"],
                     item["start_char"], item["end_char"])
                )
        status = "partial" if result["rejected"] else "completed"
        conn.execute(
            """INSERT INTO meeting_processing
               (meeting_id, model_id, status, error_message, processed_at)
               VALUES (?,?,?,?,CURRENT_TIMESTAMP)
               ON CONFLICT(meeting_id) DO UPDATE SET
               model_id=excluded.model_id, status=excluded.status,
               error_message=excluded.error_message, processed_at=excluded.processed_at""",
            (meeting_id, result["model"], status,
             "\n".join(result["rejected"] + result.get("limitations", [])) or None)
        )


def list_action_items(path: str | Path) -> list[dict]:
    with _connection(path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            """SELECT a.id, a.meeting_id,
                      CASE WHEN d.id IS NOT NULL THEN d.new_description ELSE a.description END AS description,
                      CASE WHEN d.id IS NOT NULL THEN d.new_owner ELSE a.owner END AS owner,
                      CASE WHEN d.id IS NOT NULL THEN d.new_due_date ELSE a.due_date END AS due_date,
                      a.description AS source_description,a.owner AS source_owner,a.due_date AS source_due_date,
                      a.status, a.completed_at, a.origin, a.parent_id, a.project_id, a.sprint_id, m.source_filename, e.quotation, e.start_char, e.end_char
               FROM action_items a LEFT JOIN meetings m ON m.id=a.meeting_id
               LEFT JOIN action_details_events d ON d.rowid=(
                   SELECT d2.rowid FROM action_details_events d2 WHERE d2.action_id=a.id
                   ORDER BY d2.changed_at DESC,d2.rowid DESC LIMIT 1)
               LEFT JOIN evidence_spans e ON e.action_id=a.id
               ORDER BY a.created_at DESC"""
        )]


def get_extraction(path: str | Path, meeting_id: str) -> dict:
    queries = {"decisions": ("decisions", "decision_id"),
               "action_items": ("action_items", "action_id"),
               "blockers": ("blockers", "blocker_id"),
               "unresolved_questions": ("open_questions", "question_id")}
    with _connection(path) as conn:
        conn.row_factory = sqlite3.Row
        data = {}
        for kind, (table, evidence_field) in queries.items():
            data[kind] = [dict(row) for row in conn.execute(
                f"""SELECT t.*, e.quotation, e.start_char, e.end_char
                    FROM {table} t LEFT JOIN evidence_spans e
                    ON e.{evidence_field}=t.id WHERE t.meeting_id=?""", (meeting_id,)
            )]
        return data


def change_action_status(path, action_id, status, note=None, *, override=False):
    """Atomically change status and append an audit event; repeated requests are no-ops."""
    if status not in {"open", "in_progress", "blocked", "completed"}:
        raise ValueError("Invalid action status")
    with _connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM action_items WHERE id=?", (action_id,)).fetchone()
        if row is None:
            raise KeyError(action_id)
        if row[0] == status:
            return False
        incomplete = status == 'completed' and conn.execute(
            "SELECT 1 FROM action_items WHERE parent_id=? AND status!='completed'", (action_id,)
        ).fetchone()
        parent_complete = status != 'completed' and conn.execute(
            """SELECT 1 FROM action_items child JOIN action_items parent ON parent.id=child.parent_id
               WHERE child.id=? AND parent.status='completed'""",(action_id,)
        ).fetchone()
        if incomplete or parent_complete:
            reason = "Incomplete subtasks" if incomplete else "Parent task is completed"
            if not override:
                raise ValueError(reason + "; explicit override required")
            note = f"Override: {reason}" + (f" | {note}" if note else "")
        conn.execute("""UPDATE action_items SET status=?, updated_at=CURRENT_TIMESTAMP,
                     completed_at=CASE WHEN ?='completed' THEN CURRENT_TIMESTAMP ELSE NULL END
                     WHERE id=?""", (status, status, action_id))
        conn.execute("""INSERT INTO action_status_events(id,action_id,old_status,new_status,note)
                     VALUES (?,?,?,?,?)""", (str(uuid4()), action_id, row[0], status, note))
        return True


def action_history(path, action_id):
    with _connection(path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            "SELECT * FROM action_status_events WHERE action_id=? ORDER BY changed_at,rowid",
            (action_id,))]
