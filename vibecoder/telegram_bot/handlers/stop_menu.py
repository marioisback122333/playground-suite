"""
Universal Stop & Cancellation Control Center for VibeCoder Telegram Bot.
Instantly cancels active Vibe Coding generation tasks and terminates background
bots, web tunnels, or services with 1-click controls.
"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from vibecoder.core.process_manager import process_manager
from vibecoder.core.tunnel_manager import tunnel_manager
from vibecoder.core.engine_manager import engine_manager
from vibecoder.telegram_bot.ui.formatters import escape
from vibecoder.telegram_bot.ui.keyboards import main_menu_keyboard
from vibecoder.telegram_bot.handlers.start import is_authorized

logger = logging.getLogger("StopControlCenter")

def format_stop_center(running_bots: list, running_tunnels: list) -> str:
    lines = [
        "🛑 <b>Stop Controls & Service Manager</b>",
        "─────────────────────────────"
    ]

    total = len(running_bots) + len(running_tunnels)
    if total == 0:
        lines.append("⚪ <b>All Clear:</b> No background bots, tunnels, or active coding tasks are currently running.\n")
        lines.append("💡 <i>Everything is idle. Your workspace is ready for new tasks!</i>")
        return "\n".join(lines)

    lines.append(f"⚡ <b>Active Background Services ({total}):</b>\n")

    if running_bots:
        lines.append(f"🤖 <b>Managed Python Bots ({len(running_bots)}):</b>")
        for b in running_bots:
            uptime_s = b.get("uptime_seconds", 0)
            mins, secs = divmod(uptime_s, 60)
            lines.append(
                f"• <b>{escape(b['name'])}</b> | PID: <code>{b.get('pid', 'N/A')}</code> | ⏱ {mins}m {secs}s"
            )
        lines.append("")

    if running_tunnels:
        lines.append(f"🌐 <b>Cloudflare Web Tunnels ({len(running_tunnels)}):</b>")
        for t in running_tunnels:
            lines.append(
                f"• <b>Port {t['port']}</b> 🔗 <a href=\"{t['url']}\">{escape(t['url'])}</a>"
            )
        lines.append("")

    lines.append("─────────────────────────────\n👇 <i>Tap any service below to stop it, or tap 'Stop All' to terminate everything:</i>")
    return "\n".join(lines)

def stop_center_keyboard(running_bots: list, running_tunnels: list) -> InlineKeyboardMarkup:
    keyboard = []

    # Individual bot stop buttons
    for b in running_bots:
        b_name = b["name"][:18]
        keyboard.append([
            InlineKeyboardButton(f"⏹ Stop Bot: {b_name}", callback_data=f"stop_svc:bot:{b['id']}")
        ])

    # Individual tunnel stop buttons
    for t in running_tunnels:
        p = t["port"]
        keyboard.append([
            InlineKeyboardButton(f"⏹ Stop Tunnel: Port {p}", callback_data=f"stop_svc:tunnel:{p}")
        ])

    # Stop All button if multiple services
    total = len(running_bots) + len(running_tunnels)
    if total > 1:
        keyboard.append([
            InlineKeyboardButton("🛑 STOP ALL SERVICES & BOTS", callback_data="stop_svc:all")
        ])

    keyboard.append([
        InlineKeyboardButton("🔄 Refresh Status", callback_data="menu_stop_center"),
        InlineKeyboardButton("🏠 Main Dashboard", callback_data="menu_dashboard")
    ])
    return InlineKeyboardMarkup(keyboard)

async def stop_command_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /stop, /cancel, /kill commands and menu_stop_center callback."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    query = update.callback_query
    if query:
        try:
            await query.answer()
        except Exception:
            pass

    # Check 1: Is a Vibe Coding generation task or engine process running?
    vibe_task = context.user_data.pop("active_vibe_task", None)
    has_active_engine = engine_manager.has_active_process()

    if (vibe_task and not vibe_task.done()) or has_active_engine:
        # Abort active engines and tasks unconditionally
        try:
            engine_manager.abort_active()
        except Exception as e:
            logger.error(f"Error aborting active engine: {e}")

        if vibe_task and not vibe_task.done():
            vibe_task.cancel()

        stop_event = context.user_data.pop("active_vibe_stop_event", None)
        if stop_event:
            stop_event.set()

        stop_msg = (
            "⏹ <b>Vibe Coding Task Stopped!</b>\n"
            "─────────────────────────────\n"
            "<i>The active code generation and reasoning process was immediately terminated. Your workspace files are safe.</i>"
        )
        if query:
            try:
                await query.edit_message_text(stop_msg, parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
                return
            except Exception:
                pass
        await update.effective_chat.send_message(stop_msg, parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
        return

    # Check 2: Check running bots and tunnels
    all_bots = process_manager.list_bots()
    running_bots = [b for b in all_bots if b.get("status") == "RUNNING"]
    running_tunnels = tunnel_manager.list_tunnels()

    # Handle direct arguments (e.g. /stop all, /stop bot, /stop 8000)
    if context.args:
        arg = context.args[0].strip().lower()
        if arg in ("all", "everything"):
            process_manager.stop_all()
            tunnel_manager.stop_all()
            reply = "🛑 <b>All background bots and tunnels have been stopped.</b>"
            await update.effective_chat.send_message(reply, parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
            return
        elif arg.isdigit():
            port = int(arg)
            ok, msg = tunnel_manager.stop_tunnel(port)
            icon = "✅" if ok else "❌"
            await update.effective_chat.send_message(f"{icon} {escape(msg)}", parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
            return
        else:
            ok, msg = process_manager.stop_bot(arg)
            icon = "✅" if ok else "❌"
            await update.effective_chat.send_message(f"{icon} {escape(msg)}", parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard())
            return

    # Render Stop Control Center
    text = format_stop_center(running_bots, running_tunnels)
    markup = stop_center_keyboard(running_bots, running_tunnels)
    if query:
        try:
            await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
            return
        except Exception as e:
            if "not modified" not in str(e).lower():
                pass
    await update.effective_chat.send_message(text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)

async def stop_service_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback for individual and bulk stop actions."""
    query = update.callback_query
    data = query.data

    if data == "menu_stop_center":
        await query.answer()
    elif data == "stop_svc:all":
        process_manager.stop_all()
        tunnel_manager.stop_all()
        await query.answer("🛑 Stopped all background services & bots!", show_alert=True)
    elif data.startswith("stop_svc:bot:"):
        bot_id = data.split(":", 2)[2]
        ok, msg = process_manager.stop_bot(bot_id)
        await query.answer(f"⏹ {msg}", show_alert=True)
    elif data.startswith("stop_svc:tunnel:"):
        port_str = data.split(":", 2)[2]
        try:
            port = int(port_str)
            ok, msg = tunnel_manager.stop_tunnel(port)
            await query.answer(f"⏹ {msg}", show_alert=True)
        except ValueError:
            pass

    # Refresh Stop Control Center
    all_bots = process_manager.list_bots()
    running_bots = [b for b in all_bots if b.get("status") == "RUNNING"]
    running_tunnels = tunnel_manager.list_tunnels()

    text = format_stop_center(running_bots, running_tunnels)
    markup = stop_center_keyboard(running_bots, running_tunnels)

    try:
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
    except Exception:
        pass
