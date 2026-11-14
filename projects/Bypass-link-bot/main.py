#!/usr/bin/env python3
"""Root main launcher for Bypass Link Bot."""

import sys
from pathlib import Path

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    # If URL or options are passed, run the CLI; otherwise start the Telegram bot
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--bot"):
        from bypass_link_bot.cli import main
        main()
    else:
        from bypass_link_bot.bot import run_bot
        run_bot()
