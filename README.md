# Meeting-to-Action Assistant

**Maryville University — DSCI 598 Capstone Project**  
**Student:** Michael Schemer  
**Final submission:** December 13, 2026

A local-first desktop prototype for converting meeting transcripts into evidence-supported operational briefs. The planned application will import TXT, DOCX, and text-based PDF files; identify confirmed decisions, action items, owners, blockers and unresolved questions; retrieve historical meeting context with RAG; and track action-item completion.

## Week 4 scope

Week 4 establishes the private source repository, a Python 3.12 environment, a minimal PySide6 macOS desktop window, and a runnable pytest smoke test. The window has three navigation views: **Meetings**, **Action Items**, and **Search History**. These views are scaffolding only: they do not yet process transcripts, call a model, persist records, or search history.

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

## Current baseline

The Week 3 and Milestone 1 notebooks use four synthetic transcripts, exact-evidence matching and precision/recall/F1 metrics. Demonstration metrics are **not measured model performance**. Real Qwen3.5-0.8B inference must be executed before making empirical performance claims. Place the existing notebooks in `notebooks/`; do not rewrite their experimental definitions.

## Project layout

- `src/meeting_to_action/`: installable application package and desktop shell.
- `tests/`: reproducible software tests.
- `notebooks/`: baseline and future evaluation experiments.
- `docs/`: methods and architectural decisions.

## Planned milestones

- **Week 5:** TXT/DOCX/PDF ingestion, local model extraction, evidence validation, SQLite persistence.
- **Week 6:** local embeddings, retrieval and evidence-supported historical questions.
- **Week 7:** action-completion controls and integration.
- **Week 8:** final evaluation, documentation and submission.

## Privacy and reproducibility

The repository is private. Do not commit customer transcripts, personal information, model weights, database files, API keys, or generated experimental output with sensitive content. No open-source license is granted. The application runs locally; GitHub is used for version control and review.

## Technical constraints

Python 3.12, PySide6, pytest, local inference through an OpenAI-compatible llama.cpp or LM Studio server. No cloud inference, live meeting recording, authentication, or deployment services are required for the capstone.
