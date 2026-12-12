import json
from meeting_to_action.evidence import KINDS, match_evidence
from meeting_to_action.outcome_review import review_outcomes

def test_typographic_apostrophe_preserves_source():
    text="Emily: I will update Michael’s coordinator."
    match=match_evidence(text,"Emily: I will update Michael's coordinator.")
    assert match.quotation==text and match.start_char==0 and match.end_char==len(text)

def test_incorrect_speaker_and_timestamp_rejected():
    text="[14:03:24] David: We need approval."
    assert match_evidence(text,"[14:03:49] David: We need approval.") is None
    assert match_evidence(text,"James: We need approval.") is None

def run(kind,quote,verdict=None):
    items={k:[] for k in KINDS}
    key="question" if kind=="unresolved_questions" else "description"
    items[kind]=[{key:quote,"evidence":quote,"start_char":0,"end_char":len(quote)}]
    def request(*args,**kwargs):
        if verdict is None: raise AssertionError("No inference expected")
        return {"choices":[{"message":{"content":json.dumps({"reviews":[{"id":0,**verdict}]})}}]}
    return review_outcomes(items,quote,"http://localhost:8080/v1","mock",request=request)

def test_existing_assignment_excluded():
    result,audit=run("action_items","Review dependency; this is not a separate assignment.")
    assert not result["action_items"] and audit[0]["after"] is None

def test_hypothetical_question_excluded():
    result,audit=run("unresolved_questions","For planning, imagine a failed test. What happens?")
    assert not result["unresolved_questions"]

def test_uncertain_question_retained():
    result,audit=run("unresolved_questions","Who owns the sandbox?",{"verdict":"uncertain","reason":"uncertain","support_id":None})
    assert len(result["unresolved_questions"])==1

def test_invalid_support_cannot_remove_question():
    result,audit=run("unresolved_questions","Who owns the sandbox?",{"verdict":"exclude","reason":"resolved","support_id":999})
    assert len(result["unresolved_questions"])==1

def test_valid_support_exclusion_audited():
    result,audit=run("unresolved_questions","This was a rhetorical question.",{"verdict":"exclude","reason":"discussion_only","support_id":0})
    assert not result["unresolved_questions"] and audit[0]["support"]["id"]==0
