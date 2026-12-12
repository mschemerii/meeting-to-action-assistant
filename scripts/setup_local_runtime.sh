#!/usr/bin/env bash
set -euo pipefail

# Install and verify local assets. Never replace a mismatched existing file.
if [[ "$(uname -s)" != "Darwin" ]]; then echo "macOS only" >&2; exit 1; fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERIFY_ONLY=0
WITH_BASELINE=0
for arg in "$@"; do
  case "$arg" in
    --verify-only) VERIFY_ONLY=1 ;;
    --with-baseline) WITH_BASELINE=1 ;;
    *) echo "Usage: $0 [--verify-only] [--with-baseline]" >&2; exit 2 ;;
  esac
done
mkdir -p "$ROOT/models" "$ROOT/data" "$ROOT/runtime/llama.cpp"
BINARY="$ROOT/runtime/llama.cpp/llama-server"
if [[ ! -x "$BINARY" ]]; then
  if [[ "$VERIFY_ONLY" == 1 ]]; then echo "Missing executable: $BINARY" >&2; exit 1; fi
  if [[ -e "$BINARY" ]]; then echo "Existing runtime is not executable; inspect it before replacing: $BINARY" >&2; exit 1; fi
  if ! command -v llama-server >/dev/null 2>&1; then
    if ! command -v brew >/dev/null 2>&1; then
      echo "Install Homebrew first: https://brew.sh" >&2; exit 1
    fi
    brew install llama.cpp
  fi
  cp -pL "$(command -v llama-server)" "$BINARY"
  chmod u+x "$BINARY"
fi

fetch_verified() {
  local name="$1" repo="$2" expected="$3"
  local target="$ROOT/models/$name"
  local current temp actual
  if [[ -f "$target" ]]; then
    current="$(shasum -a 256 "$target" | awk '{print $1}')"
    if [[ "$current" == "$expected" ]]; then echo "Verified SHA-256: $target"; return; fi
    echo "Checksum mismatch in existing model: $target. Preserve or move it before retrying." >&2; exit 1
  fi
  if [[ "$VERIFY_ONLY" == 1 ]]; then echo "Missing model: $target" >&2; exit 1; fi
  temp="$target.partial"
  curl --fail --location --retry 3 --continue-at - --output "$temp" \
    "https://huggingface.co/${repo}/resolve/main/${name}"
  actual="$(shasum -a 256 "$temp" | awk '{print $1}')"
  if [[ "$actual" != "$expected" ]]; then
    echo "Downloaded model checksum mismatch: $name; inspect or remove $temp before retrying." >&2; exit 1
  fi
  mv "$temp" "$target"
  echo "Verified downloaded model: $target"
}

fetch_verified "Qwen3.5-4B-Q4_K_M.gguf" "unsloth/Qwen3.5-4B-GGUF" \
  "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
fetch_verified "bge-small-en-v1.5-q8_0.gguf" "ggml-org/bge-small-en-v1.5-Q8_0-GGUF" \
  "f046db1dc724cf4f6f0a0c5917e922823b73eb1d27b8f9a9c2797f7866974804"
if [[ "$WITH_BASELINE" == 1 ]]; then
  fetch_verified "Qwen3.5-0.8B-UD-Q4_K_XL.gguf" "unsloth/Qwen3.5-0.8B-GGUF" \
    "3177ebd67afe4438374da19e690bc1b98756f7e0fea9240e1be404336156a7b5"
fi

echo "Runtime: $BINARY"
"$BINARY" --version
echo "NOTE: A copied Homebrew binary may depend on Homebrew-managed dylibs."
if command -v otool >/dev/null 2>&1; then
  otool -L "$BINARY"
fi
echo "Asset verification complete. Run the managed live preflight documented in README.md."
