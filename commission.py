# commission.py - Система комісії для репетиторів
import logging
import json
from datetime import datetime
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
import database

logger = logging.getLogger(__name__)

commission_router = Router()

# ID адмінського чату
ADMIN_CHAT_ID = -4831401432

# Поріг для сповіщення про борг
DEBT_NOTIFICATION_THRESHOLD = 100  # грн


# ===== КОМІСІЙНІ СТАВКИ =====

def get_commission_rate(students_count: int) -> float:
    """
    Отримати ставку комісії залежно від кількості учнів
    1 учень = 15%
    3 учні = 12%
    5 учнів = 8%
    10+ учнів = 3%
    """
    if students_count >= 10:
        return 0.03  # 3%
    elif students_count >= 5:
        return 0.08  # 8%
    elif students_count >= 3:
        return 0.12  # 12%
    else:
        return 0.15  # 15%


def get_commission_rate_text(students_count: int) -> str:
    """Текст ставки комісії"""
    rate = get_commission_rate(students_count)
    return f"{int(rate * 100)}%"


# ===== КЛАС МЕНЕДЖЕРА КОМІСІЇ =====

class CommissionManager:
    """Менеджер для роботи з комісією"""

    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._init_commission_table()

    def _init_commission_table(self):
        """Ініціалізація таблиці комісії"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Таблиця комісії репетиторів
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS tutor_commission (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        tutor_id BIGINT NOT NULL UNIQUE,
                        total_debt DECIMAL(10,2) DEFAULT 0.00,
                        total_paid DECIMAL(10,2) DEFAULT 0.00,
                        is_blocked BOOLEAN DEFAULT FALSE,
                        support_requests INT DEFAULT 0,
                        last_notification DATETIME,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        INDEX idx_tutor_id (tutor_id),
                        INDEX idx_is_blocked (is_blocked)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                # Таблиця історії нарахувань
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS commission_history (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        tutor_id BIGINT NOT NULL,
                        lesson_id INT,
                        amount DECIMAL(10,2) NOT NULL,
                        rate DECIMAL(5,2) NOT NULL,
                        lesson_price DECIMAL(10,2),
                        lesson_duration INT,
                        type ENUM('charge', 'payment') DEFAULT 'charge',
                        description TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_tutor_id (tutor_id),
                        INDEX idx_type (type)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                conn.commit()
                logger.info("Таблиці комісії ініціалізовано")
        except Exception as e:
            logger.error(f"Помилка ініціалізації таблиць комісії: {e}")

    def get_tutor_students_count(self, tutor_id: int) -> int:
        """Отримати кількість учнів репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(buffered=True)
                cursor.execute("""
                    SELECT COUNT(DISTINCT student_id) 
                    FROM applications 
                    WHERE tutor_id = %s AND status = 'accepted'
                """, (tutor_id,))
                result = cursor.fetchone()
                count = result[0] if result else 0
                logger.debug(f"Кількість учнів для tutor_id={tutor_id}: {count}")
                return count
        except Exception as e:
            logger.error(f"Помилка отримання кількості учнів: {e}")
            return 0

    def get_tutor_commission_info(self, tutor_id: int) -> dict:
        """Отримати інформацію про комісію репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True, buffered=True)

                # Отримуємо або створюємо запис
                cursor.execute("""
                    SELECT * FROM tutor_commission WHERE tutor_id = %s
                """, (tutor_id,))
                result = cursor.fetchone()

                if not result:
                    # Створюємо новий запис
                    cursor.execute("""
                        INSERT INTO tutor_commission (tutor_id) VALUES (%s)
                    """, (tutor_id,))
                    conn.commit()
                    result = {
                        'tutor_id': tutor_id,
                        'total_debt': 0.0,
                        'total_paid': 0.0,
                        'is_blocked': False
                    }

                return result
        except Exception as e:
            logger.error(f"Помилка отримання комісії: {e}")
            return {'total_debt': 0.0, 'total_paid': 0.0, 'is_blocked': False}

    def calculate_commission(self, tutor_id: int, lesson_price: float, duration_minutes: int) -> float:
        """Розрахувати комісію за урок"""
        students_count = self.get_tutor_students_count(tutor_id)
        rate = get_commission_rate(students_count)

        # Розрахунок вартості уроку
        hours = duration_minutes / 60
        lesson_cost = lesson_price * hours

        # Комісія
        commission = lesson_cost * rate
        return round(commission, 2)

    def charge_commission(self, tutor_id: int, lesson_id: int, lesson_price: float,
                          duration_minutes: int, bot=None) -> bool:
        """Нарахувати комісію за урок"""
        try:
            students_count = self.get_tutor_students_count(tutor_id)
            rate = get_commission_rate(students_count)
            commission = self.calculate_commission(tutor_id, lesson_price, duration_minutes)

            logger.info(f"charge_commission: students={students_count}, rate={rate}, commission={commission}")

            if commission <= 0:
                logger.warning("Комісія = 0, пропускаємо")
                return {'notify': False, 'commission': 0}

            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True, buffered=True)

                # Оновлюємо борг
                cursor.execute("""
                    INSERT INTO tutor_commission (tutor_id, total_debt) 
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE total_debt = total_debt + %s
                """, (tutor_id, commission, commission))

                # Записуємо в історію
                cursor.execute("""
                    INSERT INTO commission_history 
                    (tutor_id, lesson_id, amount, rate, lesson_price, lesson_duration, type, description)
                    VALUES (%s, %s, %s, %s, %s, %s, 'charge', %s)
                """, (tutor_id, lesson_id, commission, rate * 100, lesson_price,
                      duration_minutes, f"Комісія за урок #{lesson_id}"))

                conn.commit()
                logger.info(f"✅ Комісія {commission} грн записана в БД")

                # Перевіряємо чи потрібно надіслати сповіщення
                cursor.execute("""
                    SELECT total_debt, last_notification FROM tutor_commission WHERE tutor_id = %s
                """, (tutor_id,))
                result = cursor.fetchone()

                if result and float(result['total_debt']) >= DEBT_NOTIFICATION_THRESHOLD:
                    # Перевіряємо чи не надсилали сьогодні
                    should_notify = True
                    if result['last_notification']:
                        last_notif = result['last_notification']
                        if isinstance(last_notif, str):
                            last_notif = datetime.fromisoformat(last_notif)
                        if last_notif.date() == datetime.now().date():
                            should_notify = False

                    if should_notify:
                        # Оновлюємо час останнього сповіщення
                        cursor.execute("""
                            UPDATE tutor_commission SET last_notification = NOW() WHERE tutor_id = %s
                        """, (tutor_id,))
                        conn.commit()

                        return {'notify': True, 'debt': float(result['total_debt']), 'commission': commission}

                return {'notify': False, 'commission': commission}

        except Exception as e:
            logger.error(f"Помилка нарахування комісії: {e}", exc_info=True)
            return False

    def record_payment(self, tutor_id: int, amount: float, admin_id: int = None) -> bool:
        """Записати оплату комісії"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Оновлюємо борг та оплату
                cursor.execute("""
                    UPDATE tutor_commission 
                    SET total_debt = GREATEST(0, total_debt - %s),
                        total_paid = total_paid + %s
                    WHERE tutor_id = %s
                """, (amount, amount, tutor_id))

                # Записуємо в історію
                cursor.execute("""
                    INSERT INTO commission_history 
                    (tutor_id, amount, rate, type, description)
                    VALUES (%s, %s, 0, 'payment', %s)
                """, (tutor_id, amount, f"Оплата комісії (адмін: {admin_id})"))

                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Помилка запису оплати: {e}")
            return False

    def block_tutor(self, tutor_id: int) -> bool:
        """Заблокувати репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE tutor_commission SET is_blocked = TRUE WHERE tutor_id = %s
                """, (tutor_id,))
                # Також блокуємо в основній таблиці
                cursor.execute("""
                    UPDATE tutors SET approved = 0 WHERE user_id = %s
                """, (tutor_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Помилка блокування: {e}")
            return False

    def unblock_tutor(self, tutor_id: int) -> bool:
        """Розблокувати репетитора"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE tutor_commission SET is_blocked = FALSE WHERE tutor_id = %s
                """, (tutor_id,))
                cursor.execute("""
                    UPDATE tutors SET approved = 1 WHERE user_id = %s
                """, (tutor_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Помилка розблокування: {e}")
            return False

    def is_tutor_blocked(self, tutor_id: int) -> bool:
        """Перевірити чи заблокований репетитор"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT is_blocked FROM tutor_commission WHERE tutor_id = %s
                """, (tutor_id,))
                result = cursor.fetchone()
                return result[0] if result else False
        except Exception as e:
            logger.error(f"Помилка перевірки блокування: {e}")
            return False

    def get_commission_history(self, tutor_id: int, limit: int = 10) -> list:
        """Отримати історію комісії"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                    SELECT * FROM commission_history 
                    WHERE tutor_id = %s 
                    ORDER BY created_at DESC 
                    LIMIT %s
                """, (tutor_id, limit))
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"Помилка отримання історії: {e}")
            return []

    def get_all_debtors(self, min_debt: float = 0) -> list:
        """Отримати всіх боржників"""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                    SELECT tc.*, t.name, t.telegram_username
                    FROM tutor_commission tc
                    JOIN tutors t ON tc.tutor_id = t.user_id
                    WHERE tc.total_debt > %s
                    ORDER BY tc.total_debt DESC
                """, (min_debt,))
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"Помилка отримання боржників: {e}")
            return []


# Глобальний екземпляр
commission_manager = None


def init_commission_manager(db_manager):
    """Ініціалізація менеджера комісії"""
    global commission_manager
    commission_manager = CommissionManager(db_manager)
    logger.info("✅ Commission manager ініціалізовано")
    return commission_manager


# ===== КЛАВІАТУРИ =====

def build_commission_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура меню комісії"""
    keyboard = [
        [InlineKeyboardButton(text="📜 Історія нарахувань", callback_data="commission_history")],
        [InlineKeyboardButton(text="💳 Як оплатити?", callback_data="commission_how_to_pay")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_tutor_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_admin_debtor_keyboard(tutor_id: int, is_blocked: bool) -> InlineKeyboardMarkup:
    """Клавіатура адміна для боржника"""
    keyboard = []

    if is_blocked:
        keyboard.append([InlineKeyboardButton(
            text="✅ Розблокувати",
            callback_data=f"admin_unblock_tutor:{tutor_id}"
        )])
    else:
        keyboard.append([InlineKeyboardButton(
            text="🚫 Заблокувати",
            callback_data=f"admin_block_tutor:{tutor_id}"
        )])

    keyboard.append([InlineKeyboardButton(
        text="💰 Підтвердити оплату",
        callback_data=f"admin_confirm_payment:{tutor_id}"
    )])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ===== ОБРОБНИКИ ДЛЯ РЕПЕТИТОРА =====

@commission_router.callback_query(F.data == "tutor_balance")
async def show_tutor_commission(callback: types.CallbackQuery):
    """Показати комісію репетитора"""
    await callback.answer()

    if not commission_manager:
        logger.error("commission_manager is None!")
        await callback.message.answer("❌ Система комісії недоступна")
        return

    user_id = callback.from_user.id
    logger.info(f"Показ комісії для user_id={user_id}")

    # Отримуємо дані
    commission_info = commission_manager.get_tutor_commission_info(user_id)
    students_count = commission_manager.get_tutor_students_count(user_id)
    rate = get_commission_rate(students_count)

    logger.info(f"commission_info: {commission_info}")
    logger.info(f"students_count: {students_count}, rate: {rate}")

    total_debt = float(commission_info.get('total_debt', 0) or 0)
    total_paid = float(commission_info.get('total_paid', 0) or 0)
    is_blocked = commission_info.get('is_blocked', False)

    # Формуємо текст
    status_emoji = "🔴" if is_blocked else ("🟡" if total_debt >= DEBT_NOTIFICATION_THRESHOLD else "🟢")

    text = (
        f"💳 <b>Комісія сервісу</b>\n\n"
        f"{status_emoji} <b>Статус:</b> {'🚫 Заблоковано' if is_blocked else '✅ Активний'}\n\n"
        f"👥 <b>Кількість учнів:</b> {students_count}\n"
        f"📊 <b>Ваша ставка:</b> {int(rate * 100)}%\n\n"
        f"💰 <b>Поточний борг:</b> {total_debt:.2f} грн\n"
        f"✅ <b>Всього сплачено:</b> {total_paid:.2f} грн\n\n"
    )

    if total_debt >= DEBT_NOTIFICATION_THRESHOLD:
        text += (
            f"⚠️ <b>Увага!</b> Ваш борг перевищує {DEBT_NOTIFICATION_THRESHOLD} грн.\n"
            f"Будь ласка, сплатіть комісію щоб уникнути блокування.\n\n"
        )

    # Таблиця тарифів
    text += (
        "📋 <b>Тарифи комісії:</b>\n"
        "• 1-2 учні: 15%\n"
        "• 3-4 учні: 12%\n"
        "• 5-9 учнів: 8%\n"
        "• 10+ учнів: 3%"
    )

    await callback.message.answer(text, parse_mode="HTML", reply_markup=build_commission_keyboard())


@commission_router.callback_query(F.data == "commission_history")
async def show_commission_history(callback: types.CallbackQuery):
    """Показати історію комісії"""
    await callback.answer()

    if not commission_manager:
        await callback.message.answer("❌ Система комісії недоступна")
        return

    user_id = callback.from_user.id
    history = commission_manager.get_commission_history(user_id, 15)

    if not history:
        await callback.message.answer(
            "📜 <b>Історія нарахувань</b>\n\n"
            "У вас поки немає нарахувань.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_balance")]
            ])
        )
        return

    text = "📜 <b>Історія нарахувань</b>\n\n"

    for item in history:
        date = item['created_at'].strftime('%d.%m.%Y %H:%M')
        amount = float(item['amount'])
        item_type = item['type']

        if item_type == 'charge':
            text += f"🔴 <b>-{amount:.2f} грн</b> | {date}\n"
            text += f"   └ Комісія {int(item['rate'])}%\n"
        else:
            text += f"🟢 <b>+{amount:.2f} грн</b> | {date}\n"
            text += f"   └ Оплата\n"

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_balance")]
        ])
    )


