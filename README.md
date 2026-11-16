## Launch the macOS app and configured local model

From the repository root after creating the `.venv` and installing the project:

```bash
bash scripts/start_app.sh
```

This uses the model GGUF, `llama-server` executable and localhost URL saved in **Configuration** (via macOS application preferences), falling back to the repository-local defaults. It starts the GUI-managed llama.cpp process before showing the window, then waits asynchronously for model readiness. **Test LLM Response** becomes enabled when the model is ready.

To change models, open **Configuration**, select a different GGUF, and **Save Configuration**. Restart the launcher to load the new selection. Close the app to stop the process it started. If a different server is already listening on port **8080**, stop that server first—the launcher does not terminate unrelated processes.

# Meeting-to-Action Assistant

**Maryville University — DSCI 598 Capstone Project**  
**Student:** Michael Schemer  
**Final submission:** December 13, 2026

A local-first desktop prototype for converting meeting transcripts into evidence-supported operational briefs. The planned application will import TXT, DOCX, and text-based PDF files; identify confirmed decisions, action items, owners, blockers and unresolved questions; retrieve historical meeting context with RAG; and track action-item completion.

## Week 4 scope

Week 4 establishes the private source repository, a Python 3.12 environment, a minimal PySide6 macOS desktop window, and a runnable pytest smoke test. The desktop now has four views: **Meetings**, **Action Items**, **Search History**, and **Configuration**. Meetings offers a read-only TXT preview; Action Items displays database counts; Configuration can initialize or test the SQLite database, configure a localhost LLM, test a real model response, and save local settings. Extraction, RAG search, and completion updates are still future milestones.

## Keeping your local repository in sync with GitHub

See **[Git synchronization instructions](docs/git-sync.md)** for safe pull, push, branch, and conflict-handling workflows.

**Before starting each development session:**

```bash
git status
git fetch origin
git switch feature/week4-foundation
git pull --ff-only origin feature/week4-foundation
```

**Special case — Jupyter notebook changed after execution:**

The repository's notebook tests require clean notebooks without saved execution outputs. If `notebooks/week4_model_comparison.ipynb` was executed locally, preserve it first:

```bash
mkdir -p results/model_comparison
cp notebooks/week4_model_comparison.ipynb results/model_comparison/week4_model_comparison_executed.ipynb
git diff -- notebooks/week4_model_comparison.ipynb
# Only after confirming that any desired edits are preserved:
git restore notebooks/week4_model_comparison.ipynb
git pull --ff-only origin feature/week4-foundation
```

The `results/` folder is ignored by Git, so the executed notebook is kept locally. **Do not restore other modified files without preserving them.** If your changes include source code you intend to keep, reconcile those separately rather than discarding them.

## Quick start (macOS)

```bash
git clone git@github.com:mschemerii/meeting-to-action-assistant.git
cd meeting-to-action-assistant
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m meeting_to_action
```

Run tests with `python -m pytest`.

### First launch

1. Open **Configuration**. The default database path is `<repository>/data/meeting_to_action.sqlite3`.
2. Select **Initialize / Check Schema** to create the SQLite database and all ten current tables.
3. Select **Test Database** to verify schema, integrity, foreign keys, and write access.
4. Start LM Studio or llama.cpp with its OpenAI-compatible server running locally. Enter the local `/v1` URL and optional model ID, then select **Test LLM Response**.
5. Select **Save Configuration** to preserve paths and model settings between runs.

A successful LLM check means the configured model returned nonempty text to a simple test prompt, not that its decision-extraction quality has been validated. Tests use a simulated local LLM and do not download model weights.

## Local llama.cpp and model setup (Week 4)

The application is **local-first**: the SQLite database, copied llama.cpp executable, and GGUF weights are now organized under the **local repository checkout** in `data/`, `runtime/llama.cpp/`, and `models/`. These assets are excluded from Git. A binary copied from Homebrew may still dynamically link to Homebrew libraries; this folder layout does not guarantee full portability.

If you already downloaded the models and installed llama.cpp, copy those existing files without overwriting anything:

```bash
bash scripts/migrate_local_assets.sh
```

If you need to install or download missing components instead, run `bash scripts/setup_local_runtime.sh`. It installs `llama.cpp` via Homebrew (if absent), downloads **both** GGUF models from Unsloth/Hugging Face, and verifies their SHA-256 hashes:

- `Qwen3.5-0.8B-UD-Q4_K_XL.gguf` (~559 MB) — baseline.
- `Qwen3.5-4B-Q4_K_M.gguf` (~2.74 GB) — comparison candidate.

