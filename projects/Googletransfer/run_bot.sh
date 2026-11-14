#!/usr/bin/env bash
# Script to launch and keep the Telegram Forwarder Bot alive 24/7

echo "🛡️ Starting Telegram Forwarder Bot with 24/7 Keep-Alive..."
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/keep_alive.py"