@commission_router.callback_query(F.data == "commission_how_to_pay")
async def show_how_to_pay(callback: types.CallbackQuery):
    """Інструкція з оплати"""
    await callback.answer()

    text = (
        "💳 <b>Як оплатити комісію?</b>\n\n"
        "1️⃣ Переказ на картку:\n"
        "<code>5375 4141 XXXX XXXX</code>\n"
        "Одержувач: ФОП Прізвище І.Б.\n\n"
        "2️⃣ В коментарі вкажіть:\n"
        f"<code>Комісія репетитор ID:{callback.from_user.id}</code>\n\n"
        "3️⃣ Після оплати напишіть в підтримку\n"
        "і надішліть скріншот квитанції.\n\n"
        "✅ Комісія буде списана протягом 24 годин."
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎯 Підтримка", callback_data="tutor_support")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_balance")]
        ])
    )


# ===== АДМІН ФУНКЦІЇ =====

@commission_router.callback_query(F.data.startswith("admin_block_tutor:"))
async def admin_block_tutor(callback: types.CallbackQuery):
    """Адмін блокує репетитора"""
    await callback.answer()

    tutor_id = int(callback.data.split(":")[1])

    if not commission_manager:
        await callback.message.answer("❌ Система недоступна")
        return

    success = commission_manager.block_tutor(tutor_id)

    if success:
        # Сповіщаємо репетитора
        try:
            await callback.bot.send_message(
                tutor_id,
                "🚫 <b>Ваш акаунт заблоковано</b>\n\n"
                "Причина: несплачена комісія.\n\n"
                "Щоб розблокувати акаунт, сплатіть комісію та напишіть в підтримку.",
                parse_mode="HTML"
            )
        except:
            pass

        await callback.message.answer(
            f"✅ Репетитор {tutor_id} заблокований",
            reply_markup=build_admin_debtor_keyboard(tutor_id, True)
        )
    else:
        await callback.message.answer("❌ Помилка блокування")


