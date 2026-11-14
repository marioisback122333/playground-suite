import io
import logging
from typing import Optional
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from app.config import TELEGRAM_BOT_TOKEN, PUBLIC_BASE_URL
from app.cloner.models import SnapshotMetadata
from app.cloner.engine import WebsiteCloner, export_single_file_html
from app.storage.manager import storage
from app.host.controller import host_controller
from app.bot.keyboards import (
    get_main_reply_keyboard,
    get_clone_options_keyboard,
    get_projects_list_keyboard,
    get_project_detail_keyboard,
    get_delete_confirm_keyboard,
)

logger = logging.getLogger(__name__)


def parse_clone_callback(data: str, pending_url: str = "") -> tuple[int, str]:
    """Extract a clone depth and URL without splitting URL colons."""
    _, raw_depth, callback_url = data.partition(":")
    raw_depth, separator, callback_url = callback_url.partition(":")
    depth = int(raw_depth) if raw_depth.isdigit() else 1
    return depth, callback_url if separator and callback_url else pending_url


def format_project_card(meta: SnapshotMetadata) -> str:
    """Formats markdown text for a snapshot project detail view."""
    hosting_status = (
        f"🟢 **ONLINE / HOSTED**\n🔗 [Browse Live]({meta.hosted_url})"
        if meta.is_hosted and meta.hosted_url
        else "🔴 **OFFLINE** (Click 'Host This Site' below to activate)"
    )

    counts_str = ", ".join(
        f"{v} {k}" for k, v in (meta.asset_counts or {}).items() if v > 0
    ) or "None recorded"

    return (
        f"🏛️ **Wayback Snapshot: {meta.canonical_domain or meta.title}**\n\n"
        f"🔗 **Original URL:** `{meta.original_url}`\n"
        f"📅 **Archived At:** `{meta.human_date()}`\n"
        f"💾 **Archive Size:** `{meta.human_size()}`\n"
        f"📄 **Pages Crawled:** `{meta.pages_crawled}`\n"
        f"📦 **Total Assets:** `{meta.total_assets}`\n"
        f"🎨 **Breakdown:** {counts_str}\n\n"
        f"🌐 **Hosting Status:**\n{hosting_status}\n\n"
        f"👇 *Choose an action below for this project:*"
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles /start command."""
    user_name = update.effective_user.first_name if update.effective_user else "Explorer"
    text = (
        f"👋 **Welcome, {user_name}, to Wayback Website Cloner!**\n\n"
        f"I can clone any website completely like the **Wayback Machine** "
        f"with all its HTML, CSS, JavaScript, fonts, and images preserved.\n\n"
        f"✨ **What you can do:**\n"
        f"• Send me any URL to clone and archive it forever.\n"
        f"• **Host it directly from Telegram** by selecting your project!\n"
        f"• Download the snapshot as a full offline **ZIP** or **Single-File HTML**.\n\n"
        f"Send me a website URL (e.g. `https://example.com`) to begin!"
    )
    if update.message:
        await update.message.reply_text(
            text, parse_mode="Markdown", reply_markup=get_main_reply_keyboard()
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📖 **Wayback Cloner Guide:**\n\n"
        "1. **Clone a site**: Send any link (e.g., `https://news.ycombinator.com`).\n"
        "2. **Select Depth**: Choose Single Page or Full Site depth.\n"
        "3. **Host Your Project**: Open 'My Cloned Projects', choose a project, "
        "and click **'🚀 Host This Site'** to launch its live preview server!\n"
        "4. **Offline Export**: Download full ZIPs or self-contained HTML directly in Telegram."
    )
    if update.message:
        await update.message.reply_text(text, parse_mode="Markdown")


async def list_projects_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays all cloned projects."""
    projects = storage.list_projects()
    text = (
        f"📁 **Your Archived Projects ({len(projects)} total):**\n"
        f"Select a project below to manage, download, or **host it live**!"
    )
    kb = get_projects_list_keyboard(projects)

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, parse_mode="Markdown", reply_markup=kb
        )
    elif update.message:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


async def show_project_detail(
    query, project_id: str, notice: Optional[str] = None
):
    """Renders the detailed view of a selected project with its hosting button."""
    meta = storage.get_project(project_id)
    if not meta:
        await query.answer("Project not found!", show_alert=True)
        return

    text = format_project_card(meta)
    if notice:
        text = f"{notice}\n\n" + text

    try:
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=get_project_detail_keyboard(meta),
            disable_web_page_preview=False,
        )
    except Exception as e:
        if "Message is not modified" not in str(e):
            logger.warning(f"Error editing project detail: {e}")


