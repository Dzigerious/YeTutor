# student/price_filter.py - Оновлений фільтр цін
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

logger = logging.getLogger(__name__)

price_filter_router = Router()


def build_price_filter_info_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура для інформації про фільтр цін"""
    keyboard = [
        [InlineKeyboardButton(text="🔍 Перейти до пошуку", callback_data="student_find_tutor")],
        [InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_student_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@price_filter_router.callback_query(F.data == "student_price_filter")
async def show_price_filter_info(callback: types.CallbackQuery):
    """Показати інформацію про фільтр цін"""
    await callback.answer()

    keyboard = build_price_filter_info_keyboard()
    text = (
        "💰 <b>Пошук за оптимальною ціною</b>\n\n"
        "Ця функція дозволяє знайти репетиторів у бажаному ціновому діапазоні.\n\n"
        "📋 <b>Як це працює:</b>\n"
        "1️⃣ Оберіть ціновий діапазон\n"
        "2️⃣ Оберіть предмет з доступних\n"
        "3️⃣ Перегляньте репетиторів та подайте заявку\n\n"
        "💡 <b>Порада:</b> Використовуйте пошук за ціною, якщо бюджет для вас є важливим критерієм.\n\n"
        "Натисніть кнопку нижче, щоб почати пошук."
    )

    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@price_filter_router.callback_query(F.data == "back_to_student_menu")
async def back_to_student_menu(callback: types.CallbackQuery, state: FSMContext = None):
    """Повернутися до головного меню учня"""
    await callback.answer()

    if state:
        await state.clear()

    user_id = callback.from_user.id

    import database
    if database.db_manager is None:
        await callback.message.answer("❌ Помилка підключення до бази даних")
        return

    try:
        student_data = database.db_manager.get_student_by_user_id(user_id)
        if student_data:
            from menus import get_student_menu_text, get_student_main_menu
            text = get_student_menu_text(student_data)
            keyboard = get_student_main_menu()
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        else:
            await callback.message.answer("❌ Дані учня не знайдено")
    except Exception as e:
        logger.error(f"Error returning to student menu: {e}")
        await callback.message.answer("❌ Помилка при поверненні до меню")


def register_price_filter_router(dp):
    """Реєструє роутер фільтра цін"""
    dp.include_router(price_filter_router)