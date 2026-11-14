"""
Keep-Alive Supervisor and Health Endpoint for Telegram Forwarder Bot.
Ensures the bot stays online 24/7 by:
1. Running an HTTP ping server for uptime monitors (UptimeRobot, cron jobs, health checks).
2. Auto-restarting the Telegram bot process if it crashes or disconnects.
"""

from __future__ import annotations

import asyncio
import http.server
import json
import logging
import os
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

logging.basicConfig(
    format="%(asctime)s - [KeepAlive] - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("KeepAlive")

START_TIME = time.time()
DEFAULT_PORT = int(os.getenv("PORT", 8080))


class HealthCheckHandler(http.server.SimpleHTTPRequestHandler):
    """Responds to uptime ping checks."""

    def do_GET(self) -> None:
        uptime_seconds = int(time.time() - START_TIME)
        status_payload = {
            "status": "healthy",
            "bot": "@Testwala1Bot",
            "uptime_seconds": uptime_seconds,
            "timestamp": time.time(),
        }
        body = json.dumps(status_payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        # Suppress noisy health ping access logs
        return


def start_http_server(port: int = DEFAULT_PORT) -> Optional[socketserver.TCPServer]:
    """Start health check HTTP server on a background daemon thread."""
    try:
        # Allow immediate reuse of the address
        socketserver.TCPServer.allow_reuse_address = True
        server = socketserver.TCPServer(("", port), HealthCheckHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        logger.info("🌐 Keep-alive health check server listening on port %d", port)
        return server
    except Exception as e:
        logger.warning("Could not start keep-alive HTTP server on port %d: %s", port, e)
        return None


def run_supervisor(python_executable: str = sys.executable, script_name: str = "telegram_forwarder.py") -> None:
    """Run the message forwarder bot in a persistent supervisor loop."""
    restart_delay = 3
    max_delay = 60
    project_dir = Path(__file__).resolve().parent
    script_path = Path(script_name)
    if not script_path.is_absolute():
        script_path = project_dir / script_path

    logger.info("🛡️ Keep-alive supervisor active. Launching bot controller...")

    while True:
        logger.info("🚀 Starting child process: %s %s --bot", python_executable, script_path)
        process = subprocess.Popen(
            [python_executable, str(script_path), "--bot"],
            cwd=project_dir,
            stdout=sys.stdout,
            stderr=sys.stderr,
        )

        try:
            return_code = process.wait()
            logger.warning("⚠️ Bot process exited with return code %d", return_code)
        except KeyboardInterrupt:
            logger.info("🛑 Supervisor stopped by user (Ctrl+C). Terminating bot...")
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            sys.exit(0)

        logger.info("🔄 Auto-restarting bot in %d seconds...", restart_delay)
        time.sleep(restart_delay)
        restart_delay = min(restart_delay * 2, max_delay)


def main() -> None:
    port = int(os.getenv("PORT", DEFAULT_PORT))
    start_http_server(port=port)
    run_supervisor()


if __name__ == "__main__":
    main()
