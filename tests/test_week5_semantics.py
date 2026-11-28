"""Regression checks for manual semantic scoring and Week 5 baseline preservation."""
import json
from pathlib import Path

import pytest

from meeting_to_action.evaluation import evaluate, evaluate_semantic
from meeting_to_action.extraction import SYSTEM_PROMPT


ROOT = Path(__file__).resolve().parents[1]


def _baseline():
    return (
        json.loads((ROOT / "data/week5_labeled_examples.json").read_text()),
        json.loads((ROOT / "data/week5_baseline_predictions.json").read_text()),
        json.loads((ROOT / "data/week5_baseline_adjudication.json").read_text()),
    )


def test_week5_baseline_preserved_and_scored_separately():
    refs, preds, review = _baseline()
    automatic = evaluate(refs, preds)
    semantic = evaluate_semantic(refs, preds, review)
    assert automatic["overall_item_text_matching"]["f1"] == 0.0
    assert automatic["evidence_validity"]["valid"] == 9
    assert automatic["schema_compliance"]["valid"] == 4
    assert semantic["overall"] == {
        "tp": 6, "fp": 3, "fn": 1, "precision": 0.6667,
        "recall": 0.8571, "f1": 0.75,
    }
    assert semantic["by_category"]["decisions"]["f1"] == 0.8
    assert semantic["by_category"]["unresolved_questions"]["f1"] == 0.5
    assert semantic["owner_accuracy_on_semantic_matches"]["rate"] == 1.0
    assert semantic["due_date_accuracy_on_semantic_matches"]["rate"] == 1.0


def test_semantic_evaluation_refuses_duplicate_and_stale_matches():
    refs, preds, review = _baseline()
    review["cases"][0]["matches"]["decisions"] = [[0, 0], [0, 0]]
    with pytest.raises(ValueError, match="repeated"):
        evaluate_semantic(refs, preds, review)
    review["cases"][0]["matches"]["decisions"] = [[99, 0]]
    with pytest.raises(ValueError, match="Stale"):
        evaluate_semantic(refs, preds, review)


def test_semantic_evaluation_requires_every_case():
    refs, preds, review = _baseline()
    review["cases"].pop()
    with pytest.raises(ValueError, match="every meeting"):
        evaluate_semantic(refs, preds, review)


def test_prompt_addresses_all_known_week5_failure_modes():
    for phrase in ("unacknowledged", "already completed", "check my schedule",
                   "relative deadline", "not a new decision"):
        assert phrase.lower() in SYSTEM_PROMPT.lower()
