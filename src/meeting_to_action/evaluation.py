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


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python -m meeting_to_action.evaluation annotations.json predictions.json")
        return 2
    reference = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    predictions = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(json.dumps(evaluate(reference, predictions), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
