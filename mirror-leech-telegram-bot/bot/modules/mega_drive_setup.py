import os
import re
from configparser import ConfigParser
from pyrogram.filters import command, regex

from .. import LOGGER, bot_loop
from ..core.config_manager import Config
from ..helper.ext_utils.bot_utils import new_task, cmd_exec, sync_to_async
from ..helper.ext_utils.status_utils import get_readable_file_size
from ..helper.mirror_leech_utils.gdrive_utils.helper import GoogleDriveHelper
from ..helper.telegram_helper.bot_commands import BotCommands
from ..helper.telegram_helper.filters import CustomFilters
from ..helper.telegram_helper.button_build import ButtonMaker
from ..helper.telegram_helper.message_utils import send_message, edit_message, delete_message
from .mirror_leech import Mirror


RCLONE_CONF_PATHS = [
    "/app/rclone.conf",
    "/app/host/rclone.conf",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "rclone.conf")),
    "/root/.config/rclone/rclone.conf",
]


def _get_primary_conf_path() -> str:
    for p in RCLONE_CONF_PATHS:
        if os.path.isfile(p):
            return p
    return "/app/rclone.conf"


def _update_rclone_conf_section(section: str, key_values: dict):
    conf_path = _get_primary_conf_path()
    cfg = ConfigParser()
    if os.path.isfile(conf_path):
        cfg.read(conf_path)

    if not cfg.has_section(section):
        cfg.add_section(section)

    for k, v in key_values.items():
        cfg.set(section, k, str(v))

    for p in RCLONE_CONF_PATHS:
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                cfg.write(f)
        except Exception as e:
            LOGGER.warning(f"Could not write to {p}: {e}")


@new_task
async def megaset_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split(maxsplit=2)

    if len(args) < 3:
        usage = (
            "╭──「 ☁️ <b>MEGA ACCOUNT SETUP</b> 」\n"
            "│ Configure your MEGA account for direct cloud mirroring.\n"
            "├────────────────────────\n"
            "│ 📝 <i>Usage:</i>\n"
            "│ <code>/megaset &lt;email&gt; &lt;password&gt;</code>\n"
            "├────────────────────────\n"
            "│ 🔒 <i>Your message will be deleted automatically for security.</i>\n"
            "│ 💡 <i>Once configured, you can mirror to MEGA anytime via:</i>\n"
            "│ • <code>/mirror &lt;link&gt; up: mega</code>\n"
            "│ • <code>/megamirror &lt;link&gt;</code>\n"
            "╰────────────────────────"
        )
        await send_message(message, usage)
        return

    email = args[1].strip()
    password = args[2].strip()

    # Automatically delete sensitive credentials message
    try:
        await delete_message(message)
    except Exception:
        pass

    status_msg = await send_message(
        message, f"🔐 <i>Authenticating MEGA account for</i> <code>{email}</code><i>...</i>"
    )

    # Obscure password using rclone
    res, err, code = await cmd_exec(["rclone", "obscure", password])
    if code != 0 or not res.strip():
        await edit_message(status_msg, f"❌ <b>Failed to process password:</b>\n<code>{err}</code>")
        return
    obscured_pass = res.strip()

    # Test login in a temporary section / test
    test_conf = f"/tmp/test_mega_{message.id}.conf"
    conf_content = f"[mega]\ntype = mega\nuser = {email}\npass = {obscured_pass}\n"
    with open(test_conf, "w") as f:
        f.write(conf_content)

    res, err, code = await cmd_exec(["rclone", "about", "mega:", "--config", test_conf])
    try:
        os.remove(test_conf)
    except Exception:
        pass

    if code != 0:
        clean_err = err.strip()
        if "couldn't login" in clean_err:
            clean_err = "Invalid MEGA email or password. If 2FA is active, use an app password."
        await edit_message(status_msg, f"❌ <b>MEGA Login Failed:</b>\n<code>{clean_err}</code>")
        return

    # Update rclone.conf
    _update_rclone_conf_section("mega", {
        "type": "mega",
        "user": email,
        "pass": obscured_pass,
    })

    Config.UPLOAD_PATHS["mega"] = "mega:"

    quota_info = res.strip() if res.strip() else "Storage active"
    msg = (
        "╭──「 ✅ <b>MEGA CONNECTED SUCCESSFULLY</b> 」\n"
        f"│ 📧 <b>Email:</b> <code>{email}</code>\n"
        f"│ 📊 <b>Status:</b> Connected & Verified\n"
        f"│ 💾 <b>Storage:</b>\n"
        f"│ <code>{quota_info}</code>\n"
        "├────────────────────────\n"
        "│ 🚀 <b>How to Mirror to MEGA:</b>\n"
        "│ • <code>/mirror &lt;link&gt; up: mega</code>\n"
        "│ • <code>/megamirror &lt;link&gt;</code>\n"
        "│ All mirror tasks to MEGA will generate a public link on completion!\n"
        "╰────────────────────────"
    )
    await edit_message(status_msg, msg)


