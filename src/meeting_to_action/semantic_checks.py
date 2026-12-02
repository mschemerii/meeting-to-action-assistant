"""Conservative, auditable post-extraction checks; not a semantic oracle."""
from __future__ import annotations

import re

GENERIC = {"team", "the team", "everyone", "all", "all of us", "staff", "the group"}
REQUEST = re.compile(r"^(?:please\b|(?:could|would|can)\s+you\b)", re.I)
ACCEPTANCE = re.compile(r"\b(?:i|we)\s*(?:will\b|['’]ll\b|can take\b|accept\b|agree\b)|\b(?:yes|sure|agreed|absolutely|will do|on it)\b", re.I)
COMMITMENT = re.compile(r"\b(?:i|we)\s*(?:will\b|['’]ll\b)", re.I)
RELATIVE = re.compile(r"\b(?:next\s+(?:week|month|quarter|year|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)|this\s+(?:week|month|quarter|year|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)|tomorrow|today|(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)|in\s+\d+\s+(?:business\s+)?(?:days?|weeks?|months?))\b", re.I)
TIMING = re.compile(r"^\s*(?:when\b|what\s+(?:is\s+the\s+)?(?:exact\s+)?(?:date|day|time)\b|which\s+(?:date|day)\b)", re.I)
NO_EXACT = re.compile(r"\b(?:no\s+(?:specific|exact|set|fixed)\s+(?:date|day|time)|(?:date|day|time)\s+(?:has\s+)?not\s+(?:been\s+)?(?:set|specified|confirmed))\b", re.I)
NEGATIVE = re.compile(r"\b(?:not|never|cannot|can't|won't)\b", re.I)


def _body(quote):
    return re.sub(r"^[\w .'-]{1,60}:\s*", "", quote, count=1).strip()


def _deadline(item):
    # Only recover a unique literal time phrase in an affirmative commitment.
    body = _body(item["evidence"])
    if not COMMITMENT.search(body) or "?" in body:
        return None
    # Avoid recovering a date from a later clause about unrelated work.
    clause = re.split(r"[,;.!?\n]|\b(?:but|however|and)\b", body, maxsplit=1, flags=re.I)[0]
    if NEGATIVE.search(clause) or not COMMITMENT.search(clause):
        return None
    matches = list(RELATIVE.finditer(clause))
    return matches[0].group() if len(matches) == 1 else None


def _has_other_timing_request(transcript, question):
    """Keep explicit timing requests unless clearly about completed, unrelated work."""
    stop = {"when", "what", "which", "will", "would", "the", "a", "an", "be",
            "is", "was", "it", "we", "you", "i", "date", "day", "time", "exact",
            "specific", "completed", "complete", "ready", "done", "finished"}
    def topics(text):
        return set(re.findall(r"\b[a-z]+\b", text.casefold())) - stop
    target = topics(question)
    lines = transcript.splitlines()
    for index, line in enumerate(lines):
        body = _body(line)
        if not re.search(r"\b(?:exact|specific|date|day|time|when)\b[^?\n]*\?", body, re.I):
            continue
        subject = topics(body)
        following = _body(lines[index + 1]) if index + 1 < len(lines) else ""
        # A directly following report of completed work resolves this earlier
        # question only if its topic is distinct from the candidate question.
        completed = re.search(r"\balready\s+(?:been\s+)?(?:completed|finished|done|shared)\b", following, re.I)
        if completed and subject and target and subject.isdisjoint(target):
            continue
        return True
    return False


def refine_verified(verified, transcript):
    """Return corrected copies and an audit trail; never add new extracted items.

    Ambiguous or potentially accepted requests are retained for human review.
    A correction is distinct from invalid JSON or absent evidence.
    """
    result = {kind: [dict(item) for item in items] for kind, items in verified.items()}
    audit = []
    actions = []
    for item in result["action_items"]:
        owner = (item.get("owner") or "").strip().casefold()
        body = _body(item["evidence"])
        # End-of-meeting request with no response or other commitment in its
        # own quotation. Earlier or later acceptance must not be discarded.
        tail = transcript[item["end_char"]:].strip()
        if (owner in GENERIC and REQUEST.search(body)
                and not ACCEPTANCE.search(body) and not tail):
            audit.append({"rule": "unaccepted_terminal_group_request", "before": dict(item), "after": None})
            continue
        if owner in GENERIC:
            before = dict(item)
            item["owner"] = None
            audit.append({"rule": "generic_owner_not_named", "before": before, "after": dict(item)})
        if item.get("due_date") is None:
            deadline = _deadline(item)
            if deadline:
                before = dict(item)
                item["due_date"] = deadline
                audit.append({"rule": "recover_literal_relative_deadline", "before": before, "after": dict(item)})
        actions.append(item)
    result["action_items"] = actions

    questions = []
    for item in result["unresolved_questions"]:
        body = _body(item["evidence"])
        # Suppress only a manufactured timing question based on the very same
        # affirmative commitment, with an explicit relative deadline and no
        # exact date. Keep actual questions or requests for exact scheduling.
        same_action = any(
            a["start_char"] == item["start_char"] and a["end_char"] == item["end_char"]
            and _deadline(a) is not None and a.get("due_date") == _deadline(a)
            for a in actions
        )
        if (same_action and TIMING.search(item["question"]) and NO_EXACT.search(body)
                and "?" not in body
                and not re.search(r"\b(?:need|must|should|please|confirm|decide|determine|clarify|find out)\b", body, re.I)
                and not _has_other_timing_request(transcript, item["question"])):
            audit.append({"rule": "unsupported_exact_timing_question", "before": dict(item), "after": None})
            continue
        questions.append(item)
    result["unresolved_questions"] = questions
    return result, audit