@commission_router.callback_query(F.data.startswith("admin_unblock_tutor:"))
async def admin_unblock_tutor(callback: types.CallbackQuery):
    """Адмін розблоковує репетитора"""
    await callback.answer()

    tutor_id = int(callback.data.split(":")[1])

    if not commission_manager:
        await callback.message.answer("❌ Система недоступна")
        return

    success = commission_manager.unblock_tutor(tutor_id)

    if success:
        # Сповіщаємо репетитора
        try:
            await callback.bot.send_message(
                tutor_id,
                "✅ <b>Ваш акаунт розблоковано!</b>\n\n"
                "Дякуємо за оплату. Ви знову можете приймати заявки.",
                parse_mode="HTML"
            )
        except:
            pass

        await callback.message.answer(
            f"✅ Репетитор {tutor_id} розблокований",
            reply_markup=build_admin_debtor_keyboard(tutor_id, False)
        )
    else:
        await callback.message.answer("❌ Помилка розблокування")


@commission_router.callback_query(F.data.startswith("admin_confirm_payment:"))
async def admin_confirm_payment_start(callback: types.CallbackQuery, state: FSMContext):
    """Адмін підтверджує оплату - запит суми"""
    await callback.answer()

    tutor_id = int(callback.data.split(":")[1])

    await state.set_state("waiting_payment_amount")
    await state.update_data(tutor_id=tutor_id)

    # Отримуємо поточний борг
    if commission_manager:
        info = commission_manager.get_tutor_commission_info(tutor_id)
        debt = float(info.get('total_debt', 0))
        await callback.message.answer(
            f"💰 Введіть суму оплати для репетитора {tutor_id}\n"
            f"Поточний борг: {debt:.2f} грн\n\n"
            f"Надішліть число (наприклад: 150.50):",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Скасувати", callback_data="admin_cancel_payment")]
            ])
        )


