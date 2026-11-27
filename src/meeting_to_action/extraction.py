"""Structured extraction using only an OpenAI-compatible local llama.cpp server."""
from __future__ import annotations

import json
from pathlib import Path

from meeting_to_action.evidence import validate_extraction
from meeting_to_action.llm_health import _json_request, normalized_local_base_url

SYSTEM_PROMPT = """Extract only confirmed meeting outcomes. Output exactly one JSON object with
four arrays: decisions, action_items, blockers, unresolved_questions.
decisions elements: {"statement": string, "evidence": exact source quotation}.
action_items elements: {"description": string, "owner": string or null,
"due_date": string or null, "evidence": exact source quotation}.
blockers elements: {"description": string, "evidence": exact source quotation}.
unresolved_questions elements: {"question": string, "evidence": exact source quotation}.
Only confirmed decisions, explicitly accepted/assigned work, real impediments, and unanswered
questions qualify. Exclude proposals, tentative requests, concerns without impediments, and
already answered questions. Never invent a person, date, decision, or commitment.
Use null for missing owners/dates, and preserve the spoken deadline rather than calculating
a calendar date. Each evidence quote must appear verbatim in the transcript, preferably
including the speaker label when present. Return no markdown and no extra keys."""

MAX_TRANSCRIPT_CHARS = 24000


def extract_meeting(transcript: str, base_url: str, model_id: str = "") -> dict:
    """Request extraction, validate JSON and evidence, return verified and rejected items."""
    if not transcript.strip():
        raise ValueError("Transcript is empty")
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        raise ValueError(
            f"Transcript has {len(transcript)} characters; limit is {MAX_TRANSCRIPT_CHARS}. "
            "Large-meeting chunking is outside Week 5; no content was silently truncated."
        )
    base = normalized_local_base_url(base_url)
    available = _json_request(base + "/models", timeout=10).get("data", [])
    ids = [entry["id"] for entry in available if isinstance(entry, dict)
           and isinstance(entry.get("id"), str)]
    requested = model_id.strip()
    selected = next((item for item in ids if item == requested or
                     (requested and Path(item).name == Path(requested).name)), None) if requested else (ids[0] if ids else None)
    if selected is None:
        raise RuntimeError("Configured model is unavailable on the local server")
    payload = {
        "model": selected,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": transcript}],
        "temperature": 0, "max_tokens": 2048, "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "none",
        "response_format": {"type": "json_object"},
    }
    response = _json_request(base + "/chat/completions", payload, timeout=180)
    try:
        raw = response["choices"][0]["message"]["content"]
        if not isinstance(raw, str):
            raise TypeError("Missing assistant content")
        parsed = json.loads(raw.strip())
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ValueError(f"Local model returned invalid JSON: {error}") from error
    verified, rejected = validate_extraction(parsed, transcript)
    return {"model": selected, "verified": verified, "rejected": rejected,
            "schema_valid": not rejected, "raw": raw}
