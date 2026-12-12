"""Locate llama.cpp and GGUF assets inside the checked-out project.

Do not download or silently select system-installed models at runtime.
"""
from __future__ import annotations

from pathlib import Path
import os
import stat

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


def _inspect(path: Path, *, executable=False):
    """Check accessibility without leaking filesystem exceptions into Qt slots."""
    try:
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            return 0, False, f"Not a regular file: {path}"
        mode = os.X_OK if executable else os.R_OK
        if not os.access(path, mode):
            return 0, False, f"Access denied: {path}"
        return info.st_size, True, None
    except (OSError, ValueError) as error:
        return 0, False, f"{path}: {error}"


def find_llama_server() -> str | None:
    """Only return the project-local binary, not Homebrew's global installation."""
    path = default_binary_path()
    return str(path) if _inspect(path, executable=True)[1] else None


def runtime_status(model_path: str, binary_path: str | None = None) -> dict[str, object]:
    model = Path(model_path).expanduser()
    binary = Path(binary_path).expanduser() if binary_path else default_binary_path()
    _, binary_ok, binary_error = _inspect(binary, executable=True)
    size, readable, model_error = _inspect(model)
    model_ok = readable and size > 100_000_000
    if readable and not model_ok:
        model_error = f"GGUF file too small: {model}"
    return {
        "binary": str(binary) if binary_ok else None,
        "binary_available": binary_ok,
        "model": str(model),
        "model_available": model_ok,
        "model_size_mb": round(size / 1_000_000, 1),
        "binary_error": binary_error,
        "model_error": model_error,
    }
