# Meeting-to-Action Assistant

**Maryville University — DSCI 598 Capstone Project**  
**Student:** Michael Schemer  
**Target final submission:** December 13, 2026  
**Repository:** Private and proprietary; local-first macOS desktop application

Meeting-to-Action Assistant converts meeting transcripts into evidence-supported operational briefs: confirmed decisions, accepted action items and owners, blockers, and unresolved questions. The research question is how reliably a local language model distinguishes confirmed commitments from proposals, completed work, and ambiguous dialogue.

## Final submission

[Primary capstone notebook](notebooks/Meeting_to_Action_Assistant_Final_Capstone.ipynb) · [Latest benchmark](benchmarks/20261212T142341Z-3e0e882b/) · [Final evaluation](benchmarks/20261212T142341Z-3e0e882b/review.md) · [Student confirmation](benchmarks/20261211T104559Z-1b5f0b4d/student_confirmation.json)

## Current status

- **Week 4 foundation:** Implemented and merged into `main`. Python 3.12, PySide6, SQLite, the managed local llama.cpp runtime, configuration and health checks, and initial local model comparison.
- **Week 5 implementation:** Initial implementation merged in PR #3 on November 28. Final extraction corrections and benchmark accepted December 2 in PR #5.
- **Week 5 acceptance:** Final synthetic benchmark passed (student-confirmed semantic F1 1.000); 68 tests passed on the integrated Week 6 branch. The student confirmed all Week 5 desktop acceptance checks on December 2.
- **Week 6:** Historical search/RAG merged into main; the December 10 notebook evaluation completed both retrieval modes.
- **Week 7:** Primary implementation complete; 75 tests passed before the final shutdown correction. Final notebook evaluation completed in Week 8; post-fix desktop regression results are not independently verified.

## Set up and run (macOS)

### 1. Prerequisites and installation

Install Git, Python 3.12 and Homebrew if llama-server is not already installed. Access to this private repository is required. Initial downloads need network access and sufficient disk space and RAM.

```bash
git clone https://github.com/mschemerii/meeting-to-action-assistant.git
cd meeting-to-action-assistant
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
bash scripts/setup_local_runtime.sh
bash scripts/start_app.sh
```

The setup script installs/copies llama-server and verifies/downloads both Qwen models; BGE is separate. See [runtime notes](runtime/llama.cpp/README.md) for Homebrew shared libraries. Use `bash scripts/migrate_local_assets.sh` to migrate existing assets without overwriting them.

### 2. Configuration

In **Configuration**, select the following values (paths relative to repository root; browse to absolute paths as needed).

| Setting | Value |
|---|---|
| Database | `data/meeting_to_action.sqlite3` |
| Base URL | `http://127.0.0.1:8080/v1` |
| Model ID | `Qwen3.5-4B-Q4_K_M.gguf` |
| llama-server | `runtime/llama.cpp/llama-server` |
| GGUF | `models/Qwen3.5-4B-Q4_K_M.gguf` |

1. Select **Initialize / Check Schema**, then **Test Database**. Back up an existing database before migration.
2. Select the runtime and model with **Browse Binary…** and **Browse GGUF…**; click **Refresh Local Files**.
3. Enter the local endpoint and model ID, then **Save Configuration**.
4. Select **Start llama.cpp**, or **Restart Managed Server** if already running. Wait for Ready and select **Test LLM Response**. Save the populated advertised model ID if needed.
5. On subsequent launches the saved model starts automatically. For offline startup use `MEETING_TO_ACTION_AUTO_START_LLAMA=0 .venv/bin/python -m meeting_to_action`.

If port 8080 is occupied, stop the unrelated process yourself or choose an unused loopback port. The app terminates only its own managed server.

### 3. Optional BGE semantic retrieval

