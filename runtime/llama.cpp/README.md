# Project-local llama.cpp runtime

Store the executable `runtime/llama.cpp/llama-server` locally (ignored by Git). Use `bash scripts/migrate_local_assets.sh` to copy an existing runtime without overwriting it, or `bash scripts/setup_local_runtime.sh` to set up missing components.

The runtime may dynamically depend on Homebrew libraries; inspect with `otool -L runtime/llama.cpp/llama-server`. Copying the executable alone does **not** guarantee a fully portable installation. Keep required libraries available on the Mac.

## Start from the desktop launcher

From the repository root:

```bash
bash scripts/start_app.sh
```

This starts the desktop application with auto-start enabled for its **GUI-managed** llama.cpp process. It loads the selected GGUF from saved Configuration settings (or local defaults), binds the managed server to `127.0.0.1:8080`, checks model readiness, and then allows **Test LLM Response**. A model response test is not an extraction evaluation.

The application stops only its **own** managed server when closed. If another process occupies port 8080, stop that process manually before launching; the application does not terminate other servers. Change model selection in **Configuration**, save settings, and restart to load the new GGUF.

The Week 4 4B model and launcher were manually verified on macOS. Week 5 transcript extraction is not yet implemented. See the [root README](../../README.md).
