# Week 8 — Final implementation and evaluation

Michael Schemer | DSCI 598 | Maryville University

## Verified baseline

On December 6, 2026, the local macOS environment reported Python 3.12.12, successful compilation, and 90 passing tests in 1.94 seconds at commit a352071. The preceding baseline was 75 passing tests in 1.16 seconds. These are automated regression results, not model accuracy measurements.

## Implementation

The existing PySide6, SQLite and local llama.cpp architecture is retained. Week 8 adds task hierarchies, independent status and progress tracking, project and sprint assignments, historical reporting, dashboard and export controls, meeting deletion safeguards and segmented extraction. Schema migrations preserve existing identifiers and evidence. Review and test these features on a disposable database before using real data.

Long meetings use overlapping character windows with absolute evidence offsets. Deduplication is deliberately conservative. Cross-segment cancellation, acceptance and resolution remain limitations requiring review.

## Dataset

The locally generated synthetic Atlas dataset contains 24 transcripts (20 standups and four planning meetings), 93,817 spoken words, 743 meeting minutes, 26 tracked tasks and 14 historical questions. Six meetings are development fixtures; 18 are candidate held-out fixtures. The scripted longitudinal corpus is not independent real-world validation.

## Evaluation procedure

Run from the repository root in the activated Python environment:

    python -m compileall -q src tests scripts
    python -m pytest -q
    python scripts/run_week8_evaluation.py validate data/week8_synthetic

Close the desktop application before running managed evaluation. The runner starts its own configured local llama.cpp server, verifies a completion, and shuts down its own process. Use --external-server only if intentionally using an already running local endpoint. Run development extraction with a fresh output directory:

    python scripts/run_week8_evaluation.py extract data/week8_synthetic results/week8/development_schema01 --split development

Review the entire corpus and annotations against the original dialogue, including negative examples, cross-meeting status transitions, reporting expectations and evidence offsets. Record any corrections. Only after review, run:

    python scripts/run_week8_evaluation.py freeze data/week8_synthetic --reviewer "Michael Schemer" --notes "REPLACE WITH ACTUAL REVIEW NOTES"

Do not freeze unreviewed labels. Once frozen, do not tune against the held-out cases.

    python scripts/run_week8_evaluation.py extract data/week8_synthetic results/week8/heldout --split heldout_draft
    python scripts/run_week8_evaluation.py rag data/week8_synthetic results/week8/rag --split heldout_draft

For dense retrieval, supply the actual local embedding endpoint and advertised model using --embedding-url and --embedding-model. Use a new output directory for each run. The RAG evaluation uses the complete longitudinal corpus; report its scope separately from held-out extraction.

Copy semantic_review_template.json to a new review file, then replace each null with manually adjudicated one-to-one index pairs [prediction_index, reference_index]. Use [] only when no pairs match. Score with:

    python scripts/run_week8_evaluation.py score results/week8/heldout results/week8/heldout/semantic_review.json

Review historical answers separately against the expected answers. Literal citation validity does not establish relevance or correctness.

## Desktop acceptance checklist

- [ ] Back up the existing SQLite database; verify migration on a copy.
- [ ] Import and process a short and a long synthetic transcript.
- [ ] Verify evidence navigation and historical search.
- [ ] Create and edit a manual parent task and subtasks.
- [ ] Set independent owners and deadlines; verify status history and progress notes.
- [ ] Verify completion confirmation, override and reopening.
- [ ] Assign projects and sprints; verify filters and carryover.
- [ ] Compare daily, weekly, sprint and custom reports with actual recorded database events.
- [ ] Verify CSV, Markdown, PDF and clipboard exports.
- [ ] Confirm meeting deletion preview and protection of manually managed tasks.
- [ ] Restart and verify persistence.
- [ ] Test missing runtime/model, occupied port, server termination and Command-Q.
- [ ] Test shutdown during active background work.
- [ ] Record actual startup/shutdown time and memory/CPU/GPU observations.
- [ ] Re-run compilation and regression after corrections.

## Development validation baseline and remediation

The user-reported macOS run at commit 188d940 passed 100 automated tests in 1.21 seconds. The six-meeting headless development run processed all six meetings successfully, with 53/53 retained evidence quotations valid, 3/6 meetings passing the legacy combined validation metric, exact-text F1 0.000, five short meetings averaging 6.49 seconds and one long meeting taking 46.49 seconds. These figures are baseline observations, not held-out scores or semantic accuracy.

