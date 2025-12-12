# menus.py - Виправлена версія
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import logging

logger = logging.getLogger(__name__)


def get_tutor_main_menu():
    """Головне меню для репетитора"""
    keyboard = [
        [InlineKeyboardButton(text="📄 Заявки учнів", callback_data="tutor_view_applications")],
        [InlineKeyboardButton(text="👨‍🎓 Мої учні", callback_data="tutor_my_students")],
        [InlineKeyboardButton(text="💳 Комісія сервісу", callback_data="tutor_balance")],
        [InlineKeyboardButton(text="⭐ Рейтинг та відгуки", callback_data="tutor_rating")],
        [InlineKeyboardButton(text="⚙️ Налаштування", callback_data="tutor_settings")],
        [InlineKeyboardButton(text="🎯 Підтримка", callback_data="tutor_support")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_student_main_menu():
    """Головне меню для учня"""
    keyboard = [
        [InlineKeyboardButton(text="🔍 Знайти репетитора", callback_data="student_find_tutor")],
        [InlineKeyboardButton(text="📋 Мої заявки", callback_data="student_my_applications")],
        [InlineKeyboardButton(text="👨‍🏫 Мої репетитори", callback_data="student_my_tutors")],
        [InlineKeyboardButton(text="⚙️ Налаштування", callback_data="student_settings")],
        [InlineKeyboardButton(text="🎯 Підтримка", callback_data="student_support")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_tutor_my_students_menu(students_list=None):
    """Меню зі списком 'моїх' учнів для репетитора"""
    keyboard = []

    if students_list:
        for i, student in enumerate(students_list):
            student_name = student.get('name', f'Учень {i + 1}')
            keyboard.append([InlineKeyboardButton(
                text=f"👤 {student_name}",
                callback_data=f"tutor_select_student:{student.get('user_id', i)}"
            )])
    else:
        keyboard.append([InlineKeyboardButton(
            text="📭 У вас поки немає учнів",
            callback_data="noop"
        )])

    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_tutor_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_tutor_student_actions_menu(student_id):
    """Меню дій з конкретним учнем"""
    keyboard = [
        [InlineKeyboardButton(text="📖 Запланувати урок", callback_data=f"tutor_plan_lesson:{student_id}")],
        [InlineKeyboardButton(text="📅 Заплановані уроки", callback_data=f"tutor_scheduled_lessons:{student_id}")],
        [InlineKeyboardButton(text="📊 Прогрес учня", callback_data=f"tutor_student_progress:{student_id}")],
        [InlineKeyboardButton(text="🔙 Назад до списку", callback_data="tutor_my_students")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_tutor_settings_menu():
    """Меню налаштувань репетитора"""
    keyboard = [
        [InlineKeyboardButton(text="✏️ Редагувати анкету", callback_data="tutor_edit_profile")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_tutor_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_tutor_menu_text(tutor_data):
    """Текст для головного меню репетитора"""
    name = tutor_data.get('name', 'Невідомий')
    subjects = ", ".join(tutor_data.get('subjects', [])) if tutor_data.get('subjects') else "Не вказано"

    return (
        f"👨‍🏫 <b>Головне меню репетитора</b>\n\n"
        f"Привіт, {name}!\n"
        f"📚 Ваші предмети: {subjects}\n\n"
        f"Оберіть дію:"
    )


def get_student_menu_text(student_data):
    """Текст для головного меню учня"""
    name = student_data.get('name', 'Невідомий')
    grade = student_data.get('grade', 'Не вказано')
    subjects = ", ".join(student_data.get('subjects', [])) if student_data.get('subjects') else "Не вказано"

    return (
        f"👨‍🎓 <b>Головне меню учня</b>\n\n"
        f"Привіт, {name}!\n"
        f"🎒 Ваш клас: {grade}\n"
        f"📚 Ваші предмети: {subjects}\n\n"
        f"Оберіть дію:"
    )