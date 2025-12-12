# tutor/lessons.py - ОНОВЛЕНА ВЕРСІЯ з текстовим вводом часу
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import database
from applications import application_manager
import asyncio
import json
import mysql.connector
import re

logger = logging.getLogger(__name__)

lessons_router = Router()


class LessonStates(StatesGroup):
    """Стани для планування уроків"""
    select_date = State()
    select_time = State()  # Текстовий ввід часу
    select_duration = State()
    add_description = State()
    confirm_lesson = State()


class LessonManager:
    """Менеджер для роботи з уроками"""

    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._init_lessons_table()

    def _init_lessons_table(self):
        """Ініціалізація таблиці уроків"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute("SHOW TABLES LIKE 'lessons'")
                table_exists = cursor.fetchone()

                if table_exists:
                    cursor.execute("SHOW COLUMNS FROM lessons")
                    columns_info = cursor.fetchall()
                    existing_columns = {col[0]: col for col in columns_info}

                    columns_to_fix = {
                        'time_slot': "ALTER TABLE lessons MODIFY COLUMN time_slot VARCHAR(10) DEFAULT '00:00'",
                        'day_of_week': "ALTER TABLE lessons MODIFY COLUMN day_of_week VARCHAR(20) DEFAULT 'Monday'",
                        'is_recurring': "ALTER TABLE lessons MODIFY COLUMN is_recurring BOOLEAN DEFAULT FALSE",
                        'duration_minutes': "ALTER TABLE lessons MODIFY COLUMN duration_minutes INT DEFAULT 60"
                    }

                    for col_name, alter_query in columns_to_fix.items():
                        if col_name in existing_columns:
                            col_info = existing_columns[col_name]
                            is_nullable = col_info[2]
                            default_value = col_info[4]
                            if is_nullable == 'NO' and default_value is None:
                                try:
                                    cursor.execute(alter_query)
                                    conn.commit()
                                except mysql.connector.Error:
                                    pass

                    new_columns = {
                        'lesson_date': "ALTER TABLE lessons ADD COLUMN lesson_date DATE DEFAULT (CURRENT_DATE)",
                        'lesson_time': "ALTER TABLE lessons ADD COLUMN lesson_time TIME DEFAULT '12:00:00'",
                        'tutor_name': "ALTER TABLE lessons ADD COLUMN tutor_name VARCHAR(255) DEFAULT ''",
                        'student_name': "ALTER TABLE lessons ADD COLUMN student_name VARCHAR(255) DEFAULT ''",
                        'duration': "ALTER TABLE lessons ADD COLUMN duration INT DEFAULT 60",
                        'description': "ALTER TABLE lessons ADD COLUMN description TEXT DEFAULT NULL",
                        'status': "ALTER TABLE lessons ADD COLUMN status VARCHAR(20) DEFAULT 'scheduled'",
                        'is_trial': "ALTER TABLE lessons ADD COLUMN is_trial BOOLEAN DEFAULT FALSE"
                    }

                    for col_name, add_query in new_columns.items():
                        if col_name not in existing_columns:
                            try:
                                cursor.execute(add_query)
                                conn.commit()
                            except mysql.connector.Error:
                                pass
                else:
                    cursor.execute("""
                    CREATE TABLE lessons (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        tutor_id BIGINT NOT NULL,
                        student_id BIGINT NOT NULL,
                        tutor_name VARCHAR(255) DEFAULT '',
                        student_name VARCHAR(255) DEFAULT '',
                        subject VARCHAR(255) DEFAULT '',
                        lesson_date DATE NOT NULL,
                        lesson_time TIME NOT NULL,
                        day_of_week VARCHAR(20) DEFAULT 'Monday',
                        time_slot VARCHAR(10) DEFAULT '00:00',
                        duration INT DEFAULT 60,
                        duration_minutes INT DEFAULT 60,
                        is_recurring BOOLEAN DEFAULT FALSE,
                        description TEXT DEFAULT NULL,
                        notes TEXT DEFAULT NULL,
                        status VARCHAR(20) DEFAULT 'scheduled',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        INDEX idx_tutor_id (tutor_id),
                        INDEX idx_student_id (student_id),
                        INDEX idx_lesson_date (lesson_date),
                        INDEX idx_status (status)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                    """)
                    conn.commit()

        except Exception as e:
            logger.error(f"Помилка при ініціалізації таблиці lessons: {e}")

    def create_lesson(self, tutor_id: int, student_id: int,
                      tutor_name: str, student_name: str,
                      lesson_date: str, lesson_time: str,
                      duration: int, subject: str = None,
                      description: str = None, is_trial: bool = False) -> Optional[int]:
        """Створити новий урок"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute("SHOW COLUMNS FROM lessons")
                columns_info = cursor.fetchall()
                columns_dict = {col[0]: {'type': col[1], 'null': col[2], 'default': col[4]} for col in columns_info}

                lesson_date_obj = datetime.strptime(lesson_date, '%Y-%m-%d')
                day_of_week = lesson_date_obj.strftime('%A')

                if 'lesson_date' in columns_dict and 'lesson_time' in columns_dict:
                    cursor.execute("""
                        SELECT id FROM lessons 
                        WHERE tutor_id = %s 
                        AND lesson_date = %s 
                        AND lesson_time = %s 
                        AND status = 'scheduled'
                    """, (tutor_id, lesson_date, lesson_time))

                    if cursor.fetchone():
                        return None

                insert_columns = []
                insert_values = []

                values_map = {
                    'tutor_id': tutor_id,
                    'student_id': student_id,
                    'tutor_name': tutor_name or '',
                    'student_name': student_name or '',
                    'subject': subject or '',
                    'lesson_date': lesson_date,
                    'lesson_time': lesson_time,
                    'day_of_week': day_of_week,
                    'time_slot': lesson_time[:5] if lesson_time else '00:00',
                    'duration': duration,
                    'duration_minutes': duration,
                    'is_recurring': False,
                    'is_trial': is_trial,
                    'description': description or '',
                    'notes': description or '',
                    'status': 'scheduled'
                }

                for col_name, value in values_map.items():
                    if col_name in columns_dict:
                        col_info = columns_dict[col_name]
                        if col_info['null'] == 'NO' and col_info['default'] is None and value is None:
                            if 'INT' in col_info['type']:
                                value = 0
                            elif 'VARCHAR' in col_info['type']:
                                value = ''
                            elif 'BOOLEAN' in col_info['type']:
                                value = False

                        insert_columns.append(col_name)
                        insert_values.append(value)

                if not insert_columns:
                    return None

                columns_str = ', '.join(insert_columns)
                placeholders = ', '.join(['%s'] * len(insert_columns))
                query = f"INSERT INTO lessons ({columns_str}) VALUES ({placeholders})"

                cursor.execute(query, tuple(insert_values))
                conn.commit()

                return cursor.lastrowid

        except Exception as e:
            logger.error(f"Помилка створення уроку: {e}")
            return None

    def get_tutor_lessons(self, tutor_id: int, status: str = None) -> List[Dict]:
        """Отримати уроки репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                if status:
                    query = "SELECT * FROM lessons WHERE tutor_id = %s AND status = %s"
                    params = (tutor_id, status)
                else:
                    query = "SELECT * FROM lessons WHERE tutor_id = %s"
                    params = (tutor_id,)

                cursor.execute("SHOW COLUMNS FROM lessons")
                columns = [col[0] for col in cursor.fetchall()]

                if 'lesson_date' in columns and 'lesson_time' in columns:
                    query += " ORDER BY lesson_date DESC, lesson_time DESC"

                query += " LIMIT 50"
                cursor.execute(query, params)
                return cursor.fetchall()

        except Exception as e:
            logger.error(f"Помилка отримання уроків: {e}")
            return []

    def get_upcoming_lessons(self, tutor_id: int, student_id: int = None) -> List[Dict]:
        """Отримати майбутні уроки"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                cursor.execute("SHOW COLUMNS FROM lessons LIKE 'lesson_date'")
                has_lesson_date = cursor.fetchone()

                if not has_lesson_date:
                    if student_id:
                        query = """
                        SELECT * FROM lessons 
                        WHERE tutor_id = %s AND student_id = %s AND status = 'scheduled'
                        ORDER BY created_at DESC LIMIT 10
                        """
                        params = (tutor_id, student_id)
                    else:
                        query = """
                        SELECT * FROM lessons 
                        WHERE tutor_id = %s AND status = 'scheduled'
                        ORDER BY created_at DESC LIMIT 10
                        """
                        params = (tutor_id,)
                else:
                    today = datetime.now().date()

                    if student_id:
                        query = """
                        SELECT * FROM lessons 
                        WHERE tutor_id = %s AND student_id = %s 
                        AND lesson_date >= %s AND status = 'scheduled'
                        ORDER BY lesson_date, lesson_time
                        LIMIT 10
                        """
                        params = (tutor_id, student_id, today)
                    else:
                        query = """
                        SELECT * FROM lessons 
                        WHERE tutor_id = %s 
                        AND lesson_date >= %s AND status = 'scheduled'
                        ORDER BY lesson_date, lesson_time
                        LIMIT 10
                        """
                        params = (tutor_id, today)

                cursor.execute(query, params)
                return cursor.fetchall()

        except Exception as e:
            logger.error(f"Помилка отримання майбутніх уроків: {e}")
            return []

    def get_past_lessons(self, tutor_id: int, student_id: int = None, limit: int = 20) -> List[Dict]:
        """Отримати минулі/завершені уроки"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                today = datetime.now().date()

                if student_id:
                    query = """
                    SELECT * FROM lessons 
                    WHERE tutor_id = %s AND student_id = %s 
                    AND (status IN ('completed', 'cancelled', 'pending_confirmation')
                         OR (status = 'scheduled' AND lesson_date < %s))
                    ORDER BY lesson_date DESC, lesson_time DESC
                    LIMIT %s
                    """
                    params = (tutor_id, student_id, today, limit)
                else:
                    query = """
                    SELECT * FROM lessons 
                    WHERE tutor_id = %s 
                    AND (status IN ('completed', 'cancelled', 'pending_confirmation')
                         OR (status = 'scheduled' AND lesson_date < %s))
                    ORDER BY lesson_date DESC, lesson_time DESC
                    LIMIT %s
                    """
                    params = (tutor_id, today, limit)

                cursor.execute(query, params)
                return cursor.fetchall()

        except Exception as e:
            logger.error(f"Помилка отримання минулих уроків: {e}")
            return []

    def update_lesson_status(self, lesson_id: int, status: str) -> bool:
        """Оновити статус уроку"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute("""
                    UPDATE lessons 
                    SET status = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                """, (status, lesson_id))

                conn.commit()
                return cursor.rowcount > 0

        except Exception as e:
            logger.error(f"Помилка оновлення статусу: {e}")
            return False

    def get_lesson_by_id(self, lesson_id: int) -> Optional[Dict]:
        """Отримати урок за ID"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM lessons WHERE id = %s", (lesson_id,))
                return cursor.fetchone()
        except Exception as e:
            logger.error(f"Помилка отримання уроку: {e}")
            return None

    def has_trial_lesson(self, tutor_id: int, student_id: int) -> bool:
        """Перевірити чи був пробний урок між репетитором та учнем"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT COUNT(*) FROM lessons 
                    WHERE tutor_id = %s AND student_id = %s 
                    AND is_trial = TRUE
                """, (tutor_id, student_id))
                count = cursor.fetchone()[0]
                return count > 0
        except Exception as e:
            logger.error(f"Помилка перевірки пробного уроку: {e}")
            return False

    def get_completed_lessons_for_tutor(self, tutor_id: int, student_id: int = None, limit: int = 20) -> List[Dict]:
        """Отримати завершені уроки репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                if student_id:
                    query = """
                    SELECT * FROM lessons 
                    WHERE tutor_id = %s AND student_id = %s 
                    AND status IN ('completed', 'pending_confirmation')
                    ORDER BY lesson_date DESC, lesson_time DESC
                    LIMIT %s
                    """
                    params = (tutor_id, student_id, limit)
                else:
                    query = """
                    SELECT * FROM lessons 
                    WHERE tutor_id = %s 
                    AND status IN ('completed', 'pending_confirmation')
                    ORDER BY lesson_date DESC, lesson_time DESC
                    LIMIT %s
                    """
                    params = (tutor_id, limit)

                cursor.execute(query, params)
                return cursor.fetchall()

        except Exception as e:
            logger.error(f"Помилка отримання завершених уроків: {e}")
            return []

    def get_lessons_for_student_and_tutor(self, student_id: int, tutor_id: int, status: str = None) -> List[Dict]:
        """Отримати всі уроки між учнем і репетитором"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                cursor.execute("SHOW COLUMNS FROM lessons")
                columns = [col[0] for col in cursor.fetchall()]

                query = "SELECT * FROM lessons WHERE student_id = %s AND tutor_id = %s"
                params = [student_id, tutor_id]

                if status and 'status' in columns:
                    query += " AND status = %s"
                    params.append(status)

                if 'lesson_date' in columns:
                    query += " ORDER BY lesson_date DESC, lesson_time DESC"

                cursor.execute(query, tuple(params))
                return cursor.fetchall()

        except Exception as e:
            logger.error(f"Помилка отримання уроків: {e}")
            return []