The extraction revision requests a JSON Schema through llama.cpp's JSON-object response format, validates all required fields independently of quotation matching, and permits at most one corrective generation per segment. Raw attempts, errors, selected attempt and validation diagnostics are recorded. The prompt distinguishes operational commitments and unresolved issues from routine dialogue. No reference annotations are supplied to inference.

Compare first_pass_validation and final_validation, including structural_compliance_by_meeting, JSON compliance by segment, raw evidence validity and retry_audit. The legacy schema_compliance metric remains for comparison and combines structure and evidence rejection; retained evidence_validity alone does not measure rejected quotations. An empty structurally valid output is not evidence of semantic accuracy. Review actual prediction/reference pairs and record semantic scores before deciding whether the revision improved extraction. No new model-performance results are claimed until the new local run completes. Preserve all earlier outputs.

## Observed schema-remediation development run

At commit eb16045, the user reported 112 passing tests in 1.16 seconds and successful managed inference for all six development meetings. First-pass and selected-response JSON and structural compliance were 13/13 segments and structural compliance was 6/6 meetings. Raw evidence validity was 42/44 (95.45%) before and after retries; retained evidence validity was 42/42. Two segments were retried, with 15 total attempts and four attempts containing validation errors. Legacy combined compliance improved from 3/6 to 4/6. Exact normalized-text F1 improved from 0.000 to 0.0339 (one match, 40 unmatched unique prediction texts, 17 unmatched reference texts). Short-meeting mean latency was 7.31 seconds and long-meeting latency was 42.89 seconds. The matched action's owner was correct (1/1), which is insufficient to characterize general owner accuracy.

Unique prediction counts changed from 51 to 41, including unresolved questions from 27 to 20 versus two reference questions. This is reduced extraction volume, not established semantic precision improvement. Semantic adjudication and inspection of the rejected evidence are required before further tuning or held-out evaluation. These are user-reported local development results, not independent held-out results.

## Observed batched-verification development run

At commit e1340c0, macOS reported 129 passing regression tests in 1.25 seconds and six successful development meetings. JSON and structural compliance remained 13/13 segments and 6/6 meetings. Raw evidence validity remained 42/44; retained evidence validity was 33/33. Legacy combined validation was 5/6. Exact-text F1 was 0.0800, with 32 unique predicted texts. The short-meeting mean fell from 9.40 to 8.46 seconds and the long-meeting time from 84.11 to 68.12 seconds (19.0% reduction); total meeting processing time fell from 131.10 to 110.41 seconds. The displayed progress completed at 6/6 without visible wrapping in the supplied terminal excerpt.

Aggregate counts match the preceding semantic run; this does not prove identical predictions or preserved semantic recall. Inspect the saved predictions and review audits before assigning semantic scores. Further precision improvement was not demonstrated by the aggregate results. The held-out set remains untouched.

## Results pending

Held-out precision/recall/F1, owner/deadline accuracy, semantic duplicate and unsupported commitment rates, RAG answer correctness, report comparison against the synthetic task ledger, live performance and desktop acceptance are not yet measured. Do not substitute the historical four-transcript development score of 1.000 for independent evaluation.

Final pull request, merge and academic submission require the student's explicit action.


## December 9 — Comparative RAG evaluation

The archived rag_comparison01 run compared lexical cosine and local embeddings over the same 14 questions, using the complete 24-meeting synthetic longitudinal corpus. The original aggregate summary and saved predictions were inspected. At commit dd426a0, the student reported 134 passing tests and reconstructed the earlier lexical summary without rerunning inference. The comparison yielded:

| Metric | Lexical | Dense |
|---|---:|---:|
| Attempted questions | 14 | 14 |
| Successful processing | 14 | 13 |
| Recall@5 (answerable cases with recorded recall) | 52.78% (12) | 29.55% (11) |
| Mean retrieval latency | 23.36 ms | 285.17 ms |
| Mean answer inference latency | 1.27 s | 1.11 s |
| Literal citation validity | 14/14 | 10/10 |
| Correct abstentions on unsupported questions | 1/2 | 2/2 |
| Strict AI-assisted semantic answer accuracy | 6/14 (42.86%) | 4/14 (28.57%) |
| Partial answers | 4 | 3 |
| Incorrect non-partial answers | 4 | 6 |
| Processing errors | 0 | 1 |

