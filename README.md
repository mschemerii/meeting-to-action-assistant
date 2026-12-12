# Meeting-to-Action Assistant

Michael Schemer | Maryville University | DSCI 598 Capstone | December 2026

A local-first macOS application that extracts confirmed decisions, commitments, owners, blockers and unresolved questions from meeting transcripts; retains source evidence; tracks tasks and sprints; and produces operational reports. Research question: how reliably can a local LLM distinguish confirmed commitments from suggestions and ambiguous dialogue?

## Final submission

[Primary capstone notebook](notebooks/Meeting_to_Action_Assistant_Final_Capstone.ipynb) · [Supporting notebooks](notebooks/README.md) · [Latest notebook evaluation (December 12)](benchmarks/20261212T142341Z-3e0e882b/review.md) · [December 11 student confirmation](benchmarks/20261211T104559Z-1b5f0b4d/student_confirmation.json) · [December 10 archived benchmark](benchmarks/20261210T182621Z-2e3a24ca/adjudicated/final_review.md)

The notebook experiments and the expanded 24-meeting desktop evaluation use different datasets and must be interpreted separately. The December 11 judgments and frozen challenge labels were student-confirmed on December 12. The December 12 repeat review has not been separately student-attested; the December 10 review remains historical.

## Download

Requires authorized access to the private GitHub repository, macOS, Python 3.12, Homebrew, internet for initial dependency/model downloads, and sufficient disk and memory for both models. Install Python 3.12 using Homebrew if needed (`brew install python@3.12`). No cloud inference is used.

```bash
git clone https://github.com/mschemerii/meeting-to-action-assistant.git
cd meeting-to-action-assistant
```

Alternatively download the ZIP of the main branch in GitHub, extract it and open a terminal in that directory. Git-based evaluation provenance requires a Git clone. Do not publish the repository.

## Install

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
bash scripts/setup_local_runtime.sh
```

The runtime installer installs llama.cpp through Homebrew if necessary, copies the server into runtime/llama.cpp, downloads missing generation and embedding GGUF files and checks their SHA-256 hashes. Existing mismatched assets are not overwritten. Keep Homebrew dependencies available; the copied executable is not a standalone distribution. The historical 0.8B baseline is optional: add --with-baseline to the installer.

## Complete SQLite setup

Choose ONE path below. Close any running desktop application first. The configuration script saves the chosen database and both production model paths in local Qt preferences; it also resets the retrieval default to lexical.

### A. Use the supplied populated SQLite database (preferred)

The database is a separate local deliverable, not tracked in Git. Obtain the supplied file from the student through the approved submission channel. Copy it safely to a new working database, without changing the original. Replace the example source path with the actual file location.

```bash
python scripts/configure_installation.py \
  --source "$HOME/Downloads/meeting_to_action.sqlite3" \
  --database data/meeting_to_action.sqlite3 --verify-live
