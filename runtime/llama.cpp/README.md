# Project-local llama.cpp runtime

Place the executable at `runtime/llama.cpp/llama-server` locally; the binary is **ignored by Git**. Run `bash scripts/setup_local_runtime.sh` to install missing assets or `bash scripts/migrate_local_assets.sh` to copy existing local assets without overwriting them.

The executable may depend on Homebrew shared libraries. Inspect dependencies with:

```bash
otool -L runtime/llama.cpp/llama-server
```

Copying the binary alone does **not** guarantee portable execution. Retain required libraries on the Mac.

## Desktop-managed server

From the repository root with the project environment configured:

```bash
bash scripts/start_app.sh
```

The launcher opens the PySide6 application and enables auto-start for its managed local llama.cpp process. The app loads the GGUF and runtime saved in **Configuration** (or project defaults), binds the server to the configured IPv4 loopback port (default `127.0.0.1:8080`), and checks readiness. A separate server already occupying the port must be stopped manually; the app does not kill unrelated processes.

To switch models, choose the GGUF and runtime paths in Configuration, **Save Configuration**, then restart. Verify loaded model ID and saved application model ID with:

```bash
curl -s http://127.0.0.1:8080/v1/models
python -c "from meeting_to_action.configuration import llm_model; print(repr(llm_model()))"
```

A healthy server and successful test prompt prove connectivity only, **not** semantic extraction quality.

## Week 5 extraction and evaluation

The Week 5 feature branch implements transcript ingestion and evidence-validated structured extraction through the localhost server. With the 4B model running and configured, execute:

```bash
python scripts/run_week5_evaluation.py
```

The runner writes each execution to a separate ignored `results/week5/run_.../` directory. The extraction parser handles both raw JSON and a single Markdown-fenced JSON object, including nonbreaking-space indentation outside quoted text. Schema and evidence validation still apply. The code reports empty or malformed model completions with completion diagnostics.

The initial, first-refinement, and WK5-04-focused semantic F1 measurements were **0.750**, **0.833**, and **0.727** on four synthetic meetings. These are experimental, not generalizable. That intermediate run recovered WK5-04 but omitted expected items in WK5-02 and WK5-03, before later accepted corrections achieved semantic F1 1.000 on the reused development dataset.

See [project status](../../README.md) and [evaluation details](../../docs/week5.md).

## Week 7 lifecycle

Startup and shutdown use asynchronous QProcess signals and modal notifications. The owned process receives graceful termination, with forced termination after five seconds if needed. Socket reuse and final-close notification handling were corrected on December 5. Clean shutdown was reported locally; the notification is briefly visible. Full lifecycle stress testing remains for Week 8.
