# tutor/admin.py - Адміністрування репетиторів
import logging
from aiogram import types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from .handlers import tutor_router, ADMIN_CHAT_ID
import database

logger = logging.getLogger(__name__)

ADMINS = [1108634314]

# Ліміт звернень в підтримку для заблокованих
BLOCKED_SUPPORT_LIMIT = 3


class AdminStates(StatesGroup):
    """FSM стани для адмін функцій"""
    sending_message = State()
    entering_payment = State()


# ===== ДОПОМІЖНІ ФУНКЦІЇ =====

def is_admin(user_id: int) -> bool:
    """Перевірити чи є користувач адміном"""
    return user_id in ADMINS


def get_all_tutors_with_debt() -> list:
    """Отримати всіх репетиторів з інформацією про борг"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            # Перевіряємо чи існує стовпець support_requests
            cursor.execute("""
                SELECT COUNT(*) as cnt FROM information_schema.columns 
                WHERE table_schema = DATABASE() 
                AND table_name = 'tutor_commission' 
                AND column_name = 'support_requests'
            """)
            has_support_col = cursor.fetchone()['cnt'] > 0

            # Додаємо стовпець якщо не існує
            if not has_support_col:
                try:
                    cursor.execute("ALTER TABLE tutor_commission ADD COLUMN support_requests INT DEFAULT 0")
                    conn.commit()
                    logger.info("Додано стовпець support_requests")
                except:
                    pass

            cursor.execute("""
                SELECT t.user_id, t.name, t.telegram_username, t.phone, t.approved,
                       COALESCE(tc.total_debt, 0) as total_debt,
                       COALESCE(tc.total_paid, 0) as total_paid,
                       COALESCE(tc.is_blocked, 0) as is_blocked,
                       (SELECT COUNT(*) FROM applications WHERE tutor_id = t.user_id AND status = 'accepted') as students_count,
                       (SELECT COUNT(*) FROM lessons WHERE tutor_id = t.user_id AND status = 'completed') as lessons_count
                FROM tutors t
                LEFT JOIN tutor_commission tc ON t.user_id = tc.tutor_id
                ORDER BY tc.total_debt DESC, t.name ASC
            """)
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка отримання репетиторів: {e}")
        return []


def get_tutor_full_info(tutor_id: int) -> dict:
    """Отримати повну інформацію про репетитора"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            cursor.execute("""
                SELECT t.*, 
                       COALESCE(tc.total_debt, 0) as total_debt,
                       COALESCE(tc.total_paid, 0) as total_paid,
                       COALESCE(tc.is_blocked, 0) as is_blocked
                FROM tutors t
                LEFT JOIN tutor_commission tc ON t.user_id = tc.tutor_id
                WHERE t.user_id = %s
            """, (tutor_id,))
            tutor = cursor.fetchone()

            if not tutor:
                return None

            # Отримуємо support_requests окремо (безпечно)
            tutor['support_requests'] = get_support_requests_count(tutor_id)

            # Кількість учнів
            cursor.execute("""
                SELECT COUNT(DISTINCT student_id) as cnt
                FROM applications 
                WHERE tutor_id = %s AND status = 'accepted'
            """, (tutor_id,))
            result = cursor.fetchone()
            tutor['students_count'] = result['cnt'] if result else 0

            # Кількість уроків
            cursor.execute("""
                SELECT COUNT(*) as cnt FROM lessons 
                WHERE tutor_id = %s AND status = 'completed'
            """, (tutor_id,))
            result = cursor.fetchone()
            tutor['completed_lessons'] = result['cnt'] if result else 0

            # Рейтинг
            cursor.execute("""
                SELECT AVG(rating) as avg_rating, COUNT(*) as reviews_count
                FROM tutor_ratings WHERE tutor_id = %s
            """, (tutor_id,))
            result = cursor.fetchone()
            tutor['avg_rating'] = float(result['avg_rating']) if result and result['avg_rating'] else 0
            tutor['reviews_count'] = result['reviews_count'] if result else 0

            return tutor
    except Exception as e:
        logger.error(f"Помилка отримання інформації про репетитора: {e}")
        return None


def is_tutor_blocked(tutor_id: int) -> bool:
    """Перевірити чи заблокований репетитор"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(buffered=True)
            cursor.execute("""
                SELECT is_blocked FROM tutor_commission WHERE tutor_id = %s
            """, (tutor_id,))
            result = cursor.fetchone()
            return bool(result[0]) if result else False
    except Exception as e:
        logger.error(f"Помилка перевірки блокування: {e}")
        return False


