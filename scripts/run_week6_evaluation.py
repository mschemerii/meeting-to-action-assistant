"""Run a separate synthetic RAG benchmark; never touch the application database."""
import argparse
import json
from pathlib import Path
from datetime import datetime, timezone
import tempfile
from types import SimpleNamespace
from statistics import mean

from meeting_to_action.configuration import llm_model, llm_url
from meeting_to_action.storage import initialize_database, import_meeting, get_meeting
from meeting_to_action.history import answer_history, retrieve, NO_ANSWER

ROOT = Path(__file__).resolve().parents[1]


def retrieval_metrics(sources, relevant, ids, k):
    # Passage relevance: any labeled span contained in the chunk.
    matches = [{i for i, (mid, quote) in enumerate(relevant)
                if s["meeting_id"] == ids[mid] and quote in s["content"]}
               for s in sources[:k]]
    covered = set().union(*matches) if matches else set()
    return {"precision_at_k": sum(bool(m) for m in matches) / k if relevant else None,
            "recall_at_k": len(covered) / len(relevant) if relevant else None,
            "reciprocal_rank": next((1 / (i + 1) for i, m in enumerate(matches) if m), 0.0) if relevant else None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedding-url", default="")
    parser.add_argument("--embedding-model", default="")
    parser.add_argument("--chat-url", default=llm_url())
    parser.add_argument("--chat-model", default=llm_model())
    parser.add_argument("--k", type=int, default=5, choices=range(1, 11))
    parser.add_argument("--retrieval-only", action="store_true")
    args = parser.parse_args()
    dataset = json.loads((ROOT / "data/week6_rag_examples.json").read_text())
    output = ROOT / "results/week6"
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run = Path(tempfile.mkdtemp(prefix="run_" + stamp + "_", dir=output))
    records = []
    modes = [("lexical", "", "")]
    if args.embedding_url:
        modes.append(("dense", args.embedding_url, args.embedding_model))
    from time import perf_counter
    with tempfile.TemporaryDirectory() as temp:
        db = initialize_database(Path(temp) / "benchmark.sqlite")
        ids = {}
        for meeting in dataset["meetings"]:
            ids[meeting["id"]], _ = import_meeting(db, SimpleNamespace(
                source_filename=meeting["title"], source_type="txt", transcript_text=meeting["text"]))
        for mode, endpoint, model in modes:
            for q in dataset["questions"]:
                record = {"id": q["id"], "type": q["type"], "mode": mode,
                          "question": q["question"], "expected": q["expected"]}
                try:
                    if args.retrieval_only:
                        t = perf_counter()
                        _, sources = retrieve(db, q["question"], embedding_url=endpoint, embedding_model=model, limit=args.k)
                        result = {"sources": sources, "retrieval_seconds": perf_counter() - t}
                    else:
                        result = answer_history(db, q["question"], args.chat_url, args.chat_model,
                                                embedding_url=endpoint, embedding_model=model, limit=args.k)
                        result["abstained"] = result["answer"] == NO_ANSWER
                        result["citation_checks"] = [
                            get_meeting(db, x["meeting_id"])["transcript_text"][x["start_char"]:x["end_char"]] == x["quote"]
                            for x in result["excerpts"]]
                    record.update(result)
                    record.update(retrieval_metrics(result["sources"], q["relevant"], ids, args.k))
                except Exception as exc:
                    record["error"] = str(exc)
                records.append(record)
                print(mode, q["id"], "ERROR" if "error" in record else "OK", flush=True)
    report = {}
    for mode, _, _ in modes:
        rows = [r for r in records if r["mode"] == mode]
        summary = {"questions": len(rows), "errors": sum("error" in r for r in rows)}
        for key in ("precision_at_k","recall_at_k","reciprocal_rank","retrieval_seconds","inference_seconds"):
            values = [r[key] for r in rows if r.get(key) is not None]
            summary[key] = mean(values) if values else None
            summary[key + "_n"] = len(values)
        checks = [v for r in rows for v in r.get("citation_checks", [])]
        summary["literal_citation_validity"] = sum(checks) / len(checks) if checks else None
        summary["citations_checked"] = len(checks)
        summary["answer_correctness_and_abstention_accuracy"] = "Pending student semantic adjudication"
        report[mode] = summary
    (run / "predictions.json").write_text(json.dumps(records, indent=2))
    (run / "metrics.json").write_text(json.dumps(report, indent=2))
    (run / "run_info.json").write_text(json.dumps({"arguments":vars(args), "dataset":"data/week6_rag_examples.json","meeting_ids":ids}, indent=2))
    print(json.dumps(report, indent=2))
    print("Saved:", run)


if __name__ == "__main__":
    main()
