"""Run Week 5 synthetic benchmark against an already running *local* llama.cpp server.

Usage: python scripts/run_week5_evaluation.py
Results are written to Git-ignored results/week5/.
"""
import json
import tempfile
from datetime import datetime, timezone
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
    audit = []
    for case in reference:
        response = extract_meeting(case["transcript"], llm_url(), llm_model())
        predictions.append({"id": case["id"], "schema_valid": response["schema_valid"],
                            **response["verified"]})
        audit.append({"id": case["id"], "raw": response["raw"], "corrections": response["corrections"], "rejected": response["rejected"]})
        print(f"{case['id']}: {response['model']}, rejected={len(response['rejected'])}, corrected={len(response['corrections'])}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    # Always create a unique directory; never overwrite a prior research run.
    run_dir = Path(tempfile.mkdtemp(prefix=f"run_{timestamp}_", dir=OUTPUT))
    (run_dir / "predictions.json").write_text(json.dumps(predictions, indent=2), encoding="utf-8")
    (run_dir / "correction_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    metrics = evaluate(reference, predictions)
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (run_dir / "run_info.json").write_text(json.dumps({
        "model": llm_model(), "evaluated_at_utc": timestamp,
        "dataset": "data/week5_labeled_examples.json",
        "semantic_adjudication": "pending manual review"
    }, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print(f"Saved new evaluation run: {run_dir}")
    print("Semantic item accuracy still requires human adjudication.")


if __name__ == "__main__":
    main()
