# student/my_applications.py - Перегляд заявок учня
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
import database
import applications
from applications import application_manager

logger = logging.getLogger(__name__)

# Роутер для заявок учня
student_applications_router = Router()


def build_application_status_text(status: str) -> str:
    """Повертає текст статусу заявки"""
    status_map = {
        'pending': '⏳ На розгляді',
        'accepted': '✅ Прийнято',
        'rejected': '❌ Відхилено'
    }
    return status_map.get(status, '❓ Невідомо')


def format_application_card(app: dict) -> str:
    """Форматує картку заявки для учня"""
    status_text = build_application_status_text(app['status'])

    text = (
        f"📋 <b>Заявка #{app['id']}</b>\n\n"
        f"👨‍🏫 <b>Репетитор:</b> {app['tutor_name']}\n"
        f"📱 <b>Контакт репетитора:</b> {app.get('tutor_telegram', 'Не вказано')}\n"
        f"📊 <b>Статус:</b> {status_text}\n"
        f"📅 <b>Дата подачі:</b> {app['created_at'].strftime('%d.%m.%Y %H:%M')}\n"
    )

    if app['status'] == 'accepted':
        text += f"\n💬 Зв'яжіться з репетитором для узгодження деталей!"
    elif app['status'] == 'rejected':
        text += f"\n😔 На жаль, репетитор не може прийняти вашу заявку."
    else:
        text += f"\n⏳ Очікуйте на відповідь від репетитора."

    if app.get('updated_at') and app['updated_at'] != app['created_at']:
        text += f"\n📝 <b>Оновлено:</b> {app['updated_at'].strftime('%d.%m.%Y %H:%M')}"

    return text


