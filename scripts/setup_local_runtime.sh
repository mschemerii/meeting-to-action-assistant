#!/usr/bin/env bash
set -euo pipefail

# Explicit local setup for the DSCI 598 baseline. Run from a macOS terminal.
# This installs llama.cpp with Homebrew and downloads one ~559MB GGUF file.
if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This setup script currently supports macOS only." >&2
  exit 1
fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required: https://brew.sh/" >&2
  exit 1
fi

if ! command -v llama-server >/dev/null 2>&1; then
  brew install llama.cpp
fi

MODEL_DIR="${HOME}/Library/Application Support/Meeting-to-Action Assistant/models"
MODEL_NAME="Qwen3.5-0.8B-UD-Q4_K_XL.gguf"
SOURCE="https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/main/${MODEL_NAME}?download=true"
mkdir -p "$MODEL_DIR"
TARGET="$MODEL_DIR/$MODEL_NAME"

if [[ -s "$TARGET" ]]; then
  echo "Model already downloaded: $TARGET"
else
  echo "Downloading Qwen3.5-0.8B to $TARGET"
  TEMP="$TARGET.partial"
  trap 'rm -f "$TEMP"' EXIT
  curl --fail --location --retry 3 --output "$TEMP" "$SOURCE"
  mv "$TEMP" "$TARGET"
  trap - EXIT
fi

echo
echo "llama.cpp executable: $(command -v llama-server)"
echo "Model: $TARGET"
echo "Model SHA256:"
shasum -a 256 "$TARGET"
echo
echo "To start from Terminal (or use Start llama.cpp in Configuration):"
echo "llama-server --host 127.0.0.1 --port 8080 -m \"$TARGET\" -c 8192 --jinja"
