# Architecture — Week 4

The current application is an installable Python 3.12 package with one PySide6 `MainWindow`. It contains three navigable placeholder sections. There is **no** document ingestion, model inference, storage, retrieval or task tracking in the Week 4 foundation.

Future components will be added incrementally and tested independently:

1. Week 5: ingestion and extraction modules, validation, SQLite storage.
2. Week 6: local embedding model, vector retrieval and grounded-answer search.
3. Week 7: completion-state updates and end-to-end integration.
4. Week 8: final evaluation and documentation.

The Week 3 / Milestone 1 notebook is an independent experimental baseline. It remains unchanged until there is evidence supporting a methodological change.

The planned model endpoint is OpenAI-compatible localhost HTTP (LM Studio or llama.cpp). The desktop application is not a compiled macOS bundle; users run it with Python in a virtual environment.

## Project-local runtime layout

Week 4 assets are resolved from the checked-out repository: `data/meeting_to_action.sqlite3`, `models/*.gguf`, and `runtime/llama.cpp/llama-server`. These are local, ignored assets, not GitHub commits. The migration script copies already-downloaded files into these locations without overwriting or deleting originals. The app uses repository-based defaults and preserves deliberately custom user-configured paths.

The copied Homebrew executable can still depend on Homebrew dylibs. Use `otool -L` to inspect linkage; full standalone packaging remains out of scope. Model evaluation notebooks use the same project-local paths.
