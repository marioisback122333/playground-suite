"""Application entrypoint for the web dashboard and optional Telegram bot."""

import asyncio
import logging

import uvicorn

from app.bot.bot import create_bot_app
from app.config import HOST, PORT
from app.web.server import app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def run() -> None:
    """Run FastAPI and Telegram polling in the same asyncio event loop."""
    bot = create_bot_app()
    web_server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT))

    if bot is None:
        await web_server.serve()
        return

    await bot.initialize()
    await bot.start()
    if bot.updater is None:
        raise RuntimeError("Telegram updater is unavailable")
    await bot.updater.start_polling()
    logger.info("Telegram bot polling started")
    try:
        await web_server.serve()
    finally:
        await bot.updater.stop()
        await bot.stop()
        await bot.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
