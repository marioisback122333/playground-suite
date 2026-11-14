"""Guide owners through encrypted terminal migration without exporting secrets to chat."""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from vibecoder.telegram_bot.ui.keyboards import backup_menu_keyboard
from vibecoder.telegram_bot.handlers.start import is_authorized


async def backup_menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not is_authorized(update.effective_user.id):
        return
    text = (
        "📦 <b>Encrypted Codespace Migration</b>\n\n"
        "In the old Codespace terminal, stop services and create an encrypted backup:\n"
        "<code>./setup.sh stop</code>\n"
        "<code>./setup.sh backup /tmp/playground-migration.enc</code>\n\n"
        "Download the archive, upload it to the new Codespace, then run:\n"
        "<code>./setup.sh restore /tmp/playground-migration.enc --overwrite</code>\n"
        "<code>./setup.sh setup --non-interactive</code>\n"
        "<code>./setup.sh check</code>\n"
        "<code>./setup.sh start</code>\n\n"
        "Enter the passphrase in the terminal. Keep it separate from the archive. "
        "See SUITE.md for saved media and legacy service migration details."
    )
    kwargs = dict(reply_markup=backup_menu_keyboard(), parse_mode=ParseMode.HTML)
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, **kwargs)
    else:
        await update.message.reply_text(text, **kwargs)


# Old messages may still contain these callback IDs. They now open the safe flow.
send_backup_document_callback = backup_menu_handler
export_cloud_link_callback = backup_menu_handler
sync_github_callback = backup_menu_handler
