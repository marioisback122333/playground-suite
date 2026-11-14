"""
Telegram Bot handlers for Background Continuous Bot & Process Management.
Supervises Python bots 24/7 with interactive Telegram configuration collection,
crash self-healing, log streaming, and process controls.
"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from vibecoder.core.process_manager import process_manager
from vibecoder.core.project_manager import project_manager
from vibecoder.telegram_bot.ui.formatters import escape, format_bots_view, format_bot_logs
from vibecoder.telegram_bot.ui.keyboards import (
    bots_menu_keyboard,
    bot_logs_keyboard,
    bot_running_card_keyboard,
    main_menu_keyboard
)
from vibecoder.telegram_bot.handlers.start import is_authorized

logger = logging.getLogger("BotRunnerHandlers")

async def bots_menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Render continuous bots and process supervisor dashboard."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    proj = project_manager.get_active_project()
    bots = process_manager.list_bots()
    candidates = process_manager.detect_entrypoints(proj["path"])

    text = format_bots_view(bots, candidates, proj["name"])
    markup = bots_menu_keyboard(bots, candidates)

    if update.callback_query:
        await update.callback_query.answer()
        try:
            await update.callback_query.edit_message_text(
                text,
                reply_markup=markup,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True
            )
        except Exception:
            await update.callback_query.message.reply_text(
                text,
                reply_markup=markup,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True
            )
    else:
        await update.message.reply_text(
            text,
            reply_markup=markup,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True
        )

async def launch_bot_flow(update: Update, context: ContextTypes.DEFAULT_TYPE, proj: dict, entrypoint: str):
    """Initiate bot launch; prompts for missing configurations if required or starts immediately."""
    user = update.effective_user
    chat_id = update.effective_chat.id

    # Check for missing required configurations in .env or OS env
    missing = process_manager.detect_required_configs(proj["path"], entrypoint)
    if missing:
        context.user_data["pending_bot_config"] = {
            "project_path": proj["path"],
            "project_name": proj["name"],
            "entrypoint": entrypoint,
            "missing": missing,
            "idx": 0
        }
        prompt_text = (
            f"⚙️ <b>Bot Configuration Required</b>\n"
            f"─────────────────────────────\n"
            f"🤖 <b>Script:</b> <code>{escape(entrypoint)}</code>\n"
            f"📂 <b>Project:</b> <code>{escape(proj['name'])}</code>\n\n"
            f"The supervisor detected a missing environment variable:\n"
            f"🔑 <b>Variable:</b> <code>{escape(missing[0])}</code>\n"
            f"<i>(Step 1 of {len(missing)})</i>\n\n"
            f"Please reply with the value for <code>{escape(missing[0])}</code>:\n"
            f"<i>(Send /skip to leave unset, or /cancel to abort launch)</i>"
        )
        if update.callback_query:
            await update.callback_query.message.reply_text(prompt_text, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(prompt_text, parse_mode=ParseMode.HTML)
        return

    # No missing configs; start bot immediately
    status_msg = None
    launch_text = f"⏳ <b>Starting <code>{escape(entrypoint)}</code> under continuous supervisor...</b>"
    if update.callback_query:
        status_msg = await update.callback_query.message.reply_text(launch_text, parse_mode=ParseMode.HTML)
    else:
        status_msg = await update.message.reply_text(launch_text, parse_mode=ParseMode.HTML)

    ok, msg, info = process_manager.start_bot(proj["path"], entrypoint)
    if ok and info:
        card = (
            f"🚀 <b>Bot Running Continuously!</b>\n"
            f"─────────────────────────────\n"
            f"🤖 <b>Process:</b> <b>{escape(info.name)}</b>\n"
            f"🆔 <b>ID:</b> <code>{escape(info.id)}</code>\n"
            f"⚡ <b>PID:</b> <code>{info.pid}</code>\n"
            f"📂 <b>Project:</b> <code>{escape(proj['name'])}</code>\n"
            f"🔄 <b>Supervisor:</b> Active (Self-healing 24/7)\n"
            f"─────────────────────────────\n"
            f"💡 <i>This bot will run continuously until you explicitly stop it via Telegram.</i>"
        )
        await status_msg.edit_text(card, reply_markup=bot_running_card_keyboard(info.id), parse_mode=ParseMode.HTML)
    else:
        err_card = (
            f"❌ <b>Bot Launch Failed:</b>\n\n"
            f"<pre>{escape(msg)}</pre>\n\n"
            f"💡 <i>Check syntax with /test or review required configurations.</i>"
        )
        await status_msg.edit_text(
            err_card,
            reply_markup=bots_menu_keyboard(process_manager.list_bots(), [entrypoint]),
            parse_mode=ParseMode.HTML
        )

async def handle_bot_config_input(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> bool:
    """Handles sequential Telegram input for missing environment variables."""
    cfg = context.user_data.get("pending_bot_config")
    if not cfg:
        return False

    if text.strip().lower() == "/cancel":
        context.user_data.pop("pending_bot_config", None)
        await update.message.reply_text("❌ <b>Bot launch cancelled.</b>", parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
        return True

    idx = cfg["idx"]
    missing = cfg["missing"]
    current_var = missing[idx]

    if text.strip().lower() != "/skip":
        # Save value to .env
        process_manager.save_config_var(cfg["project_path"], current_var, text.strip())
        val_display = text.strip() if len(text.strip()) < 10 else f"{text.strip()[:4]}...{text.strip()[-3:]}"
        await update.message.reply_text(f"✅ Saved <code>{escape(current_var)}</code> = <code>{escape(val_display)}</code>", parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(f"⏭ Skipped <code>{escape(current_var)}</code>", parse_mode=ParseMode.HTML)

    idx += 1
    cfg["idx"] = idx

    if idx < len(missing):
        # Prompt for next variable
        next_var = missing[idx]
        prompt_text = (
            f"🔑 <b>Next Variable ({idx+1}/{len(missing)}):</b>\n"
            f"<code>{escape(next_var)}</code>\n\n"
            f"Please reply with the value for <code>{escape(next_var)}</code>:\n"
            f"<i>(Send /skip to leave unset, or /cancel to abort)</i>"
        )
        await update.message.reply_text(prompt_text, parse_mode=ParseMode.HTML)
        return True

    # All variables handled, clear state and launch bot!
    context.user_data.pop("pending_bot_config", None)
    entrypoint = cfg["entrypoint"]
    proj_path = cfg["project_path"]
    proj_name = cfg["project_name"]

    status_msg = await update.message.reply_text(
        f"✅ <b>All configurations ready! Launching <code>{escape(entrypoint)}</code>...</b>",
        parse_mode=ParseMode.HTML
    )

    ok, msg, info = process_manager.start_bot(proj_path, entrypoint)
    if ok and info:
        card = (
            f"🚀 <b>Bot Running Continuously!</b>\n"
            f"─────────────────────────────\n"
            f"🤖 <b>Process:</b> <b>{escape(info.name)}</b>\n"
            f"🆔 <b>ID:</b> <code>{escape(info.id)}</code>\n"
            f"⚡ <b>PID:</b> <code>{info.pid}</code>\n"
            f"📂 <b>Project:</b> <code>{escape(proj_name)}</code>\n"
            f"🔄 <b>Supervisor:</b> Active (Self-healing 24/7)\n"
            f"─────────────────────────────\n"
            f"💡 <i>This bot will run continuously until you explicitly stop it via Telegram.</i>"
        )
        await status_msg.edit_text(card, reply_markup=bot_running_card_keyboard(info.id), parse_mode=ParseMode.HTML)
    else:
        err_card = (
            f"❌ <b>Bot Launch Failed:</b>\n\n"
            f"<pre>{escape(msg)}</pre>\n\n"
            f"💡 <i>Check dependencies with /sh pip install -r requirements.txt or run /test.</i>"
        )
        await status_msg.edit_text(
            err_card,
            reply_markup=bots_menu_keyboard(process_manager.list_bots(), [entrypoint]),
            parse_mode=ParseMode.HTML
        )
    return True

async def bot_run_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback when user clicks a candidate script to run."""
    query = update.callback_query
    await query.answer()
    entrypoint = query.data.split(":", 1)[1]
    proj = project_manager.get_active_project()
    await launch_bot_flow(update, context, proj, entrypoint)

