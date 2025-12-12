# student/my_tutors.py - Управління репетиторами учня (виправлена версія)
import logging
from datetime import datetime
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
import database
import applications

logger = logging.getLogger(__name__)

student_tutors_router = Router()

# Глобальна змінна для менеджера уроків (для сумісності)
_lesson_manager = None


def set_lesson_manager(manager):
    """Встановити менеджер уроків (для сумісності з main.py)"""
    global _lesson_manager
    _lesson_manager = manager


def get_lesson_manager():
    """Отримати lesson_manager динамічно з правильного модуля"""
    global _lesson_manager

    # Спочатку перевіряємо глобальну змінну
    if _lesson_manager is not None:
        return _lesson_manager

    try:
        from tutor.lessons import lesson_manager
        return lesson_manager
    except ImportError:
        try:
            # Альтернативний шлях
            import sys
            if 'tutor.lessons' in sys.modules:
                return sys.modules['tutor.lessons'].lesson_manager
        except:
            pass
    return None


def get_rating_manager():
    """Отримати rating_manager динамічно"""
    try:
        from rating_system import rating_manager
        return rating_manager
    except ImportError:
        return None


def build_my_tutors_list_keyboard(tutors: list) -> InlineKeyboardMarkup:
    """Створює клавіатуру зі списком репетиторів"""
    keyboard = []

    if tutors:
        for tutor in tutors:
            tutor_name = tutor.get('tutor_name', 'Невідомий репетитор')
            tutor_id = tutor.get('tutor_id')

            keyboard.append([
                InlineKeyboardButton(
                    text=f"👨‍🏫 {tutor_name}",
                    callback_data=f"tutor_details:{tutor_id}"
                )
            ])
    else:
        keyboard.append([
            InlineKeyboardButton(
                text="📭 У вас поки немає репетиторів",
                callback_data="no_tutors"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_student_main_menu")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutor_actions_keyboard(tutor_id: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру з діями для конкретного репетитора"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="ℹ️ Інформація про репетитора",
                callback_data=f"view_tutor_info:{tutor_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="⭐ Рейтинг та відгуки",
                callback_data=f"view_tutor_rating:{tutor_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="📅 Заплановані уроки",
                callback_data=f"view_student_lessons:{tutor_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Закінчити співпрацю",
                callback_data=f"request_end_cooperation:{tutor_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="🔙 Назад до списку",
                callback_data="student_my_tutors"
            )
        ]
    ]

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_end_cooperation_keyboard(tutor_id: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру підтвердження закінчення співпраці"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="✅ Так, закінчити",
                callback_data=f"confirm_end_cooperation:{tutor_id}"
            ),
            InlineKeyboardButton(
                text="❌ Скасувати",
                callback_data=f"cancel_end_cooperation:{tutor_id}"
            )
        ]
    ]

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutor_rating_view_keyboard(tutor_id: int, has_more_reviews: bool = False) -> InlineKeyboardMarkup:
    """Створює клавіатуру для перегляду рейтингу репетитора"""
    keyboard = []

    if has_more_reviews:
        keyboard.append([
            InlineKeyboardButton(
                text="📝 Всі відгуки",
                callback_data=f"view_tutor_all_reviews:{tutor_id}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(
            text="🔙 Назад до репетитора",
            callback_data=f"tutor_details:{tutor_id}"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_reviews_pagination_keyboard(tutor_id: int, page: int, total_pages: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру пагінації для відгуків"""
    keyboard = []

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(
            text="⬅️ Попередні",
            callback_data=f"student_reviews_page:{tutor_id}:{page - 1}"
        ))
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(
            text="Наступні ➡️",
            callback_data=f"student_reviews_page:{tutor_id}:{page + 1}"
        ))

    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([
        InlineKeyboardButton(
            text="🔙 Назад до рейтингу",
            callback_data=f"view_tutor_rating:{tutor_id}"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def format_tutor_card(tutor: dict) -> str:
    """Форматує картку репетитора"""
    subjects = ", ".join(tutor.get('student_subjects', [])) if tutor.get('student_subjects') else "Не вказано"

    text = (
        f"👨‍🏫 <b>Ваш репетитор</b>\n\n"
        f"📝 <b>Ім'я:</b> {tutor.get('tutor_name', 'Невідомий')}\n"
        f"📱 <b>Telegram:</b> {tutor.get('tutor_telegram', 'Не вказано')}\n"
        f"📚 <b>Предмети, які ви вивчаєте:</b> {subjects}\n"
        f"📅 <b>Співпраця з:</b> {tutor.get('updated_at', '').strftime('%d.%m.%Y') if tutor.get('updated_at') else 'Не вказано'}\n\n"
        f"Оберіть дію:"
    )

    return text


def format_tutor_full_info(tutor_data: dict) -> str:
    """Форматує повну інформацію про репетитора"""
    subjects = ", ".join(tutor_data.get('subjects', [])) if tutor_data.get('subjects') else "Не вказано"
    services = ", ".join(tutor_data.get('services', [])) if tutor_data.get('services') else "Не вказано"

    gender_map = {
        'male': '👨 Чоловік',
        'female': '👩 Жінка',
        'other': '👤 Інше'
    }
    gender = gender_map.get(tutor_data.get('gender', ''), 'Не вказано')

    text = (
        f"👨‍🏫 <b>Детальна інформація про репетитора</b>\n\n"
        f"📝 <b>Ім'я:</b> {tutor_data.get('name', 'Невідомий')}\n"
        f"📱 <b>Telegram:</b> {tutor_data.get('telegram_username', 'Не вказано')}\n"
        f"📞 <b>Телефон:</b> {tutor_data.get('phone', 'Не вказано')}\n"
        f"🧑 <b>Стать:</b> {gender}\n"
        f"🎂 <b>Вік:</b> {tutor_data.get('age', 'Не вказано')}\n\n"

        f"📚 <b>Предмети:</b> {subjects}\n"
        f"🎯 <b>Послуги:</b> {services}\n"
        f"💰 <b>Ціна:</b> {tutor_data.get('price', 'Не вказано')} грн/год\n\n"

        f"🎓 <b>Освіта:</b>\n{tutor_data.get('education', 'Не вказано')}\n\n"
        f"💼 <b>Досвід:</b>\n{tutor_data.get('experience', 'Не вказано')}\n\n"
        f"📖 <b>Про себе:</b>\n{tutor_data.get('bio', 'Не вказано')}"
    )

    return text


def format_tutor_rating_for_student(tutor_id: int) -> tuple:
    """Форматує інформацію про рейтинг репетитора для учня"""
    rating_manager = get_rating_manager()

    if not rating_manager:
        return (
            "⭐ <b>Рейтинг:</b> Ще немає оцінок\n\n"
            "<i>Цей репетитор ще не отримав відгуків від учнів.</i>",
            False
        )

    try:
        summary = rating_manager.get_tutor_rating_summary(tutor_id)

        if not summary or summary['total_ratings'] == 0:
            return (
                "⭐ <b>Рейтинг:</b> Ще немає оцінок\n\n"
                "<i>Цей репетитор ще не отримав відгуків від учнів.</i>",
                False
            )

        avg_rating = float(summary['average_rating'])
        total = summary['total_ratings']

        # Візуалізація рейтингу
        stars_full = int(avg_rating)
        stars_half = 1 if (avg_rating - stars_full) >= 0.5 else 0
        stars_empty = 5 - stars_full - stars_half

        stars_display = "⭐" * stars_full
        if stars_half:
            stars_display += "✨"
        stars_display += "☆" * stars_empty

        text = (
            f"⭐ <b>Рейтинг репетитора</b>\n\n"
            f"{stars_display} <b>{avg_rating:.1f}</b>/5.0\n"
            f"📊 Всього оцінок: {total}\n\n"
        )

        # Розподіл оцінок
        text += "<b>Розподіл оцінок:</b>\n"
        for i in range(5, 0, -1):
            count = summary[f'rating_{i}_count']
            if count > 0:
                percentage = (count / total) * 100
                bar_length = int(percentage / 10)
                bar = "▓" * bar_length + "░" * (10 - bar_length)
                text += f"{i}⭐ {bar} {count} ({percentage:.0f}%)\n"

        # Останні відгуки
        reviews = rating_manager.get_tutor_reviews(tutor_id, limit=3)
        has_more = total > 3

        if reviews:
            text += "\n📝 <b>Останні відгуки:</b>\n\n"
            for review in reviews:
                student_name = review.get('student_name', 'Учень')
                rating = review.get('rating', 0)
                comment = review.get('comment', '')
                date = review.get('created_at')

                stars = "⭐" * rating
                date_str = date.strftime('%d.%m.%Y') if date else ""

                text += f"{stars} <b>{student_name}</b> • {date_str}\n"
                if comment:
                    if len(comment) > 100:
                        comment = comment[:100] + "..."
                    text += f"💬 {comment}\n"
                text += "\n"

        return text, has_more

    except Exception as e:
        logger.error(f"Помилка форматування рейтингу: {e}")
        return "❌ Помилка завантаження рейтингу", False


def get_accepted_tutors_for_student(student_id: int) -> list:
    """Отримати список прийнятих репетиторів для учня"""
    if not applications.application_manager:
        logger.error("ApplicationManager not initialized")
        return []

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT * FROM applications 
                WHERE student_id = %s AND status = 'accepted'
                ORDER BY updated_at DESC
            """, (student_id,))

            results = cursor.fetchall()
            for result in results:
                if result.get('student_subjects'):
                    import json
                    try:
                        result['student_subjects'] = json.loads(result['student_subjects'])
                    except:
                        result['student_subjects'] = []

            return results
    except Exception as e:
        logger.error(f"Помилка отримання прийнятих репетиторів: {e}")
        return []


@student_tutors_router.callback_query(F.data == "student_my_tutors")
async def view_my_tutors(callback: types.CallbackQuery):
    """Показати список моїх репетиторів"""
    await callback.answer()

    user_id = callback.from_user.id

    if not applications.application_manager:
        await callback.message.answer("❌ Помилка системи заявок")
        return

    try:
        tutors = get_accepted_tutors_for_student(user_id)

        text = f"👨‍🏫 <b>Мої репетитори</b>\n\n"

        if tutors:
            text += f"У вас {len(tutors)} репетиторів\n\n"
            text += "Натисніть на репетитора для перегляду деталей:"
        else:
            text += "У вас поки немає репетиторів.\n\n"
            text += "Знайдіть підходящого репетитора через меню 'Знайти репетитора'."

        keyboard = build_my_tutors_list_keyboard(tutors)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при отриманні списку репетиторів: {e}")
        await callback.message.answer("❌ Помилка при завантаженні списку репетиторів")


@student_tutors_router.callback_query(F.data.startswith("tutor_details:"))
async def show_tutor_details(callback: types.CallbackQuery):
    """Показати деталі репетитора та дії"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        tutors = get_accepted_tutors_for_student(user_id)
        tutor = None
        for t in tutors:
            if t.get('tutor_id') == tutor_id:
                tutor = t
                break

        if not tutor:
            await callback.answer("❌ Це не ваш репетитор", show_alert=True)
            return

        text = format_tutor_card(tutor)

        # Додаємо короткий рейтинг
        rating_manager = get_rating_manager()
        if rating_manager:
            try:
                summary = rating_manager.get_tutor_rating_summary(tutor_id)
                if summary and summary['total_ratings'] > 0:
                    avg_rating = float(summary['average_rating'])
                    text = text.replace("Оберіть дію:",
                                        f"⭐ <b>Рейтинг:</b> {avg_rating:.1f}/5.0 ({summary['total_ratings']} оцінок)\n\nОберіть дію:")
            except Exception as e:
                logger.error(f"Помилка додавання рейтингу до картки: {e}")

        keyboard = build_tutor_actions_keyboard(tutor_id)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при показі деталей репетитора: {e}")
        await callback.message.answer("❌ Помилка при завантаженні даних репетитора")


@student_tutors_router.callback_query(F.data.startswith("view_tutor_rating:"))
async def view_tutor_rating(callback: types.CallbackQuery):
    """Показати рейтинг та відгуки репетитора"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        tutors = get_accepted_tutors_for_student(user_id)
        tutor = None
        for t in tutors:
            if t.get('tutor_id') == tutor_id:
                tutor = t
                break

        if not tutor:
            await callback.answer("❌ Це не ваш репетитор", show_alert=True)
            return

        tutor_name = tutor.get('tutor_name', 'Репетитор')

        rating_text, has_more = format_tutor_rating_for_student(tutor_id)

        text = f"👨‍🏫 <b>{tutor_name}</b>\n\n{rating_text}"

        keyboard = build_tutor_rating_view_keyboard(tutor_id, has_more)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при перегляді рейтингу репетитора: {e}")
        await callback.message.answer("❌ Помилка при завантаженні рейтингу")


@student_tutors_router.callback_query(F.data.startswith("view_tutor_all_reviews:"))
async def view_tutor_all_reviews(callback: types.CallbackQuery):
    """Показати всі відгуки про репетитора"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])

        rating_manager = get_rating_manager()

        if not rating_manager:
            await callback.message.answer(
                "📭 <b>Відгуків поки немає</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(
                        text="🔙 Назад",
                        callback_data=f"view_tutor_rating:{tutor_id}"
                    )]
                ])
            )
            return

        reviews = rating_manager.get_tutor_reviews(tutor_id, limit=50)

        if not reviews:
            await callback.message.answer(
                "📭 <b>Відгуків поки немає</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(
                        text="🔙 Назад",
                        callback_data=f"view_tutor_rating:{tutor_id}"
                    )]
                ])
            )
            return

        await show_student_reviews_page(callback, tutor_id, reviews, 0)

    except Exception as e:
        logger.error(f"Помилка при перегляді всіх відгуків: {e}")
        await callback.message.answer("❌ Помилка при завантаженні відгуків")


@student_tutors_router.callback_query(F.data.startswith("student_reviews_page:"))
async def paginate_student_reviews(callback: types.CallbackQuery):
    """Пагінація відгуків для учня"""
    await callback.answer()

    try:
        parts = callback.data.split(":")
        tutor_id = int(parts[1])
        page = int(parts[2])

        rating_manager = get_rating_manager()

        if not rating_manager:
            await callback.message.answer("❌ Система рейтингу недоступна")
            return

        reviews = rating_manager.get_tutor_reviews(tutor_id, limit=50)
        await show_student_reviews_page(callback, tutor_id, reviews, page)

    except Exception as e:
        logger.error(f"Помилка пагінації відгуків: {e}")


async def show_student_reviews_page(callback: types.CallbackQuery, tutor_id: int, reviews: list, page: int):
    """Показати сторінку відгуків для учня"""
    per_page = 5
    total_pages = (len(reviews) + per_page - 1) // per_page

    start_idx = page * per_page
    end_idx = min(start_idx + per_page, len(reviews))
    page_reviews = reviews[start_idx:end_idx]

    text = f"📝 <b>Відгуки про репетитора</b> (сторінка {page + 1}/{total_pages})\n\n"

    for review in page_reviews:
        student_name = review.get('student_name', 'Учень')
        rating = review.get('rating', 0)
        comment = review.get('comment', '')
        date = review.get('created_at')

        stars = "⭐" * rating + "☆" * (5 - rating)
        date_str = date.strftime('%d.%m.%Y') if date else ""

        text += f"{stars}\n"
        text += f"👤 <b>{student_name}</b> • {date_str}\n"
        if comment:
            text += f"💬 {comment}\n"
        text += "\n"

    keyboard = build_reviews_pagination_keyboard(tutor_id, page, total_pages)

    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
    except:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@student_tutors_router.callback_query(F.data.startswith("view_tutor_info:"))
async def view_tutor_info(callback: types.CallbackQuery):
    """Показати повну інформацію про репетитора"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        tutors = get_accepted_tutors_for_student(user_id)
        is_my_tutor = any(t.get('tutor_id') == tutor_id for t in tutors)

        if not is_my_tutor:
            await callback.answer("❌ Це не ваш репетитор", show_alert=True)
            return

        if not database.db_manager:
            await callback.message.answer("❌ Помилка підключення до бази даних")
            return

        tutor_data = database.db_manager.get_tutor_by_user_id(tutor_id)

        if not tutor_data:
            await callback.message.answer("❌ Репетитора не знайдено")
            return

        text = format_tutor_full_info(tutor_data)

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="⭐ Рейтинг та відгуки",
                callback_data=f"view_tutor_rating:{tutor_id}"
            )],
            [InlineKeyboardButton(
                text="🔙 Назад до репетитора",
                callback_data=f"tutor_details:{tutor_id}"
            )]
        ])

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при показі інформації про репетитора: {e}")
        await callback.message.answer("❌ Помилка при завантаженні інформації")


