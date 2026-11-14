import os
import json
import time
import shutil
import asyncio
from asyncio import Lock
from typing import Optional
from html import escape


try:
    from ... import LOGGER
except Exception:
    import logging
    LOGGER = logging.getLogger("persistent_queue")

QUEUE_FILE_OVERRIDE = None
MIN_FREE_DISK_BYTES = 1500 * 1024 * 1024  # 1.5 GB minimum free disk space safeguard


def get_persistent_queue_file() -> str:
    global QUEUE_FILE_OVERRIDE
    if QUEUE_FILE_OVERRIDE:
        return QUEUE_FILE_OVERRIDE

    candidates = ["/storage", os.path.join(os.getcwd(), "storage")]
    for candidate in candidates:
        if os.path.isdir(candidate):
            return os.path.join(candidate, "persistent_batch_queue.json")

    local = os.path.join(os.getcwd(), "storage")
    try:
        os.makedirs(local, exist_ok=True)
    except OSError:
        pass
    return os.path.join(local, "persistent_batch_queue.json")


def _readable_size(size_bytes: int) -> str:
    if not size_bytes:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    sz = float(size_bytes)
    i = 0
    while sz >= 1024 and i < len(units) - 1:
        sz /= 1024
        i += 1
    return f"{sz:.2f} {units[i]}"