async def run_bot_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /run and /runbot commands."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    proj = project_manager.get_active_project()
    candidates = process_manager.detect_entrypoints(proj["path"])

    if context.args:
        target = context.args[0].strip()
        # Find exact or matching file in project
        from pathlib import Path
        p = Path(proj["path"]) / target
        if p.exists():
            await launch_bot_flow(update, context, proj, target)
            return
        elif (Path(proj["path"]) / f"{target}.py").exists():
            await launch_bot_flow(update, context, proj, f"{target}.py")
            return
        else:
            await update.message.reply_text(
                f"❌ Script <code>{escape(target)}</code> not found in <code>{escape(proj['name'])}</code>.\n"
                f"Available scripts: {', '.join([f'<code>{c}</code>' for c in candidates]) or 'None'}",
                parse_mode=ParseMode.HTML
            )
            return

    # No arguments passed
    if len(candidates) == 1:
        await launch_bot_flow(update, context, proj, candidates[0])
    else:
        await bots_menu_handler(update, context)

async def bot_stop_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback when user clicks Stop on a running bot."""
    query = update.callback_query
    bot_id = query.data.split(":", 1)[1]
    ok, msg = process_manager.stop_bot(bot_id)
    await query.answer(msg)

    # Refresh bots menu
    proj = project_manager.get_active_project()
    bots = process_manager.list_bots()
    candidates = process_manager.detect_entrypoints(proj["path"])
    text = format_bots_view(bots, candidates, proj["name"])
    markup = bots_menu_keyboard(bots, candidates)
    try:
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
    except Exception:
        pass

async def stop_bot_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /stopbot command."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    running = [b for b in process_manager.list_bots() if b.get("status") == "RUNNING"]
    if not running:
        await update.message.reply_text("⚪ No managed bots are currently running.", reply_markup=main_menu_keyboard())
        return

    if context.args:
        target = context.args[0].strip()
        ok, msg = process_manager.stop_bot(target)
        icon = "✅" if ok else "❌"
        await update.message.reply_text(f"{icon} {escape(msg)}", parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
        return

    if len(running) == 1:
        bot = running[0]
        ok, msg = process_manager.stop_bot(bot["id"])
        await update.message.reply_text(f"⏹ <b>{escape(bot['name'])}</b> has been stopped.", parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
        return

    # Multiple running bots: render stop selection keyboard
    keyboard = []
    for b in running:
        keyboard.append([InlineKeyboardButton(f"⏹ Stop {b['name']}", callback_data=f"bot_stop:{b['id']}")])
    keyboard.append([InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")])
    await update.message.reply_text("👇 Select a bot to stop:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML)

async def bot_restart_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback to restart a bot."""
    query = update.callback_query
    await query.answer("🔄 Restarting bot...")
    bot_id = query.data.split(":", 1)[1]
    ok, msg, info = process_manager.restart_bot(bot_id)

    proj = project_manager.get_active_project()
    bots = process_manager.list_bots()
    candidates = process_manager.detect_entrypoints(proj["path"])
    text = format_bots_view(bots, candidates, proj["name"])
    markup = bots_menu_keyboard(bots, candidates)
    try:
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
    except Exception:
        pass

