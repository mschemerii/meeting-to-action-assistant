"""Local runtime assets are resolved under the repository root."""
from meeting_to_action.local_runtime import (
    default_binary_path, default_database_path, default_model_path,
    project_root, runtime_status,
)


def test_all_default_assets_are_local():
    root = project_root()
    assert (root / "pyproject.toml").is_file()
    assert default_binary_path() == root / "runtime" / "llama.cpp" / "llama-server"
    assert default_database_path() == root / "data" / "meeting_to_action.sqlite3"
    assert default_model_path() == root / "models" / "Qwen3.5-0.8B-UD-Q4_K_XL.gguf"


def test_missing_local_model(tmp_path):
    result = runtime_status(str(tmp_path / "missing.gguf"))
    assert not result["model_available"]
    assert isinstance(result["binary"], (str, type(None)))


def test_local_binary_recognition(tmp_path):
    binary = tmp_path / "llama-server"
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)
    model = tmp_path / "test.gguf"
    with model.open("wb") as stream:
        stream.truncate(100_000_001)
    result = runtime_status(str(model), str(binary))
    assert result["binary_available"]
    assert result["model_available"]
