"""
Vibe Coding prompt processor for VibeCoder Telegram Bot.
Transforms natural language vibes into autonomous code generation, diffing, and testing.
"""

import asyncio
import time
import logging
from collections import deque
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode, ChatAction

logger = logging.getLogger("VibeHandler")

from vibecoder.config import settings
from vibecoder.core.project_manager import project_manager
from vibecoder.core.engine_manager import engine_manager
from vibecoder.telegram_bot.ui.formatters import escape, format_vibe_result
from vibecoder.telegram_bot.ui.keyboards import vibe_result_keyboard, main_menu_keyboard
from vibecoder.telegram_bot.handlers.start import is_authorized

async def vibe_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    text = update.message.text.strip()
    if not text:
        return

    # Check if user is responding to a bot configuration prompt
    if "pending_bot_config" in context.user_data and context.user_data["pending_bot_config"]:
        from vibecoder.telegram_bot.handlers.bot_runner import handle_bot_config_input
        handled = await handle_bot_config_input(update, context, text)
        if handled:
            return

    pending = context.user_data.get("pending_action")
    if pending == "new_project_name":
        context.user_data["pending_action"] = None
        tmpl = context.user_data.get("selected_template", "python")
        success, msg, path = project_manager.create_project(text, tmpl)
        if success:
            await update.message.reply_text(
                f"✅ <b>Project Created!</b>\n\n{escape(msg)}\nPath: <code>{escape(path)}</code>\n\nReady for vibe coding!",
                reply_markup=main_menu_keyboard(),
                parse_mode=ParseMode.HTML
            )
        else:
            await update.message.reply_text(f"❌ <b>Creation Failed:</b> {escape(msg)}", parse_mode=ParseMode.HTML)
        return

    elif pending == "clone_repo_url":
        context.user_data["pending_action"] = None
        status_msg = await update.message.reply_text(f"⏳ Cloning repository <code>{escape(text)}</code>...", parse_mode=ParseMode.HTML)
        success, msg, path = project_manager.clone_repo(text)
        if success:
            await status_msg.edit_text(
                f"✅ <b>Repository Cloned!</b>\n\n{escape(msg)}\nPath: <code>{escape(path)}</code>\n\nReady for vibe coding!",
                reply_markup=main_menu_keyboard(),
                parse_mode=ParseMode.HTML
            )
        else:
            await status_msg.edit_text(f"❌ <b>Clone Failed:</b> {escape(msg)}", parse_mode=ParseMode.HTML)
        return

    elif pending == "set_copilot_token":
        context.user_data["pending_action"] = None
        status_msg = await update.message.reply_text("⏳ Verifying Copilot token...", parse_mode=ParseMode.HTML)
        from vibecoder.core.auth_manager import auth_manager
        ok, msg = await auth_manager.set_copilot_token(text)
        icon = "✅" if ok else "❌"
        await status_msg.edit_text(f"{icon} <b>Copilot Auth:</b> {escape(msg)}", reply_markup=main_menu_keyboard(), parse_mode=ParseMode.HTML)
        return

    elif pending == "set_gemini_auth":
        context.user_data["pending_action"] = None
        status_msg = await update.message.reply_text("⏳ Applying and validating Gemini credentials...", parse_mode=ParseMode.HTML)
        from vibecoder.core.auth_manager import auth_manager
        ok, msg = await auth_manager.set_gemini_auth(text)
        icon = "✅" if ok else "❌"
        await status_msg.edit_text(f"{icon} <b>Gemini Auth:</b> {escape(msg)}", reply_markup=main_menu_keyboard(), parse_mode=ParseMode.HTML)
        return

    elif pending == "set_openrouter_key":
        context.user_data["pending_action"] = None
        status_msg = await update.message.reply_text("⏳ Testing OpenRouter API key...", parse_mode=ParseMode.HTML)
        from vibecoder.core.auth_manager import auth_manager
        ok, msg = await auth_manager.set_openrouter_key(text)
        icon = "✅" if ok else "❌"
        await status_msg.edit_text(f"{icon} <b>OpenRouter:</b> {escape(msg)}", reply_markup=main_menu_keyboard(), parse_mode=ParseMode.HTML)
        return

    elif pending == "add_memory_rule":
        context.user_data["pending_action"] = None
        from vibecoder.core.self_improvement.memory import experience_memory
        from vibecoder.telegram_bot.ui.keyboards import self_improvement_keyboard
        proj = project_manager.get_active_project()
        lesson = experience_memory.add_lesson(
            rule=text,
            category="architecture",
            source="user_rule",
            confidence=1.0,
            project_dir=proj.get("path")
        )
        await update.message.reply_text(
            f"✅ <b>Learned Rule Added to Memory!</b>\n\n"
            f"• <b>Rule:</b> <i>{escape(lesson.rule)}</i>\n"
            f"• <b>Confidence:</b> <code>100%</code>\n\n"
            f"VibeCoder will apply this guideline when relevant coding tasks are executed.",
            reply_markup=self_improvement_keyboard(),
            parse_mode=ParseMode.HTML
        )
        return

    elif pending == "host_custom_port":
        context.user_data["pending_action"] = None
        try:
            port = int(text.strip())
            from vibecoder.core.tunnel_manager import tunnel_manager
            from vibecoder.telegram_bot.ui.keyboards import tunnels_menu_keyboard
            from vibecoder.telegram_bot.ui.formatters import format_tunnels_view

            status_msg = await update.message.reply_text(
                f"⏳ <b>Connecting port {port} to Cloudflare Edge Network...</b>",
                parse_mode=ParseMode.HTML
            )
            ok, msg, url = await tunnel_manager.start_tunnel(port)
            if ok and url:
                await status_msg.edit_text(
                    f"✅ <b>Cloudflare Tunnel Live!</b>\n"
                    f"─────────────────────────────\n"
                    f"🔌 <b>Port:</b> <code>{port}</code>\n"
                    f"🌐 <b>Public URL:</b> <a href=\"{url}\">{escape(url)}</a>\n\n"
                    f"<i>Your local service is now reachable anywhere worldwide via secure HTTPS!</i>",
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=False
                )
            else:
                await status_msg.edit_text(
                    f"❌ <b>Tunnel Creation Failed:</b>\n<pre>{escape(msg)}</pre>",
                    parse_mode=ParseMode.HTML
                )

            # Follow up with updated tunnels dashboard
            proj_cur = project_manager.get_active_project()
            tunnels = tunnel_manager.list_tunnels()
            ports = tunnel_manager.get_active_ports()
            await update.message.reply_text(
                format_tunnels_view(tunnels, ports, proj_cur.get("name", "Unknown")),
                reply_markup=tunnels_menu_keyboard(tunnels, ports),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True
            )
            return
        except ValueError:
            await update.message.reply_text(
                "❌ <b>Invalid Port:</b> Please enter a valid numerical port (e.g. <code>8000</code>).",
                parse_mode=ParseMode.HTML
            )
            return

    proj = project_manager.get_active_project()
    engine = engine_manager.get_engine()

    # Determine active model display name
    eng_key = engine.name.lower()
    if eng_key == "antigravity":
        m = settings.get("agy_model", "gemini-3.8-flash-medium")
        model_display = "Gemini 3.8 Flash" if "gemini-3.8-flash" in m else m
    elif eng_key == "ensemble":
        model_display = "Gemini 3.8 Flash (Auto Vibe)"
    elif eng_key == "copilot":
        model_display = "GitHub Copilot"
    elif eng_key == "aider":
        model_display = "Aider (OpenRouter)"
    else:
        model_display = engine.name.capitalize()

    start_time = time.time()
    current_stage = "Inspecting workspace files & dependencies..."
    spinners = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    recent_commands = deque(maxlen=5)
    recent_commands.append(f"$ cd {proj['name']}")
    recent_commands.append("• Initializing workspace analysis...")

    def format_status_card(spinner: str, elapsed: int) -> str:
        mins, secs = divmod(elapsed, 60)
        time_str = f"{mins:02d}:{secs:02d}"
        cmds_str = "\n".join(recent_commands) if recent_commands else "• Waiting for activity..."
        return (
            "⚡ <b>𝗩𝗜𝗕𝗘 𝗖𝗢𝗗𝗘𝗥 • 𝗟𝗜𝗩𝗘 𝗧𝗘𝗥𝗠𝗜𝗡𝗔𝗟</b>\n"
            "─────────────────────────────\n"
            f"📂 <b>Project:</b> <code>{escape(proj['name'])}</code>\n"
            f"🤖 <b>Model:</b> <code>{escape(model_display)}</code>\n"
            f"⏱ <b>Elapsed:</b> <code>{time_str}</code> {spinner}\n"
            "─────────────────────────────\n"
            "🎯 <b>Current Task:</b>\n"
            f"<b>{escape(current_stage)}</b>\n\n"
            "💻 <b>Live Activity (Recent commands):</b>\n"
            f"<pre>{escape(cmds_str)}</pre>\n"
            "─────────────────────────────\n"
            f"💬 <i>'{escape(text[:100])}'</i>"
        )

    stop_vibe_kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⏹ Stop Vibe Coding", callback_data="vibe_stop_active")]
    ])

    status_msg = await update.message.reply_text(
        format_status_card("⠋", 0),
        reply_markup=stop_vibe_kb,
        parse_mode=ParseMode.HTML
    )

    stop_animation = asyncio.Event()
    context.user_data["active_vibe_stop_event"] = stop_animation

    async def animate_progress():
        idx = 0
        last_card = ""
        while not stop_animation.is_set():
            try:
                await update.effective_chat.send_action(ChatAction.TYPING)
                elapsed = int(time.time() - start_time)
                spinner = spinners[idx % len(spinners)]
                idx += 1
                card = format_status_card(spinner, elapsed)
                if card != last_card:
                    await status_msg.edit_text(card, reply_markup=stop_vibe_kb, parse_mode=ParseMode.HTML)
                    last_card = card
            except Exception:
                pass
            try:
                await asyncio.wait_for(stop_animation.wait(), timeout=2.5)
            except asyncio.TimeoutError:
                pass

    anim_task = asyncio.create_task(animate_progress())

    async def on_progress(stage: str, details: str):
        nonlocal current_stage
        current_stage = f"{stage}: {details}"
        if any(details.startswith(p) for p in ("$", "view_file", "edit_file", "find_by_name", "list_dir", "grep_search", "tool:", "✔", "✘")):
            recent_commands.append(details)
        else:
            short = details if len(details) <= 45 else details[:42] + "..."
            recent_commands.append(f"⚡ {stage}: {short}")

    vibe_task = asyncio.create_task(
        engine_manager.run_vibe(
            prompt=text,
            project_dir=proj["path"],
            on_progress=on_progress
        )
    )
    context.user_data["active_vibe_task"] = vibe_task
    context.user_data["active_vibe_status_msg"] = status_msg

    try:
        result = await vibe_task
    except asyncio.CancelledError:
        logger.info("Active vibe task cancelled by user.")
        engine_manager.abort_active()
        stop_animation.set()
        try:
            await anim_task
        except Exception:
            pass
        return
    except Exception as e:
        logger.error(f"Vibe execution error: {e}", exc_info=True)
        from vibecoder.core.engines.base import EngineResult
        result = EngineResult(
            success=False,
            engine=engine.name.capitalize(),
            prompt=text,
            duration=time.time() - start_time,
            error=str(e)
        )
    finally:
        context.user_data.pop("active_vibe_task", None)
        context.user_data.pop("active_vibe_status_msg", None)
        context.user_data.pop("active_vibe_stop_event", None)
        stop_animation.set()
        try:
            await anim_task
        except Exception:
            pass

    result_text = format_vibe_result(result)
    markup = vibe_result_keyboard()

    try:
        await status_msg.edit_text(result_text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await status_msg.edit_text(result_text[:4000], reply_markup=markup, parse_mode=ParseMode.HTML)

async def vibe_stop_active_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback triggered when user clicks '⏹ Stop Vibe Coding' button."""
    query = update.callback_query

    # 1. Unconditionally terminate active CLI engine subprocess group FIRST
    try:
        engine_manager.abort_active()
    except Exception as e:
        logger.error(f"Error calling abort_active: {e}")

    # 2. Cancel active vibe generation asyncio task
    task = context.user_data.pop("active_vibe_task", None)
    if task and not task.done():
        task.cancel()

    # 3. Stop background animation immediately
    stop_event = context.user_data.pop("active_vibe_stop_event", None)
    if stop_event:
        stop_event.set()

    # 4. Safely answer callback query (ignoring timeout if query is too old)
    if query:
        try:
            await query.answer("⏹ Vibe Coding stopped.")
        except Exception:
            pass

    # 5. Notify user and restore dashboard
    msg = (
        "⏹ <b>Vibe Coding Stopped by User</b>\n"
        "─────────────────────────────\n"
        "<i>The active generation and reasoning session was aborted immediately at your request. Your workspace files are safe.</i>"
    )
    if query:
        try:
            await query.edit_message_text(msg, reply_markup=main_menu_keyboard(), parse_mode=ParseMode.HTML)
            return
        except Exception:
            pass

    try:
        await update.effective_chat.send_message(msg, reply_markup=main_menu_keyboard(), parse_mode=ParseMode.HTML)
    except Exception:
        pass

async def vibe_document_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    doc = update.message.document
    if not doc:
        return

    file_name = doc.file_name or "uploaded_file"
    status_msg = await update.message.reply_text(f"📥 <i>Receiving document:</i> <code>{escape(file_name)}</code>...", parse_mode=ParseMode.HTML)

    file = await context.bot.get_file(doc.file_id)
    content_bytes = await file.download_as_bytearray()

    # Case 1: Gemini / Antigravity OAuth token
    if "antigravity" in file_name.lower() or file_name.endswith(".token") or (file_name.endswith(".json") and b"token" in content_bytes):
        from vibecoder.core.auth_manager import auth_manager
        text_payload = content_bytes.decode(errors="replace")
        ok, msg = await auth_manager.set_gemini_auth(text_payload)
        icon = "✅" if ok else "❌"
        await status_msg.edit_text(
            f"{icon} <b>Gemini Credentials File Imported!</b>\n\n{escape(msg)}",
            reply_markup=main_menu_keyboard(),
            parse_mode=ParseMode.HTML
        )
        return

    # Case 2: Save to active project
    proj = project_manager.get_active_project()
    target_path = Path(proj["path"]) / file_name
    target_path.write_bytes(content_bytes)

    await status_msg.edit_text(
        f"✅ <b>File Saved to Project!</b>\n\n"
        f"Saved <code>{escape(file_name)}</code> ({round(len(content_bytes)/1024, 1)} KB) to <code>{escape(proj['name'])}</code>.",
        reply_markup=main_menu_keyboard(),
        parse_mode=ParseMode.HTML
    )

