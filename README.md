# Meeting-to-Action Assistant

**Maryville University — DSCI 598 Capstone Project**  
**Student:** Michael Schemer  
**Final submission:** December 13, 2026

A local-first desktop prototype for converting meeting transcripts into evidence-supported operational briefs. The planned application will import TXT, DOCX, and text-based PDF files; identify confirmed decisions, action items, owners, blockers and unresolved questions; retrieve historical meeting context with RAG; and track action-item completion.

## Week 4 scope

Week 4 establishes the private source repository, a Python 3.12 environment, a minimal PySide6 macOS desktop window, and a runnable pytest smoke test. The desktop now has four views: **Meetings**, **Action Items**, **Search History**, and **Configuration**. Meetings offers a read-only TXT preview; Action Items displays database counts; Configuration can initialize or test the SQLite database, configure a localhost LLM, test a real model response, and save local settings. Extraction, RAG search, and completion updates are still future milestones.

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

1. Open **Configuration** and choose a database path (the default is under your local user application-data directory).
2. Select **Initialize / Check Schema** to create the SQLite database and all ten current tables.
3. Select **Test Database** to verify schema, integrity, foreign keys, and write access.
4. Start LM Studio or llama.cpp with its OpenAI-compatible server running locally. Enter the local `/v1` URL and optional model ID, then select **Test LLM Response**.
5. Select **Save Configuration** to preserve paths and model settings between runs.

A successful LLM check means the configured model returned nonempty text to a simple test prompt, not that its decision-extraction quality has been validated. Tests use a simulated local LLM and do not download model weights.

## Local llama.cpp and model setup (Week 4)

The application is **local-first**: the SQLite database lives in your macOS application-data folder; llama.cpp is installed on the Mac; and GGUF weights live under `~/Library/Application Support/Meeting-to-Action Assistant/models/`. GitHub holds source and reproducible notebooks, **not** model weights or databases.

Run the setup script deliberately on your Mac:

```bash
bash scripts/setup_local_runtime.sh
```

It installs `llama.cpp` via Homebrew (if absent), downloads **both** GGUF models from Unsloth/Hugging Face, and verifies their SHA-256 hashes:

- `Qwen3.5-0.8B-UD-Q4_K_XL.gguf` (~559 MB) — baseline.
- `Qwen3.5-4B-Q4_K_M.gguf` (~2.74 GB) — comparison candidate.

In the desktop **Configuration** screen, use **Refresh Local Files**, select **Start llama.cpp**, and then **Test LLM Response**. Managed llama.cpp uses localhost port **8080** (`http://127.0.0.1:8080/v1`). This avoids accidentally testing an unrelated model already running through LM Studio on port 1234. The app can stop only the llama.cpp process it started; it never terminates an externally started server. For a different model, select its GGUF, stop the managed server, and start again.

A successful health check proves that the model responded to a prompt; it is **not** an extraction-accuracy measurement. The model comparison must be executed separately.

### Local evaluation notebooks

- `notebooks/milestone1_local_baseline.ipynb`: runs the original four-transcript baseline with the local 0.8B model.
- `notebooks/week4_model_comparison.ipynb`: runs 0.8B and 4B sequentially through llama.cpp, using the same frozen ground truth, prompt, validator, temperature and exact-evidence scorer.
- Original Colab notebook remains an earlier standalone research artifact; the executable local baseline is provided above.

Install JupyterLab separately in the activated Python environment when you want to run the experiments:

```bash
python -m pip install jupyterlab
python -m jupyter lab
```

The notebook produces JSON records with actual model responses, precision, recall, F1, evidence validity, matched-owner accuracy, and runtime. No results are included before local execution. The four examples are too limited for generalizable findings; a larger frozen evaluation set belongs to later milestones.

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
