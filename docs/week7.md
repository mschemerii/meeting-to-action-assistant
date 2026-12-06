# Week 7 — Application lifecycle and action tracking

Michael Schemer | DSCI 598 | Maryville University

## Implementation
The desktop now starts the saved local model by default, uses QProcess signals and a five-second graceful shutdown timer, displays modal progress, and offers retry/configuration/offline options. Closing waits for outstanding workers. Only the owned process is terminated. The managed endpoint supports configured IPv4 loopback ports.

Action status changes and notes are atomic SQLite transactions using existing tables. Completion timestamps are cleared on reopening; history remains. Reprocessing preserves unique exact matches of description, owner, deadline, evidence and offsets; ambiguous changes to tracked commitments abort replacement. No schema migration was introduced. Filters use case-insensitive substring matching, including literal deadline text.

## Week 8 comprehensive acceptance checklist
- [ ] Compile and rerun automated tests on final revision.
- [ ] Start with saved model; observe model name, endpoint and progress.
- [ ] Verify missing model, missing binary, occupied port, unexpected exit and retry/offline paths.
- [ ] Stop/restart in Configuration; confirm unrelated processes remain running.
- [ ] Close window and Command-Q while idle and while an operation is active; confirm no owned process remains.
- [ ] Import synthetic transcript; complete, reopen, add notes, inspect history and restart.
- [ ] Exercise all filters and evidence navigation, including non-BMP Unicode.
- [ ] Reprocess exact and changed tracked commitments; confirm preservation or explicit refusal.

## Week 7 observed results

December 5: local compilation succeeded; 75 automated tests passed in 1.22 seconds before the final shutdown correction. The port probe now permits address reuse, and the modal remains until final close. The student reported clean shutdown with a barely visible notification. No post-correction regression result or new accuracy score is claimed. The student explicitly approved merging PR #6; remaining validation is deferred to Week 8.