# Ініціалізація менеджера
lesson_manager = None


def init_lesson_manager(db_manager):
    """Ініціалізація менеджера уроків"""
    global lesson_manager
    try:
        lesson_manager = LessonManager(db_manager)
        logger.info("LessonManager ініціалізовано успішно")
        return lesson_manager
    except Exception as e:
        logger.error(f"Помилка ініціалізації LessonManager: {e}")
        return None


# ===== ДОПОМІЖНІ ФУНКЦІЇ =====

def parse_time_input(text: str) -> tuple:
    """
    Парсить час з тексту. Підтримує формати: 14:30, 14.30, 1430, 14 30
    Повертає (hours, minutes) або (None, None)
    """
    text = text.strip()

    # Формат HH:MM або HH.MM
    match = re.match(r'^(\d{1,2})[:.](\d{2})$', text)
    if match:
        hours, minutes = int(match.group(1)), int(match.group(2))
        if 0 <= hours <= 23 and 0 <= minutes <= 59:
            return hours, minutes
        return None, None

    # Формат HHMM (4 цифри)
    match = re.match(r'^(\d{2})(\d{2})$', text)
    if match:
        hours, minutes = int(match.group(1)), int(match.group(2))
        if 0 <= hours <= 23 and 0 <= minutes <= 59:
            return hours, minutes
        return None, None

    # Формат HH MM (з пробілом)
    match = re.match(r'^(\d{1,2})\s+(\d{2})$', text)
    if match:
        hours, minutes = int(match.group(1)), int(match.group(2))
        if 0 <= hours <= 23 and 0 <= minutes <= 59:
            return hours, minutes
        return None, None

    return None, None


