"""
Модуль конфігурації бота.
Зчитує змінні оточення з файлу .env та надає їх у зручному вигляді.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Завантажуємо змінні з .env у корені проєкту
load_dotenv(Path(__file__).parent / ".env")


def _parse_admin_ids(raw_value: str) -> list[int]:
    """
    Перетворює рядок з ID адмінів у список цілих чисел.
    Підтримує формати: '123,456' або '[123, 456]'.
    """
    cleaned = raw_value.strip().strip("[]")
    if not cleaned:
        return []
    return [int(item.strip()) for item in cleaned.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    """Незмінний набір налаштувань бота."""

    bot_token: str
    admin_chat_id: int
    mongo_uri: str
    super_admin_ids: list[int]


def load_settings() -> Settings:
    """Зчитує та валідує всі обов'язкові змінні оточення."""

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not bot_token or bot_token == "токен_бота":
        raise ValueError(
            "Вкажіть реальний TELEGRAM_BOT_TOKEN у файлі .env"
        )

    admin_chat_id_raw = os.getenv("ADMIN_CHAT_ID", "").strip()
    if not admin_chat_id_raw:
        raise ValueError("Вкажіть ADMIN_CHAT_ID у файлі .env")
    admin_chat_id = int(admin_chat_id_raw)

    mongo_uri = os.getenv("MONGO_URI", "").strip()
    if not mongo_uri:
        raise ValueError("Вкажіть MONGO_URI у файлі .env")

    super_admin_ids = _parse_admin_ids(
        os.getenv("SUPER_ADMIN_IDS", "")
    )
    if not super_admin_ids:
        raise ValueError(
            "Вкажіть хоча б один ID у SUPER_ADMIN_IDS у файлі .env"
        )

    return Settings(
        bot_token=bot_token,
        admin_chat_id=admin_chat_id,
        mongo_uri=mongo_uri,
        super_admin_ids=super_admin_ids,
    )


# Глобальний екземпляр налаштувань — імпортується в інших модулях
settings = load_settings()
