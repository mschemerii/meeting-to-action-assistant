"""Create a disposable, authored synthetic demo database (not LLM predictions)."""
import argparse
import os
from pathlib import Path
import tempfile
from meeting_to_action.storage import initialize_database, import_meeting, database_health
from meeting_to_action.ingestion import read_transcript
from run_week8_evaluation import validate, read
from run_week8_reporting import replay

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    manifest, _ = validate(args.dataset)
    if not manifest.get("synthetic"):
        raise ValueError("Only synthetic demonstration data may be seeded")
    ledger = read(args.dataset / "master_task_ledger.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        working = initialize_database(Path(directory) / "demo.sqlite3")
        for meeting in manifest["meetings"]:
            import_meeting(working, read_transcript(args.dataset / meeting["transcript"]))
        replay(working, manifest, ledger)
        health = database_health(working)
        if health["counts"]["meetings"] != 24 or health["counts"]["action_items"] != 26:
            raise RuntimeError(f"Unexpected demo counts: {health}")
        os.link(working, output)
    print(database_health(output))
    print("Authored task ledger and unprocessed synthetic transcripts; not generated model outputs.")

if __name__ == "__main__":
    main()
