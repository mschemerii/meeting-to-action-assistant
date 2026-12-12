"""Week 8 benchmark: validate, freeze, predict and score without label leakage."""
import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from statistics import mean

from meeting_to_action.configuration import llm_url, llm_model, binary_path, model_path
from meeting_to_action.evaluation_runtime import evaluation_runtime
from meeting_to_action.terminal_progress import TerminalProgress
from meeting_to_action.evidence import KINDS, TEXT_KEYS
from meeting_to_action.evaluation import evaluate, evaluate_semantic
from meeting_to_action.extraction import extract_meeting
from meeting_to_action.history import answer_history, NO_ANSWER
from meeting_to_action.storage import initialize_database, import_meeting, get_meeting

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")

def validate(root):
    manifest = read(root / "manifest.json")
    meetings = manifest["meetings"]
    if len(meetings) != 24 or len({m["id"] for m in meetings}) != 24:
        raise ValueError("Expected 24 unique meetings")
    if sum(m["split"] == "development" for m in meetings) != 6 or sum(m["split"] == "heldout_draft" for m in meetings) != 18:
        raise ValueError("Unexpected split")
    hashes = {"manifest.json": digest(root / "manifest.json")}
    for m in meetings:
        transcript = root / m["transcript"]
        annotation = root / m["annotation"]
        source = transcript.read_text(encoding="utf-8")
        ann = read(annotation)
        if ann["id"] != m["id"] or ann["split"] != m["split"]:
            raise ValueError("Annotation identity mismatch")
        for kind in (*KINDS, "task_events"):
            for item in ann[kind]:
                a,b = item["start_char"], item["end_char"]
                if not 0 <= a < b <= len(source) or source[a:b] != item["evidence"]:
                    raise ValueError(f"Invalid evidence: {m['id']}/{kind}")
        for path in (transcript, annotation):
            hashes[str(path.relative_to(root))] = digest(path)
    for name in manifest["supporting_files"]:
        hashes[name] = digest(root / name)
    return manifest, hashes

def checked(root, split):
    manifest, hashes = validate(root)
    if split == "heldout_draft":
        frozen = read(root / "frozen_review.json")
        if hashes != frozen["hashes"] or not frozen["reviewer"].strip() or not frozen["notes"].strip():
            raise ValueError("Dataset changed or review incomplete")
    return manifest, hashes

def predict(args):
    manifest, hashes = checked(args.dataset, args.split)
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "run_info.json", {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        "platform": platform.platform(), "python": platform.python_version(),
        "split": args.split, "model": args.model, "endpoint": args.url,
        "embedding_url": args.embedding_url, "embedding_model": args.embedding_model,
        "hashes": hashes, "runtime": args.runtime})
    predictions, references, details = [], [], []
    selected = [m for m in manifest["meetings"] if m["split"] == args.split]
    progress = TerminalProgress("Meetings", len(selected), enabled=not args.no_progress)
    for index, m in enumerate(selected):
        progress.update(index, m["id"])
        transcript = (args.dataset / m["transcript"]).read_text(encoding="utf-8")
        started = perf_counter()
        try:
            result = extract_meeting(transcript, args.url, args.model,
                progress=lambda stage, done, total: progress.update(index, m["id"], stage=(stage, done, total)))
            pred = {"id":m["id"], **result["verified"], "schema_valid":result["schema_valid"]}
            detail = {"id":m["id"], "result":result}
        except Exception as exc:
            pred = {"id":m["id"], **{k:[] for k in KINDS}, "schema_valid":False}
            detail = {"id":m["id"], "error":str(exc),
                      "validation_attempts":getattr(exc,"validation_attempts",[]),
                      "validation_segments":getattr(exc,"validation_segments",[])}
        detail.update(seconds=perf_counter()-started, characters=len(transcript))
        predictions.append(pred)
        details.append(detail)
        # Labels are read only after prediction; never included in prompts.
        references.append({**read(args.dataset / m["annotation"]), "transcript":transcript})
        write(args.output / (m["id"] + ".json"), detail)
        progress.clear()
        print(m["id"], round(detail["seconds"],2), "ERROR" if "error" in detail else "OK", flush=True)
        progress.update(index+1, m["id"] + " finished")
    progress.close()
    write(args.output / "predictions.json", predictions)
    write(args.output / "references.json", references)
    report = evaluate(references,predictions)
    report["failed_meetings"] = sum("error" in d for d in details)
    from meeting_to_action.validation_metrics import validation_metrics
    report.update(validation_metrics(details))
    report["latency"] = {label:{"n":len(values),"mean_seconds":mean(values) if values else None}
        for label,values in (("short",[d["seconds"] for d in details if d["characters"]<=24000]),
                             ("long",[d["seconds"] for d in details if d["characters"]>24000]))}
    write(args.output / "extraction_metrics.json",report)
    write(args.output / "semantic_review_template.json",{"cases":[{"id":p["id"],"matches":{k:None for k in KINDS}} for p in predictions]})
    print(json.dumps(report,indent=2))