def get_support_requests_count(tutor_id: int) -> int:
    """Отримати кількість звернень в підтримку"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(buffered=True)
            cursor.execute("""
                SELECT support_requests FROM tutor_commission WHERE tutor_id = %s
            """, (tutor_id,))
            result = cursor.fetchone()
            return result[0] if result and result[0] else 0
    except Exception as e:
        logger.error(f"Помилка отримання лічильника підтримки: {e}")
        return 0


def increment_support_requests(tutor_id: int) -> int:
    """Збільшити лічильник звернень в підтримку"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(buffered=True)

            cursor.execute("""
                INSERT INTO tutor_commission (tutor_id, support_requests) 
                VALUES (%s, 1)
                ON DUPLICATE KEY UPDATE support_requests = support_requests + 1
            """, (tutor_id,))
            conn.commit()

            cursor.execute("""
                SELECT support_requests FROM tutor_commission WHERE tutor_id = %s
            """, (tutor_id,))
            result = cursor.fetchone()
            return result[0] if result else 1

    except Exception as e:
        logger.error(f"Помилка оновлення лічильника підтримки: {e}")
        return 0


def check_support_limit(tutor_id: int) -> tuple:
    """
    Перевірити чи може заблокований репетитор звернутись в підтримку.
    Повертає (can_send, remaining)
    """
    if not is_tutor_blocked(tutor_id):
        return True, -1  # Не заблокований - без ліміту

    current = get_support_requests_count(tutor_id)
    remaining = BLOCKED_SUPPORT_LIMIT - current

    return remaining > 0, remaining


def block_tutor(tutor_id: int) -> bool:
    """Заблокувати репетитора"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO tutor_commission (tutor_id, is_blocked, support_requests) 
                VALUES (%s, TRUE, 0)
                ON DUPLICATE KEY UPDATE is_blocked = TRUE, support_requests = 0
            """, (tutor_id,))

            cursor.execute("""
                UPDATE tutors SET approved = 0 WHERE user_id = %s
            """, (tutor_id,))

            conn.commit()
            return True
    except Exception as e:
        logger.error(f"Помилка блокування: {e}")
        return False


def unblock_tutor(tutor_id: int) -> bool:
    """Розблокувати репетитора"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE tutor_commission 
                SET is_blocked = FALSE, support_requests = 0 
                WHERE tutor_id = %s
            """, (tutor_id,))

            cursor.execute("""
                UPDATE tutors SET approved = 1 WHERE user_id = %s
            """, (tutor_id,))

            conn.commit()
            return True
    except Exception as e:
        logger.error(f"Помилка розблокування: {e}")
        return False


def record_payment(tutor_id: int, amount: float, admin_id: int) -> bool:
    """Записати оплату комісії"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE tutor_commission 
                SET total_debt = GREATEST(0, total_debt - %s),
                    total_paid = total_paid + %s
                WHERE tutor_id = %s
            """, (amount, amount, tutor_id))

            cursor.execute("""
                INSERT INTO commission_history 
                (tutor_id, amount, rate, type, description)
                VALUES (%s, %s, 0, 'payment', %s)
            """, (tutor_id, amount, f"Оплата (адмін ID:{admin_id})"))

            conn.commit()
            return True
    except Exception as e:
        logger.error(f"Помилка запису оплати: {e}")
        return False


# ===== КЛАВІАТУРИ =====