def get_student_subjects_for_tutor(student_id: int, tutor_id: int) -> str:
    """Отримати предмети учня з заявки для конкретного репетитора"""
    try:
        if not database.db_manager:
            return "Урок"

        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT student_subjects FROM applications 
                WHERE student_id = %s AND tutor_id = %s AND status = 'accepted'
                LIMIT 1
            """, (student_id, tutor_id))
            result = cursor.fetchone()

            if result and result.get('student_subjects'):
                import json
                try:
                    subjects = json.loads(result['student_subjects'])
                    if subjects and isinstance(subjects, list):
                        return ", ".join(subjects[:2])  # Перші 2 предмети
                except:
                    pass
        return "Урок"
    except Exception as e:
        logger.error(f"Помилка отримання предметів: {e}")
        return "Урок"


@student_tutors_router.callback_query(F.data.startswith("view_student_lessons:"))
async def view_student_lessons(callback: types.CallbackQuery):
    """Показати заплановані уроки з репетитором"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        # Отримуємо lesson_manager динамічно
        lesson_manager = get_lesson_manager()

        # Отримуємо уроки
        lessons = []
        if lesson_manager:
            if hasattr(lesson_manager, 'get_lessons_for_student'):
                lessons = lesson_manager.get_lessons_for_student(user_id, tutor_id)
            elif hasattr(lesson_manager, 'get_upcoming_lessons'):
                lessons = lesson_manager.get_upcoming_lessons(tutor_id, user_id)
            elif hasattr(lesson_manager, 'get_lessons_for_student_and_tutor'):
                lessons = lesson_manager.get_lessons_for_student_and_tutor(user_id, tutor_id, status='scheduled')

        if not lessons:
            lessons = get_student_lessons_from_db(user_id, tutor_id)

        # Фільтруємо тільки майбутні уроки
        today = datetime.now().date()
        future_lessons = []
        for lesson in lessons:
            lesson_date = lesson.get('lesson_date')
            if isinstance(lesson_date, str):
                try:
                    lesson_date = datetime.strptime(lesson_date, '%Y-%m-%d').date()
                except:
                    try:
                        lesson_date = datetime.fromisoformat(lesson_date).date()
                    except:
                        lesson_date = None
            elif isinstance(lesson_date, datetime):
                lesson_date = lesson_date.date()

            if lesson_date and lesson_date >= today:
                future_lessons.append(lesson)

        if not future_lessons:
            await callback.message.answer(
                "📭 <b>Немає запланованих уроків</b>\n\n"
                "Репетитор ще не запланував уроків з вами.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(
                        text="🔙 Назад",
                        callback_data=f"tutor_details:{tutor_id}"
                    )]
                ])
            )
            return

        text = f"📅 <b>Заплановані уроки</b>\n\n"

        keyboard_buttons = []

        for lesson in future_lessons[:10]:
            # Отримуємо дату
            lesson_date = lesson.get('lesson_date')
            lesson_time = lesson.get('lesson_time')

            # Форматуємо дату
            if isinstance(lesson_date, str):
                try:
                    lesson_date = datetime.strptime(lesson_date, '%Y-%m-%d')
                except:
                    try:
                        lesson_date = datetime.fromisoformat(lesson_date)
                    except:
                        lesson_date = None

            # Форматуємо час
            time_str = ""
            if lesson_time:
                if hasattr(lesson_time, 'strftime'):
                    time_str = lesson_time.strftime('%H:%M')
                elif isinstance(lesson_time, str):
                    time_str = lesson_time[:5] if len(lesson_time) >= 5 else lesson_time
                else:
                    # timedelta
                    try:
                        total_seconds = int(lesson_time.total_seconds())
                        hours = total_seconds // 3600
                        minutes = (total_seconds % 3600) // 60
                        time_str = f"{hours:02d}:{minutes:02d}"
                    except:
                        time_str = str(lesson_time)

            if lesson_date:
                if time_str:
                    date_str = f"{lesson_date.strftime('%d.%m')} о {time_str}"
                else:
                    date_str = lesson_date.strftime('%d.%m')
            else:
                date_str = "Дата не вказана"

            # Отримуємо предмет
            subject = lesson.get('subject') or lesson.get('subjects') or lesson.get('topic') or ""
            if not subject or subject.strip() == "":
                # Якщо предмет не вказаний - беремо з заявки
                subject = get_student_subjects_for_tutor(user_id, tutor_id)

            keyboard_buttons.append([
                InlineKeyboardButton(
                    text=f"📚 {subject} - {date_str}",
                    callback_data=f"view_student_lesson:{lesson['id']}"
                )
            ])

        keyboard_buttons.append([
            InlineKeyboardButton(
                text="🔙 Назад до репетитора",
                callback_data=f"tutor_details:{tutor_id}"
            )
        ])

        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при отриманні уроків: {e}")
        await callback.message.answer("❌ Помилка при завантаженні уроків")