def is_time_valid_for_lesson(lesson_date: str, lesson_time: str) -> tuple:
    """
    Перевіряє чи можна запланувати урок на вказаний час.
    Урок не можна планувати на час в минулому (більше 20 хв)
    Повертає (is_valid, error_message)
    """
    try:
        lesson_datetime = datetime.strptime(f"{lesson_date} {lesson_time}", '%Y-%m-%d %H:%M')
        now = datetime.now()
        min_allowed = now - timedelta(minutes=20)

        if lesson_datetime < min_allowed:
            return False, "❌ Не можна запланувати урок на минулий час (більше 20 хв тому)"

        return True, None
    except Exception as e:
        logger.error(f"Помилка перевірки часу: {e}")
        return False, "❌ Помилка перевірки часу"


# ===== КЛАВІАТУРИ =====

def build_calendar_keyboard(year: int, month: int) -> InlineKeyboardMarkup:
    """Створює календар для вибору дати"""
    from calendar import monthcalendar

    keyboard = []

    # Українські назви місяців
    months_ua = {
        1: "Січень", 2: "Лютий", 3: "Березень", 4: "Квітень",
        5: "Травень", 6: "Червень", 7: "Липень", 8: "Серпень",
        9: "Вересень", 10: "Жовтень", 11: "Листопад", 12: "Грудень"
    }

    keyboard.append([
        InlineKeyboardButton(
            text=f"📅 {months_ua[month]} {year}",
            callback_data="calendar_noop"
        )
    ])

    # Дні тижня
    days_row = []
    for day in ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]:
        days_row.append(InlineKeyboardButton(text=day, callback_data="calendar_noop"))
    keyboard.append(days_row)

    # Дати
    month_calendar = monthcalendar(year, month)
    today = datetime.now().date()

    for week in month_calendar:
        week_row = []
        for day in week:
            if day == 0:
                week_row.append(InlineKeyboardButton(text=" ", callback_data="calendar_noop"))
            else:
                date = datetime(year, month, day).date()
                if date < today:
                    # Минула дата
                    week_row.append(InlineKeyboardButton(
                        text=f"·{day}·",
                        callback_data="past_date"
                    ))
                elif date == today:
                    # Сьогодні - виділяємо
                    week_row.append(InlineKeyboardButton(
                        text=f"[{day}]",
                        callback_data=f"select_date:{year}-{month:02d}-{day:02d}"
                    ))
                else:
                    week_row.append(InlineKeyboardButton(
                        text=str(day),
                        callback_data=f"select_date:{year}-{month:02d}-{day:02d}"
                    ))
        keyboard.append(week_row)

    # Навігація
    nav_row = []
    if month == 1:
        prev_month, prev_year = 12, year - 1
    else:
        prev_month, prev_year = month - 1, year

    if month == 12:
        next_month, next_year = 1, year + 1
    else:
        next_month, next_year = month + 1, year

    nav_row.append(InlineKeyboardButton(
        text="◀️",
        callback_data=f"calendar_nav:{prev_year}-{prev_month}"
    ))
    nav_row.append(InlineKeyboardButton(
        text="▶️",
        callback_data=f"calendar_nav:{next_year}-{next_month}"
    ))
    keyboard.append(nav_row)

    keyboard.append([
        InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_duration_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура для вибору тривалості"""
    keyboard = [
        [
            InlineKeyboardButton(text="30 хв", callback_data="select_duration:30"),
            InlineKeyboardButton(text="45 хв", callback_data="select_duration:45")
        ],
        [
            InlineKeyboardButton(text="60 хв ✓", callback_data="select_duration:60"),
            InlineKeyboardButton(text="90 хв", callback_data="select_duration:90")
        ],
        [
            InlineKeyboardButton(text="2 год", callback_data="select_duration:120"),
            InlineKeyboardButton(text="3 год", callback_data="select_duration:180")
        ],
        [
            InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_lessons_list_keyboard(lessons: List[Dict],
                                back_callback: str = "back_to_student_details") -> InlineKeyboardMarkup:
    """Клавіатура зі списком уроків"""
    keyboard = []

    if lessons:
        for lesson in lessons[:10]:
            date_str = "??.??"
            time_str = "??:??"

            if lesson.get('lesson_date'):
                date_str = lesson['lesson_date'].strftime('%d.%m')

            if lesson.get('lesson_time'):
                time_str = str(lesson['lesson_time'])[:5]

            status = lesson.get('status', 'scheduled')
            is_trial = lesson.get('is_trial', False)

            # Іконка статусу + пробний урок
            status_icon = {'completed': '✅', 'cancelled': '❌', 'scheduled': '📅', 'pending_confirmation': '⏳'}.get(
                status, '📅')
            trial_mark = "🎁" if is_trial else ""

            keyboard.append([
                InlineKeyboardButton(
                    text=f"{status_icon}{trial_mark} {date_str} о {time_str}",
                    callback_data=f"view_lesson:{lesson.get('id', 0)}"
                )
            ])
    else:
        keyboard.append([
            InlineKeyboardButton(text="📭 Немає уроків", callback_data="no_lessons")
        ])

    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data=back_callback)
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ===== ОБРОБНИКИ =====

@lessons_router.callback_query(F.data.in_(["calendar_noop", "past_date", "no_lessons"]))
async def handle_noop_callbacks(callback: types.CallbackQuery):
    """Обробник пустих callback"""
    if callback.data == "past_date":
        await callback.answer("❌ Не можна обрати минулу дату", show_alert=True)
    elif callback.data == "no_lessons":
        await callback.answer("Немає уроків", show_alert=True)
    else:
        await callback.answer()


@lessons_router.callback_query(F.data.startswith("plan_lesson:"))
async def start_lesson_planning(callback: types.CallbackQuery, state: FSMContext):
    """Початок планування уроку"""
    await callback.answer()

    try:
        parts = callback.data.split(":")
        student_id = int(parts[1])
        is_trial = len(parts) > 2 and parts[2] == "trial"
        tutor_id = callback.from_user.id

        # Перевіряємо чи вже був пробний урок
        if is_trial:
            if not lesson_manager:
                if database.db_manager:
                    init_lesson_manager(database.db_manager)

            if lesson_manager and lesson_manager.has_trial_lesson(tutor_id, student_id):
                await callback.message.answer(
                    "❌ Ви вже провели пробний урок з цим учнем.\n"
                    "Пробний урок можна провести лише один раз.",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                        InlineKeyboardButton(text="🔙 Назад", callback_data=f"student_details:{student_id}")
                    ]])
                )
                return

        await state.update_data(
            student_id=student_id,
            tutor_id=tutor_id,
            is_trial=is_trial
        )

        if application_manager:
            students = application_manager.get_accepted_students_for_tutor(tutor_id)
            student = next((s for s in students if s.get('student_id') == student_id), None)
            if student:
                await state.update_data(
                    student_name=student.get('student_name', 'Невідомий'),
                    tutor_name=student.get('tutor_name', 'Невідомий')
                )

        now = datetime.now()
        calendar_kb = build_calendar_keyboard(now.year, now.month)

        title = "🎁 <b>Планування пробного уроку</b>" if is_trial else "📅 <b>Планування уроку</b>"

        await callback.message.answer(
            f"{title}\n\n"
            "Оберіть дату уроку:",
            parse_mode="HTML",
            reply_markup=calendar_kb
        )

        await state.set_state(LessonStates.select_date)

    except Exception as e:
        logger.error(f"Помилка початку планування: {e}")
        await callback.message.answer("❌ Помилка при плануванні уроку")


@lessons_router.callback_query(F.data.startswith("calendar_nav:"))
async def navigate_calendar(callback: types.CallbackQuery, state: FSMContext):
    """Навігація по календарю"""
    await callback.answer()

    try:
        year_month = callback.data.split(":")[1]
        year, month = map(int, year_month.split("-"))
        calendar_kb = build_calendar_keyboard(year, month)
        await callback.message.edit_reply_markup(reply_markup=calendar_kb)
    except Exception as e:
        logger.error(f"Помилка навігації: {e}")


@lessons_router.callback_query(F.data.startswith("select_date:"))
async def select_lesson_date(callback: types.CallbackQuery, state: FSMContext):
    """Вибір дати - запитуємо час текстом"""
    await callback.answer()

    try:
        date_str = callback.data.split(":")[1]
        await state.update_data(lesson_date=date_str)

        # Форматуємо дату
        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
        formatted_date = date_obj.strftime('%d.%m.%Y')

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")]
        ])

        await callback.message.answer(
            f"📅 <b>Дата:</b> {formatted_date}\n\n"
            "⏰ <b>Введіть час уроку</b>\n\n"
            "Формат: <code>ГГ:ХХ</code>\n"
            "Приклади: <code>14:30</code>, <code>09:00</code>, <code>18:45</code>",
            parse_mode="HTML",
            reply_markup=keyboard
        )

        await state.set_state(LessonStates.select_time)

    except Exception as e:
        logger.error(f"Помилка вибору дати: {e}")


@lessons_router.message(LessonStates.select_time)
async def process_time_input(message: types.Message, state: FSMContext):
    """Обробка текстового вводу часу"""
    hours, minutes = parse_time_input(message.text)

    if hours is None:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")]
        ])
        await message.answer(
            "❌ <b>Невірний формат часу</b>\n\n"
            "Введіть час у форматі <code>ГГ:ХХ</code>\n"
            "Приклади: <code>14:30</code>, <code>09:00</code>, <code>18:45</code>",
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    time_str = f"{hours:02d}:{minutes:02d}"

    data = await state.get_data()
    lesson_date = data.get('lesson_date')

    # Перевіряємо чи час не в минулому
    is_valid, error_msg = is_time_valid_for_lesson(lesson_date, time_str)

    if not is_valid:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")]
        ])
        await message.answer(error_msg, parse_mode="HTML", reply_markup=keyboard)
        return

    await state.update_data(lesson_time=time_str)

    date_obj = datetime.strptime(lesson_date, '%Y-%m-%d')
    formatted_date = date_obj.strftime('%d.%m.%Y')

    duration_kb = build_duration_keyboard()

    await message.answer(
        f"📅 <b>Дата:</b> {formatted_date}\n"
        f"⏰ <b>Час:</b> {time_str}\n\n"
        "⏱ Оберіть тривалість уроку:",
        parse_mode="HTML",
        reply_markup=duration_kb
    )

    await state.set_state(LessonStates.select_duration)


@lessons_router.callback_query(F.data.startswith("select_duration:"))
async def select_lesson_duration(callback: types.CallbackQuery, state: FSMContext):
    """Вибір тривалості"""
    await callback.answer()

    try:
        duration = int(callback.data.split(":")[1])
        await state.update_data(duration=duration)

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➡️ Пропустити", callback_data="skip_description")],
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")]
        ])

        await callback.message.answer(
            "📝 Додайте опис уроку (тема, матеріали):\n\n"
            "Або натисніть 'Пропустити'",
            reply_markup=keyboard
        )

        await state.set_state(LessonStates.add_description)

    except Exception as e:
        logger.error(f"Помилка вибору тривалості: {e}")


@lessons_router.message(LessonStates.add_description)
async def add_lesson_description(message: types.Message, state: FSMContext):
    """Додавання опису"""
    await state.update_data(description=message.text)
    await confirm_lesson_creation(message, state)


@lessons_router.callback_query(F.data == "skip_description")
async def skip_description(callback: types.CallbackQuery, state: FSMContext):
    """Пропустити опис"""
    await callback.answer()
    await state.update_data(description=None)
    await confirm_lesson_creation(callback.message, state)


async def confirm_lesson_creation(message: types.Message, state: FSMContext):
    """Підтвердження створення"""
    data = await state.get_data()

    date_obj = datetime.strptime(data['lesson_date'], '%Y-%m-%d')
    formatted_date = date_obj.strftime('%d.%m.%Y')

    duration = data['duration']
    if duration >= 60:
        hours = duration // 60
        mins = duration % 60
        duration_text = f"{hours} год {mins} хв" if mins else f"{hours} год"
    else:
        duration_text = f"{duration} хв"

    is_trial = data.get('is_trial', False)
    title = "🎁 <b>Підтвердження пробного уроку</b>" if is_trial else "✅ <b>Підтвердження уроку</b>"

    text = (
        f"{title}\n\n"
        f"👤 Учень: {data.get('student_name', 'Невідомий')}\n"
        f"📅 Дата: {formatted_date}\n"
        f"⏰ Час: {data['lesson_time']}\n"
        f"⏱ Тривалість: {duration_text}\n"
    )

    if is_trial:
        text += "🎁 Тип: <b>Пробний урок</b>\n"

    if data.get('description'):
        desc = data['description'][:100] + '...' if len(data.get('description', '')) > 100 else data['description']
        text += f"📝 Опис: {desc}\n"

    text += "\nПідтвердити створення?"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Підтвердити", callback_data="confirm_lesson"),
            InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_lesson_planning")
        ]
    ])

    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    await state.set_state(LessonStates.confirm_lesson)


@lessons_router.callback_query(F.data == "confirm_lesson")
async def confirm_lesson(callback: types.CallbackQuery, state: FSMContext):
    """Підтвердити створення"""
    await callback.answer()

    data = await state.get_data()

    # Ще раз перевіряємо час перед створенням
    is_valid, error_msg = is_time_valid_for_lesson(data['lesson_date'], data['lesson_time'])
    if not is_valid:
        await callback.message.answer(error_msg, parse_mode="HTML")
        await state.clear()
        return

    if not lesson_manager:
        if database.db_manager:
            init_lesson_manager(database.db_manager)

    is_trial = data.get('is_trial', False)

    if lesson_manager:
        lesson_id = lesson_manager.create_lesson(
            tutor_id=data['tutor_id'],
            student_id=data['student_id'],
            tutor_name=data.get('tutor_name', ''),
            student_name=data.get('student_name', ''),
            lesson_date=data['lesson_date'],
            lesson_time=data['lesson_time'],
            duration=data['duration'],
            description=data.get('description'),
            is_trial=is_trial
        )

        if lesson_id:
            date_obj = datetime.strptime(data['lesson_date'], '%Y-%m-%d')
            formatted_date = date_obj.strftime('%d.%m.%Y')

            lesson_type = "🎁 Пробний урок" if is_trial else "Урок"

            await callback.message.answer(
                f"✅ <b>{lesson_type} заплановано!</b>\n\n"
                f"📅 {formatted_date} о {data['lesson_time']}\n"
                f"👤 Учень: {data.get('student_name', 'Невідомий')}",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")
                ]])
            )

            try:
                trial_text = "\n🎁 <b>Це пробний урок!</b>" if is_trial else ""
                await callback.bot.send_message(
                    data['student_id'],
                    f"📅 <b>Новий урок!</b>\n\n"
                    f"👨‍🏫 Репетитор: {data.get('tutor_name', 'Ваш репетитор')}\n"
                    f"📅 Дата: {formatted_date}\n"
                    f"⏰ Час: {data['lesson_time']}\n"
                    f"⏱ Тривалість: {data['duration']} хв{trial_text}",
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.error(f"Не вдалось сповістити учня: {e}")
        else:
            await callback.message.answer(
                "❌ Не вдалось створити урок.\n"
                "Можливо, цей час вже зайнятий.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")
                ]])
            )
    else:
        await callback.message.answer("❌ Помилка системи")

    await state.clear()


@lessons_router.callback_query(F.data == "cancel_lesson_planning")
async def cancel_lesson_planning(callback: types.CallbackQuery, state: FSMContext):
    """Скасувати планування"""
    await callback.answer("Скасовано")
    await state.clear()
    await callback.message.answer(
        "❌ Планування скасовано",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")
        ]])
    )


@lessons_router.callback_query(F.data.startswith("tutor_scheduled_lessons:"))
async def view_scheduled_lessons(callback: types.CallbackQuery):
    """Показати заплановані уроки"""
    await callback.answer()

    try:
        student_id = int(callback.data.split(":")[1])
        tutor_id = callback.from_user.id

        if not lesson_manager:
            if database.db_manager:
                init_lesson_manager(database.db_manager)

        if lesson_manager:
            lessons = lesson_manager.get_upcoming_lessons(tutor_id, student_id)

            text = "📅 <b>Заплановані уроки</b>\n\n"

            if lessons:
                for lesson in lessons[:5]:
                    date_str = lesson['lesson_date'].strftime('%d.%m.%Y') if lesson.get('lesson_date') else "?"
                    time_str = str(lesson['lesson_time'])[:5] if lesson.get('lesson_time') else "?"
                    duration = lesson.get('duration', 60)
                    text += f"• {date_str} о {time_str} ({duration} хв)\n"
            else:
                text += "Немає запланованих уроків"

            keyboard = build_lessons_list_keyboard(lessons, f"student_details:{student_id}")

            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка перегляду уроків: {e}")
        await callback.message.answer("❌ Помилка завантаження")


@lessons_router.callback_query(F.data.startswith("tutor_past_lessons:"))
async def view_past_lessons(callback: types.CallbackQuery):
    """Показати пройдені уроки"""
    await callback.answer()

    try:
        student_id = int(callback.data.split(":")[1])
        tutor_id = callback.from_user.id

        if not lesson_manager:
            if database.db_manager:
                init_lesson_manager(database.db_manager)

        if lesson_manager:
            lessons = lesson_manager.get_past_lessons(tutor_id, student_id, limit=15)

            text = "📜 <b>Пройдені уроки</b>\n\n"

            if lessons:
                for lesson in lessons[:10]:
                    date_str = lesson['lesson_date'].strftime('%d.%m.%Y') if lesson.get('lesson_date') else "?"
                    time_str = str(lesson['lesson_time'])[:5] if lesson.get('lesson_time') else "?"
                    status = lesson.get('status', 'scheduled')
                    icon = {'completed': '✅', 'cancelled': '❌', 'pending_confirmation': '⏳'}.get(status, '📅')
                    text += f"{icon} {date_str} о {time_str}\n"
            else:
                text += "Немає пройдених уроків"

            keyboard = build_lessons_list_keyboard(lessons, f"student_details:{student_id}")

            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Помилка перегляду пройдених уроків: {e}")
        await callback.message.answer("❌ Помилка завантаження")


@lessons_router.callback_query(F.data.startswith("back_to_student_details:"))
async def back_to_student_details_handler(callback: types.CallbackQuery):
    """Повернення до деталей учня"""
    await callback.answer()
    student_id = callback.data.split(":")[1]
    # Повертаємося до деталей учня
    await callback.message.answer(
        "Оберіть дію:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📅 Заплановані уроки", callback_data=f"tutor_scheduled_lessons:{student_id}")],
            [InlineKeyboardButton(text="📜 Пройдені уроки", callback_data=f"tutor_past_lessons:{student_id}")],
            [InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")]
        ])
    )


@lessons_router.callback_query(F.data == "back_to_student_details")
async def back_to_student_details_simple(callback: types.CallbackQuery):
    """Повернення до меню"""
    await callback.answer()
    await callback.message.answer(
        "Оберіть дію:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")
        ]])
    )


@lessons_router.callback_query(F.data.startswith("view_lesson:"))
async def view_lesson_details(callback: types.CallbackQuery):
    """Показати деталі уроку"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        if not lesson_manager:
            if database.db_manager:
                init_lesson_manager(database.db_manager)

        if not lesson_manager:
            await callback.message.answer("❌ Система уроків недоступна")
            return

        lesson = lesson_manager.get_lesson_by_id(lesson_id)

        if not lesson:
            await callback.message.answer("❌ Урок не знайдено")
            return

        # Форматування
        lesson_date = lesson.get('lesson_date')
        if lesson_date:
            date_str = lesson_date.strftime('%d.%m.%Y') if hasattr(lesson_date, 'strftime') else str(lesson_date)
        else:
            date_str = "Не вказано"

        lesson_time = lesson.get('lesson_time', '00:00')
        time_str = str(lesson_time)[:5] if lesson_time else '00:00'

        subject = lesson.get('subject') or 'Не вказано'
        duration = lesson.get('duration', 60)
        student_name = lesson.get('student_name') or 'Невідомий'
        tutor_name = lesson.get('tutor_name') or 'Невідомий'
        status = lesson.get('status', 'scheduled')
        notes = lesson.get('notes') or lesson.get('description') or ''
        is_trial = lesson.get('is_trial', False)

        status_map = {
            'scheduled': ('📅', 'Заплановано'),
            'completed': ('✅', 'Проведено'),
            'cancelled': ('❌', 'Скасовано'),
            'pending_confirmation': ('⏳', 'Очікує підтвердження')
        }
        status_emoji, status_text = status_map.get(status, ('📅', 'Невідомо'))

        trial_text = "\n🎁 <b>Тип:</b> Пробний урок" if is_trial else ""

        text = f"""{status_emoji} <b>Деталі уроку</b>

📚 <b>Предмет:</b> {subject}
👨‍🏫 <b>Репетитор:</b> {tutor_name}
👨‍🎓 <b>Учень:</b> {student_name}
📅 <b>Дата:</b> {date_str}
🕐 <b>Час:</b> {time_str}
⏱ <b>Тривалість:</b> {duration} хв
📊 <b>Статус:</b> {status_text}{trial_text}"""

        if notes:
            text += f"\n\n📝 <b>Примітки:</b>\n{notes}"

        keyboard = []

        if status == 'scheduled':
            keyboard.append([
                InlineKeyboardButton(text="✅ Відмітити як проведений", callback_data=f"complete_lesson:{lesson_id}")
            ])
            keyboard.append([
                InlineKeyboardButton(text="❌ Скасувати урок", callback_data=f"cancel_lesson:{lesson_id}")
            ])

        keyboard.append([
            InlineKeyboardButton(text="🔙 Назад", callback_data=f"tutor_scheduled_lessons:{lesson.get('student_id', 0)}")
        ])

        await callback.message.answer(text, parse_mode="HTML",
                                      reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))

    except Exception as e:
        logger.error(f"Помилка перегляду уроку: {e}")
        await callback.message.answer("❌ Помилка завантаження")


@lessons_router.callback_query(F.data.startswith("complete_lesson:"))
async def complete_lesson(callback: types.CallbackQuery):
    """Відмітити урок як проведений"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])
        tutor_id = callback.from_user.id

        if not lesson_manager:
            await callback.message.answer("❌ Система уроків недоступна")
            return

        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            cursor.execute("""
                SELECT l.*, s.name as student_name
                FROM lessons l
                JOIN students s ON l.student_id = s.user_id
                WHERE l.id = %s AND l.tutor_id = %s
            """, (lesson_id, tutor_id))
            lesson = cursor.fetchone()

            if not lesson:
                await callback.message.answer("❌ Урок не знайдено")
                return

            student_id = lesson['student_id']
            is_trial = lesson.get('is_trial', False)

            cursor.execute("UPDATE lessons SET status = 'pending_confirmation' WHERE id = %s", (lesson_id,))
            conn.commit()

            cursor.execute("SELECT id FROM lesson_confirmations WHERE lesson_id = %s", (lesson_id,))
            existing = cursor.fetchone()

            if existing:
                cursor.execute("""
                    UPDATE lesson_confirmations 
                    SET tutor_confirmed = TRUE, tutor_confirmed_at = CURRENT_TIMESTAMP
                    WHERE lesson_id = %s
                """, (lesson_id,))
            else:
                cursor.execute("""
                    INSERT INTO lesson_confirmations 
                    (lesson_id, student_id, tutor_id, tutor_confirmed, tutor_confirmed_at)
                    VALUES (%s, %s, %s, TRUE, CURRENT_TIMESTAMP)
                """, (lesson_id, student_id, tutor_id))

            conn.commit()

            subject = lesson.get('subject') or 'Урок'
            tutor_name = lesson.get('tutor_name') or 'Ваш репетитор'

        # Різні повідомлення для пробного та звичайного уроку
        if is_trial:
            # Спеціальне меню для пробного уроку
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="✅ Урок відбувся",
                    callback_data=f"trial_confirm:{lesson_id}"
                )],
                [InlineKeyboardButton(
                    text="❌ Урок не відбувся",
                    callback_data=f"trial_not_happened:{lesson_id}"
                )],
                [InlineKeyboardButton(
                    text="🚫 Закінчити співпрацю",
                    callback_data=f"trial_end_cooperation:{lesson_id}"
                )]
            ])

            try:
                await callback.bot.send_message(
                    student_id,
                    f"🎁 <b>Підтвердження пробного уроку</b>\n\n"
                    f"Репетитор <b>{tutor_name}</b> завершив пробний урок.\n\n"
                    f"Будь ласка, оберіть один з варіантів:",
                    parse_mode="HTML",
                    reply_markup=keyboard
                )
            except Exception as e:
                logger.error(f"Помилка надсилання запиту учню: {e}")
        else:
            # Стандартне підтвердження для звичайного уроку
            try:
                from rating_system import build_lesson_confirmation_keyboard
                await callback.bot.send_message(
                    student_id,
                    f"📚 <b>Підтвердження уроку</b>\n\n"
                    f"Репетитор завершив урок з предмету <b>{subject}</b>.\n"
                    f"Чи відбувся урок? Будь ласка, підтвердіть.",
                    parse_mode="HTML",
                    reply_markup=build_lesson_confirmation_keyboard(lesson_id, "student")
                )
            except Exception as e:
                logger.error(f"Помилка надсилання запиту учню: {e}")

        await callback.message.answer(
            "✅ <b>Урок завершено!</b>\n\n"
            "Запит на підтвердження надіслано учню.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")
            ]])
        )

    except Exception as e:
        logger.error(f"Помилка при завершенні уроку: {e}")
        await callback.message.answer("❌ Помилка при обробці")


# ===== ОБРОБНИКИ ПРОБНОГО УРОКУ =====

@lessons_router.callback_query(F.data.startswith("trial_confirm:"))
async def trial_lesson_confirmed(callback: types.CallbackQuery):
    """Пробний урок відбувся - переходимо до оцінки"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        # Оновлюємо статус
        if lesson_manager:
            lesson_manager.update_lesson_status(lesson_id, 'completed')

        # Оновлюємо повідомлення
        await callback.message.edit_text(
            callback.message.text + "\n\n✅ <b>Урок підтверджено!</b>",
            parse_mode="HTML"
        )

        # Переходимо до оцінки
        try:
            from rating_system import build_rating_keyboard
            await callback.message.answer(
                "⭐ <b>Оцініть пробний урок</b>\n\n"
                "Як вам сподобався урок з репетитором?",
                parse_mode="HTML",
                reply_markup=build_rating_keyboard(lesson_id)
            )
        except ImportError:
            # Якщо rating_system недоступний
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="⭐", callback_data=f"rate_lesson:{lesson_id}:1"),
                    InlineKeyboardButton(text="⭐⭐", callback_data=f"rate_lesson:{lesson_id}:2"),
                    InlineKeyboardButton(text="⭐⭐⭐", callback_data=f"rate_lesson:{lesson_id}:3"),
                ],
                [
                    InlineKeyboardButton(text="⭐⭐⭐⭐", callback_data=f"rate_lesson:{lesson_id}:4"),
                    InlineKeyboardButton(text="⭐⭐⭐⭐⭐", callback_data=f"rate_lesson:{lesson_id}:5"),
                ],
                [InlineKeyboardButton(text="⏭ Пропустити", callback_data="skip_rating")]
            ])
            await callback.message.answer(
                "⭐ <b>Оцініть пробний урок</b>\n\n"
                "Як вам сподобався урок з репетитором?",
                parse_mode="HTML",
                reply_markup=keyboard
            )

    except Exception as e:
        logger.error(f"Помилка підтвердження пробного уроку: {e}")
        await callback.message.answer("❌ Помилка обробки")