The desktop setup script does not install BGE. Obtain the exact file and checksum from the model manifest in the [final notebook](notebooks/Meeting_to_Action_Assistant_Final_Capstone.ipynb), placing `bge-small-en-v1.5-q8_0.gguf` in `models/`. The notebook automates verified downloads. In a separate terminal at the repository root, start a compatible embedding server:

```bash
./runtime/llama.cpp/llama-server \
  --host 127.0.0.1 --port 8081 \
  -m models/bge-small-en-v1.5-q8_0.gguf \
  --alias bge-small-en-v1.5-q8_0.gguf \
  --embedding --pooling cls -c 2048 -b 2048 -ub 2048 -ngl 0
```

In **Search History**, enter `http://127.0.0.1:8081/v1` and the BGE model ID in the optional embedding fields. Leave both fields blank for lexical retrieval. The separate server must be stopped manually. This command follows the notebook configuration; desktop execution was not rerun for this documentation update.

### 4. Usage

- **Meetings:** Select **Import Transcript**, choose TXT, DOCX or selectable-text PDF, select a meeting, and click **Process Selected Meeting**. Review extracted items against original evidence.
- **Action Items:** Filter by status, description, owner, source filename or due date. Select an action and click **Complete** or **Reopen**; inspect **Status History**. Double-click to navigate to evidence.
- **Search History:** Enter a question and select **Search and Answer**. Review the answer and source passages; open a passage to inspect the original transcript.
- **Shutdown:** Close normally or use **Stop Managed Server** to stop Qwen. Separately launched embedding processes require manual shutdown.

### 5. Tests and reproducibility

```bash
python -m pytest -q
python scripts/run_week5_evaluation.py
python scripts/run_week6_evaluation.py --retrieval-only
python scripts/run_week6_evaluation.py
```

Live benchmarks require the configured local Qwen server; add `--embedding-url http://127.0.0.1:8081/v1 --embedding-model bge-small-en-v1.5-q8_0.gguf` to the Week 6 command for the dense comparison. Reading the executed final notebook requires no inference. To repeat, run the main cells in order, skipping the separate challenge repeat unless deliberately repeating it. Each new run requires its own review.

## Documentation and benchmark data

| Resource | Purpose |
|---|---|
| [Architecture](docs/architecture.md) | System design |
| [Database](docs/database.md) | Persistence and schema |
| [Week 5](docs/week5.md) / [Week 6](docs/week6.md) | Extraction and RAG |
| [Week 7](docs/week7.md) / [Week 8 test plan](docs/week8-test-plan.md) | Lifecycle and evaluation plan |
| [Git synchronization](docs/git-sync.md) | Repository workflow |
| [Model guide](models/README.md) / [Runtime guide](runtime/llama.cpp/README.md) | Local assets |
| [Notebook index](notebooks/README.md) | Supporting experiments |
| [Development fixtures](data/week5_labeled_examples.json) / [Challenge fixtures](data/challenge_labeled_examples.json) / [RAG fixtures](data/week6_rag_examples.json) | Frozen synthetic benchmarks |
| [Benchmark index](benchmarks/README.md) | Historical runs |
| [December 12](benchmarks/20261212T142341Z-3e0e882b/) / [December 11](benchmarks/20261211T104559Z-1b5f0b4d/) / [December 10](benchmarks/20261210T182621Z-2e3a24ca/) | Separate benchmark evidence and reviews |

## Implemented features

| Area | Functionality |
|---|---|
| Meetings | Import and list TXT, DOCX, and text-based PDF transcripts; select, process, and inspect results |
| Extraction | Query a configured **localhost-only** model for decisions, accepted actions, blockers, and open questions |
| Evidence | Validate supporting quotations against transcript text and retain matching character offsets |
| Action Items | Complete/reopen actions, record notes and history, filter by status/owner/meeting/deadline, search descriptions, navigate to evidence |
| Persistence | Store source text, metadata, extraction records, processing state, and errors in SQLite; avoid duplicate imports |
| Configuration | Initialize/check database, choose runtime/model, test local LLM connectivity |
| Evaluation | Reproducible labeled synthetic dataset, strict normalized-text scores, separate human-adjudicated semantic scores |
| Search History | Local lexical and cached embedding retrieval, extractive answers, citation validation and source navigation; live notebook benchmark complete |