def build_admin_main_keyboard() -> InlineKeyboardMarkup:
    """Головна клавіатура адмін-панелі"""
    keyboard = [
        [InlineKeyboardButton(text="👨‍🏫 Репетитори", callback_data="adm_tutors:0"),
         InlineKeyboardButton(text="👨‍🎓 Учні", callback_data="adm_students_menu")],
        [InlineKeyboardButton(text="💰 Боржники", callback_data="adm_debtors")],
        [InlineKeyboardButton(text="🚫 Заблоковані", callback_data="adm_blocked")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="adm_stats")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutors_list_keyboard(tutors: list, page: int = 0, per_page: int = 10) -> InlineKeyboardMarkup:
    """Клавіатура списку репетиторів з пагінацією"""
    keyboard = []

    start = page * per_page
    end = start + per_page
    page_tutors = tutors[start:end]

    for tutor in page_tutors:
        debt = float(tutor.get('total_debt', 0) or 0)
        is_blocked = tutor.get('is_blocked', False)

        status = "🚫" if is_blocked else ("🟡" if debt >= 100 else "🟢")
        debt_text = f" | {debt:.0f}грн" if debt > 0 else ""

        name = tutor.get('name', 'Без імені')[:18]
        btn_text = f"{status} {name}{debt_text}"

        keyboard.append([InlineKeyboardButton(
            text=btn_text,
            callback_data=f"adm_tutor:{tutor['user_id']}"
        )])

    # Пагінація
    nav_buttons = []
    total_pages = (len(tutors) + per_page - 1) // per_page

    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"adm_tutors:{page - 1}"))

    nav_buttons.append(InlineKeyboardButton(text=f"{page + 1}/{max(total_pages, 1)}", callback_data="adm_noop"))

    if end < len(tutors):
        nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"adm_tutors:{page + 1}"))

    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutor_admin_keyboard(tutor_id: int, is_blocked: bool) -> InlineKeyboardMarkup:
    """Клавіатура управління репетитором"""
    keyboard = [
        [InlineKeyboardButton(text="✉️ Написати повідомлення", callback_data=f"adm_msg:{tutor_id}")],
        [InlineKeyboardButton(text="💰 Записати оплату", callback_data=f"adm_pay:{tutor_id}")],
        [InlineKeyboardButton(text="📜 Історія комісії", callback_data=f"adm_hist:{tutor_id}")],
        [InlineKeyboardButton(text="👥 Учні репетитора", callback_data=f"adm_tutor_students:{tutor_id}")],
    ]

    if is_blocked:
        keyboard.append([InlineKeyboardButton(text="✅ Розблокувати", callback_data=f"adm_unblock:{tutor_id}")])
    else:
        keyboard.append([InlineKeyboardButton(text="🚫 Заблокувати", callback_data=f"adm_block:{tutor_id}")])

    keyboard.append([InlineKeyboardButton(text="⚠️ Надіслати попередження", callback_data=f"adm_warn:{tutor_id}")])
    keyboard.append([InlineKeyboardButton(text="🗑️ Видалити репетитора", callback_data=f"adm_del_tutor:{tutor_id}")])
    keyboard.append([InlineKeyboardButton(text="🔙 До списку", callback_data="adm_tutors:0")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ===== ІСНУЮЧІ ОБРОБНИКИ (ПІДТВЕРДЖЕННЯ/ВІДХИЛЕННЯ ЗАЯВОК) =====

@tutor_router.callback_query(F.data.startswith("admin_approve_tutor"))
async def admin_approve(callback: types.CallbackQuery):
    logger.info("admin_approve called: %s from %s", callback.data, callback.from_user.id)

    try:
        user_id = int(callback.data.split(":", 1)[1])
    except Exception as e:
        logger.error("Error parsing user_id: %s", e)
        await callback.answer("Невірні дані.", show_alert=True)
        return

    if not is_admin(callback.from_user.id):
        await callback.answer("У вас немає прав для цього.", show_alert=True)
        return

    if database.db_manager is None:
        await callback.answer("Помилка підключення до БД", show_alert=True)
        return

    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
    if not tutor_data:
        await callback.answer("Репетитора не знайдено!", show_alert=True)
        return

    success = database.db_manager.approve_tutor(user_id)
    if not success:
        await callback.answer("Помилка підтвердження в БД", show_alert=True)
        return

    try:
        await callback.message.edit_reply_markup()
    except:
        pass

    approval_text = f"✅ Заявку репетитора ПІДТВЕРДЖЕНО!"
    approval_text += f"\n👤 Ім'я: {tutor_data['name']}\n📱 Telegram: @{tutor_data.get('telegram_username', 'Не вказано')}"
    approval_text += f"\n📚 Предмети: {', '.join(tutor_data.get('subjects', []))}"

    await callback.message.answer(approval_text)

    try:
        await callback.bot.send_message(
            user_id,
            "🎉 Вітаємо! Ваша анкета репетитора підтверджена!\n\n"
            "Тепер ваш профіль доступний для учнів.\n"
            "Використовуйте /menu для переходу до меню."
        )
    except Exception as e:
        logger.exception("Cannot notify tutor %s: %s", user_id, e)

    await callback.answer("Заявку репетитора підтверджено!")


@tutor_router.callback_query(F.data.startswith("admin_reject_tutor"))
async def admin_reject(callback: types.CallbackQuery):
    logger.info("admin_reject called: %s from %s", callback.data, callback.from_user.id)

    try:
        user_id = int(callback.data.split(":", 1)[1])
    except Exception as e:
        await callback.answer("Невірні дані.", show_alert=True)
        return

    if not is_admin(callback.from_user.id):
        await callback.answer("У вас немає прав для цього.", show_alert=True)
        return

    if database.db_manager is None:
        await callback.answer("Помилка підключення до БД", show_alert=True)
        return

    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
    if not tutor_data:
        await callback.answer("Репетитора не знайдено!", show_alert=True)
        return

    database.db_manager.delete_tutor(user_id)

    try:
        await callback.message.edit_reply_markup()
    except:
        pass

    rejection_text = f"❌ Заявку репетитора ВІДХИЛЕНО!"
    rejection_text += f"\n👤 Ім'я: {tutor_data['name']}"

    await callback.message.answer(rejection_text)

    try:
        await callback.bot.send_message(
            user_id,
            "😔 На жаль, ваша заявка відхилена.\n\n"
            "Можливі причини:\n"
            "• Неповна інформація\n"
            "• Невідповідність вимогам\n\n"
            "Спробуйте подати заявку знову: /start"
        )
    except Exception as e:
        logger.exception("Cannot notify tutor %s: %s", user_id, e)

    await callback.answer("Заявку репетитора відхилено!")


# ===== НОВІ ОБРОБНИКИ - АДМІН ПАНЕЛЬ =====

@tutor_router.message(Command("admin"))
async def admin_command(message: types.Message):
    """Команда /admin - вхід в адмін-панель"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас немає доступу до адмін-панелі")
        return

    await message.answer(
        "🔧 <b>Адміністративна панель</b>\n\n"
        "Оберіть дію:",
        parse_mode="HTML",
        reply_markup=build_admin_main_keyboard()
    )


@tutor_router.callback_query(F.data == "adm_main")
async def admin_main_menu(callback: types.CallbackQuery):
    """Головне меню адмін-панелі"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer(
        "🔧 <b>Адміністративна панель</b>\n\n"
        "Оберіть дію:",
        parse_mode="HTML",
        reply_markup=build_admin_main_keyboard()
    )


@tutor_router.callback_query(F.data.startswith("adm_tutors:"))
async def admin_tutors_list(callback: types.CallbackQuery):
    """Список всіх репетиторів"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    page = int(callback.data.split(":")[1])
    tutors = get_all_tutors_with_debt()

    if not tutors:
        await callback.message.answer(
            "📋 Список репетиторів порожній",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")]
            ])
        )
        return

    total = len(tutors)
    blocked = sum(1 for t in tutors if t.get('is_blocked'))
    debtors = sum(1 for t in tutors if float(t.get('total_debt', 0) or 0) >= 100)
    total_debt = sum(float(t.get('total_debt', 0) or 0) for t in tutors)

    text = (
        f"👨‍🏫 <b>Репетитори</b>\n\n"
        f"📊 Всього: {total} | 🚫 Забл.: {blocked} | 💰 Борж.: {debtors}\n"
        f"💵 Загальний борг: {total_debt:.0f} грн\n\n"
        f"<i>Натисніть для управління:</i>"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_tutors_list_keyboard(tutors, page)
    )


@tutor_router.callback_query(F.data == "adm_debtors")
async def admin_debtors_list(callback: types.CallbackQuery):
    """Список боржників"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    tutors = get_all_tutors_with_debt()
    debtors = [t for t in tutors if float(t.get('total_debt', 0) or 0) > 0]
    debtors.sort(key=lambda x: float(x.get('total_debt', 0) or 0), reverse=True)

    if not debtors:
        await callback.message.answer(
            "✅ Боржників немає!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")]
            ])
        )
        return

    total_debt = sum(float(t.get('total_debt', 0) or 0) for t in debtors)
    text = f"💰 <b>Боржники</b>\n\nЗагальний борг: {total_debt:.0f} грн\n\n"

    keyboard = []
    for tutor in debtors[:15]:
        debt = float(tutor.get('total_debt', 0) or 0)
        is_blocked = tutor.get('is_blocked', False)
        status = "🚫" if is_blocked else "🟡"
        name = tutor.get('name', 'Без імені')[:15]

        keyboard.append([InlineKeyboardButton(
            text=f"{status} {name} | {debt:.0f} грн",
            callback_data=f"adm_tutor:{tutor['user_id']}"
        )])

    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")])

    await callback.message.answer(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))


