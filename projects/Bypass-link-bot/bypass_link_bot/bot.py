import os
import sys
from pathlib import Path

# Ensure project root is in sys.path regardless of execution directory
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import logging
import asyncio
from typing import List
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import Conflict
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from bypass_link_bot.config import settings
from bypass_link_bot.core import default_engine, extract_urls
from bypass_link_bot.shorteners import shorten_url

logger = logging.getLogger(__name__)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send welcome message upon /start."""
    welcome_text = (
        "⚡ <b>Welcome to Bypass Link Bot!</b>\n\n"
        "I bypass annoying ad-shorteners, paywalls, social unlockers, and multi-step redirects "
        "to bring you the direct destination link instantly!\n\n"
        "<b>How to use:</b>\n"
        "• Just send or forward me <b>any link</b> (or text with links)\n"
        "• Or use <code>/bypass &lt;url&gt;</code>\n"
        "• Or use <code>/shorten &lt;url&gt;</code> to shorten cleanly without ads\n\n"
        "Type /help to view supported sites."
    )
    if update.message:
        await update.message.reply_text(welcome_text, parse_mode=ParseMode.HTML)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send help and supported platforms info."""
    help_text = (
        "🛡️ <b>Supported Services & Features</b>\n\n"
        "<b>Ad Shorteners & Networks:</b>\n"
        "• Linkvertise (linkvertise.com, link-to.net, up-to-down.net, direct-link.net)\n"
        "• AdFly & Mirrors (adf.ly, q.gs, j.gs, u.bb, ay.gy)\n"
        "• Ouo.io & Ouo.press\n"
        "• Droplink & GPLinks\n"
        "• Shrinkme, Shareus, Exe.io, Cut-urls\n\n"
        "<b>Social & Task Unlockers:</b>\n"
        "• Sub2Unlock, Sub4Unlock, Boost.ink, Mboost, UnlockNow\n\n"
        "<b>File Hosters (Direct Link Extraction):</b>\n"
        "• Mediafire, Pixeldrain\n\n"
        "<b>Generic Shorteners:</b>\n"
        "• bit.ly, tinyurl, t.co, is.gd, cutt.ly, rb.gy, etc.\n"
        "• Parameter & Base64 wrappers (?url=, ?dest=, ?target=)\n\n"
        "<b>Commands:</b>\n"
        "/bypass &lt;url&gt; - Bypass a shortened/ad link\n"
        "/shorten &lt;url&gt; - Shorten a URL cleanly\n"
        "/ping - Check bot response latency"
    )
    if update.message:
        await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)


async def ping_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Health / latency check."""
    if update.message:
        await update.message.reply_text("🏓 Pong! Bot is active and ready.")


async def shorten_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shorten a link cleanly."""
    if not update.message:
        return

    text = update.message.text or ""
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        await update.message.reply_text("Usage: <code>/shorten &lt;url&gt;</code>", parse_mode=ParseMode.HTML)
        return

    url = parts[1].strip()
    status_msg = await update.message.reply_text("⏳ Shortening URL...")

    result = await shorten_url(url)
    if result.success:
        reply = (
            f"🔗 <b>Clean Shortened Link:</b>\n"
            f"<code>{result.short_url}</code>\n\n"
            f"<i>Original: {result.original_url}</i>"
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🌐 Open Link", url=result.short_url)]
        ])
        await status_msg.edit_text(reply, parse_mode=ParseMode.HTML, reply_markup=keyboard)
    else:
        await status_msg.edit_text(f"❌ Failed to shorten: {result.error}")


async def bypass_single_url(url: str):
    """Helper to bypass one URL."""
    return await default_engine.bypass(url=url)


async def handle_text_messages(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Automatically detect and bypass URLs in text messages."""
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()
    
    # Check if explicit /bypass command was typed
    if text.startswith("/bypass"):
        text = text[len("/bypass"):].strip()

    urls = extract_urls(text)
    if not urls:
        return

    status_msg = await update.message.reply_text(
        f"⚡ <i>Bypassing {len(urls)} link{'s' if len(urls) > 1 else ''}...</i>",
        parse_mode=ParseMode.HTML
    )

    results = await asyncio.gather(*(bypass_single_url(u) for u in urls), return_exceptions=True)

    for i, res in enumerate(results):
        orig_url = urls[i]
        if isinstance(res, Exception):
            await update.message.reply_text(f"❌ Error bypassing {orig_url}: {str(res)}")
            continue

        if not res.success or res.destination_url.rstrip("/") == orig_url.rstrip("/") or res.total_hops == 0:
            error_reason = res.error or "No destination could be resolved. The site may require manual verification / captcha."
            reply = (
                f"❌ <b>Bypass Failed</b>\n\n"
                f"<b>Original URL:</b>\n<code>{orig_url}</code>\n\n"
                f"⚠️ <i>{error_reason}</i>"
            )
            await update.message.reply_text(reply, parse_mode=ParseMode.HTML)
            continue

        hops_text = f"\n🔄 <i>Hops ({res.total_hops}):</i> " + " ➔ ".join(
            [f"[{h.handler}]" for h in res.hops]
        )

        reply = (
            f"🔓 <b>Bypass Successful!</b>\n\n"
            f"🎯 <b>Destination:</b>\n<code>{res.destination_url}</code>\n"
            f"{hops_text}\n"
            f"⏱️ <i>Time: {res.total_duration_ms} ms</i>"
        )

        buttons = []
        if res.destination_url.startswith("http://") or res.destination_url.startswith("https://"):
            buttons.append([InlineKeyboardButton("🌐 Open Destination", url=res.destination_url)])

        keyboard = InlineKeyboardMarkup(buttons) if buttons else None
        await update.message.reply_text(reply, parse_mode=ParseMode.HTML, reply_markup=keyboard)

    try:
        await status_msg.delete()
    except Exception:
        pass


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log the error and handle specific telegram errors cleanly."""
    if isinstance(context.error, Conflict):
        logger.error(
            "Conflict error: Another instance of this Telegram bot is already running with the same token. "
            "Terminating polling to prevent conflict."
        )
        if context.application and context.application.running:
            context.application.stop_running()
        return

    logger.error("Exception while handling an update:", exc_info=context.error)


def build_application(token: str):
    """Build and configure telegram Application instance."""
    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("ping", ping_command))
    app.add_handler(CommandHandler("bypass", handle_text_messages))
    app.add_handler(CommandHandler("shorten", shorten_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_messages))
    app.add_error_handler(error_handler)

    return app


def run_bot():
    """Run the telegram bot."""
    token = settings.telegram_bot_token
    if not token:
        print("Error: TELEGRAM_BOT_TOKEN environment variable is not set!")
        return

    print("Starting Bypass Link Bot on Telegram...")
    application = build_application(token)
    application.run_polling()


if __name__ == "__main__":
    run_bot()
