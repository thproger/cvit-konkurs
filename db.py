"""
Підключення до MongoDB та операції з колекцією submissions.
Використовує асинхронний драйвер motor.
"""

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from config import settings

# Глобальні змінні для клієнта та бази — ініціалізуються в init_db()
_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None

# Назва колекції, де зберігаються метадані поданих творів
SUBMISSIONS_COLLECTION = "submissions"


async def init_db() -> None:
    """Встановлює з'єднання з MongoDB при старті бота."""
    global _client, _db

    _client = AsyncIOMotorClient(settings.mongo_uri)

    # Назву БД беремо з URI (наприклад, mongodb://host/contest_bot); інакше — contest_bot
    parsed_uri = urlparse(settings.mongo_uri)
    db_name = parsed_uri.path.lstrip("/") or "contest_bot"
    _db = _client[db_name]

    # Перевіряємо доступність сервера
    await _client.admin.command("ping")


async def close_db() -> None:
    """Коректно закриває з'єднання з MongoDB при зупинці бота."""
    global _client, _db

    if _client is not None:
        _client.close()
    _client = None
    _db = None


def _get_db() -> AsyncIOMotorDatabase:
    """Повертає об'єкт бази даних або піднімає помилку, якщо БД не ініціалізована."""
    if _db is None:
        raise RuntimeError(
            "База даних не ініціалізована. Спочатку викличте init_db()."
        )
    return _db


async def save_submission(
    user_id: int,
    username: str | None,
    pseudonym: str,
) -> str:
    """
    Зберігає метадані поданого твору в колекцію submissions.

    Повертає рядковий ідентифікатор створеного документа MongoDB.
    """
    document = {
        "user_id": user_id,
        "username": username,
        "pseudonym": pseudonym,
        "submitted_at": datetime.now(timezone.utc),
    }

    result = await _get_db()[SUBMISSIONS_COLLECTION].insert_one(document)
    return str(result.inserted_id)


async def get_all_submissions() -> list[dict[str, Any]]:
    """
    Повертає всі записи з колекції submissions,
    відсортовані за датою подачі (від старіших до новіших).
    """
    cursor = _get_db()[SUBMISSIONS_COLLECTION].find().sort("submitted_at", 1)
    return await cursor.to_list(length=None)
