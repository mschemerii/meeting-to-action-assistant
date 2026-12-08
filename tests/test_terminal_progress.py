from io import StringIO
from meeting_to_action.terminal_progress import TerminalProgress
from meeting_to_action import extraction
from meeting_to_action.evidence import KINDS

def test_progress_reports_completed_units_and_stage():
    stream=StringIO()
    bar=TerminalProgress("Meetings",6,stream=stream)
    bar.update(2,"meeting",stage=("Semantic review",3,12))
    bar.update(6,"finished")
    bar.close()
    assert "2/6" in stream.getvalue()
    assert "3/12" in stream.getvalue()
    assert "100.0%" in stream.getvalue()
    assert "\x1b" not in stream.getvalue()

def test_progress_quiet_mode():
    stream=StringIO()
    bar=TerminalProgress("Meetings",1,stream=stream,enabled=False)
    bar.update(1)
    bar.close()
    assert stream.getvalue()==""

def test_extraction_callback(monkeypatch):
    events=[]
    result={"model":"mock","verified":{k:[] for k in KINDS},"corrections":[]}
    monkeypatch.setattr(extraction,"_extract_segment",lambda *a:result)
    extraction.extract_meeting("Sample","http://localhost:8080/v1",
                               progress=lambda *event:events.append(event))
    assert events==[("Extraction",0,1),("Extraction",1,1),
                    ("Semantic review",0,0),("Semantic review",0,0)]
