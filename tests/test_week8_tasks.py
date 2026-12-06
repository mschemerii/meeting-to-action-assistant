"""Week 8 persistence and reporting regression tests; no live model required."""
from datetime import date, timedelta
from pathlib import Path
import csv
import io
import sqlite3
import pytest

from meeting_to_action import tasks, reporting
from meeting_to_action.storage import (DDL, SCHEMA_VERSION, initialize_database, database_health,
    import_meeting, save_extraction, list_action_items, action_history, change_action_status, get_extraction)
from meeting_to_action.ingestion import ImportedTranscript
from meeting_to_action.history import index_history


@pytest.fixture
def db(tmp_path):
    return initialize_database(tmp_path/"week8.sqlite3")


def row(path, ident):
    return next(a for a in list_action_items(path) if a["id"]==ident)


def extracted(path):
    quote="Michael: I will implement the queue retry policy."
    mid,_=import_meeting(path,ImportedTranscript("meeting.txt","Meeting date: 2026-11-09\n"+quote,"txt"))
    start=len("Meeting date: 2026-11-09\n")
    result={"model":"mock","rejected":[],"verified":{"decisions":[],"blockers":[],"unresolved_questions":[],
        "action_items":[{"description":"Implement queue retry policy","owner":"Michael","due_date":None,
                         "evidence":quote,"start_char":start,"end_char":start+len(quote)}]}}
    save_extraction(path,mid,result)
    return mid,list_action_items(path)[0]["id"],result


def test_legacy_migration_preserves_foreign_keys_and_history(tmp_path):
    path=tmp_path/"legacy.sqlite3"
    with sqlite3.connect(path) as conn:
        conn.executescript(DDL)
        conn.execute("PRAGMA user_version=1")
        conn.execute("INSERT INTO meetings(id,title,transcript_text) VALUES ('m','Legacy','I will do it')")
        conn.execute("INSERT INTO action_items(id,meeting_id,description,status,completed_at) VALUES ('a','m','Do it','completed','2026-11-09 13:00:00')")
        conn.execute("INSERT INTO action_status_events(id,action_id,old_status,new_status) VALUES ('e','a','open','completed')")
        conn.execute("INSERT INTO evidence_spans(id,meeting_id,action_id,quotation,start_char,end_char) VALUES ('q','m','a','I will do it',0,12)")
        conn.execute("INSERT INTO transcript_chunks(id,meeting_id,chunk_index,content,start_char,end_char) VALUES ('c','m',0,'I will do it',0,12)")
        conn.execute("INSERT INTO chunk_embeddings(id,chunk_id,model_id,dimensions,vector) VALUES ('v','c','test',1,?)",(b'[1]',))
    initialize_database(path)
    assert database_health(path)["schema_version"]==SCHEMA_VERSION
    assert row(path,"a")["status"]=="completed"
    assert row(path,"a")["quotation"]=="I will do it"
    assert action_history(path,"a")[0]["id"]=="e"
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM chunk_embeddings").fetchone()[0]==1
        assert conn.execute("PRAGMA foreign_key_check").fetchall()==[]


def test_independent_tasks_notes_and_completion(db):
    parent=tasks.create_task(db,"Build service","Michael")
    a=tasks.create_task(db,"Add tests","Rachel","2026-12-10",parent_id=parent)
    b=tasks.create_task(db,"Review design","David",parent_id=parent)
    assert tasks.child_progress(db,parent)==(0,2)
    with pytest.raises(ValueError,match="top-level"):
        tasks.create_task(db,"Invalid grandchild",parent_id=a)
    tasks.edit_task(db,a,"Add regression tests","Emily","2026-12-11")
    assert row(db,a)["owner"]=="Emily"
    tasks.add_progress(db,a,"Wrote first tests")
    tasks.add_progress(db,a,"Run failure injection",kind="plan")
    assert row(db,a)["status"]=="open"
    assert [n["kind"] for n in tasks.progress_notes(db,a)]==["progress","plan"]
    change_action_status(db,a,"in_progress")
    change_action_status(db,a,"blocked","Missing sample data")
    change_action_status(db,a,"completed","Data received")
    assert tasks.child_progress(db,parent)==(1,2)
    with pytest.raises(ValueError,match="override"):
        change_action_status(db,parent,"completed")
    change_action_status(db,b,"completed")
    assert row(db,parent)["status"]=="open"
    assert tasks.child_progress(db,parent)==(2,2)
    change_action_status(db,parent,"completed","Confirmed by user")
    with pytest.raises(ValueError,match="Parent task"):
        change_action_status(db,a,"open")
    change_action_status(db,parent,"open")
    change_action_status(db,a,"open")
    assert row(db,a)["completed_at"] is None
    assert [e["new_status"] for e in action_history(db,a)]==["in_progress","blocked","completed","open"]
    initialize_database(db)
    assert tasks.child_progress(db,parent)==(1,2)


