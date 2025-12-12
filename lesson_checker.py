# lesson_checker.py - Модуль для автоматичної перевірки закінчених уроків
import logging
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict
import pytz

logger = logging.getLogger(__name__)

# Київський часовий пояс
KYIV_TZ = pytz.timezone('Europe/Kyiv')


def get_kyiv_now():
    """Отримати поточний час в Києві"""
    return datetime.now(KYIV_TZ)


class LessonChecker:
    """Клас для автоматичної перевірки та обробки закінчених уроків"""

    def __init__(self, bot, db_manager, rating_manager):
        self.bot = bot
        self.db_manager = db_manager
        self.rating_manager = rating_manager
        self.checked_lessons = set()
        self.running = False

    async def check_completed_lessons(self):
        """Перевірити уроки, які мали закінчитися"""
        try:
            now = get_kyiv_now()
            now_naive = now.replace(tzinfo=None)  # Для порівняння з naive datetime
            logger.debug(f"Перевірка уроків о {now.strftime('%Y-%m-%d %H:%M:%S')} (Київ)")

            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True, buffered=True)

                # Спрощений запит - шукаємо уроки зі статусом 'scheduled'
                # де дата+час+тривалість вже минули
                cursor.execute("""
                    SELECT l.id, l.student_id, l.tutor_id, l.lesson_date, 
                           l.lesson_time, l.duration, l.subject, l.status
                    FROM lessons l
                    WHERE l.status = 'scheduled'
                    AND l.lesson_date <= CURDATE()
                """)

                lessons = cursor.fetchall()
                logger.debug(f"Знайдено {len(lessons)} уроків зі статусом scheduled")

                for lesson in lessons:
                    lesson_id = lesson['id']

                    # Перевіряємо чи вже обробляли
                    if lesson_id in self.checked_lessons:
                        continue

                    # Перевіряємо чи урок вже закінчився
                    lesson_date = lesson['lesson_date']
                    lesson_time = lesson['lesson_time']
                    duration = lesson['duration'] or 60

                    # Конвертуємо в datetime
                    if isinstance(lesson_date, str):
                        lesson_date = datetime.strptime(lesson_date, '%Y-%m-%d').date()

                    # Обробка lesson_time
                    if lesson_time:
                        if isinstance(lesson_time, timedelta):
                            # timedelta з MySQL
                            total_seconds = int(lesson_time.total_seconds())
                            hours = total_seconds // 3600
                            minutes = (total_seconds % 3600) // 60
                            lesson_time_obj = datetime.strptime(f"{hours}:{minutes}", "%H:%M").time()
                        elif isinstance(lesson_time, str):
                            lesson_time_obj = datetime.strptime(lesson_time, '%H:%M').time()
                        else:
                            lesson_time_obj = lesson_time
                    else:
                        lesson_time_obj = datetime.strptime('00:00', '%H:%M').time()

                    # Створюємо повний datetime уроку (naive для порівняння)
                    lesson_datetime = datetime.combine(lesson_date, lesson_time_obj)
                    lesson_end = lesson_datetime + timedelta(minutes=duration)

                    logger.debug(
                        f"Урок #{lesson_id}: початок={lesson_datetime}, кінець={lesson_end}, зараз={now_naive}")

                    # Якщо урок ще не закінчився - пропускаємо
                    if lesson_end > now_naive:
                        continue

                    # Якщо урок закінчився більше 24 години тому - пропускаємо
                    if lesson_end < now_naive - timedelta(hours=24):
                        continue

                    # Перевіряємо чи немає вже запису підтвердження
                    cursor.execute("""
                        SELECT id FROM lesson_confirmations WHERE lesson_id = %s
                    """, (lesson_id,))

                    if cursor.fetchone():
                        self.checked_lessons.add(lesson_id)
                        continue

                    logger.info(f"Урок #{lesson_id} закінчився, надсилаю запити на підтвердження")

                    self.checked_lessons.add(lesson_id)

                    # Оновлюємо статус
                    cursor.execute("""
                        UPDATE lessons SET status = 'pending_confirmation' WHERE id = %s
                    """, (lesson_id,))
                    conn.commit()

                    # Отримуємо предмет
                    subject = lesson.get('subject') or ''
                    if not subject.strip():
                        cursor.execute("""
                            SELECT student_subjects FROM applications 
                            WHERE student_id = %s AND tutor_id = %s AND status = 'accepted'
                            LIMIT 1
                        """, (lesson['student_id'], lesson['tutor_id']))
                        app_result = cursor.fetchone()
                        if app_result and app_result.get('student_subjects'):
                            import json
                            try:
                                subjects_list = app_result['student_subjects']
                                if isinstance(subjects_list, str):
                                    subjects_list = json.loads(subjects_list)
                                if subjects_list and isinstance(subjects_list, list):
                                    subject = ", ".join(subjects_list[:2])
                            except:
                                pass
                        if not subject:
                            subject = "Урок"
                        lesson['subject'] = subject

                    # Надсилаємо запити
                    try:
                        from rating_system import send_lesson_confirmation_request
                        await send_lesson_confirmation_request(self.bot, lesson)
                        logger.info(f"✅ Надіслано запити для уроку #{lesson_id}")
                    except Exception as e:
                        logger.error(f"❌ Помилка надсилання для уроку #{lesson_id}: {e}")

                # Очищаємо кеш
                if len(self.checked_lessons) > 500:
                    self.checked_lessons.clear()

        except Exception as e:
            logger.error(f"Помилка при перевірці уроків: {e}", exc_info=True)

    async def start_checking(self, interval_minutes: int = 2):
        """Запустити періодичну перевірку уроків"""
        self.running = True
        logger.info(f"✅ Lesson checker запущено (інтервал: {interval_minutes} хв)")

        # Перша перевірка одразу при старті
        await asyncio.sleep(10)  # Даємо час на ініціалізацію

        while self.running:
            try:
                await self.check_completed_lessons()
            except Exception as e:
                logger.error(f"Помилка в циклі перевірки: {e}")

            await asyncio.sleep(interval_minutes * 60)

    def stop(self):
        """Зупинити перевірку"""
        self.running = False
        logger.info("Lesson checker зупинено")


_lesson_checker = None


def setup_lesson_checker(bot, db_manager, rating_manager):
    """Налаштувати та запустити перевірку уроків"""
    global _lesson_checker

    _lesson_checker = LessonChecker(bot, db_manager, rating_manager)
    asyncio.create_task(_lesson_checker.start_checking())

    logger.info("✅ Lesson checker налаштовано")
    return _lesson_checker


def get_lesson_checker():
    """Отримати екземпляр lesson checker"""
    return _lesson_checker