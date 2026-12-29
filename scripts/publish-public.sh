#!/usr/bin/env bash
set -euo pipefail

# Run from the extracted NexaVPN-Merge-Kit directory.
# This publishes the STARTER SCAFFOLD, not a finished merged Android app.
REPO="${NEXAVPN_GITHUB_REPO:-Dumanboy/NexaVPN}"
VISIBILITY="${NEXAVPN_VISIBILITY:-public}"

if [[ ! -f "sources.lock.json" || ! -d "architecture" ]]; then
  echo "Run this script from the extracted NexaVPN-Merge-Kit directory." >&2
  exit 2
fi

if ! command -v git >/dev/null 2>&1; then
  echo "Git is required. Install it first." >&2
  exit 2
fi
if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI (gh) is required. Install it first." >&2
  exit 2
fi

gh auth status >/dev/null
case "$VISIBILITY" in
  public|private|internal) ;;
  *) echo "NEXAVPN_VISIBILITY must be public, private, or internal." >&2; exit 2 ;;
esac

LOGIN="$(gh api user --jq .login)"
USER_ID="$(gh api user --jq .id)"
git config --global --get user.name >/dev/null 2>&1 || git config --global user.name "$LOGIN"
git config --global --get user.email >/dev/null 2>&1 || git config --global user.email "${USER_ID}+${LOGIN}@users.noreply.github.com"

git init -b main
git add README.md README.fa.md sources.lock.json architecture legal integration-contracts scripts
git add .gitignore
git commit -m "Initial NexaVPN Android integration starter"

if gh repo view "$REPO" >/dev/null 2>&1; then
  echo "Repository $REPO already exists. Refusing to overwrite it." >&2
  exit 3
fi

gh repo create "$REPO" "--${VISIBILITY}" --source . --remote origin --push
echo
echo "Published starter scaffold: https://github.com/${REPO}"
echo "Reminder: this is not the completed merged Android source and contains no release APK."
