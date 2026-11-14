import os
import asyncio
import re
import math
import shutil
import hashlib
import aiohttp
from html import escape
from asyncio import sleep
from asyncio import gather, open_connection, wait_for
from asyncio.subprocess import PIPE
from time import time, strftime, gmtime
from aiofiles.os import path as aiopath
from aiofiles import open as aiopen

from .. import LOGGER, bot_loop
from ..core.telegram_manager import TgClient
from ..core.config_manager import Config
from ..helper.ext_utils.bot_utils import new_task
from ..helper.ext_utils.status_utils import get_readable_file_size
from ..helper.ext_utils.history import read_history
from ..helper.telegram_helper.message_utils import send_message, edit_message, send_file, delete_message
from ..helper.telegram_helper.filters import CustomFilters
from ..helper.telegram_helper.bot_commands import BotCommands
from ..helper.telegram_helper.button_build import ButtonMaker


@new_task
async def start(_, message):
    if await CustomFilters.authorized(_, message):
        jf_url = await get_jellyfin_url()
        buttons = ButtonMaker()
        if jf_url and jf_url.startswith("http"):
            buttons.url_button("🎬 Open Jellyfin", jf_url)
        buttons.data_button("🍿 Jellyfin Info", "jf_refresh")
        buttons.data_button("💾 Storage", "disk_refresh")

        start_string = f"""✨ <b>Welcome to Mirror-Leech Bot</b> ✨
<i>Your cloud downloader & Jellyfin streaming media center.</i>

╭──「 ⚡ <b>CAPABILITIES</b> 」
├ 📥 <b>Mirror / Leech:</b> Direct links, Torrents, Clouds, YouTube
├ 🍿 <b>Jellyfin Server:</b> Instant streaming across all devices
├ 💾 <b>Smart Storage:</b> Automated cleanup & retention management
╰────────────────────────

╭──「 📖 <b>QUICK COMMANDS</b> 」
├ <code>/{BotCommands.JellyfinCommand[0]}</code> — Live Jellyfin link & streaming status
├ <code>/{BotCommands.StatusCommand[0]}</code> — Active download status & dashboard
├ <code>/{BotCommands.StorageCommand[0]}</code> — Disk space gauge & folder breakdown
├ <code>/{BotCommands.HealthCommand}</code> — Check local service health
├ <code>/{BotCommands.JfManageCommand[0]}</code> — Manage & delete saved media files
├ <code>/{BotCommands.HelpCommand}</code> — Complete list of commands & flags
╰────────────────────────

💡 <i>Tip: Add <code>#jellyfin</code> or <code>#local</code> to your download message to auto-save and stream it immediately!</i>"""
        await send_message(message, start_string, buttons.build_menu(2))
    else:
        await send_message(
            message,
            "⛔ <b>Access Denied</b>\n\nThis is a private bot. Contact the bot administrator for access.",
        )


@new_task
async def ping(_, message):
    start_time = int(round(time() * 1000))
    reply = await send_message(message, "Starting Ping")
    end_time = int(round(time() * 1000))
    await edit_message(reply, f"{end_time - start_time} ms")


async def _check_port(name, port):
    try:
        reader, writer = await wait_for(
            open_connection("127.0.0.1", port), timeout=2
        )
        writer.close()
        await writer.wait_closed()
        return f"✅ {name}: reachable on {port}"
    except (OSError, TimeoutError):
        return f"❌ {name}: unavailable on {port}"


@new_task
async def health(_, message):
    if not await CustomFilters.authorized(_, message):
        await send_message(message, "⛔ Access Denied.")
        return

    checks = await gather(
        _check_port("Jellyfin", 8096),
        _check_port("qBittorrent", 8090),
        _check_port("SABnzbd", 8070),
        _check_port("Aria2", 6800),
        _check_port("MongoDB", 27017),
    )
    await send_message(
        message,
        "<b>Service health</b>\n\n"
        + "\n".join(checks)
        + "\n\n<i>Reachability is checked locally from the bot container.</i>",
    )


@new_task
async def log(_, message):
    await send_file(message, "log.txt")


def _get_storage_root() -> str:
    if os.path.exists("/storage"):
        return "/storage"
    env_p = os.environ.get("STORAGE_DIR")
    if env_p and os.path.exists(env_p):
        return env_p
    cands = [
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "storage")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "storage")),
        os.path.abspath("storage"),
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    return "/storage"


