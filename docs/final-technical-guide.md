# Technical and operational guide

Michael Schemer | DSCI 598 | Maryville University | December 2026

## Architecture

PySide6 desktop → application services → SQLite and localhost llama.cpp. Python 3.12 implements ingestion, extraction, evidence validation, task management, history retrieval and reporting. Qwen3.5-4B-Q4_K_M generates structured meeting outcomes and extractive historical answers at port 8080; BGE-small-en-v1.5-Q8_0 produces vectors at port 8081 for optional dense retrieval. Lexical cosine requires no embedding model. Both endpoints are localhost only. No external inference service is required.

## Installation and operation

Follow the root README. The setup shell script installs or locates llama-server, checks executable availability and verifies the downloaded GGUF hashes. configure_installation.py selects an existing schema-v5 database, creates a new empty database or copies a separately supplied database using SQLite backup without overwriting the original. Its --verify-live flag runs both managed model probes and records process timings. On macOS, copied Homebrew binaries may depend on installed dylibs. The new installation utilities require local acceptance before distribution.

The GUI starts Qwen automatically, manages it through Qt and shares its server launch arguments with the CLI runtime. A dense search starts the embedding runtime on demand and stops it after the operation. CLI evaluation manages both servers with context managers. Only owned processes are terminated. Ports must be free before managed startup. On failure inspect the reported log, configured paths and model identifiers. Do not kill unrelated processes. A crash or forced OS termination is not equivalent to graceful shutdown.

## Data flow

1. Read UTF-8 TXT, DOCX or text-based PDF and compute content hash. Identical content is not imported twice.
2. Segment long text using overlapping character windows. Request structured JSON; validate structure, literal quotations and character offsets, then apply bounded semantic checks and reconcile segments.
3. Persist validated outcomes transactionally. Preserve existing tracked commitments when uniquely matched; refuse ambiguous replacement that risks losing tracked history.
4. Index transcript passages for lexical retrieval or cached dense vectors. Supply selected passages to Qwen, validate exact answer quotations and expose the source passages. A narrow explicit owner-assignment query instead reads recorded tasks directly.
5. Generate reports deterministically from database events. No LLM determines task counts or progress.

## Storage

Schema v5 contains meetings, meeting_processing, decisions, action_items, blockers, open_questions, evidence_spans, transcript_chunks, chunk_embeddings, projects, sprints, action_status_events, action_progress_notes, action_assignment_events, action_details_events and app_health. Foreign keys and transactional writes protect relationships. Source descriptions remain separate from audited tracked edits. A task has at most one parent level and independent status, owner and deadline. Parent completion with unfinished subtasks requires an explicit audited override. Deleting a meeting removes its transcript, evidence, chunks and associated outcomes, but preserves tracked tasks and their histories. Back up before migration; do not use the original supplied database for destructive demonstrations.

## Reporting and exports

Report date boundaries are UTC. The report engine reconstructs status, owner/deadline edits and assignment changes as of the requested cutoff, counts parents and subtasks separately and distinguishes actual progress from plans. Historical events predating auditing cannot be reconstructed. CSV exports contain the selected report task rows, not every narrative section. PDF, Markdown and clipboard preserve the narrative snapshot. The application does not send reports or change external systems.

## Evaluation and reproducibility

Use the exact reviewed/frozen corpus rather than a newly generated draft when reproducing Week 8 results. Generate a draft only for demonstrations or new research. The extraction runner accepts development or heldout_draft; the latter checks frozen file hashes. Reference annotations are kept out of inference. The reporting runner replays authored task events through production APIs; it does not measure LLM lifecycle extraction. Close the GUI before managed CLI inference. Use a new output directory for each run. See week8.md and final-academic-report.md.

## Known limits

Synthetic data, limited model configurations, literal quotation checks that cannot establish semantic relevance, incomplete cross-meeting answers, possible cache invalidation needs when a model is replaced under an unchanged identity, and unverified new-machine installation. No OCR, hybrid retrieval, cloud integration or standalone packaging. Full original desktop acceptance was not rerun following corrections. Review outputs before operational use.

## Privacy and recovery

Do not commit real transcripts, SQLite databases, models, runtime binaries, secrets or sensitive outputs. Keep backups outside the repository using SQLite backup with the application closed. Validate restored copies with the configuration database health check. Local storage is not application-level encrypted; rely on OS access controls and disk encryption where appropriate.
