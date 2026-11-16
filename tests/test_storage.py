"""SQLite schema and health tests."""
import sqlite3
from uuid import uuid4
import pytest
from meeting_to_action.storage import SCHEMA_VERSION, database_health, initialize_database, table_names

def test_initialize_and_health(tmp_path):
    db = tmp_path / "nested" / "meeting.sqlite3"
    assert initialize_database(db) == db
    assert initialize_database(db) == db
    result = database_health(db)
    assert result["schema_version"] == SCHEMA_VERSION
    assert result["tables"] == len(table_names())
    assert result["counts"]["meetings"] == 0
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM app_health").fetchone()[0] == 0

def test_missing_database_does_not_get_created(tmp_path):
    db = tmp_path / "missing.sqlite3"
    with pytest.raises(FileNotFoundError):
        database_health(db)
    assert not db.exists()

def test_related_records_and_constraints(tmp_path):
    db = initialize_database(tmp_path / "meeting.sqlite3")
    meeting, action = str(uuid4()), str(uuid4())
    with sqlite3.connect(db) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("INSERT INTO meetings (id,title,source_type,transcript_text) VALUES (?,?,?,?)",
                     (meeting,"Test meeting","txt","Pat will send the report."))
        conn.execute("INSERT INTO action_items (id,meeting_id,description,owner) VALUES (?,?,?,?)",
                     (action,meeting,"Send report","Pat"))
        conn.execute("INSERT INTO evidence_spans (id,meeting_id,action_id,quotation,start_char,end_char) VALUES (?,?,?,?,?,?)",
                     (str(uuid4()),meeting,action,"Pat will send the report.",0,25))
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO action_items (id,meeting_id,description,status) VALUES (?,?,?,?)",
                         (str(uuid4()),meeting,"Bad status","archived"))
        conn.rollback()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO decisions (id,meeting_id,statement) VALUES (?,?,?)",
                         (str(uuid4()),str(uuid4()),"Missing meeting"))
        conn.rollback()
    assert database_health(db)["counts"]["open_actions"] == 1

def test_future_version_refused(tmp_path):
    db = tmp_path / "future.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.execute("PRAGMA user_version=99")
    with pytest.raises(RuntimeError, match="newer"):
        initialize_database(db)
