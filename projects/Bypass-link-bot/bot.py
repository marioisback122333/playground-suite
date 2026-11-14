#!/usr/bin/env python3
"""Root launcher for Bypass Link Bot."""

import sys
from pathlib import Path

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bypass_link_bot.bot import run_bot

if __name__ == "__main__":
    run_bot()