async def bot_logs_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback to stream trailing bot logs."""
    query = update.callback_query
    await query.answer()
    bot_id = query.data.split(":", 1)[1]

    info = process_manager.get_bot(bot_id)
    name = info.name if info else bot_id
    is_running = (info.status == "RUNNING") if info else False
    logs = process_manager.get_logs(bot_id, lines=35)

    text = format_bot_logs(name, logs)
    markup = bot_logs_keyboard(bot_id, is_running=is_running)
    try:
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.reply_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

async def bot_logs_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /botlogs command."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    bots = process_manager.list_bots()
    if not bots:
        await update.message.reply_text("⚪ No managed bots found.", reply_markup=main_menu_keyboard())
        return

    target_bot = None
    if context.args:
        target_id = context.args[0].strip()
        matched = [b for b in bots if target_id.lower() in b["id"].lower() or target_id.lower() in b["name"].lower()]
        if matched:
            target_bot = matched[0]
    else:
        # Default to running bot or first bot
        running = [b for b in bots if b.get("status") == "RUNNING"]
        target_bot = running[0] if running else bots[0]

    if not target_bot:
        await update.message.reply_text("❌ Bot not found.", reply_markup=main_menu_keyboard())
        return

    logs = process_manager.get_logs(target_bot["id"], lines=35)
    is_running = target_bot.get("status") == "RUNNING"
    text = format_bot_logs(target_bot["name"], logs)
    markup = bot_logs_keyboard(target_bot["id"], is_running=is_running)
    await update.message.reply_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
