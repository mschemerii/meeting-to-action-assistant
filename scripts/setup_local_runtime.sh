#!/usr/bin/env bash
set -euo pipefail

# Explicit macOS setup: installs llama.cpp and downloads both verified GGUFs.
if [[ "$(uname -s)" != "Darwin" ]]; then echo "macOS only" >&2; exit 1; fi
if ! command -v brew >/dev/null 2>&1; then echo "Install Homebrew first" >&2; exit 1; fi
if ! command -v llama-server >/dev/null 2>&1; then brew install llama.cpp; fi

DIR="${HOME}/Library/Application Support/Meeting-to-Action Assistant/models"
mkdir -p "$DIR"

fetch_verified() {
  local name="$1" repo="$2" expected="$3" target="$DIR/$1"
  if [[ -f "$target" ]]; then
    local existing
    existing="$(shasum -a 256 "$target" | awk '{print $1}')"
    if [[ "$existing" == "$expected" ]]; then echo "Verified existing: $target"; return; fi
    echo "Existing model checksum differs: $target" >&2
    exit 1
  fi
  local temp="$target.partial"
  trap 'rm -f "$temp"' EXIT
  curl --fail --location --retry 3 --continue-at - --output "$temp" \
    "https://huggingface.co/unsloth/${repo}/resolve/main/${name}"
  local actual
  actual="$(shasum -a 256 "$temp" | awk '{print $1}')"
  if [[ "$actual" != "$expected" ]]; then echo "Checksum mismatch: $name" >&2; exit 1; fi
  mv "$temp" "$target"
  trap - EXIT
  echo "Verified: $target"
}

fetch_verified "Qwen3.5-0.8B-UD-Q4_K_XL.gguf" "Qwen3.5-0.8B-GGUF" \
  "3177ebd67afe4438374da19e690bc1b98756f7e0fea9240e1be404336156a7b5"
fetch_verified "Qwen3.5-4B-Q4_K_M.gguf" "Qwen3.5-4B-GGUF" \
  "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"

echo "llama.cpp executable: $(command -v llama-server)"
echo "Models: $DIR"
echo "Both local models are installed. Select Refresh Local Files in Configuration."