def get_student_lessons_from_db(student_id: int, tutor_id: int) -> list:
    """Отримати майбутні уроки учня напряму з БД"""
    try:
        if not database.db_manager:
            return []

        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)

            # Отримуємо тільки майбутні уроки (дата >= сьогодні)
            query = """
                SELECT * FROM lessons 
                WHERE student_id = %s AND tutor_id = %s 
                AND status = 'scheduled'
                AND lesson_date >= CURDATE()
                ORDER BY lesson_date, lesson_time
                LIMIT 20
            """
            cursor.execute(query, (student_id, tutor_id))
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка отримання уроків з БД: {e}")
        return []


@student_tutors_router.callback_query(F.data.startswith("view_student_lesson:"))
async def view_student_lesson_details(callback: types.CallbackQuery):
    """Показати деталі конкретного уроку"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        lesson_manager = get_lesson_manager()

        lesson = None
        if lesson_manager and hasattr(lesson_manager, 'get_lesson_by_id'):
            lesson = lesson_manager.get_lesson_by_id(lesson_id)
        else:
            lesson = get_lesson_by_id_from_db(lesson_id)

        if not lesson:
            await callback.message.answer("❌ Урок не знайдено")
            return

        if lesson['student_id'] != callback.from_user.id:
            await callback.answer("❌ У вас немає доступу до цього уроку", show_alert=True)
            return

        # Форматуємо дату
        lesson_date = lesson.get('lesson_date')
        lesson_time = lesson.get('lesson_time')

        if isinstance(lesson_date, str):
            try:
                lesson_date = datetime.strptime(lesson_date, '%Y-%m-%d')
            except:
                try:
                    lesson_date = datetime.fromisoformat(lesson_date)
                except:
                    lesson_date = None

        # Форматуємо час
        time_str = ""
        if lesson_time:
            if hasattr(lesson_time, 'strftime'):
                time_str = lesson_time.strftime('%H:%M')
            elif isinstance(lesson_time, str):
                time_str = lesson_time[:5] if len(lesson_time) >= 5 else lesson_time
            else:
                # timedelta
                try:
                    total_seconds = int(lesson_time.total_seconds())
                    hours = total_seconds // 3600
                    minutes = (total_seconds % 3600) // 60
                    time_str = f"{hours:02d}:{minutes:02d}"
                except:
                    time_str = str(lesson_time)

        if lesson_date:
            if time_str:
                date_str = f"{lesson_date.strftime('%d.%m.%Y')} о {time_str}"
            else:
                date_str = lesson_date.strftime('%d.%m.%Y')
        else:
            date_str = "Дата не вказана"

        status_map = {
            'scheduled': '📅 Заплановано',
            'completed': '✅ Проведено',
            'cancelled': '❌ Скасовано',
            'pending_confirmation': '⏳ Очікує підтвердження'
        }
        status = status_map.get(lesson.get('status', 'scheduled'), '❓ Невідомо')

        # Отримуємо предмет
        subject = lesson.get('subject') or lesson.get('subjects') or lesson.get('topic') or ""
        if not subject or subject.strip() == "":
            # Якщо предмет не вказаний - беремо з заявки
            subject = get_student_subjects_for_tutor(callback.from_user.id, lesson['tutor_id'])

        text = (
            f"📚 <b>Деталі уроку</b>\n\n"
            f"📖 <b>Предмет:</b> {subject}\n"
            f"📅 <b>Дата та час:</b> {date_str}\n"
            f"⏱ <b>Тривалість:</b> {lesson.get('duration', 60)} хв\n"
            f"📊 <b>Статус:</b> {status}\n"
        )

        if lesson.get('description'):
            text += f"📝 <b>Опис:</b> {lesson['description']}\n"

        if lesson.get('notes'):
            text += f"💬 <b>Примітки:</b> {lesson['notes']}\n"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="🔙 Назад до уроків",
                callback_data=f"view_student_lessons:{lesson['tutor_id']}"
            )]
        ])

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при перегляді деталей уроку: {e}")
        await callback.message.answer("❌ Помилка при завантаженні деталей уроку")


def get_lesson_by_id_from_db(lesson_id: int) -> dict:
    """Отримати урок за ID напряму з БД"""
    try:
        if not database.db_manager:
            return None

        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM lessons WHERE id = %s", (lesson_id,))
            return cursor.fetchone()
    except Exception as e:
        logger.error(f"Помилка отримання уроку з БД: {e}")
        return None


@student_tutors_router.callback_query(F.data.startswith("request_end_cooperation:"))
async def request_end_cooperation(callback: types.CallbackQuery):
    """Запит на закінчення співпраці з репетитором"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        tutors = get_accepted_tutors_for_student(user_id)
        tutor = None
        for t in tutors:
            if t.get('tutor_id') == tutor_id:
                tutor = t
                break

        if not tutor:
            await callback.answer("❌ Це не ваш репетитор", show_alert=True)
            return

        text = (
            f"⚠️ <b>Підтвердження закінчення співпраці</b>\n\n"
            f"Ви дійсно хочете закінчити співпрацю з репетитором:\n"
            f"👨‍🏫 <b>{tutor.get('tutor_name', 'Невідомий')}</b>?\n\n"
            f"Ця дія скасує всі заплановані уроки та видалить зв'язок з репетитором."
        )

        keyboard = build_end_cooperation_keyboard(tutor_id)

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при запиті на закінчення співпраці: {e}")
        await callback.message.answer("❌ Помилка при обробці запиту")