@commission_router.message(F.text.regexp(r'^\d+([.,]\d{1,2})?$'))
async def admin_process_payment_amount(message: types.Message, state: FSMContext):
    """Обробка суми оплати від адміна"""
    current_state = await state.get_state()

    if current_state != "waiting_payment_amount":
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

        if commission_manager:
            success = commission_manager.record_payment(tutor_id, amount, message.from_user.id)

            if success:
                # Сповіщаємо репетитора
                try:
                    await message.bot.send_message(
                        tutor_id,
                        f"✅ <b>Оплата зарахована!</b>\n\n"
                        f"Сума: {amount:.2f} грн\n\n"
                        f"Дякуємо!",
                        parse_mode="HTML"
                    )
                except:
                    pass

                info = commission_manager.get_tutor_commission_info(tutor_id)
                await message.answer(
                    f"✅ Оплата {amount:.2f} грн зарахована для репетитора {tutor_id}\n"
                    f"Залишок боргу: {float(info.get('total_debt', 0)):.2f} грн"
                )
            else:
                await message.answer("❌ Помилка запису оплати")

        await state.clear()

    except ValueError:
        await message.answer("❌ Невірний формат суми. Введіть число:")


@commission_router.callback_query(F.data == "admin_cancel_payment")
async def admin_cancel_payment(callback: types.CallbackQuery, state: FSMContext):
    """Скасувати введення оплати"""
    await callback.answer("Скасовано")
    await state.clear()


