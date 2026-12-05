from types import SimpleNamespace

import pytest

from meeting_to_action.storage import (
    initialize_database, import_meeting, save_extraction, list_action_items,
    change_action_status, action_history,
)


@pytest.fixture
def meeting(tmp_path):
    path = tmp_path / "week7.sqlite3"
    initialize_database(path)
    quote = "I will send the report."
    transcript = SimpleNamespace(transcript_text=quote, source_filename="synthetic.txt",
                                 source_type="txt")
    meeting_id, _ = import_meeting(path, transcript)
    item = dict(description="Send the report", owner="Alex", due_date=None,
                evidence=quote, start_char=0, end_char=len(quote))
    result = dict(model="test", rejected=[], verified=dict(decisions=[],
                  action_items=[item], blockers=[], unresolved_questions=[]))
    save_extraction(path, meeting_id, result)
    return path, meeting_id, result


def test_complete_reopen_and_history(meeting):
    path, _, _ = meeting
    action_id = list_action_items(path)[0]["id"]
    assert change_action_status(path, action_id, "completed", "sent")
    assert list_action_items(path)[0]["completed_at"]
    assert not change_action_status(path, action_id, "completed")
    assert change_action_status(path, action_id, "open", "revision needed")
    assert list_action_items(path)[0]["completed_at"] is None
    events = action_history(path, action_id)
    assert [e["new_status"] for e in events] == ["completed", "open"]
    assert events[0]["note"] == "sent"


def test_exact_reprocessing_preserves_history(meeting):
    path, meeting_id, result = meeting
    action_id = list_action_items(path)[0]["id"]
    change_action_status(path, action_id, "completed")
    save_extraction(path, meeting_id, result)
    action = list_action_items(path)[0]
    assert action["id"] == action_id
    assert action["status"] == "completed"
    assert len(action_history(path, action_id)) == 1


def test_changed_commitment_refuses_destructive_replacement(meeting):
    path, meeting_id, result = meeting
    action_id = list_action_items(path)[0]["id"]
    change_action_status(path, action_id, "completed")
    result["verified"]["action_items"][0]["owner"] = "Jordan"
    with pytest.raises(ValueError, match="tracked commitment"):
        save_extraction(path, meeting_id, result)
    action = list_action_items(path)[0]
    assert action["owner"] == "Alex"
    assert action["status"] == "completed"
    assert action_history(path, action_id)
