"""Deterministic extraction schema and source-quotation verification."""
from __future__ import annotations

import re
from dataclasses import dataclass


KINDS = ("decisions", "action_items", "blockers", "unresolved_questions")
TEXT_KEYS = {"decisions": "statement", "action_items": "description",
             "blockers": "description", "unresolved_questions": "question"}


def extraction_schema():
    """JSON Schema for constrained generation; validation remains independent."""
    properties = {}
    for kind in KINDS:
        fields = {TEXT_KEYS[kind]: {"type": "string"}, "evidence": {"type": "string"}}
        if kind == "action_items":
            fields.update({key: {"anyOf": [{"type": "string"}, {"type": "null"}]}
                           for key in ("owner", "due_date")})
        properties[kind] = {"type": "array", "items": {"type": "object",
                            "properties": fields, "required": list(fields),
                            "additionalProperties": False}}
    return {"type": "object", "properties": properties, "required": list(KINDS),
            "additionalProperties": False}


def structural_errors(payload):
    """Check the complete raw object before quotation verification."""
    if not isinstance(payload, dict) or set(payload) != set(KINDS):
        return ["Extraction JSON must contain exactly: " + ", ".join(KINDS)]
    errors = []
    for kind in KINDS:
        items = payload[kind]
        if not isinstance(items, list):
            errors.append(f"{kind} must be an array")
            continue
        expected = {TEXT_KEYS[kind], "evidence"}
        if kind == "action_items":
            expected |= {"owner", "due_date"}
        for index, item in enumerate(items):
            label = f"{kind}[{index}]"
            if not isinstance(item, dict) or set(item) != expected:
                errors.append(f"{label}: invalid fields")
                continue
            for key in expected:
                value = item[key]
                if key in ("owner", "due_date") and value is None:
                    continue
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{label}: {key} must be a nonempty string" +
                                  (" or null" if key in ("owner", "due_date") else ""))
    return errors


@dataclass(frozen=True)
class EvidenceMatch:
    quotation: str
    start_char: int
    end_char: int


def match_evidence(transcript: str, quotation: str) -> EvidenceMatch | None:
    """Locate quoted words with flexible whitespace, retaining source offsets."""
    if not isinstance(quotation, str) or not quotation.strip():
        return None
    # Only one-to-one typographic equivalents: original offsets remain exact.
    punctuation = str.maketrans({"’": "\u0027", "‘": "\u0027", "“": '"', "”": '"', "‐": "-", "‑": "-"})
    normalized = transcript.translate(punctuation)
    candidates = [quotation.strip()]
    # Allow the model to add an unneeded speaker prefix, but never change words.
    without_label = re.sub(r"^[\w .'-]{1,60}:\s*", "", quotation.strip())
    # Never strip a real speaker identity or timestamp to make a false attribution match.
    if without_label != candidates[0] and quotation.strip().lower().startswith("speaker:"):
        candidates.append(without_label)
    for candidate in candidates:
        tokens = re.findall(r"\S+", candidate.translate(punctuation))
        if not tokens:
            continue
        pattern = r"\s+".join(re.escape(token) for token in tokens)
        result = re.search(pattern, normalized)
        if result:
            return EvidenceMatch(transcript[result.start():result.end()],
                                 result.start(), result.end())
    return None


def validate_extraction(payload: object, transcript: str) -> tuple[dict, list[str]]:
    """Validate shape/types and evidence; do not claim semantic correctness."""
    if not isinstance(payload, dict) or set(payload) != set(KINDS):
        raise ValueError(f"Extraction JSON must contain exactly: {', '.join(KINDS)}")
    verified = {kind: [] for kind in KINDS}
    errors: list[str] = []
    for kind in KINDS:
        items = payload[kind]
        if not isinstance(items, list):
            raise ValueError(f"{kind} must be an array")
        expected = {TEXT_KEYS[kind], "evidence"}
        if kind == "action_items":
            expected |= {"owner", "due_date"}
        for index, item in enumerate(items):
            label = f"{kind}[{index}]"
            if not isinstance(item, dict) or set(item) != expected:
                errors.append(f"{label}: invalid fields")
                continue
            statement = item[TEXT_KEYS[kind]]
            if not isinstance(statement, str) or not statement.strip():
                errors.append(f"{label}: missing statement")
                continue
            if kind == "action_items" and any(
                value is not None and (not isinstance(value, str) or not value.strip())
                for value in (item["owner"], item["due_date"])
            ):
                errors.append(f"{label}: owner and due_date must be nonempty strings or null")
                continue
            match = match_evidence(transcript, item["evidence"])
            if not match:
                errors.append(f"{label}: quotation absent from transcript")
                continue
            verified[kind].append({**item, "evidence": match.quotation,
                                    "start_char": match.start_char, "end_char": match.end_char})
    return verified, errors