async def get_jellyfin_url():
    url_file_paths = [
        "/storage/jellyfin_url.txt",
        os.path.join(_get_storage_root(), "jellyfin_url.txt"),
        "/app/host/jellyfin_url.txt",
        "jellyfin_url.txt",
        "/tmp/jellyfin_url.txt",
    ]
    for path in url_file_paths:
        if await aiopath.exists(path):
            try:
                async with aiopen(path, "r") as f:
                    content = (await f.read()).strip()
                    if content and content.startswith("http"):
                        return content
            except Exception:
                pass

    # Check cloudflared quick tunnel log if available
    for log_p in ["/tmp/cloudflared.log", "/app/host/cloudflared.log"]:
        if await aiopath.exists(log_p):
            try:
                async with aiopen(log_p, "r") as f:
                    log_text = await f.read()
                    matches = re.findall(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", log_text)
                    if matches:
                        return matches[-1]
            except Exception:
                pass

    env_url = os.environ.get("JELLYFIN_URL")
    if env_url and env_url.startswith("http"):
        return env_url.strip()

    codespace_name = os.environ.get("CODESPACE_NAME")
    domain = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    if codespace_name:
        return f"https://{codespace_name}-8096.{domain}"

    return "http://localhost:8096"


async def check_jellyfin_status():
    server_info = {"online": False, "name": "Jellyfin Server", "version": "Unknown"}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as session:
            async with session.get("http://localhost:8096/System/Info/Public") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    server_info["online"] = True
                    server_info["name"] = data.get("ServerName", "Jellyfin Server")
                    server_info["version"] = data.get("Version", "12.0.0")
    except Exception:
        pass
    return server_info


def get_jellyfin_db_path():
    candidates = [
        "/storage/jellyfin_config/data/jellyfin.db",
        "/jellyfin_config/data/jellyfin.db",
        "/workspaces/playground/jellyfin/config/data/jellyfin.db",
        os.path.join(_get_storage_root(), "jellyfin_config/data/jellyfin.db"),
        "../jellyfin/config/data/jellyfin.db",
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def get_jellyfin_users():
    db_p = get_jellyfin_db_path()
    if not db_p:
        return [{"username": "mario", "has_password": False}]
    try:
        import sqlite3
        conn = sqlite3.connect(db_p, timeout=5)
        cur = conn.cursor()
        cur.execute("SELECT Username, (Password IS NOT NULL AND Password != '') FROM Users;")
        rows = cur.fetchall()
        conn.close()
        return [{"username": r[0], "has_password": bool(r[1])} for r in rows]
    except Exception as e:
        LOGGER.debug(f"Error reading jellyfin users: {e}")
        return [{"username": "mario", "has_password": False}]


def reset_jellyfin_password(target_user="mario"):
    db_p = get_jellyfin_db_path()
    if not db_p:
        return False, "Jellyfin database not found on filesystem."
    try:
        import sqlite3
        conn = sqlite3.connect(db_p, timeout=10)
        cur = conn.cursor()
        cur.execute("UPDATE Users SET Password = '' WHERE Username = ?;", (target_user,))
        conn.commit()
        try:
            cur.execute("PRAGMA wal_checkpoint(FULL);")
        except Exception:
            pass
        conn.close()
        return True, f"Password for '{target_user}' successfully reset to blank!"
    except Exception as e:
        LOGGER.error(f"Error resetting jellyfin password: {e}")
        return False, str(e)


def build_jellyfin_message(url, info):
    status_badge = "🟢 Online & Ready" if info["online"] else "🔴 Offline / Starting"
    storage_path = _get_storage_root() if os.path.exists(_get_storage_root()) else "/"
    try:
        total, used, free = shutil.disk_usage(storage_path)
        storage_info = f"{used / total * 100:.1f}% used ({free / (1024**3):.1f} GB free)"
    except Exception:
        storage_info = "Available"

    users = get_jellyfin_users()
    user_names = ", ".join([f"<code>{u['username']}</code>" for u in users]) if users else "<code>mario</code>"
    has_any_pw = any(u["has_password"] for u in users) if users else False
    pw_display = "🔐 Set (Protected)" if has_any_pw else "🔓 Blank / No Password"

    time_str = strftime("%H:%M:%S UTC", gmtime())
    msg = (
        f"╭──「 🎬 <b>JELLYFIN MEDIA SERVER</b> 」\n"
        f"│ 📡 <b>Status:</b> {status_badge}\n"
        f"│ 🏷️ <b>Name:</b> {info['name']}\n"
        f"│ ⚙️ <b>Version:</b> v{info['version']}\n"
        f"│ 👤 <b>Username:</b> {user_names}\n"
        f"│ 🔑 <b>Password:</b> <i>{pw_display}</i>\n"
        f"│ 💾 <b>Storage:</b> {storage_info}\n"
        f"╰────────────────────────\n\n"
        f"🌐 <b>Streaming Address:</b>\n"
        f"<code>{url}</code>\n\n"
        f"📱 <b>Connection & Login:</b>\n"
        f"├ <b>Browser:</b> Tap <i>Open Jellyfin Web</i> below\n"
        f"├ <b>App:</b> Enter above URL and username <code>{users[0]['username'] if users else 'mario'}</code>\n"
        f"├ <b>Forgot Password?</b> Tap <i>🔑 Reset Password</i> below or type <code>/{BotCommands.JellyfinCommand[0]} reset</code>\n"
        f"└ <b>Update Link:</b> <code>/{BotCommands.JellyfinCommand[0]} &lt;new_url&gt;</code>\n\n"
        f"🕒 <b>Checked:</b> <code>{time_str}</code>"
    )
    buttons = ButtonMaker()
    if url.startswith("http"):
        buttons.url_button("🎬 Open Jellyfin Web", url)
    buttons.data_button("🔄 Refresh", "jf_refresh")
    buttons.data_button("🔑 Reset Password", "jf_reset_pw")
    buttons.data_button("🔍 Rescan Library", "jf_scan")
    buttons.data_button("🎬 Manage Media", "jfman_open_0")
    buttons.data_button("💾 Storage", "disk_refresh")
    buttons.data_button("🧹 Clean Cache", "jf_clean")
    return msg, buttons.build_menu(2)


@new_task
async def jellyfin_link(_, message):
    args = message.text.split(maxsplit=1)
    new_url = None
    if len(args) > 1:
        if args[1].strip().lower() == "reset":
            if not await CustomFilters.authorized(_, message):
                await send_message(message, "⛔ You are not authorized to reset the Jellyfin password.")
                return
            ok, res_msg = reset_jellyfin_password("mario")
            if ok:
                await send_message(
                    message,
                    f"✅ <b>Jellyfin Password Reset</b>\n\n"
                    f"👤 <b>Username:</b> <code>mario</code>\n"
                    f"🔑 <b>Password:</b> <i>[BLANK - Leave password field empty]</i>\n\n"
                    f"You can now login directly without any password and configure a new password in Dashboard > Users.",
                )
            else:
                await send_message(message, f"❌ Failed to reset password: {res_msg}")
            return
        new_url = args[1].strip()
    elif message.reply_to_message:
        reply_text = message.reply_to_message.text or message.reply_to_message.caption or ""
        url_match = re.search(r"(https?://\S+)", reply_text)
        if url_match:
            new_url = url_match.group(1).strip()
        elif reply_text.strip():
            new_url = reply_text.strip()

    if new_url:
        if not await CustomFilters.authorized(_, message):
            await send_message(message, "⛔ You are not authorized to update the Jellyfin link.")
            return

        if not new_url.startswith("http://") and not new_url.startswith("https://"):
            new_url = f"https://{new_url}"

        save_paths = [
            "/storage/jellyfin_url.txt",
            os.path.join(_get_storage_root(), "jellyfin_url.txt"),
            "/app/host/jellyfin_url.txt",
            "jellyfin_url.txt",
            "/tmp/jellyfin_url.txt",
        ]
        for path in save_paths:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                async with aiopen(path, "w") as f:
                    await f.write(new_url)
            except Exception:
                pass

        info = await check_jellyfin_status()
        _, reply_markup = build_jellyfin_message(new_url, info)
        await send_message(
            message,
            f"✅ <b>Jellyfin URL updated to:</b>\n<code>{new_url}</code>\n\n"
            f"<i>All bot streaming buttons and dashboard will now use this link!</i>",
            buttons=reply_markup,
        )
        return

    url = await get_jellyfin_url()
    info = await check_jellyfin_status()
    msg, reply_markup = build_jellyfin_message(url, info)
    await send_message(message, msg, buttons=reply_markup)


@new_task
async def jellyfin_reset_pw(_, query):
    if not await CustomFilters.authorized(_, query):
        await query.answer("⛔ You are not authorized to reset the Jellyfin password.", show_alert=True)
        return
    ok, res_msg = reset_jellyfin_password("mario")
    if ok:
        await query.answer("✅ Password reset to blank! Username: mario (leave password empty)", show_alert=True)
    else:
        await query.answer(f"❌ Failed: {res_msg}", show_alert=True)
    url = await get_jellyfin_url()
    info = await check_jellyfin_status()
    msg, reply_markup = build_jellyfin_message(url, info)
    try:
        await edit_message(query.message, msg, buttons=reply_markup)
    except Exception:
        pass


@new_task
async def jellyfin_refresh(_, query):
    await query.answer("Checking Jellyfin status...", show_alert=False)
    url = await get_jellyfin_url()
    info = await check_jellyfin_status()
    msg, reply_markup = build_jellyfin_message(url, info)
    try:
        await edit_message(query.message, msg, buttons=reply_markup)
    except Exception:
        pass


async def trigger_jellyfin_refresh():
    api_key = os.environ.get("JELLYFIN_API_KEY", "").strip()
    if not api_key:
        return False
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
            async with session.post("http://localhost:8096/Library/Refresh", headers={"X-Emby-Token": api_key}) as resp:
                success = resp.status in (200, 204)
                if success:
                    LOGGER.info("Successfully triggered automated Jellyfin library refresh.")
                return success
    except Exception as e:
        LOGGER.debug(f"Failed to trigger Jellyfin library refresh: {e}")
        return False


@new_task
async def jellyfin_scan(_, query):
    await query.answer("Triggering Jellyfin library scan...", show_alert=False)
    success = await trigger_jellyfin_refresh()
    if success:
        await query.answer("✅ Library rescan started successfully!", show_alert=True)
    else:
        await query.answer("⚠️ Could not trigger scan. Check if Jellyfin is online.", show_alert=True)



def clean_transcode_cache_sync(max_age_secs=None):
    """
    Prunes Jellyfin transcode and temporary cache directories synchronously.
    If max_age_secs is specified, only deletes files older than max_age_secs.
    """
    cache_dirs = [
        "/tmp/jellyfin/cache/transcodes",
        "/tmp/jellyfin/transcodes",
        "/cache/transcodes",
        "/jellyfin_config/transcodes",
        "/storage/tmp",
        "/tmp/transcodes",
    ]
    cleaned = 0
    now = time()
    for cdir in cache_dirs:
        if os.path.exists(cdir):
            try:
                for root, _, files in os.walk(cdir):
                    for f in files:
                        fp = os.path.join(root, f)
                        try:
                            if max_age_secs is not None:
                                mtime = os.path.getmtime(fp)
                                if (now - mtime) < max_age_secs:
                                    continue
                            sz = os.path.getsize(fp)
                            os.remove(fp)
                            cleaned += sz
                        except Exception:
                            pass
                # Cleanup empty subdirectories
                for root, dirs, _ in os.walk(cdir, topdown=False):
                    for d in dirs:
                        dp = os.path.join(root, d)
                        try:
                            if not os.listdir(dp):
                                os.rmdir(dp)
                        except Exception:
                            pass
            except Exception:
                pass
    if cleaned > 0:
        LOGGER.info(f"[Transcode Sweeper] Cleaned {cleaned / (1024 * 1024):.1f} MB from cache.")
    return cleaned


@new_task
async def jellyfin_clean(_, query):
    await query.answer("Cleaning transcode cache...", show_alert=False)
    cleaned = clean_transcode_cache_sync()
    mb = cleaned / (1024 * 1024)
    await query.answer(f"🧹 Cleaned {mb:.1f} MB transcode cache!", show_alert=True)
    url = await get_jellyfin_url()
    info = await check_jellyfin_status()
    msg, reply_markup = build_jellyfin_message(url, info)
    await edit_message(query.message, msg, buttons=reply_markup)


def make_disk_progress_bar(used_bytes, total_bytes, length=12):
    if total_bytes <= 0:
        return "[░░░░░░░░░░░░] 0.0%"
    pct = min(100.0, max(0.0, (used_bytes / total_bytes) * 100))
    filled = int(round((pct / 100.0) * length))
    filled = min(length, max(0, filled))
    bar = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {pct:.1f}%"


def get_dir_size(path):
    if not os.path.exists(path):
        return 0
    total = 0
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        for r, _, fls in os.walk(path):
            for fn in fls:
                try:
                    fp = os.path.join(r, fn)
                    total += os.path.getsize(fp)
                except Exception:
                    pass
    except Exception:
        pass
    return total


def get_media_dirs():
    root = _get_storage_root()
    paths = [
        "/storage/jellyfin",
        "/storage/permanent",
        os.path.join(root, "jellyfin"),
        os.path.join(root, "permanent"),
    ]
    existing = []
    seen = set()
    for p in paths:
        if os.path.exists(p):
            try:
                real = os.path.realpath(p)
                if real not in seen:
                    seen.add(real)
                    existing.append(p)
            except Exception:
                existing.append(p)
    return existing


MEDIA_ITEM_REGISTRY = {}


def list_media_items():
    global MEDIA_ITEM_REGISTRY
    items = []
    seen_paths = set()
    for mdir in get_media_dirs():
        if not os.path.isdir(mdir):
            continue
        try:
            for entry in os.scandir(mdir):
                if entry.name == ".gitkeep" or entry.name.startswith("."):
                    continue
                try:
                    real_p = os.path.realpath(entry.path)
                except Exception:
                    real_p = entry.path
                if real_p in seen_paths:
                    continue
                seen_paths.add(real_p)

                try:
                    if entry.is_dir(follow_symlinks=False):
                        total_sz = 0
                        for r, _, fls in os.walk(entry.path):
                            for fn in fls:
                                try:
                                    total_sz += os.path.getsize(os.path.join(r, fn))
                                except Exception:
                                    pass
                        is_dir = True
                        size = total_sz
                    else:
                        is_dir = False
                        size = entry.stat().st_size
                except Exception:
                    size = 0
                    is_dir = False

                name = entry.name
                ext = os.path.splitext(name)[1].lower()
                if is_dir:
                    icon = "📁"
                elif ext in [".mkv", ".mp4", ".avi", ".mov", ".flv", ".webm", ".ts", ".m4v"]:
                    icon = "🎬"
                elif ext in [".mp3", ".flac", ".m4a", ".aac", ".wav", ".ogg"]:
                    icon = "🎵"
                elif ext in [".zip", ".rar", ".7z", ".tar", ".gz"]:
                    icon = "📦"
                elif ext in [".srt", ".vtt", ".ass"]:
                    icon = "📑"
                else:
                    icon = "📄"

                item_id = hashlib.md5(real_p.encode()).hexdigest()[:8]
                item_data = {
                    "id": item_id,
                    "name": name,
                    "path": entry.path,
                    "real_path": real_p,
                    "size": size,
                    "readable_size": get_readable_file_size(size),
                    "is_dir": is_dir,
                    "icon": icon,
                    "dir": mdir,
                }
                MEDIA_ITEM_REGISTRY[item_id] = item_data
                items.append(item_data)
        except Exception:
            pass

    items.sort(key=lambda x: (0 if x["icon"] == "🎬" else 1, -x["size"]))
    return items


def delete_media_item(path):
    if not os.path.exists(path):
        return False, "File or folder does not exist"
    real_target = os.path.realpath(path)
    allowed = False
    for mdir in get_media_dirs():
        real_dir = os.path.realpath(mdir)
        if real_target.startswith(real_dir) and real_target != real_dir:
            allowed = True
            break
    if not allowed:
        return False, "Path is not inside authorized media storage"

    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
        return True, "Successfully deleted"
    except Exception as e:
        return False, str(e)


def purge_all_media():
    deleted_count = 0
    freed_bytes = 0
    for mdir in get_media_dirs():
        if not os.path.isdir(mdir):
            continue
        try:
            for entry in os.scandir(mdir):
                if entry.name == ".gitkeep" or entry.name.startswith("."):
                    continue
                try:
                    if entry.is_dir(follow_symlinks=False):
                        for r, _, fls in os.walk(entry.path):
                            for fn in fls:
                                try:
                                    freed_bytes += os.path.getsize(os.path.join(r, fn))
                                except Exception:
                                    pass
                        shutil.rmtree(entry.path)
                        deleted_count += 1
                    else:
                        sz = entry.stat().st_size
                        os.remove(entry.path)
                        freed_bytes += sz
                        deleted_count += 1
                except Exception:
                    pass
        except Exception:
            pass
    return deleted_count, freed_bytes


def get_disposable_dirs():
    root = _get_storage_root()
    paths = [
        "/storage/downloads",
        "/storage/tmp",
        os.path.join(root, "downloads"),
        os.path.join(root, "tmp"),
    ]
    existing = []
    seen = set()
    for path in paths:
        if not os.path.isdir(path):
            continue
        real = os.path.realpath(path)
        if real not in seen:
            seen.add(real)
            existing.append(real)
    return existing


def purge_disposable_files():
    deleted_count = 0
    freed_bytes = 0
    for directory in get_disposable_dirs():
        for entry in os.scandir(directory):
            if entry.name == ".gitkeep" or entry.is_symlink():
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    size = get_dir_size(entry.path)
                    shutil.rmtree(entry.path)
                else:
                    size = entry.stat().st_size
                    os.remove(entry.path)
                deleted_count += 1
                freed_bytes += size
            except OSError as error:
                LOGGER.warning(f"Unable to clean {entry.path}: {error}")
    return deleted_count, freed_bytes


def get_disposable_size():
    return sum(get_dir_size(directory) for directory in get_disposable_dirs())


@new_task
async def cleanup(_, message):
    if not await CustomFilters.authorized(_, message):
        if hasattr(message, "answer"):
            await message.answer("⛔ Access Denied.", show_alert=True)
        else:
            await send_message(message, "⛔ Access Denied.")
        return
    target = getattr(message, "message", message)
    size = get_disposable_size()
    buttons = ButtonMaker()
    buttons.data_button("🧹 Yes, clean disposable files", "cleanup_confirm", style="red")
    buttons.data_button("❌ Cancel", "disk_close")
    await send_message(
        target,
        "<b>Confirm disposable-file cleanup</b>\n\n"
        f"This will remove <b>{get_readable_file_size(size)}</b> from "
        "<code>storage/downloads</code> and <code>storage/tmp</code>.\n\n"
        "Jellyfin media and <code>storage/permanent</code> will not be touched.",
        buttons=buttons.build_menu(1),
    )


@new_task
async def cleanup_confirm(_, query):
    if not await CustomFilters.authorized(_, query):
        await query.answer("⛔ Access Denied.", show_alert=True)
        return
    deleted_count, freed_bytes = purge_disposable_files()
    await query.answer("Cleanup complete.", show_alert=False)
    msg, reply_markup = build_storage_message()
    msg += (
        f"\n\n✅ Removed <b>{deleted_count}</b> disposable item(s), "
        f"freeing <b>{get_readable_file_size(freed_bytes)}</b>."
    )
    await edit_message(query.message, msg, buttons=reply_markup)


@new_task
async def backup(_, message):
    if not await CustomFilters.sudo(_, message):
        await send_message(message, "⛔ Access Denied.")
        return
    reply = await send_message(message, "Creating a protected state backup...")
    backup_script = None
    for cand in [
        "/app/scripts/backup_state.sh",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "backup_state.sh")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "backup_state.sh")),
        "scripts/backup_state.sh",
    ]:
        if os.path.isfile(cand):
            backup_script = cand
            break

    if not backup_script:
        await edit_message(reply, "<b>Backup</b>\n\n<code>scripts/backup_state.sh not found.</code>")
        return

    try:
        process = await asyncio.create_subprocess_exec(
            "bash",
            backup_script,
            stdout=PIPE,
            stderr=PIPE,
        )
        stdout, stderr = await process.communicate()
        if process.returncode:
            result = stderr.decode(errors="replace").strip() or "Backup failed."
        else:
            result = stdout.decode(errors="replace").strip() or "Backup completed."
    except OSError as error:
        result = f"Backup could not start: {error}"
    await edit_message(reply, f"<b>Backup</b>\n\n<code>{escape(result)}</code>")