class PersistentQueueManager:
    _lock = Lock()
    _batches: dict = {}
    _task_to_batch: dict = {}  # mid (task_id) -> (batch_id, item_index)
    _initialized: bool = False
    _batch_counter: int = 0

    @classmethod
    def _load_sync(cls) -> dict:
        qfile = get_persistent_queue_file()
        if os.path.isfile(qfile):
            try:
                with open(qfile, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "batches" in data:
                        return data
            except Exception as e:
                LOGGER.error(f"Failed to read persistent queue file: {e}")
        return {"batches": {}}

    @classmethod
    def _prune_stale_batches(cls, batches: dict):
        now = time.time()
        past = [
            (bid, b) for bid, b in batches.items()
            if b.get("status") in ("completed", "cancelled")
        ]
        to_delete = set()
        for bid, b in past:
            updated = b.get("updated_at") or b.get("created_at") or 0
            if (now - updated) > (14 * 86400):
                to_delete.add(bid)

        remaining_past = [(bid, b) for bid, b in past if bid not in to_delete]
        if len(remaining_past) > 50:
            remaining_past.sort(key=lambda x: x[1].get("updated_at", 0))
            for bid, _ in remaining_past[:len(remaining_past) - 50]:
                to_delete.add(bid)

        for bid in to_delete:
            del batches[bid]

    @classmethod
    def _save_sync(cls, data: dict):
        qfile = get_persistent_queue_file()
        os.makedirs(os.path.dirname(qfile), exist_ok=True)
        cls._prune_stale_batches(data.get("batches", {}))
        tmp_file = f"{qfile}.tmp"
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_file, qfile)
        except Exception as e:
            LOGGER.error(f"Failed to write persistent queue file: {e}")
            if os.path.exists(tmp_file):
                try:
                    os.remove(tmp_file)
                except OSError:
                    pass

    @classmethod
    async def _cancel_active_task(cls, mid: int):
        if not mid:
            return
        try:
            from ... import task_dict, task_dict_lock
            task = None
            if task_dict_lock:
                async with task_dict_lock:
                    task = task_dict.get(mid)
            elif task_dict is not None:
                task = task_dict.get(mid)
            if task:
                obj = task.task()
                if hasattr(obj, "cancel_task"):
                    await obj.cancel_task()
                LOGGER.info(f"PersistentQueue: Cancelled running active task mid={mid}")
        except Exception as e:
            LOGGER.warning(f"PersistentQueue: Could not cancel active task {mid}: {e}")

    @classmethod
    async def init(cls):
        async with cls._lock:
            if not cls._initialized:
                data = cls._load_sync()
                cls._batches = data.get("batches", {})
                cls._initialized = True

    @classmethod
    async def create_batch(
        cls,
        name: str,
        chat_id: int,
        user_id: int,
        user_tag: str,
        action: str,
        tag: str = "",
        auto_extract: bool = False,
        up_dest: str = "",
        files: Optional[list[dict]] = None,
        is_jd: bool = False,
        is_leech: bool = True,
    ) -> str:
        await cls.init()
        cls._batch_counter += 1
        batch_id = f"batch_{int(time.time())}_{user_id}_{cls._batch_counter}"
        items = []
        for idx, f in enumerate(files or []):
            sz = int(f.get("size", 0))
            items.append({
                "index": idx,
                "name": f.get("name") or f"File_{idx + 1}",
                "url": f.get("url") or "",
                "size": sz,
                "readable_size": f.get("readable_size") or _readable_size(sz),
                "status": "pending",  # pending | downloading | uploading | completed | failed
                "task_id": None,
                "error": None,
                "completed_at": None,
                "tg_link": "",
            })

        if is_leech and not up_dest:
            try:
                from ...core.config_manager import Config
                from ...helper.telegram_helper.message_utils import user_data
                u_dict = user_data.get(user_id, {})
                up_dest = u_dict.get("LEECH_DUMP_CHAT") or Config.LEECH_DUMP_CHAT or ""
            except Exception:
                pass

        if up_dest:
            up_dest = str(up_dest).strip()

        batch_record = {
            "batch_id": batch_id,
            "name": name,
            "chat_id": chat_id,
            "user_id": user_id,
            "user_tag": user_tag,
            "action": action,
            "tag": tag,
            "auto_extract": auto_extract,
            "up_dest": up_dest,
            "is_jd": is_jd,
            "is_leech": is_leech,
            "status": "in_progress",  # in_progress | completed | cancelled | paused
            "created_at": time.time(),
            "updated_at": time.time(),
            "current_index": 0,
            "items": items,
            "intro_posted": False,
            "intro_msg_id": None,
            "pinned_index_id": None,
            "pinned_index_link": "",
        }

        async with cls._lock:
            cls._batches[batch_id] = batch_record
            cls._save_sync({"batches": cls._batches})

        LOGGER.info(
            f"PersistentQueue: Created batch {batch_id} ('{name}') with {len(items)} items."
        )
        return batch_id

    @classmethod
    def _parse_dest(cls, dest):
        if not dest:
            return None, None
        dest_str = str(dest).strip()
        for prefix in ("b:", "u:", "h:"):
            if dest_str.startswith(prefix):
                dest_str = dest_str[len(prefix):]
        thread_id = None
        if "|" in dest_str:
            parts = dest_str.split("|", 1)
            dest_id = int(parts[0]) if parts[0].lstrip("-").isdigit() else parts[0]
            thread_id = int(parts[1]) if parts[1].isdigit() else parts[1]
        elif dest_str.lstrip("-").isdigit():
            dest_id = int(dest_str)
        else:
            dest_id = dest_str
        return dest_id, thread_id

    @classmethod
    def _detect_provider(cls, batch: dict) -> str:
        items = batch.get("items", [])
        urls = " ".join(it.get("url", "") for it in items[:5]).lower()
        action = batch.get("action", "").lower()
        if "mega.nz" in urls or "mega" in action or "mmirror" in action:
            return "MEGA.nz ☁️"
        if "drive.google.com" in urls or "drive" in action or "dmirror" in action:
            return "Google Drive 📁"
        if urls.startswith("magnet:") or ".torrent" in urls:
            return "Torrent 🧲"
        if urls.startswith("http"):
            return "Direct Web Link 🌐"
        if batch.get("is_jd"):
            return "JDownloader 📦"
        return "Cloud Drive / Web 🌐"

    @classmethod
    async def _post_batch_intro(cls, batch: dict, client=None):
        if batch.get("intro_posted"):
            return
        up_dest = batch.get("up_dest")
        if not up_dest and batch.get("is_leech", True):
            try:
                from ...core.config_manager import Config
                from ...helper.telegram_helper.message_utils import user_data
                u_dict = user_data.get(batch.get("user_id"), {})
                up_dest = u_dict.get("LEECH_DUMP_CHAT") or Config.LEECH_DUMP_CHAT or ""
                if up_dest:
                    batch["up_dest"] = str(up_dest).strip()
            except Exception:
                pass

        if not up_dest:
            return

        dest_id, thread_id = cls._parse_dest(up_dest)
        if not dest_id:
            return

        if not client:
            try:
                from ...core.telegram_manager import TgClient
                client = TgClient.bot
            except Exception:
                pass
        if not client:
            return

        name = batch.get("name", "Batch Collection")
        items = batch.get("items", [])
        total_items = len(items)
        total_size = sum(int(it.get("size", 0)) for it in items)
        size_disp = _readable_size(total_size) if total_size > 0 else "Calculating..."
        user_tag = batch.get("user_tag", "")
        provider = cls._detect_provider(batch)

        intro_text = (
            f"╭──「 📂 <b>BATCH COLLECTION</b> 」\n"
            f"│ 📁 <b>Folder / Drive:</b> <code>{escape(name)}</code>\n"
            f"│ 🌐 <b>Source:</b> {provider}\n"
            f"│ 📦 <b>Total Files:</b> <code>{total_items}</code>\n"
            f"│ 💾 <b>Estimated Size:</b> <code>{size_disp}</code>\n"
        )
        if user_tag:
            intro_text += f"│ 👤 <b>Requested By:</b> {user_tag}\n"
        intro_text += (
            f"╰────────────────────────\n"
            f"⬇️ <i>Starting download & forwarding files to this channel below...</i>"
        )

        try:
            send_kwargs = {"chat_id": dest_id, "text": intro_text}
            if thread_id:
                send_kwargs["message_thread_id"] = thread_id
            intro_msg = await client.send_message(**send_kwargs)
            async with cls._lock:
                batch["intro_posted"] = True
                if intro_msg:
                    batch["intro_msg_id"] = getattr(intro_msg, "id", None)
                cls._save_sync({"batches": cls._batches})
            LOGGER.info(
                f"PersistentQueue: Posted batch intro card to dump chat {dest_id} for batch {batch.get('batch_id')}"
            )
        except Exception as e:
            LOGGER.error(f"PersistentQueue: Failed to post intro to {up_dest}: {e}")
            async with cls._lock:
                batch["intro_posted"] = True


    @classmethod
    async def get_batch(cls, batch_id: str) -> Optional[dict]:
        await cls.init()
        async with cls._lock:
            return cls._batches.get(batch_id)

    @classmethod
    async def get_active_batches(cls, include_paused: bool = True) -> list[dict]:
        await cls.init()
        valid_statuses = ("in_progress", "paused") if include_paused else ("in_progress",)
        async with cls._lock:
            return [
                b for b in cls._batches.values()
                if b.get("status") in valid_statuses
                and any(it.get("status") in ("pending", "downloading", "uploading") for it in b.get("items", []))
            ]

    @classmethod
    async def cancel_batch(cls, batch_id: str) -> bool:
        await cls.init()
        active_mids_to_cancel = []
        async with cls._lock:
            batch = cls._batches.get(batch_id)
            if not batch:
                return False
            batch["status"] = "cancelled"
            batch["updated_at"] = time.time()
            for it in batch.get("items", []):
                if it["status"] in ("pending", "downloading", "uploading"):
                    it["status"] = "cancelled"
                if it.get("task_id"):
                    active_mids_to_cancel.append(it["task_id"])
            cls._save_sync({"batches": cls._batches})

        for mid, (b_id, _) in list(cls._task_to_batch.items()):
            if b_id == batch_id:
                active_mids_to_cancel.append(mid)
                del cls._task_to_batch[mid]

        for mid in set(active_mids_to_cancel):
            await cls._cancel_active_task(mid)

        LOGGER.info(f"PersistentQueue: Batch {batch_id} cancelled.")
        return True

    @classmethod
    async def cancel_all_batches(cls, user_id=None) -> int:
        await cls.init()
        to_cancel = []
        async with cls._lock:
            for bid, batch in cls._batches.items():
                if batch.get("status") in ("in_progress", "paused"):
                    if user_id is None or str(batch.get("user_id")) == str(user_id):
                        to_cancel.append(bid)

        cancelled_count = 0
        for bid in to_cancel:
            if await cls.cancel_batch(bid):
                cancelled_count += 1

        LOGGER.info(f"PersistentQueue: Cancelled {cancelled_count} active/paused batch(es).")
        return cancelled_count

    @classmethod
    async def pause_batch(cls, batch_id: str) -> bool:
        await cls.init()
        active_mids_to_cancel = []
        async with cls._lock:
            batch = cls._batches.get(batch_id)
            if not batch or batch.get("status") != "in_progress":
                return False
            batch["status"] = "paused"
            batch["updated_at"] = time.time()
            for it in batch.get("items", []):
                if it["status"] in ("downloading", "uploading"):
                    it["status"] = "pending"
                    if it.get("task_id"):
                        active_mids_to_cancel.append(it["task_id"])
                        it["task_id"] = None
            cls._save_sync({"batches": cls._batches})

        for mid, (b_id, _) in list(cls._task_to_batch.items()):
            if b_id == batch_id:
                active_mids_to_cancel.append(mid)
                del cls._task_to_batch[mid]

        for mid in set(active_mids_to_cancel):
            await cls._cancel_active_task(mid)

        LOGGER.info(f"PersistentQueue: Batch {batch_id} paused.")
        return True

    @classmethod
    async def resume_batch(cls, batch_id: str, client=None) -> bool:
        await cls.init()
        async with cls._lock:
            batch = cls._batches.get(batch_id)
            if not batch or batch.get("status") != "paused":
                return False
            batch["status"] = "in_progress"
            batch["updated_at"] = time.time()
            cls._save_sync({"batches": cls._batches})

        LOGGER.info(f"PersistentQueue: Batch {batch_id} resumed.")
        return await cls.dispatch_next(batch_id, client)

    @classmethod
    async def pause_all_batches(cls, user_id=None) -> int:
        await cls.init()
        to_pause = []
        async with cls._lock:
            for bid, batch in cls._batches.items():
                if batch.get("status") == "in_progress":
                    if user_id is None or str(batch.get("user_id")) == str(user_id):
                        to_pause.append(bid)
        count = 0
        for bid in to_pause:
            if await cls.pause_batch(bid):
                count += 1
        return count

    @classmethod
    async def resume_all_batches(cls, user_id=None, client=None) -> int:
        await cls.init()
        to_resume = []
        async with cls._lock:
            for bid, batch in cls._batches.items():
                if batch.get("status") == "paused":
                    if user_id is None or str(batch.get("user_id")) == str(user_id):
                        to_resume.append(bid)
        count = 0
        for bid in to_resume:
            if await cls.resume_batch(bid, client):
                count += 1
        return count

    @classmethod
    async def retry_batch(cls, batch_id: str, client=None) -> int:
        await cls.init()
        retried_count = 0
        async with cls._lock:
            batch = cls._batches.get(batch_id)
            if not batch:
                return 0
            items = batch.get("items", [])
            for it in items:
                if it.get("status") == "failed":
                    it["status"] = "pending"
                    it["error"] = None
                    it["task_id"] = None
                    retried_count += 1
            if retried_count > 0:
                batch["status"] = "in_progress"
                batch["updated_at"] = time.time()
                cls._save_sync({"batches": cls._batches})

        if retried_count > 0:
            LOGGER.info(f"PersistentQueue: Batch {batch_id} retrying {retried_count} failed items.")
            await cls.dispatch_next(batch_id, client)
        return retried_count

    @classmethod
    def check_disk_space(cls, item_size: int = 0) -> tuple[bool, int]:
        """
        Validates whether sufficient disk space is available before dispatching next item.
        Requires at least 1.5 GB free disk or (item_size + 500 MB), whichever is larger.
        """
        req = max(MIN_FREE_DISK_BYTES, int(item_size or 0) + (500 * 1024 * 1024))
        try:
            path = "/"
            for candidate in ["/storage", os.getcwd()]:
                if os.path.isdir(candidate):
                    path = candidate
                    break
            free_bytes = shutil.disk_usage(path).free
            return (free_bytes >= req, free_bytes)
        except Exception as e:
            LOGGER.warning(f"PersistentQueue: check_disk_space failed: {e}")
            return (True, 100 * 1024 * 1024 * 1024)

    @classmethod
    async def dispatch_next(cls, batch_id: str, client=None) -> bool:
        await cls.init()
        low_disk_info = None
        complete_info = None
        next_item = None
        batch_to_execute = None

        async with cls._lock:
            batch = cls._batches.get(batch_id)
            if not batch or batch.get("status") in ("cancelled", "paused"):
                return False

            items = batch.get("items", [])
            for it in items:
                if it.get("status") == "pending":
                    next_item = it
                    break

            if not next_item:
                completed = sum(1 for it in items if it.get("status") == "completed")
                failed = sum(1 for it in items if it.get("status") == "failed")
                total = len(items)
                total_bytes = sum(int(it.get("size", 0)) for it in items if it.get("status") == "completed")
                batch["status"] = "completed"
                batch["updated_at"] = time.time()
                cls._save_sync({"batches": cls._batches})
                complete_info = (batch, completed, failed, total, total_bytes)
            else:
                has_space, free_bytes = cls.check_disk_space(next_item.get("size", 0))
                if not has_space:
                    try:
                        from ...modules.services import clean_transcode_cache_sync
                        clean_transcode_cache_sync()
                        has_space, free_bytes = cls.check_disk_space(next_item.get("size", 0))
                    except Exception:
                        pass

                if not has_space:
                    batch["status"] = "paused"
                    batch["updated_at"] = time.time()
                    cls._save_sync({"batches": cls._batches})
                    low_disk_info = (batch, free_bytes)
                else:
                    next_item["status"] = "downloading"
                    batch["current_index"] = next_item["index"]
                    batch["updated_at"] = time.time()
                    cls._save_sync({"batches": cls._batches})
                    batch_to_execute = batch

        if complete_info:
            b, completed, failed, total, total_bytes = complete_info
            if not client:
                try:
                    from ...core.telegram_manager import TgClient
                    client = TgClient.bot
                except Exception:
                    pass
            if client:
                await cls._post_and_pin_batch_index(
                    b, client, completed, failed, total, total_bytes
                )
            return False

        if low_disk_info:
            b, free_bytes = low_disk_info
            LOGGER.warning(
                f"PersistentQueue: Low disk space ({_readable_size(free_bytes)} free). Auto-paused batch {b['batch_id']}."
            )
            if not client:
                try:
                    from ...core.telegram_manager import TgClient
                    client = TgClient.bot
                except Exception:
                    pass
            if client:
                try:
                    await client.send_message(
                        chat_id=b["chat_id"],
                        text=(
                            f"⚠️ <b>Batch Auto-Paused: Low Disk Space!</b>\n"
                            f"📂 <b>Folder:</b> <code>{b['name']}</code>\n"
                            f"💾 <b>Available Space:</b> <code>{_readable_size(free_bytes)}</code> (Required: &gt; 1.5 GB)\n"
                            f"🛡️ <i>Batch paused to prevent out-of-disk crashes. Free up space and send <code>/resumebatch {b['batch_id']}</code> to continue.</i>"
                        ),
                    )
                except Exception as e:
                    LOGGER.error(f"PersistentQueue: Failed to send low disk alert: {e}")
            return False

        if batch_to_execute:
            await cls._post_batch_intro(batch_to_execute, client)

        return await cls._execute_item(batch_to_execute, next_item, client)

    @classmethod
    async def _execute_item(cls, batch: dict, item: dict, client=None) -> bool:
        url = item.get("url", "")
        name = item.get("name", "File")
        idx = item.get("index", 0)
        total = len(batch.get("items", []))
        tag = batch.get("tag", "")
        auto_extract = batch.get("auto_extract", False)
        ext_flag = " -e" if auto_extract else ""
        up_dest = batch.get("up_dest", "")
        up_flag = f" -up {up_dest}" if up_dest else ""
        is_leech = batch.get("is_leech", True)
        is_jd = batch.get("is_jd", False)

        try:
            from ..ext_utils.links_utils import is_rclone_path
        except Exception:
            def is_rclone_path(p):
                return False

        item_is_jd = is_jd and not (is_rclone_path(url) or url.startswith("mega:"))
        if item_is_jd:
            cmd_text = f"/jdleech {url}{tag}{ext_flag}" if is_leech else f"/jdmirror {url}{up_flag}{ext_flag}"
        else:
            cmd_text = f"/leech {url}{tag}{ext_flag}" if is_leech else f"/mirror {url}{up_flag}{ext_flag}"

        if not client:
            try:
                from ...core.telegram_manager import TgClient
                client = TgClient.bot
            except Exception:
                pass

        if not client:
            LOGGER.error("PersistentQueue: client not available to dispatch item.")
            return False

        try:
            from ...modules.mirror_leech import Mirror
            status_text = (
                f"📥 <b>[Batch Sequential Leech] ({idx + 1}/{total})</b>\n"
                f"📁 <code>{name}</code> ({item.get('readable_size', '')})\n"
                f"📂 Batch: <code>{batch['name']}</code>\n"
                f"<code>{cmd_text}</code>"
            )
            task_msg = await client.send_message(chat_id=batch["chat_id"], text=status_text)
            task_msg.from_user = type("UserObj", (), {
                "id": batch["user_id"],
                "username": "",
                "mention": batch["user_tag"]
            })()
            task_msg.text = cmd_text

            async with cls._lock:
                item["task_id"] = task_msg.id
                cls._task_to_batch[task_msg.id] = (batch["batch_id"], idx)
                cls._save_sync({"batches": cls._batches})

            mirror = Mirror(client, task_msg, is_leech=is_leech, is_jd=item_is_jd)
            mirror.batch_id = batch["batch_id"]
            mirror.batch_item_index = idx
            mirror.batch_name = batch.get("name", "")
            mirror.batch_total = total
            mirror.batch_up_dest = up_dest
            await mirror.new_event()
            return True
        except Exception as e:
            LOGGER.error(f"PersistentQueue dispatch item error: {e}")
            async with cls._lock:
                item["status"] = "failed"
                item["error"] = str(e)
                cls._save_sync({"batches": cls._batches})
            # Advance to next item to avoid batch stall
            return await cls.dispatch_next(batch["batch_id"], client)

    @classmethod
    async def on_task_complete(cls, listener):
        mid = getattr(listener, "mid", None)
        batch_id = getattr(listener, "batch_id", None)
        item_index = getattr(listener, "batch_item_index", None)

        if not batch_id and mid in cls._task_to_batch:
            batch_id, item_index = cls._task_to_batch[mid]

        if not batch_id or batch_id not in cls._batches:
            return

        async with cls._lock:
            batch = cls._batches[batch_id]
            if batch.get("status") in ("cancelled", "paused"):
                if mid in cls._task_to_batch:
                    del cls._task_to_batch[mid]
                return

            items = batch.get("items", [])
            if 0 <= item_index < len(items):
                items[item_index]["status"] = "completed"
                items[item_index]["completed_at"] = time.time()
                link = getattr(listener, "uploaded_msg_link", None)
                if not link and getattr(listener, "uploaded_files", None):
                    uploaded_files = listener.uploaded_files
                    if isinstance(uploaded_files, dict) and uploaded_files:
                        link = list(uploaded_files.keys())[-1]
                if link:
                    items[item_index]["tg_link"] = link
                if hasattr(listener, "size") and listener.size:
                    items[item_index]["size"] = listener.size
                    items[item_index]["readable_size"] = _readable_size(listener.size)
                cls._save_sync({"batches": cls._batches})
            if mid in cls._task_to_batch:
                del cls._task_to_batch[mid]

        LOGGER.info(
            f"PersistentQueue: Batch {batch_id} ('{batch.get('name')}') finished item #{item_index + 1}."
        )
        client = getattr(listener, "client", None)
        await cls.dispatch_next(batch_id, client)

    @classmethod
    async def on_task_error(cls, listener, error):
        mid = getattr(listener, "mid", None)
        batch_id = getattr(listener, "batch_id", None)
        item_index = getattr(listener, "batch_item_index", None)

        if not batch_id and mid in cls._task_to_batch:
            batch_id, item_index = cls._task_to_batch[mid]

        if not batch_id or batch_id not in cls._batches:
            return

        async with cls._lock:
            batch = cls._batches[batch_id]
            if batch.get("status") in ("cancelled", "paused"):
                if mid in cls._task_to_batch:
                    del cls._task_to_batch[mid]
                return

            items = batch.get("items", [])
            if 0 <= item_index < len(items):
                items[item_index]["status"] = "failed"
                items[item_index]["error"] = str(error)
                cls._save_sync({"batches": cls._batches})
            if mid in cls._task_to_batch:
                del cls._task_to_batch[mid]

        LOGGER.warning(
            f"PersistentQueue: Batch {batch_id} item #{item_index + 1} error: {error}."
        )
        client = getattr(listener, "client", None)
        await cls.dispatch_next(batch_id, client)

    @classmethod
    async def resume_all_pending_batches(cls, client=None):
        await cls.init()
        to_resume = []
        async with cls._lock:
            for b_id, batch in cls._batches.items():
                if batch.get("status") == "in_progress":
                    items = batch.get("items", [])
                    # Reset interrupted downloading/uploading items back to pending
                    for it in items:
                        if it.get("status") in ("downloading", "uploading"):
                            it["status"] = "pending"
                    if any(it.get("status") == "pending" for it in items):
                        to_resume.append(b_id)
            if to_resume:
                cls._save_sync({"batches": cls._batches})

        if not to_resume:
            LOGGER.info("PersistentQueue: No pending batches to resume.")
            return

        LOGGER.info(f"PersistentQueue: Resuming {len(to_resume)} interrupted batches on startup.")
        for b_id in to_resume:
            batch = cls._batches.get(b_id)
            if not batch:
                continue
            completed = sum(1 for it in batch["items"] if it.get("status") == "completed")
            total = len(batch["items"])
            next_it = next((it for it in batch["items"] if it.get("status") == "pending"), None)
            if next_it and client:
                try:
                    await client.send_message(
                        chat_id=batch["chat_id"],
                        text=(
                            f"🔄 <b>Resuming Batch Download After Restart!</b>\n"
                            f"📂 <b>Folder:</b> <code>{batch['name']}</code>\n"
                            f"📊 <b>Progress:</b> {completed}/{total} files already completed\n"
                            f"▶️ <b>Next File:</b> <code>{next_it['name']}</code>\n"
                            f"🛡️ <i>Crash-resilient queue active: Completed files preserved.</i>"
                        ),
                    )
                except Exception as e:
                    LOGGER.error(f"Failed to send resume notification: {e}")
            await cls.dispatch_next(b_id, client)

    @classmethod
    async def get_status_report(cls) -> str:
        await cls.init()
        async with cls._lock:
            if not cls._batches:
                return "📭 <b>No active or past persistent batch queues found.</b>"

            active = [b for b in cls._batches.values() if b.get("status") == "in_progress"]
            paused = [b for b in cls._batches.values() if b.get("status") == "paused"]
            past = [b for b in cls._batches.values() if b.get("status") in ("completed", "cancelled")]

            report = "╭──「 📋 <b>PERSISTENT BATCH QUEUES</b> 」\n"
            if not active and not paused:
                report += "│ <i>No batches currently running or paused.</i>\n"
            else:
                for b in active:
                    items = b.get("items", [])
                    total = len(items)
                    done = sum(1 for it in items if it.get("status") == "completed")
                    failed = sum(1 for it in items if it.get("status") == "failed")
                    current = next((it for it in items if it.get("status") in ("downloading", "uploading")), None)
                    curr_name = current["name"] if current else "Idle"

                    pct = int((done / total) * 100) if total else 0
                    bar_len = 10
                    filled = int(round(bar_len * done / float(total))) if total else 0
                    bar = "▰" * filled + "▱" * (bar_len - filled)

                    report += (
                        f"├ 🚀 <b>{b['name']}</b>\n"
                        f"│  ID: <code>{b['batch_id']}</code>\n"
                        f"│  Progress: <code>[{bar}]</code> {pct}% ({done}/{total})\n"
                        f"│  Current: <code>{curr_name}</code>\n"
                    )
                    if failed:
                        report += f"│  ⚠️ Failed items: {failed} (use <code>/retrybatch {b['batch_id']}</code>)\n"

                for b in paused:
                    items = b.get("items", [])
                    total = len(items)
                    done = sum(1 for it in items if it.get("status") == "completed")
                    failed = sum(1 for it in items if it.get("status") == "failed")
                    pct = int((done / total) * 100) if total else 0

                    report += (
                        f"├ ⏸ <b>[PAUSED] {b['name']}</b>\n"
                        f"│  ID: <code>{b['batch_id']}</code>\n"
                        f"│  Progress: {pct}% ({done}/{total} done)\n"
                    )
                    if failed:
                        report += f"│  ⚠️ Failed items: {failed}\n"

            if past:
                report += "├────────────────────────\n"
                report += "│ <b>Recent Batches:</b>\n"
                for b in list(past)[-3:]:
                    items = b.get("items", [])
                    done = sum(1 for it in items if it.get("status") == "completed")
                    total = len(items)
                    status_icon = "✅" if b.get("status") == "completed" else "🛑"
                    report += f"│  {status_icon} <b>{b['name']}</b> ({done}/{total}) — <i>{b.get('status')}</i>\n"

            report += "╰────────────────────────\n"
            report += "💡 <i>Commands: <code>/cancelallbatch</code>, <code>/cancelbatch &lt;id&gt;</code>, <code>/pausebatch &lt;id&gt;</code>, <code>/resumebatch &lt;id&gt;</code>, <code>/retrybatch &lt;id&gt;</code></i>"
            return report

    @classmethod
    async def _post_and_pin_batch_index(
        cls, batch: dict, client, completed: int, failed: int, total: int, total_bytes: int
    ):
        try:
            from html import escape
        except ImportError:
            def escape(s):
                return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        provider = cls._detect_provider(batch)
        header = (
            f"🎉 <b>Batch Download Completed!</b>\n"
            f"╭──「 📑 <b>MASTER BATCH INDEX</b> 」\n"
            f"│ 📁 <b>Folder / Drive:</b> <code>{escape(batch.get('name', 'Batch'))}</code>\n"
            f"│ 🌐 <b>Source:</b> {provider}\n"
            f"│ 📊 <b>Status:</b> {completed}/{total} completed"
        )
        if failed:
            header += f" (⚠️ {failed} failed)"
        header += (
            f"\n│ 💾 <b>Total Size:</b> {_readable_size(total_bytes)}\n"
        )
        if batch.get("user_tag"):
            header += f"│ 👤 <b>Requested By:</b> {batch.get('user_tag', '')}\n"
        header += (
            f"╰────────────────────────\n\n"
            f"<b>📚 Table of Contents:</b>\n"
        )

        items = batch.get("items", [])
        lines = []
        for it in items:
            idx = it.get("index", 0) + 1
            name = escape(it.get("name", "File"))
            sz_str = it.get("readable_size", "")
            sz_disp = f" <code>({sz_str})</code>" if sz_str else ""
            status = it.get("status", "")
            link = it.get("tg_link", "")

            if status == "completed":
                if link:
                    lines.append(f"{idx:02d}. ✅ <a href='{link}'>{name}</a>{sz_disp}")
                else:
                    lines.append(f"{idx:02d}. ✅ <code>{name}</code>{sz_disp}")
            elif status == "failed":
                err = it.get("error", "Error")
                lines.append(f"{idx:02d}. ❌ <s>{name}</s> <i>({escape(str(err)[:30])})</i>")
            else:
                lines.append(f"{idx:02d}. ⚠️ <code>{name}</code> <i>({status})</i>")

        footer = "\n\n📌 <i>Pinned for quick navigation.</i>"

        up_dest = batch.get("up_dest")
        if not up_dest and batch.get("is_leech", True):
            try:
                from ...core.config_manager import Config
                from ...helper.telegram_helper.message_utils import user_data
                u_dict = user_data.get(batch.get("user_id"), {})
                up_dest = u_dict.get("LEECH_DUMP_CHAT") or Config.LEECH_DUMP_CHAT or ""
                if up_dest:
                    batch["up_dest"] = str(up_dest).strip()
            except Exception:
                pass

        chat_id = batch.get("chat_id")

        chunks = []
        current_chunk = header
        for line in lines:
            if len((current_chunk + line + "\n" + footer).encode()) > 3800:
                chunks.append(current_chunk)
                current_chunk = "📑 <b>BATCH INDEX (Cont.)</b>\n\n" + line + "\n"
            else:
                current_chunk += line + "\n"
        current_chunk += footer
        chunks.append(current_chunk)

        pinned_link = ""

        if up_dest:
            dest_id, thread_id = cls._parse_dest(up_dest)
            first_msg = None
            try:
                for c_idx, chunk in enumerate(chunks):
                    send_kwargs = {"chat_id": dest_id, "text": chunk}
                    if thread_id:
                        send_kwargs["message_thread_id"] = thread_id
                    sent = await client.send_message(**send_kwargs)
                    if c_idx == 0:
                        first_msg = sent
                    await asyncio.sleep(1)

                if first_msg:
                    try:
                        if hasattr(first_msg, "pin"):
                            await first_msg.pin(disable_notification=True, both_sides=True)
                        elif hasattr(client, "pin_chat_message"):
                            await client.pin_chat_message(
                                chat_id=dest_id,
                                message_id=first_msg.id,
                                disable_notification=True,
                                both_sides=True,
                            )
                        LOGGER.info(
                            f"PersistentQueue: Master index pinned in dump chat {dest_id} (msg: {getattr(first_msg, 'id', 'unknown')})"
                        )
                    except Exception as pin_err:
                        LOGGER.warning(f"PersistentQueue: Could not pin master index in dump chat {dest_id}: {pin_err}")

                    pinned_link = getattr(first_msg, "link", "") or ""
                    if not pinned_link and getattr(first_msg, "chat", None):
                        chat = first_msg.chat
                        if getattr(chat, "username", None):
                            pinned_link = f"https://t.me/{chat.username}/{first_msg.id}"
                        elif str(chat.id).startswith("-100"):
                            pinned_link = f"https://t.me/c/{str(chat.id)[4:]}/{first_msg.id}"

                    async with cls._lock:
                        batch["pinned_index_id"] = getattr(first_msg, "id", None)
                        batch["pinned_index_link"] = pinned_link
                        cls._save_sync({"batches": cls._batches})

            except Exception as send_err:
                LOGGER.error(f"PersistentQueue: Failed to send index to dump chat {dest_id}: {send_err}")

            # Notify user in private bot chat WITHOUT pinning in bot chat
            if chat_id and str(chat_id) != str(dest_id):
                user_msg = (
                    f"🎉 <b>Batch Download Completed!</b>\n"
                    f"╭──「 📂 <b>{escape(batch.get('name', 'Batch'))}</b> 」\n"
                    f"│ 📊 <b>Status:</b> {completed}/{total} completed"
                )
                if failed:
                    user_msg += f" (⚠️ {failed} failed)"
                user_msg += (
                    f"\n│ 💾 <b>Total Size:</b> {_readable_size(total_bytes)}\n"
                )
                if batch.get("user_tag"):
                    user_msg += f"│ 👤 <b>cc:</b> {batch.get('user_tag', '')}\n"
                user_msg += "╰────────────────────────\n"
                if pinned_link:
                    user_msg += f"📌 <b>Master Index Pinned in Dump Chat:</b> <a href='{pinned_link}'>View Pinned Index</a>"
                else:
                    user_msg += f"📌 <i>Master Index has been posted & pinned in your Dump Chat (<code>{dest_id}</code>).</i>"

                try:
                    await client.send_message(chat_id=chat_id, text=user_msg)
                except Exception as notify_err:
                    LOGGER.error(f"PersistentQueue: Failed to send completion notice to {chat_id}: {notify_err}")

        else:
            # Fallback when no dump chat is configured: send to chat_id and pin there
            if chat_id:
                try:
                    first_msg = None
                    for c_idx, chunk in enumerate(chunks):
                        sent = await client.send_message(chat_id=chat_id, text=chunk)
                        if c_idx == 0:
                            first_msg = sent
                        await asyncio.sleep(1)

                    if first_msg:
                        try:
                            if hasattr(first_msg, "pin"):
                                await first_msg.pin(disable_notification=True, both_sides=True)
                            elif hasattr(client, "pin_chat_message"):
                                await client.pin_chat_message(
                                    chat_id=chat_id,
                                    message_id=first_msg.id,
                                    disable_notification=True,
                                    both_sides=True,
                                )
                            LOGGER.info(
                                f"PersistentQueue: Master index pinned in fallback chat {chat_id} (msg: {getattr(first_msg, 'id', 'unknown')})"
                            )
                        except Exception as pin_err:
                            LOGGER.warning(f"PersistentQueue: Could not pin in fallback chat {chat_id}: {pin_err}")
                except Exception as send_err:
                    LOGGER.error(f"PersistentQueue: Failed to send index to {chat_id}: {send_err}")

