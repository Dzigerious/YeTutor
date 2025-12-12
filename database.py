# database.py - Спрощена версія без тимчасового сховища
import mysql.connector
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(self, host: str, user: str, password: str, database: str, port: int = 3306):
        self.config = {
            'host': host,
            'user': user,
            'password': password,
            'database': database,
            'port': port,
            'charset': 'utf8mb4',
            'autocommit': True
        }
        self.init_database()

    def get_connection(self):
        """Створення з'єднання з базою даних"""
        return mysql.connector.connect(**self.config)

    def init_database(self):
        """Ініціалізація бази даних з таблицями"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Таблиця репетиторів з полем approved
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS tutors (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id BIGINT UNIQUE NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    telegram_username VARCHAR(100),
                    phone VARCHAR(50) NOT NULL,
                    subjects JSON NOT NULL,
                    services JSON NOT NULL,
                    age INT NOT NULL,
                    bio TEXT NOT NULL,
                    education TEXT NOT NULL,
                    experience TEXT NOT NULL,
                    photo_file_id VARCHAR(255),
                    gender ENUM('Чоловік', 'Жінка') NOT NULL,
                    price VARCHAR(100) NOT NULL,
                    approved BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_user_id (user_id),
                    INDEX idx_approved (approved)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                # Таблиця учнів з полем approved
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id BIGINT UNIQUE NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    telegram_username VARCHAR(100),
                    age INT NOT NULL,
                    grade VARCHAR(100) NOT NULL,
                    subjects JSON NOT NULL,
                    services JSON NOT NULL,
                    level VARCHAR(100) NOT NULL,
                    goals TEXT NOT NULL,
                    approved BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_user_id (user_id),
                    INDEX idx_approved (approved)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                # Додаємо поле approved до існуючих таблиць, якщо його немає
                self._add_approved_column_if_missing(cursor)

                logger.info("База даних успішно ініціалізована")

        except mysql.connector.Error as e:
            logger.error(f"Помилка ініціалізації бази даних: {e}")
            raise

    def _add_approved_column_if_missing(self, cursor):
        """Додає стовпець approved до існуючих таблиць, якщо його немає"""
        # Перевіряємо та додаємо approved до tutors
        cursor.execute("""
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE table_schema = DATABASE()
          AND table_name = 'tutors'
          AND column_name = 'approved'
        """)

        if cursor.fetchone()[0] == 0:
            cursor.execute("""
            ALTER TABLE tutors 
            ADD COLUMN approved BOOLEAN DEFAULT FALSE AFTER price
            """)
            cursor.execute("CREATE INDEX idx_approved_tutors ON tutors (approved)")
            logger.info("Додано стовпець 'approved' до таблиці tutors")

        # Перевіряємо та додаємо approved до students
        cursor.execute("""
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE table_schema = DATABASE()
          AND table_name = 'students'
          AND column_name = 'approved'
        """)

        if cursor.fetchone()[0] == 0:
            cursor.execute("""
            ALTER TABLE students 
            ADD COLUMN approved BOOLEAN DEFAULT FALSE AFTER goals
            """)
            cursor.execute("CREATE INDEX idx_approved_students ON students (approved)")
            logger.info("Додано стовпець 'approved' до таблиці students")

    def save_tutor(self, tutor_data: Dict[str, Any], approved: bool = False) -> Optional[int]:
        """Збереження репетитора в базу"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                query = """
                INSERT INTO tutors (user_id, name, telegram_username, phone, subjects, services,
                                    age, bio, education, experience, photo_file_id, gender, price, approved)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) 
                ON DUPLICATE KEY UPDATE 
                    name = VALUES(name),
                    telegram_username = VALUES(telegram_username),
                    phone = VALUES(phone),
                    subjects = VALUES(subjects),
                    services = VALUES(services),
                    age = VALUES(age),
                    bio = VALUES(bio),
                    education = VALUES(education),
                    experience = VALUES(experience),
                    photo_file_id = VALUES(photo_file_id),
                    gender = VALUES(gender),
                    price = VALUES(price),
                    approved = VALUES(approved)
                """

                values = (
                    tutor_data['user_id'],
                    tutor_data['name'],
                    tutor_data.get('telegram_username'),
                    tutor_data['phone'],
                    json.dumps(tutor_data['subjects'], ensure_ascii=False),
                    json.dumps(tutor_data['services'], ensure_ascii=False),
                    tutor_data['age'],
                    tutor_data['bio'],
                    tutor_data['education'],
                    tutor_data['experience'],
                    tutor_data.get('photo'),
                    tutor_data['gender'],
                    tutor_data['price'],
                    approved
                )

                cursor.execute(query, values)
                logger.info(f"Репетитора {tutor_data['name']} збережено (approved={approved})")
                return cursor.lastrowid

        except mysql.connector.Error as e:
            logger.error(f"Помилка збереження репетитора: {e}")
            return None

    def save_student(self, student_data: Dict[str, Any], approved: bool = False) -> Optional[int]:
        """Збереження учня в базу"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                query = """
                INSERT INTO students (user_id, name, telegram_username, age, grade, subjects, services, level, goals, approved)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) 
                ON DUPLICATE KEY UPDATE 
                    name = VALUES(name),
                    telegram_username = VALUES(telegram_username),
                    age = VALUES(age),
                    grade = VALUES(grade),
                    subjects = VALUES(subjects),
                    services = VALUES(services),
                    level = VALUES(level),
                    goals = VALUES(goals),
                    approved = VALUES(approved)
                """

                values = (
                    student_data['user_id'],
                    student_data['name'],
                    student_data.get('telegram_username'),
                    student_data['age'],
                    student_data['grade'],
                    json.dumps(student_data['subjects'], ensure_ascii=False),
                    json.dumps(student_data['services'], ensure_ascii=False),
                    student_data['level'],
                    student_data['goals'],
                    approved
                )

                cursor.execute(query, values)
                logger.info(f"Учня {student_data['name']} збережено (approved={approved})")
                return cursor.lastrowid

        except mysql.connector.Error as e:
            logger.error(f"Помилка збереження учня: {e}")
            return None

    def approve_tutor(self, user_id: int) -> bool:
        """Підтверджує репетитора (встановлює approved=TRUE)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE tutors SET approved = TRUE WHERE user_id = %s", (user_id,))
                success = cursor.rowcount > 0
                if success:
                    logger.info(f"Репетитора {user_id} підтверджено")
                return success
        except mysql.connector.Error as e:
            logger.error(f"Помилка підтвердження репетитора: {e}")
            return False

    def approve_student(self, user_id: int) -> bool:
        """Підтверджує учня (встановлює approved=TRUE)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE students SET approved = TRUE WHERE user_id = %s", (user_id,))
                success = cursor.rowcount > 0
                if success:
                    logger.info(f"Учня {user_id} підтверджено")
                return success
        except mysql.connector.Error as e:
            logger.error(f"Помилка підтвердження учня: {e}")
            return False

    def get_tutor_by_user_id(self, user_id: int) -> Optional[Dict]:
        """Отримання репетитора за user_id"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM tutors WHERE user_id = %s", (user_id,))
                result = cursor.fetchone()
                if result:
                    result['subjects'] = json.loads(result['subjects'])
                    result['services'] = json.loads(result['services'])
                return result
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання репетитора: {e}")
            return None

    def get_student_by_user_id(self, user_id: int) -> Optional[Dict]:
        """Отримання учня за user_id"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM students WHERE user_id = %s", (user_id,))
                result = cursor.fetchone()
                if result:
                    result['subjects'] = json.loads(result['subjects'])
                    result['services'] = json.loads(result['services'])
                return result
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання учня: {e}")
            return None

    def get_pending_tutors(self, limit: int = 50) -> List[Dict]:
        """Отримання неперевірених репетиторів (approved=FALSE)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                SELECT * FROM tutors 
                WHERE approved = FALSE 
                ORDER BY created_at DESC 
                LIMIT %s
                """, (limit,))
                results = cursor.fetchall()

                for result in results:
                    result['subjects'] = json.loads(result['subjects'])
                    result['services'] = json.loads(result['services'])

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання неперевірених репетиторів: {e}")
            return []

    def get_pending_students(self, limit: int = 50) -> List[Dict]:
        """Отримання неперевірених учнів (approved=FALSE)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                SELECT * FROM students 
                WHERE approved = FALSE 
                ORDER BY created_at DESC 
                LIMIT %s
                """, (limit,))
                results = cursor.fetchall()

                for result in results:
                    result['subjects'] = json.loads(result['subjects'])
                    result['services'] = json.loads(result['services'])

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання неперевірених учнів: {e}")
            return []

    def get_all_tutors(self, limit: int = 50, approved_only: bool = True) -> List[Dict]:
        """Отримання всіх репетиторів"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                if approved_only:
                    query = "SELECT * FROM tutors WHERE approved = TRUE ORDER BY created_at DESC LIMIT %s"
                else:
                    query = "SELECT * FROM tutors ORDER BY created_at DESC LIMIT %s"

                cursor.execute(query, (limit,))
                results = cursor.fetchall()

                for result in results:
                    result['subjects'] = json.loads(result['subjects'])
                    result['services'] = json.loads(result['services'])

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання репетиторів: {e}")
            return []

    def get_all_students(self, limit: int = 50, approved_only: bool = True) -> List[Dict]:
        """Отримання всіх учнів"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)

                if approved_only:
                    query = "SELECT * FROM students WHERE approved = TRUE ORDER BY created_at DESC LIMIT %s"
                else:
                    query = "SELECT * FROM students ORDER BY created_at DESC LIMIT %s"

                cursor.execute(query, (limit,))
                results = cursor.fetchall()

                for result in results:
                    result['subjects'] = json.loads(result['subjects'])
                    result['services'] = json.loads(result['services'])

                return results
        except mysql.connector.Error as e:
            logger.error(f"Помилка отримання учнів: {e}")
            return []

    def delete_tutor(self, user_id: int) -> bool:
        """Видалення репетитора"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM tutors WHERE user_id = %s", (user_id,))
                return cursor.rowcount > 0
        except mysql.connector.Error as e:
            logger.error(f"Помилка видалення репетитора: {e}")
            return False

    def delete_student(self, user_id: int) -> bool:
        """Видалення учня"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM students WHERE user_id = %s", (user_id,))
                return cursor.rowcount > 0
        except mysql.connector.Error as e:
            logger.error(f"Помилка видалення учня: {e}")
            return False

    def get_tutors_count(self, approved_only: bool = True) -> int:
        """Отримання кількості репетиторів"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if approved_only:
                    cursor.execute("SELECT COUNT(*) FROM tutors WHERE approved = TRUE")
                else:
                    cursor.execute("SELECT COUNT(*) FROM tutors")
                return cursor.fetchone()[0]
        except mysql.connector.Error as e:
            logger.error(f"Помилка підрахунку репетиторів: {e}")
            return 0

    def get_students_count(self, approved_only: bool = True) -> int:
        """Отримання кількості учнів"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if approved_only:
                    cursor.execute("SELECT COUNT(*) FROM students WHERE approved = TRUE")
                else:
                    cursor.execute("SELECT COUNT(*) FROM students")
                return cursor.fetchone()[0]
        except mysql.connector.Error as e:
            logger.error(f"Помилка підрахунку учнів: {e}")
            return 0

    def get_pending_counts(self) -> Dict[str, int]:
        """Отримання кількості неперевірених заявок"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM tutors WHERE approved = FALSE")
                pending_tutors = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM students WHERE approved = FALSE")
                pending_students = cursor.fetchone()[0]

                return {
                    'tutors': pending_tutors,
                    'students': pending_students,
                    'total': pending_tutors + pending_students
                }
        except mysql.connector.Error as e:
            logger.error(f"Помилка підрахунку неперевірених заявок: {e}")
            return {'tutors': 0, 'students': 0, 'total': 0}


# Глобальна змінна для доступу до бази даних
db_manager = None


def init_db(host: str, user: str, password: str, database: str, port: int = 3306):
    """Ініціалізація глобального менеджера бази даних"""
    global db_manager
    db_manager = DatabaseManager(host, user, password, database, port)
    return db_manager