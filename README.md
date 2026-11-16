# Meeting-to-Action Assistant

**Maryville University — DSCI 598 Capstone Project**  
**Student:** Michael Schemer  
**Target final submission:** December 13, 2026  
**Repository:** Private, proprietary; local-first macOS desktop application

Meeting-to-Action Assistant aims to turn meeting transcripts into evidence-supported operational briefs: confirmed decisions, action items, assigned owners, blockers, and unresolved questions. The core research question is how accurately a local LLM distinguishes actual commitments from ambiguous proposals and discussions.

## Status

**Week 4 foundation: completed.** The Python 3.12/PySide6 desktop foundation, SQLite schema and health checks, project-local llama.cpp setup, managed model lifecycle, Bash launcher, and a preliminary four-transcript comparison have been implemented. The macOS launcher and Qwen3.5-4B health response were manually verified. Prior Week 4 work and launcher changes were merged into `main`; old feature branches were deleted.

**Week 5 extraction pipeline: planned, not yet implemented.** The current Meetings screen provides a TXT preview, not a persistent transcript import or structured extraction workflow. DOCX/PDF ingestion, evidence-backed extraction, meeting persistence and results display remain to be developed.

## Run the macOS application

From the repository root, after setup:

```bash
bash scripts/start_app.sh
```

The launcher uses the project's `.venv` and starts the app. The app starts a **managed** llama.cpp server using the GGUF and binary saved in **Configuration** (or repository-local defaults), waits for readiness, and enables **Test LLM Response** when ready. Closing the app terminates its managed server. It does not kill unrelated processes. Stop any existing server on port **8080** before launching.

To select the 4B model, use **Configuration → GGUF file**, choose `models/Qwen3.5-4B-Q4_K_M.gguf`, then **Save Configuration** and relaunch. The 0.8B model remains a baseline.

### Initial setup

```bash
git clone git@github.com:mschemerii/meeting-to-action-assistant.git
cd meeting-to-action-assistant
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
bash scripts/setup_local_runtime.sh
bash scripts/start_app.sh
```

Alternatively use `bash scripts/migrate_local_assets.sh` to copy existing local models/runtime/database without overwriting destinations. The runtime may still depend on Homebrew shared libraries; see [runtime notes](runtime/llama.cpp/README.md).

Initialize/check the database in the application's **Configuration** screen. Execute automated tests with:

```bash
python -m pytest
```

## Current functionality

- **Meetings:** read-only preview of TXT files; full ingestion and extraction are Week 5 work.
- **Action Items:** existing database summary; extracted-action display is Week 5 work, completion tracking Week 7.
- **Search History:** placeholder for Week 6 historical RAG.
- **Configuration:** SQLite initialization and integrity checks; local model/runtime selection; managed server start/stop; LLM response check; persistent preferences.
- **Research:** local notebook comparing two GGUF models against four manually annotated synthetic transcripts.

A model response check confirms connectivity, **not** extraction accuracy.

## Week 4 model comparison — actual local run

Both models returned valid structured outputs on **4/4** synthetic transcripts. Under the original **strict category-and-exact-evidence** scoring policy:

| Metric | Qwen3.5-0.8B baseline | Qwen3.5-4B candidate |
|---|---:|---:|
| Decision F1 | 0.286 | 0.333 |
| Action F1 | 0.000 | 0.000 |
| Overall F1 | 0.200 | 0.167 |
| Valid responses | 4/4 | 4/4 |
| Aggregate inference time | 1.61 s | 3.52 s |

**Interpretation:** The 4B model identified all three reference decisions and all three reference actions with their intended owners in its generated items and correctly returned no items for the unresolved meeting. However, its evidence often included speaker prefixes or surrounding text, so strict exact-span matching reported those semantically correct items as false positives and false negatives. The 0.8B model missed all actions and labeled an unresolved discussion as a decision. Thus the raw exact-match F1 table **does not measure semantic item accuracy** and does not demonstrate that the 0.8B model is more effective overall. Four synthetic meetings cannot establish generalizable performance.

Week 5 should retain strict evidence integrity checks while adding **separate** item-level evaluation and evidence-boundary metrics; do not simply change historical scores without documenting the revised scoring policy. The actual run JSON is stored locally under `results/model_comparison/` (ignored by Git). See [notebook documentation](notebooks/README.md).

## Week 5 implementation scope

Build the first end-to-end local workflow:

1. **Import** TXT, DOCX, and text-based PDF transcripts; preserve original text and source metadata; reject empty/invalid documents and prevent duplicate ingestion.
2. **Extract** confirmed decisions, explicitly committed actions, owners, stated dates, blockers and unresolved questions from the configured local model using structured JSON.
3. **Verify** evidence occurs in the transcript; distinguish evidence validity from exact reference-span matching and assess semantic item correctness.
4. **Persist** meetings, extracted items, evidence, model identity and processing state through safe SQLite migrations and transactions.
5. **Display** imported meetings, extraction status/results and supporting transcript evidence in the responsive PySide6 interface.
6. **Test** ingestion, extraction validation, database persistence, error handling and a small labeled evaluation set using actual inference.

Use **Qwen3.5-4B** as the initial primary model and **Qwen3.5-0.8B** as the baseline. No cloud inference or LangChain. This is a plan and acceptance scope; the listed Week 5 features are **not yet available**.

## Later milestones

- **Week 6:** local embedding/retrieval and evidence-supported historical search (RAG).
- **Week 7:** action-item lifecycle and fulfillment controls.
- **Week 8:** expanded evaluation, integration, final documentation and submission.

## Repository organization

- `src/meeting_to_action/`: Python package and PySide6 desktop application.
- `scripts/start_app.sh`: launch the app with its configured managed local model.
- `data/`: local SQLite database (database file ignored by Git).
- `models/`: local GGUF model weights (ignored by Git).
- `runtime/llama.cpp/`: local llama-server binary (ignored by Git).
- `notebooks/`: original notebooks and actual local model comparison.
- `results/`: ignored local experiment artifacts.
- `tests/`: software tests.
- `docs/`: architecture, schema, and [Git synchronization guidance](docs/git-sync.md).

## Git workflow

The repository currently uses **`main`** as its only surviving local and remote branch. Do not use obsolete `feature/week4-foundation` commands.

```bash
git status
git switch main
git pull --ff-only origin main
```

Check any uncommitted changes before pulling. Executing a tracked notebook can save cell outputs and metadata: preserve the executed copy under the Git-ignored `results/` directory before restoring a clean notebook. See [docs/git-sync.md](docs/git-sync.md).

## Privacy and constraints

Keep transcripts, customer information, databases, model weights, executable runtime files, credentials and potentially sensitive experiment results out of Git. The repository is private and no open-source license is granted. Use Python 3.12, PySide6, SQLite and local llama.cpp/OpenAI-compatible localhost inference. No cloud inference, live recording or external-service integration is required.
