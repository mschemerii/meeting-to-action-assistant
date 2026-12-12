# Data and SQLite — DSCI 598

The working database is `data/meeting_to_action.sqlite3`. It is local and **ignored by Git**. The desktop Configuration screen initializes the schema and checks integrity and write access.

## Implemented persistence (Weeks 5–7)

The Week 4 SQLite foundation was extended through an additive **schema v1 → v2 migration** that preserves existing data and adds meeting-processing metadata. The Week 5 pipeline supports transcript import, SHA-256 duplicate detection, structured extraction persistence, evidence offsets, associated owners and deadlines, processing status, and errors. The app reads stored meetings and action items after reopening. Database initialization, transactional writes, and import/error behavior are covered by automated tests.

Accepted source formats are UTF-8 TXT, DOCX, and selectable-text PDF. Scanned PDFs are not OCR-processed. The historical Week 5–7 extraction limit was 24,000 characters. Week 8 adds overlapping segmentation for longer transcripts; see the technical guide.

## Committed synthetic evaluation data

- `week5_labeled_examples.json`: four manually labeled, **synthetic** meeting transcripts used as reference annotations.
- `week5_baseline_predictions.json`: actual, preserved initial Week 5 Qwen3.5-4B predictions.
- `week5_baseline_adjudication.json`: explicit human-reviewed equivalence mappings for the initial Week 5 run.

These files are research fixtures, not private meeting transcripts. The preserved initial semantic score is **F1 = 0.750** (6 true positives, 3 false positives, 1 false negative). Two subsequent local experimental runs yielded **0.833** and **0.727** F1, respectively; their results were reviewed in the project, but the later predictions are not committed as reference baselines here.

Running `python scripts/run_week5_evaluation.py` from the repository root writes new, isolated result directories under `results/week5/` (ignored by Git). Do not overwrite the preserved reference predictions or claim automatic text matching is semantic scoring. See [Week 5 methodology](../docs/week5.md).

## Safeguards

Keep real transcripts, meeting information, SQLite files, database exports, and potentially sensitive results out of Git. Back up a working database before migration or repair; do not replace it with an empty one.

See [database design](../docs/database.md) and [project status](../README.md).

## Week 7

Existing action tables now support atomic status changes, notes, completion timestamps and history. Unique exact commitment matches retain status during reprocessing; ambiguous tracked replacements are refused. No new schema migration was required. The final Week 5 development benchmark and Week 6 RAG fixtures are documented in the root README. The final notebook exercised persistence and action management; comprehensive desktop GUI regression is not independently verified.

## Week 8

The desktop schema is now v5, with projects, sprints, task hierarchy, progress and assignment/detail audit events. The 24-meeting synthetic longitudinal corpus can be generated using `scripts/generate_week8_dataset.py`; a draft is not equivalent to the separately reviewed/frozen corpus. See the root README for safe setup of a supplied, synthetic demonstration or empty SQLite database. The student reported 142 passing regression tests and eight targeted desktop checks; the new installation scripts have not been locally verified.

## Final notebook benchmark fixtures

- [Development extraction](week5_labeled_examples.json): four meetings, seven reference items.
- [Challenge extraction](challenge_labeled_examples.json): six meetings, nine reference items; exact fixture from the final notebook, unchanged.
- [Historical search](week6_rag_examples.json): six meetings, twelve questions.

See [benchmark records](../benchmarks/README.md) for archived evaluation outputs and the process for preserving new runs.