@new_task
async def history(_, message):
    if not await CustomFilters.authorized(_, message):
        await send_message(message, "⛔ Access Denied.")
        return
    rows = await read_history(15)
    if not rows:
        await send_message(message, "<b>Download history</b>\n\nNo task history yet.")
        return
    lines = ["<b>Recent task history</b>"]
    for row in rows:
        status = "✅" if row["status"] == "completed" else "❌"
        name = escape(row["name"][:80])
        size = get_readable_file_size(row.get("size", 0))
        error = f" — {escape(row['error'][:120])}" if row.get("error") else ""
        lines.append(f"{status} <code>{row['time']}</code> {name} ({size}){error}")
    await send_message(message, "\n".join(lines))


def build_storage_message():
    storage_path = _get_storage_root() if os.path.exists(_get_storage_root()) else "/"
    try:
        total, used, free = shutil.disk_usage(storage_path)
    except Exception:
        total, used, free = 1, 0, 1

    pct = (used / total) * 100 if total > 0 else 0
    bar = make_disk_progress_bar(used, total, length=12)

    if pct >= 90:
        health = "🔴 Critical (&lt;10% free)"
        alert = "⚠️ <b>Warning: Disk space is critically low!</b> Free space using <code>/jfmanage</code>."
    elif pct >= 80:
        health = "🟠 Heavy"
        alert = "💡 <b>Tip:</b> Disk usage is high. Consider deleting watched media with <code>/jfmanage</code>."
    elif pct >= 60:
        health = "🟡 Moderate"
        alert = ""
    else:
        health = "🟢 Healthy"
        alert = ""

    media_sz = sum(get_dir_size(d) for d in get_media_dirs())

    root = _get_storage_root()
    dl_paths = ["/storage/downloads", os.path.join(root, "downloads")]
    dl_sz = 0
    for p in dl_paths:
        if os.path.exists(p):
            dl_sz = get_dir_size(p)
            break

    tmp_paths = ["/tmp", "/storage/tmp", os.path.join(root, "tmp")]
    tmp_sz = sum(get_dir_size(p) for p in tmp_paths if os.path.exists(p))

    media_items = list_media_items()
    media_count = len(media_items)

    msg = (
        "╭──「 💾 <b>STORAGE DASHBOARD</b> 」\n"
        f"│ 📊 <b>Status:</b> {health}\n"
        f"│ 📈 <b>Usage:</b> <code>{bar}</code>\n"
        f"│ 💽 <b>Total Space:</b> {get_readable_file_size(total)}\n"
        f"│ 📥 <b>Used Space:</b> {get_readable_file_size(used)}\n"
        f"│ 🆓 <b>Free Space:</b> {get_readable_file_size(free)}\n"
        "├────────────────────────\n"
        "│ 📂 <b>STORAGE BREAKDOWN:</b>\n"
        f"│ ├ 🍿 <b>Jellyfin Media:</b> {get_readable_file_size(media_sz)} ({media_count} items)\n"
        f"│ ├ 📥 <b>Active Downloads:</b> {get_readable_file_size(dl_sz)}\n"
        f"│ └ 🗂️ <b>Temp / Cache:</b> {get_readable_file_size(tmp_sz)}\n"
        "╰────────────────────────"
    )
    if alert:
        msg += f"\n\n{alert}"

    buttons = ButtonMaker()
    buttons.data_button("🔄 Refresh", "disk_refresh")
    buttons.data_button("🎬 Manage Media", "jfman_open_0")
    buttons.data_button("🧹 Clean Cache", "jf_clean")
    buttons.data_button("🧹 Clean Downloads/Temp", "cleanup")
    buttons.data_button("✖️ Close", "disk_close")
    return msg, buttons.build_menu(2)


