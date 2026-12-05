"""Score explicitly reviewed Week 6 answers; never infer semantic correctness."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("answer_correct", "citations_relevant", "evidence_grounded")


def score(dataset, predictions, judgments):
    """All questions and retrieval modes must be covered; failures count against accuracy."""
    questions = {q["id"]: q for q in dataset["questions"]}
    if len(questions) != len(dataset["questions"]):
        raise ValueError("Duplicate dataset question")
    pred = {(p["mode"], p["id"]): p for p in predictions}
    if len(pred) != len(predictions):
        raise ValueError("Duplicate prediction")
    modes = sorted({m for m, _ in pred})
    if not modes or set(pred) != {(m, q) for m in modes for q in questions}:
        raise ValueError("Predictions must cover every question in each mode")
    if any("answer" not in p and "error" not in p for p in predictions):
        raise ValueError("Retrieval-only runs cannot be semantically adjudicated")
    reviewed = {(j["mode"], j["id"]): j for j in judgments}
    if len(reviewed) != len(judgments) or set(reviewed) != set(pred):
        raise ValueError("Judgments must cover each prediction exactly once")
    report = {}
    for mode in modes:
        counts = {k: [0, 0] for k in (*FIELDS, "abstention_correct")}
        errors = 0
        for qid, q in questions.items():
            p, j = pred[mode, qid], reviewed[mode, qid]
            failed = "error" in p
            errors += int(failed)
            if any(type(j.get(k)) is not bool for k in FIELDS):
                raise ValueError("Every judgment field must be a boolean")
            counts["answer_correct"][1] += 1
            counts["answer_correct"][0] += int(not failed and j["answer_correct"])
            # Citation relevance and grounding are question-level among non-abstained
            # responses. Failed responses count as incorrect; valid abstentions do not.
            if failed or not p.get("abstained", False):
                for key in FIELDS[1:]:
                    counts[key][1] += 1
                    counts[key][0] += int(not failed and bool(p.get("excerpts")) and j[key])
            # Explicitly unanswerable questions require abstention. Answerable
            # questions require an answer, except ambiguous questions whose
            # reference allows a supported no-answer response (reviewer decides).
            counts["abstention_correct"][1] += 1
            if failed:
                continue
            if q["type"] == "unanswerable":
                correct = p.get("abstained") is True
            elif q["type"] == "ambiguous" and p.get("abstained"):
                correct = j["answer_correct"]
            else:
                correct = p.get("abstained") is False
            counts["abstention_correct"][0] += int(correct)
        report[mode] = {"questions": len(questions), "errors": errors, **{
            key: {"correct": n, "total": d, "rate": n / d if d else None}
            for key, (n, d) in counts.items()}}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("--template", action="store_true", help="Create blank review file, never overwrite it")
    args = parser.parse_args()
    run = args.run_directory
    predictions = json.loads((run / "predictions.json").read_text())
    dataset = json.loads((ROOT / "data/week6_rag_examples.json").read_text())
    path = run / "semantic_adjudication.json"
    if args.template:
        with path.open("x") as f:
            json.dump([{"mode": p["mode"], "id": p["id"], "question": p["question"],
                        "expected": p["expected"], "answer": p.get("answer"),
                        "error": p.get("error"), "excerpts": p.get("excerpts", []),
                        **{key: None for key in FIELDS}, "notes": ""}
                       for p in predictions], f, indent=2)
        print("Review every item and replace null values with true or false:", path)
        return
    report = score(dataset, predictions, json.loads(path.read_text()))
    with (run / "semantic_metrics.json").open("x") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
