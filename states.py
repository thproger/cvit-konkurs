"""
Стани FSM (Finite State Machine) для діалогу подачі твору.
Використовуються в handlers/user.py для покрокового збору даних від автора.
"""

from aiogram.fsm.state import State, StatesGroup


class SubmissionStates(StatesGroup):
    """Група станів процесу анонімної подачі літературного твору."""

    # Крок 1: очікуємо ім'я або псевдонім автора
    waiting_for_pseudonym = State()

    # Крок 2: очікуємо текст твору або файл (.docx, .pdf, .txt)
    waiting_for_work = State()
