#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream"
mkdir -p "$UPSTREAM"

need() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing required command: $1" >&2
    exit 1
  }
}
need git

clone_or_check() {
  local url="$1" dir="$2" ref="$3" commit="$4"
  if [[ ! -d "$dir/.git" ]]; then
    git clone --filter=blob:none "$url" "$dir"
  fi
  git -C "$dir" fetch --all --tags --prune
  git -C "$dir" checkout --detach "$ref"
  local actual
  actual="$(git -C "$dir" rev-parse HEAD)"
  if [[ "$actual" != "$commit" ]]; then
    echo "Pinned commit mismatch in $dir" >&2
    echo "Expected: $commit" >&2
    echo "Actual:   $actual" >&2
    exit 2
  fi
  echo "OK: $dir @ $actual"
}

clone_or_check \
  "https://github.com/mlmvpn/mlmvpn_android.git" \
  "$UPSTREAM/mlmvpn_android" \
  "fa64b25dd61237a3f6738f1494deb20cf756eee7" \
  "fa64b25dd61237a3f6738f1494deb20cf756eee7"

if command -v git-lfs >/dev/null 2>&1; then
  git -C "$UPSTREAM/mlmvpn_android" lfs install --local
  git -C "$UPSTREAM/mlmvpn_android" lfs pull
else
  echo "WARNING: git-lfs is not installed. MLM native libraries/data may remain LFS pointers." >&2
fi

clone_or_check \
  "https://github.com/m4hdisa/Bridge-Android.git" \
  "$UPSTREAM/Bridge-Android" \
  "ff5f763169dd8e40029d47a37e4661fd29d884f4" \
  "ff5f763169dd8e40029d47a37e4661fd29d884f4"

echo
echo "Source checkout completed."
echo "This script only downloads pinned upstream sources; it does not merge or build the final app."
echo "Read architecture/INTEGRATION_DESIGN.md before modifying AndroidManifest.xml or VPN services."