@tutor_router.callback_query(F.data == "adm_blocked")
async def admin_blocked_list(callback: types.CallbackQuery):
    """Список заблокованих"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    tutors = get_all_tutors_with_debt()
    blocked = [t for t in tutors if t.get('is_blocked')]

    if not blocked:
        await callback.message.answer(
            "✅ Заблокованих немає!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")]
            ])
        )
        return

    text = f"🚫 <b>Заблоковані</b>\n\nВсього: {len(blocked)}\n\n"

    keyboard = []
    for tutor in blocked:
        debt = float(tutor.get('total_debt', 0) or 0)
        name = tutor.get('name', 'Без імені')[:15]
        keyboard.append([InlineKeyboardButton(
            text=f"🚫 {name} | {debt:.0f} грн",
            callback_data=f"adm_tutor:{tutor['user_id']}"
        )])

    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")])

    await callback.message.answer(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))


@tutor_router.callback_query(F.data == "adm_stats")
async def admin_statistics(callback: types.CallbackQuery):
    """Статистика платформи"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            cursor.execute("SELECT COUNT(*) as cnt FROM tutors WHERE approved = 1")
            tutors_count = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM students WHERE approved = 1")
            students_count = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM lessons WHERE status = 'completed'")
            lessons_count = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM lessons WHERE status = 'scheduled'")
            scheduled_count = cursor.fetchone()['cnt']

            cursor.execute("SELECT SUM(total_debt) as debt, SUM(total_paid) as paid FROM tutor_commission")
            commission = cursor.fetchone()
            total_debt = float(commission['debt'] or 0)
            total_paid = float(commission['paid'] or 0)

            cursor.execute("SELECT COUNT(*) as cnt FROM tutor_commission WHERE is_blocked = 1")
            blocked_count = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM applications WHERE status = 'accepted'")
            active_pairs = cursor.fetchone()['cnt']

        text = (
            f"📊 <b>Статистика платформи</b>\n\n"
            f"👨‍🏫 Репетиторів: {tutors_count}\n"
            f"👨‍🎓 Учнів: {students_count}\n"
            f"🤝 Активних пар: {active_pairs}\n\n"
            f"📚 <b>Уроки:</b>\n"
            f"├ Завершено: {lessons_count}\n"
            f"└ Заплановано: {scheduled_count}\n\n"
            f"💰 <b>Комісія:</b>\n"
            f"├ Борг: {total_debt:.0f} грн\n"
            f"├ Сплачено: {total_paid:.0f} грн\n"
            f"└ Заблоковано: {blocked_count}"
        )
    except Exception as e:
        logger.error(f"Помилка статистики: {e}")
        text = "❌ Помилка отримання статистики"

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")]
        ])
    )


