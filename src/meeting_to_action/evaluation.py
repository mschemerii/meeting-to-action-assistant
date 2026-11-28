"""Offline Week 5 evaluation with explicit human annotations.

No model scores are generated without actual model predictions.
Run: python -m meeting_to_action.evaluation annotations.json predictions.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from meeting_to_action.evidence import KINDS, TEXT_KEYS, match_evidence


def _key(item: dict, kind: str) -> str:
    """Strict normalized-item baseline; semantic scoring requires human review."""
    return " ".join(item[TEXT_KEYS[kind]].lower().split())


def _scores(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(2 * precision * recall / (precision + recall), 4)
            if precision + recall else 0.0}


def evaluate(reference: list[dict], predictions: list[dict]) -> dict:
    """Compare keyed meeting predictions with human-labeled items.

    Exact item-text matches are objective. This is NOT semantic correctness.
    """
    refs = {case["id"]: case for case in reference}
    preds = {case["id"]: case for case in predictions}
    if set(refs) != set(preds):
        raise ValueError("Predictions and annotations must contain identical meeting IDs")
    counts = {kind: [0, 0, 0] for kind in KINDS}
    valid_quotes = total_quotes = valid_schemas = total_cases = 0
    owners_correct = owners_total = 0
    for meeting_id, original in refs.items():
        predicted = preds[meeting_id]
        total_cases += 1
        valid_schemas += int(bool(predicted.get("schema_valid", False)))
        for kind in KINDS:
            gold = original.get(kind, [])
            output = predicted.get(kind, [])
            gold_keys = {_key(item, kind) for item in gold}
            pred_keys = {_key(item, kind) for item in output}
            tp = len(gold_keys & pred_keys)
            counts[kind][0] += tp
            counts[kind][1] += len(pred_keys - gold_keys)
            counts[kind][2] += len(gold_keys - pred_keys)
            for item in output:
                total_quotes += 1
                valid_quotes += int(match_evidence(original["transcript"], item.get("evidence", "")) is not None)
            if kind == "action_items":
                by_key = {_key(item, kind): item for item in gold}
                for item in output:
                    key = _key(item, kind)
                    if key in by_key:
                        owners_total += 1
                        owners_correct += int(item.get("owner") == by_key[key].get("owner"))
    totals = [sum(counts[k][i] for k in KINDS) for i in range(3)]
    return {
        "item_text_matching": {kind: _scores(*values) for kind, values in counts.items()},
        "overall_item_text_matching": _scores(*totals),
        "evidence_validity": {"valid": valid_quotes, "total": total_quotes,
                              "rate": round(valid_quotes / total_quotes, 4) if total_quotes else None},
        "owner_accuracy_on_text_matched_actions": {
            "correct": owners_correct, "total": owners_total,
            "rate": round(owners_correct / owners_total, 4) if owners_total else None},
        "schema_compliance": {"valid": valid_schemas, "total": total_cases,
                              "rate": round(valid_schemas / total_cases, 4) if total_cases else None},
        "semantic_correctness": "Not measured; requires manual adjudication of predicted commitments."
    }


def evaluate_semantic(reference: list[dict], predictions: list[dict],
                      adjudication: dict) -> dict:
    """Score independently reviewed equivalence pairs, never infer semantic matches.

    Each pair is [predicted_index, reference_index] within the same meeting and
    category. Unmatched predictions are false positives and unmatched reference
    items are false negatives. Reject stale/partial or duplicate annotations.
    """
    refs = {case["id"]: case for case in reference}
    preds = {case["id"]: case for case in predictions}
    if len(refs) != len(reference) or len(preds) != len(predictions):
        raise ValueError("Duplicate meeting IDs")
    if set(refs) != set(preds):
        raise ValueError("Predictions and annotations must contain identical meeting IDs")
    judgments = adjudication.get("cases")
    if not isinstance(judgments, list) or len(judgments) != len(refs):
        raise ValueError("Semantic adjudication must cover every meeting exactly once")
    if {case.get("id") for case in judgments} != set(refs):
        raise ValueError("Semantic adjudication meeting IDs do not match dataset")
    if len({case["id"] for case in judgments}) != len(judgments):
        raise ValueError("Duplicate semantic adjudication meeting ID")

    counts = {kind: [0, 0, 0] for kind in KINDS}
    owners_total = owners_correct = due_total = due_correct = 0
    for case in judgments:
        case_id = case["id"]
        pairs_by_kind = case.get("matches")
        if not isinstance(pairs_by_kind, dict) or set(pairs_by_kind) != set(KINDS):
            raise ValueError(f"Incomplete adjudication for {case_id}")
        for kind in KINDS:
            ref_items = refs[case_id].get(kind, [])
            pred_items = preds[case_id].get(kind, [])
            pairs = pairs_by_kind[kind]
            if not isinstance(pairs, list):
                raise ValueError("Semantic matches must be lists of index pairs")
            seen_predictions, seen_references = set(), set()
            for pair in pairs:
                if (not isinstance(pair, list) or len(pair) != 2 or
                    any(type(index) is not int for index in pair)):
                    raise ValueError(f"Malformed semantic match for {case_id}/{kind}")
                prediction_index, reference_index = pair
                if (prediction_index < 0 or prediction_index >= len(pred_items) or
                    reference_index < 0 or reference_index >= len(ref_items) or
                    prediction_index in seen_predictions or
                    reference_index in seen_references):
                    raise ValueError(f"Stale or repeated semantic match for {case_id}/{kind}")
                seen_predictions.add(prediction_index)
                seen_references.add(reference_index)
                if kind == "action_items":
                    predicted = pred_items[prediction_index]
                    labeled = ref_items[reference_index]
                    owners_total += 1
                    owners_correct += int(predicted.get("owner") == labeled.get("owner"))
                    due_total += 1
                    due_correct += int(predicted.get("due_date") == labeled.get("due_date"))
            counts[kind][0] += len(pairs)
            counts[kind][1] += len(pred_items) - len(pairs)
            counts[kind][2] += len(ref_items) - len(pairs)

    totals = [sum(counts[kind][i] for kind in KINDS) for i in range(3)]
    return {
        "method": "human_adjudicated_equivalent_items",
        "by_category": {kind: _scores(*values) for kind, values in counts.items()},
        "overall": _scores(*totals),
        "owner_accuracy_on_semantic_matches": {
            "correct": owners_correct, "total": owners_total,
            "rate": round(owners_correct / owners_total, 4) if owners_total else None},
        "due_date_accuracy_on_semantic_matches": {
            "correct": due_correct, "total": due_total,
            "rate": round(due_correct / due_total, 4) if due_total else None},
    }


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print("Usage: python -m meeting_to_action.evaluation annotations.json predictions.json [adjudication.json]")
        return 2
    reference = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    predictions = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    report = evaluate(reference, predictions)
    if len(sys.argv) == 4:
        adjudication = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
        report["human_semantic_matching"] = evaluate_semantic(reference, predictions, adjudication)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