```

If data/meeting_to_action.sqlite3 already exists, omit --source to use it directly, or choose a different destination. The script requires schema v5 and passes SQLite quick_check, foreign-key checks and a rolled-back write check. For older databases back up first and use the GUI Initialize / Check Schema on a copy before configuration. Never overwrite the supplied original.

### B. Generate a populated synthetic demonstration database if no supplied file is available

```bash
python scripts/generate_week8_dataset.py data/week8_demo_draft
python scripts/build_demo_database.py data/week8_demo_draft data/demo.sqlite3
python scripts/configure_installation.py --database data/demo.sqlite3 --verify-live
```

This contains 24 unprocessed synthetic transcripts and 26 authored tracked tasks with project/sprint history. The task ledger is not an LLM prediction. It is demonstration data, not the original reviewed benchmark dataset. Processing the imported meetings produces separate model-generated outcomes.

### C. Start with an empty database

```bash
python scripts/configure_installation.py --database data/empty.sqlite3 --empty --verify-live
```

## Verify model downloads and runtime

```bash
bash scripts/setup_local_runtime.sh --verify-only
python -m compileall -q src tests scripts
python -m pytest -q
lsof -nP -iTCP:8080 -iTCP:8081 -sTCP:LISTEN
```

Expected: both checksums verified, llama-server version displayed, tests passing, and no listeners after the managed preflight has shut down (unless unrelated servers are intentionally running). The --verify-live configuration option starts both local servers, executes generation and embedding readiness probes, and stops only its own processes. Inspect the printed JSON for database counts, model IDs, startup/preflight/shutdown timings and embedding dimensions. If ports are occupied, close the owning application rather than kill unknown processes.

| Asset | Location |
|---|---|
| Generation | models/Qwen3.5-4B-Q4_K_M.gguf |
| Embedding | models/bge-small-en-v1.5-q8_0.gguf |
| Runtime | runtime/llama.cpp/llama-server |
| Database | chosen local SQLite file, schema v5 |

## Launch and operate

```bash
bash start_meeting_to_action.sh
```

1. In Configuration confirm database path, initialize/check schema, Test Database and Test LLM Response.
2. Meetings: import TXT, DOCX or text-based PDF, select a transcript, process and inspect outcomes and original quotations. Long meetings use overlapping segments. OCR is not supported.
3. Action Items: create projects, sprints, parent tasks and one-level subtasks. Assign independent owners/deadlines, record progress and next steps, and change status. Parent completion with unfinished children requires an explicit override.
4. Search History: choose lexical or dense retrieval and optionally save the default. Qwen starts automatically; dense searches start BGE on demand and stop it afterward. Explicit owner-assignment questions use recorded tasks, even without the LLM. Other historical answers are extractive and must be checked against evidence.
5. Reports and Dashboard: choose dates (UTC), owner, project or sprint. Export the generated report as Markdown, PDF, CSV or clipboard. Meeting deletion preserves tracked tasks but removes transcript evidence.
6. Quit with Command-Q; owned servers stop. Non-AI task management and reporting remain available when generation is stopped.

## Evaluation

### Week 4 local model comparison

The experiment investigated whether a larger local language model could improve the identification of confirmed decisions and accepted commitments while remaining practical on a personal computer. Both models processed the same four Week 3 synthetic transcripts, with identical prompts, reference annotations, validation and scoring rules. Temperature was zero and context capacity was 8,192 tokens. Model size and quantization differed, so this was a comparison of deployed configurations rather than an isolated parameter-count experiment.

| Metric | Qwen3.5-0.8B | Qwen3.5-4B |
|---|---:|---:|
| Quantization | UD-Q4_K_XL | Q4_K_M |
| Valid structured responses | 4/4 | 4/4 |
| Decision F1 | 0.286 | 0.333 |
| Action F1 | 0.000 | 0.000 |
| Overall F1 | 0.200 | 0.167 |
| Aggregate inference time | 1.61 s | 3.52 s |

The original scorer required exact agreement on outcome category and evidence quotation. Different quotation boundaries can therefore produce a false positive and a false negative even when both quotations express the same commitment. For example, a reference of "Michael will implement the retry coordinator" and a prediction including the additional words "by Friday" would not match exactly (illustrative example, not a recorded Week 4 prediction). A zero action F1 does not establish that no meaningful actions were identified. Equally, valid JSON does not establish correct interpretation.

The smaller model completed the measured inference workload in approximately 45.7% of the larger model's time. The larger model achieved slightly higher strict decision F1 but lower strict overall F1. Historical qualitative observations described useful commitment content and sensible owners in the 4B output despite quotation-boundary differences. These observations motivated using 4B for further development, not a claim that it had demonstrated higher overall accuracy.

Week 4 exposed the limitations of exact-evidence matching and motivated separate semantic adjudication in Week 5. Four synthetic transcripts are insufficient to establish generalization. The [comparison notebook](notebooks/week4_model_comparison.ipynb) preserves the scoring method and printed decision/action results; [notebook documentation](notebooks/README.md) records the historical aggregate scores and timings. The original raw comparison JSON is not available in the accessible repository, so no new semantic score is assigned to this run.

### Week 5 local Qwen3.5-4B experiments

These are separate **reviewed semantic item-level** results (the final run was assistant-reviewed and student-confirmed; the two preceding runs were assistant-reviewed) on four synthetic meeting transcripts with seven reference items. The figures must not be confused with the automatic normalized-text comparison.

| Local run | Semantic TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Initial Week 5 prompt | 6 | 3 | 1 | 0.667 | 0.857 | **0.750** |
| First classification refinement | 5 | 0 | 2 | 1.000 | 0.714 | **0.833** |
| WK5-04-focused refinement | 4 | 0 | 3 | 1.000 | 0.571 | **0.727** |
| Balanced prompt | 7 | 2 | 0 | 0.778 | 1.000 | **0.875** |
| Initial semantic checks | 7 | 1 | 0 | 0.875 | 1.000 | **0.933** |
| Final semantic checks | 7 | 0 | 0 | 1.000 | 1.000 | **1.000** |

The first refinement improved precision but missed the WK5-04 approval and action. The following refinement recovered both WK5-04 items, yet missed the open question in WK5-02 and both the blocker and open question in WK5-03. The results show **non-monotonic prompt performance**; the last iteration is not necessarily the best model configuration.

All six observed runs returned valid schemas and evidence-backed predicted items. This establishes structural behavior on these examples, **not** robust semantic accuracy. Original Week 5 baseline predictions and manual adjudication are retained as `data/week5_baseline_predictions.json` and `data/week5_baseline_adjudication.json`. See [Week 5 evaluation notes](docs/week5.md).

### Repeat the Week 5 benchmark

Use a running Qwen3.5-4B local server, and saved matching configuration:

```bash
git switch main
git pull --ff-only origin main
python -m pytest -q
python scripts/run_week5_evaluation.py
```

Each new local run writes predictions and automated metrics into its **own** ignored directory under `results/week5/run_.../`. The evaluator does not infer semantic matches. A person must independently review new predictions before calculating a new semantic F1.

To reproduce the preserved **initial** Week 5 text and semantic baselines without inference:

```bash
python -m meeting_to_action.evaluation \
  data/week5_labeled_examples.json \
  data/week5_baseline_predictions.json \
  data/week5_baseline_adjudication.json