@lessons_router.callback_query(F.data.startswith("trial_not_happened:"))
async def trial_lesson_not_happened(callback: types.CallbackQuery, state: FSMContext):
    """Пробний урок не відбувся - запитуємо причину"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        await state.update_data(trial_lesson_id=lesson_id, trial_action="not_happened")

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🕐 Репетитор не з'явився",
                                  callback_data=f"trial_reason:{lesson_id}:tutor_absent")],
            [InlineKeyboardButton(text="📵 Технічні проблеми", callback_data=f"trial_reason:{lesson_id}:technical")],
            [InlineKeyboardButton(text="🔄 Перенесено", callback_data=f"trial_reason:{lesson_id}:rescheduled")],
            [InlineKeyboardButton(text="✏️ Інша причина", callback_data=f"trial_reason:{lesson_id}:other")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"trial_back:{lesson_id}")]
        ])

        await callback.message.edit_text(
            "❌ <b>Урок не відбувся</b>\n\n"
            "Оберіть причину:",
            parse_mode="HTML",
            reply_markup=keyboard
        )

    except Exception as e:
        logger.error(f"Помилка: {e}")
        await callback.message.answer("❌ Помилка обробки")


@lessons_router.callback_query(F.data.startswith("trial_end_cooperation:"))
async def trial_end_cooperation(callback: types.CallbackQuery, state: FSMContext):
    """Закінчити співпрацю після пробного уроку"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        await state.update_data(trial_lesson_id=lesson_id, trial_action="end_cooperation")

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💰 Не влаштовує ціна", callback_data=f"trial_end_reason:{lesson_id}:price")],
            [InlineKeyboardButton(text="📚 Не підходить методика",
                                  callback_data=f"trial_end_reason:{lesson_id}:method")],
            [InlineKeyboardButton(text="🕐 Не підходить розклад",
                                  callback_data=f"trial_end_reason:{lesson_id}:schedule")],
            [InlineKeyboardButton(text="😕 Не сподобався репетитор",
                                  callback_data=f"trial_end_reason:{lesson_id}:tutor")],
            [InlineKeyboardButton(text="✏️ Інша причина", callback_data=f"trial_end_reason:{lesson_id}:other")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"trial_back:{lesson_id}")]
        ])

        await callback.message.edit_text(
            "🚫 <b>Закінчення співпраці</b>\n\n"
            "Оберіть причину (це допоможе репетитору покращити свою роботу):",
            parse_mode="HTML",
            reply_markup=keyboard
        )

    except Exception as e:
        logger.error(f"Помилка: {e}")
        await callback.message.answer("❌ Помилка обробки")


