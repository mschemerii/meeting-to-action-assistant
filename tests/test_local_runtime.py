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


def test_permission_errors_are_reported(tmp_path, monkeypatch):
    from pathlib import Path
    model = tmp_path / "denied.gguf"
    binary = tmp_path / "llama-server"
    original = Path.stat
    def denied(self, *args, **kwargs):
        if self in (model, binary):
            raise PermissionError(13, "Permission denied", str(self))
        return original(self, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", denied)
    result = runtime_status(str(model), str(binary))
    assert not result["model_available"]
    assert not result["binary_available"]
    assert "Permission denied" in result["model_error"]
    assert "Permission denied" in result["binary_error"]


def test_relocated_settings_preserve_selected_model(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from meeting_to_action import configuration as config
    root = tmp_path / "new" / "meeting-to-action-assistant"
    old = tmp_path / "old" / "meeting-to-action-assistant"
    prefs = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(config, "settings", lambda: prefs)
    monkeypatch.setattr(config, "project_root", lambda: root)
    assets = {
        "database/path": ("data/meeting_to_action.sqlite3", config.database_path),
        "llm/binary_path": ("runtime/llama.cpp/llama-server", config.binary_path),
        "llm/model_path": ("models/Qwen3.5-4B-Q4_K_M.gguf", config.model_path),
    }
    for key, (relative, getter) in assets.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch()
        prefs.setValue(key, str(old / relative))
        assert str(getter()) == str(target)
        assert prefs.value(key) == "project:/" + relative
    moved = tmp_path / "another-checkout"
    monkeypatch.setattr(config, "project_root", lambda: moved)
    for key, (relative, getter) in assets.items():
        assert str(getter()) == str(moved / relative)


def test_external_path_and_missing_relocation_preserved(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from meeting_to_action import configuration as config
    root = tmp_path / "new"
    prefs = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(config, "settings", lambda: prefs)
    monkeypatch.setattr(config, "project_root", lambda: root)
    external = tmp_path / "external" / "custom.gguf"
    prefs.setValue("llm/model_path", str(external))
    assert config.model_path() == str(external)
    old_db = tmp_path / "meeting-to-action-assistant/data/meeting_to_action.sqlite3"
    prefs.setValue("database/path", str(old_db))
    assert config.database_path() == old_db
    assert prefs.value("database/path") == str(old_db)
