"""Local, nonsecret UI preferences with repository-relative default locations."""
from pathlib import Path

from PySide6.QtCore import QSettings

from meeting_to_action.local_runtime import (
    default_database_path, default_model_path, default_binary_path,
)

DEFAULT_LLM_URL = "http://127.0.0.1:8080/v1"


def settings() -> QSettings:
    return QSettings("MaryvilleCapstone", "MeetingToActionAssistant")


def _migrate_old_default(value: str, filename: str, replacement: Path) -> str:
    """Migrate ONLY known former defaults; keep user-selected custom paths."""
    normalized = str(Path(value).expanduser())
    legacy_app_dir = str(Path.home() / "Library" / "Application Support" / "Meeting-to-Action Assistant")
    if normalized == str(Path(legacy_app_dir) / filename):
        return str(replacement)
    return value


def database_path() -> Path:
    original = str(settings().value("database/path", str(default_database_path())))
    return Path(_migrate_old_default(
        original, "meeting_to_action.sqlite3", default_database_path()
    )).expanduser()


def llm_url() -> str:
    previous = str(settings().value("llm/base_url", DEFAULT_LLM_URL))
    return DEFAULT_LLM_URL if previous == "http://127.0.0.1:1234/v1" else previous


def llm_model() -> str:
    return str(settings().value("llm/model_id", ""))


def model_path() -> str:
    original = str(settings().value("llm/model_path", str(default_model_path())))
    return _migrate_old_default(
        original, "models/" + default_model_path().name, default_model_path()
    )


def binary_path() -> str:
    original = str(settings().value("llm/binary_path", str(default_binary_path())))
    # Older builds automatically stored Homebrew's executable path.
    if original in {"/opt/homebrew/bin/llama-server", "/usr/local/bin/llama-server"}:
        return str(default_binary_path())
    return original
