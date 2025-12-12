# tutor/rating_view.py - Перегляд рейтингу для репетитора (виправлена версія)
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import database

logger = logging.getLogger(__name__)

tutor_rating_router = Router()


def get_rating_manager():
    """Отримати rating_manager динамічно"""
    try:
        from rating_system import rating_manager
        return rating_manager
    except ImportError:
        return None


def get_format_functions():
    """Отримати функції форматування динамічно"""
    try:
        from rating_system import format_tutor_rating_info, format_tutor_reviews
        return format_tutor_rating_info, format_tutor_reviews
    except ImportError:
        return None, None


def build_tutor_rating_menu(tutor_id: int, has_reviews: bool = False) -> InlineKeyboardMarkup:
    """Створює клавіатуру для меню рейтингу репетитора"""
    keyboard = []

    if has_reviews:
        keyboard.append([
            InlineKeyboardButton(
                text="📝 Всі відгуки",
                callback_data="tutor_all_reviews"
            )
        ])
        keyboard.append([
            InlineKeyboardButton(
                text="📊 Детальна статистика",
                callback_data="tutor_rating_stats"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_tutor_menu")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_reviews_pagination_keyboard(page: int, total_pages: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру пагінації для відгуків"""
    keyboard = []

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(
            text="⬅️ Попередні",
            callback_data=f"tutor_reviews_page:{page - 1}"
        ))
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(
            text="Наступні ➡️",
            callback_data=f"tutor_reviews_page:{page + 1}"
        ))

    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад до рейтингу", callback_data="tutor_rating")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@tutor_rating_router.callback_query(F.data == "tutor_rating")
async def view_tutor_rating(callback: types.CallbackQuery):
    """Показати рейтинг та відгуки репетитору"""
    await callback.answer()

    tutor_id = callback.from_user.id

    # Отримуємо rating_manager динамічно
    rating_manager = get_rating_manager()
    format_tutor_rating_info, format_tutor_reviews = get_format_functions()

    if not rating_manager:
        await callback.message.answer(
            "⭐ <b>Рейтинг та відгуки</b>\n\n"
            "📭 Ще немає оцінок\n\n"
            "Продовжуйте проводити уроки, щоб отримати перші відгуки!",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад до меню", callback_data="back_to_tutor_menu")]
            ])
        )
        return

    try:
        # Отримуємо інформацію про рейтинг
        rating_info = format_tutor_rating_info(tutor_id) if format_tutor_rating_info else ""
        reviews_info = format_tutor_reviews(tutor_id, limit=3) if format_tutor_reviews else ""

        # Перевіряємо чи є відгуки
        summary = rating_manager.get_tutor_rating_summary(tutor_id)
        has_reviews = summary and summary['total_ratings'] > 0

        if not rating_info:
            rating_info = (
                "⭐ <b>Рейтинг:</b> Ще немає оцінок\n\n"
                "💡 <i>Продовжуйте проводити уроки, щоб отримати перші відгуки!</i>\n\n"
                "📌 <b>Як це працює:</b>\n"
                "• Після кожного уроку учень може залишити відгук\n"
                "• Рейтинг формується на основі оцінок від 1 до 5 зірок\n"
                "• Високий рейтинг допомагає залучати нових учнів"
            )

        text = f"📊 <b>Ваш рейтинг та відгуки</b>\n\n{rating_info}"

        if reviews_info:
            text += reviews_info
            if has_reviews and summary['total_ratings'] > 3:
                text += f"\n<i>Показано 3 з {summary['total_ratings']} відгуків</i>"

        keyboard = build_tutor_rating_menu(tutor_id, has_reviews)
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при перегляді рейтингу: {e}")
        await callback.message.answer("❌ Помилка при завантаженні рейтингу")


@tutor_rating_router.callback_query(F.data == "tutor_all_reviews")
async def view_all_reviews(callback: types.CallbackQuery):
    """Показати всі відгуки репетитора"""
    await callback.answer()

    tutor_id = callback.from_user.id
    rating_manager = get_rating_manager()

    if not rating_manager:
        await callback.message.answer(
            "📭 <b>У вас поки немає відгуків</b>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_rating")]
            ])
        )
        return

    try:
        reviews = rating_manager.get_tutor_reviews(tutor_id, limit=50)

        if not reviews:
            await callback.message.answer(
                "📭 <b>У вас поки немає відгуків</b>\n\n"
                "Відгуки з'являться після того, як учні оцінять ваші уроки.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_rating")]
                ])
            )
            return

        await show_reviews_page(callback, reviews, 0)

    except Exception as e:
        logger.error(f"Помилка при перегляді всіх відгуків: {e}")
        await callback.message.answer("❌ Помилка при завантаженні відгуків")