In the desktop **Configuration** screen, use **Refresh Local Files**, select **Start llama.cpp**, and then **Test LLM Response**. Managed llama.cpp uses localhost port **8080** (`http://127.0.0.1:8080/v1`). This avoids accidentally testing an unrelated model already running through LM Studio on port 1234. The app can stop only the llama.cpp process it started; it never terminates an externally started server. For a different model, select its GGUF, stop the managed server, and start again.

A successful health check proves that the model responded to a prompt; it is **not** an extraction-accuracy measurement. The model comparison must be executed separately.


### Existing local assets migration

From the local repository folder, with the Week 4 branch checked out:

```bash
bash scripts/migrate_local_assets.sh
```

This copies the two previously downloaded GGUFs from macOS Application Support, the existing SQLite database, and the Homebrew `llama-server` binary into the local checkout. Existing destinations are never overwritten. The script leaves all original files in place.

The Configuration screen migrates old **default** paths to the repository-local locations. If you deliberately selected a custom path, it remains unchanged; choose the new location manually and click Save Configuration. Database data must be copied before initializing at the new path.

**Portability limitation:** `otool -L runtime/llama.cpp/llama-server` reveals linked libraries. A copied Homebrew binary may still depend on libraries under `/opt/homebrew`; merely copying the binary doesn't make it standalone.

### Local evaluation notebooks

- `notebooks/milestone1_local_baseline.ipynb`: runs the original four-transcript baseline with the local 0.8B model.
- `notebooks/week4_model_comparison.ipynb`: runs 0.8B and 4B sequentially through llama.cpp, using the same frozen ground truth, prompt, validator, temperature and exact-evidence scorer.
- Original Colab notebook remains an earlier standalone research artifact; the executable local baseline is provided above.

Install JupyterLab separately in the activated Python environment when you want to run the experiments:

```bash
python -m pip install jupyterlab
python -m jupyter lab
```

The notebook reads GGUF and llama-server from the local repository folders, and produces JSON records with actual model responses, precision, recall, F1, evidence validity, matched-owner accuracy, and runtime. No results are included before local execution. The four examples are too limited for generalizable findings; a larger frozen evaluation set belongs to later milestones.

### Managed model startup and response test

In **Configuration**, first select the project-local `llama-server` executable and desired GGUF, then click **Start llama.cpp**. The app polls the server's health and model list, and enables **Test LLM Response** only after the intended model is ready. If the app reports that port **8080** is already occupied, stop the externally launched llama-server with **Ctrl+C** in its Terminal window before using the desktop Start button. The app intentionally never stops a server that it did not launch.

The short health-check completion requests `chat_template_kwargs: {"enable_thinking": false}` (and `reasoning_effort: "none"`), avoiding a Qwen reasoning-only output. This is a responsiveness check, **not** a scored extraction evaluation. The Week 4 model-comparison notebooks use the same non-thinking setting for both models.

### Week 4 acceptance status

- Private GitHub project and Python 3.12 package: implemented.
- PySide6 navigation, TXT preview and local Configuration section: implemented.
- SQLite schema and health checks: implemented.
- Local llama.cpp/model discovery, installation script, managed start/stop: implemented; actual Mac runtime must be validated.
- Comparison notebook for 0.8B vs 4B: implemented; **actual scores pending local experiment**.
- Tests: GitHub Actions runs on the branch; macOS GUI/manual model validation still required.
- TXT/DOCX/PDF extraction, RAG, and action completion: later weeks, not Week 4.

## Current baseline

The Week 3 and Milestone 1 notebooks use four synthetic transcripts, exact-evidence matching and precision/recall/F1 metrics. Demonstration metrics are **not measured model performance**. Real Qwen3.5-0.8B inference must be executed before making empirical performance claims. Place the existing notebooks in `notebooks/`; do not rewrite their experimental definitions.

## Project layout

- `src/meeting_to_action/`: installable application package and desktop shell.
- `data/`, `models/`, `runtime/llama.cpp/`: local database, GGUF models, and llama-server executable (not tracked by Git).
- `tests/`: reproducible software tests.
- `notebooks/`: baseline and future evaluation experiments.
- `docs/`: methods, architecture and the SQLite table definitions (see `docs/database.md`).

## Planned milestones

- **Week 5:** TXT/DOCX/PDF ingestion, local model extraction, evidence validation, SQLite persistence.
- **Week 6:** local embeddings, retrieval and evidence-supported historical questions.
- **Week 7:** action-completion controls and integration.
- **Week 8:** final evaluation, documentation and submission.

## Privacy and reproducibility

The repository is private. Do not commit customer transcripts, personal information, model weights, database files, API keys, or generated experimental output with sensitive content. No open-source license is granted. The application runs locally; GitHub is used for version control and review.

## Technical constraints

Python 3.12, PySide6, pytest, local inference through an OpenAI-compatible llama.cpp or LM Studio server. No cloud inference, live meeting recording, authentication, or deployment services are required for the capstone.