PAGE_SIZE = 5


def build_jfmanage_message(page=0):
    items = list_media_items()
    total_items = len(items)
    total_size = sum(x["size"] for x in items)

    storage_path = _get_storage_root() if os.path.exists(_get_storage_root()) else "/"
    try:
        total_d, used_d, free_d = shutil.disk_usage(storage_path)
        disk_str = f"{get_readable_file_size(free_d)} free ({((free_d / total_d) * 100):.1f}%)"
    except Exception:
        disk_str = "Available"

    if total_items == 0:
        msg = (
            "╭──「 🎬 <b>JELLYFIN MEDIA MANAGER</b> 」\n"
            f"│ 📊 <b>Total Media:</b> 0 items (0 B)\n"
            f"│ 💾 <b>Disk Free:</b> {disk_str}\n"
            "╰────────────────────────\n\n"
            "✨ <i>Your Jellyfin media library is currently empty!</i>\n"
            "<i>Files saved with <code>#jellyfin</code> or <code>/jfleech</code> will appear here.</i>"
        )
        buttons = ButtonMaker()
        buttons.data_button("🔄 Refresh", "jfman_open_0")
        buttons.data_button("💾 Storage", "disk_refresh")
        buttons.data_button("🔍 Rescan Jellyfin", "jfman_rescan")
        buttons.data_button("✖️ Close", "jfman_close")
        return msg, buttons.build_menu(2)

    total_pages = max(1, math.ceil(total_items / PAGE_SIZE))
    page = max(0, min(page, total_pages - 1))

    start_idx = page * PAGE_SIZE
    page_items = items[start_idx : start_idx + PAGE_SIZE]

    msg = (
        "╭──「 🎬 <b>JELLYFIN MEDIA MANAGER</b> 」\n"
        f"│ 📊 <b>Total:</b> {total_items} items ({get_readable_file_size(total_size)})\n"
        f"│ 💾 <b>Disk Free:</b> {disk_str}\n"
        f"│ 📄 <b>Page:</b> {page + 1} / {total_pages}\n"
        "╰────────────────────────\n\n"
    )

    buttons = ButtonMaker()
    for i, itm in enumerate(page_items, start=1):
        clean_name = itm["name"]
        if len(clean_name) > 36:
            clean_name = clean_name[:33] + "..."
        msg += (
            f"<b>{i}.</b> {itm['icon']} <b>{clean_name}</b>\n"
            f"   └ 💾 <code>{itm['readable_size']}</code> ╎ 📍 <code>{os.path.basename(itm['dir'])}</code>\n"
        )
        buttons.data_button(f"🗑️ #{i} ({itm['readable_size']})", f"jfman_ask_{itm['id']}")

    if page > 0:
        buttons.data_button("◀️ Prev", f"jfman_open_{page - 1}")
    buttons.data_button(f"📄 {page + 1}/{total_pages}", f"jfman_open_{page}")
    if page < total_pages - 1:
        buttons.data_button("Next ▶️", f"jfman_open_{page + 1}")

    buttons.data_button("🔄 Rescan", "jfman_rescan")
    buttons.data_button("🔥 Purge All", "jfman_askall")
    buttons.data_button("💾 Disk", "disk_refresh")
    buttons.data_button("✖️ Close", "jfman_close")

    return msg, buttons.build_menu(2)


