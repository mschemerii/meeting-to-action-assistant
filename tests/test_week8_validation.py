"""Verify independent validation and bounded recovery without a live model."""
import json
import pytest
from meeting_to_action import extraction
from meeting_to_action.evidence import KINDS, extraction_schema, structural_errors
from meeting_to_action.validation_metrics import validation_metrics

TRANSCRIPT = "Sam: I will send the report Friday."
URL = "http://127.0.0.1:8080/v1"

def payload():
    return {**{kind: [] for kind in KINDS}, "action_items": [
        {"description":"Send report", "owner":"Sam", "due_date":"Friday", "evidence":TRANSCRIPT}]}

def simulate(monkeypatch, responses):
    requests = []
    iterator = iter(responses)
    def request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data":[{"id":"mock"}]}
        requests.append(data)
        value = next(iterator)
        return {"choices":[{"finish_reason":"stop","message":{
            "content":value if isinstance(value,str) else json.dumps(value)}}]}
    monkeypatch.setattr(extraction,"_json_request",request)
    return requests

def test_schema_requires_all_fields_and_forbids_extra_fields():
    schema = extraction_schema()
    assert set(schema["required"]) == set(KINDS)
    assert not schema["additionalProperties"]
    action = schema["properties"]["action_items"]["items"]
    assert set(action["required"]) == {"description","owner","due_date","evidence"}
    assert not action["additionalProperties"]

@pytest.mark.parametrize("bad", ["missing","wrong_type","extra","blank","evidence_type"])
def test_structural_errors_are_independent(bad):
    value = payload()
    if bad == "missing":
        del value["action_items"][0]["owner"]
    elif bad == "wrong_type":
        value["action_items"][0]["owner"] = 123
    elif bad == "extra":
        value["unexpected"] = []
    elif bad == "blank":
        value["action_items"][0]["description"] = " "
    else:
        value["action_items"][0]["evidence"] = 42
    assert structural_errors(value)

def test_invalid_json_retry_preserves_first_attempt(monkeypatch):
    requests = simulate(monkeypatch,["not json",payload()])
    result = extraction.extract_meeting(TRANSCRIPT,URL)
    assert result["schema_valid"] and result["selected_attempt"] == 2
    assert not result["validation_attempts"][0]["json_valid"]
    assert result["validation_attempts"][0]["raw"] == "not json"
    assert result["validation_attempts"][1]["structural_valid"]
    assert requests[0]["response_format"]["schema"] == extraction_schema()
    assert "Correct the previous response" in requests[1]["messages"][0]["content"]

def test_structural_retry_recovers_missing_fields(monkeypatch):
    bad = payload()
    del bad["action_items"][0]["due_date"]
    simulate(monkeypatch,[bad,payload()])
    result = extraction.extract_meeting(TRANSCRIPT,URL)
    first = result["validation_attempts"][0]
    assert first["json_valid"] and not first["structural_valid"]
    assert result["selected_attempt"] == 2

def test_unsupported_evidence_is_not_structural_failure(monkeypatch):
    bad = payload()
    bad["action_items"][0]["evidence"] = "Invented quotation."
    simulate(monkeypatch,[bad,payload()])
    result = extraction.extract_meeting(TRANSCRIPT,URL)
    first = result["validation_attempts"][0]
    assert first["structural_valid"] and first["evidence_valid"] == 0
    assert first["evidence_total"] == 1
    report = validation_metrics([{"result":result}])
    assert report["first_pass_validation"]["structural_compliance_by_meeting"]["rate"] == 1
    assert report["first_pass_validation"]["raw_evidence_validity"]["rate"] == 0
    assert report["final_validation"]["raw_evidence_validity"]["rate"] == 1

def test_persistent_invalid_output_has_two_attempts(monkeypatch):
    requests = simulate(monkeypatch,["invalid","still invalid"])
    with pytest.raises(extraction.ExtractionValidationError) as error:
        extraction.extract_meeting(TRANSCRIPT,URL)
    assert len(requests) == len(error.value.validation_attempts) == 2
    report = validation_metrics([{"error":str(error.value),
                                  "validation_attempts":error.value.validation_attempts}])
    assert report["final_validation"]["structural_compliance_by_meeting"]["rate"] == 0

def test_retry_does_not_discard_more_valid_first_attempt(monkeypatch):
    bad = payload()
    bad["decisions"] = [{"statement":"Approved","evidence":"Absent"}]
    worse = {"decisions":[]}
    simulate(monkeypatch,[bad,worse])
    result = extraction.extract_meeting(TRANSCRIPT,URL)
    assert result["selected_attempt"] == 1
    assert len(result["verified"]["action_items"]) == 1
    assert not result["schema_valid"]

def test_prompt_filters_conversational_questions():
    assert "rhetorical questions" in extraction.SYSTEM_PROMPT
    assert "concrete answer still needed" in extraction.SYSTEM_PROMPT