def test_parent_override_is_audited(db):
    parent=tasks.create_task(db,"Parent")
    tasks.create_task(db,"Child",parent_id=parent)
    assert change_action_status(db,parent,"completed","Approved exception",override=True)
    assert action_history(db,parent)[0]["note"]=="Override: Incomplete subtasks | Approved exception"
    with pytest.raises(ValueError,match="incomplete"):
        tasks.create_task(db,"Late child",parent_id=parent)


def test_sprint_assignment_and_constraints(db):
    project=tasks.create_project(db,"Atlas","Local workflow")
    another=tasks.create_project(db,"Orion")
    sprint=tasks.create_sprint(db,project,"Sprint 1","2026-11-09","2026-11-13","Baseline")
    with pytest.raises(ValueError):
        tasks.create_sprint(db,project,"Invalid","2026-11-13","2026-11-09")
    with pytest.raises(sqlite3.IntegrityError):
        tasks.create_task(db,"Invalid assignment",project_id=another,sprint_id=sprint)
    a=tasks.create_task(db,"Action",project_id=project,sprint_id=sprint)
    assert not tasks.assign_task(db,a,project,sprint)
    assert tasks.assign_task(db,a,None,None)
    assert row(db,a)["sprint_id"] is None
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM action_assignment_events WHERE action_id=?",(a,)).fetchone()[0]==2


def test_reprocessing_protects_manual_children_and_assignments(db):
    mid,parent,result=extracted(db)
    child=tasks.create_task(db,"Implement tests","Rachel",parent_id=parent)
    tasks.add_progress(db,child,"Test fixture ready")
    save_extraction(db,mid,result)
    assert row(db,child)["parent_id"]==parent
    assert len(tasks.progress_notes(db,child))==1
    result["verified"]["action_items"][0]["owner"]="David"
    with pytest.raises(ValueError,match="tracked commitment"):
        save_extraction(db,mid,result)
    assert row(db,parent)["owner"]=="Michael"
    with pytest.raises(ValueError,match="manual"):
        tasks.edit_task(db,parent,"Changed")


def test_confirmed_deletion_preserves_tasks_and_history(db):
    mid,parent,_=extracted(db)
    child=tasks.create_task(db,"Manual subtask",parent_id=parent)
    tasks.add_progress(db,child,"Evidence retained as user note")
    change_action_status(db,parent,"in_progress")
    index_history(db)
    with sqlite3.connect(db) as conn:
        chunk=conn.execute("SELECT id FROM transcript_chunks WHERE meeting_id=?",(mid,)).fetchone()[0]
        conn.execute("INSERT INTO chunk_embeddings(id,chunk_id,model_id,dimensions,vector) VALUES ('v',?,'test',1,?)",(chunk,b'[1]'))
    impact=tasks.deletion_impact(db,mid)
    assert impact["action_items"]==1 and impact["subtasks_preserved"]==1 and impact["chunk_embeddings"]==1
    with pytest.raises(ValueError,match="confirmation"):
        tasks.delete_meeting(db,mid)
    tasks.delete_meeting(db,mid,confirmed=True)
    assert row(db,parent)["meeting_id"] is None and row(db,parent)["quotation"] is None
    assert row(db,child)["parent_id"]==parent
    assert len(action_history(db,parent))==1 and len(tasks.progress_notes(db,child))==1
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM chunk_embeddings").fetchone()[0]==0
        assert conn.execute("SELECT COUNT(*) FROM evidence_spans").fetchone()[0]==0
    assert database_health(db)["counts"]["meetings"]==0


