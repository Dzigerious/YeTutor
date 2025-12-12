# rating_system.py - Система рейтингу та підтвердження уроків
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
import mysql.connector
import json
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

logger = logging.getLogger(__name__)

# ID адмінського чату для сповіщень
ADMIN_CHAT_ID = -4831401432


# FSM стани для процесу оцінювання
class RatingStates(StatesGroup):
    waiting_for_comment = State()
    waiting_for_denial_reason = State()  # Причина відмови від уроку


class RatingManager:
    """Менеджер системи рейтингу та підтвердження уроків"""

    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._init_rating_tables()

    def _init_rating_tables(self):
        """Ініціалізація таблиць для системи рейтингу"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Таблиця підтверджень уроків
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS lesson_confirmations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    lesson_id INT NOT NULL,
                    student_id BIGINT NOT NULL,
                    tutor_id BIGINT NOT NULL,
                    student_confirmed BOOLEAN DEFAULT FALSE,
                    tutor_confirmed BOOLEAN DEFAULT FALSE,
                    student_confirmed_at TIMESTAMP NULL,
                    tutor_confirmed_at TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_lesson (lesson_id),
                    INDEX idx_users (student_id, tutor_id),
                    UNIQUE KEY unique_lesson (lesson_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                # Таблиця рейтингів та відгуків
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS tutor_ratings (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    lesson_id INT NOT NULL,
                    student_id BIGINT NOT NULL,
                    tutor_id BIGINT NOT NULL,
                    rating INT NOT NULL CHECK (rating >= 1 AND rating <= 5),
                    comment TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_tutor (tutor_id),
                    INDEX idx_student (student_id),
                    INDEX idx_lesson (lesson_id),
                    UNIQUE KEY unique_lesson_rating (lesson_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                # Таблиця агрегованих рейтингів репетиторів
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS tutor_rating_summary (
                    tutor_id BIGINT PRIMARY KEY,
                    total_ratings INT DEFAULT 0,
                    average_rating DECIMAL(3,2) DEFAULT 0,
                    rating_1_count INT DEFAULT 0,
                    rating_2_count INT DEFAULT 0,
                    rating_3_count INT DEFAULT 0,
                    rating_4_count INT DEFAULT 0,
                    rating_5_count INT DEFAULT 0,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                logger.info("Таблиці системи рейтингу успішно ініціалізовані")
        except mysql.connector.Error as e:
            logger.error(f"Помилка ініціалізації таблиць рейтингу: {e}")
            raise

    def create_lesson_confirmation(self, lesson_id: int, student_id: int, tutor_id: int) -> Optional[int]:
        """Створити запит на підтвердження уроку"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(buffered=True)

                # Перевіряємо чи вже існує підтвердження
                cursor.execute("""
                    SELECT id FROM lesson_confirmations 
                    WHERE lesson_id = %s
                """, (lesson_id,))

                if cursor.fetchone():
                    logger.info(f"Підтвердження для уроку {lesson_id} вже існує")
                    return None

                # Створюємо нове підтвердження
                cursor.execute("""
                    INSERT INTO lesson_confirmations 
                    (lesson_id, student_id, tutor_id)
                    VALUES (%s, %s, %s)
                """, (lesson_id, student_id, tutor_id))

                conn.commit()
                confirmation_id = cursor.lastrowid
                logger.info(f"Створено підтвердження #{confirmation_id} для уроку {lesson_id}")
                return confirmation_id

        except mysql.connector.Error as e:
            logger.error(f"Помилка створення підтвердження: {e}")
            return None

    def confirm_lesson_by_student(self, lesson_id: int, student_id: int) -> bool:
        """Підтвердити урок учнем"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True, buffered=True)

                # Спочатку перевіряємо чи існує запис
                cursor.execute("""
                    SELECT * FROM lesson_confirmations WHERE lesson_id = %s
                """, (lesson_id,))
                existing = cursor.fetchone()

                logger.info(
                    f"confirm_lesson_by_student: lesson_id={lesson_id}, student_id={student_id}, existing={existing}")

                if not existing:
                    logger.warning(f"Запис підтвердження для уроку {lesson_id} не знайдено!")
                    return False

                cursor.execute("""
                    UPDATE lesson_confirmations 
                    SET student_confirmed = TRUE,
                        student_confirmed_at = CURRENT_TIMESTAMP
                    WHERE lesson_id = %s
                """, (lesson_id,))

                conn.commit()
                logger.info(f"✅ Учень {student_id} підтвердив урок {lesson_id}, rowcount={cursor.rowcount}")
                return True

        except mysql.connector.Error as e:
            logger.error(f"Помилка підтвердження уроку учнем: {e}")
            return False

    def confirm_lesson_by_tutor(self, lesson_id: int, tutor_id: int) -> bool:
        """Підтвердити урок репетитором"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True, buffered=True)

                # Спочатку перевіряємо чи існує запис
                cursor.execute("""
                    SELECT * FROM lesson_confirmations WHERE lesson_id = %s
                """, (lesson_id,))
                existing = cursor.fetchone()

                logger.info(f"confirm_lesson_by_tutor: lesson_id={lesson_id}, tutor_id={tutor_id}, existing={existing}")

                if not existing:
                    # Створюємо запис якщо не існує
                    cursor.execute("""
                        SELECT student_id, tutor_id FROM lessons WHERE id = %s
                    """, (lesson_id,))
                    lesson = cursor.fetchone()
                    if lesson:
                        cursor.execute("""
                            INSERT INTO lesson_confirmations 
                            (lesson_id, student_id, tutor_id, tutor_confirmed, tutor_confirmed_at)
                            VALUES (%s, %s, %s, TRUE, CURRENT_TIMESTAMP)
                        """, (lesson_id, lesson['student_id'], lesson['tutor_id']))
                        conn.commit()
                        logger.info(f"✅ Створено підтвердження і репетитор {tutor_id} підтвердив урок {lesson_id}")
                        return True
                    return False

                cursor.execute("""
                    UPDATE lesson_confirmations 
                    SET tutor_confirmed = TRUE,
                        tutor_confirmed_at = CURRENT_TIMESTAMP
                    WHERE lesson_id = %s
                """, (lesson_id,))

                conn.commit()
                logger.info(f"✅ Репетитор {tutor_id} підтвердив урок {lesson_id}, rowcount={cursor.rowcount}")
                return True

        except mysql.connector.Error as e:
            logger.error(f"Помилка підтвердження уроку репетитором: {e}")
            return False

    def check_both_confirmed(self, lesson_id: int) -> tuple[bool, Dict]:
        """Перевірити чи обидва учасники підтвердили урок"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True, buffered=True)

                cursor.execute("""
                    SELECT * FROM lesson_confirmations 
                    WHERE lesson_id = %s
                """, (lesson_id,))

                confirmation = cursor.fetchone()

                logger.info(f"check_both_confirmed для уроку {lesson_id}: {confirmation}")

                if confirmation:
                    student_conf = confirmation.get('student_confirmed', False)
                    tutor_conf = confirmation.get('tutor_confirmed', False)

                    logger.info(f"student_confirmed={student_conf}, tutor_confirmed={tutor_conf}")

                    if student_conf and tutor_conf:
                        logger.info(f"✅ Обидва підтвердили урок {lesson_id}!")
                        return True, confirmation

                return False, confirmation if confirmation else {}

        except mysql.connector.Error as e:
            logger.error(f"Помилка перевірки підтверджень: {e}")
            return False, {}

    def add_rating(self, lesson_id: int, student_id: int, tutor_id: int,
                   rating: int, comment: str = None) -> bool:
        """Додати рейтинг репетитору"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Перевіряємо чи вже є рейтинг для цього уроку
                cursor.execute("""
                    SELECT id FROM tutor_ratings 
                    WHERE lesson_id = %s
                """, (lesson_id,))

                if cursor.fetchone():
                    logger.warning(f"Рейтинг для уроку {lesson_id} вже існує")
                    return False

                # Додаємо рейтинг
                cursor.execute("""
                    INSERT INTO tutor_ratings 
                    (lesson_id, student_id, tutor_id, rating, comment)
                    VALUES (%s, %s, %s, %s, %s)
                """, (lesson_id, student_id, tutor_id, rating, comment))

                # Оновлюємо агрегований рейтинг репетитора
                self._update_tutor_rating_summary(tutor_id)

                logger.info(f"Додано рейтинг {rating} для репетитора {tutor_id}")
                return True

        except mysql.connector.Error as e:
            logger.error(f"Помилка додавання рейтингу: {e}")
            return False

    def _update_tutor_rating_summary(self, tutor_id: int):
        """Оновити агрегований рейтинг репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Отримуємо всі рейтинги репетитора
                cursor.execute("""
                    SELECT rating, COUNT(*) as count 
                    FROM tutor_ratings 
                    WHERE tutor_id = %s 
                    GROUP BY rating
                """, (tutor_id,))

                ratings_data = cursor.fetchall()

                # Підраховуємо статистику
                rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
                total_sum = 0
                total_count = 0

                for rating, count in ratings_data:
                    rating_counts[rating] = count
                    total_sum += rating * count
                    total_count += count

                average_rating = total_sum / total_count if total_count > 0 else 0

                # Оновлюємо або створюємо запис
                cursor.execute("""
                    INSERT INTO tutor_rating_summary 
                    (tutor_id, total_ratings, average_rating, 
                     rating_1_count, rating_2_count, rating_3_count, 
                     rating_4_count, rating_5_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    total_ratings = VALUES(total_ratings),
                    average_rating = VALUES(average_rating),
                    rating_1_count = VALUES(rating_1_count),
                    rating_2_count = VALUES(rating_2_count),
                    rating_3_count = VALUES(rating_3_count),
                    rating_4_count = VALUES(rating_4_count),
                    rating_5_count = VALUES(rating_5_count),
                    last_updated = CURRENT_TIMESTAMP
                """, (tutor_id, total_count, average_rating,
                      rating_counts[1], rating_counts[2], rating_counts[3],
                      rating_counts[4], rating_counts[5]))

                logger.info(f"Оновлено агрегований рейтинг для репетитора {tutor_id}")

        except mysql.connector.Error as e:
            logger.error(f"Помилка оновлення агрегованого рейтингу: {e}")

    def get_tutor_rating_summary(self, tutor_id: int) -> Optional[Dict]:
        """Отримати агрегований рейтинг репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                cursor.execute("""
                    SELECT * FROM tutor_rating_summary 
                    WHERE tutor_id = %s
                """, (tutor_id,))

                return cursor.fetchone()

        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання рейтингу репетитора: {e}")
            return None

    def get_tutor_reviews(self, tutor_id: int, limit: int = 10) -> List[Dict]:
        """Отримати відгуки про репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                cursor.execute("""
                    SELECT r.*, s.name as student_name
                    FROM tutor_ratings r
                    LEFT JOIN students s ON r.student_id = s.user_id
                    WHERE r.tutor_id = %s AND r.comment IS NOT NULL
                    ORDER BY r.created_at DESC
                    LIMIT %s
                """, (tutor_id, limit))

                return cursor.fetchall()

        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання відгуків: {e}")
            return []


# Роутер для обробки рейтингів
rating_router = Router()

# Глобальний менеджер рейтингів
rating_manager = None


def init_rating_manager(db_manager):
    """Ініціалізація менеджера рейтингів"""
    global rating_manager
    try:
        rating_manager = RatingManager(db_manager)
        logger.info("RatingManager успішно ініціалізовано")
        return rating_manager
    except Exception as e:
        logger.error(f"Помилка ініціалізації RatingManager: {e}")
        raise


def build_lesson_confirmation_keyboard(lesson_id: int, role: str) -> InlineKeyboardMarkup:
    """Створює клавіатуру для підтвердження уроку"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="✅ Так, урок відбувся",
                callback_data=f"confirm_lesson:{role}:{lesson_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Ні, урок не відбувся",
                callback_data=f"deny_lesson:{role}:{lesson_id}"
            )
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_rating_keyboard(lesson_id: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру для оцінювання"""
    keyboard = []

    # Рядок з оцінками
    rating_row = []
    for i in range(1, 6):
        stars = "⭐" * i
        rating_row.append(
            InlineKeyboardButton(
                text=stars,
                callback_data=f"rate_tutor:{lesson_id}:{i}"
            )
        )

    keyboard.append(rating_row)

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_comment_keyboard(lesson_id: int, rating: int) -> InlineKeyboardMarkup:
    """Створює клавіатуру для додавання коментаря"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="💬 Додати коментар",
                callback_data=f"add_comment:{lesson_id}:{rating}"
            )
        ],
        [
            InlineKeyboardButton(
                text="⏭ Пропустити",
                callback_data=f"skip_comment:{lesson_id}:{rating}"
            )
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_denial_reasons_keyboard(lesson_id: int, role: str) -> InlineKeyboardMarkup:
    """Створює клавіатуру з причинами відмови від уроку"""
    keyboard = [
        [
            InlineKeyboardButton(
                text="🚫 Репетитор не з'явився",
                callback_data=f"denial_reason:{lesson_id}:{role}:tutor_absent"
            )
        ],
        [
            InlineKeyboardButton(
                text="🚫 Учень не з'явився",
                callback_data=f"denial_reason:{lesson_id}:{role}:student_absent"
            )
        ],
        [
            InlineKeyboardButton(
                text="📅 Урок перенесено",
                callback_data=f"denial_reason:{lesson_id}:{role}:rescheduled"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Урок скасовано",
                callback_data=f"denial_reason:{lesson_id}:{role}:cancelled"
            )
        ],
        [
            InlineKeyboardButton(
                text="📝 Інша причина",
                callback_data=f"denial_reason:{lesson_id}:{role}:other"
            )
        ],
        [
            InlineKeyboardButton(
                text="🔙 Назад",
                callback_data=f"back_to_confirmation:{lesson_id}:{role}"
            )
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


async def send_lesson_confirmation_request(bot, lesson_data: Dict):
    """Надіслати запит на підтвердження уроку обом учасникам"""
    lesson_id = lesson_data.get('id')
    student_id = lesson_data.get('student_id')
    tutor_id = lesson_data.get('tutor_id')
    subject = lesson_data.get('subject', 'Предмет')

    # Створюємо запис підтвердження
    if rating_manager:
        rating_manager.create_lesson_confirmation(lesson_id, student_id, tutor_id)

    # Повідомлення для учня
    student_text = (
        f"📚 <b>Підтвердження уроку</b>\n\n"
        f"Чи відбувся урок з предмету <b>{subject}</b>?\n"
        f"Будь ласка, підтвердіть проведення уроку."
    )

    try:
        await bot.send_message(
            student_id,
            student_text,
            parse_mode="HTML",
            reply_markup=build_lesson_confirmation_keyboard(lesson_id, "student")
        )
    except Exception as e:
        logger.error(f"Помилка надсилання підтвердження учню {student_id}: {e}")

    # Повідомлення для репетитора
    tutor_text = (
        f"📚 <b>Підтвердження уроку</b>\n\n"
        f"Чи провели ви урок з предмету <b>{subject}</b>?\n"
        f"Будь ласка, підтвердіть проведення уроку."
    )

    try:
        await bot.send_message(
            tutor_id,
            tutor_text,
            parse_mode="HTML",
            reply_markup=build_lesson_confirmation_keyboard(lesson_id, "tutor")
        )
    except Exception as e:
        logger.error(f"Помилка надсилання підтвердження репетитору {tutor_id}: {e}")


@rating_router.callback_query(F.data.startswith("confirm_lesson:"))
async def handle_lesson_confirmation(callback: types.CallbackQuery):
    """Обробити підтвердження уроку"""
    await callback.answer()

    try:
        _, role, lesson_id = callback.data.split(":")
        lesson_id = int(lesson_id)
        user_id = callback.from_user.id

        if not rating_manager:
            await callback.message.answer("❌ Помилка системи рейтингу")
            return

        # Підтверджуємо урок відповідно до ролі
        if role == "student":
            success = rating_manager.confirm_lesson_by_student(lesson_id, user_id)
        else:  # tutor
            success = rating_manager.confirm_lesson_by_tutor(lesson_id, user_id)

        if not success:
            await callback.message.answer("❌ Помилка підтвердження уроку")
            return

        # Видаляємо клавіатуру
        try:
            await callback.message.edit_reply_markup()
        except:
            pass

        await callback.message.answer("✅ Дякуємо за підтвердження!")

        # Перевіряємо чи обидва підтвердили
        both_confirmed, confirmation_data = rating_manager.check_both_confirmed(lesson_id)

        logger.info(
            f"handle_lesson_confirmation: both_confirmed={both_confirmed}, confirmation_data={confirmation_data}")

        if both_confirmed:
            logger.info(f"🎉 Обидва підтвердили урок {lesson_id}! Оновлюємо статус на completed...")
            # Оновлюємо статус уроку на 'completed'
            lesson_data = None
            try:
                import database
                with database.db_manager.get_connection() as conn:
                    cursor = conn.cursor(dictionary=True, buffered=True)
                    cursor.execute("""
                        UPDATE lessons SET status = 'completed' WHERE id = %s
                    """, (lesson_id,))
                    conn.commit()

                    # Отримуємо дані уроку для нарахування комісії
                    cursor.execute("""
                        SELECT l.*, t.price 
                        FROM lessons l
                        JOIN tutors t ON l.tutor_id = t.user_id
                        WHERE l.id = %s
                    """, (lesson_id,))
                    lesson_data = cursor.fetchone()

            except Exception as e:
                logger.error(f"Помилка оновлення статусу уроку: {e}")

            # Нараховуємо комісію (поза блоком with щоб з'єднання закрилось)
            if lesson_data:
                try:
                    from commission import charge_lesson_commission, commission_manager

                    logger.info(f"Нарахування комісії для уроку #{lesson_id}")

                    # Отримуємо ціну репетитора
                    price_str = lesson_data.get('price', '0')
                    logger.info(f"Ціна з БД: {price_str}")

                    # Витягуємо число з ціни (наприклад "300 грн/год" -> 300)
                    import re
                    price_match = re.search(r'(\d+)', str(price_str))
                    lesson_price = float(price_match.group(1)) if price_match else 0

                    duration = lesson_data.get('duration', 60) or 60

                    logger.info(
                        f"Ціна: {lesson_price}, тривалість: {duration}, manager: {commission_manager is not None}")

                    if lesson_price > 0:
                        if commission_manager:
                            await charge_lesson_commission(
                                callback.bot,
                                confirmation_data['tutor_id'],
                                lesson_id,
                                lesson_price,
                                duration
                            )
                            logger.info(f"✅ Комісію нараховано для уроку #{lesson_id}")
                        else:
                            logger.error("❌ commission_manager не ініціалізований!")
                    else:
                        logger.warning(f"Комісію не нараховано: price={lesson_price}")
                except Exception as e:
                    logger.error(f"Помилка нарахування комісії: {e}", exc_info=True)

            # Отримуємо дані для повідомлення в адмін чат
            import database
            student_data = database.db_manager.get_student_by_user_id(confirmation_data['student_id'])
            tutor_data = database.db_manager.get_tutor_by_user_id(confirmation_data['tutor_id'])

            student_name = student_data.get('name', 'Невідомий') if student_data else 'Невідомий'
            student_tg = student_data.get('telegram_username', '') if student_data else ''
            tutor_name = tutor_data.get('name', 'Невідомий') if tutor_data else 'Невідомий'
            tutor_tg = tutor_data.get('telegram_username', '') if tutor_data else ''

            # Надсилаємо повідомлення в адмін чат
            admin_text = (
                f"✅ <b>Урок підтверджено!</b>\n\n"
                f"👨‍🏫 Репетитор: {tutor_name} ({tutor_tg})\n"
                f"👨‍🎓 Учень: {student_name} ({student_tg})\n"
                f"📅 Урок #{lesson_id} успішно проведено"
            )

            try:
                await callback.bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="HTML")
            except Exception as e:
                logger.error(f"Помилка надсилання в адмін чат: {e}")

            # Сповіщаємо іншу сторону про підтвердження
            if role == "student":
                # Учень підтвердив - сповіщаємо репетитора
                try:
                    await callback.bot.send_message(
                        confirmation_data['tutor_id'],
                        f"✅ <b>Урок підтверджено!</b>\n\n"
                        f"Учень {student_name} підтвердив проведення уроку #{lesson_id}.",
                        parse_mode="HTML"
                    )
                except Exception as e:
                    logger.error(f"Помилка сповіщення репетитора: {e}")

                # Пропонуємо учню оцінити (той хто підтвердив)
                await callback.message.answer(
                    "🌟 <b>Оцініть репетитора</b>\n\n"
                    "Будь ласка, поставте оцінку від 1 до 5 зірок:",
                    parse_mode="HTML",
                    reply_markup=build_rating_keyboard(lesson_id)
                )
            else:
                # Репетитор підтвердив останнім - сповіщаємо учня і пропонуємо оцінити
                try:
                    await callback.bot.send_message(
                        confirmation_data['student_id'],
                        f"✅ <b>Урок підтверджено!</b>\n\n"
                        f"Репетитор {tutor_name} підтвердив проведення уроку #{lesson_id}.\n\n"
                        f"🌟 <b>Оцініть репетитора</b>\n\n"
                        f"Будь ласка, поставте оцінку від 1 до 5 зірок:",
                        parse_mode="HTML",
                        reply_markup=build_rating_keyboard(lesson_id)
                    )
                except Exception as e:
                    logger.error(f"Помилка сповіщення учня: {e}")

    except Exception as e:
        logger.error(f"Помилка обробки підтвердження: {e}")
        await callback.message.answer("❌ Помилка обробки підтвердження")


@rating_router.callback_query(F.data.startswith("deny_lesson:"))
async def handle_lesson_denial(callback: types.CallbackQuery):
    """Обробити відмову від уроку - показати причини"""
    await callback.answer()

    try:
        _, role, lesson_id = callback.data.split(":")

        # Видаляємо стару клавіатуру
        try:
            await callback.message.edit_reply_markup()
        except:
            pass

        # Показуємо клавіатуру з причинами
        await callback.message.answer(
            "❌ <b>Урок не відбувся</b>\n\n"
            "Будь ласка, вкажіть причину:",
            parse_mode="HTML",
            reply_markup=build_denial_reasons_keyboard(int(lesson_id), role)
        )

    except Exception as e:
        logger.error(f"Помилка обробки відмови: {e}")


@rating_router.callback_query(F.data.startswith("denial_reason:"))
async def handle_denial_reason(callback: types.CallbackQuery, state: FSMContext):
    """Обробити вибір причини відмови"""
    await callback.answer()

    try:
        parts = callback.data.split(":")
        lesson_id = int(parts[1])
        role = parts[2]
        reason = parts[3]

        # Видаляємо клавіатуру
        try:
            await callback.message.edit_reply_markup()
        except:
            pass

        # Якщо "Інша причина" - запитуємо текст
        if reason == "other":
            await state.update_data(lesson_id=lesson_id, role=role)
            await state.set_state(RatingStates.waiting_for_denial_reason)

            await callback.message.answer(
                "📝 Напишіть причину, чому урок не відбувся:"
            )
            return

        # Визначаємо текст причини
        reason_texts = {
            "tutor_absent": "Репетитор не з'явився",
            "student_absent": "Учень не з'явився",
            "rescheduled": "Урок перенесено",
            "cancelled": "Урок скасовано"
        }
        reason_text = reason_texts.get(reason, reason)

        # Зберігаємо інформацію та сповіщаємо
        await process_denial_with_reason(callback, lesson_id, role, reason_text)

    except Exception as e:
        logger.error(f"Помилка обробки причини відмови: {e}")
        await callback.message.answer("❌ Помилка обробки")


@rating_router.message(RatingStates.waiting_for_denial_reason)
async def process_custom_denial_reason(message: types.Message, state: FSMContext):
    """Обробити власну причину відмови"""
    reason_text = message.text

    if not reason_text or len(reason_text) > 500:
        await message.answer("❌ Причина має бути від 1 до 500 символів")
        return

    data = await state.get_data()
    lesson_id = data.get('lesson_id')
    role = data.get('role')

    await state.clear()

    # Створюємо фейковий callback для використання спільної функції
    class FakeCallback:
        def __init__(self, msg):
            self.message = msg
            self.from_user = msg.from_user
            self.bot = msg.bot

    fake_callback = FakeCallback(message)
    await process_denial_with_reason(fake_callback, lesson_id, role, reason_text)


async def process_denial_with_reason(callback, lesson_id: int, role: str, reason_text: str):
    """Обробити відмову з причиною та надіслати сповіщення"""
    try:
        user_id = callback.from_user.id

        # Отримуємо дані уроку
        import database

        if not database.db_manager:
            await callback.message.answer("❌ Помилка бази даних")
            return

        # Отримуємо інформацію про урок
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM lessons WHERE id = %s", (lesson_id,))
            lesson = cursor.fetchone()

            if not lesson:
                await callback.message.answer("❌ Урок не знайдено")
                return

            # Оновлюємо статус уроку на "cancelled"
            cursor.execute("""
                UPDATE lessons SET status = 'cancelled' WHERE id = %s
            """, (lesson_id,))
            conn.commit()

        student_id = lesson.get('student_id')
        tutor_id = lesson.get('tutor_id')

        # Отримуємо дані користувачів
        student_data = database.db_manager.get_student_by_user_id(student_id)
        tutor_data = database.db_manager.get_tutor_by_user_id(tutor_id)

        student_name = student_data.get('name', 'Невідомий') if student_data else 'Невідомий'
        student_tg = student_data.get('telegram_username', '') if student_data else ''
        tutor_name = tutor_data.get('name', 'Невідомий') if tutor_data else 'Невідомий'
        tutor_tg = tutor_data.get('telegram_username', '') if tutor_data else ''

        # Визначаємо хто відмовив
        if role == "student":
            reporter = f"{student_name} (@{student_tg})" if student_tg else student_name
            reporter_role = "Учень"
        else:
            reporter = f"{tutor_name} (@{tutor_tg})" if tutor_tg else tutor_name
            reporter_role = "Репетитор"

        # Надсилаємо в адмін чат
        admin_text = (
            f"❌ <b>Урок не відбувся!</b>\n\n"
            f"👨‍🏫 Репетитор: {tutor_name} (@{tutor_tg})\n"
            f"👨‍🎓 Учень: {student_name} (@{student_tg})\n"
            f"📅 Урок #{lesson_id}\n\n"
            f"📝 <b>Причина:</b> {reason_text}\n"
            f"👤 <b>Повідомив:</b> {reporter_role}"
        )

        try:
            await callback.bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Помилка надсилання в адмін чат: {e}")

        # Повідомляємо іншого учасника
        if role == "student":
            other_user_id = tutor_id
            other_text = (
                f"ℹ️ <b>Урок не підтверджено</b>\n\n"
                f"Учень {student_name} повідомив, що урок не відбувся.\n"
                f"Причина: {reason_text}"
            )
        else:
            other_user_id = student_id
            other_text = (
                f"ℹ️ <b>Урок не підтверджено</b>\n\n"
                f"Репетитор {tutor_name} повідомив, що урок не відбувся.\n"
                f"Причина: {reason_text}"
            )

        try:
            await callback.bot.send_message(other_user_id, other_text, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Помилка сповіщення іншого учасника: {e}")

        await callback.message.answer(
            "✅ Дякуємо за інформацію!\n\n"
            "Адміністратор буде повідомлений про ситуацію."
        )

        logger.info(f"Урок #{lesson_id} відхилено. Причина: {reason_text}. Повідомив: {role}")

    except Exception as e:
        logger.error(f"Помилка обробки відмови з причиною: {e}")
        await callback.message.answer("❌ Помилка обробки")


@rating_router.callback_query(F.data.startswith("back_to_confirmation:"))
async def back_to_confirmation(callback: types.CallbackQuery):
    """Повернутися до підтвердження уроку"""
    await callback.answer()

    try:
        _, lesson_id, role = callback.data.split(":")
        lesson_id = int(lesson_id)

        # Видаляємо клавіатуру
        try:
            await callback.message.edit_reply_markup()
        except:
            pass

        await callback.message.answer(
            "📚 <b>Підтвердження уроку</b>\n\n"
            "Чи відбувся урок?",
            parse_mode="HTML",
            reply_markup=build_lesson_confirmation_keyboard(lesson_id, role)
        )

    except Exception as e:
        logger.error(f"Помилка повернення до підтвердження: {e}")


@rating_router.callback_query(F.data.startswith("rate_tutor:"))
async def handle_rating(callback: types.CallbackQuery):
    """Обробити оцінку репетитора"""
    await callback.answer()

    try:
        _, lesson_id, rating = callback.data.split(":")
        lesson_id = int(lesson_id)
        rating = int(rating)

        # Видаляємо клавіатуру
        try:
            await callback.message.edit_reply_markup()
        except:
            pass

        stars = "⭐" * rating
        await callback.message.answer(
            f"Ви поставили оцінку: {stars}\n\n"
            f"Бажаєте додати коментар?",
            reply_markup=build_comment_keyboard(lesson_id, rating)
        )

    except Exception as e:
        logger.error(f"Помилка обробки рейтингу: {e}")


@rating_router.callback_query(F.data.startswith("add_comment:"))
async def request_comment(callback: types.CallbackQuery, state: FSMContext):
    """Запит на додавання коментаря"""
    await callback.answer()

    try:
        _, lesson_id, rating = callback.data.split(":")

        await state.update_data(lesson_id=int(lesson_id), rating=int(rating))
        await state.set_state(RatingStates.waiting_for_comment)

        # Видаляємо клавіатуру
        try:
            await callback.message.edit_reply_markup()
        except:
            pass

        await callback.message.answer(
            "💬 Напишіть ваш відгук про репетитора:\n\n"
            "(Надішліть текстове повідомлення)"
        )

    except Exception as e:
        logger.error(f"Помилка запиту коментаря: {e}")


@rating_router.message(RatingStates.waiting_for_comment)
async def process_comment(message: types.Message, state: FSMContext):
    """Обробити коментар від учня"""
    comment = message.text

    if not comment or len(comment) > 500:
        await message.answer("❌ Коментар має бути від 1 до 500 символів")
        return

    data = await state.get_data()
    lesson_id = data.get('lesson_id')
    rating = data.get('rating')
    student_id = message.from_user.id

    if not rating_manager:
        await message.answer("❌ Помилка системи рейтингу")
        await state.clear()
        return

    # Отримуємо дані підтвердження для отримання tutor_id
    _, confirmation = rating_manager.check_both_confirmed(lesson_id)

    if not confirmation:
        await message.answer("❌ Помилка: урок не знайдено")
        await state.clear()
        return

    tutor_id = confirmation.get('tutor_id')

    # Додаємо рейтинг з коментарем
    success = rating_manager.add_rating(lesson_id, student_id, tutor_id, rating, comment)

    if success:
        stars = "⭐" * rating
        await message.answer(
            f"✅ <b>Дякуємо за ваш відгук!</b>\n\n"
            f"Оцінка: {stars}\n"
            f"Коментар збережено.",
            parse_mode="HTML"
        )

        # Повідомляємо репетитора про новий відгук
        try:
            await message.bot.send_message(
                tutor_id,
                f"📝 <b>Новий відгук!</b>\n\n"
                f"Оцінка: {stars}\n"
                f"Коментар: {comment}",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося повідомити репетитора: {e}")
    else:
        await message.answer("❌ Помилка збереження відгуку")

    await state.clear()


@rating_router.callback_query(F.data.startswith("skip_comment:"))
async def skip_comment(callback: types.CallbackQuery):
    """Пропустити додавання коментаря"""
    await callback.answer()

    try:
        _, lesson_id, rating = callback.data.split(":")
        lesson_id = int(lesson_id)
        rating = int(rating)

        student_id = callback.from_user.id

        if not rating_manager:
            await callback.message.answer("❌ Помилка системи рейтингу")
            return

        # Отримуємо дані підтвердження
        _, confirmation = rating_manager.check_both_confirmed(lesson_id)

        if not confirmation:
            await callback.message.answer("❌ Помилка: урок не знайдено")
            return

        tutor_id = confirmation.get('tutor_id')

        # Додаємо рейтинг без коментаря
        success = rating_manager.add_rating(lesson_id, student_id, tutor_id, rating, None)

        if success:
            stars = "⭐" * rating

            # Видаляємо клавіатуру
            try:
                await callback.message.edit_reply_markup()
            except:
                pass

            await callback.message.answer(
                f"✅ <b>Дякуємо за оцінку!</b>\n\n"
                f"Ваша оцінка: {stars}",
                parse_mode="HTML"
            )

            # Повідомляємо репетитора
            try:
                await callback.bot.send_message(
                    tutor_id,
                    f"⭐ <b>Нова оцінка!</b>\n\n"
                    f"Учень поставив вам {stars}",
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.error(f"Не вдалося повідомити репетитора: {e}")
        else:
            await callback.message.answer("❌ Помилка збереження оцінки")

    except Exception as e:
        logger.error(f"Помилка пропуску коментаря: {e}")


def format_tutor_rating_info(tutor_id: int) -> str:
    """Форматувати інформацію про рейтинг репетитора"""
    if not rating_manager:
        return ""

    summary = rating_manager.get_tutor_rating_summary(tutor_id)

    if not summary or summary['total_ratings'] == 0:
        return "⭐ Рейтинг: Ще немає оцінок"

    avg_rating = summary['average_rating']
    total = summary['total_ratings']

    # Створюємо візуалізацію рейтингу
    stars_full = int(avg_rating)
    stars_half = 1 if (avg_rating - stars_full) >= 0.5 else 0
    stars_empty = 5 - stars_full - stars_half

    stars_display = "⭐" * stars_full
    if stars_half:
        stars_display += "✨"
    stars_display += "☆" * stars_empty

    text = (
        f"⭐ <b>Рейтинг:</b> {stars_display} {avg_rating:.1f}/5.0\n"
        f"📊 <b>Всього оцінок:</b> {total}\n\n"
    )

    # Детальна статистика
    if total > 0:
        text += "<b>Розподіл оцінок:</b>\n"
        for i in range(5, 0, -1):
            count = summary[f'rating_{i}_count']
            if count > 0:
                percentage = (count / total) * 100
                bar_length = int(percentage / 10)
                bar = "▓" * bar_length + "░" * (10 - bar_length)
                text += f"{i}⭐ {bar} {count} ({percentage:.0f}%)\n"

    return text


def format_tutor_reviews(tutor_id: int, limit: int = 5) -> str:
    """Форматувати відгуки про репетитора"""
    if not rating_manager:
        return ""

    reviews = rating_manager.get_tutor_reviews(tutor_id, limit)

    if not reviews:
        return ""

    text = "\n📝 <b>Останні відгуки:</b>\n\n"

    for review in reviews:
        student_name = review.get('student_name', 'Учень')
        rating = review.get('rating', 0)
        comment = review.get('comment', '')
        date = review.get('created_at')

        stars = "⭐" * rating

        if date:
            date_str = date.strftime('%d.%m.%Y')
        else:
            date_str = ""

        text += f"{stars} <b>{student_name}</b> • {date_str}\n"
        text += f"{comment}\n\n"

    return text


def register_rating_router(dp):
    """Реєструє роутер системи рейтингу"""
    dp.include_router(rating_router)