def build_my_applications_keyboard() -> InlineKeyboardMarkup:
    """Створює клавіатуру для перегляду заявок"""
    keyboard = [
        [InlineKeyboardButton(text="⏳ На розгляді", callback_data="view_pending_apps")],
        [InlineKeyboardButton(text="✅ Прийняті", callback_data="view_accepted_apps")],
        [InlineKeyboardButton(text="❌ Відхилені", callback_data="view_rejected_apps")],
        [InlineKeyboardButton(text="📋 Всі заявки", callback_data="view_all_apps")],
        [InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_student_main_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_applications_list_keyboard(applications: list, filter_type: str = "all") -> InlineKeyboardMarkup:
    """Створює клавіатуру зі списком заявок"""
    keyboard = []

    if applications:
        for app in applications[:10]:  # Показуємо максимум 10
            status_emoji = {
                'pending': '⏳',
                'accepted': '✅',
                'rejected': '❌'
            }.get(app['status'], '❓')

            keyboard.append([
                InlineKeyboardButton(
                    text=f"{status_emoji} Заявка до {app['tutor_name']}",
                    callback_data=f"view_my_app:{app['id']}"
                )
            ])
    else:
        empty_text = {
            'pending': '📭 Немає заявок на розгляді',
            'accepted': '📭 Немає прийнятих заявок',
            'rejected': '📭 Немає відхилених заявок',
            'all': '📭 У вас немає заявок'
        }.get(filter_type, '📭 Немає заявок')

        keyboard.append([
            InlineKeyboardButton(text=empty_text, callback_data="no_applications")
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data="student_my_applications")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_application_detail_keyboard(app_id: int, status: str) -> InlineKeyboardMarkup:
    """Створює клавіатуру для деталей заявки"""
    keyboard = []

    # Якщо заявка на розгляді, додаємо можливість відмінити
    if status == 'pending':
        keyboard.append([
            InlineKeyboardButton(
                text="❌ Відмінити заявку",
                callback_data=f"cancel_my_app:{app_id}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 До списку заявок", callback_data="student_my_applications")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@student_applications_router.callback_query(F.data == "student_my_applications")
async def show_my_applications_menu(callback: types.CallbackQuery):
    """Показати меню моїх заявок"""
    await callback.answer()

    user_id = callback.from_user.id

    if not application_manager:
        await callback.message.answer("❌ Помилка системи заявок")
        return

    try:
        # Отримуємо статистику заявок учня
        import applications

        # Підрахунок заявок за статусами
        pending_count = len([app for app in get_student_applications(user_id) if app['status'] == 'pending'])
        accepted_count = len([app for app in get_student_applications(user_id) if app['status'] == 'accepted'])
        rejected_count = len([app for app in get_student_applications(user_id) if app['status'] == 'rejected'])
        total_count = pending_count + accepted_count + rejected_count

        text = (
            f"📬 <b>Мої заявки</b>\n\n"
            f"⏳ На розгляді: {pending_count}\n"
            f"✅ Прийнято: {accepted_count}\n"
            f"❌ Відхилено: {rejected_count}\n"
            f"📊 Всього: {total_count}\n\n"
            f"Оберіть категорію для перегляду:"
        )

        keyboard = build_my_applications_keyboard()
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при відображенні меню заявок: {e}")
        await callback.message.answer("❌ Помилка при завантаженні заявок")


def get_student_applications(student_id: int) -> list:
    """Отримати всі заявки учня"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT * FROM applications 
                WHERE student_id = %s 
                ORDER BY created_at DESC
            """, (student_id,))

            results = cursor.fetchall()
            for result in results:
                if result.get('student_subjects'):
                    import json
                    result['student_subjects'] = json.loads(result['student_subjects'])

            return results
    except Exception as e:
        logger.error(f"Помилка отримання заявок учня: {e}")
        return []


def filter_applications_by_status(applications: list, status: str = None) -> list:
    """Фільтрує заявки за статусом"""
    if status is None:
        return applications
    return [app for app in applications if app['status'] == status]


@student_applications_router.callback_query(F.data.in_(["view_pending_apps", "view_accepted_apps", "view_rejected_apps", "view_all_apps"]))
async def view_applications_by_filter(callback: types.CallbackQuery):
    """Показати заявки за фільтром"""
    await callback.answer()

    user_id = callback.from_user.id
    filter_type = callback.data.replace("view_", "").replace("_apps", "")

    try:
        applications = get_student_applications(user_id)

        # Фільтруємо заявки
        if filter_type == "pending":
            filtered_apps = filter_applications_by_status(applications, 'pending')
            title = "⏳ Заявки на розгляді"
        elif filter_type == "accepted":
            filtered_apps = filter_applications_by_status(applications, 'accepted')
            title = "✅ Прийняті заявки"
        elif filter_type == "rejected":
            filtered_apps = filter_applications_by_status(applications, 'rejected')
            title = "❌ Відхилені заявки"
        else:  # all
            filtered_apps = applications
            title = "📋 Всі заявки"

        text = f"<b>{title}</b>\n\n"

        if filtered_apps:
            text += f"Знайдено: {len(filtered_apps)} заявок\n"
        else:
            text += "Заявок не знайдено\n"

        keyboard = build_applications_list_keyboard(filtered_apps, filter_type)
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при фільтрації заявок: {e}")
        await callback.message.answer("❌ Помилка при завантаженні заявок")


@student_applications_router.callback_query(F.data.startswith("view_my_app:"))
async def view_application_details(callback: types.CallbackQuery):
    """Показати деталі заявки"""
    await callback.answer()

    try:
        app_id = int(callback.data.split(":")[1])

        if not application_manager:
            await callback.message.answer("❌ Помилка системи заявок")
            return

        application = application_manager.get_application_by_id(app_id)

        if not application:
            await callback.message.answer("❌ Заявку не знайдено")
            return

        # Перевіряємо що заявка належить поточному користувачу
        if application['student_id'] != callback.from_user.id:
            await callback.answer("❌ У вас немає доступу до цієї заявки", show_alert=True)
            return

        text = format_application_card(application)
        keyboard = build_application_detail_keyboard(app_id, application['status'])

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при перегляді заявки: {e}")
        await callback.message.answer("❌ Помилка при завантаженні заявки")


@student_applications_router.callback_query(F.data.startswith("cancel_my_app:"))
async def cancel_application(callback: types.CallbackQuery):
    """Відмінити заявку"""
    await callback.answer()

    try:
        app_id = int(callback.data.split(":")[1])

        if not application_manager:
            await callback.message.answer("❌ Помилка системи заявок")
            return

        application = application_manager.get_application_by_id(app_id)

        if not application:
            await callback.message.answer("❌ Заявку не знайдено")
            return

        # Перевіряємо права доступу
        if application['student_id'] != callback.from_user.id:
            await callback.answer("❌ У вас немає доступу до цієї заявки", show_alert=True)
            return

        # Перевіряємо статус
        if application['status'] != 'pending':
            await callback.answer("❌ Можна відмінити тільки заявки на розгляді", show_alert=True)
            return

        # Оновлюємо статус на відхилено
        success = application_manager.update_application_status(app_id, 'rejected')

        if not success:
            await callback.message.answer("❌ Помилка при відміні заявки")
            return

        await callback.message.answer(
            f"✅ <b>Заявку відмінено</b>\n\n"
            f"Ваша заявка до репетитора <b>{application['tutor_name']}</b> була відмінена.",
            parse_mode="HTML"
        )

        # Сповіщаємо репетитора
        try:
            await callback.bot.send_message(
                application['tutor_id'],
                f"ℹ️ Учень <b>{application['student_name']}</b> відмінив свою заявку.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити репетитора {application['tutor_id']}: {e}")

        logger.info(f"Учень {callback.from_user.id} відмінив заявку #{app_id}")

    except Exception as e:
        logger.error(f"Помилка при відміні заявки: {e}")
        await callback.message.answer("❌ Помилка при відміні заявки")


@student_applications_router.callback_query(F.data == "no_applications")
async def no_applications_handler(callback: types.CallbackQuery):
    """Обробник для порожнього списку"""
    await callback.answer("У вас немає заявок у цій категорії", show_alert=True)


@student_applications_router.callback_query(F.data == "back_to_student_main_menu")
async def back_to_main_menu(callback: types.CallbackQuery, state: FSMContext = None):
    """Повернутися до головного меню учня"""
    await callback.answer()

    if state:
        await state.clear()

    user_id = callback.from_user.id

    if not database.db_manager:
        await callback.message.answer("❌ Помилка підключення до бази даних")
        return

    try:
        student_data = database.db_manager.get_student_by_user_id(user_id)
        if student_data:
            from menus import get_student_menu_text, get_student_main_menu
            text = get_student_menu_text(student_data)
            keyboard = get_student_main_menu()
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Помилка при поверненні до меню: {e}")
        await callback.message.answer("❌ Помилка при поверненні до меню")


def register_student_applications_router(dp):
    """Реєструє роутер заявок учня"""
    dp.include_router(student_applications_router)