@tutor_router.callback_query(F.data.startswith("adm_tutor:"))
async def admin_tutor_details(callback: types.CallbackQuery):
    """Детальна інформація про репетитора"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    tutor_id = int(callback.data.split(":")[1])
    tutor = get_tutor_full_info(tutor_id)

    if not tutor:
        await callback.message.answer("❌ Репетитора не знайдено")
        return

    is_blocked = bool(tutor.get('is_blocked', False))
    debt = float(tutor.get('total_debt', 0) or 0)
    paid = float(tutor.get('total_paid', 0) or 0)
    support_req = tutor.get('support_requests', 0) or 0

    status = "🚫 Заблокований" if is_blocked else "✅ Активний"
    rating_text = f"⭐ {tutor['avg_rating']:.1f} ({tutor['reviews_count']} відг.)" if tutor[
        'avg_rating'] else "Немає відгуків"

    text = (
        f"👨‍🏫 <b>{tutor['name']}</b>\n\n"
        f"🆔 ID: <code>{tutor_id}</code>\n"
        f"📱 Telegram: @{tutor.get('telegram_username', 'Немає')}\n"
        f"📞 Телефон: {tutor.get('phone', 'Немає')}\n\n"
        f"📊 <b>Статус:</b> {status}\n"
        f"{rating_text}\n\n"
        f"👥 Учнів: {tutor['students_count']}\n"
        f"📚 Проведено уроків: {tutor['completed_lessons']}\n\n"
        f"💰 <b>Комісія:</b>\n"
        f"├ Борг: {debt:.0f} грн\n"
        f"├ Сплачено: {paid:.0f} грн\n"
        f"└ Звернень в підтримку: {support_req}/{BLOCKED_SUPPORT_LIMIT if is_blocked else '∞'}"
    )

    await callback.message.answer(text, parse_mode="HTML",
                                  reply_markup=build_tutor_admin_keyboard(tutor_id, is_blocked))


@tutor_router.callback_query(F.data.startswith("adm_msg:"))
async def admin_start_message(callback: types.CallbackQuery, state: FSMContext):
    """Почати написання повідомлення"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])

    await state.set_state(AdminStates.sending_message)
    await state.update_data(tutor_id=tutor_id)

    await callback.message.answer(
        "✉️ <b>Введіть текст повідомлення:</b>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data=f"adm_tutor:{tutor_id}")]
        ])
    )


