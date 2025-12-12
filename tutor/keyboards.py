# tutor/keyboards.py
from aiogram.types import InlineKeyboardMarkup
from .services import SUBJECTS, SERVICES
from common.keyboards import build_toggle_keyboard  # Імпортуємо спільну функцію

def build_subjects_kb(selected=None, editing=False) -> InlineKeyboardMarkup:
    """Створює клавіатуру предметів для репетитора."""
    return build_toggle_keyboard(
        items_list=SUBJECTS,
        callback_prefix="subject",
        back_callback="back_to_tutor_form",
        selected=selected,
        editing=editing
    )

def build_services_kb(selected=None, editing=False) -> InlineKeyboardMarkup:
    """Створює клавіатуру послуг для репетитора."""
    return build_toggle_keyboard(
        items_list=SERVICES,
        callback_prefix="service",
        back_callback="back_to_tutor_form",
        selected=selected,
        editing=editing
    )