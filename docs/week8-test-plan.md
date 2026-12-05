# Week 8 — Comprehensive evaluation plan

Target submission: December 13, 2026.

| Area | Procedure and evidence |
|---|---|
| Extraction | Freeze model/configuration; run original and held-out labeled transcripts; report precision, recall, F1, schema/evidence and owner/deadline accuracy separately. |
| RAG | Run Week 6 benchmark with lexical and local embedding retrieval; compare retrieval recall and citation validity; independently adjudicate answers. |
| Security | Synthetic prompt-injection and unsupported-answer fixtures; verify local-only endpoints and evidence grounding. |
| Lifecycle | Exercise completion/reopening, timestamps, notes, duplicate requests, persistence and reprocessing conflicts. |
| Database | Test fresh initialization, existing schema migration, rollback and concurrent writes using temporary databases. |
| Runtime | Test startup failures, occupied ports, restart, unexpected exit, graceful/forced shutdown, Command-Q and active workers. |
| Desktop | Test import, navigation, filtering, error handling, responsiveness and accessibility on macOS. |
| Performance | Record hardware, model, latency, memory and repeat counts; distinguish cold/warm runs. |
| Final regression | Compile, run full pytest suite, execute live acceptance checklist and archive reproducible results. |

Record actual outputs, commit SHA, environment and failures. Correct defects without changing accepted evaluation labels; rerun affected tests. Do not commit private transcripts, databases, models or credentials. Obtain explicit approval before merge and final submission.
