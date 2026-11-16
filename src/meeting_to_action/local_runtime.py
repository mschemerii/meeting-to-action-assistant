"""Locate llama.cpp and GGUF assets inside the checked-out project.

Do not download or silently select system-installed models at runtime.
"""
from __future__ import annotations

from pathlib import Path

BASELINE = "Qwen3.5-0.8B-UD-Q4_K_XL.gguf"
CANDIDATE = "Qwen3.5-4B-Q4_K_M.gguf"


def project_root() -> Path:
    """Resolve repository root from this source file (editable local install)."""
    return Path(__file__).resolve().parents[2]


def default_models_dir() -> Path:
    return project_root() / "models"


def default_model_path() -> Path:
    return default_models_dir() / BASELINE


def candidate_model_path() -> Path:
    return default_models_dir() / CANDIDATE


def default_binary_path() -> Path:
    return project_root() / "runtime" / "llama.cpp" / "llama-server"


def default_database_path() -> Path:
    return project_root() / "data" / "meeting_to_action.sqlite3"


def find_llama_server() -> str | None:
    """Only return the project-local binary, not Homebrew's global installation."""
    path = default_binary_path()
    return str(path) if path.is_file() and path.stat().st_mode & 0o111 else None


def runtime_status(model_path: str, binary_path: str | None = None) -> dict[str, object]:
    model = Path(model_path).expanduser()
    binary = Path(binary_path).expanduser() if binary_path else default_binary_path()
    binary_ok = binary.is_file() and bool(binary.stat().st_mode & 0o111)
    return {
        "binary": str(binary) if binary_ok else None,
        "binary_available": binary_ok,
        "model": str(model),
        "model_available": model.is_file() and model.stat().st_size > 100_000_000,
        "model_size_mb": round(model.stat().st_size / 1_000_000, 1) if model.is_file() else 0,
    }