Imported files beyond the 24,000-character extraction limit are rejected at processing time, rather than silently truncated. Scanned PDFs/OCR are unsupported. An evidence quote can be valid even if the model's interpretation is wrong.

## Evaluation findings

### Latest benchmark — December 12, 2026

The latest execution completed 10 reported extraction cases and 24 RAG combinations with zero recorded errors. All 40 extraction category rows and 24 RAG answers/citation spans match the December 11 reviewed outputs except regenerated meeting UUIDs. Semantic F1: 1.000 development and 0.824 challenge; lexical accuracy 10/12 and BGE 12/12. See [latest review](benchmarks/20261212T142341Z-3e0e882b/review.md). The latest outputs were assistant-reviewed; December 11 judgments and frozen challenge labels were student-confirmed. The original December 12 ZIP is not yet archived.


### Historical benchmark — December 11, 2026

The December 11 run repeats development F1 1.000 and challenge F1 0.824, lexical answer accuracy 10/12 and BGE answer accuracy 12/12. No inference or persistence errors were recorded. Student confirmation was recorded December 12. See [December 11 review](benchmarks/20261211T104559Z-1b5f0b4d/review.md); the December 10 archive is a historical comparison.


### Final benchmark — December 10, 2026

Qwen 4B and BGE completed 10 extraction cases and 24 RAG experiments without recorded inference or persistence errors. Post-run assistant-assisted review: development F1 1.000, challenge F1 0.824, lexical answer correctness 10/12, BGE 12/12; both modes have precision@5 0.220, recall@5 1.000 and citation relevance 8/10. All 34 citation offsets were valid. Student confirmation remains pending. The challenge is a repeat evaluation, not a new blind holdout. See [final metrics](benchmarks/20261210T182621Z-2e3a24ca/adjudicated/final_metrics.json). The December 11 repeat was student-confirmed on December 12; its original ZIP was supplied but has not yet been committed. December 12 is the latest submission execution. See [latest evaluation](benchmarks/20261211T104559Z-1b5f0b4d/review.md).


### Week 4 local model comparison

These are **historical strict exact-evidence scoring results**, not semantic F1. Both models returned valid structured responses for 4/4 synthetic transcripts.

| Metric | Qwen3.5-0.8B | Qwen3.5-4B |
|---|---:|---:|
| Decision F1 | 0.286 | 0.333 |
| Action F1 | 0.000 | 0.000 |
| Overall F1 | 0.200 | 0.167 |
| Aggregate inference time | 1.61 s | 3.52 s |

The 4B model identified the intended decision/action content in that comparison, but exact quotation boundaries reduced the strict scores. Retain those figures under their original evaluation definition. See [notebooks](notebooks/README.md).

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

Use `main`, a running Qwen3.5-4B local server, and saved matching configuration:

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

## Repository layout

- `src/meeting_to_action/` — application, ingestion, extraction, evidence, evaluation, SQLite, and PySide6 interface.
- `data/` — labeled **synthetic** evaluation files; private databases and real transcripts remain untracked.
- `models/` — locally stored GGUF weights, ignored by Git.
- `runtime/llama.cpp/` — locally stored llama-server, ignored by Git.
- `notebooks/` — final submission notebook and supporting research experiments.
- `benchmarks/` — archived synthetic benchmark predictions, metrics, reviews and checksums.
- `scripts/` — setup, launcher, and Week 5 evaluation runner.
- `results/` — ignored local experiment outputs.
- `tests/` — automated software and evaluation regression tests.
- `docs/` — architecture, schema, Git workflow, and detailed Week 5 evaluation history.

