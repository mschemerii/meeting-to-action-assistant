"""Local extraction transport and scoring regression tests (no model required)."""
import json
import pytest

from meeting_to_action import extraction
from meeting_to_action.evaluation import evaluate


def test_extraction_uses_local_model_and_evidence(monkeypatch):
    transcript = "Sam: I will deliver the notes tomorrow."
    payload = {"decisions": [], "action_items": [{
        "description": "Deliver the notes", "owner": "Sam", "due_date": "tomorrow",
        "evidence": transcript}], "blockers": [], "unresolved_questions": []}
    calls = []
    def fake_request(url, data=None, timeout=30):
        calls.append((url, data))
        if url.endswith("/models"):
            return {"data": [{"id": "Qwen3.5-4B-Q4_K_M.gguf"}]}
        return {"choices": [{"message": {"content": json.dumps(payload)}}]}
    monkeypatch.setattr(extraction, "_json_request", fake_request)
    outcome = extraction.extract_meeting(transcript, "http://127.0.0.1:8080/v1",
                                         "Qwen3.5-4B-Q4_K_M.gguf")
    assert outcome["model"] == "Qwen3.5-4B-Q4_K_M.gguf"
    assert outcome["schema_valid"]
    assert len(outcome["verified"]["action_items"]) == 1
    assert calls[1][1]["temperature"] == 0
    assert calls[1][1]["reasoning_effort"] == "none"


def test_invalid_json_fails(monkeypatch):
    monkeypatch.setattr(extraction, "_json_request",
                        lambda *args, **kwargs: {"data": [{"id": "model"}]}
                        if args[0].endswith("/models")
                        else {"choices": [{"message": {"content": "NOT JSON"}}]})
    with pytest.raises(ValueError, match="invalid JSON"):
        extraction.extract_meeting("Alex: Approved.", "http://localhost:8080/v1")


def test_cloud_urls_rejected():
    with pytest.raises(ValueError, match="local"):
        extraction.extract_meeting("Alex: Approved.", "https://api.example.com/v1")


def test_evaluation_is_exact_not_semantic():
    transcript = "Sam: I will finish the report."
    ref = [{"id": "a", "transcript": transcript, "decisions": [],
            "action_items": [{"description": "Finish report", "owner": "Sam",
                              "due_date": None, "evidence": transcript}],
            "blockers": [], "unresolved_questions": []}]
    pred = [{"id": "a", "schema_valid": True, "decisions": [],
             "action_items": [{"description": "Finish report", "owner": "Sam",
                               "due_date": None, "evidence": transcript}],
             "blockers": [], "unresolved_questions": []}]
    metrics = evaluate(ref, pred)
    assert metrics["overall_item_text_matching"]["f1"] == 1.0
    assert metrics["evidence_validity"]["rate"] == 1.0
    assert metrics["owner_accuracy_on_text_matched_actions"]["rate"] == 1.0
    assert "Not measured" in metrics["semantic_correctness"]


@pytest.mark.parametrize("finish_reason, tokens", [
    ("length", 2048),
    ("stop", 0),
])
def test_empty_model_content_reports_completion_diagnostics(monkeypatch, finish_reason, tokens):
    def fake_request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data": [{"id": "model"}]}
        return {"choices": [{"finish_reason": finish_reason,
                             "message": {"content": ""}}],
                "usage": {"completion_tokens": tokens}}
    monkeypatch.setattr(extraction, "_json_request", fake_request)
    with pytest.raises(ValueError, match=f"empty assistant content.*finish_reason={finish_reason}"):
        extraction.extract_meeting("Alex: Approved.", "http://127.0.0.1:8080/v1")


def test_truncated_json_reports_length_without_logging_transcript(monkeypatch):
    def fake_request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data": [{"id": "model"}]}
        return {"choices": [{"finish_reason": "length",
                             "message": {"content": '{"decisions": ['}}]}
    monkeypatch.setattr(extraction, "_json_request", fake_request)
    with pytest.raises(ValueError, match="finish_reason=length"):
        extraction.extract_meeting("Sensitive meeting text", "http://127.0.0.1:8080/v1")


def test_fenced_json_with_nbsp_indentation_is_accepted(monkeypatch):
    transcript = "Alex: We have approved the revised onboarding checklist."
    expected = {
        "decisions": [{"statement": "Approved checklist", "evidence": transcript}],
        "action_items": [], "blockers": [], "unresolved_questions": []
    }
    raw = "```json\n" + json.dumps(expected, indent=2).replace("  ", chr(160) * 2) + "\n```"
    def fake_request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data": [{"id": "model"}]}
        return {"choices": [{"finish_reason": "stop", "message": {"content": raw}}]}
    monkeypatch.setattr(extraction, "_json_request", fake_request)
    outcome = extraction.extract_meeting(transcript, "http://127.0.0.1:8080/v1")
    assert outcome["schema_valid"]
    assert outcome["verified"]["decisions"][0]["statement"] == "Approved checklist"


def test_parser_does_not_rewrite_nbsp_inside_quoted_evidence():
    raw = json.dumps({"evidence": "A" + chr(160) + "B"})
    assert extraction._parse_model_json(raw)["evidence"] == "A" + chr(160) + "B"


def test_prose_wrapped_json_remains_invalid():
    with pytest.raises(json.JSONDecodeError):
        extraction._parse_model_json('Here is the result: {"decisions":[]}')


def test_wk5_04_mixed_statements_preserve_valid_decision_and_action(monkeypatch):
    """Transport/validation regression; real model recall requires local evaluation."""
    from pathlib import Path

    fixture = json.loads((Path(__file__).resolve().parents[1] /
                          "data/week5_labeled_examples.json").read_text())
    case = next(item for item in fixture if item["id"] == "wk5-04")
    expected = {key: case[key] for key in
                ("decisions", "action_items", "blockers", "unresolved_questions")}

    review_calls = []

    def fake_request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data": [{"id": "model"}]}
        schema = data["response_format"]["schema"]
        if "reviews" in schema["properties"]:
            candidates = json.loads(data["messages"][1]["content"])["candidates"]
            for candidate in candidates:
                assert candidate["category"] in ("decisions", "action_items")
                assert candidate["passages"]
                review_calls.append(candidate)
            result = {"reviews":[{"id":candidate["id"],"verdict":"keep","reason":"supported","support_id":None} for candidate in candidates]}
        else:
            assert "independently" in data["messages"][0]["content"]
            result = expected
        return {"choices": [{"finish_reason": "stop",
                             "message": {"content": json.dumps(result)}}]}

    monkeypatch.setattr(extraction, "_json_request", fake_request)
    outcome = extraction.extract_meeting(case["transcript"],
                                         "http://127.0.0.1:8080/v1")
    assert any(c["category"] == "decisions" for c in review_calls)
    assert all(a["rule"] != "semantic_review_unavailable" for a in outcome["semantic_review"])
    assert outcome["schema_valid"]
    assert not outcome["rejected"]
    assert len(outcome["verified"]["decisions"]) == 1
    assert len(outcome["verified"]["action_items"]) == 1
    assert outcome["verified"]["action_items"][0]["owner"] == "Chris"
    assert outcome["verified"]["action_items"][0]["due_date"] == "next week"
    assert outcome["verified"]["unresolved_questions"] == []
