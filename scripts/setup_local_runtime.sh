#!/usr/bin/env bash
set -euo pipefail

# Installs/downloads project-local runtime assets; no model weights go into Git.
if [[ "$(uname -s)" != "Darwin" ]]; then echo "macOS only" >&2; exit 1; fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/models" "$ROOT/data" "$ROOT/runtime/llama.cpp"

if [[ ! -x "$ROOT/runtime/llama.cpp/llama-server" ]]; then
  if ! command -v llama-server >/dev/null 2>&1; then
    if ! command -v brew >/dev/null 2>&1; then
      echo "Install Homebrew first: https://brew.sh" >&2; exit 1
    fi
    brew install llama.cpp
  fi
  cp -pL "$(command -v llama-server)" "$ROOT/runtime/llama.cpp/llama-server"
  chmod u+x "$ROOT/runtime/llama.cpp/llama-server"
fi

fetch_verified() {
  local name="$1" repo="$2" expected="$3"
  local target="$ROOT/models/$name"
  if [[ -f "$target" ]]; then
    local current
    current="$(shasum -a 256 "$target" | awk '{print $1}')"
    if [[ "$current" == "$expected" ]]; then echo "Verified existing model: $target"; return; fi
    echo "Checksum mismatch in existing model: $target" >&2; exit 1
  fi
  local temp="$target.partial"
  trap 'rm -f "$temp"' EXIT
  curl --fail --location --retry 3 --continue-at - --output "$temp" \
    "https://huggingface.co/unsloth/${repo}/resolve/main/${name}"
  local actual
  actual="$(shasum -a 256 "$temp" | awk '{print $1}')"
  if [[ "$actual" != "$expected" ]]; then echo "Downloaded model checksum mismatch: $name" >&2; exit 1; fi
  mv "$temp" "$target"
  trap - EXIT
  echo "Verified downloaded model: $target"
}

fetch_verified "Qwen3.5-0.8B-UD-Q4_K_XL.gguf" "Qwen3.5-0.8B-GGUF" \
  "3177ebd67afe4438374da19e690bc1b98756f7e0fea9240e1be404336156a7b5"
fetch_verified "Qwen3.5-4B-Q4_K_M.gguf" "Qwen3.5-4B-GGUF" \
  "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"

echo "Runtime: $ROOT/runtime/llama.cpp/llama-server"
echo "Models: $ROOT/models"
echo "NOTE: A copied Homebrew binary may depend on Homebrew-managed dylibs."
if command -v otool >/dev/null 2>&1; then
  otool -L "$ROOT/runtime/llama.cpp/llama-server"
fi