def rag(args):
    manifest, hashes = checked(args.dataset, args.split)
    # Longitudinal retrieval uses the full frozen corpus, including earlier context.
    args.output.mkdir(parents=True,exist_ok=False)
    write(args.output/"run_info.json",{"hashes":hashes,"scope":"full longitudinal corpus","split_gate":args.split,
        "model":args.model,"url":args.url,"embedding_url":args.embedding_url,"embedding_model":args.embedding_model,
        "git_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(), "runtime":args.runtime})
    questions = read(args.dataset/"historical_questions.json")
    rows=[]
    with tempfile.TemporaryDirectory() as directory:
        db=initialize_database(Path(directory)/"benchmark.sqlite")
        ids={}
        for m in manifest["meetings"]:
            ids[m["id"]],_=import_meeting(db,SimpleNamespace(source_filename=m["id"]+".txt",source_type="txt",
                transcript_text=(args.dataset/m["transcript"]).read_text(encoding="utf-8")))
        modes=[("lexical","")]
        if args.embedding_url:
            modes.append(("dense",args.embedding_url))
        progress = TerminalProgress("RAG questions", len(modes)*len(questions), enabled=not args.no_progress)
        for mode,endpoint in modes:
            for q in questions:
                progress.update(len(rows), f"{mode} {q['id']}")
                row={"id":q["id"],"mode":mode,"requested_mode":mode,"question":q["question"]}
                try:
                    result=answer_history(db,q["question"],args.url,args.model,embedding_url=endpoint,
                        embedding_model=args.embedding_model,limit=args.k)
                    row.update(result)
                    expected_mode="local embeddings" if mode=="dense" else "lexical cosine"
                    if result.get("mode")!=expected_mode:
                        raise ValueError("Retrieval backend differs from requested experiment")
                    relevant=q["relevant"]
                    row["recall_at_k"]=sum(any(s["meeting_id"]==ids[mid] and quote in s["content"] for s in result["sources"]) for mid,quote in relevant)/len(relevant) if relevant else None
                    row["citation_checks"]=[get_meeting(db,e["meeting_id"])["transcript_text"][e["start_char"]:e["end_char"]]==e["quote"] for e in result["excerpts"]]
                    row["abstained"]=result["answer"]==NO_ANSWER
                except Exception as exc:
                    row["error"]=str(exc)
                row["expected"]=q["expected"]
                rows.append(row)
                write(args.output/f"{mode}_{q['id']}.json",row)
                progress.clear()
                print(mode,q["id"],"ERROR" if "error" in row else "OK",flush=True)
                progress.update(len(rows), f"{mode} {q['id']} finished")
        progress.close()
    write(args.output/"predictions.json",rows)
    summary=summarize_rag(rows,[mode for mode,_ in modes])
    write(args.output/"metrics.json",summary)
    print(json.dumps(summary,indent=2))


def summarize_rag(rows, modes):
    """Preserve requested experiment identity separately from backend mode."""
    aliases={"lexical":"lexical","lexical cosine":"lexical",
             "dense":"dense","local embeddings":"dense"}
    grouped={mode:[] for mode in modes}
    seen=set()
    for row in rows:
        mode=row.get("requested_mode") or aliases.get(row.get("mode"))
        if mode not in grouped:
            raise ValueError(f"Unexpected retrieval mode: {mode}")
        key=(mode,row["id"])
        if key in seen:
            raise ValueError(f"Duplicate RAG result: {key}")
        seen.add(key)
        grouped[mode].append(row)
    summary={}
    for mode,selected in grouped.items():
        if not selected:
            raise ValueError(f"No question results for {mode}")
        checks=[v for r in selected for v in r.get("citation_checks",[])]
        summary[mode]={"questions":len(selected),"errors":sum("error" in r for r in selected),
            "backend_modes":sorted({r["mode"] for r in selected if "error" not in r}),
            "citations_valid":sum(checks),"citations_total":len(checks),
            "abstentions":sum(r.get("abstained",False) for r in selected),
            "answer_correctness":"Pending manual adjudication"}
        for key in ("recall_at_k","retrieval_seconds","inference_seconds"):
            values=[r[key] for r in selected if "error" not in r and r.get(key) is not None]
            summary[mode][key]={"n":len(values),"mean":mean(values) if values else None}
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("validate","freeze","extract","rag"):
        p=sub.add_parser(name)
        p.add_argument("dataset",type=Path)
        if name=="freeze":
            p.add_argument("--reviewer",required=True)
            p.add_argument("--notes",required=True)
        if name in ("extract","rag"):
            p.add_argument("output",type=Path)
            p.add_argument("--split",choices=("development","heldout_draft"),required=True)
            p.add_argument("--url",default=llm_url())
            p.add_argument("--model",default=llm_model())
            p.add_argument("--embedding-url",default="")
            p.add_argument("--embedding-model",default="")
            p.add_argument("--dense",action="store_true",help="Compare lexical and managed local dense retrieval")
            p.add_argument("--embedding-file",type=Path,default=Path("models/bge-small-en-v1.5-q8_0.gguf"))
            p.add_argument("--external-embedding-server",action="store_true")
            p.add_argument("--k",type=int,choices=range(1,11),default=5)
            p.add_argument("--no-progress",action="store_true",help="Disable progress bars; retain per-meeting results")
            p.add_argument("--external-server",action="store_true",help="Use a running local server without taking ownership")
            p.add_argument("--binary",default=None,help="Override configured llama-server executable")
            p.add_argument("--model-file",default=None,help="Override configured GGUF path")
            p.add_argument("--startup-timeout",type=int,default=90,help="Managed startup timeout in seconds")
    p=sub.add_parser("summarize-rag",help="Rebuild metrics from an existing run without inference")
    p.add_argument("output",type=Path)
    p=sub.add_parser("score")
    p.add_argument("output",type=Path)
    p.add_argument("review",type=Path)
    args=parser.parse_args()
    if args.command in ("validate","freeze"):
        manifest,hashes=validate(args.dataset)
        if args.command=="freeze":
            if not args.reviewer.strip() or not args.notes.strip():
                parser.error("Reviewer and review notes required")
            write(args.dataset/"frozen_review.json",{"reviewer":args.reviewer,"notes":args.notes,
                "reviewed_at":datetime.now(timezone.utc).isoformat(),"hashes":hashes})
        print(json.dumps(manifest["summary"],indent=2))
        print("Evidence offsets validated; semantic review is a separate human responsibility.")
    elif args.command in ("extract","rag"):
        if args.command=="rag" and args.split!="heldout_draft":
            parser.error("Full-corpus RAG requires reviewed frozen dataset")
        if args.startup_timeout < 1:
            parser.error("Startup timeout must be positive")
        checked(args.dataset,args.split)
        if args.output.exists():
            parser.error("Output directory exists; choose a new directory")
        from contextlib import ExitStack
        if args.dense and not args.embedding_url:
            args.embedding_url="http://127.0.0.1:8081/v1"
        runtime = None
        embedding_runtime = None
        try:
            with ExitStack() as stack:
                runtime = stack.enter_context(evaluation_runtime(args.url,args.model,
                binary=args.binary or binary_path(), model_file=args.model_file or model_path(),
                external=args.external_server,startup_timeout=args.startup_timeout,
                log_directory=args.output.parent))
                args.runtime = runtime
                args.url,args.model = runtime["url"],runtime["model"]
                print(f"Preflight passed: {args.model} ({runtime['mode']})",flush=True)
                if args.command=="rag" and args.embedding_url:
                    embedding_runtime = stack.enter_context(evaluation_runtime(args.embedding_url,args.embedding_model,
                        binary=args.binary or binary_path(), model_file=args.embedding_file,
                        external=args.external_embedding_server, startup_timeout=args.startup_timeout,
                        log_directory=args.output.parent, embedding=True))
                    args.embedding_url,args.embedding_model=embedding_runtime["url"],embedding_runtime["model"]
                    print(f"Embedding preflight passed: {args.embedding_model}",flush=True)
                (predict if args.command=="extract" else rag)(args)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.exit(1,f"Evaluation stopped: {exc}\n")
        finally:
            if runtime is not None and args.output.is_dir():
                write(args.output/"runtime_metrics.json",runtime)
                if embedding_runtime is not None:
                    write(args.output/"embedding_runtime_metrics.json",embedding_runtime)
    elif args.command=="summarize-rag":
        rows=read(args.output/"predictions.json")
        info=read(args.output/"run_info.json")
        modes=["lexical","dense"] if info.get("embedding_url") else ["lexical"]
        result=summarize_rag(rows,modes)
        write(args.output/"metrics_corrected.json",result)
        print(json.dumps(result,indent=2))
    else:
        result=evaluate_semantic(read(args.output/"references.json"),read(args.output/"predictions.json"),read(args.review))
        write(args.output/"semantic_metrics.json",result)
        print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
