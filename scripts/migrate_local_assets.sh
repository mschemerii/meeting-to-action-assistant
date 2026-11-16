#!/usr/bin/env bash
set -euo pipefail

# Copy already-downloaded macOS runtime assets into the local repository.
# This script never overwrites a destination or deletes a source.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/models" "$ROOT/data" "$ROOT/runtime/llama.cpp"

copy_if_missing() {
  local source="$1" target="$2"
  if [[ -e "$target" ]]; then
    echo "Keeping existing file: $target"
  elif [[ -f "$source" ]]; then
    cp -pL "$source" "$target"
    echo "Copied: $target"
  else
    echo "Not found: $source"
  fi
}

OLD="$HOME/Library/Application Support/Meeting-to-Action Assistant"
copy_if_missing "$OLD/models/Qwen3.5-0.8B-UD-Q4_K_XL.gguf" \
  "$ROOT/models/Qwen3.5-0.8B-UD-Q4_K_XL.gguf"
copy_if_missing "$OLD/models/Qwen3.5-4B-Q4_K_M.gguf" \
  "$ROOT/models/Qwen3.5-4B-Q4_K_M.gguf"
copy_if_missing "$OLD/meeting_to_action.sqlite3" "$ROOT/data/meeting_to_action.sqlite3"

BINARY=""
for candidate in /opt/homebrew/bin/llama-server /usr/local/bin/llama-server; do
  if [[ -x "$candidate" ]]; then BINARY="$candidate"; break; fi
done
if [[ -n "$BINARY" ]]; then
  copy_if_missing "$BINARY" "$ROOT/runtime/llama.cpp/llama-server"
  chmod u+x "$ROOT/runtime/llama.cpp/llama-server"
  echo "Original Homebrew dependencies of copied binary (may remain external):"
  if command -v otool >/dev/null 2>&1; then
    otool -L "$ROOT/runtime/llama.cpp/llama-server"
  fi
else
  echo "No Homebrew llama-server binary found. Install or compile llama.cpp first."
fi
echo "Migration copies complete. Original files were not deleted."
echo "Run: git status --ignored --short"
