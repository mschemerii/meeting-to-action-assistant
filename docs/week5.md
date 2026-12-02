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

## Actual local evaluation and refinement (November 27, 2026)

The `data/week5_labeled_examples.json` fixture contains four manually labeled **synthetic** meetings illustrating accepted work, suggested decisions, unaccepted requests, missing assignments, ambiguous deadlines, blockers, and unanswered/answered questions. The original real model predictions are preserved separately in `data/week5_baseline_predictions.json`, alongside human-reviewed index mappings in `data/week5_baseline_adjudication.json`.

With the managed Qwen3.5-4B server already running in the app and its model selected:

```bash
python scripts/run_week5_evaluation.py
```

The runner saves **actual** predictions and metrics into a new unique directory under ignored `results/week5/` on every run, so historical runs are never overwritten. Evaluate each prediction against reference annotations before making semantic-accuracy claims. The report includes exact normalized item-text precision/recall/F1, source-quotation validity, model-response schema compliance, and owner accuracy on exact-text-matched actions. These automatic exact-text metrics are **not** semantic item-level precision/recall/F1; report manual adjudication separately. Prior Week 4 strict F1 metrics are retained unchanged. For independent manual semantic precision/recall/F1, the evaluator requires an explicit adjudication file; no model judges itself.

## Limitations / acceptance gate

This branch can be unit-tested in CI, but CI has no private GGUF weights, Apple Metal, or local managed llama-server. Therefore live inference, macOS launch, semantic item scoring, and restart acceptance must be confirmed on the user's Mac before merging. Do not describe Week 5 as fully accepted until those checks pass.

No PR auto-merge. Keep `main` and local database untouched until explicit approval.

## Pre-refinement benchmark and semantic adjudication

The actual Qwen3.5-4B run reported by the student on November 27, 2026 produced
9 evidence-backed predictions across the four synthetic transcripts, with 4/4
schema-valid responses. The original automated text-matching results remain
**precision 0.0, recall 0.0, F1 0.0**, because no predicted item description
matched its reference description exactly after case/whitespace normalization.
All 9/9 evidence substrings were valid. Those values do **not** measure whether
the items' meanings match.

A subsequent manual comparison, recorded as explicit index pairs rather than
inferred automatically, yielded 6 semantic true positives, 3 false positives,
1 false negative: **precision 0.6667, recall 0.8571, F1 0.7500**. Category
F1: decisions 0.80; action items 0.80; blockers 1.00; unresolved questions 0.50.
Owner and relative deadline attribution were both 2/2 among matched actions.
This is a small, manually reviewed synthetic dataset, not a generalizable
real-world performance estimate.

To reproduce both scores from the preserved baseline without running an LLM:

```bash
python -m meeting_to_action.evaluation \
  data/week5_labeled_examples.json \
  data/week5_baseline_predictions.json \
  data/week5_baseline_adjudication.json
```

The two scoring methods remain separate: `overall_item_text_matching` and
`human_semantic_matching`. A new set of model predictions must get its **own**
manual adjudication before semantic metrics may be reported. The prior baseline
predictions and judgments must not be reused to score new model output.

The refined prompt directly addresses: no action without accepted assignment,
no "team" as a named owner, no new decision inferred from work already done,
unanswered acceptance requests remaining open, and no invented question about
a specific date when a relative deadline was agreed. Subsequent measured results appear in the final benchmark below.

## WK5-04 follow-up (historical prompt revision)

A second local evaluation produced 5 semantic true positives, 0 false
positives, and 2 false negatives (semantic F1 0.8333). Both omissions
were in WK5-04: the explicit $5,000 finance approval and Chris's
first-person promise to run the review next week. The model correctly
excluded the completed draft and an invented open question about an
exact review date.

The next prompt revision instructs the model to classify each statement
independently, preserving a confirmed approval and a future commitment
even when completed work appears nearby. An offline, mocked regression
test verifies that the unchanged validation path accepts both WK5-04
ground-truth items. **That test does not demonstrate real-model accuracy.**
The subsequent local runs and final acceptance are documented below.

## Final benchmark — December 2, 2026

Local run `run_20261202T072247Z_s0hnfaal`, Qwen3.5-4B-Q4_K_M.gguf, extraction revision 27c537c (also included in Week 6 revision 9c8838a). Student reported 68/68 tests passed on the Week 6 branch and a successful live run. On the four reused synthetic transcripts, assistant review found 7 TP, 0 FP, 0 FN after deterministic corrections: precision, recall, F1, all category F1 values, owner accuracy (2/2), deadline accuracy (2/2), evidence validity (7/7) and schema compliance (4/4) were 1.000. Strict normalized-text F1 remains 0.000. The student confirmed the semantic index mappings on December 2, 2026. No independent held-out test was performed.

The raw model returned nine items. The pipeline removed an unaccepted group request, recovered a literal relative deadline, and removed an unsupported scheduling question. The final result measures the combined model and deterministic checks, not the model alone. The original model output and corrections are preserved separately. The archived JSON reproduces the uploaded files' content (not a byte-for-byte archival guarantee).

Reproduce scoring offline:

```bash
python -m meeting_to_action.evaluation data/week5_labeled_examples.json data/week5_final_predictions.json data/week5_final_adjudication.json
```

See `data/week5_final_correction_audit.json` for the three transformations. The earlier benchmark and its labels are unchanged. This is a development benchmark, not evidence of generalization. On December 2, 2026, the student confirmed all desktop acceptance checks passed, including TXT/DOCX/PDF imports, duplicate and malformed inputs, local inference, evidence navigation, database migration, persistence after restart, and Week 5 branch tests, and explicitly authorized merging PR #5. These checks are student-reported, not independently rerun by the repository editor.
