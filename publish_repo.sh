#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
# Codespace integration tokens cannot create repositories. Use an explicit user login.
unset GITHUB_TOKEN GH_TOKEN
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
    gh auth login --hostname github.com --git-protocol https --web
fi
OWNER="$(gh api user --jq .login)"
REPO_NAME="${1:-playground-suite}"
if [[ ! "$REPO_NAME" =~ ^[A-Za-z0-9_.-]+$ ]]; then
    echo 'Provide a repository name containing letters, numbers, dots, underscores or hyphens.' >&2
    exit 2
fi
if [ -n "$(git status --porcelain)" ]; then
    echo 'Commit or discard local changes before publishing.' >&2
    exit 1
fi
if git remote get-url origin >/dev/null 2>&1; then
    echo 'An origin remote is already configured. Inspect it and use git push to update it.' >&2
    exit 1
fi
gh repo create "$OWNER/$REPO_NAME" --private --source=. --remote=origin --push
