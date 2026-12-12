import json
from io import StringIO
from types import SimpleNamespace
from meeting_to_action.evidence import KINDS
from meeting_to_action.outcome_review import review_outcomes
from meeting_to_action.terminal_progress import TerminalProgress

def review(lines, kind, verdicts):
    transcript="\n".join(lines)
    items={k:[] for k in KINDS}
    key={"decisions":"statement","blockers":"description","unresolved_questions":"question"}[kind]
    for line in lines:
        start=transcript.index(line)
        items[kind].append({key:line,"evidence":line,"start_char":start,"end_char":start+len(line)})
    calls=[]
    def request(url,data,timeout):
        rows=json.loads(data["messages"][1]["content"])["candidates"]
        calls.append(rows)
        results=[{"id":row["id"],**verdicts[row["id"]]} for row in rows if row["id"] in verdicts]
        return {"choices":[{"finish_reason":"stop","message":{"content":json.dumps({"reviews":results})}}]}
    output,audit=review_outcomes(items,transcript,"http://localhost:8080/v1","mock",request=request)
    return output[kind],audit,calls

def keep():
    return {"verdict":"keep","reason":"supported","support_id":None}

def test_multiple_candidates_share_request():
    result,audit,calls=review(["Who owns the export?","Who approves the contract?","What is the deadline?"],"unresolved_questions",{i:keep() for i in range(3)})
    assert len(calls)==1 and len(calls[0])==3 and len(result)==3

def test_incomplete_batch_retains_every_candidate():
    result,audit,calls=review(["Who owns the export?","Who approves the contract?"],"unresolved_questions",{0:{"verdict":"exclude","reason":"resolved","support_id":0}})
    assert len(result)==2
    assert all(a["rule"]=="semantic_review_unavailable" for a in audit)

def test_explicit_open_question_protected():
    result,_,_=review(["Who owns the export? No owner yet."],"unresolved_questions",{0:{"verdict":"exclude","reason":"discussion_only","support_id":0}})
    assert len(result)==1

def test_real_blocker_protected():
    result,_,_=review(["Still working, but cannot proceed until the dependency arrives."],"blockers",{0:{"verdict":"exclude","reason":"not_blocked","support_id":0}})
    assert len(result)==1

def test_incomplete_work_not_a_blocker():
    result,_,_=review(["Still working on the export; not yet complete."],"blockers",{0:{"verdict":"exclude","reason":"not_blocked","support_id":0}})
    assert not result

def test_distinct_decisions_not_merged():
    result,_,_=review(["Approved export for Friday.","Approved export for Monday."],"decisions",{0:keep(),1:{"verdict":"duplicate","reason":"same_outcome","support_id":0}})
    assert len(result)==2

def test_terminal_width_limit(monkeypatch):
    class TTY(StringIO):
        def isatty(self):return True
    import meeting_to_action.terminal_progress as module
    monkeypatch.setattr(module.os,"get_terminal_size",lambda fd:SimpleNamespace(columns=60))
    monkeypatch.setattr(module.shutil,"get_terminal_size",lambda *a:SimpleNamespace(columns=60))
    stream=TTY()
    bar=TerminalProgress("Meetings",6,stream=stream)
    try:
        bar.update(5,"very_long_meeting_name"*10,stage=("Semantic review",3,24))
    finally:
        bar.close()
    line=stream.getvalue().split("\\x1b[2K")[-1] if False else stream.getvalue().split("\x1b[2K")[-1].strip()
    assert len(line)<=59
    assert "5/6" in line and "3/24" in line
