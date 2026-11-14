"""Run the Telegram interface independently of the archival web server."""
from app.bot.bot import create_bot_app

if __name__ == "__main__":
    application = create_bot_app()
    if application is None:
        raise SystemExit("Configure TELEGRAM_BOT_TOKEN before starting archiver-bot")
    application.run_polling()
