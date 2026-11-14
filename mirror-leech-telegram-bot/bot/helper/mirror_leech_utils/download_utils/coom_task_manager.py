import os
import json
import time
import hashlib
import asyncio
from typing import Optional, Dict, List


try:
    from .... import LOGGER
except Exception:
    import logging
    LOGGER = logging.getLogger("coom_task_manager")


def get_coom_task_file() -> str:
    candidates = ["/storage", os.path.join(os.getcwd(), "storage")]
    for candidate in candidates:
        if os.path.isdir(candidate):
            return os.path.join(candidate, "coom_tasks.json")

    local = os.path.join(os.getcwd(), "storage")
    try:
        os.makedirs(local, exist_ok=True)
    except OSError:
        pass
    return os.path.join(local, "coom_tasks.json")


def generate_task_id(url: str, media_filter: str = "all", user_id: int = 0) -> str:
    clean_url = url.split("?")[0].strip().lower()
    raw = f"{clean_url}_{media_filter.lower()}_{user_id}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


class CoomTaskManager:
    _lock = asyncio.Lock()
    _tasks: Dict[str, dict] = {}
    _initialized: bool = False

    @classmethod
    def _load_sync(cls) -> dict:
        tfile = get_coom_task_file()
        if os.path.isfile(tfile):
            try:
                with open(tfile, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "tasks" in data:
                        return data
            except Exception as e:
                LOGGER.error(f"Failed to read coom_tasks file: {e}")
        return {"tasks": {}}

    @classmethod
    def _save_sync(cls, data: dict):
        tfile = get_coom_task_file()
        os.makedirs(os.path.dirname(tfile), exist_ok=True)
        # Prune tasks older than 14 days
        now = time.time()
        tasks = data.get("tasks", {})
        to_del = [
            tid for tid, t in tasks.items()
            if (now - t.get("updated_at", 0)) > (14 * 86400) and t.get("status") in ("completed", "cancelled")
        ]
        for tid in to_del:
            del tasks[tid]

        tmp_file = f"{tfile}.tmp"
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_file, tfile)
        except Exception as e:
            LOGGER.error(f"Failed to write coom_tasks file: {e}")
            if os.path.isfile(tmp_file):
                try:
                    os.remove(tmp_file)
                except OSError:
                    pass

    @classmethod
    async def init(cls):
        async with cls._lock:
            if cls._initialized:
                return
            data = await asyncio.to_thread(cls._load_sync)
            cls._tasks = data.get("tasks", {})
            # On startup, mark any 'in_progress' or 'downloading' tasks as 'interrupted'
            updated = False
            for tid, t in cls._tasks.items():
                if t.get("status") in ("in_progress", "downloading", "analyzing"):
                    t["status"] = "interrupted"
                    updated = True
            if updated:
                await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})
            cls._initialized = True

    @classmethod
    async def save_task(cls, task_data: dict) -> str:
        await cls.init()
        async with cls._lock:
            tid = task_data.get("task_id")
            if not tid:
                tid = generate_task_id(
                    task_data.get("url", ""),
                    task_data.get("media_filter", "all"),
                    task_data.get("user_id", 0),
                )
                task_data["task_id"] = tid

            task_data["updated_at"] = time.time()
            if "created_at" not in task_data:
                task_data["created_at"] = time.time()

            cls._tasks[tid] = task_data
            await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})
            return tid

    @classmethod
    async def get_task(cls, task_id: str) -> Optional[dict]:
        await cls.init()
        async with cls._lock:
            return cls._tasks.get(task_id)

    @classmethod
    async def find_task_by_url(cls, url: str, media_filter: str = "all", user_id: int = None) -> Optional[dict]:
        await cls.init()
        clean_url = url.split("?")[0].strip().lower()
        filter_val = (media_filter or "all").lower()
        async with cls._lock:
            for t in cls._tasks.values():
                t_clean = t.get("url", "").split("?")[0].strip().lower()
                t_filter = (t.get("media_filter") or "all").lower()
                if t_clean == clean_url and (filter_val in ("all", t_filter) or t_filter == filter_val):
                    if user_id is None or t.get("user_id") == user_id:
                        return t
        return None

    @classmethod
    async def get_interrupted_tasks(cls, user_id: int = None) -> List[dict]:
        await cls.init()
        async with cls._lock:
            results = []
            for t in cls._tasks.values():
                if t.get("status") in ("interrupted", "failed"):
                    if user_id is None or t.get("user_id") == user_id:
                        results.append(t)
            results.sort(key=lambda x: x.get("updated_at", 0), reverse=True)
            return results

    @classmethod
    async def mark_file_completed(cls, task_id: str, filename: str):
        await cls.init()
        async with cls._lock:
            task = cls._tasks.get(task_id)
            if not task:
                return
            completed = set(task.get("completed_filenames", []))
            if filename not in completed:
                completed.add(filename)
                task["completed_filenames"] = list(completed)
                task["completed_count"] = len(completed)
                task["updated_at"] = time.time()
                await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})

    @classmethod
    async def reset_task(cls, task_id: str):
        await cls.init()
        async with cls._lock:
            task = cls._tasks.get(task_id)
            if task:
                task["completed_filenames"] = []
                task["completed_count"] = 0
                task["status"] = "in_progress"
                task["updated_at"] = time.time()
                await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})

    @classmethod
    async def reset_task_by_url(cls, url: str, user_id: int = None):
        await cls.init()
        clean_url = url.split("?")[0].strip().lower()
        async with cls._lock:
            for t in cls._tasks.values():
                t_clean = t.get("url", "").split("?")[0].strip().lower()
                if t_clean == clean_url:
                    if user_id is None or t.get("user_id") == user_id:
                        t["completed_filenames"] = []
                        t["completed_count"] = 0
                        t["status"] = "in_progress"
                        t["updated_at"] = time.time()
            await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})

    @classmethod
    async def update_task_status(cls, task_id: str, status: str):
        await cls.init()
        async with cls._lock:
            task = cls._tasks.get(task_id)
            if not task:
                return
            task["status"] = status
            task["updated_at"] = time.time()
            await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})

    @classmethod
    async def update_task(cls, task_id: str, updates: dict):
        await cls.init()
        async with cls._lock:
            task = cls._tasks.get(task_id)
            if not task:
                return
            task.update(updates)
            task["updated_at"] = time.time()
            await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})

    @classmethod
    async def delete_task(cls, task_id: str) -> bool:
        await cls.init()
        async with cls._lock:
            if task_id in cls._tasks:
                del cls._tasks[task_id]
                await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})
                return True
            return False

    @classmethod
    async def clear_interrupted(cls, user_id: int = None) -> int:
        await cls.init()
        async with cls._lock:
            to_del = []
            for tid, t in cls._tasks.items():
                if t.get("status") in ("interrupted", "failed"):
                    if user_id is None or t.get("user_id") == user_id:
                        to_del.append(tid)
            for tid in to_del:
                del cls._tasks[tid]
            if to_del:
                await asyncio.to_thread(cls._save_sync, {"tasks": cls._tasks})
            return len(to_del)
