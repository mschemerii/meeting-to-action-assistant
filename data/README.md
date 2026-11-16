# Local database — DSCI 598

The working SQLite database is `data/meeting_to_action.sqlite3`. It is local and **ignored by Git**. The desktop application's **Configuration** screen initializes the existing schema and checks integrity and write access.

**Current state:** Week 4 established the database schema, migrations and health checks. The user-facing transcript import, extraction and persistence pipeline are **Week 5 planned work**, not yet available.

## Week 5 persistence requirements

Extend the current schema through **non-destructive, versioned migrations**, preserving existing records. The ingestion/extraction workflow should store the meeting identity, source filename, import timestamp, original transcript text, extracted decisions, action items, explicit owners and deadlines, blockers, unresolved questions, supporting evidence, model identifier, processing status and errors. Use parameterized SQL, transactions and tests for duplicate imports, invalid evidence, rollback and reopening the database.

Do not commit real transcripts, meeting information, SQLite databases or database exports. Back up an existing local database before applying schema changes; do not replace it with a blank file.

See [database design](../docs/database.md) and the [project status](../README.md).
