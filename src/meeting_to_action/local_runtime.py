"""Find local llama.cpp and the default on-disk Qwen GGUF."""
from __future__ import annotations

import shutil
from pathlib import Path


MODEL_FILE = "Qwen3.5-0.8B-UD-Q4_K_XL.gguf"


def default_model_path() -> Path:
    return (
        Path.home() / "Library" / "Application Support"
        / "Meeting-to-Action Assistant" / "models" / MODEL_FILE
    )


def find_llama_server() -> str | None:
    """Check PATH and standard macOS Homebrew locations."""
    found = shutil.which("llama-server")
    if found:
        return found
    for candidate in ("/opt/homebrew/bin/llama-server", "/usr/local/bin/llama-server"):
        if Path(candidate).is_file():
            return candidate
    return None


def runtime_status(model_path: str) -> dict[str, object]:
    binary = find_llama_server()
    model = Path(model_path).expanduser()
    return {
        "binary": binary,
        "model": str(model),
        "model_available": model.is_file() and model.stat().st_size > 100_000_000,
    }
