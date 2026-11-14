try:
    from .. import LOGGER, user_data, sudo_users
except Exception:
    import logging
    LOGGER = logging.getLogger("dump_chat")
    user_data = {}
    sudo_users = set()

from ..core.config_manager import Config
from ..helper.ext_utils.bot_utils import new_task, update_user_ldata
try:
    from ..helper.ext_utils.db_handler import database
except Exception:
    class DummyDB:
        async def update_user_data(self, *a, **k): pass
        async def update_config(self, *a, **k): pass
    database = DummyDB()

from ..helper.telegram_helper.message_utils import send_message


@new_task
async def set_dump_chat(_, message):
    user = message.from_user or getattr(message, "sender_chat", None)
    user_id = user.id if user else message.chat.id
    text_parts = message.text.strip().split()

    is_owner_or_sudo = bool(user_id == Config.OWNER_ID or user_id in sudo_users)

    # Case 1: command sent with arguments e.g. /setdump -100xxxxxxxxxx or /setdump clear
    if len(text_parts) > 1:
        arg = text_parts[1].strip()

        if arg.lower() in ("clear", "reset", "none", "rm", "delete"):
            update_user_ldata(user_id, "LEECH_DUMP_CHAT", "")
            await database.update_user_data(user_id)
            if is_owner_or_sudo:
                Config.LEECH_DUMP_CHAT = ""
                await database.update_config({"LEECH_DUMP_CHAT": ""})
            await send_message(message, "🗑️ <b>Default Leech Dump Chat has been cleared.</b>")
            return

        target = arg
        update_user_ldata(user_id, "LEECH_DUMP_CHAT", target)
        await database.update_user_data(user_id)

        global_note = ""
        if is_owner_or_sudo:
            Config.LEECH_DUMP_CHAT = target
            await database.update_config({"LEECH_DUMP_CHAT": target})
            global_note = "\n🌐 <i>Saved as global bot default for all users.</i>"

        resp = (
            f"✅ <b>Default Leech Dump Chat Set Successfully!</b>\n"
            f"📍 <b>Destination:</b> <code>{target}</code>"
            f"{global_note}\n\n"
            f"🚀 <i>All future leech tasks and batches will upload directly to this chat and pin the master index!</i>"
        )
        await send_message(message, resp)
        return

    # Case 2: /setdump sent inside a channel or supergroup without arguments
    chat_type = getattr(message.chat.type, "name", str(message.chat.type)).upper()
    if chat_type in ("CHANNEL", "SUPERGROUP") or "CHANNEL" in chat_type or "SUPERGROUP" in chat_type:
        chat_id = message.chat.id
        thread_id = getattr(message, "message_thread_id", None)
        dest_val = f"{chat_id}|{thread_id}" if thread_id else str(chat_id)

        update_user_ldata(user_id, "LEECH_DUMP_CHAT", dest_val)
        await database.update_user_data(user_id)

        if is_owner_or_sudo:
            Config.LEECH_DUMP_CHAT = dest_val
            await database.update_config({"LEECH_DUMP_CHAT": dest_val})

        resp = (
            f"✅ <b>This chat has been set as your Default Leech Dump Chat!</b>\n"
            f"📍 <b>Chat ID:</b> <code>{dest_val}</code>\n"
            f"🏷️ <b>Title:</b> {getattr(message.chat, "title", "") or "Private Channel"}\n\n"
            f"📌 <i>Future uploads will arrive here and have their index pinned automatically.</i>"
        )
        await send_message(message, resp)
        return

    # Case 3: /setdump sent in DM without arguments -> show current status & usage
    user_dict = user_data.get(user_id, {})
    curr_user_dump = user_dict.get("LEECH_DUMP_CHAT") or "Not set"
    curr_global_dump = Config.LEECH_DUMP_CHAT or "Not set"

    resp = (
        f"╭──「 📍 <b>DEFAULT DUMP CHAT SETTINGS</b> 」\n"
        f"│ 👤 <b>Your Default:</b> <code>{curr_user_dump}</code>\n"
        f"│ 🌐 <b>Bot Global Default:</b> <code>{curr_global_dump}</code>\n"
        f"╰────────────────────────\n\n"
        f"<b>Ways to set directly:</b>\n"
        f"• <code>/setdump &lt;channel_id&gt;</code> (e.g. <code>/setdump -1002345678901</code>)\n"
        f"• <code>/setdump &lt;chat_id|topic_id&gt;</code> (for forum topics)\n"
        f"• Send <code>/setdump</code> <b>directly inside your private channel</b>!\n"
        f"• <code>/setdump clear</code> to remove your default.\n\n"
        f"<b>Per-task Dump Chat flags:</b>\n"
        f"• <code>/coomleech &lt;link&gt; -dump &lt;channel_id&gt;</code> (Coomer/Kemono directly to channel)\n"
        f"• <code>/leech &lt;link&gt; -dump &lt;channel_id&gt;</code>\n\n"
        f"💡 <i>You can also use the interactive buttons via <code>/userset</code> ➔ Leech Destination.</i>"
    )
    await send_message(message, resp)
