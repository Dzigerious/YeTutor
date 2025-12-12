# applications.py - Система заявок між учнями та репетиторами
# Оновлена логіка: дозволяє повторні заявки, забороняє заявки на один предмет 2 репетиторам
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple
import mysql.connector
import json

logger = logging.getLogger(__name__)


class ApplicationManager:
    """Менеджер для роботи з заявками"""

    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._init_applications_table()

    def _init_applications_table(self):
        """Ініціалізація таблиці заявок"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Перевіряємо чи існує таблиця
                cursor.execute("SHOW TABLES LIKE 'applications'")
                table_exists = cursor.fetchone()

                if not table_exists:
                    # Створюємо нову таблицю БЕЗ унікального ключа на (student_id, tutor_id, status)
                    cursor.execute("""
                    CREATE TABLE applications (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        student_id BIGINT NOT NULL,
                        tutor_id BIGINT NOT NULL,
                        student_name VARCHAR(255) NOT NULL,
                        tutor_name VARCHAR(255) NOT NULL,
                        student_subjects JSON,
                        student_telegram VARCHAR(100),
                        tutor_telegram VARCHAR(100),
                        status ENUM('pending', 'accepted', 'rejected', 'ended') DEFAULT 'pending',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        INDEX idx_student_id (student_id),
                        INDEX idx_tutor_id (tutor_id),
                        INDEX idx_status (status)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                    """)
                    logger.info("Таблиця applications створена")
                else:
                    # Видаляємо старий унікальний ключ якщо він існує
                    try:
                        cursor.execute("SHOW INDEX FROM applications WHERE Key_name = 'unique_application'")
                        if cursor.fetchone():
                            cursor.execute("ALTER TABLE applications DROP INDEX unique_application")
                            logger.info("Видалено унікальний ключ unique_application")
                    except:
                        pass

                    # Додаємо статус 'ended' якщо його немає
                    try:
                        cursor.execute("""
                            ALTER TABLE applications 
                            MODIFY COLUMN status ENUM('pending', 'accepted', 'rejected', 'ended') DEFAULT 'pending'
                        """)
                    except:
                        pass

                conn.commit()
                logger.info("Таблиця заявок успішно ініціалізована")

        except mysql.connector.Error as e:
            logger.error(f"Помилка ініціалізації таблиці заявок: {e}")
            raise

    def check_subject_conflict(self, student_id: int, tutor_id: int, subjects: List[str]) -> Tuple[bool, str]:
        """
        Перевірити чи є конфлікт по предметах.
        Повертає (has_conflict, conflict_message)

        Правило: не можна мати активну заявку (pending/accepted) до іншого репетитора
        з таким самим предметом
        """
        if not subjects:
            return False, ""

        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                # Шукаємо активні заявки учня до ІНШИХ репетиторів
                cursor.execute("""
                    SELECT tutor_id, tutor_name, student_subjects 
                    FROM applications 
                    WHERE student_id = %s 
                    AND tutor_id != %s 
                    AND status IN ('pending', 'accepted')
                """, (student_id, tutor_id))

                existing_apps = cursor.fetchall()

                for app in existing_apps:
                    app_subjects = app.get('student_subjects')
                    if app_subjects:
                        try:
                            if isinstance(app_subjects, str):
                                app_subjects = json.loads(app_subjects)
                        except:
                            app_subjects = []

                        # Перевіряємо перетин предметів
                        common_subjects = set(subjects) & set(app_subjects)
                        if common_subjects:
                            conflict_subjects = ", ".join(common_subjects)
                            tutor_name = app.get('tutor_name', 'інший репетитор')
                            return True, (
                                f"⚠️ У вас вже є активна заявка на предмет(и): "
                                f"<b>{conflict_subjects}</b> до репетитора <b>{tutor_name}</b>.\n\n"
                                f"Ви не можете подати заявку на той самий предмет іншому репетитору."
                            )

                return False, ""

        except mysql.connector.Error as e:
            logger.error(f"Помилка перевірки конфлікту предметів: {e}")
            return False, ""

    def can_create_application(self, student_id: int, tutor_id: int, subjects: List[str] = None) -> Tuple[bool, str]:
        """
        Перевірити чи можна створити заявку.
        Повертає (can_create, message)
        """
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                # 1. Перевіряємо чи є pending заявка до цього репетитора
                cursor.execute("""
                    SELECT id FROM applications 
                    WHERE student_id = %s AND tutor_id = %s AND status = 'pending'
                """, (student_id, tutor_id))

                if cursor.fetchone():
                    return False, "⚠️ Ви вже подали заявку до цього репетитора!\nОчікуйте на відповідь."

                # 2. Перевіряємо чи є активна співпраця (accepted) з цим репетитором
                cursor.execute("""
                    SELECT id FROM applications 
                    WHERE student_id = %s AND tutor_id = %s AND status = 'accepted'
                """, (student_id, tutor_id))

                if cursor.fetchone():
                    return False, "⚠️ Ви вже співпрацюєте з цим репетитором!"

                # 3. Перевіряємо конфлікт предметів з іншими репетиторами
                if subjects:
                    has_conflict, conflict_msg = self.check_subject_conflict(student_id, tutor_id, subjects)
                    if has_conflict:
                        return False, conflict_msg

                return True, ""

        except mysql.connector.Error as e:
            logger.error(f"Помилка перевірки можливості створення заявки: {e}")
            return False, "❌ Помилка перевірки. Спробуйте пізніше."

    def create_application(self, student_id: int, tutor_id: int,
                           student_data: Dict, tutor_data: Dict,
                           selected_subjects: List[str] = None) -> Optional[int]:
        """Створити нову заявку"""
        try:
            # Використовуємо вибрані предмети або всі предмети учня
            subjects = selected_subjects or student_data.get('subjects', [])

            # Перевіряємо чи можна створити заявку
            can_create, message = self.can_create_application(student_id, tutor_id, subjects)
            if not can_create:
                logger.info(f"Заявку не створено: {message}")
                return None

            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Підготовка даних
                student_subjects_json = json.dumps(subjects, ensure_ascii=False)
                student_telegram = student_data.get('telegram_username', '')
                tutor_telegram = tutor_data.get('telegram_username', '')

                # Додаємо @ якщо немає
                if student_telegram and not student_telegram.startswith('@'):
                    student_telegram = f"@{student_telegram}"
                if tutor_telegram and not tutor_telegram.startswith('@'):
                    tutor_telegram = f"@{tutor_telegram}"

                query = """
                INSERT INTO applications 
                (student_id, tutor_id, student_name, tutor_name, 
                 student_subjects, student_telegram, tutor_telegram, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
                """

                values = (
                    student_id,
                    tutor_id,
                    student_data.get('name', 'Невідомий'),
                    tutor_data.get('name', 'Невідомий'),
                    student_subjects_json,
                    student_telegram,
                    tutor_telegram
                )

                cursor.execute(query, values)
                conn.commit()
                app_id = cursor.lastrowid

                logger.info(
                    f"Заявку створено: ID={app_id}, student={student_id}, tutor={tutor_id}, subjects={subjects}")
                return app_id

        except mysql.connector.Error as e:
            logger.error(f"Помилка створення заявки: {e}")
            return None
        except Exception as e:
            logger.error(f"Неочікувана помилка при створенні заявки: {e}")
            return None

    def get_pending_applications_for_tutor(self, tutor_id: int) -> List[Dict]:
        """Отримати всі заявки на розгляді для репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                cursor.execute("""
                SELECT * FROM applications 
                WHERE tutor_id = %s AND status = 'pending'
                ORDER BY created_at DESC
                """, (tutor_id,))

                results = cursor.fetchall()
                for result in results:
                    if result.get('student_subjects'):
                        try:
                            result['student_subjects'] = json.loads(result['student_subjects'])
                        except:
                            result['student_subjects'] = []

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання заявок: {e}")
            return []

    def get_applications_count_for_tutor(self, tutor_id: int) -> int:
        """Отримати кількість нових заявок для репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                SELECT COUNT(*) FROM applications 
                WHERE tutor_id = %s AND status = 'pending'
                """, (tutor_id,))
                return cursor.fetchone()[0]
        except mysql.connector.Error as e:
            logger.error(f"Помилка підрахунку заявок: {e}")
            return 0

    def get_application_by_id(self, app_id: int) -> Optional[Dict]:
        """Отримати заявку за ID"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM applications WHERE id = %s", (app_id,))
                result = cursor.fetchone()

                if result and result.get('student_subjects'):
                    try:
                        result['student_subjects'] = json.loads(result['student_subjects'])
                    except:
                        result['student_subjects'] = []

                return result
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання заявки: {e}")
            return None

    def update_application_status(self, app_id: int, status: str) -> bool:
        """Оновити статус заявки"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                UPDATE applications 
                SET status = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                """, (status, app_id))
                conn.commit()

                success = cursor.rowcount > 0
                if success:
                    logger.info(f"Статус заявки {app_id} оновлено на {status}")
                return success
        except mysql.connector.Error as e:
            logger.error(f"Помилка оновлення статусу заявки: {e}")
            return False

    def end_collaboration(self, student_id: int, tutor_id: int) -> bool:
        """Завершити співпрацю (змінити статус accepted на ended)"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                UPDATE applications 
                SET status = 'ended', updated_at = CURRENT_TIMESTAMP
                WHERE student_id = %s AND tutor_id = %s AND status = 'accepted'
                """, (student_id, tutor_id))
                conn.commit()

                success = cursor.rowcount > 0
                if success:
                    logger.info(f"Співпрацю завершено: student={student_id}, tutor={tutor_id}")
                return success
        except mysql.connector.Error as e:
            logger.error(f"Помилка завершення співпраці: {e}")
            return False

    def check_application_exists(self, student_id: int, tutor_id: int) -> bool:
        """Перевірити чи існує активна заявка (pending або accepted)"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                SELECT COUNT(*) FROM applications 
                WHERE student_id = %s AND tutor_id = %s AND status IN ('pending', 'accepted')
                """, (student_id, tutor_id))
                count = cursor.fetchone()[0]
                exists = count > 0
                logger.info(f"Перевірка заявки: student={student_id}, tutor={tutor_id}, exists={exists}")
                return exists
        except mysql.connector.Error as e:
            logger.error(f"Помилка перевірки заявки: {e}")
            return False

    def get_accepted_students_for_tutor(self, tutor_id: int) -> List[Dict]:
        """Отримати список прийнятих учнів для репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                SELECT * FROM applications 
                WHERE tutor_id = %s AND status = 'accepted'
                ORDER BY updated_at DESC
                """, (tutor_id,))

                results = cursor.fetchall()
                for result in results:
                    if result.get('student_subjects'):
                        try:
                            result['student_subjects'] = json.loads(result['student_subjects'])
                        except:
                            result['student_subjects'] = []

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання прийнятих учнів: {e}")
            return []

    def get_active_tutors_for_student(self, student_id: int) -> List[Dict]:
        """Отримати список активних репетиторів для учня"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                SELECT * FROM applications 
                WHERE student_id = %s AND status = 'accepted'
                ORDER BY updated_at DESC
                """, (student_id,))

                results = cursor.fetchall()
                for result in results:
                    if result.get('student_subjects'):
                        try:
                            result['student_subjects'] = json.loads(result['student_subjects'])
                        except:
                            result['student_subjects'] = []

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання репетиторів учня: {e}")
            return []

    def get_student_subjects_for_application(self, student_id: int, tutor_id: int) -> List[str]:
        """Отримати предмети з прийнятої заявки"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                    SELECT student_subjects FROM applications 
                    WHERE student_id = %s AND tutor_id = %s AND status = 'accepted'
                    LIMIT 1
                """, (student_id, tutor_id))
                result = cursor.fetchone()
                if result and result.get('student_subjects'):
                    subjects = result['student_subjects']
                    if isinstance(subjects, str):
                        return json.loads(subjects)
                    return subjects
                return []
        except Exception as e:
            logger.error(f"Помилка отримання предметів заявки: {e}")
            return []


# Глобальний менеджер заявок
application_manager = None


def init_application_manager(db_manager):
    """Ініціалізація менеджера заявок"""
    global application_manager
    try:
        application_manager = ApplicationManager(db_manager)
        logger.info("ApplicationManager успішно ініціалізовано")
        return application_manager
    except Exception as e:
        logger.error(f"Помилка ініціалізації ApplicationManager: {e}")
        raise