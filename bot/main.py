import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession

from bot.config import load_config
from bot.db import init_db
from bot.handlers import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

async def main():
    logger.info("Loading config...")
    cfg = load_config()
    logger.info("Initializing DB: %s", cfg.db_path)
    init_db(cfg.db_path)

    logger.info("Creating session (proxy=%s)", cfg.proxy_url)
    session = AiohttpSession(proxy=cfg.proxy_url) if cfg.proxy_url else None
    bot = Bot(token=cfg.bot_token, session=session)
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Starting polling for @%s", cfg.bot_username)
    await dp.start_polling(bot, db_path=cfg.db_path, bot_username=cfg.bot_username)

if __name__ == "__main__":
    asyncio.run(main())