@student_tutors_router.callback_query(F.data.startswith("confirm_end_cooperation:"))
async def confirm_end_cooperation(callback: types.CallbackQuery):
    """Підтвердження закінчення співпраці"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        user_id = callback.from_user.id

        if not applications.application_manager:
            await callback.message.answer("❌ Помилка системи заявок")
            return

        tutors = get_accepted_tutors_for_student(user_id)
        tutor = None
        application_id = None
        for t in tutors:
            if t.get('tutor_id') == tutor_id:
                tutor = t
                application_id = t.get('id')
                break

        if not tutor or not application_id:
            await callback.answer("❌ Репетитора не знайдено", show_alert=True)
            return

        success = applications.application_manager.update_application_status(application_id, 'rejected')

        if not success:
            await callback.message.answer("❌ Помилка при закінченні співпраці")
            return

        await callback.message.answer(
            f"✅ Співпрацю з репетитором <b>{tutor.get('tutor_name', 'Невідомий')}</b> завершено.\n\n"
            f"Повертаємось до списку репетиторів...",
            parse_mode="HTML"
        )

        try:
            await callback.bot.send_message(
                tutor_id,
                f"ℹ️ Учень <b>{tutor.get('student_name', 'Невідомий')}</b> завершив співпрацю з вами.\n\n"
                f"Заплановані уроки були скасовані.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити репетитора {tutor_id}: {e}")

        logger.info(f"Учень {user_id} завершив співпрацю з репетитором {tutor_id} (заявка #{application_id})")

        await view_my_tutors(callback)

    except Exception as e:
        logger.error(f"Помилка при закінченні співпраці: {e}")
        await callback.message.answer("❌ Помилка при закінченні співпраці")


@student_tutors_router.callback_query(F.data.startswith("cancel_end_cooperation:"))
async def cancel_end_cooperation(callback: types.CallbackQuery):
    """Скасування закінчення співпраці"""
    await callback.answer("Закінчення співпраці скасовано")

    try:
        tutor_id = int(callback.data.split(":")[1])
        callback.data = f"tutor_details:{tutor_id}"
        await show_tutor_details(callback)

    except Exception as e:
        logger.error(f"Помилка при скасуванні: {e}")
        await view_my_tutors(callback)


@student_tutors_router.callback_query(F.data == "no_tutors")
async def no_tutors_handler(callback: types.CallbackQuery):
    """Обробник для порожнього списку репетиторів"""
    await callback.answer("У вас поки немає репетиторів", show_alert=True)


@student_tutors_router.callback_query(F.data == "back_to_student_main_menu")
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


def register_student_tutors_router(dp):
    """Реєструє роутер репетиторів учня"""
    dp.include_router(student_tutors_router)