def build_jfdel_confirm(item_id):
    item = MEDIA_ITEM_REGISTRY.get(item_id)
    if not item:
        list_media_items()
        item = MEDIA_ITEM_REGISTRY.get(item_id)

    if not item:
        msg = "⚠️ <b>File Not Found</b>\n\nThis media file may have already been removed."
        buttons = ButtonMaker()
        buttons.data_button("🔙 Back to Media", "jfman_open_0")
        return msg, buttons.build_menu(1)

    msg = (
        "╭──「 ⚠️ <b>CONFIRM MEDIA DELETION</b> 」\n"
        f"│ 📁 <b>Name:</b> <code>{escape(item['name'])}</code>\n"
        f"│ 💾 <b>Size:</b> {item['readable_size']}\n"
        f"│ 📂 <b>Type:</b> {'Directory' if item['is_dir'] else 'File'}\n"
        f"│ 📍 <b>Storage:</b> <code>{os.path.basename(item['dir'])}</code>\n"
        "╰────────────────────────\n\n"
        "🔥 <i>Are you sure you want to permanently delete this media file?</i>\n"
        "<i>Disk space will be freed immediately and Jellyfin library will be refreshed.</i>"
    )
    buttons = ButtonMaker()
    buttons.data_button("🗑️ Yes, Delete", f"jfman_do_{item_id}", style="red")
    buttons.data_button("❌ Cancel", "jfman_open_0")
    return msg, buttons.build_menu(2)


