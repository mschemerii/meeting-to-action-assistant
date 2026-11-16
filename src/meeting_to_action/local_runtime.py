"""Discover local llama.cpp and GGUF model files; no implicit downloads."""
from __future__ import annotations
import shutil
from pathlib import Path

BASELINE = "Qwen3.5-0.8B-UD-Q4_K_XL.gguf"
CANDIDATE = "Qwen3.5-4B-Q4_K_M.gguf"

def default_models_dir() -> Path:
    return Path.home() / "Library" / "Application Support" / "Meeting-to-Action Assistant" / "models"

def default_model_path() -> Path:
    return default_models_dir() / BASELINE

def candidate_model_path() -> Path:
    return default_models_dir() / CANDIDATE

def find_llama_server() -> str | None:
    found = shutil.which("llama-server")
    if found:
        return found
    for path in ("/opt/homebrew/bin/llama-server", "/usr/local/bin/llama-server"):
        if Path(path).is_file():
            return path
    return None

def runtime_status(model_path: str, binary_path: str | None = None) -> dict[str, object]:
    binary = Path(binary_path).expanduser() if binary_path else (Path(find_llama_server()) if find_llama_server() else None)
    model = Path(model_path).expanduser()
    return {
        "binary": str(binary) if binary and binary.is_file() else None,
        "binary_available": bool(binary and binary.is_file()),
        "model": str(model),
        "model_available": model.is_file() and model.stat().st_size > 100_000_000,
        "model_size_mb": round(model.stat().st_size / 1_000_000, 1) if model.is_file() else 0,
    }
