"""Offline regression and negative-control tests for Week 5 corrections."""
import pytest
from meeting_to_action.evidence import validate_extraction
from meeting_to_action.semantic_checks import refine_verified


def run(text, actions, questions=()):
    verified, rejected = validate_extraction({
        "decisions": [], "action_items": actions, "blockers": [],
        "unresolved_questions": list(questions)}, text)
    assert not rejected
    return refine_verified(verified, text)


def action(evidence, owner="Chris", due_date=None):
    return {"description": "Run review", "owner": owner, "due_date": due_date, "evidence": evidence}


def test_terminal_unaccepted_group_request():
    quote = "Omar: Please look into it, team."
    result, audit = run("Nina: We haven't assigned anyone yet.\n" + quote, [action(quote, "team")])
    assert result["action_items"] == []
    assert audit[0]["rule"] == "unaccepted_terminal_group_request"


def test_group_commitment_kept_without_named_owner():
    quote = "Omar: We will run the review tomorrow."
    result, audit = run(quote, [action(quote, "team")])
    assert result["action_items"][0]["owner"] is None
    assert result["action_items"][0]["due_date"] == "tomorrow"


def test_later_acceptance_not_removed():
    quote = "Omar: Please run the review, team."
    result, _ = run(quote + "\nChris: I will take it.", [action(quote, "team")])
    assert len(result["action_items"]) == 1


def test_relative_deadline_and_invented_question():
    quote = "Chris: I will run the review next week, but there is no specific date yet."
    result, audit = run(quote, [action(quote)], [{"question": "When will the review be completed?", "evidence": quote}])
    assert result["action_items"][0]["due_date"] == "next week"
    assert result["unresolved_questions"] == []
    assert len(audit) == 2


def test_real_question_retained():
    quote = "Chris: I will run the review next week, but there is no specific date yet."
    question = "Pat: What exact date will the review take place?"
    result, _ = run(quote + "\n" + question, [action(quote)], [{"question": "What exact date?", "evidence": question}])
    assert len(result["unresolved_questions"]) == 1


@pytest.mark.parametrize("quote", [
    "Chris: I will run the review tomorrow or Friday.",
    "Chris: I will not run the review next week.",
    "Chris: I will run the review, but the demo is next week.",
])
def test_ambiguous_or_unrelated_date_not_inferred(quote):
    result, _ = run(quote, [action(quote)])
    assert result["action_items"][0]["due_date"] is None


def test_existing_deadline_not_overwritten():
    quote = "Chris: I will run the review next week."
    result, _ = run(quote, [action(quote, due_date="next week")])
    assert result["action_items"][0]["due_date"] == "next week"


def test_full_meeting_unrelated_answered_timing_question():
    quote = "Chris: I will run the review next week, but there is no specific date yet."
    text = ("Pat: Can we confirm the budget?\nLee: Yes, finance approved $5,000 this morning.\n"
            "Pat: When will the draft be ready?\nLee: It has already been completed and shared.\n" + quote)
    result, audit = run(text, [action(quote)], [{"question": "When will the review be completed?", "evidence": quote}])
    assert result["action_items"][0]["due_date"] == "next week"
    assert result["unresolved_questions"] == []
    assert len(audit) == 2


def test_prior_same_topic_question_preserved():
    quote = "Chris: I will run the review next week, but there is no specific date yet."
    text = "Pat: When will the review be completed?\n" + quote
    result, _ = run(text, [action(quote)], [{"question": "When will the review be completed?", "evidence": quote}])
    assert len(result["unresolved_questions"]) == 1


def test_prior_unanswered_other_topic_keeps_ambiguous_candidate():
    quote = "Chris: I will run the review next week, but there is no specific date yet."
    text = "Pat: When will the draft be ready?\nLee: I do not know.\n" + quote
    result, _ = run(text, [action(quote)], [{"question": "When will the review be completed?", "evidence": quote}])
    assert len(result["unresolved_questions"]) == 1