## Git workflow and milestones

PR #3 merged the initial Week 5 implementation. Final corrections are accepted in PR #5. Week 6 has been merged; the final live notebook benchmark is archived. See [Git synchronization guidance](docs/git-sync.md) before updating branches or restoring notebooks.

Later milestones are **Week 6 historical search/RAG**, **Week 7 action-item lifecycle**, and **Week 8 expanded evaluation and final submission**. Week 7 implementation approved for integration via PR #6; Week 8 is dedicated to comprehensive evaluation.

## Privacy and limitations

Keep private transcripts, customer data, SQLite databases, GGUF files, runtime binaries, credentials, and sensitive generated results out of Git. The repository is private and no open-source license is granted. The application uses Python 3.12, PySide6, SQLite, and local llama.cpp; no cloud inference or external integrations are required. Four synthetic meetings do not demonstrate real-world generalization.

## Final benchmark — December 2, 2026

Local run `run_20261202T072247Z_s0hnfaal`, Qwen3.5-4B-Q4_K_M.gguf, extraction revision 27c537c (also included in Week 6 revision 9c8838a). Student reported 68/68 tests passed on the Week 6 branch and a successful live run. On the four reused synthetic transcripts, assistant review found 7 TP, 0 FP, 0 FN after deterministic corrections: precision, recall, F1, all category F1 values, owner accuracy (2/2), deadline accuracy (2/2), evidence validity (7/7) and schema compliance (4/4) were 1.000. Strict normalized-text F1 remains 0.000. The student confirmed the semantic index mappings on December 2, 2026. No independent held-out test was performed.

The raw model returned nine items. The pipeline removed an unaccepted group request, recovered a literal relative deadline, and removed an unsupported scheduling question. The final result measures the combined model and deterministic checks, not the model alone. The original model output and corrections are preserved separately. The archived JSON reproduces the uploaded files' content (not a byte-for-byte archival guarantee).

Reproduce scoring offline:

```bash
python -m meeting_to_action.evaluation data/week5_labeled_examples.json data/week5_final_predictions.json data/week5_final_adjudication.json
```

See `data/week5_final_correction_audit.json` for the three transformations. The earlier benchmark and its labels are unchanged. This is a development benchmark, not evidence of generalization. On December 2, 2026, the student confirmed all desktop acceptance checks passed, including TXT/DOCX/PDF imports, duplicate and malformed inputs, local inference, evidence navigation, database migration, persistence after restart, and Week 5 branch tests, and explicitly authorized merging PR #5. These checks are student-reported, not independently rerun by the repository editor.

## Week 6 evaluation

See [Week 6 implementation and evaluation](docs/week6.md). The separate synthetic benchmark is `data/week6_rag_examples.json`. Run `python scripts/run_week6_evaluation.py --retrieval-only` for offline lexical retrieval, or omit that option with the local chat model running. Dense comparison requires a separate local embedding server. See the December 10 final benchmark below for the completed live lexical and BGE evaluation.

## Week 7 lifecycle

The GUI starts the saved local model by default. Set `MEETING_TO_ACTION_AUTO_START_LLAMA=0` for offline startup. Configuration provides start, stop and restart controls. The shutdown grace period is five seconds before forced termination of the owned process. Exact unique commitment matches retain their IDs and status history on reprocessing; conflicting tracked commitments cause the replacement to be refused rather than lose history. See [Week 7 implementation and acceptance checklist](docs/week7.md) and [Week 8 test plan](docs/week8-test-plan.md). On December 5, 2026, local compilation succeeded and 75 tests passed in 1.22 seconds before the final shutdown fix. Socket reuse and modal dismissal were corrected; the student reported clean shutdown with a briefly visible notification. Post-fix desktop regression and comprehensive GUI acceptance are not independently verified; the final notebook backend benchmark is complete. See [progress report](docs/week7-progress-report.md) and [discussion](docs/week7-discussion.md).