def build_jfdelall_confirm():
    items = list_media_items()
    total_items = len(items)
    total_size = sum(x["size"] for x in items)

    if total_items == 0:
        msg = "✨ <b>Media Library is Empty</b>\n\nNo files found to delete."
        buttons = ButtonMaker()
        buttons.data_button("🔙 Back to Media", "jfman_open_0")
        return msg, buttons.build_menu(1)

    msg = (
        "╭──「 ⚠️ <b>CONFIRM PURGE ALL MEDIA</b> 」\n"
        f"│ 📊 <b>Total Files:</b> {total_items}\n"
        f"│ 💾 <b>Total Space to Free:</b> {get_readable_file_size(total_size)}\n"
        "╰────────────────────────\n\n"
        "🚨 <b>WARNING: THIS ACTION CANNOT BE UNDONE!</b>\n"
        "<i>All media files in Jellyfin storage will be permanently deleted.</i>"
    )
    buttons = ButtonMaker()
    buttons.data_button("🔥 Yes, Purge All", "jfman_doall", style="red")
    buttons.data_button("❌ Cancel", "jfman_open_0")
    return msg, buttons.build_menu(2)


@new_task
async def storage_status(_, message):
    if not await CustomFilters.authorized(_, message):
        await send_message(message, "⛔ Access Denied.")
        return
    msg, reply_markup = build_storage_message()
    await send_message(message, msg, buttons=reply_markup)


