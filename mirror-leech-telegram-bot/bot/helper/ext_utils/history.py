import json
import os
from asyncio import Lock
from datetime import datetime, timezone

try:
    from ... import DOWNLOAD_DIR as _DOWNLOAD_DIR
except ImportError:
    _DOWNLOAD_DIR = (
        "/storage/downloads"
        if os.path.exists("/storage")
        else os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "..",
                "..",
                "..",
                "storage",
                "downloads",
            )
        )
    )
from ... import LOGGER


_history_lock = Lock()
_history_path = os.path.join(
    os.path.dirname(_DOWNLOAD_DIR.rstrip("/")), "history.jsonl"
)


async def record_history(listener, status, error=""):
    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": status,
        "name": str(getattr(listener, "name", "") or "Unnamed"),
        "size": int(getattr(listener, "size", 0) or 0),
        "user_id": getattr(listener, "user_id", None),
        "error": str(error)[:1000] if error else "",
    }
    try:
        async with _history_lock:
            os.makedirs(os.path.dirname(_history_path), exist_ok=True)
            with open(_history_path, "a", encoding="utf-8") as history_file:
                history_file.write(json.dumps(entry, ensure_ascii=True) + "\n")
    except OSError as exc:
        LOGGER.warning(f"Unable to write task history: {exc}")


async def read_history(limit=10):
    try:
        async with _history_lock:
            with open(_history_path, encoding="utf-8") as history_file:
                rows = history_file.readlines()[-limit:]
        return [json.loads(row) for row in reversed(rows) if row.strip()]
    except (OSError, json.JSONDecodeError):
        return []