@tutor_router.message(AdminStates.sending_message)
async def admin_send_message(message: types.Message, state: FSMContext):
    """Надіслати повідомлення"""
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    data = await state.get_data()
    tutor_id = data.get('tutor_id')

    if not tutor_id:
        await state.clear()
        return

    try:
        await message.bot.send_message(
            tutor_id,
            f"📩 <b>Повідомлення від адміністрації</b>\n\n{message.text}",
            parse_mode="HTML"
        )
        await message.answer(
            f"✅ Повідомлення надіслано!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До репетитора", callback_data=f"adm_tutor:{tutor_id}")]
            ])
        )
    except Exception as e:
        logger.error(f"Помилка: {e}")
        await message.answer("❌ Помилка надсилання")

    await state.clear()


@tutor_router.callback_query(F.data.startswith("adm_warn:"))
async def admin_warn_tutor(callback: types.CallbackQuery):
    """Надіслати попередження"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])
    tutor = get_tutor_full_info(tutor_id)
    debt = float(tutor.get('total_debt', 0) or 0) if tutor else 0

    try:
        await callback.bot.send_message(
            tutor_id,
            f"⚠️ <b>ПОПЕРЕДЖЕННЯ ВІД АДМІНІСТРАЦІЇ</b>\n\n"
            f"Ваш борг по комісії: <b>{debt:.0f} грн</b>\n\n"
            f"Будь ласка, сплатіть комісію найближчим часом.\n"
            f"У разі несплати ваш акаунт може бути заблоковано.\n\n"
            f"Для оплати зверніться в підтримку.",
            parse_mode="HTML"
        )
        await callback.message.answer(
            "✅ Попередження надіслано!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До репетитора", callback_data=f"adm_tutor:{tutor_id}")]
            ])
        )
    except Exception as e:
        logger.error(f"Помилка: {e}")
        await callback.message.answer("❌ Помилка надсилання")


@tutor_router.callback_query(F.data.startswith("adm_pay:"))
async def admin_start_payment(callback: types.CallbackQuery, state: FSMContext):
    """Почати введення оплати"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])
    tutor = get_tutor_full_info(tutor_id)
    debt = float(tutor.get('total_debt', 0) or 0) if tutor else 0

    await state.set_state(AdminStates.entering_payment)
    await state.update_data(tutor_id=tutor_id)

    await callback.message.answer(
        f"💰 <b>Запис оплати</b>\n\n"
        f"Поточний борг: {debt:.0f} грн\n\n"
        f"Введіть суму оплати:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data=f"adm_tutor:{tutor_id}")]
        ])
    )