# ===== ФУНКЦІЯ ДЛЯ ІНТЕГРАЦІЇ =====

async def charge_lesson_commission(bot, tutor_id: int, lesson_id: int,
                                   lesson_price: float, duration_minutes: int):
    """
    Нарахувати комісію за урок і надіслати сповіщення якщо потрібно
    Викликається після підтвердження уроку
    """
    logger.info(
        f"charge_lesson_commission: tutor={tutor_id}, lesson={lesson_id}, price={lesson_price}, duration={duration_minutes}")

    if not commission_manager:
        logger.warning("Commission manager not initialized")
        return

    result = commission_manager.charge_commission(
        tutor_id, lesson_id, lesson_price, duration_minutes
    )

    logger.info(f"Результат charge_commission: {result}")

    if isinstance(result, dict):
        commission = result.get('commission', 0)
        logger.info(f"✅ Нараховано комісію {commission:.2f} грн для репетитора {tutor_id}")

        if result.get('notify'):
            debt = result['debt']

            # Отримуємо дані репетитора
            tutor_data = database.db_manager.get_tutor_by_user_id(tutor_id)
            tutor_name = tutor_data.get('name', 'Невідомий') if tutor_data else 'Невідомий'

            # Сповіщення репетитору
            try:
                await bot.send_message(
                    tutor_id,
                    f"⚠️ <b>Увага! Заборгованість по комісії</b>\n\n"
                    f"Нараховано комісію: {commission:.2f} грн\n"
                    f"Загальний борг: {debt:.2f} грн\n\n"
                    f"Будь ласка, сплатіть комісію щоб уникнути блокування акаунту.",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(text="💳 Як оплатити?", callback_data="commission_how_to_pay")]
                    ])
                )
            except Exception as e:
                logger.error(f"Помилка сповіщення репетитора про борг: {e}")

            # Сповіщення в адмін чат
            try:
                is_blocked = commission_manager.is_tutor_blocked(tutor_id)
                await bot.send_message(
                    ADMIN_CHAT_ID,
                    f"💰 <b>Борг по комісії!</b>\n\n"
                    f"👨‍🏫 Репетитор: {tutor_name}\n"
                    f"🆔 ID: <code>{tutor_id}</code>\n"
                    f"💵 Борг: {debt:.2f} грн\n"
                    f"📊 Статус: {'🚫 Заблокований' if is_blocked else '✅ Активний'}",
                    parse_mode="HTML",
                    reply_markup=build_admin_debtor_keyboard(tutor_id, is_blocked)
                )
            except Exception as e:
                logger.error(f"Помилка сповіщення адміна про борг: {e}")


def register_commission_router(dp):
    """Реєстрація роутера комісії"""
    dp.include_router(commission_router)
    logger.info("✅ Commission router registered")