# student/search_tutors.py - Оновлений пошук з фільтрами та рейтингом
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.filters import StateFilter
import database
from typing import List, Dict, Any
import re

logger = logging.getLogger(__name__)

search_tutors_router = Router()


class SearchTutorStates(StatesGroup):
    """Стани для пошуку репетиторів"""
    choosing_search_type = State()  # Вибір типу пошуку (по предмету чи по ціні)
    choosing_price_range = State()  # Вибір цінового діапазону
    choosing_subject = State()  # Вибір предмету
    viewing_results = State()  # Перегляд результатів
    viewing_reviews = State()  # Перегляд відгуків


# Цінові діапазони
PRICE_RANGES = [
    ("До 200 грн/год", 0, 200),
    ("200-400 грн/год", 200, 400),
    ("400-600 грн/год", 400, 600),
    ("600-800 грн/год", 600, 800),
    ("800-1000 грн/год", 800, 1000),
    ("Від 1000 грн/год", 1000, float('inf')),
]


def get_tutor_rating(tutor_id: int) -> dict:
    """Отримати рейтинг репетитора"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("""
                SELECT AVG(rating) as avg_rating, COUNT(*) as total_ratings
                FROM tutor_ratings WHERE tutor_id = %s
            """, (tutor_id,))
            result = cursor.fetchone()

            if result and result['total_ratings'] > 0:
                return {
                    'avg_rating': float(result['avg_rating']),
                    'total_ratings': result['total_ratings']
                }
            return {'avg_rating': 0, 'total_ratings': 0}
    except Exception as e:
        logger.error(f"Помилка отримання рейтингу: {e}")
        return {'avg_rating': 0, 'total_ratings': 0}


def get_tutor_reviews(tutor_id: int, limit: int = 5) -> list:
    """Отримати відгуки про репетитора"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("""
                SELECT tr.rating, tr.comment, tr.created_at, s.name as student_name
                FROM tutor_ratings tr
                JOIN students s ON tr.student_id = s.user_id
                WHERE tr.tutor_id = %s
                ORDER BY tr.created_at DESC
                LIMIT %s
            """, (tutor_id, limit))
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка отримання відгуків: {e}")
        return []


def extract_price_from_text(price_text: str) -> tuple:
    """Витягує мінімальну та максимальну ціну з тексту"""
    if not price_text:
        return None, None

    # Якщо це число - повертаємо його
    try:
        price = int(price_text)
        return price, price
    except (ValueError, TypeError):
        pass

    text = str(price_text).lower().strip()
    patterns = [
        r'(\d+)\s*-\s*(\d+)',  # "300-500"
        r'від\s+(\d+)',  # "від 300"
        r'до\s+(\d+)',  # "до 500"
        r'(\d+)',  # "300"
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            if '-' in pattern:
                return int(match.group(1)), int(match.group(2))
            elif 'від' in pattern:
                return int(match.group(1)), float('inf')
            elif 'до' in pattern:
                return 0, int(match.group(1))
            else:
                price = int(match.group(1))
                return price, price

    return None, None


def filter_tutors_by_price(tutors: List[Dict], min_price: float, max_price: float) -> List[Dict]:
    """Фільтрує репетиторів за ціновим діапазоном"""
    filtered_tutors = []

    for tutor in tutors:
        tutor_price = tutor.get('price')
        tutor_min, tutor_max = extract_price_from_text(tutor_price)

        if tutor_min is None or tutor_max is None:
            continue

        if (tutor_min <= max_price and tutor_max >= min_price):
            filtered_tutors.append(tutor)

    return filtered_tutors


def build_search_type_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору типу пошуку"""
    keyboard = [
        [InlineKeyboardButton(text="📚 Пошук за предметом", callback_data="search_type_subject")],
        [InlineKeyboardButton(text="💰 Пошук за ціною", callback_data="search_type_price")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_student_main_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_price_range_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору цінового діапазону"""
    keyboard = []

    for i, (label, min_p, max_p) in enumerate(PRICE_RANGES):
        keyboard.append([
            InlineKeyboardButton(text=label, callback_data=f"price_range:{i}")
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_subject_filter_keyboard(student_subjects: List[str]) -> InlineKeyboardMarkup:
    """Клавіатура вибору предмету для пошуку"""
    keyboard = []

    for subject in student_subjects:
        keyboard.append([
            InlineKeyboardButton(
                text=f"📚 {subject}",
                callback_data=f"search_subject:{subject}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_subject_selection_keyboard(available_subjects: List[str]) -> InlineKeyboardMarkup:
    """Клавіатура для вибору предмету після фільтрації по ціні"""
    keyboard = []

    for subject in available_subjects:
        keyboard.append([
            InlineKeyboardButton(
                text=f"📚 {subject}",
                callback_data=f"filter_subject:{subject}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔄 Змінити ціну", callback_data="search_type_price")
    ])
    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutor_card_keyboard(tutor_user_id: int, current_index: int, total: int,
                              student_id: int, has_reviews: bool = False) -> InlineKeyboardMarkup:
    """Клавіатура для картки репетитора"""
    keyboard = []

    # Навігація
    nav_row = []
    if current_index > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️", callback_data=f"tutor_prev:{current_index}"))

    nav_row.append(InlineKeyboardButton(text=f"{current_index + 1}/{total}", callback_data="tutor_count"))

    if current_index < total - 1:
        nav_row.append(InlineKeyboardButton(text="➡️", callback_data=f"tutor_next:{current_index}"))

    if nav_row:
        keyboard.append(nav_row)

    # Кнопка відгуків
    if has_reviews:
        keyboard.append([
            InlineKeyboardButton(
                text="📝 Переглянути відгуки",
                callback_data=f"view_tutor_reviews:{tutor_user_id}"
            )
        ])

    # Подати заявку
    keyboard.append([
        InlineKeyboardButton(
            text="📝 Подати заявку",
            callback_data=f"send_application:{tutor_user_id}"
        )
    ])

    keyboard.append([
        InlineKeyboardButton(text="🔍 Новий пошук", callback_data="student_find_tutor"),
        InlineKeyboardButton(text="🏠 Меню", callback_data="back_to_student_main_menu")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def format_rating_stars(rating: float) -> str:
    """Форматує рейтинг у зірочки"""
    if rating == 0:
        return "☆☆☆☆☆"

    full_stars = int(rating)
    half_star = 1 if rating - full_stars >= 0.5 else 0
    empty_stars = 5 - full_stars - half_star

    return "⭐" * full_stars + ("½" if half_star else "") + "☆" * empty_stars


def format_tutor_card(tutor: Dict, index: int, total: int, selected_subject: str = None) -> str:
    """Форматує картку репетитора з рейтингом"""
    subjects = tutor.get('subjects', [])

    # Якщо обрано конкретний предмет, показуємо тільки його
    if selected_subject and selected_subject in subjects:
        subjects_text = selected_subject
    else:
        subjects_text = ", ".join(subjects) if subjects else "Не вказано"

    services = ", ".join(tutor.get('services', [])) if tutor.get('services') else "Не вказано"

    # Отримуємо рейтинг
    tutor_id = tutor.get('user_id')
    rating_data = get_tutor_rating(tutor_id)
    avg_rating = rating_data['avg_rating']
    total_ratings = rating_data['total_ratings']

    # Форматуємо рейтинг
    if total_ratings > 0:
        stars = format_rating_stars(avg_rating)
        rating_text = f"{stars} {avg_rating:.1f} ({total_ratings} відг.)"
    else:
        rating_text = "☆☆☆☆☆ Ще немає оцінок"

    text = (
        f"👨‍🏫 <b>Репетитор {index + 1} з {total}</b>\n\n"
        f"<b>Ім'я:</b> {tutor.get('name', 'Невідомий')}\n"
        f"<b>Вік:</b> {tutor.get('age', 'Не вказано')}\n"
        f"<b>Стать:</b> {tutor.get('gender', 'Не вказано')}\n\n"
        f"⭐ <b>Рейтинг:</b> {rating_text}\n\n"
    )

    if selected_subject:
        text += f"📚 <b>Предмет:</b> {subjects_text}\n\n"
    else:
        text += f"📚 <b>Предмети:</b>\n{subjects_text}\n\n"

    text += (
        f"🛠 <b>Послуги:</b>\n{services}\n\n"
        f"💰 <b>Ціна:</b> {tutor.get('price', 'Не вказано')} грн/год\n\n"
        f"📝 <b>Про себе:</b>\n{tutor.get('bio', 'Не вказано')}\n\n"
        f"🎓 <b>Освіта:</b>\n{tutor.get('education', 'Не вказано')}\n\n"
        f"💼 <b>Досвід:</b>\n{tutor.get('experience', 'Не вказано')}\n\n"
        f"📱 <b>Контакт:</b> {tutor.get('telegram_username', 'Не вказано')}\n"
    )

    return text


@search_tutors_router.callback_query(F.data == "student_find_tutor")
async def start_tutor_search(callback: types.CallbackQuery, state: FSMContext):
    """Почати пошук репетитора"""
    await callback.answer()
    await state.clear()

    text = (
        "🔍 <b>Пошук репетитора</b>\n\n"
        "Оберіть спосіб пошуку:\n\n"
        "📚 <b>За предметом</b> - знайдіть репетитора по потрібному предмету\n"
        "💰 <b>За ціною</b> - оберіть ціновий діапазон, потім предмет"
    )

    keyboard = build_search_type_keyboard()
    await state.set_state(SearchTutorStates.choosing_search_type)
    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@search_tutors_router.callback_query(StateFilter(SearchTutorStates.choosing_search_type),
                                     F.data == "search_type_subject")
async def choose_subject_search(callback: types.CallbackQuery, state: FSMContext):
    """Пошук за предметом"""
    await callback.answer()

    user_id = callback.from_user.id
    student_data = database.db_manager.get_student_by_user_id(user_id)

    if not student_data or not student_data.get('subjects'):
        await callback.message.answer(
            "❌ У вашому профілі не вказано жодного предмету.\n"
            "Оновіть свій профіль в налаштуваннях.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⚙️ Налаштування", callback_data="student_settings")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")]
            ])
        )
        return

    student_subjects = student_data.get('subjects', [])

    text = (
        "📚 <b>Оберіть предмет для пошуку:</b>\n\n"
        "Показані предмети з вашого профілю"
    )

    keyboard = build_subject_filter_keyboard(student_subjects)
    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@search_tutors_router.callback_query(StateFilter(SearchTutorStates.choosing_search_type),
                                     F.data == "search_type_price")
async def choose_price_search(callback: types.CallbackQuery, state: FSMContext):
    """Пошук за ціною"""
    await callback.answer()

    text = (
        "💰 <b>Оберіть ціновий діапазон:</b>\n\n"
        "Після цього ви зможете обрати предмет"
    )

    keyboard = build_price_range_keyboard()
    await state.set_state(SearchTutorStates.choosing_price_range)
    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@search_tutors_router.callback_query(StateFilter(SearchTutorStates.choosing_price_range),
                                     F.data.startswith("price_range:"))
async def select_price_range(callback: types.CallbackQuery, state: FSMContext):
    """Вибір цінового діапазону"""
    await callback.answer("🔍 Шукаю репетиторів...")

    try:
        range_index = int(callback.data.split(":")[1])
        label, min_price, max_price = PRICE_RANGES[range_index]

        # Отримуємо всіх репетиторів
        all_tutors = database.db_manager.get_all_tutors()

        if not all_tutors:
            await callback.message.answer(
                "😔 На жаль, зараз немає доступних репетиторів.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")]
                ])
            )
            return

        # Фільтруємо по ціні
        filtered_tutors = filter_tutors_by_price(all_tutors, min_price, max_price)

        if not filtered_tutors:
            await callback.message.answer(
                f"😔 Не знайдено репетиторів у діапазоні <b>{label}</b>.\n\n"
                "Спробуйте інший ціновий діапазон.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔄 Інший діапазон", callback_data="search_type_price")],
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")]
                ])
            )
            return

        # Збираємо унікальні предмети з відфільтрованих репетиторів
        available_subjects = set()
        for tutor in filtered_tutors:
            for subject in tutor.get('subjects', []):
                available_subjects.add(subject)

        # Зберігаємо відфільтрованих репетиторів
        await state.update_data(
            price_filtered_tutors=filtered_tutors,
            price_range=label
        )

        text = (
            f"✅ Знайдено <b>{len(filtered_tutors)}</b> репетиторів у діапазоні <b>{label}</b>\n\n"
            f"📚 Оберіть предмет:"
        )

        keyboard = build_subject_selection_keyboard(sorted(available_subjects))
        await state.set_state(SearchTutorStates.choosing_subject)
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Error in select_price_range: {e}")
        await callback.message.answer("❌ Помилка при пошуку")


@search_tutors_router.callback_query(F.data.startswith("search_subject:"))
async def search_by_subject(callback: types.CallbackQuery, state: FSMContext):
    """Пошук репетиторів за предметом"""
    await callback.answer("🔍 Шукаю репетиторів...")

    try:
        subject = callback.data.replace("search_subject:", "")
        student_id = callback.from_user.id

        # Отримуємо всіх репетиторів
        all_tutors = database.db_manager.get_all_tutors()

        if not all_tutors:
            await callback.message.answer(
                "😔 На жаль, зараз немає доступних репетиторів.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")]
                ])
            )
            return

        # Фільтруємо по предмету
        filtered_tutors = [t for t in all_tutors if subject in t.get('subjects', [])]

        if not filtered_tutors:
            await callback.message.answer(
                f"😔 Не знайдено репетиторів з предмету <b>{subject}</b>.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="📚 Інший предмет", callback_data="search_type_subject")],
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")]
                ])
            )
            return

        # Сортуємо за рейтингом
        for tutor in filtered_tutors:
            rating_data = get_tutor_rating(tutor.get('user_id'))
            tutor['_avg_rating'] = rating_data['avg_rating']
            tutor['_total_ratings'] = rating_data['total_ratings']

        filtered_tutors.sort(key=lambda x: (x['_avg_rating'], x['_total_ratings']), reverse=True)

        # Зберігаємо результати
        await state.update_data(
            found_tutors=filtered_tutors,
            current_index=0,
            selected_subject=subject,
            student_id=student_id
        )

        await show_tutor_card(callback.message, state, 0, filtered_tutors, student_id, subject)
        await state.set_state(SearchTutorStates.viewing_results)

    except Exception as e:
        logger.error(f"Error in search_by_subject: {e}")
        await callback.message.answer("❌ Помилка при пошуку")


@search_tutors_router.callback_query(StateFilter(SearchTutorStates.choosing_subject),
                                     F.data.startswith("filter_subject:"))
async def filter_by_subject_after_price(callback: types.CallbackQuery, state: FSMContext):
    """Фільтрація по предмету після вибору ціни"""
    await callback.answer("🔍 Фільтрую...")

    try:
        subject = callback.data.replace("filter_subject:", "")
        data = await state.get_data()

        price_filtered_tutors = data.get('price_filtered_tutors', [])

        # Фільтруємо по предмету
        filtered_tutors = [t for t in price_filtered_tutors if subject in t.get('subjects', [])]

        if not filtered_tutors:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔄 Обрати інший предмет", callback_data="search_type_price")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="student_find_tutor")]
            ])

            await callback.message.answer(
                f"😔 Не знайдено репетиторів з предмету <b>{subject}</b> у обраному ціновому діапазоні.",
                parse_mode="HTML",
                reply_markup=keyboard
            )
            return

        # Сортуємо за рейтингом
        for tutor in filtered_tutors:
            rating_data = get_tutor_rating(tutor.get('user_id'))
            tutor['_avg_rating'] = rating_data['avg_rating']
            tutor['_total_ratings'] = rating_data['total_ratings']

        filtered_tutors.sort(key=lambda x: (x['_avg_rating'], x['_total_ratings']), reverse=True)

        # Зберігаємо результати
        await state.update_data(
            found_tutors=filtered_tutors,
            current_index=0,
            selected_subject=subject,
            student_id=callback.from_user.id
        )

        await show_tutor_card(callback.message, state, 0, filtered_tutors, callback.from_user.id, subject)
        await state.set_state(SearchTutorStates.viewing_results)

    except Exception as e:
        logger.error(f"Error in filter_by_subject_after_price: {e}")
        await callback.message.answer("❌ Помилка при фільтрації")


async def show_tutor_card(message: types.Message, state: FSMContext, index: int,
                          tutors: List[Dict] = None, student_id: int = None,
                          selected_subject: str = None):
    """Показує картку репетитора"""
    if tutors is None:
        data = await state.get_data()
        tutors = data.get('found_tutors', [])
        student_id = data.get('student_id')
        selected_subject = data.get('selected_subject')

    if not tutors or index >= len(tutors):
        await message.answer("❌ Репетитора не знайдено")
        return

    tutor = tutors[index]
    tutor_id = tutor.get('user_id')

    # Перевіряємо чи є відгуки
    rating_data = get_tutor_rating(tutor_id)
    has_reviews = rating_data['total_ratings'] > 0

    text = format_tutor_card(tutor, index, len(tutors), selected_subject)
    keyboard = build_tutor_card_keyboard(tutor_id, index, len(tutors), student_id, has_reviews)

    if tutor.get('photo_file_id'):
        await message.answer_photo(
            photo=tutor.get('photo_file_id'),
            caption=text,
            parse_mode="HTML",
            reply_markup=keyboard
        )
    else:
        await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


# ===== ПЕРЕГЛЯД ВІДГУКІВ =====

@search_tutors_router.callback_query(F.data.startswith("view_tutor_reviews:"))
async def view_tutor_reviews(callback: types.CallbackQuery, state: FSMContext):
    """Переглянути відгуки про репетитора"""
    await callback.answer()

    tutor_id = int(callback.data.split(":")[1])

    # Отримуємо репетитора
    tutor_data = database.db_manager.get_tutor_by_user_id(tutor_id)
    tutor_name = tutor_data.get('name', 'Репетитор') if tutor_data else 'Репетитор'

    # Отримуємо рейтинг та відгуки
    rating_data = get_tutor_rating(tutor_id)
    reviews = get_tutor_reviews(tutor_id, limit=10)

    avg_rating = rating_data['avg_rating']
    total_ratings = rating_data['total_ratings']

    text = f"📝 <b>Відгуки про {tutor_name}</b>\n\n"

    if total_ratings > 0:
        stars = format_rating_stars(avg_rating)
        text += f"⭐ <b>Загальний рейтинг:</b> {stars} {avg_rating:.1f} ({total_ratings} відг.)\n\n"
    else:
        text += "⭐ Ще немає оцінок\n\n"

    if reviews:
        text += "━━━━━━━━━━━━━━━━━━━━\n\n"
        for review in reviews:
            student_name = review.get('student_name', 'Учень')
            rating = review.get('rating', 0)
            comment = review.get('comment', '')
            date = review.get('created_at')

            stars = "⭐" * rating + "☆" * (5 - rating)
            date_str = date.strftime('%d.%m.%Y') if date else ""

            text += f"{stars}\n"
            text += f"👤 <b>{student_name}</b>"
            if date_str:
                text += f" • {date_str}"
            text += "\n"
            if comment:
                text += f"💬 {comment}\n"
            text += "\n"
    else:
        text += "📭 Поки немає відгуків з коментарями"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад до репетитора", callback_data=f"back_to_tutor_card:{tutor_id}")]
    ])

    await state.update_data(viewing_tutor_id=tutor_id)
    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@search_tutors_router.callback_query(F.data.startswith("back_to_tutor_card:"))
async def back_to_tutor_card(callback: types.CallbackQuery, state: FSMContext):
    """Повернутися до картки репетитора"""
    await callback.answer()

    data = await state.get_data()
    tutors = data.get('found_tutors', [])
    current_index = data.get('current_index', 0)
    student_id = data.get('student_id')
    selected_subject = data.get('selected_subject')

    if tutors:
        await show_tutor_card(callback.message, state, current_index, tutors, student_id, selected_subject)
        await state.set_state(SearchTutorStates.viewing_results)
    else:
        await callback.message.answer(
            "❌ Дані пошуку втрачено. Почніть новий пошук.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔍 Новий пошук", callback_data="student_find_tutor")]
            ])
        )


@search_tutors_router.callback_query(F.data.startswith("send_application:"))
async def send_application_to_tutor(callback: types.CallbackQuery, state: FSMContext):
    """Відправити заявку репетитору"""
    await callback.answer()

    try:
        tutor_id = int(callback.data.split(":")[1])
        student_id = callback.from_user.id

        from applications import application_manager

        if not application_manager:
            logger.error("application_manager is None")
            await callback.message.answer("❌ Помилка системи заявок")
            return

        # Отримуємо дані
        student_data = database.db_manager.get_student_by_user_id(student_id)
        tutor_data = database.db_manager.get_tutor_by_user_id(tutor_id)

        if not student_data or not tutor_data:
            await callback.message.answer("❌ Помилка отримання даних")
            return

        # Отримуємо вибраний предмет зі state
        data = await state.get_data()
        selected_subject = data.get('selected_subject')

        # Визначаємо предмети для заявки
        if selected_subject:
            selected_subjects = [selected_subject]
        else:
            selected_subjects = student_data.get('subjects', [])

        # Перевіряємо чи можна створити заявку
        can_create, error_message = application_manager.can_create_application(
            student_id, tutor_id, selected_subjects
        )

        if not can_create:
            await callback.message.answer(error_message, parse_mode="HTML")
            return

        # Створюємо заявку
        app_id = application_manager.create_application(
            student_id=student_id,
            tutor_id=tutor_id,
            student_data=student_data,
            tutor_data=tutor_data,
            selected_subjects=selected_subjects
        )

        if not app_id:
            await callback.message.answer("❌ Помилка створення заявки")
            return

        subjects_text = ", ".join(selected_subjects)
        await callback.message.answer(
            f"✅ <b>Заявку відправлено!</b>\n\n"
            f"Ваша заявка до репетитора <b>{tutor_data.get('name')}</b> успішно відправлена.\n"
            f"📚 Предмет(и): <b>{subjects_text}</b>\n\n"
            f"Очікуйте на повідомлення про прийняття або відхилення заявки.",
            parse_mode="HTML"
        )

        # Сповіщаємо репетитора
        try:
            notification_text = (
                f"📬 <b>Нова заявка від учня!</b>\n\n"
                f"👤 <b>Учень:</b> {student_data.get('name')}\n"
                f"📚 <b>Предмети:</b> {subjects_text}\n"
                f"🎒 <b>Клас:</b> {student_data.get('grade')}\n"
                f"📱 <b>Контакт:</b> {student_data.get('telegram_username')}\n\n"
                f"Перегляньте заявку в меню 'Заявки учнів'"
            )

            await callback.bot.send_message(tutor_id, notification_text, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Не вдалося сповістити репетитора: {e}")

        logger.info(f"Створено заявку від учня {student_id} до репетитора {tutor_id}, предмети: {selected_subjects}")

    except Exception as e:
        logger.error(f"Помилка при відправці заявки: {e}")
        await callback.message.answer("❌ Помилка при відправці заявки")


@search_tutors_router.callback_query(StateFilter(SearchTutorStates.viewing_results), F.data.startswith("tutor_"))
async def navigate_tutors(callback: types.CallbackQuery, state: FSMContext):
    """Навігація між репетиторами"""
    data = await state.get_data()
    tutors = data.get('found_tutors', [])
    student_id = data.get('student_id')
    selected_subject = data.get('selected_subject')

    if callback.data == "tutor_count":
        await callback.answer()
        return

    if callback.data.startswith("tutor_next:"):
        current_index = int(callback.data.split(":")[1])
        new_index = current_index + 1
    elif callback.data.startswith("tutor_prev:"):
        current_index = int(callback.data.split(":")[1])
        new_index = current_index - 1
    else:
        await callback.answer()
        return

    await callback.answer()
    await state.update_data(current_index=new_index)

    try:
        await callback.message.delete()
    except:
        pass

    await show_tutor_card(callback.message, state, new_index, tutors, student_id, selected_subject)


@search_tutors_router.callback_query(F.data == "back_to_student_main_menu")
async def back_to_main_menu(callback: types.CallbackQuery, state: FSMContext):
    """Повернення до головного меню"""
    await callback.answer()
    await state.clear()

    user_id = callback.from_user.id

    try:
        student_data = database.db_manager.get_student_by_user_id(user_id)
        if student_data:
            from menus import get_student_menu_text, get_student_main_menu
            text = get_student_menu_text(student_data)
            keyboard = get_student_main_menu()
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Error returning to main menu: {e}")
        await callback.message.answer("❌ Помилка при поверненні до меню")


def register_search_tutors_router(dp):
    """Реєструє роутер пошуку репетиторів"""
    dp.include_router(search_tutors_router)