@tutor_router.message(AdminStates.entering_payment)
async def admin_process_payment(message: types.Message, state: FSMContext):
    """Обробити оплату"""
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    data = await state.get_data()
    tutor_id = data.get('tutor_id')

    if not tutor_id:
        await state.clear()
        return

    try:
        amount = float(message.text.replace(',', '.'))

        if amount <= 0:
            await message.answer("❌ Сума має бути більше 0")
            return

        if record_payment(tutor_id, amount, message.from_user.id):
            try:
                await message.bot.send_message(
                    tutor_id,
                    f"✅ <b>Оплата зарахована!</b>\n\nСума: {amount:.0f} грн\n\nДякуємо!",
                    parse_mode="HTML"
                )
            except:
                pass

            tutor = get_tutor_full_info(tutor_id)
            new_debt = float(tutor.get('total_debt', 0) or 0) if tutor else 0
            await message.answer(
                f"✅ Оплата {amount:.0f} грн зарахована\n"
                f"Новий борг: {new_debt:.0f} грн",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 До репетитора", callback_data=f"adm_tutor:{tutor_id}")]
                ])
            )
        else:
            await message.answer("❌ Помилка запису оплати")
    except ValueError:
        await message.answer("❌ Введіть число")
        return

    await state.clear()


@tutor_router.callback_query(F.data.startswith("adm_block:"))
async def admin_block_tutor_handler(callback: types.CallbackQuery):
    """Заблокувати"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])

    if block_tutor(tutor_id):
        try:
            await callback.bot.send_message(
                tutor_id,
                f"🚫 <b>Ваш акаунт заблоковано</b>\n\n"
                f"Причина: несплачена комісія.\n\n"
                f"⚠️ Ви можете звернутись в підтримку лише <b>{BLOCKED_SUPPORT_LIMIT} рази</b>.\n"
                f"Після оплати акаунт буде розблоковано.",
                parse_mode="HTML"
            )
        except:
            pass
        await callback.message.answer(
            f"🚫 Репетитор заблокований",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До репетитора", callback_data=f"adm_tutor:{tutor_id}")]
            ])
        )
    else:
        await callback.message.answer("❌ Помилка блокування")


@tutor_router.callback_query(F.data.startswith("adm_unblock:"))
async def admin_unblock_tutor_handler(callback: types.CallbackQuery):
    """Розблокувати"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])

    if unblock_tutor(tutor_id):
        try:
            await callback.bot.send_message(
                tutor_id,
                "✅ <b>Ваш акаунт розблоковано!</b>\n\n"
                "Дякуємо за оплату! Ви знову можете користуватись сервісом.",
                parse_mode="HTML"
            )
        except:
            pass
        await callback.message.answer(
            f"✅ Репетитор розблокований",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До репетитора", callback_data=f"adm_tutor:{tutor_id}")]
            ])
        )
    else:
        await callback.message.answer("❌ Помилка розблокування")


@tutor_router.callback_query(F.data.startswith("adm_hist:"))
async def admin_commission_history(callback: types.CallbackQuery):
    """Історія комісії"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("""
                SELECT * FROM commission_history 
                WHERE tutor_id = %s ORDER BY created_at DESC LIMIT 15
            """, (tutor_id,))
            history = cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка: {e}")
        history = []

    if not history:
        await callback.message.answer(
            "📜 Історія комісії порожня",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_tutor:{tutor_id}")]
            ])
        )
        return

    text = "📜 <b>Історія комісії</b>\n\n"
    for item in history:
        date = item['created_at'].strftime('%d.%m %H:%M')
        amount = float(item['amount'])
        if item['type'] == 'charge':
            text += f"🔴 -{amount:.0f} грн | {date}\n"
        else:
            text += f"🟢 +{amount:.0f} грн | {date}\n"

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_tutor:{tutor_id}")]
        ])
    )


@tutor_router.callback_query(F.data == "adm_noop")
async def noop_handler(callback: types.CallbackQuery):
    """Пустий обробник"""
    await callback.answer()


# ===== ВИДАЛЕННЯ РЕПЕТИТОРА =====

@tutor_router.callback_query(F.data.startswith("adm_del_tutor:"))
async def admin_delete_tutor_confirm(callback: types.CallbackQuery):
    """Підтвердження видалення репетитора"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])
    tutor = get_tutor_full_info(tutor_id)

    if not tutor:
        await callback.message.answer("❌ Репетитора не знайдено")
        return

    text = (
        f"🗑️ <b>Видалення репетитора</b>\n\n"
        f"👤 {tutor['name']}\n"
        f"🆔 ID: {tutor_id}\n"
        f"👥 Учнів: {tutor['students_count']}\n"
        f"📚 Уроків: {tutor['completed_lessons']}\n\n"
        f"⚠️ <b>УВАГА!</b> Буде видалено:\n"
        f"• Профіль репетитора\n"
        f"• Всі заявки та уроки\n"
        f"• Історію комісії\n\n"
        f"Ви впевнені?"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Так, видалити", callback_data=f"adm_confirm_del:{tutor_id}"),
            InlineKeyboardButton(text="❌ Скасувати", callback_data=f"adm_tutor:{tutor_id}")
        ]
    ])

    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@tutor_router.callback_query(F.data.startswith("adm_confirm_del:"))