The semantic rubric requires the full expected meaning supported by the selected quotation and its cited speaker context, or a correct abstention. Partial answers and processing failures receive no credit; extra accurate but irrelevant context does not negate a complete answer. The 28-case review is AI-assisted and requires student confirmation; it is not independently human-validated. Speaker context was used for first-person commitments where the answer quotation omitted the speaker. The dense cross-03 case failed with malformed JSON during generation. Treating the missing recall value as zero yields 27.08% end-to-end dense recall over 12 answerable cases; this is a conservative failure-adjusted measure, not measured retrieval-only recall.

Lexical retrieval was stronger on this corpus and configuration. Dense latency includes initial embedding-cache construction and is not a controlled warm-cache comparison. Neither method reliably answered multi-meeting questions in full. Literal citation validity does not establish semantic relevance or completeness. Keep lexical as default and dense optional; avoid broad claims of superiority beyond this synthetic corpus and configuration.

A bounded format-recovery revision (ca96de6, regression tests de01b7b) adds JSON schema constraints and one retry for malformed/truncated answer generation while retaining exact citation checks and explicit failure on persistent malformed output. The revised behavior requires local regression testing and a fresh comparative run; original results must be retained and identified as pre-correction. Do not treat a corrective rerun on the same corpus as independent validation.

    python -m pytest -q
    python scripts/run_week8_evaluation.py rag data/week8_synthetic_reviewed results/week8/rag_comparison02 --split heldout_draft --embedding-url http://127.0.0.1:8081/v1 --embedding-model local-embed-v1

Run with the separate local embedding server available and the desktop closed. The chat server is managed by the evaluation runner. No extraction tuning against held-out labels or merge is authorized.

## Managed dual-model CLI acceptance

At revision 5fc5bac the student reported 136 passing tests in 1.22 seconds and successful automatic startup and preflight of Qwen3.5-4B-Q4_K_M.gguf and bge-small-en-v1.5-q8_0.gguf using the --dense option. All 28 question runs completed without errors in approximately 36 seconds. Lexical/dense recall@5 was 52.78%/29.86% (12 answerable questions each); literal citation validity was 15/15 and 12/12; mean retrieval latency was 23.24/273.12 ms; mean inference latency was 1.229/1.114 s; abstentions were 2/4. These are user-reported terminal results from the same corpus, not independent validation. Semantic correctness and actual shutdown timings require review of the saved artifacts. CLI startup and readiness are verified; desktop integration and process cleanup acceptance remain separate tasks.

## Desktop runtime integration regression checkpoint

At revision 1d1ccb8 the student reported successful compilation, 139 passing tests in 1.20 seconds, automatic generation and embedding startup/preflight, and 28/28 successful question executions in 36 seconds (rag_managed02). Lexical/dense recall@5 remained 52.78%/29.86% over 12 answerable questions each. Literal citations were 15/15 and 12/12 valid; retrieval means were 23.34/263.20 ms and inference means 1.225/1.116 s. Abstentions were 2/4. Semantic correctness of this run and actual process shutdown require separate evidence. Desktop acceptance is pending. Freeze functionality during acceptance except for necessary defect corrections; use a disposable database and record actual outcomes for each acceptance case.

## Final corrective desktop acceptance — December 10, 2026

The student reported successful compilation and 142/142 automated tests in 1.53 seconds at revision 1815b25. After the initial desktop acceptance identified Qt dialog ownership, task visibility, retrieval and reporting defects, the student confirmed all eight prioritized corrective checks passed: project and sprint creation; parent and two subtasks; visible progress notes and next steps; Michael task assignment lookup; unsupported lunar mining question; persisted default retrieval selection; sprint report and CSV export; and application shutdown with both model servers stopped. This is student-reported acceptance evidence, not an independent rerun of all 55 original scenarios. The 139-test, 28-question managed RAG benchmark preceded the corrective desktop revision; its metrics must not be represented as a fresh evaluation of the final revision. Remaining limitations include general semantic question accuracy and unexecuted corrective scenarios outside the eight-check subset. Freeze implementation and proceed to academic deliverables; no merge or PR submission authorized.
