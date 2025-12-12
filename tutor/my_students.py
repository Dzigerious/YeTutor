# tutor/my_students.py - Управління моїми учнями
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
import database
from applications import application_manager

logger = logging.getLogger(__name__)

tutor_students_router = Router()


def build_my_students_list_keyboard(students: list) -> InlineKeyboardMarkup:
    """Створює клавіатуру зі списком учнів"""
    keyboard = []

    if students:
        for student in students:
            student_name = student.get('student_name', 'Невідомий учень')
            student_id = student.get('student_id')

            keyboard.append([
                InlineKeyboardButton(
                    text=f"👤 {student_name}",
                    callback_data=f"student_details:{student_id}"
                )
            ])
    else:
        keyboard.append([
            InlineKeyboardButton(
                text="📭 У вас поки немає учнів",
                callback_data="no_students"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_tutor_menu")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_student_actions_keyboard(student_id: int, has_trial: bool = False) -> InlineKeyboardMarkup:
    """Створює клавіатуру з діями для конкретного учня"""
    keyboard = []

    # Пробний урок - показуємо тільки якщо ще не було
    if not has_trial:
        keyboard.append([
            InlineKeyboardButton(
                text="🎁 Пробний урок",
                callback_data=f"plan_lesson:{student_id}:trial"
            )
        ])

    keyboard.extend([
        [
            InlineKeyboardButton(
                text="📅 Запланувати урок",
                callback_data=f"plan_lesson:{student_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="📋 Заплановані уроки",
                callback_data=f"tutor_scheduled_lessons:{student_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="📜 Пройдені уроки",
                callback_data=f"tutor_past_lessons:{student_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Видалити учня",
                callback_data=f"delete_student:{student_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="🔙 Назад до списку",
                callback_data="tutor_my_students"
            )
        ]
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_delete_confirmation_keyboard(student_id: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру підтвердження видалення"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="✅ Так, видалити",
                callback_data=f"confirm_delete_student:{student_id}"
            ),
            InlineKeyboardButton(
                text="❌ Скасувати",
                callback_data=f"cancel_delete_student:{student_id}"
            )
        ]
    ]

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def format_student_details(student: dict) -> str:
    """Форматує деталі про учня"""
    subjects = ", ".join(student.get('student_subjects', [])) if student.get('student_subjects') else "Не вказано"

    text = (
        f"👤 <b>Інформація про учня</b>\n\n"
        f"📝 <b>Ім'я:</b> {student.get('student_name', 'Невідомий')}\n"
        f"📱 <b>Telegram:</b> {student.get('student_telegram', 'Не вказано')}\n"
        f"📚 <b>Предмети:</b> {subjects}\n"
        f"📅 <b>Дата прийняття:</b> {student.get('updated_at', '').strftime('%d.%m.%Y') if student.get('updated_at') else 'Не вказано'}\n\n"
        f"Оберіть дію:"
    )

    return text


@tutor_students_router.callback_query(F.data == "tutor_my_students")
async def view_my_students(callback: types.CallbackQuery):
    """Показати список моїх учнів"""
    await callback.answer()

    user_id = callback.from_user.id

    if not application_manager:
        await callback.message.answer("❌ Помилка системи")
        return

    try:
        students = application_manager.get_accepted_students_for_tutor(user_id)

        text = f"👨‍🎓 <b>Мої учні</b>\n\n"

        if students:
            text += f"У вас {len(students)} учнів\n\n"
            text += "Натисніть на учня для перегляду деталей:"
        else:
            text += "У вас поки немає учнів.\n\n"
            text += "Перегляньте заявки від учнів через меню 'Заявки учнів'."

        keyboard = build_my_students_list_keyboard(students)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при отриманні списку учнів: {e}")
        await callback.message.answer("❌ Помилка при завантаженні списку учнів")


@tutor_students_router.callback_query(F.data.startswith("student_details:"))
async def show_student_details(callback: types.CallbackQuery):
    """Показати деталі учня та дії"""
    await callback.answer()

    try:
        student_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        if not application_manager:
            await callback.message.answer("❌ Помилка системи")
            return

        students = application_manager.get_accepted_students_for_tutor(user_id)

        student = None
        for s in students:
            if s.get('student_id') == student_id:
                student = s
                break

        if not student:
            await callback.message.answer("❌ Учня не знайдено")
            return

        # Перевіряємо чи був пробний урок
        has_trial = False
        try:
            from tutor.lessons import lesson_manager, init_lesson_manager
            if not lesson_manager:
                init_lesson_manager(database.db_manager)
            if lesson_manager:
                has_trial = lesson_manager.has_trial_lesson(user_id, student_id)
        except Exception as e:
            logger.warning(f"Не вдалось перевірити пробний урок: {e}")

        text = format_student_details(student)
        keyboard = build_student_actions_keyboard(student_id, has_trial)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при показі деталей учня: {e}")
        await callback.message.answer("❌ Помилка при завантаженні даних учня")


@tutor_students_router.callback_query(F.data.startswith("plan_lesson:"))
async def plan_lesson(callback: types.CallbackQuery, state: FSMContext):
    """Запланувати урок - перенаправлення на модуль lessons"""
    from .lessons import start_lesson_planning
    await start_lesson_planning(callback, state)


@tutor_students_router.callback_query(F.data.startswith("delete_student:"))
async def delete_student_request(callback: types.CallbackQuery):
    """Запит на видалення учня"""
    await callback.answer()

    try:
        student_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        if not application_manager:
            await callback.message.answer("❌ Помилка системи")
            return

        students = application_manager.get_accepted_students_for_tutor(user_id)

        student = None
        for s in students:
            if s.get('student_id') == student_id:
                student = s
                break

        if not student:
            await callback.message.answer("❌ Учня не знайдено")
            return

        text = (
            f"⚠️ <b>Підтвердження видалення</b>\n\n"
            f"Ви дійсно хочете видалити учня:\n"
            f"👤 <b>{student.get('student_name', 'Невідомий')}</b>?\n\n"
            f"Ця дія видалить зв'язок з учнем, але не вплине на його анкету."
        )

        keyboard = build_delete_confirmation_keyboard(student_id)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при запиті на видалення учня: {e}")
        await callback.message.answer("❌ Помилка при обробці запиту")


@tutor_students_router.callback_query(F.data.startswith("confirm_delete_student:"))
async def confirm_delete_student(callback: types.CallbackQuery):
    """Підтвердження видалення учня"""
    await callback.answer()

    try:
        student_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        if not application_manager:
            await callback.message.answer("❌ Помилка системи")
            return

        students = application_manager.get_accepted_students_for_tutor(user_id)

        student = None
        application_id = None
        for s in students:
            if s.get('student_id') == student_id:
                student = s
                application_id = s.get('id')
                break

        if not student or not application_id:
            await callback.message.answer("❌ Учня не знайдено")
            return

        # Закінчуємо співпрацю (змінюємо статус заявки на 'ended')
        success = application_manager.update_application_status(application_id, 'ended')

        if not success:
            await callback.message.answer("❌ Помилка при видаленні учня")
            return

        await callback.message.answer(
            f"✅ Учня <b>{student.get('student_name', 'Невідомий')}</b> успішно видалено з вашого списку.\n\n"
            f"Повертаємось до списку учнів...",
            parse_mode="HTML"
        )

        try:
            await callback.bot.send_message(
                student_id,
                f"ℹ️ Репетитор <b>{student.get('tutor_name', 'Невідомий')}</b> завершив співпрацю з вами.\n\n"
                f"Ви можете знайти іншого репетитора через пошук.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити учня {student_id}: {e}")

        logger.info(f"Репетитор {user_id} видалив учня {student_id} (заявка #{application_id})")

        await view_my_students(callback)

    except Exception as e:
        logger.error(f"Помилка при видаленні учня: {e}")
        await callback.message.answer("❌ Помилка при видаленні учня")


@tutor_students_router.callback_query(F.data.startswith("cancel_delete_student:"))
async def cancel_delete_student(callback: types.CallbackQuery):
    """Скасування видалення учня"""
    await callback.answer("Видалення скасовано")

    try:
        student_id = int(callback.data.split(":")[1])
        await show_student_details(callback)

    except Exception as e:
        logger.error(f"Помилка при скасуванні видалення: {e}")
        await view_my_students(callback)


@tutor_students_router.callback_query(F.data == "no_students")
async def no_students_handler(callback: types.CallbackQuery):
    """Обробник для порожнього списку учнів"""
    await callback.answer("У вас поки немає учнів", show_alert=True)


@tutor_students_router.callback_query(F.data == "back_to_tutor_menu")
async def back_to_tutor_menu(callback: types.CallbackQuery):
    """Повернутися до головного меню репетитора"""
    await callback.answer()

    user_id = callback.from_user.id

    if not database.db_manager:
        await callback.message.answer("❌ Помилка підключення до бази даних")
        return

    try:
        tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
        if tutor_data:
            from menus import get_tutor_menu_text, get_tutor_main_menu
            text = get_tutor_menu_text(tutor_data)
            keyboard = get_tutor_main_menu()
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Помилка при поверненні до меню: {e}")
        await callback.message.answer("❌ Помилка при поверненні до меню")


def register_tutor_students_router(dp):
    """Реєструє роутер управління учнями"""
    dp.include_router(tutor_students_router)