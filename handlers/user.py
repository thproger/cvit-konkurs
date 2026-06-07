"""
Обробники для звичайних користувачів (авторів конкурсу).
Реалізує вітальне повідомлення, FSM-подачу твору та анонімну пересилку організаторам.
"""

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from config import settings
from db import save_submission
from states import SubmissionStates

router = Router(name="user")

# Дозволені розширення файлів для подачі твору
ALLOWED_EXTENSIONS = {".docx", ".pdf", ".txt"}

# Текст вітального повідомлення з правилами конкурсу
WELCOME_TEXT = (
    "Привіт! Це бот для анонімного збору творів на конкурс.\n"
    "Ознайомся з важливими правилами перед подачею:\n"
    "1. Патріотичний ценз: Повна заборона на поширення російської мови, "
    "російської культури, ворожих наративів тощо.\n"
    "2. Етичний ценз: Повна заборона на поширення ідей ворожнечі "
    "(мова ненависті до своїх, токсичність).\n"
    "3. Мовний ценз: Мова творів — виключно українська. "
    "Якщо використовуються окремі іноземні слова для художнього забарвлення — "
    "знизу обов'язково має бути доданий переклад."
)

# Підпис для кнопки згоди з правилами
AGREE_BUTTON_TEXT = "Погодитися та додати твір"
AGREE_CALLBACK_DATA = "agree_and_submit"


def _build_welcome_keyboard() -> InlineKeyboardMarkup:
    """Створює інлайн-клавіатуру з кнопкою початку подачі твору."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=AGREE_BUTTON_TEXT,
                    callback_data=AGREE_CALLBACK_DATA,
                )
            ]
        ]
    )


def _is_allowed_document(file_name: str | None) -> bool:
    """Перевіряє, чи має файл дозволене розширення (.docx, .pdf, .txt)."""
    if not file_name:
        return False
    extension = "." + file_name.rsplit(".", maxsplit=1)[-1].lower()
    return extension in ALLOWED_EXTENSIONS


async def _send_anonymous_work_to_admin(
    bot: Bot,
    pseudonym: str,
    text: str | None = None,
    document_file_id: str | None = None,
) -> None:
    """
    Надсилає твір у закритий чат організаторів БЕЗ даних автора.

    Організатори бачать лише псевдонім та зміст роботи — без user_id і username.
    """
    header = "--- НОВА РОБОТА ---"
    caption = f"{header}\n\nПсевдонім: {pseudonym}"

    if text:
        # Текстовий твір надсилаємо одним повідомленням
        await bot.send_message(
            chat_id=settings.admin_chat_id,
            text=f"{caption}\n\n{text}",
        )
    elif document_file_id:
        # Файловий твір — документ із анонімним підписом
        await bot.send_document(
            chat_id=settings.admin_chat_id,
            document=document_file_id,
            caption=caption,
        )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Обробник команди /start — показує правила та кнопку подачі твору."""
    # Скидаємо можливий незавершений діалог
    await state.clear()

    await message.answer(
        WELCOME_TEXT,
        reply_markup=_build_welcome_keyboard(),
    )


@router.callback_query(F.data == AGREE_CALLBACK_DATA)
async def on_agree_and_submit(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Запускає FSM після натискання кнопки згоди з правилами."""
    await callback.answer()

    # Переходимо до першого кроку — запит псевдоніму
    await state.set_state(SubmissionStates.waiting_for_pseudonym)
    await callback.message.answer(
        "Введи своє ім'я або псевдонім (воно буде видиме лише організаторам конкурсу):"
    )


@router.message(SubmissionStates.waiting_for_pseudonym)
async def process_pseudonym(message: Message, state: FSMContext) -> None:
    """Крок 1 FSM: зберігає псевдонім і просить надіслати твір."""
    pseudonym = (message.text or "").strip()

    if not pseudonym:
        await message.answer("Будь ласка, надішли текстове ім'я або псевдонім.")
        return

    # Зберігаємо псевдонім у тимчасовому сховищі FSM
    await state.update_data(pseudonym=pseudonym)
    await state.set_state(SubmissionStates.waiting_for_work)

    await message.answer(
        "Тепер надішли свій твір:\n"
        "• текстовим повідомленням, або\n"
        "• файлом у форматі .docx, .pdf або .txt"
    )


@router.message(SubmissionStates.waiting_for_work, F.text)
async def process_text_work(
    message: Message,
    state: FSMContext,
    bot: Bot,
) -> None:
    """Крок 2 FSM: приймає текстовий твір, зберігає в БД і пересилає організаторам."""
    work_text = (message.text or "").strip()

    if not work_text:
        await message.answer("Текст твору не може бути порожнім. Спробуй ще раз.")
        return

    data = await state.get_data()
    pseudonym: str = data["pseudonym"]

    # Зберігаємо метадані в MongoDB (з реальним user_id для супер-адмінів)
    await save_submission(
        user_id=message.from_user.id,
        username=message.from_user.username,
        pseudonym=pseudonym,
    )

    # Анонімно надсилаємо твір у чат організаторів
    await _send_anonymous_work_to_admin(
        bot=bot,
        pseudonym=pseudonym,
        text=work_text,
    )

    await state.clear()
    await message.answer(
        "Дякуємо! Твій твір надіслано організаторам анонімно. "
        "Журі оцінюватиме його наосліп."
    )


@router.message(SubmissionStates.waiting_for_work, F.document)
async def process_document_work(
    message: Message,
    state: FSMContext,
    bot: Bot,
) -> None:
    """Крок 2 FSM: приймає файл твору, зберігає в БД і пересилає організаторам."""
    document = message.document

    if not _is_allowed_document(document.file_name):
        await message.answer(
            "Непідтримуваний формат файлу.\n"
            "Дозволені лише: .docx, .pdf, .txt"
        )
        return

    data = await state.get_data()
    pseudonym: str = data["pseudonym"]

    await save_submission(
        user_id=message.from_user.id,
        username=message.from_user.username,
        pseudonym=pseudonym,
    )

    # Пересилаємо файл анонімно — використовуємо file_id без посилання на автора
    await _send_anonymous_work_to_admin(
        bot=bot,
        pseudonym=pseudonym,
        document_file_id=document.file_id,
    )

    await state.clear()
    await message.answer(
        "Дякуємо! Твій твір надіслано організаторам анонімно. "
        "Журі оцінюватиме його наосліп."
    )


@router.message(SubmissionStates.waiting_for_work)
async def process_invalid_work(message: Message) -> None:
    """Відхиляє некоректний тип повідомлення на кроці подачі твору."""
    await message.answer(
        "Будь ласка, надішли твір текстом або файлом (.docx, .pdf, .txt)."
    )
