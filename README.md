# Meeting-to-Action Assistant

Michael Schemer | Maryville University | DSCI 598 Capstone | December 2026

A local-first macOS application that extracts confirmed decisions, commitments, owners, blockers and unresolved questions from meeting transcripts; retains source evidence; tracks tasks and sprints; and produces operational reports. Research question: how reliably can a local LLM distinguish confirmed commitments from suggestions and ambiguous dialogue?

## Download

Requires authorized access to the private GitHub repository, macOS, Python 3.12, Homebrew, internet for initial dependency/model downloads, and sufficient disk and memory for both models. Install Python 3.12 using Homebrew if needed (`brew install python@3.12`). No cloud inference is used.

```bash
git clone --branch feature/week8-final-evaluation https://github.com/mschemerii/meeting-to-action-assistant.git
cd meeting-to-action-assistant
```

Alternatively download the ZIP of the final feature branch in GitHub, extract it and open a terminal in that directory. Git-based evaluation provenance requires a Git clone. After the student's approved merge, use main instead. Do not publish the repository.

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

### Week 8 expanded evaluation

The 24-meeting synthetic longitudinal corpus has six development and 18 candidate held-out extraction meetings. Full-corpus RAG uses 14 questions per mode. At revision 1d1ccb8, all 28 managed RAG executions completed; lexical/dense recall@5 was 52.78%/29.86% and citation validity 15/15 and 12/12. Mean retrieval latency was 23.34/263.20 ms. Literal citation validity is not semantic correctness. At revision 1815b25 the student reported 142 regression tests passed and all eight prioritized corrective desktop checks passed. This was not a rerun of all 55 original acceptance checks.

The historical four-meeting development F1 of 1.000 is not independent held-out accuracy. See the final report and detailed experiment history for distinctions between structural, exact-text and provisional semantic scoring. To reproduce the managed RAG run on the exact reviewed/frozen corpus (supplied separately), close the GUI:

```bash
python scripts/run_week8_evaluation.py rag data/week8_synthetic_reviewed results/week8/reproduction01 --split heldout_draft --dense
```

Use a new output directory; never re-freeze altered held-out data to claim reproduction. See [Week 8 methodology](docs/week8.md) for extraction, reporting and adjudication.

## Documentation and submission

All five documents are committed to the final feature branch.

| Deliverable | Status |
|---|---|
| [Main README.md](README.md) | Complete |
| [Technical and operational guide](docs/final-technical-guide.md) | Complete |
| [Academic report](docs/final-academic-report.md) | Complete in Markdown |
| [Presentation outline and demonstration script](docs/final-presentation.md) | Complete in Markdown |
| [Submission-readiness review](docs/final-submission-review.md) | Complete |

### Supporting evaluation records

- [Historical evaluation record](docs/week8.md), [Week 5](docs/week5.md), [Week 6](docs/week6.md)
- [Archived notebook benchmark](benchmarks/README.md)

## Privacy and limitations

Private/proprietary repository. Keep real transcripts, SQLite databases, credentials, model weights, runtime binaries and sensitive outputs outside Git. No external inference or automatic customer actions. Small scripted corpus, one primary generation model, one embedding model, imperfect semantic relevance and cross-meeting interpretation, UTC reporting and no production generalization claim. Hybrid retrieval and standalone packaging are not implemented. The installer and synthetic database builder were added after desktop acceptance and require local verification before submission.