@new_task
async def storage_refresh(_, query):
    if not await CustomFilters.authorized(_, query):
        await query.answer("⛔ Access Denied.", show_alert=True)
        return
    await query.answer("Refreshing storage status...", show_alert=False)
    msg, reply_markup = build_storage_message()
    try:
        await edit_message(query.message, msg, buttons=reply_markup)
    except Exception:
        pass


@new_task
async def storage_close(_, query):
    await query.answer()
    await delete_message(query.message)


@new_task
async def jf_manage(_, message):
    if not await CustomFilters.authorized(_, message):
        await send_message(message, "⛔ Access Denied.")
        return
    msg, reply_markup = build_jfmanage_message(0)
    await send_message(message, msg, buttons=reply_markup)


@new_task
async def jf_manage_callback(client, query):
    data = query.data
    if not await CustomFilters.authorized(client, query):
        await query.answer("⛔ You are not authorized!", show_alert=True)
        return

    if data.startswith("jfman_open_"):
        try:
            page = int(data.split("_")[2])
        except Exception:
            page = 0
        msg, reply_markup = build_jfmanage_message(page)
        await edit_message(query.message, msg, buttons=reply_markup)
        await query.answer()
        return

    if data.startswith("jfman_ask_"):
        item_id = data.split("_")[2]
        msg, reply_markup = build_jfdel_confirm(item_id)
        await edit_message(query.message, msg, buttons=reply_markup)
        await query.answer()
        return

    if data.startswith("jfman_do_"):
        item_id = data.split("_")[2]
        item = MEDIA_ITEM_REGISTRY.get(item_id)
        if not item:
            list_media_items()
            item = MEDIA_ITEM_REGISTRY.get(item_id)

        if not item:
            await query.answer("File not found or already deleted!", show_alert=True)
            msg, reply_markup = build_jfmanage_message(0)
            await edit_message(query.message, msg, buttons=reply_markup)
            return

        target_path = item["path"]
        target_name = item["name"]
        freed_size = item["readable_size"]

        success, err = delete_media_item(target_path)
        if success:
            await trigger_jellyfin_refresh()
            await query.answer(f"✅ Deleted {target_name} ({freed_size} freed)!", show_alert=True)
        else:
            await query.answer(f"⚠️ Delete failed: {err}", show_alert=True)

        msg, reply_markup = build_jfmanage_message(0)
        await edit_message(query.message, msg, buttons=reply_markup)
        return

    if data == "jfman_askall":
        msg, reply_markup = build_jfdelall_confirm()
        await edit_message(query.message, msg, buttons=reply_markup)
        await query.answer()
        return

    if data == "jfman_doall":
        count, freed_bytes = purge_all_media()
        await trigger_jellyfin_refresh()
        await query.answer(
            f"🧹 Purged {count} items ({get_readable_file_size(freed_bytes)} freed)!",
            show_alert=True,
        )
        msg, reply_markup = build_jfmanage_message(0)
        await edit_message(query.message, msg, buttons=reply_markup)
        return

    if data == "jfman_rescan":
        await query.answer("Triggering Jellyfin library rescan...", show_alert=False)
        success = await trigger_jellyfin_refresh()
        if success:
            await query.answer("✅ Jellyfin library scan started!", show_alert=True)
        else:
            await query.answer("⚠️ Could not trigger scan. Check if Jellyfin is running.", show_alert=True)
        msg, reply_markup = build_jfmanage_message(0)
        await edit_message(query.message, msg, buttons=reply_markup)
        return

    if data == "jfman_close":
        await query.answer()
        await delete_message(query.message)
        return


LAST_STORAGE_ALERT_TIME = 0
LAST_BROADCAST_URL = None
BROADCAST_URL_FILE = "/storage/last_broadcast_url.txt" if os.path.exists("/storage") else "/tmp/last_broadcast_url.txt"