async def handle_url_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Detects URLs or navigation buttons from message text."""
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()

    # Handle quick keyboard buttons
    if text in ("📁 My Cloned Projects", "/projects", "/list"):
        await list_projects_handler(update, context)
        return
    if text in ("🌐 Clone New Site", "/clone"):
        await update.message.reply_text(
            "🌐 Send me the URL you want to clone (e.g. `https://example.com`):",
            parse_mode="Markdown",
        )
        return
    if text == "📊 Archive Status":
        projects = storage.list_projects()
        total_size = sum(p.total_size_bytes for p in projects)
        hosted_count = sum(1 for p in projects if p.is_hosted)
        size_mb = total_size / (1024 * 1024)
        status_text = (
            f"📊 **Archive Overview:**\n"
            f"• Total Snapshots: `{len(projects)}`\n"
            f"• Currently Hosted: `{hosted_count}`\n"
            f"• Total Disk Usage: `{size_mb:.2f} MB`\n"
            f"• Public Web Base: `{PUBLIC_BASE_URL}`"
        )
        await update.message.reply_text(status_text, parse_mode="Markdown")
        return
    if text == "ℹ️ Help":
        await help_command(update, context)
        return

    # Check if text looks like a URL
    if text.startswith(("http://", "https://")) or ("." in text and " " not in text):
        url = text
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        context.user_data["pending_url"] = url
        await update.message.reply_text(
            f"🔍 Preparing to clone:\n`{url}`\n\nChoose archive depth:",
            parse_mode="Markdown",
            reply_markup=get_clone_options_keyboard(url),
        )
    else:
        await update.message.reply_text(
            "Please send a valid website URL (e.g. `https://example.com`) or select an option:",
            reply_markup=get_main_reply_keyboard(),
        )


async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Processes interactive inline button actions."""
    query = update.callback_query
    if not query or not query.data:
        return

    data = query.data

    # 1. Back to projects list
    if data == "list_projects":
        await list_projects_handler(update, context)
        return

    # 2. Prompt for clone
    if data == "prompt_clone":
        await query.answer()
        await query.message.reply_text(
            "Send me the URL you'd like to clone (e.g. `https://example.com`):"
        )
        return

    if data == "cancel_clone":
        await query.answer("Cancelled")
        await query.delete_message()
        return

    # 3. Select a project: "select_project:{project_id}"
    if data.startswith("select_project:"):
        await query.answer()
        project_id = data.split(":", 1)[1]
        await show_project_detail(query, project_id)
        return

    # 4. Do clone: "do_clone:{depth}" or "do_clone:{depth}:{url}"
    if data.startswith("do_clone:"):
        depth, url = parse_clone_callback(
            data, context.user_data.get("pending_url", "")
        )
        if not url:
            await query.answer("No URL specified for clone.", show_alert=True)
            return

        await query.answer("Cloning started...")

        status_msg = await query.message.reply_text(
            f"⏳ **Archiving {url}...**\nStarting crawler...",
            parse_mode="Markdown",
        )

        async def on_progress(msg: str):
            try:
                await status_msg.edit_text(msg)
            except Exception:
                pass

        try:
            cloner = WebsiteCloner(
                target_url=url,
                depth=depth,
                progress_cb=on_progress,
            )
            meta = await cloner.clone()

            # Upon finishing, display the project detail with HOST button
            try:
                await status_msg.delete()
            except Exception:
                pass

            await query.message.reply_text(
                format_project_card(meta),
                parse_mode="Markdown",
                reply_markup=get_project_detail_keyboard(meta),
            )
        except Exception as e:
            logger.error(f"Cloning failed for {url}: {e}", exc_info=True)
            try:
                await query.message.reply_text(f"❌ Cloning failed: {e}")
            except Exception:
                pass
        return

    # 5. Project specific actions: "action:{action_name}:{project_id}" or "act:{action_name}:{project_id}"
    if data.startswith(("action:", "act:")):
        parts = data.split(":", 2)
        raw_action = parts[1]
        project_id = parts[2] if len(parts) > 2 else ""

        # Map shorthand actions
        action_map = {
            "h": "host",
            "u": "unhost",
            "zip": "download_zip",
            "html": "download_html",
            "info": "manifest",
            "del_ask": "delete_confirm",
            "del": "delete",
            "link": "view_link",
        }
        action = action_map.get(raw_action, raw_action)

        # A. HOST THIS SITE
        if action == "host":
            await query.answer("Starting host server...")
            success, live_url = await host_controller.start_hosting(project_id)
            if success:
                notice = (
                    f"🎉 **Website is now HOSTED!**\n\n"
                    f"🔗 [Open Live Site]({live_url})\n"
                    f"`{live_url}`"
                )
            else:
                notice = f"❌ Hosting error: {live_url}"
            await show_project_detail(query, project_id, notice=notice)
            return

        # B. UNHOST SITE
        if action == "unhost":
            await query.answer("Stopping host server...")
            await host_controller.stop_hosting(project_id)
            notice = "🛑 Hosting stopped. This snapshot is now offline."
            await show_project_detail(query, project_id, notice=notice)
            return

        # C. VIEW ARCHIVE LINK
        if action == "view_link":
            await query.answer()
            link = host_controller.get_archive_url(project_id)
            raw_link = host_controller.get_archive_url(project_id, raw=True)
            text = (
                f"🌐 **Archive Links:**\n\n"
                f"🏛️ **Wayback Mode:**\n{link}\n\n"
                f"✨ **Pristine Raw Mode:**\n{raw_link}\n\n"
                f"*(Ensure hosting is activated to access via web)*"
            )
            await query.message.reply_text(text, disable_web_page_preview=False)
            return

        # D. DOWNLOAD ZIP
        if action == "download_zip":
            await query.answer("Preparing ZIP file...")
            zip_path = storage.create_zip_archive(project_id)
            if zip_path and zip_path.exists():
                meta = storage.get_project(project_id)
                caption = f"📦 Cloned archive: {meta.canonical_domain if meta else project_id}"
                with open(zip_path, "rb") as doc:
                    await query.message.reply_document(
                        document=doc,
                        filename=f"{project_id}.zip",
                        caption=caption,
                    )
            else:
                await query.answer("Failed to create ZIP archive", show_alert=True)
            return

        # E. DOWNLOAD SINGLE HTML
        if action == "download_html":
            await query.answer("Packaging single-file HTML...")
            single_html = export_single_file_html(project_id)
            if single_html:
                meta = storage.get_project(project_id)
                f_name = f"{meta.canonical_domain or project_id}_wayback.html"
                bio = io.BytesIO(single_html.encode("utf-8"))
                bio.name = f_name
                await query.message.reply_document(
                    document=bio,
                    filename=f_name,
                    caption="📄 Single-file self-contained HTML (all styles/images inlined)",
                )
            else:
                await query.answer("Failed to generate single-file HTML", show_alert=True)
            return

        # F. MANIFEST INFO
        if action == "manifest":
            await query.answer()
            meta = storage.get_project(project_id)
            if not meta:
                return
            breakdown = "\n".join(
                f"• {k.upper()}: {v} files" for k, v in (meta.asset_counts or {}).items()
            )
            manifest_text = (
                f"📊 **Asset Manifest for {meta.canonical_domain}:**\n\n"
                f"{breakdown}\n\n"
                f"Total Size: `{meta.human_size()}`\n"
                f"Wayback Timestamp: `{meta.timestamp_wayback}`"
            )
            await query.message.reply_text(manifest_text, parse_mode="Markdown")
            return

        # G. DELETE CONFIRMATION
        if action == "delete_confirm":
            await query.answer()
            await query.edit_message_text(
                f"⚠️ Are you sure you want to delete this project archive?\n`{project_id}`",
                reply_markup=get_delete_confirm_keyboard(project_id),
            )
            return

        # H. DELETE EXECUTION
        if action == "delete":
            await query.answer("Deleting project...")
            storage.delete_project(project_id)
            await query.message.reply_text(f"🗑️ Project `{project_id}` has been deleted.")
            await list_projects_handler(update, context)
            return


async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log errors caused by updates."""
    logger.error("Exception in Telegram Bot handler:", exc_info=context.error)


def create_bot_app() -> Optional[Application]:
    """Build and configure the Telegram Bot Application."""
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "your_bot_token_here":
        logger.warning(
            "TELEGRAM_BOT_TOKEN is not configured in .env. Telegram Bot will not start."
        )
        return None

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("projects", list_projects_handler))
    app.add_handler(CommandHandler("list", list_projects_handler))

    # Callback queries for buttons
    app.add_handler(CallbackQueryHandler(handle_callback_query))

    # General text messages (URLs or menu buttons)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_url_message))

    # Global error handler
    app.add_error_handler(global_error_handler)

    return app
