#!/usr/bin/env python3
"""
Animal Tinder Web Application runner.
Run this script to launch the Animal Tinder Web Server.
"""

import uvicorn
from animal_tinder.web import app

if __name__ == "__main__":
    print("🐾 Starting Animal Tinder Web Application on http://127.0.0.1:8000 ...")
    uvicorn.run(app, host="127.0.0.1", port=8000)
