"""Configure a local installation with an explicitly selected SQLite database.

No database is overwritten; the supplied source is copied using SQLite backup.
Run setup_local_runtime.sh first to verify the downloadable GGUF assets.
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from contextlib import ExitStack, closing

from meeting_to_action.configuration import portable_path, settings
from meeting_to_action.evaluation_runtime import evaluation_runtime
from meeting_to_action.local_runtime import default_binary_path, default_models_dir, candidate_model_path
from meeting_to_action.storage import database_health, initialize_database


def prepare_database(target, source=None, empty=False):
    target = Path(target).expanduser().resolve()
    if source is None and not empty:
        return database_health(target)
    if target.exists():
        raise FileExistsError(f"Refusing to replace {target}; use a new path or select the existing database.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        temporary = Path(directory) / "working.sqlite3"
        if source is not None:
            source = Path(source).expanduser().resolve()
            if not source.is_file():
                raise FileNotFoundError(source)
            with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
                with closing(sqlite3.connect(temporary)) as copy:
                    original.backup(copy)
        else:
            initialize_database(temporary)
        database_health(temporary)
        # Atomic no-overwrite publication on the same filesystem.
        os.link(temporary, target)
    return database_health(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True, help="Working SQLite path")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--source", type=Path, help="Copy a supplied schema-v5 database to a new working file")
    source.add_argument("--empty", action="store_true", help="Explicitly initialize a new empty database")
    parser.add_argument("--verify-live", action="store_true", help="Start both local servers, test their APIs and stop them")
    args = parser.parse_args()
    target = args.database.expanduser().resolve()
    generation = candidate_model_path()
    embedding = default_models_dir() / "bge-small-en-v1.5-q8_0.gguf"
    binary = default_binary_path()
    for asset in (generation, embedding):
        with asset.open("rb") as handle:
            if handle.read(4) != b"GGUF":
                raise ValueError(f"Invalid GGUF header: {asset}")
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise RuntimeError(f"Executable unavailable: {binary}")
    health = prepare_database(target, args.source, args.empty)
    records = []
    if args.verify_live:
        with ExitStack() as stack:
            records.append(stack.enter_context(evaluation_runtime("http://127.0.0.1:8080/v1", generation.name,
                binary=binary, model_file=generation)))
            records.append(stack.enter_context(evaluation_runtime("http://127.0.0.1:8081/v1", embedding.name,
                binary=binary, model_file=embedding, embedding=True)))
    prefs = settings()
    for key, value in {
        "database/path": portable_path(str(target)),
        "llm/base_url": "http://127.0.0.1:8080/v1",
        "llm/model_id": generation.name,
        "llm/model_path": portable_path(str(generation)),
        "llm/binary_path": portable_path(str(binary)),
        "history/embedding_path": portable_path(str(embedding)),
        "history/default_mode": "lexical",
    }.items():
        prefs.setValue(key, value)
    prefs.sync()
    if prefs.status() != prefs.Status.NoError:
        raise RuntimeError("Unable to persist application settings")
    print(json.dumps({"database": health, "runtime": records, "settings_saved": True}, indent=2))


if __name__ == "__main__":
    main()