```

### Latest benchmark — December 12, 2026

The latest execution completed 10 reported extraction cases and 24 RAG combinations with zero recorded errors. All 40 extraction category rows and 24 RAG answers/citation spans match the December 11 reviewed outputs except regenerated meeting UUIDs. Semantic F1: 1.000 development and 0.824 challenge; lexical accuracy 10/12 and BGE 12/12. See [latest review](benchmarks/20261212T142341Z-3e0e882b/review.md). The latest outputs were assistant-reviewed; December 11 judgments and frozen challenge labels were student-confirmed. The original December 12 ZIP is not yet archived.


### Historical benchmark — December 11, 2026

The December 11 run repeats development F1 1.000 and challenge F1 0.824, lexical answer accuracy 10/12 and BGE answer accuracy 12/12. No inference or persistence errors were recorded. Student confirmation was recorded December 12. See [December 11 review](benchmarks/20261211T104559Z-1b5f0b4d/review.md); the December 10 archive is a historical comparison.


### Final benchmark — December 10, 2026

Qwen 4B and BGE completed 10 extraction cases and 24 RAG experiments without recorded inference or persistence errors. Post-run assistant-assisted review: development F1 1.000, challenge F1 0.824, lexical answer correctness 10/12, BGE 12/12; both modes have precision@5 0.220, recall@5 1.000 and citation relevance 8/10. All 34 citation offsets were valid. Student confirmation remains pending. The challenge is a repeat evaluation, not a new blind holdout. See [final metrics](benchmarks/20261210T182621Z-2e3a24ca/adjudicated/final_metrics.json). The December 11 repeat was student-confirmed on December 12; its original ZIP was supplied but has not yet been committed. December 12 is the latest submission execution. See [latest evaluation](benchmarks/20261212T142341Z-3e0e882b/review.md).

These notebook results use the smaller historical-search fixture, not the expanded 24-meeting corpus below. The retrieval rankings and answer accuracy are distinct measures.

### Week 8 expanded evaluation

The 24-meeting synthetic longitudinal corpus has six development and 18 candidate held-out extraction meetings. Full-corpus RAG uses 14 questions per mode. At revision 1d1ccb8, all 28 managed RAG executions completed; lexical/dense recall@5 was 52.78%/29.86% and citation validity 15/15 and 12/12. Mean retrieval latency was 23.34/263.20 ms. Literal citation validity is not semantic correctness. At revision 1815b25 the student reported 142 regression tests passed and all eight prioritized corrective desktop checks passed. This was not a rerun of all 55 original acceptance checks.

The historical four-meeting development F1 of 1.000 is not independent held-out accuracy. See the final report and detailed experiment history for distinctions between structural, exact-text and provisional semantic scoring. To reproduce the managed RAG run on the exact reviewed/frozen corpus (supplied separately), close the GUI:

```bash
python scripts/run_week8_evaluation.py rag data/week8_synthetic_reviewed results/week8/reproduction01 --split heldout_draft --dense
```

Use a new output directory; never re-freeze altered held-out data to claim reproduction. See [Week 8 methodology](docs/week8.md) for extraction, reporting and adjudication.

## Documentation and submission

All five documents are included in the final project.

| Deliverable | Status |
|---|---|
| [Main README.md](README.md) | Complete |
| [Technical and operational guide](docs/final-technical-guide.md) | Complete |
| [Academic report](docs/final-academic-report.md) | Complete in Markdown |
| [Presentation outline and demonstration script](docs/final-presentation.md) | Complete in Markdown |
| [Submission-readiness review](docs/final-submission-review.md) | Complete |

### Supporting evaluation records

- [Historical evaluation record](docs/week8.md), [Week 5](docs/week5.md), [Week 6](docs/week6.md)
- [Archived notebook benchmarks](benchmarks/README.md)
- [Week 7 implementation and acceptance](docs/week7.md), [Week 8 test plan](docs/week8-test-plan.md)
- [Notebook portfolio](notebooks/README.md)

## Privacy and limitations

Private/proprietary repository. Keep real transcripts, SQLite databases, credentials, model weights, runtime binaries and sensitive outputs outside Git. No external inference or automatic customer actions. Small scripted corpus, one primary generation model, one embedding model, imperfect semantic relevance and cross-meeting interpretation, UTC reporting and no production generalization claim. Hybrid retrieval and standalone packaging are not implemented. The installer and synthetic database builder were added after desktop acceptance and require local verification before submission.
