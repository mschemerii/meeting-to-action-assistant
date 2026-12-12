"""Regression tests for Week 5 ingestion, migration, and evidence handling."""
import sqlite3
from pathlib import Path

import pytest

from meeting_to_action.ingestion import ImportedTranscript, TranscriptImportError, read_transcript
from meeting_to_action.evidence import match_evidence, validate_extraction
from meeting_to_action.storage import (
    initialize_database, import_meeting, list_meetings, get_meeting,
    save_extraction, get_extraction, list_action_items, set_processing_status,
    database_health, DDL, SCHEMA_VERSION,
)


def test_docx_import(tmp_path):
    from docx import Document
    file = tmp_path / "meeting.docx"
    doc = Document()
    doc.add_paragraph("Alex: Approved the project.")
    doc.add_table(rows=1, cols=2).rows[0].cells[0].text = "Owner"
    doc.save(file)
    result = read_transcript(file)
    assert result.source_type == "docx"
    assert "Approved the project." in result.transcript_text
    assert "Owner" in result.transcript_text


def test_pdf_import(tmp_path):
    from pypdf import PdfWriter
    # Empty page has no extractable text and must produce a helpful OCR exclusion.
    file = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    with file.open("wb") as target:
        writer.write(target)
    with pytest.raises(TranscriptImportError, match="No selectable text"):
        read_transcript(file)


def test_malformed_docs(tmp_path):
    for suffix in (".docx", ".pdf"):
        file = tmp_path / f"corrupt{suffix}"
        file.write_bytes(b"bad document")
        with pytest.raises(TranscriptImportError, match="Malformed or unreadable"):
            read_transcript(file)


def test_evidence_normalization_and_speaker_prefix():
    transcript = "Alex: We approved the plan.\nSam: I'll send it Friday."
    match = match_evidence(transcript, "Alex: We approved  the plan.")
    assert match is not None
    assert transcript[match.start_char:match.end_char] == match.quotation
    assert match_evidence(transcript, "Speaker: We approved the plan.") is not None
    assert match_evidence(transcript, "Alex: We approved a new budget.") is None


def test_schema_and_unsupported_evidence():
    transcript = "Sam: I will deliver the draft by Friday."
    payload = {"decisions": [{"statement": "Approved", "evidence": "Not in transcript"}],
               "action_items": [{"description": "Deliver draft", "owner": "Sam",
                                 "due_date": "Friday", "evidence": transcript}],
               "blockers": [], "unresolved_questions": []}
    valid, rejected = validate_extraction(payload, transcript)
    assert len(valid["action_items"]) == 1
    assert len(valid["decisions"]) == 0
    assert len(rejected) == 1
    with pytest.raises(ValueError, match="exactly"):
        validate_extraction({"decisions": []}, transcript)


def test_migration_preserves_legacy_records(tmp_path):
    db = tmp_path / "legacy.sqlite3"
    # Construct a genuine v1 database, not a current schema relabeled v1.
    with sqlite3.connect(db) as conn:
        conn.executescript(DDL)
        conn.execute("PRAGMA user_version = 1")
        conn.execute("""INSERT INTO meetings(id,title,transcript_text)
                        VALUES('legacy','Old record','Historical transcript')""")
    initialize_database(db)
    with sqlite3.connect(db) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert conn.execute("SELECT transcript_text FROM meetings WHERE id='legacy'").fetchone()[0] == "Historical transcript"
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='meeting_processing'").fetchone()


def test_import_duplicate_and_restart_persistence(tmp_path):
    db = initialize_database(tmp_path / "meetings.sqlite3")
    source = ImportedTranscript("notes.txt", "Alex: We approve the plan.", "txt")
    first, inserted = import_meeting(db, source)
    second, again = import_meeting(db, source)
    assert inserted and not again and first == second
    assert len(list_meetings(db)) == 1
    result = {"model": "Qwen3.5-4B", "rejected": [], "verified": {
        "decisions": [{"statement": "Approve plan", "evidence": source.transcript_text,
                       "start_char": 0, "end_char": len(source.transcript_text)}],
        "action_items": [], "blockers": [], "unresolved_questions": []}}
    set_processing_status(db, first, "processing", "Qwen3.5-4B")
    save_extraction(db, first, result)
    assert database_health(db)["schema_version"] == SCHEMA_VERSION
    assert len(get_extraction(db, first)["decisions"]) == 1
    assert get_meeting(db, first)["transcript_text"] == source.transcript_text
    assert list_meetings(db)[0]["status"] == "completed"
    save_extraction(db, first, result)
    assert len(get_extraction(db, first)["decisions"]) == 1


def test_action_evidence_stored_and_retrievable(tmp_path):
    db = initialize_database(tmp_path / "meeting.sqlite3")
    transcript = "Sam: I will finish it Friday."
    meeting, _ = import_meeting(db, ImportedTranscript("a.txt", transcript, "txt"))
    save_extraction(db, meeting, {"model": "4B", "rejected": [], "verified": {
        "decisions": [], "action_items": [{
            "description": "Finish it", "owner": "Sam", "due_date": "Friday",
            "evidence": transcript, "start_char": 0, "end_char": len(transcript)
        }], "blockers": [], "unresolved_questions": []}})
    action = list_action_items(db)[0]
    assert action["owner"] == "Sam"
    assert action["due_date"] == "Friday"
    assert transcript[action["start_char"]:action["end_char"]] == action["quotation"]


def test_transaction_rolls_back_invalid_extraction(tmp_path):
    db = initialize_database(tmp_path / "meeting.sqlite3")
    meeting, _ = import_meeting(db, ImportedTranscript("x.txt", "Original", "txt"))
    bad = {"model": "4B", "rejected": [], "verified": {
        "decisions": [{"statement": "valid", "evidence": "Original", "start_char": 0,
                       "end_char": 8}],
        "action_items": [{"description": "bad", "owner": "A", "due_date": None,
                          "evidence": "absent", "start_char": -1, "end_char": 0}],
        "blockers": [], "unresolved_questions": []}}
    with pytest.raises(sqlite3.IntegrityError):
        save_extraction(db, meeting, bad)
    assert get_extraction(db, meeting)["decisions"] == []
