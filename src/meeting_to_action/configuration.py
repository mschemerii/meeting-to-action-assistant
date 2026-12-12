"""Local preferences; project-owned assets move with the checkout."""
from pathlib import Path

from PySide6.QtCore import QSettings

from meeting_to_action.local_runtime import (
    default_database_path, default_model_path, default_binary_path,
    project_root,
)

DEFAULT_LLM_URL = "http://127.0.0.1:8080/v1"
PROJECT_PREFIX = "project:/"


def settings() -> QSettings:
    return QSettings("MaryvilleCapstone", "MeetingToActionAssistant")


def portable_path(value: str) -> str:
    """Store paths inside this checkout relative to it; preserve external paths."""
    if not value.strip():
        return value
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = project_root() / path
    try:
        relative = path.relative_to(project_root())
    except ValueError:
        return str(path)
    if ".." in relative.parts:
        return str(path)
    return PROJECT_PREFIX + relative.as_posix()


def _asset_path(value: str, category: str, default: Path) -> str:
    """Resolve portable paths and recognize old checkout-owned asset locations.

    Never probe the obsolete checkout. Only relocate legacy absolute paths
    when the corresponding file exists in the current checkout.
    """
    root = project_root()
    if value.startswith(PROJECT_PREFIX):
        relative = Path(value[len(PROJECT_PREFIX):])
        if relative.is_absolute() or ".." in relative.parts:
            return str(default)
        return str(root / relative)

    path = Path(value).expanduser()
    if not path.is_absolute():
        return str(root / path)

    legacy_app = Path.home() / "Library" / "Application Support" / "Meeting-to-Action Assistant"
    if category == "database":
        relative = Path("data/meeting_to_action.sqlite3")
        legacy = path == legacy_app / relative.name
    elif category == "binary":
        relative = Path("runtime/llama.cpp/llama-server")
        legacy = path in (Path("/opt/homebrew/bin/llama-server"), Path("/usr/local/bin/llama-server"))
    else:
        if path.suffix.lower() != ".gguf":
            return str(path)
        relative = Path("models") / path.name
        legacy = path == legacy_app / relative

    # Recognize a prior checkout by repository directory name and exact asset layout.
    parts = path.parts
    suffix = ("meeting-to-action-assistant", *relative.parts)
    relocated = len(parts) >= len(suffix) and parts[-len(suffix):] == suffix
    candidate = root / relative
    if legacy or relocated:
        try:
            if candidate.is_file():
                return str(candidate)
        except OSError:
            pass
    return str(path)


def _configured_asset(key: str, category: str, default: Path) -> str:
    prefs = settings()
    original = str(prefs.value(key, str(default)))
    resolved = _asset_path(original, category, default)
    # Persist portable values so future relocations need no legacy-path detection.
    encoded = portable_path(resolved)
    if encoded.startswith(PROJECT_PREFIX) and encoded != original:
        prefs.setValue(key, encoded)
        prefs.sync()
    return resolved


def database_path() -> Path:
    return Path(_configured_asset("database/path", "database", default_database_path()))


def llm_url() -> str:
    previous = str(settings().value("llm/base_url", DEFAULT_LLM_URL))
    return DEFAULT_LLM_URL if previous == "http://127.0.0.1:1234/v1" else previous


def llm_model() -> str:
    return str(settings().value("llm/model_id", ""))


def model_path() -> str:
    return _configured_asset("llm/model_path", "model", default_model_path())


def binary_path() -> str:
    return _configured_asset("llm/binary_path", "binary", default_binary_path())
