"""Run Week 5 synthetic benchmark against an already running *local* llama.cpp server.

Usage: python scripts/run_week5_evaluation.py
Results are written to Git-ignored results/week5/.
"""
import json
from pathlib import Path

from meeting_to_action.configuration import llm_model, llm_url
from meeting_to_action.extraction import extract_meeting
from meeting_to_action.evaluation import evaluate

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "week5_labeled_examples.json"
OUTPUT = ROOT / "results" / "week5"


def main():
    reference = json.loads(DATASET.read_text(encoding="utf-8"))
    predictions = []
    for case in reference:
        response = extract_meeting(case["transcript"], llm_url(), llm_model())
        predictions.append({"id": case["id"], "schema_valid": response["schema_valid"],
                            **response["verified"]})
        print(f"{case['id']}: {response['model']}, rejected={len(response['rejected'])}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "predictions.json").write_text(json.dumps(predictions, indent=2), encoding="utf-8")
    metrics = evaluate(reference, predictions)
    (OUTPUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print("Semantic item accuracy still requires human adjudication.")


if __name__ == "__main__":
    main()
