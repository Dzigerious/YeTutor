# student/keyboards.py
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from .services import SUBJECTS, SERVICES, GRADES
from common.keyboards import build_toggle_keyboard  # Імпортуємо спільну функцію


def build_subjects_kb(selected=None, editing=False) -> InlineKeyboardMarkup:
    """Створює клавіатуру предметів для учня."""
    return build_toggle_keyboard(
        items_list=SUBJECTS,
        callback_prefix="subject",
        back_callback="back_to_student_form",
        selected=selected,
        editing=editing
    )


def build_services_kb(selected=None, editing=False) -> InlineKeyboardMarkup:
    """Створює клавіатуру послуг для учня."""
    return build_toggle_keyboard(
        items_list=SERVICES,
        callback_prefix="service",
        back_callback="back_to_student_form",
        selected=selected,
        editing=editing
    )


def build_grade_kb() -> InlineKeyboardMarkup:
    """
    Створення клавіатури для вибору класу.
    (Ця функція унікальна для учня, тому залишається тут без змін)
    """
    keyboard = []
    keyboard.append([InlineKeyboardButton(text="🎨 Дошкільна освіта", callback_data="grade_0")])

    row = []
    # Починаємо з індекса 1, пропускаючи "Дошкільна освіта"
    for i, grade in enumerate(GRADES[1:], start=1):
        row.append(InlineKeyboardButton(text=grade, callback_data=f"grade_{i}"))

        if i <= 12 and len(row) == 3:  # Класи 1-12 по 3 в ряду
            keyboard.append(row)
            row = []
        elif i > 12 and len(row) == 2:  # Студентські курси по 2 в ряду
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    return InlineKeyboardMarkup(inline_keyboard=keyboard)