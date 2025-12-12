# tutor/applications.py - Обробка заявок учнів репетитором
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
import database
from applications import application_manager

logger = logging.getLogger(__name__)

tutor_applications_router = Router()

# ID адмінського чату для сповіщень
TUTOR_ADMIN_CHAT_ID = -4831401432


def build_applications_list_keyboard(applications: list) -> InlineKeyboardMarkup:
    """Створює клавіатуру зі списком заявок"""
    keyboard = []

    if applications:
        for app in applications[:10]:  # Показуємо максимум 10
            subjects = ", ".join(app.get('student_subjects', []))[:30]
            keyboard.append([
                InlineKeyboardButton(
                    text=f"👤 {app['student_name']} - {subjects}...",
                    callback_data=f"view_application:{app['id']}"
                )
            ])
    else:
        keyboard.append([
            InlineKeyboardButton(
                text="📭 Немає нових заявок",
                callback_data="no_applications"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_tutor_menu")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_application_actions_keyboard(app_id: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру з діями для заявки"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="✅ Прийняти",
                callback_data=f"accept_application:{app_id}"
            ),
            InlineKeyboardButton(
                text="❌ Відхилити",
                callback_data=f"reject_application:{app_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="🔙 Назад до списку",
                callback_data="tutor_view_applications"
            )
        ]
    ]

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def format_application_details(app: dict) -> str:
    """Форматує деталі заявки"""
    subjects = ", ".join(app.get('student_subjects', [])) if app.get('student_subjects') else "Не вказано"

    text = (
        f"📋 <b>Заявка #{app['id']}</b>\n\n"
        f"👤 <b>Учень:</b> {app['student_name']}\n"
        f"📱 <b>Telegram:</b> {app.get('student_telegram', 'Не вказано')}\n"
        f"📚 <b>Предмети:</b> {subjects}\n"
        f"📅 <b>Дата подачі:</b> {app['created_at'].strftime('%d.%m.%Y %H:%M')}\n"
    )

    return text


@tutor_applications_router.callback_query(F.data == "tutor_view_applications")
async def view_applications_list(callback: types.CallbackQuery):
    """Показати список заявок"""
    await callback.answer()

    user_id = callback.from_user.id

    if not application_manager:
        await callback.message.answer("❌ Помилка системи")
        return

    try:
        # Отримуємо заявки на розгляді
        applications = application_manager.get_pending_applications_for_tutor(user_id)

        text = f"📬 <b>Заявки від учнів</b>\n\n"

        if applications:
            text += f"У вас {len(applications)} нових заявок:\n"
        else:
            text += "Наразі немає нових заявок\n"

        keyboard = build_applications_list_keyboard(applications)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при отриманні списку заявок: {e}")
        await callback.message.answer("❌ Помилка при отриманні заявок")


@tutor_applications_router.callback_query(F.data == "no_applications")
async def no_applications_handler(callback: types.CallbackQuery):
    """Обробник для порожнього списку заявок"""
    await callback.answer("У вас немає нових заявок", show_alert=True)


@tutor_applications_router.callback_query(F.data.startswith("view_application:"))
async def view_application_details(callback: types.CallbackQuery):
    """Показати деталі заявки"""
    await callback.answer()

    try:
        app_id = int(callback.data.split(":")[1])

        if not application_manager:
            await callback.message.answer("❌ Помилка системи")
            return

        application = application_manager.get_application_by_id(app_id)

        if not application:
            await callback.message.answer("❌ Заявку не знайдено")
            return

        text = format_application_details(application)
        keyboard = build_application_actions_keyboard(app_id)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при перегляді заявки: {e}")
        await callback.message.answer("❌ Помилка при перегляді заявки")


@tutor_applications_router.callback_query(F.data.startswith("accept_application:"))
async def accept_application(callback: types.CallbackQuery):
    """Прийняти заявку"""
    await callback.answer()

    try:
        app_id = int(callback.data.split(":")[1])

        if not application_manager:
            await callback.message.answer("❌ Помилка системи")
            return

        # Отримуємо дані заявки
        application = application_manager.get_application_by_id(app_id)

        if not application:
            await callback.message.answer("❌ Заявку не знайдено")
            return

        # Оновлюємо статус
        success = application_manager.update_application_status(app_id, 'accepted')

        if not success:
            await callback.message.answer("❌ Помилка при прийнятті заявки")
            return

        # Повідомляємо репетитора
        await callback.message.answer(
            f"✅ Заявку прийнято!\n\n"
            f"Учень: {application['student_name']}\n"
            f"Контакт: {application.get('student_telegram', 'Не вказано')}\n\n"
            f"Зв'яжіться з учнем для узгодження деталей."
        )

        # Сповіщаємо учня
        try:
            await callback.bot.send_message(
                application['student_id'],
                f"🎉 <b>Вітаємо!</b>\n\n"
                f"Репетитор <b>{application['tutor_name']}</b> прийняв вашу заявку!\n\n"
                f"📱 Контакт репетитора: {application.get('tutor_telegram', 'Не вказано')}\n\n"
                f"Зв'яжіться з репетитором для узгодження деталей навчання.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити учня {application['student_id']}: {e}")

        # Сповіщаємо в адмінський чат репетиторів
        try:
            subjects = ", ".join(application.get('student_subjects', []))
            admin_text = (
                f"✅ <b>Заявку прийнято!</b>\n\n"
                f"👨‍🏫 Репетитор: {application['tutor_name']} ({application.get('tutor_telegram')})\n"
                f"👨‍🎓 Учень: {application['student_name']} ({application.get('student_telegram')})\n"
                f"📚 Предмети: {subjects}"
            )

            await callback.bot.send_message(
                TUTOR_ADMIN_CHAT_ID,
                admin_text,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити адміністратора: {e}")

    except Exception as e:
        logger.error(f"Помилка при прийнятті заявки: {e}")
        await callback.message.answer("❌ Помилка при обробці заявки")


@tutor_applications_router.callback_query(F.data.startswith("reject_application:"))
async def reject_application(callback: types.CallbackQuery):
    """Відхилити заявку"""
    await callback.answer()

    try:
        app_id = int(callback.data.split(":")[1])

        if not application_manager:
            await callback.message.answer("❌ Помилка системи")
            return

        # Отримуємо дані заявки
        application = application_manager.get_application_by_id(app_id)

        if not application:
            await callback.message.answer("❌ Заявку не знайдено")
            return

        # Оновлюємо статус
        success = application_manager.update_application_status(app_id, 'rejected')

        if not success:
            await callback.message.answer("❌ Помилка при відхиленні заявки")
            return

        # Повідомляємо репетитора
        await callback.message.answer(
            f"❌ Заявку відхилено\n\n"
            f"Учень: {application['student_name']}"
        )

        # Сповіщаємо учня
        try:
            await callback.bot.send_message(
                application['student_id'],
                f"😔 На жаль, репетитор <b>{application['tutor_name']}</b> "
                f"не може прийняти вашу заявку.\n\n"
                f"Ви можете знайти іншого репетитора через пошук.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити учня {application['student_id']}: {e}")

    except Exception as e:
        logger.error(f"Помилка при відхиленні заявки: {e}")
        await callback.message.answer("❌ Помилка при обробці заявки")


# Функція view_my_students перенесена в tutor/my_students.py для більш детального функціоналу


@tutor_applications_router.callback_query(F.data == "back_to_tutor_menu")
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


def register_tutor_applications_router(dp):
    """Реєструє роутер заявок репетитора"""
    dp.include_router(tutor_applications_router)