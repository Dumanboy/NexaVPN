#!/usr/bin/env bash
set -euo pipefail

AAR="${1:?usage: repackage-gomobile-aar.sh INPUT.aar pg|bg}"
NAMESPACE="${2:?usage: repackage-gomobile-aar.sh INPUT.aar pg|bg}"
case "$NAMESPACE" in pg|bg) ;; *) echo "runtime namespace must be pg or bg" >&2; exit 2 ;; esac
[[ -s "$AAR" ]] || { echo "Missing AAR: $AAR" >&2; exit 3; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
HELPER="$ROOT/scripts/nexavpn/repackage-psiphon-upstream.py"
URL="https://raw.githubusercontent.com/Vauth/mlmvpn_free/50a2f8eb63ec76ab6b5e02c2a2d07ea20ad114aa/scripts/repackage-psiphon-aar.py"
EXPECTED_GIT_BLOB="89902a18763c58f1fffbb10a13177d2e79e8890f"
mkdir -p "$(dirname "$HELPER")"
if [[ ! -s "$HELPER" ]]; then curl -fsSL "$URL" -o "$HELPER"; fi
ACTUAL="$(git -C "$ROOT" hash-object "$HELPER")"
[[ "$ACTUAL" == "$EXPECTED_GIT_BLOB" ]] || { echo "gomobile repackage helper hash mismatch: $ACTUAL" >&2; exit 4; }
RUNNER="$HELPER"
if [[ "$NAMESPACE" == "bg" ]]; then
  RUNNER="$ROOT/scripts/nexavpn/repackage-libbox-upstream.py"
  sed 's/pg/bg/g' "$HELPER" > "$RUNNER"
fi
python3 "$RUNNER" "$AAR"
OUTPUT="${AAR%.aar}-ns.aar"
[[ -s "$OUTPUT" ]] || { echo "Repackaged AAR was not created: $OUTPUT" >&2; exit 5; }
FINAL="${AAR%.aar}-${NAMESPACE}.aar"
mv "$OUTPUT" "$FINAL"
echo "Verified isolated gomobile runtime: $FINAL ($NAMESPACE)"
