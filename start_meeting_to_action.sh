#!/usr/bin/env bash
# Start the Meeting-to-Action desktop app with its configured local llama.cpp model.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/../pyproject.toml" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
elif [[ -f "$SCRIPT_DIR/pyproject.toml" ]]; then
  ROOT="$SCRIPT_DIR"
else
  printf 'Error: put this script in the repository root or scripts/ directory.\n' >&2
  exit 1
fi

PYTHON="$ROOT/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  printf 'Error: missing virtual environment Python at %s\n' "$PYTHON" >&2
  printf 'Create the environment and install the project dependencies first.\n' >&2
  exit 1
fi

cd "$ROOT"
export MEETING_TO_ACTION_AUTO_START_LLAMA=1
exec "$PYTHON" -m meeting_to_action