@tutor_rating_router.callback_query(F.data.startswith("tutor_reviews_page:"))
async def paginate_reviews(callback: types.CallbackQuery):
    """Пагінація відгуків"""
    await callback.answer()

    tutor_id = callback.from_user.id
    page = int(callback.data.split(":")[1])
    rating_manager = get_rating_manager()

    if not rating_manager:
        await callback.message.answer("❌ Система рейтингу недоступна")
        return

    try:
        reviews = rating_manager.get_tutor_reviews(tutor_id, limit=50)
        await show_reviews_page(callback, reviews, page)
    except Exception as e:
        logger.error(f"Помилка пагінації відгуків: {e}")


async def show_reviews_page(callback: types.CallbackQuery, reviews: list, page: int):
    """Показати сторінку відгуків"""
    per_page = 5
    total_pages = (len(reviews) + per_page - 1) // per_page

    start_idx = page * per_page
    end_idx = min(start_idx + per_page, len(reviews))
    page_reviews = reviews[start_idx:end_idx]

    text = f"📝 <b>Ваші відгуки</b> (сторінка {page + 1}/{total_pages})\n\n"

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

    keyboard = build_reviews_pagination_keyboard(page, total_pages)

    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
    except:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@tutor_rating_router.callback_query(F.data == "tutor_rating_stats")
async def view_rating_stats(callback: types.CallbackQuery):
    """Показати детальну статистику рейтингу"""
    await callback.answer()

    tutor_id = callback.from_user.id
    rating_manager = get_rating_manager()

    if not rating_manager:
        await callback.message.answer(
            "📊 <b>Статистика недоступна</b>\n\n"
            "Статистика з'явиться після отримання перших відгуків.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_rating")]
            ])
        )
        return

    try:
        summary = rating_manager.get_tutor_rating_summary(tutor_id)

        if not summary or summary['total_ratings'] == 0:
            await callback.message.answer(
                "📊 <b>Статистика недоступна</b>\n\n"
                "Статистика з'явиться після отримання перших відгуків.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_rating")]
                ])
            )
            return

        avg_rating = float(summary['average_rating'])
        total = summary['total_ratings']

        text = f"📊 <b>Детальна статистика рейтингу</b>\n\n"
        text += f"⭐ <b>Середній рейтинг:</b> {avg_rating:.2f}/5.0\n"
        text += f"📈 <b>Всього оцінок:</b> {total}\n\n"

        # Графік розподілу оцінок
        text += "<b>📉 Розподіл оцінок:</b>\n\n"

        max_count = max(summary[f'rating_{i}_count'] for i in range(1, 6))

        for i in range(5, 0, -1):
            count = summary[f'rating_{i}_count']
            percentage = (count / total * 100) if total > 0 else 0

            if max_count > 0:
                bar_length = int((count / max_count) * 10)
            else:
                bar_length = 0
            bar = "█" * bar_length + "░" * (10 - bar_length)

            text += f"{'⭐' * i}{'☆' * (5 - i)} {bar} {count} ({percentage:.0f}%)\n"

        # Аналіз
        text += "\n<b>📋 Аналіз:</b>\n"

        if avg_rating >= 4.5:
            text += "🏆 Відмінний рейтинг! Ви в топі репетиторів."
        elif avg_rating >= 4.0:
            text += "👍 Дуже добрий рейтинг. Учні задоволені вашими уроками."
        elif avg_rating >= 3.5:
            text += "📈 Хороший рейтинг. Є потенціал для покращення."
        elif avg_rating >= 3.0:
            text += "💡 Середній рейтинг. Зверніть увагу на відгуки учнів."
        else:
            text += "⚠️ Рейтинг потребує уваги. Проаналізуйте відгуки."

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 Переглянути відгуки", callback_data="tutor_all_reviews")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_rating")]
        ])

        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка при перегляді статистики: {e}")
        await callback.message.answer("❌ Помилка при завантаженні статистики")


@tutor_rating_router.callback_query(F.data == "back_to_tutor_menu")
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

            menu_text = get_tutor_menu_text(tutor_data)

            # Додаємо інформацію про рейтинг
            rating_manager = get_rating_manager()
            if rating_manager:
                summary = rating_manager.get_tutor_rating_summary(user_id)
                if summary and summary['total_ratings'] > 0:
                    avg_rating = float(summary['average_rating'])
                    menu_text += f"\n⭐ Ваш рейтинг: {avg_rating:.1f}/5.0 ({summary['total_ratings']} оцінок)"

            keyboard = get_tutor_main_menu()
            await callback.message.answer(menu_text, parse_mode="HTML", reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Помилка при поверненні до меню: {e}")
        await callback.message.answer("❌ Помилка при поверненні до меню")


def register_tutor_rating_router(dp):
    """Реєструє роутер перегляду рейтингу"""
    dp.include_router(tutor_rating_router)