@new_task
async def megastatus_handler(client, message):
    status_msg = await send_message(message, "🔍 <i>Checking MEGA connection status...</i>")
    conf_path = _get_primary_conf_path()
    cfg = ConfigParser()
    if os.path.isfile(conf_path):
        cfg.read(conf_path)

    if not cfg.has_section("mega"):
        msg = (
            "╭──「 ☁️ <b>MEGA STATUS</b> 」\n"
            "│ ⚠️ <b>Status:</b> Not Configured\n"
            "├────────────────────────\n"
            "│ Connect your account with:\n"
            "│ <code>/megaset &lt;email&gt; &lt;password&gt;</code>\n"
            "╰────────────────────────"
        )
        await edit_message(status_msg, msg)
        return

    email = cfg.get("mega", "user", fallback="Unknown")
    res, err, code = await cmd_exec(["rclone", "about", "mega:", "--config", conf_path])
    if code != 0:
        await edit_message(status_msg, f"❌ <b>MEGA Connection Error:</b>\n<code>{err.strip()}</code>")
        return

    msg = (
        "╭──「 ☁️ <b>MEGA ACCOUNT STATUS</b> 」\n"
        f"│ 📧 <b>Account:</b> <code>{email}</code>\n"
        "│ 🟢 <b>Connection:</b> Online & Ready\n"
        f"│ 💾 <b>Storage Quota:</b>\n"
        f"│ <code>{res.strip()}</code>\n"
        "├────────────────────────\n"
        "│ 🚀 <b>Ready for uploads:</b> <code>/megamirror &lt;link&gt;</code>\n"
        "╰────────────────────────"
    )
    await edit_message(status_msg, msg)


@new_task
async def drivestatus_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split(maxsplit=1)

    helper = GoogleDriveHelper()
    service = helper.authorize()
    if not service:
        await send_message(
            message,
            "❌ <b>Google Drive credentials (token.pickle) not found!</b>\n"
            "Please ensure <code>token.pickle</code> is present.",
        )
        return

    # If user provided a new folder ID to set as default
    if len(args) > 1 and args[1].strip():
        new_folder_id = helper.get_id_from_url(args[1].strip())
        try:
            folder_info = service.files().get(fileId=new_folder_id, fields="id, name").execute()
            Config.GDRIVE_ID = new_folder_id
            await send_message(
                message,
                f"✅ <b>Default Google Drive Folder Updated:</b>\n"
                f"📁 <b>Name:</b> <code>{folder_info.get('name')}</code>\n"
                f"🆔 <b>ID:</b> <code>{new_folder_id}</code>",
            )
            return
        except Exception as e:
            await send_message(message, f"❌ <b>Invalid Google Drive Folder ID:</b>\n<code>{e}</code>")
            return

    status_msg = await send_message(message, "🔍 <i>Checking Google Drive status...</i>")

    try:
        about = service.about().get(fields="user, storageQuota").execute()
        user_info = about.get("user", {})
        quota = about.get("storageQuota", {})
        limit = int(quota.get("limit", 0))
        usage = int(quota.get("usage", 0))
        free = limit - usage if limit > 0 else 0

        user_name = user_info.get("displayName", "Google User")
        user_email = user_info.get("emailAddress", "Unknown")
        folder_display = Config.GDRIVE_ID or "Root (My Drive)"

        msg = (
            "╭──「 📁 <b>GOOGLE DRIVE STATUS</b> 」\n"
            f"│ 👤 <b>User:</b> {user_name}\n"
            f"│ 📧 <b>Email:</b> <code>{user_email}</code>\n"
            f"│ 📂 <b>Default Target:</b> <code>{folder_display}</code>\n"
            "├────────────────────────\n"
            f"│ 💾 <b>Used:</b> {get_readable_file_size(usage)}\n"
            f"│ 🆓 <b>Free:</b> {get_readable_file_size(free)}\n"
            f"│ 📊 <b>Total Limit:</b> {get_readable_file_size(limit)}\n"
            "├────────────────────────\n"
            "│ 🚀 <b>How to Mirror to Google Drive:</b>\n"
            "│ • <code>/mirror &lt;link&gt;</code> (default)\n"
            "│ • <code>/gdmirror &lt;link&gt;</code>\n"
            "│ • <code>/driveset &lt;folder_id&gt;</code> — change default upload folder\n"
            "╰────────────────────────"
        )
        await edit_message(status_msg, msg)
    except Exception as e:
        await edit_message(status_msg, f"❌ <b>Google Drive Query Failed:</b>\n<code>{e}</code>")


@new_task
async def gdmirror_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split(maxsplit=1)
    if len(args) < 2 and not message.reply_to_message:
        await send_message(
            message,
            "⚠️ <b>Please provide or reply to a link to mirror to Google Drive.</b>\n"
            "<i>Usage:</i> <code>/gdmirror &lt;link&gt;</code>",
        )
        return

    synth_msg = message
    # If not already specified, set upload destination to drive
    if "up:" not in text:
        synth_msg.text = f"{text} up: drive"
    await Mirror(client, synth_msg, is_leech=False).new_event()


@new_task
async def megamirror_handler(client, message):
    text = (message.text or message.caption or "").strip()
    args = text.split(maxsplit=1)
    if len(args) < 2 and not message.reply_to_message:
        await send_message(
            message,
            "⚠️ <b>Please provide or reply to a link to mirror to MEGA.</b>\n"
            "<i>Usage:</i> <code>/megamirror &lt;link&gt;</code>",
        )
        return

    synth_msg = message
    # Ensure upload destination is set to mega
    if "up:" not in text:
        synth_msg.text = f"{text} up: mega"
    await Mirror(client, synth_msg, is_leech=False).new_event()