async def admin_delete_tutor_execute(callback: types.CallbackQuery):
    """Виконання видалення репетитора"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])
    tutor = get_tutor_full_info(tutor_id)
    tutor_name = tutor['name'] if tutor else "Невідомий"

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()

            # Видаляємо комісію
            cursor.execute("DELETE FROM commission_history WHERE tutor_id = %s", (tutor_id,))
            cursor.execute("DELETE FROM tutor_commission WHERE tutor_id = %s", (tutor_id,))

            # Видаляємо рейтинги
            cursor.execute("DELETE FROM tutor_ratings WHERE tutor_id = %s", (tutor_id,))

            # Видаляємо уроки
            cursor.execute("DELETE FROM lessons WHERE tutor_id = %s", (tutor_id,))

            # Видаляємо заявки
            cursor.execute("DELETE FROM applications WHERE tutor_id = %s", (tutor_id,))

            # Видаляємо репетитора
            cursor.execute("DELETE FROM tutors WHERE user_id = %s", (tutor_id,))

            conn.commit()

        # Сповіщаємо репетитора
        try:
            await callback.bot.send_message(
                tutor_id,
                "🗑️ <b>Ваш акаунт репетитора видалено адміністратором.</b>\n\n"
                "Якщо ви вважаєте це помилкою, зверніться в підтримку.",
                parse_mode="HTML"
            )
        except:
            pass

        await callback.message.answer(
            f"✅ Репетитора <b>{tutor_name}</b> видалено",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До списку", callback_data="adm_tutors:0")]
            ])
        )

        logger.info(f"Адмін {callback.from_user.id} видалив репетитора {tutor_id}")

    except Exception as e:
        logger.error(f"Помилка видалення репетитора: {e}")
        await callback.message.answer("❌ Помилка видалення")


# ===== УЧНІ РЕПЕТИТОРА =====

@tutor_router.callback_query(F.data.startswith("adm_tutor_students:"))
async def admin_tutor_students(callback: types.CallbackQuery):
    """Перегляд учнів репетитора"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    tutor_id = int(callback.data.split(":")[1])

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            # Отримуємо учнів репетитора
            cursor.execute("""
                SELECT s.user_id, s.name, s.telegram_username, s.grade,
                       (SELECT COUNT(*) FROM lessons WHERE student_id = s.user_id AND tutor_id = %s AND status = 'completed') as lessons_count,
                       (SELECT COUNT(*) FROM lessons WHERE student_id = s.user_id AND tutor_id = %s AND status = 'scheduled') as scheduled_count
                FROM students s
                JOIN applications a ON s.user_id = a.student_id
                WHERE a.tutor_id = %s AND a.status = 'accepted'
                ORDER BY s.name
            """, (tutor_id, tutor_id, tutor_id))
            students = cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка: {e}")
        students = []

    if not students:
        await callback.message.answer(
            "👥 У цього репетитора немає учнів",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_tutor:{tutor_id}")]
            ])
        )
        return

    text = f"👥 <b>Учні репетитора</b>\n\nВсього: {len(students)}\n\n"

    for s in students[:15]:
        username = f"@{s['telegram_username']}" if s.get('telegram_username') else "Немає"
        text += (
            f"👤 <b>{s['name']}</b>\n"
            f"   📱 {username} | 🎒 {s.get('grade', 'Н/Д')}\n"
            f"   📚 Уроків: {s['lessons_count']} | 📅 Запл.: {s['scheduled_count']}\n\n"
        )

    if len(students) > 15:
        text += f"<i>...та ще {len(students) - 15}</i>"

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_tutor:{tutor_id}")]
        ])
    )