# DSCI 598 — Week 5: transcript ingestion and extraction

**Project:** Meeting-to-Action Assistant  
**Student:** Michael Schemer  
**Scope:** Local desktop extraction; Week 6 RAG and Week 7 action tracking remain excluded.

## Implementation

- Import TXT (UTF-8), DOCX (paragraphs and tables), and selectable-text PDF.
- Original extracted text is stored in SQLite; source filename, timestamp, content SHA-256, and unique ID are recorded.
- Duplicate source content resolves to the previously imported meeting rather than inserting a second record.
- Existing SQLite schema v1 migrates additively to v2 with `meeting_processing` metadata.
- The existing PySide6 Meetings screen imports, lists, selects, processes, and displays meetings.
- The Action Items screen lists owners and stated deadlines; double-click selects supporting evidence in the original transcript.
- Inference runs on a background QThread through the existing app-managed llama.cpp server.
- The configured model remains user-selectable. Select `models/Qwen3.5-4B-Q4_K_M.gguf` in Configuration and relaunch for Week 5.
- Only localhost HTTP requests are allowed. No cloud LLM, vector retrieval, or external integrations.

## Evidence and accuracy rules

The prompt requires distinct arrays for confirmed decisions, accepted action items, actual blockers, and unresolved questions.
Action owners and due dates may be `null`; deadlines retain the quoted relative phrase (for example, "Friday" or "next week") rather than an invented calendar date.

Schema checks reject missing or unexpected fields. Quotation checks accept insignificant whitespace differences and an unnecessary speaker prefix while retaining actual transcript character offsets. Items with invalid evidence are rejected and reported as **partial**, not silently accepted. Structural validation does not prove that a quote entails the claimed commitment. Human review is required for semantic correctness.

Large source documents over 24,000 extracted characters are rejected at processing time rather than silently truncated. OCR/scanned PDFs are not supported. PDF extraction cannot preserve original visual page layout. Sensitive transcripts and database records are excluded from Git.

## Testing

Install dependencies after switching to the feature branch:

```bash
python3.12 -m pip install -e ".[dev]"
python -m pytest -q
bash scripts/start_app.sh
```

Test with TXT, DOCX, text-PDF, empty files, malformed documents, duplicate imports, and app restart. Check that migration preserves prior records, that existing model readiness works, and that selecting an action highlights its quoted source text.

## Actual local evaluation (not yet run for Week 5)

The `data/week5_labeled_examples.json` fixture contains four manually labeled **synthetic** meetings illustrating accepted work, suggested decisions, unaccepted requests, missing assignments, ambiguous deadlines, blockers, and unanswered/answered questions. No predicted model outcomes are included.

With the managed Qwen3.5-4B server already running in the app and its model selected:

```bash
python scripts/run_week5_evaluation.py
```

The runner saves **actual** predictions and metrics into ignored `results/week5/` files. Evaluate each prediction against reference annotations before making semantic-accuracy claims. The report includes exact normalized item-text precision/recall/F1, source-quotation validity, model-response schema compliance, and owner accuracy on exact-text-matched actions. These automatic exact-text metrics are **not** semantic item-level precision/recall/F1; report manual adjudication separately. Prior Week 4 strict F1 metrics are retained unchanged.

## Limitations / acceptance gate

This branch can be unit-tested in CI, but CI has no private GGUF weights, Apple Metal, or local managed llama-server. Therefore live inference, macOS launch, semantic item scoring, and restart acceptance must be confirmed on the user's Mac before merging. Do not describe Week 5 as fully accepted until those checks pass.

No PR auto-merge. Keep `main` and local database untouched until explicit approval.
