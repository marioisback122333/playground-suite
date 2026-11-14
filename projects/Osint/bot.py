#!/usr/bin/env python3
"""
OSINT Toolkit Telegram Bot Runner.
Starts the OSINT Telegram bot to allow reconnaissance via Telegram chat.
"""

import argparse
import os
import sys

from osint.bot import DEFAULT_BOT_TOKEN, run_bot


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the OSINT Toolkit Telegram Bot")
    parser.add_argument(
        "--token", "-t",
        default=os.environ.get("TELEGRAM_BOT_TOKEN", DEFAULT_BOT_TOKEN),
        help="Telegram Bot Token (default: env TELEGRAM_BOT_TOKEN or hardcoded token)"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=4.0,
        help="Network scanning timeout in seconds (default: 4.0)"
    )
    args = parser.parse_args()

    if not args.token:
        print("[!] Error: No Telegram bot token provided.", file=sys.stderr)
        return 1

    try:
        run_bot(token=args.token, timeout=args.timeout)
        return 0
    except KeyboardInterrupt:
        print("\n[*] Telegram bot stopped by user.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
