"""
Точка входу Telegram-бота для анонімного збору літературних творів.
Запуск: python main.py
"""

import asyncio
import logging
import sys
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiohttp import web, ClientSession

from config import settings
from db import close_db, init_db
from handlers import admin_router, user_router

# Налаштування логування
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


# ==========================================
# ФОНОВИЙ ВЕБСЕРВЕР ТА ПІНГЕР (ANTI-SLEEP)
# ==========================================

async def health_handler(request: web.Request) -> web.Response:
    """Простий ендпоінт, щоб сервер міг відповісти на запит."""
    return web.Response(text="Bot is awake and running!")

async def start_web_server() -> web.AppRunner:
    """Піднімає aiohttp сервер у фоновому режимі."""
    app = web.Application()
    app.router.add_get("/", health_handler)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Використовуємо порт з оточення (критично для Render/Heroku) або 8080
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    
    logger.info(f"Фоновий вебсервер запущено на порту {port}")
    return runner

async def ping_itself() -> None:
    """Нескінченний цикл, який раз на 60 секунд робить запит на свій же сервер."""
    port = int(os.getenv("PORT", 8080))
    url = f"http://localhost:{port}/"
    
    async with ClientSession() as session:
        while True:
            await asyncio.sleep(60)
            try:
                async with session.get(url) as response:
                    logger.info(f"Self-ping успішний, статус: {response.status}")
            except asyncio.CancelledError:
                # Дозволяє коректно зупинити задачу при вимкненні бота
                break
            except Exception as e:
                logger.error(f"Помилка self-ping: {e}")

# ==========================================
# ЖИТТЄВИЙ ЦИКЛ БОТА
# ==========================================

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

    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(admin_router)
    dp.include_router(user_router)

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # 1. Запускаємо фоновий вебсервер
    runner = await start_web_server()
    # 2. Запускаємо фонову задачу для пінгу (без очікування її завершення через await)
    pinger_task = asyncio.create_task(ping_itself())

    logger.info("Бот запущено. Очікування повідомлень...")
    
    try:
        # Запускаємо поллінг (він блокує виконання коду далі, поки бот працює)
        await dp.start_polling(bot)
    finally:
        # Коли поллінг зупиняється (наприклад, через Ctrl+C), зупиняємо сервер і пінгер
        pinger_task.cancel()
        await runner.cleanup()
        logger.info("Фоновий сервер та пінгер зупинено.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот зупинено користувачем.")