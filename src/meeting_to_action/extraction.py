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

Evaluate each candidate statement independently, then use later dialogue to determine\nwhether that particular statement was confirmed, completed, or left open. One\ncompleted item does not cancel a separate approval or future commitment in the\nsame meeting. Do not return all-empty arrays when a clearly supported approval\nor accepted future action is present.\n\nApply these rules to the WHOLE conversation, not to an isolated sentence:
1. Decisions require an explicit approval, adoption, or final choice. A suggestion,
   question, proposal, or report of work already completed is not a new decision.\n   An explicit report that finance approved a budget DOES confirm that approval\n   as a decision, even if the approval happened earlier that day.
2. Action items require an explicit acceptance, commitment ("I will ..."), or
   unambiguous assignment accepted by the assignee. An unanswered request like
   "Could Maya ...?" or an unacknowledged "Please look into it, team" is NOT an
   assigned action. Generic groups such as "team" are NOT named owners. If a
   genuine commitment has no identified owner, set owner to null.
3. Record an action only when work remains to be done. "Already completed and
   shared" describes completed work; do not invent an upcoming action or decision.\n   In contrast, "I will run the review next week" IS a future commitment;\n   retain it with that relative deadline, despite no exact day being specified.
4. Blockers are actual impediments to starting/finishing work. A general risk,
   concern, or hypothetical obstacle alone is not a blocker.
5. Unresolved questions must remain unanswered or uncommitted at meeting end.
   A request awaiting a response (e.g. "I'll need to check my schedule") leaves
   the question open. A question answered later in the transcript is resolved.
   Do not invent a question about an exact calendar day merely because a
   committed action has a relative deadline like "next week".
6. Owners and dates must be grounded in the transcript. Preserve an explicitly
   stated relative deadline ("Friday", "next week") verbatim; never calculate an
   exact date or invent a person, approval, or agreement.
7. Evidence for EVERY item must be a short literal quote from the transcript,
   ideally including the speaker prefix. If no quote supports the claim, omit
   the item. An evidence quote existing in the transcript is not enough unless
   it actually supports the claimed category.

Before returning, check independently for (a) explicit approvals and\n(b) first-person future commitments. Keep each supported item even when a\nnearby sentence refers to already-completed work. Use empty arrays only for\ncategories with no qualifying items. No markdown or extra keys."""

MAX_TRANSCRIPT_CHARS = 24000


def _parse_model_json(raw: str) -> dict:
    """Allow a single JSON code fence; never extract JSON from arbitrary prose."""
    text = raw.strip()
    lines = text.splitlines()
    if (len(lines) >= 3 and lines[0].strip().lower() in {"```json", "```"}
            and lines[-1].strip() == "```"):
        text = "\n".join(lines[1:-1]).strip()

    # Some small models emit non-breaking spaces for JSON indentation.
    # Convert these only outside strings, preserving quoted evidence verbatim.
    normalized = []
    in_string = escaped = False
    for char in text:
        if in_string:
            normalized.append(char)
            if escaped:
                escaped = False
            elif char == chr(92):
                escaped = True
            elif char == '"':
                in_string = False
        else:
            if char == '"':
                in_string = True
            normalized.append(" " if char == chr(160) else char)
    return json.loads("".join(normalized))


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
        choice = response["choices"][0]
        message = choice["message"]
        raw = message.get("content")
        finish_reason = choice.get("finish_reason", "unknown")
        if not isinstance(raw, str) or not raw.strip():
            # Some llama.cpp versions return no final content when the generation
            # exhausts tokens, while reasoning tokens may still be present.
            usage = response.get("usage", {})
            used = usage.get("completion_tokens", "unknown") if isinstance(usage, dict) else "unknown"
            raise ValueError(
                "Local model returned empty assistant content "
                f"(finish_reason={finish_reason}, completion_tokens={used}). "
                "Check llama.cpp logs and whether the model produced reasoning "
                "instead of a final JSON answer."
            )
        parsed = _parse_model_json(raw)
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError(f"Local model returned an unexpected completion structure: {error}") from error
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Local model returned invalid JSON (finish_reason={finish_reason}, "
            f"characters={len(raw)}): {error}"
        ) from error
    verified, rejected = validate_extraction(parsed, transcript)
    return {"model": selected, "verified": verified, "rejected": rejected,
            "schema_valid": not rejected, "raw": raw}