@lessons_router.callback_query(F.data.startswith("trial_back:"))
async def trial_back_to_menu(callback: types.CallbackQuery):
    """Повернутись до меню пробного уроку"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        # Отримуємо дані уроку
        lesson = lesson_manager.get_lesson_by_id(lesson_id) if lesson_manager else None
        tutor_name = lesson.get('tutor_name', 'Ваш репетитор') if lesson else 'Ваш репетитор'

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="✅ Урок відбувся",
                callback_data=f"trial_confirm:{lesson_id}"
            )],
            [InlineKeyboardButton(
                text="❌ Урок не відбувся",
                callback_data=f"trial_not_happened:{lesson_id}"
            )],
            [InlineKeyboardButton(
                text="🚫 Закінчити співпрацю",
                callback_data=f"trial_end_cooperation:{lesson_id}"
            )]
        ])

        await callback.message.edit_text(
            f"🎁 <b>Підтвердження пробного уроку</b>\n\n"
            f"Репетитор <b>{tutor_name}</b> завершив пробний урок.\n\n"
            f"Будь ласка, оберіть один з варіантів:",
            parse_mode="HTML",
            reply_markup=keyboard
        )

    except Exception as e:
        logger.error(f"Помилка: {e}")


@lessons_router.callback_query(F.data.startswith("trial_reason:"))
async def trial_reason_selected(callback: types.CallbackQuery):
    """Обробка причини чому урок не відбувся"""
    await callback.answer()

    try:
        parts = callback.data.split(":")
        lesson_id = int(parts[1])
        reason_code = parts[2]

        reasons = {
            "tutor_absent": "Репетитор не з'явився",
            "technical": "Технічні проблеми",
            "rescheduled": "Урок перенесено",
            "other": "Інша причина"
        }
        reason_text = reasons.get(reason_code, "Не вказано")

        # Скасовуємо урок
        if lesson_manager:
            lesson_manager.update_lesson_status(lesson_id, 'cancelled')

            # Отримуємо дані для сповіщення репетитора
            lesson = lesson_manager.get_lesson_by_id(lesson_id)
            if lesson:
                try:
                    await callback.bot.send_message(
                        lesson['tutor_id'],
                        f"❌ <b>Пробний урок не відбувся</b>\n\n"
                        f"Учень: {lesson.get('student_name', 'Невідомий')}\n"
                        f"Причина: {reason_text}",
                        parse_mode="HTML"
                    )
                except:
                    pass

        await callback.message.edit_text(
            f"❌ <b>Урок відмічено як такий, що не відбувся</b>\n\n"
            f"Причина: {reason_text}\n\n"
            f"Дякуємо за відгук!",
            parse_mode="HTML"
        )

    except Exception as e:
        logger.error(f"Помилка: {e}")
        await callback.message.answer("❌ Помилка обробки")


@lessons_router.callback_query(F.data.startswith("trial_end_reason:"))
async def trial_end_reason_selected(callback: types.CallbackQuery, state: FSMContext):
    """Обробка причини закінчення співпраці - переходимо до відгуку"""
    await callback.answer()

    try:
        parts = callback.data.split(":")
        lesson_id = int(parts[1])
        reason_code = parts[2]

        reasons = {
            "price": "Не влаштовує ціна",
            "method": "Не підходить методика",
            "schedule": "Не підходить розклад",
            "tutor": "Не сподобався репетитор",
            "other": "Інша причина"
        }
        reason_text = reasons.get(reason_code, "Не вказано")

        await state.update_data(
            trial_lesson_id=lesson_id,
            end_cooperation_reason=reason_text,
            end_cooperation_reason_code=reason_code
        )

        # Запитуємо оцінку перед закінченням
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐", callback_data=f"trial_final_rate:{lesson_id}:1"),
                InlineKeyboardButton(text="⭐⭐", callback_data=f"trial_final_rate:{lesson_id}:2"),
                InlineKeyboardButton(text="⭐⭐⭐", callback_data=f"trial_final_rate:{lesson_id}:3"),
            ],
            [
                InlineKeyboardButton(text="⭐⭐⭐⭐", callback_data=f"trial_final_rate:{lesson_id}:4"),
                InlineKeyboardButton(text="⭐⭐⭐⭐⭐", callback_data=f"trial_final_rate:{lesson_id}:5"),
            ],
            [InlineKeyboardButton(text="⏭ Без оцінки", callback_data=f"trial_final_rate:{lesson_id}:0")]
        ])

        await callback.message.edit_text(
            f"🚫 <b>Закінчення співпраці</b>\n\n"
            f"Причина: {reason_text}\n\n"
            f"⭐ Оцініть репетитора (необов'язково):",
            parse_mode="HTML",
            reply_markup=keyboard
        )

    except Exception as e:
        logger.error(f"Помилка: {e}")
        await callback.message.answer("❌ Помилка обробки")


@lessons_router.callback_query(F.data.startswith("trial_final_rate:"))
async def trial_final_rating(callback: types.CallbackQuery, state: FSMContext):
    """Фінальна оцінка при закінченні співпраці"""
    await callback.answer()

    try:
        parts = callback.data.split(":")
        lesson_id = int(parts[1])
        rating = int(parts[2])

        data = await state.get_data()
        reason_text = data.get('end_cooperation_reason', 'Не вказано')

        # Отримуємо дані уроку
        lesson = lesson_manager.get_lesson_by_id(lesson_id) if lesson_manager else None

        if lesson:
            tutor_id = lesson['tutor_id']
            student_id = lesson['student_id']

            # Скасовуємо урок
            if lesson_manager:
                lesson_manager.update_lesson_status(lesson_id, 'cancelled')

            # Зберігаємо оцінку якщо є
            if rating > 0:
                try:
                    with database.db_manager.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("""
                            INSERT INTO tutor_ratings (tutor_id, student_id, lesson_id, rating, review, created_at)
                            VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                        """, (tutor_id, student_id, lesson_id, rating, f"Закінчення співпраці: {reason_text}"))
                        conn.commit()
                except Exception as e:
                    logger.error(f"Помилка збереження оцінки: {e}")

            # Видаляємо зв'язок учень-репетитор
            try:
                with database.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        UPDATE applications SET status = 'ended', updated_at = CURRENT_TIMESTAMP
                        WHERE student_id = %s AND tutor_id = %s AND status = 'accepted'
                    """, (student_id, tutor_id))
                    conn.commit()
                    logger.info(f"Співпрацю завершено: учень {student_id}, репетитор {tutor_id}")
            except Exception as e:
                logger.error(f"Помилка видалення зв'язку: {e}")

            # Сповіщаємо репетитора
            rating_text = f"Оцінка: {'⭐' * rating}" if rating > 0 else "Без оцінки"
            try:
                await callback.bot.send_message(
                    tutor_id,
                    f"🚫 <b>Учень закінчив співпрацю</b>\n\n"
                    f"Учень: {lesson.get('student_name', 'Невідомий')}\n"
                    f"Причина: {reason_text}\n"
                    f"{rating_text}",
                    parse_mode="HTML"
                )
            except:
                pass

        rating_msg = f"\nВаша оцінка: {'⭐' * rating}" if rating > 0 else ""

        await callback.message.edit_text(
            f"🚫 <b>Співпрацю закінчено</b>\n\n"
            f"Причина: {reason_text}{rating_msg}\n\n"
            f"Дякуємо за відгук! Ви можете знайти іншого репетитора через пошук.",
            parse_mode="HTML"
        )

        await state.clear()

    except Exception as e:
        logger.error(f"Помилка: {e}")
        await callback.message.answer("❌ Помилка обробки")

@lessons_router.callback_query(F.data.startswith("cancel_lesson:"))
async def cancel_lesson(callback: types.CallbackQuery):
    """Скасувати урок"""
    await callback.answer()

    try:
        lesson_id = int(callback.data.split(":")[1])

        if not lesson_manager:
            await callback.message.answer("❌ Система уроків недоступна")
            return

        success = lesson_manager.update_lesson_status(lesson_id, 'cancelled')

        if success:
            await callback.message.answer(
                "✅ Урок скасовано!",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="🔙 До меню", callback_data="back_to_tutor_menu")
                ]])
            )
        else:
            await callback.message.answer("❌ Помилка при скасуванні")

    except Exception as e:
        logger.error(f"Помилка при скасуванні уроку: {e}")
        await callback.message.answer("❌ Помилка при обробці")


def register_lessons_router(dp):
    """Реєструє роутер"""
    dp.include_router(lessons_router)