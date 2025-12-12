# common/keyboards.py
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import List


def build_toggle_keyboard(
        items_list: List[str],
        callback_prefix: str,
        back_callback: str,
        selected: List[str] = None,
        editing: bool = False,
        items_per_row: int = 2
) -> InlineKeyboardMarkup:
    """
    Створює універсальну клавіатуру з елементами для вибору.

    :param items_list: Список рядків для кнопок (напр. SUBJECTS або SERVICES).
    :param callback_prefix: Префікс для callback_data (напр. "subject" або "service").
    :param back_callback: Callback_data для кнопки "Назад".
    :param selected: Список вже вибраних елементів.
    :param editing: Режим редагування (впливає на кнопки підтвердження та назад).
    :param items_per_row: Кількість кнопок в одному ряду.
    """
    if selected is None:
        selected = []

    keyboard, row = [], []
    for i, item in enumerate(items_list, start=1):
        check = "✅ " if item in selected else ""
        row.append(
            InlineKeyboardButton(
                text=f"{check}{item}",
                callback_data=f"{callback_prefix}_toggle:{i}"
            )
        )
        if len(row) == items_per_row:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    if editing:
        keyboard.append([
            InlineKeyboardButton(
                text="✅ Підтвердити зміни",
                callback_data=f"{callback_prefix}_edit_done"
            )
        ])
        keyboard.append([
            InlineKeyboardButton(text="🔙 Назад", callback_data=back_callback)
        ])
    else:
        keyboard.append([
            InlineKeyboardButton(
                text="✅ Підтвердити",
                callback_data=f"{callback_prefix}_done"
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)