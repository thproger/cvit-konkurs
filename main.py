"""
Точка входу Telegram-бота для анонімного збору літературних творів.
Запуск: python main.py
"""

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import settings
from db import close_db, init_db
from handlers import admin_router, user_router

# Налаштування логування для відстеження роботи бота
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def on_startup() -> None:
    """Виконується при старті бота — підключає MongoDB."""
    await init_db()
    logger.info("Підключення до MongoDB успішне.")


async def on_shutdown() -> None:
    """Виконується при зупинці бота — закриває з'єднання з БД."""
    await close_db()
    logger.info("З'єднання з MongoDB закрито.")


async def main() -> None:
    """Головна асинхронна функція — ініціалізує та запускає бота."""
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # MemoryStorage зберігає стани FSM у пам'яті (достатньо для одного інстансу бота)
    dp = Dispatcher(storage=MemoryStorage())

    # Підключаємо роутери: спочатку адмінські, потім користувацькі
    dp.include_router(admin_router)
    dp.include_router(user_router)

    # Хуки життєвого циклу
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    logger.info("Бот запущено. Очікування повідомлень...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот зупинено користувачем.")
