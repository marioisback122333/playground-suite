#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-}" in backup|restore) exec bash "$ROOT/setup.sh" "$@" ;; *) echo "Usage: transport.sh backup|restore ARCHIVE.enc" >&2; exit 2 ;; esac
