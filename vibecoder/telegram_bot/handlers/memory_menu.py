"""
Self-Improvement & Dynamic Memory Handler for Telegram Bot.
Allows inspecting learned rules, triggering autonomous self-evolution benchmarks,
adding custom guidelines, and optimizing memory storage.
"""

from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode, ChatAction

from vibecoder.core.project_manager import project_manager
from vibecoder.core.self_improvement.memory import experience_memory
from vibecoder.core.self_improvement.evolver import self_evolver
from vibecoder.telegram_bot.ui.formatters import (
    escape,
    format_self_improvement_dashboard,
    format_rules_view,
    format_evolution_report
)
from vibecoder.telegram_bot.ui.keyboards import (
    self_improvement_keyboard,
    rules_list_keyboard,
    main_menu_keyboard
)
from vibecoder.telegram_bot.handlers.start import is_authorized

async def handle_memory_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays the Self-Improvement Center dashboard."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    proj = project_manager.get_active_project()
    stats = experience_memory.get_stats()
    text = format_self_improvement_dashboard(stats, proj.get("name", "Unknown"))

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text,
            reply_markup=self_improvement_keyboard(),
            parse_mode=ParseMode.HTML
        )
    elif update.message:
        await update.message.reply_text(
            text,
            reply_markup=self_improvement_keyboard(),
            parse_mode=ParseMode.HTML
        )

async def handle_view_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays stored learned guidelines & memory rules."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    lessons = experience_memory.list_all_lessons()
    text = format_rules_view(lessons)

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text,
            reply_markup=rules_list_keyboard(),
            parse_mode=ParseMode.HTML
        )
    elif update.message:
        await update.message.reply_text(
            text,
            reply_markup=rules_list_keyboard(),
            parse_mode=ParseMode.HTML
        )

async def handle_run_evolution(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Runs the synthetic self-evolution benchmark suite."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    status_msg = None
    if update.callback_query:
        await update.callback_query.answer()
        status_msg = await update.callback_query.edit_message_text(
            "🧬 <b>Initializing Autonomous Self-Evolution Suite...</b>\n"
            "<i>Benchmarking surgical patching, AST validation, and compaction...</i>",
            parse_mode=ParseMode.HTML
        )
    elif update.message:
        status_msg = await update.message.reply_text(
            "🧬 <b>Initializing Autonomous Self-Evolution Suite...</b>\n"
            "<i>Benchmarking surgical patching, AST validation, and compaction...</i>",
            parse_mode=ParseMode.HTML
        )

    async def on_progress(stage: str, details: str):
        if status_msg:
            try:
                await update.effective_chat.send_action(ChatAction.TYPING)
                await status_msg.edit_text(
                    f"🧬 <b>Self-Evolution Benchmark in Progress</b>\n"
                    f"─────────────────────────────\n"
                    f"🎯 <b>Stage:</b> {escape(stage)}\n"
                    f"💻 <i>{escape(details)}</i>",
                    parse_mode=ParseMode.HTML
                )
            except Exception:
                pass

    report = await self_evolver.run_evolution_benchmark(on_progress=on_progress)
    report_text = format_evolution_report(report)

    if status_msg:
        await status_msg.edit_text(
            report_text,
            reply_markup=rules_list_keyboard(),
            parse_mode=ParseMode.HTML
        )

async def handle_optimize_memory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Prunes low-confidence rules and compacts memory storage."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    res = experience_memory.optimize_memory()
    msg = (
        "🧹 <b>Experience Memory Optimized!</b>\n"
        "─────────────────────────────\n"
        f"• Initial Rule Count: <code>{res['initial_count']}</code>\n"
        f"• Pruned Low-Confidence Rules: <code>{res['pruned_count']}</code>\n"
        f"• Active Guidelines: <code>{res['active_count']}</code>\n\n"
        "✨ Memory is compacted and prioritized for maximum reasoning efficiency."
    )

    if update.callback_query:
        await update.callback_query.answer("Memory optimized!")
        await update.callback_query.edit_message_text(
            msg,
            reply_markup=self_improvement_keyboard(),
            parse_mode=ParseMode.HTML
        )
    elif update.message:
        await update.message.reply_text(
            msg,
            reply_markup=self_improvement_keyboard(),
            parse_mode=ParseMode.HTML
        )

async def handle_add_rule_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Prompts the user to enter a new learned rule."""
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        return

    context.user_data["pending_action"] = "add_memory_rule"
    prompt_text = (
        "➕ <b>Add Custom Learned Guideline</b>\n"
        "─────────────────────────────\n"
        "Send the rule or guideline you want VibeCoder to remember for future tasks.\n\n"
        "<i>Example: 'When configuring pytest, always use tmp_path fixture for file I/O tests.'</i>"
    )

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(prompt_text, parse_mode=ParseMode.HTML)
    elif update.message:
        await update.message.reply_text(prompt_text, parse_mode=ParseMode.HTML)
