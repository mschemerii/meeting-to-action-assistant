"""Local, nonsecret UI preferences; stored in the OS user's application settings."""
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

DEFAULT_LLM_URL = "http://127.0.0.1:8080/v1"


def default_database_path() -> Path:
    location = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppDataLocation
    )
    if not location:
        location = str(Path.home() / ".meeting_to_action")
    return Path(location) / "meeting_to_action.sqlite3"


def settings() -> QSettings:
    return QSettings("MaryvilleCapstone", "MeetingToActionAssistant")


def database_path() -> Path:
    return Path(str(settings().value("database/path", str(default_database_path())))).expanduser()


def llm_url() -> str:
    previous = str(settings().value("llm/base_url", DEFAULT_LLM_URL))
    # Upgrade the old LM Studio default to app-managed llama.cpp.
    return DEFAULT_LLM_URL if previous == "http://127.0.0.1:1234/v1" else previous


def llm_model() -> str:
    return str(settings().value("llm/model_id", ""))

def model_path() -> str:
    from meeting_to_action.local_runtime import default_model_path
    return str(settings().value("llm/model_path", str(default_model_path())))


def binary_path() -> str:
    from meeting_to_action.local_runtime import find_llama_server
    return str(settings().value("llm/binary_path", find_llama_server() or ""))