def test_report_historical_status_and_sprint_carryover(db):
    project=tasks.create_project(db,"Atlas")
    s1=tasks.create_sprint(db,project,"Sprint 1","2026-11-09","2026-11-13","First goal")
    s2=tasks.create_sprint(db,project,"Sprint 2","2026-11-16","2026-11-20","Second goal")
    a=tasks.create_task(db,"Build service","Michael","2026-11-12",project_id=project,sprint_id=s1)
    child=tasks.create_task(db,"Write tests","Michael",parent_id=a,project_id=project,sprint_id=s1)
    other=tasks.create_task(db,"Review","Sarah",project_id=project,sprint_id=s1)
    change_action_status(db,a,"in_progress")
    change_action_status(db,a,"completed",override=True)
    change_action_status(db,a,"open")
    tasks.add_progress(db,a,"Fixed retries")
    tasks.add_progress(db,a,"Review tomorrow",kind="plan")
    tasks.assign_task(db,a,project,s2)
    # Replay known historical times in this disposable synthetic database.
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE action_items SET created_at='2026-11-09 09:00:00'")
        for e,stamp in zip(action_history(db,a),["2026-11-09 10:00:00","2026-11-10 10:00:00","2026-11-11 10:00:00"]):
            conn.execute("UPDATE action_status_events SET changed_at=? WHERE id=?",(stamp,e["id"]))
        conn.execute("UPDATE action_progress_notes SET created_at='2026-11-10 12:00:00'")
        conn.execute("UPDATE action_assignment_events SET changed_at='2026-11-09 09:00:00' WHERE old_sprint_id IS NULL")
        conn.execute("UPDATE action_assignment_events SET changed_at='2026-11-13 16:00:00' WHERE old_sprint_id IS NOT NULL")
    first=reporting.report(db,"2026-11-09","2026-11-10",owner="Michael",sprint_id=s1)
    assert first["counts"]["completed"]==1 and first["subtask_counts"]["open"]==1
    assert first["completion_percent"]==100
    assert {x["id"] for x in first["tasks"]}=={a,child}
    assert first["tasks"][0]["status_as_of"] in {"completed","open"}
    text=reporting.markdown(first)
    assert "Fixed retries" in text and "Review tomorrow" in text and "First goal" in text
    second=reporting.report(db,"2026-11-16","2026-11-20",sprint_id=s2)
    assert second["counts"]["open"]==1 and second["tasks"][0]["carried_from"]=="Sprint 1"
    assert second["tasks"][0]["overdue"]
    assert reporting.dashboard(db,as_of=date(2026,11,20))["counts"]["open"]==2


def test_deadlines_and_csv_safety(db):
    assert reporting.resolve_due_date("tomorrow","2026-11-09")==date(2026,11,10)
    assert reporting.resolve_due_date("next week","2026-11-09") is None
    assert reporting.resolve_due_date("tomorrow") is None
    assert reporting.resolve_due_date("2026-02-30") is None
    ident=tasks.create_task(db,"=1+1","Michael")
    output=list(csv.DictReader(io.StringIO(reporting.tasks_csv(list_action_items(db)))))
    assert output[0]["id"]==ident and output[0]["description"]=="'=1+1"


def test_operational_brief_and_pdf(db,tmp_path,qt_app):
    from meeting_to_action.gui.week8 import write_pdf
    from pypdf import PdfReader
    mid,_,_=extracted(db)
    brief=reporting.operational_brief(db,mid)
    assert "Michael" in brief and "I will implement the queue retry policy." in brief
    output=tmp_path/"brief.pdf"
    write_pdf(output,brief)
    # Qt/PDF readers may encode visual word spacing as tabs or line breaks.
    extracted_text=" ".join(p.extract_text() for p in PdfReader(output).pages)
    assert "queue retry" in " ".join(extracted_text.lower().split())
