"""Local binary/model discovery never downloads or launches anything."""
from pathlib import Path

from meeting_to_action.local_runtime import default_model_path, runtime_status


def test_default_model_path():
    assert default_model_path().suffix == ".gguf"
    assert "Meeting-to-Action Assistant" in str(default_model_path())


def test_missing_model(tmp_path):
    result = runtime_status(str(tmp_path / "missing.gguf"))
    assert not result["model_available"]
    assert isinstance(result["binary"], (str, type(None)))
