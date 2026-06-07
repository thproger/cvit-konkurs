"""
Обробники для адміністраторів конкурсу (супер-адмінів).
Команда /export_keys доступна лише користувачам зі списку SUPER_ADMIN_IDS.
Журі не мають доступу до цих функцій.
"""

import io
from datetime import timezone

import pandas as pd
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from config import settings
from db import get_all_submissions

router = Router(name="admin")


def _is_super_admin(user_id: int) -> bool:
    """Перевіряє, чи належить користувач до списку головних адмінів."""
    return user_id in settings.super_admin_ids


def _format_submitted_at(value) -> str:
    """Форматує дату подачі для зручного відображення в Excel/CSV."""
    if value is None:
        return ""

    # MongoDB зберігає datetime у UTC — конвертуємо для читабельного виводу
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    local_time = value.astimezone()
    return local_time.strftime("%d.%m.%Y %H:%M:%S")


async def _build_export_file() -> tuple[bytes, str]:
    """
    Формує Excel-файл з усіма записами submissions.

    Колонки: Псевдонім | Telegram ID | Юзернейм | Дата
    Повертає байти файлу та ім'я файлу для надсилання.
    """
    submissions = await get_all_submissions()

    rows = [
        {
            "Псевдонім": item.get("pseudonym", ""),
            "Telegram ID": item.get("user_id", ""),
            "Юзернейм": item.get("username") or "—",
            "Дата": _format_submitted_at(item.get("submitted_at")),
        }
        for item in submissions
    ]

    df = pd.DataFrame(rows, columns=["Псевдонім", "Telegram ID", "Юзернейм", "Дата"])

    buffer = io.BytesIO()
    # openpyxl — движок для запису .xlsx
    df.to_excel(buffer, index=False, engine="openpyxl")
    buffer.seek(0)

    return buffer.read(), "submissions_keys.xlsx"


@router.message(Command("export_keys"))
async def cmd_export_keys(message: Message) -> None:
    """
    Експортує ключі відповідності (псевдонім ↔ Telegram ID) для супер-адмінів.

    Для звичайних користувачів та журі команда ігнорується без відповіді,
    щоб не розкривати її існування.
    """
    user_id = message.from_user.id

    # Доступ лише для головних адмінів з SUPER_ADMIN_IDS
    if not _is_super_admin(user_id):
        return

    submissions = await get_all_submissions()

    if not submissions:
        await message.answer("База даних порожня — ще немає жодної подачі.")
        return

    file_bytes, file_name = await _build_export_file()

    await message.answer_document(
        document=BufferedInputFile(file_bytes, filename=file_name),
        caption=(
            "Файл з ключами відповідності (псевдонім ↔ Telegram ID).\n"
            "Зберігай його в безпечному місці — журі не повинні мати до нього доступ."
        ),
    )
