"""
Main Telegram Bot Application entry point for VibeCoder.
Wires up all command handlers, inline callbacks, and execution loops.
"""

import sys
import logging
import asyncio
import time
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

from vibecoder.telegram_bot.handlers import start, engines, projects, git_menu, shell_cmd, backup, vibe, auth, tunnel_menu, bot_runner, stop_menu, memory_menu
from vibecoder.config import TELEGRAM_BOT_TOKEN, OWNER_ID

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("VibeCoderBot")

async def on_startup(app: Application):
    """Notify owner when bot starts or recovers from a crash/reboot."""
    logger.info("VibeCoder Bot initialized and ready.")

    # Initialize continuous process supervisor and crash notification callback
    from vibecoder.core.process_manager import process_manager
    process_manager.ensure_supervisor_running()

    async def on_bot_crash(info, reason):
        if OWNER_ID:
            try:
                from vibecoder.telegram_bot.ui.formatters import escape
                alert_text = (
                    f"⚠️ <b>Supervisor Alert: Bot Issue Detected!</b>\n"
                    f"─────────────────────────────\n"
                    f"🤖 <b>Bot:</b> <code>{escape(info.name)}</code>\n"
                    f"⚡ <b>Event:</b> {escape(reason)}\n"
                    f"🔄 <b>Total Restarts:</b> {info.restarts}\n"
                    f"⏱ <b>Status:</b> <b>{info.status}</b>\n"
                    f"─────────────────────────────\n"
                    f"💡 <i>Continuous supervisor auto-recovers bots until stopped by user.</i>"
                )
                await app.bot.send_message(chat_id=OWNER_ID, text=alert_text, parse_mode=ParseMode.HTML)
            except Exception as err:
                logger.warning(f"Could not send crash alert: {err}")

    process_manager.set_crash_callback(on_bot_crash)
    if OWNER_ID:
        try:
            from vibecoder.config import CODESPACE_NAME, settings
            from vibecoder.core.project_manager import project_manager
            from vibecoder.telegram_bot.ui.formatters import escape
            proj = project_manager.get_active_project()
            eng = settings.get("default_engine", "antigravity")
            text = (
                "🚀 <b>VibeCoder Online!</b>\n"
                "─────────────────────────────\n"
                f"🛰 <b>Codespace:</b> <code>{escape(CODESPACE_NAME)}</code> 🟢\n"
                f"📂 <b>Active Project:</b> <code>{escape(proj['name'])}</code>\n"
                f"🤖 <b>AI Engine:</b> <b>{escape(eng)}</b>\n"
                "⏱ <b>Status:</b> System recovered &amp; listening for commands!\n"
                "─────────────────────────────\n"
                "💡 <i>Send any message or prompt to vibe code autonomously!</i>"
            )
            await app.bot.send_message(
                chat_id=OWNER_ID,
                text=text,
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.warning(f"Could not send startup notification: {e}")

async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Handle unexpected errors without terminating the bot application."""
    logger.error("Exception while handling an update:", exc_info=context.error)
    err = context.error
    if err:
        err_str = str(err)
        # Benign Telegram UI race conditions or duplicate clicks
        if any(ign in err_str for ign in [
            "Message is not modified",
            "Query is too old",
            "message to edit not found",
            "have not been modified"
        ]):
            logger.debug(f"Ignoring benign Telegram error: {err_str}")
            return

    if isinstance(update, Update) and update.effective_message:
        try:
            from vibecoder.telegram_bot.ui.formatters import escape
            err_msg = str(context.error)
            if len(err_msg) > 200:
                err_msg = err_msg[:200] + "..."
            await update.effective_message.reply_text(
                f"⚠️ <b>Recovered from unexpected error:</b>\n<code>{escape(err_msg)}</code>\n\n"
                "<i>Your workspace state and project files are safe. Tap /start to reload dashboard.</i>",
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass

async def reset_session_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from vibecoder.core.engine_manager import engine_manager
    from vibecoder.core.project_manager import project_manager
    from vibecoder.telegram_bot.ui.formatters import escape
    proj = project_manager.get_active_project()
    engine_manager.reset_conversation(proj.get("path"))
    await update.message.reply_text(
        f"🧹 <b>Conversation context reset for <code>{escape(proj['name'])}</code>!</b>\n"
        "Your next prompt will start a clean reasoning session.",
        parse_mode=ParseMode.HTML
    )

async def reset_session_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Conversation context reset!")
    from vibecoder.core.engine_manager import engine_manager
    from vibecoder.core.project_manager import project_manager
    from vibecoder.telegram_bot.ui.formatters import escape
    proj = project_manager.get_active_project()
    engine_manager.reset_conversation(proj.get("path"))
    await query.message.reply_text(
        f"🧹 <b>Conversation context reset for <code>{escape(proj['name'])}</code>!</b>\n"
        "Your next prompt will start a clean reasoning session.",
        parse_mode=ParseMode.HTML
    )

def build_application(token: str) -> Application:
    app = Application.builder().token(token).post_init(on_startup).build()
    from tools.manager_bot import register
    register(app)
    app.add_error_handler(global_error_handler)

    # Commands
    app.add_handler(CommandHandler(["start", "menu"], start.start_handler))
    app.add_handler(CommandHandler("help", start.help_handler))
    app.add_handler(CommandHandler(["engine", "engines"], engines.engines_menu_handler))
    app.add_handler(CommandHandler(["projects", "project", "switch"], projects.projects_menu_handler))
    app.add_handler(CommandHandler("clone", projects.clone_command))
    app.add_handler(CommandHandler("new", projects.new_command))
    app.add_handler(CommandHandler(["reset", "clear"], reset_session_handler))
    app.add_handler(CommandHandler(["git", "status"], git_menu.git_menu_handler))
    app.add_handler(CommandHandler("diff", git_menu.view_diff_handler))
    app.add_handler(CommandHandler("commit", git_menu.commit_handler))
    app.add_handler(CommandHandler("push", git_menu.push_handler))
    app.add_handler(CommandHandler(["pull", "git_pull"], git_menu.pull_handler))
    app.add_handler(CommandHandler(["publish", "github_publish"], git_menu.publish_handler))
    app.add_handler(CommandHandler(["sync", "update"], git_menu.sync_workspace_handler))
    app.add_handler(CommandHandler("revert", git_menu.revert_confirm_handler))
    app.add_handler(CommandHandler(["test", "tests"], shell_cmd.run_tests_handler))
    app.add_handler(CommandHandler(["sh", "terminal"], shell_cmd.shell_command_handler))
    app.add_handler(CommandHandler(["backup", "transport", "export"], backup.backup_menu_handler))
    app.add_handler(CommandHandler(["auth", "login"], auth.auth_command))
    app.add_handler(CommandHandler(["host", "tunnel", "tunnels", "ports"], tunnel_menu.tunnels_menu_handler))
    app.add_handler(CommandHandler("serve", tunnel_menu.serve_command_handler))
    app.add_handler(CommandHandler(["bots", "bot"], bot_runner.bots_menu_handler))
    app.add_handler(CommandHandler(["run", "runbot"], bot_runner.run_bot_command))
    app.add_handler(CommandHandler(["stop", "cancel", "kill"], stop_menu.stop_command_handler))
    app.add_handler(CommandHandler("stopbot", bot_runner.stop_bot_command))
    app.add_handler(CommandHandler(["botlogs", "logs"], bot_runner.bot_logs_command))
    app.add_handler(CommandHandler(["usage", "credits", "tokens"], engines.usage_menu_handler))
    app.add_handler(CommandHandler(["memory", "rules"], memory_menu.handle_view_rules))
    app.add_handler(CommandHandler(["self_improve", "improve"], memory_menu.handle_memory_dashboard))
    app.add_handler(CommandHandler(["evolve", "benchmark"], memory_menu.handle_run_evolution))

    # Callback Query Handlers
    app.add_handler(CallbackQueryHandler(start.dashboard_callback, pattern="^menu_dashboard$"))
    app.add_handler(CallbackQueryHandler(start.help_handler, pattern="^vibe_help$"))
    app.add_handler(CallbackQueryHandler(vibe.vibe_stop_active_callback, pattern="^vibe_stop_active$"))
    app.add_handler(CallbackQueryHandler(stop_menu.stop_command_handler, pattern="^menu_stop_center$"))
    app.add_handler(CallbackQueryHandler(stop_menu.stop_service_callback, pattern="^stop_svc:"))

    app.add_handler(CallbackQueryHandler(tunnel_menu.tunnels_menu_handler, pattern="^menu_tunnels$"))
    app.add_handler(CallbackQueryHandler(tunnel_menu.tunnel_start_callback, pattern="^tunnel_start:"))
    app.add_handler(CallbackQueryHandler(tunnel_menu.tunnel_stop_callback, pattern="^tunnel_stop:"))
    app.add_handler(CallbackQueryHandler(tunnel_menu.tunnel_serve_project_callback, pattern="^tunnel_serve_project$"))
    app.add_handler(CallbackQueryHandler(tunnel_menu.tunnel_custom_prompt_callback, pattern="^tunnel_custom_prompt$"))

    # Continuous Bot Supervisor Callbacks
    app.add_handler(CallbackQueryHandler(bot_runner.bots_menu_handler, pattern="^menu_bots$"))
    app.add_handler(CallbackQueryHandler(bot_runner.bot_run_callback, pattern="^bot_run:"))
    app.add_handler(CallbackQueryHandler(bot_runner.bot_stop_callback, pattern="^bot_stop:"))
    app.add_handler(CallbackQueryHandler(bot_runner.bot_restart_callback, pattern="^bot_restart:"))
    app.add_handler(CallbackQueryHandler(bot_runner.bot_logs_callback, pattern="^bot_logs:"))
    
    # Engine & Credit Usage Callbacks
    app.add_handler(CallbackQueryHandler(engines.engines_menu_handler, pattern="^menu_engines$"))
    app.add_handler(CallbackQueryHandler(engines.set_engine_callback, pattern="^set_engine:"))
    app.add_handler(CallbackQueryHandler(engines.usage_menu_handler, pattern="^menu_usage$"))

    # Self-Improvement & Dynamic Memory Callbacks
    app.add_handler(CallbackQueryHandler(memory_menu.handle_memory_dashboard, pattern="^menu_memory$"))
    app.add_handler(CallbackQueryHandler(memory_menu.handle_view_rules, pattern="^memory_view_rules$"))
    app.add_handler(CallbackQueryHandler(memory_menu.handle_run_evolution, pattern="^memory_run_evolve$"))
    app.add_handler(CallbackQueryHandler(memory_menu.handle_optimize_memory, pattern="^memory_optimize$"))
    app.add_handler(CallbackQueryHandler(memory_menu.handle_add_rule_prompt, pattern="^memory_add_rule$"))

    # Project Callbacks
    app.add_handler(CallbackQueryHandler(projects.projects_menu_handler, pattern="^menu_projects$"))
    app.add_handler(CallbackQueryHandler(projects.select_project_callback, pattern="^select_proj:"))
    app.add_handler(CallbackQueryHandler(projects.new_project_menu, pattern="^menu_new_project$"))
    app.add_handler(CallbackQueryHandler(projects.template_chosen_callback, pattern="^new_tmpl:"))
    app.add_handler(CallbackQueryHandler(projects.clone_repo_prompt, pattern="^menu_clone_repo$"))

    # Git Callbacks
    app.add_handler(CallbackQueryHandler(git_menu.git_menu_handler, pattern="^menu_git$"))
    app.add_handler(CallbackQueryHandler(git_menu.view_diff_handler, pattern="^git_view_diff$"))
    app.add_handler(CallbackQueryHandler(git_menu.commit_handler, pattern="^git_commit_quick$"))
    app.add_handler(CallbackQueryHandler(git_menu.pull_handler, pattern="^git_pull$"))
    app.add_handler(CallbackQueryHandler(git_menu.push_handler, pattern="^git_push$"))
    app.add_handler(CallbackQueryHandler(git_menu.publish_handler, pattern="^git_publish$"))
    app.add_handler(CallbackQueryHandler(git_menu.revert_confirm_handler, pattern="^git_revert_confirm$"))
    app.add_handler(CallbackQueryHandler(git_menu.do_revert_handler, pattern="^git_do_revert$"))

    # Shell & Test Callbacks
    app.add_handler(CallbackQueryHandler(shell_cmd.shell_menu_prompt, pattern="^menu_shell$"))
    app.add_handler(CallbackQueryHandler(shell_cmd.run_tests_handler, pattern="^action_run_tests$"))

    # Backup Callbacks
    app.add_handler(CallbackQueryHandler(backup.backup_menu_handler, pattern="^menu_backup$"))
    app.add_handler(CallbackQueryHandler(backup.send_backup_document_callback, pattern="^backup_send_doc$"))
    app.add_handler(CallbackQueryHandler(backup.export_cloud_link_callback, pattern="^backup_cloud_link$"))
    app.add_handler(CallbackQueryHandler(backup.sync_github_callback, pattern="^backup_sync_git$"))

    # Auth & Credential Callbacks
    app.add_handler(CallbackQueryHandler(auth.auth_menu_handler, pattern="^menu_auth$"))
    app.add_handler(CallbackQueryHandler(auth.auth_copilot_device_callback, pattern="^auth_copilot_device$"))
    app.add_handler(CallbackQueryHandler(auth.auth_copilot_token_prompt_callback, pattern="^auth_copilot_token_prompt$"))
    app.add_handler(CallbackQueryHandler(auth.auth_gemini_prompt_callback, pattern="^auth_gemini_prompt$"))
    app.add_handler(CallbackQueryHandler(auth.auth_openrouter_prompt_callback, pattern="^auth_openrouter_prompt$"))

    # Session Reset Callback
    app.add_handler(CallbackQueryHandler(reset_session_callback, pattern="^session_reset$"))

    # Document upload handler (e.g. antigravity-oauth-token files or project files)
    app.add_handler(MessageHandler(filters.Document.ALL, vibe.vibe_document_handler))

    # Natural language vibe prompt handler (all non-command text messages)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, vibe.vibe_message_handler))

    return app

def main():
    token = TELEGRAM_BOT_TOKEN
    if not token:
        print("[ERROR] No Telegram Bot Token found. Please configure VIBE_BOT_TOKEN or BOT_TOKEN in .env or run ./set_vibe_token.sh <token>")
        sys.exit(1)

    print("=" * 60)
    print("🚀 VIBECODER • AUTONOMOUS STUDIO TELEGRAM BOT STARTING")
    print(f"Owner ID: {OWNER_ID or '[Any / Unrestricted]'}")
    print("=" * 60)

    consecutive_failures = 0
    while True:
        try:
            app = build_application(token)
            consecutive_failures = 0
            app.run_polling(drop_pending_updates=True)
            break
        except KeyboardInterrupt:
            logger.info("Bot manually terminated by user.")
            break
        except Exception as e:
            consecutive_failures += 1
            wait_sec = min(2 ** consecutive_failures, 30)
            logger.error(f"Telegram polling crashed with: {e}. Auto-recovering in {wait_sec}s...", exc_info=True)
            time.sleep(wait_sec)

if __name__ == "__main__":
    main()
