"""Long-meeting coverage and desktop wiring; simulated model only."""
from datetime import date
import json
import pytest

from meeting_to_action import extraction, tasks
from meeting_to_action.evidence import KINDS
from meeting_to_action.storage import initialize_database, list_action_items


def outcome(segment, quote, owner="Michael"):
    start=segment.index(quote)
    verified={kind:[] for kind in KINDS}
    verified["action_items"].append({"description":"Send report","owner":owner,"due_date":None,
                                     "evidence":quote,"start_char":start,"end_char":start+len(quote)})
    return {"model":"mock","verified":verified,"rejected":[],"raw":"{}","corrections":[],"schema_valid":True}


def test_segments_cover_every_character():
    text="".join(f"Line {i}: unique discussion of the system.\n" for i in range(1100))
    segments=list(extraction.transcript_segments(text,size=3000,overlap=400))
    assert segments[0][0]==0 and segments[-1][1]==len(text)
    assert all(0<end-start<=3000 and text[start:end]==body for start,end,body in segments)
    assert all(a[0]<b[0]<a[1] for a,b in zip(segments,segments[1:]))
    assert max(end for _,end,_ in segments)==len(text)


def test_long_extraction_keeps_end_and_deduplicates(monkeypatch):
    quote="Michael: I will send the report."
    # Select an overlap boundary deliberately, then insert one unique quote.
    text=("a"*11500)+"\n"+quote+"\n"+("b"*17000)+"\nRachel: I will verify the results."
    calls=[]
    def fake(segment,url,model,*,segmented=False):
        assert segmented
        calls.append(segment)
        if quote in segment:
            return outcome(segment,quote)
        verified={kind:[] for kind in KINDS}
        last="Rachel: I will verify the results."
        if last in segment:
            item=outcome(segment,last,"Rachel")["verified"]["action_items"][0]
            item["description"]="Verify results"
            verified["action_items"].append(item)
        return {"model":"mock","verified":verified,"rejected":[],"corrections":[],"raw":"{}"}
    monkeypatch.setattr(extraction,"_extract_segment",fake)
    result=extraction.extract_meeting(text,"http://localhost:8080/v1","mock")
    items=result["verified"]["action_items"]
    assert len(items)==2 and len(calls)>=3
    assert any(a["owner"]=="Rachel" for a in items)
    assert all(text[a["start_char"]:a["end_char"]]==a["evidence"] for a in items)
    assert result["duplicates_removed"]>=1
    assert result["limitations"]


def test_conflicting_overlap_is_quarantined():
    text="Intro. Michael: I will send the report. End."
    quote="Michael: I will send the report."
    first=outcome(text,quote)
    second=outcome(text[7:],quote,"David")
    verified,rejected,_,_,_=extraction._reconcile_segments([(0,first),(7,second)],text)
    assert not verified["action_items"] and any("conflicting owner" in r for r in rejected)


def test_failed_segment_does_not_return_partial_extraction(monkeypatch):
    text="word "*7000
    calls=[]
    def fake(*args,**kwargs):
        calls.append(args[0])
        if len(calls)>1:
            raise ValueError("test failure")
        return {"model":"mock","verified":{k:[] for k in KINDS},"rejected":[],"corrections":[],"raw":"{}"}
    monkeypatch.setattr(extraction,"_extract_segment",fake)
    with pytest.raises(RuntimeError,match="no partial result saved"):
        extraction.extract_meeting(text,"http://localhost:8080/v1")


def test_valid_but_length_limited_completion_rejected(monkeypatch):
    payload=json.dumps({kind:[] for kind in KINDS})
    monkeypatch.setattr(extraction,"_json_request",lambda url,*args,**kwargs:
                       {"data":[{"id":"mock"}]} if url.endswith("/models") else
                       {"choices":[{"finish_reason":"length","message":{"content":payload}}]})
    with pytest.raises(ValueError,match="output limit"):
        extraction.extract_meeting("Test meeting","http://localhost:8080/v1")


def test_desktop_hierarchy_reports_and_dashboard(tmp_path,qt_app,monkeypatch):
    from PySide6.QtCore import Qt
    from meeting_to_action.gui.main_window import MainWindow
    from meeting_to_action.reporting import utc_today
    db=initialize_database(tmp_path/"gui.sqlite3")
    parent=tasks.create_task(db,"Parent task","Michael")
    child=tasks.create_task(db,"Child task","Rachel",parent_id=parent)
    window=MainWindow()
    try:
        window.database_input.setText(str(db))
        window._refresh_actions()
        tree=window.actions_list
        assert tree.topLevelItemCount()==1
        assert tree.topLevelItem(0).childCount()==1
        assert tree.topLevelItem(0).text(7)=="0/1"
        assert tree.topLevelItem(0).child(0).data(0,Qt.ItemDataRole.UserRole)["id"]==child
        window.action_fields["owner"].setText("Rachel")
        assert tree.topLevelItemCount()==1 and tree.topLevelItem(0).isExpanded()
        window.action_fields["owner"].clear()
        window._refresh_report_filters()
        window.report_end.setText(str(utc_today()))
        window.report_owner.setCurrentText("Michael")
        monkeypatch.setattr(window,"_run_operation",lambda operation,button,label,success:success(operation()))
        window._generate_report()
        assert "Parent task" in window.report_output.toPlainText()
        assert "Child task" not in window.report_output.toPlainText()
        window._refresh_dashboard()
        assert "Subtasks" in window.dashboard_output.toPlainText()
    finally:
        window.close()


def test_real_modal_form_preserves_input_widgets(qt_app):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QLineEdit, QApplication, QDialog
    from meeting_to_action.gui.main_window import MainWindow
    window = MainWindow()
    try:
        field = QLineEdit()
        def accept():
            dialog = QApplication.activeModalWidget()
            assert isinstance(dialog, QDialog)
            field.setText("Desktop acceptance")
            dialog.accept()
        QTimer.singleShot(0, accept)
        assert window._form("Test form", [("Name", field)])
        assert field.text() == "Desktop acceptance"
    finally:
        window.close()


def test_recorded_owner_lookup_without_model(tmp_path):
    from meeting_to_action.history import task_lookup
    db = initialize_database(tmp_path/"lookup.sqlite3")
    tasks.create_task(db,"Implement durable retry coordinator","Michael","2026-09-18")
    tasks.create_task(db,"Review design","Sarah")
    result = task_lookup(db,"What tasks are assigned to Michael?")
    assert result["mode"] == "recorded task database"
    assert "Implement durable retry coordinator" in result["answer"]
    assert "2026-09-18" in result["answer"]
    assert "Review design" not in result["answer"]
    assert task_lookup(db,"What was discussed?") is None


def test_unrelated_approval_evidence_is_not_an_answer():
    from meeting_to_action.history import conservative_question_answer
    result = {"answer":"No change of broker is approved.", "excerpts":[{"quote":"No change of broker is approved."}], "sources":[{"citation":1}]}
    checked = conservative_question_answer("Was a lunar mining project approved?",result)
    assert checked["answer"].startswith("Unknown")
    assert not checked["excerpts"] and not checked["sources"]