async def check_storage_sentinel(threshold_pct=85.0, cooldown_secs=1800):
    """
    Checks storage usage. If used space exceeds threshold_pct or free space is low:
    - Routine sweeping: Prunes transcodes older than 2 hours.
    - Emergency Disk Guard: Auto-prunes all transcode cache when tight.
    - Sends emergency alert to Config.OWNER_ID (rate-limited by cooldown_secs).
    """
    global LAST_STORAGE_ALERT_TIME

    # 1. Routine sweeping: prune transcodes older than 2 hours (7200s) on every sentinel check
    try:
        clean_transcode_cache_sync(max_age_secs=7200)
    except Exception as e:
        LOGGER.debug(f"Routine transcode sweep error: {e}")

    storage_path = _get_storage_root() if os.path.exists(_get_storage_root()) else "/"
    try:
        total, used, free = shutil.disk_usage(storage_path)
    except Exception:
        return

    if total <= 0:
        return

    pct = (used / total) * 100.0
    free_gb = free / (1024 ** 3)
    is_large_disk = total >= (5 * (1024 ** 3))
    cleaned_mb = 0.0

    # 2. Critical Disk Guard: If used >= threshold_pct or free space < 3 GB on normal disk
    if pct >= threshold_pct or (is_large_disk and free_gb < 3.0):
        cleaned = clean_transcode_cache_sync(max_age_secs=None)
        cleaned_mb = cleaned / (1024 * 1024)
        if cleaned > 0:
            LOGGER.info(
                f"[Disk Guard] Automatically reclaimed {cleaned_mb:.1f} MB transcode cache "
                f"(Disk: {pct:.1f}% used, {free_gb:.2f} GB free)."
            )
            # Recheck disk stats after sweeping
            try:
                total, used, free = shutil.disk_usage(storage_path)
                pct = (used / total) * 100.0
                free_gb = free / (1024 ** 3)
            except Exception:
                pass

        # 3. Emergency Alert to Owner
        owner_id = getattr(Config, "OWNER_ID", 0)
        should_alert = pct >= threshold_pct or (is_large_disk and free_gb < 2.0)
        if owner_id and should_alert:
            now = time()
            if now - LAST_STORAGE_ALERT_TIME >= cooldown_secs:
                LAST_STORAGE_ALERT_TIME = now
                bar = make_disk_progress_bar(used, total, length=12)
                msg = (
                    "╭──「 🚨 <b>LOW DISK EMERGENCY ALERT</b> 」\n"
                    f"│ ⚠️ <b>Usage:</b> <code>{bar}</code> ({pct:.1f}%)\n"
                    f"│ 💽 <b>Total Space:</b> {get_readable_file_size(total)}\n"
                    f"│ 📥 <b>Used Space:</b> {get_readable_file_size(used)}\n"
                    f"│ 🆓 <b>Free Space:</b> {get_readable_file_size(free)}\n"
                    "├────────────────────────\n"
                    f"│ 🧹 <i>Disk Guard swept {cleaned_mb:.1f} MB transcode cache.</i>\n"
                    "│ 💡 <i>Storage is critically low! Clean or delete files to prevent stalls.</i>\n"
                    "╰────────────────────────"
                )
                buttons = ButtonMaker()
                buttons.data_button("🎬 Manage Media", "jfman_open_0")
                buttons.data_button("🔥 Purge All", "jfman_askall")
                buttons.data_button("🧹 Clean Cache", "jf_clean")
                buttons.data_button("💾 Storage Dashboard", "disk_refresh")
                try:
                    if TgClient.bot:
                        await TgClient.bot.send_message(
                            chat_id=owner_id,
                            text=msg,
                            reply_markup=buttons.build_menu(2),
                        )
                except Exception as e:
                    LOGGER.error(f"Failed to send low disk alert to owner {owner_id}: {e}")


async def check_tunnel_sentinel():
    """
    Monitors current Jellyfin Cloudflare URL. If a new URL is detected:
    - Broadcasts the new streaming address to Config.OWNER_ID.
    """
    global LAST_BROADCAST_URL
    owner_id = getattr(Config, "OWNER_ID", 0)
    if not owner_id:
        return

    saved_bc_file = BROADCAST_URL_FILE
    if LAST_BROADCAST_URL is None:
        if os.path.exists(saved_bc_file):
            try:
                with open(saved_bc_file, "r") as f:
                    LAST_BROADCAST_URL = f.read().strip()
            except Exception:
                LAST_BROADCAST_URL = ""
        else:
            LAST_BROADCAST_URL = ""

    curr_url = await get_jellyfin_url()
    if (
        curr_url
        and curr_url.startswith("https://")
        and "trycloudflare.com" in curr_url
        and curr_url != LAST_BROADCAST_URL
    ):
        LAST_BROADCAST_URL = curr_url
        try:
            with open(saved_bc_file, "w") as f:
                f.write(curr_url)
        except Exception:
            pass

        info = await check_jellyfin_status()
        status_str = "🟢 Online & Ready" if info["online"] else "🟡 Starting Up"
        msg = (
            "╭──「 🎬 <b>JELLYFIN TUNNEL ONLINE</b> 」\n"
            f"│ 📡 <b>Status:</b> {status_str}\n"
            f"│ 🏷️ <b>Name:</b> {info['name']}\n"
            "├────────────────────────\n"
            "│ 🌐 <b>Streaming Address:</b>\n"
            f"│ <code>{curr_url}</code>\n"
            "├────────────────────────\n"
            "│ 📱 <i>Cloudflare tunnel connected / restarted.</i>\n"
            "│ <i>Tap below to launch Jellyfin Web player:</i>\n"
            "╰────────────────────────"
        )
        buttons = ButtonMaker()
        buttons.url_button("🎬 Open Jellyfin Web", curr_url)
        buttons.data_button("🍿 Server Info", "jf_refresh")
        buttons.data_button("💾 Storage", "disk_refresh")
        try:
            if TgClient.bot:
                await TgClient.bot.send_message(
                    chat_id=owner_id,
                    text=msg,
                    reply_markup=buttons.build_menu(2),
                )
                LOGGER.info(f"Broadcasted updated Jellyfin tunnel URL to owner: {curr_url}")
        except Exception as e:
            LOGGER.error(f"Failed to broadcast tunnel URL: {e}")


async def sentinels_worker(interval=60):
    """Periodic sentinel worker for storage health alerts and tunnel URL broadcasting."""
    await sleep(5)
    while True:
        try:
            await check_tunnel_sentinel()
            await check_storage_sentinel()
        except Exception as e:
            LOGGER.error(f"Error in services sentinel worker: {e}")
        await sleep(interval)


def start_services_sentinels():
    """Starts the background services sentinel loop on bot_loop."""
    try:
        if bot_loop and not bot_loop.is_closed():
            bot_loop.create_task(sentinels_worker())
            LOGGER.info("Services sentinels worker launched successfully.")
    except Exception as e:
        LOGGER.error(f"Failed to start services sentinels: {e}")
