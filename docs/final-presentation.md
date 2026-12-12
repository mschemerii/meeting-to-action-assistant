# Final presentation and demonstration

Michael Schemer | Maryville University | DSCI 598 | December 2026

Proposed duration: approximately 10–12 minutes; adjust to the instructor's actual requirement.

## Slide 1 — Meeting-to-Action Assistant (30 seconds)
Local AI for evidence-grounded meeting intelligence.
Speaker: Meetings generate commitments, but their transcripts are difficult to turn into reliable operational records. This project investigates the reliability of local models and demonstrates a working desktop assistant.

## Slide 2 — Problem and research question (60 seconds)
- Confirmed decisions versus proposals
- Accepted commitments versus routine discussion
- Evidence, ownership and accountability
Speaker: The research question is how accurately a local LLM identifies confirmed decisions and actionable commitments, especially when ambiguous or implied.

## Slide 3 — Architecture (60 seconds)
Transcript → local Qwen extraction → validation → SQLite → desktop tasks and reports.
Historical search → lexical or BGE dense retrieval → local Qwen → cited quotations.
Speaker: The system separates uncertain model interpretation from deterministic task tracking. Models and transcripts stay local. BGE starts only when dense search needs it.

## Slide 4 — Dataset and methodology (60 seconds)
24 synthetic meetings; 6 development; 18 candidate held-out; 26 tracked tasks; 14 historical questions. Structural and evidence checks, exact matching, separate semantic review, task event replay.
Speaker: The corpus is longitudinal and scripted. Reference labels are excluded from inference. Literal evidence validity is not semantic accuracy.

## Slide 5 — Extraction findings (60 seconds)
Development semantic F1 1.000 on four reused Week 5 cases; not independent validation. Reported larger held-out strict F1 0.0962; provisional semantic F1 0.4112. False positives remain a concern.
Speaker: The larger result is a previously reported observation whose raw files and final human adjudication are not available in the accessible repository. It is not a verified final accuracy claim. The contrast shows why small development benchmarks are insufficient.

## Slide 6 — Retrieval results (60 seconds)
Lexical recall@5 52.78%; dense 29.86%. Retrieval latency 23.34 ms versus 263.20 ms. 28/28 executions; literal citations 15/15 and 12/12.
Speaker: Lexical was stronger in the tested corpus. Dense remains optional. The new run was not semantically adjudicated; valid quotations can still be irrelevant.

## Slide 7 — Live demonstration (3–4 minutes)
Use a disposable demo database, not production or the original supplied file. Have a short transcript available and open the GUI before recording.
1. Show Configuration and Test LLM Response; identify local models.
2. Import and process the short transcript; inspect one extracted action and its original evidence. If the model misses an action, explain the limitation rather than fabricate a result.
3. Create a project/sprint and parent task or show existing seeded records; add a subtask, progress and next step.
4. Search “What tasks are assigned to Michael?” and show deterministic records. Select lexical or dense for a transcript question and show citations; acknowledge incomplete answers if present.
5. Generate a sprint or daily report and export CSV/PDF. Explain separate parent/subtask counts.
6. Quit and optionally show lsof -nP -iTCP:8080 -iTCP:8081 -sTCP:LISTEN returning no owned listeners.
Fallback: use previously captured genuine screenshots and exports if live inference fails; disclose the fallback.

## Slide 8 — Validation and privacy (60 seconds)
142/142 automated regression tests; 8/8 prioritized corrective desktop scenarios; 28/28 managed historical question executions. Local inference; user review; explicit status changes.
Speaker: Initial desktop acceptance identified real defects. Corrective checks passed, but the full original 55-case plan was not rerun. New installation scripts still require verification.

## Slide 9 — Limitations and conclusion (60 seconds)
Synthetic corpus, limited model comparison, provisional semantic judgments, incomplete cross-meeting reasoning, no production generalization. Future: independent data, human adjudicators, hybrid retrieval.
Speaker: The contribution is a functioning, auditable local assistant that supports human review. It is not a fully autonomous meeting interpreter.

## Recording checklist
Use synthetic data only. Hide unrelated desktop information, confirm audio and readability, and keep within the instructor's time limit. Do not disclose private repository credentials. Verify the actual submission instructions before uploading.
