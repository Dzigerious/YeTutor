# main.py
import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from config import API_TOKEN
from database import init_db
import database
from config import DB_CONFIG, ADMINS
from applications import init_application_manager
from rating_system import init_rating_manager, register_rating_router
from lesson_checker import setup_lesson_checker
from menus import (
    get_tutor_main_menu,
    get_student_main_menu,
    get_tutor_menu_text,
    get_student_menu_text
)

# Імпортуємо з папки tutor
from tutor import register_tutor_router
from tutor.states import TutorForm

# Імпортуємо з папки student
from student import register_student_router
from student.states import StudentForm
# Імпорт для передачі менеджера уроків
from student.my_tutors import set_lesson_manager

# Налаштування логування
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Ініціалізація бота
logger.info("Початок ініціалізації бота")

try:
    bot = Bot(token=API_TOKEN)
    logger.info("Bot створено успішно")
except Exception as e:
    logger.error(f"Помилка створення бота: {e}")
    sys.exit(1)

dp = Dispatcher(storage=MemoryStorage())
logger.info("Dispatcher створено успішно")

# Кнопки вибору ролі
role_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Я репетитор", callback_data="role_tutor")],
    [InlineKeyboardButton(text="Я учень", callback_data="role_student")]
])


@dp.message(Command("start"))
async def start_command(message: types.Message):
    """Команда /start з перевіркою існуючого користувача"""
    user_id = message.from_user.id
    username = message.from_user.username
    logger.info(f"Користувач {user_id} (@{username}) запустив /start")

    if database.db_manager is None:
        await message.answer("❌ Помилка підключення до бази даних. Спробуйте пізніше.")
        logger.error("db_manager is None in start_command")
        return

    try:
        # Перевіряємо чи є користувач у базі як репетитор (тільки підтверджені)
        tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
        if tutor_data and tutor_data.get('approved'):
            logger.info(f"Знайдено підтвердженого репетитора {user_id} в БД")
            await show_tutor_main_menu(message, tutor_data)
            return
        elif tutor_data and not tutor_data.get('approved'):
            await message.answer(
                "⏳ Ваша заявка репетитора на розгляді у адміністратора.\n"
                "Очікуйте повідомлення про підтвердження."
            )
            return

        # Перевіряємо чи є користувач у базі як учень (тільки підтверджені)
        student_data = database.db_manager.get_student_by_user_id(user_id)
        if student_data and student_data.get('approved'):
            logger.info(f"Знайдено підтвердженого учня {user_id} в БД")
            await show_student_main_menu(message, student_data)
            return
        elif student_data and not student_data.get('approved'):
            await message.answer(
                "⏳ Ваша заявка учня на розгляді у адміністратора.\n"
                "Очікуйте повідомлення про підтвердження."
            )
            return

        # Якщо користувач новий - показуємо вибір ролі
        logger.info(f"Новий користувач {user_id}, показуємо вибір ролі")
        await message.answer(
            "Привіт! 👋\n\n"
            "Це бот для пошуку репетиторів та учнів.\n"
            "Спочатку оберіть свою роль:",
            reply_markup=role_kb
        )

    except Exception as e:
        logger.error(f"Помилка в start_command для {user_id}: {e}")
        await message.answer("Виникла помилка. Спробуйте ще раз пізніше.")


async def show_tutor_main_menu(message: types.Message, tutor_data: dict):
    """Показати головне меню репетитора"""
    text = get_tutor_menu_text(tutor_data)
    keyboard = get_tutor_main_menu()
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


async def show_student_main_menu(message: types.Message, student_data: dict):
    """Показати головне меню учня"""
    text = get_student_menu_text(student_data)
    keyboard = get_student_main_menu()
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


# Обробники меню репетитора
@dp.callback_query(F.data == "tutor_profile")
async def tutor_profile_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer("🚧 Розділ 'Мій профіль' ще в розробці...")


@dp.callback_query(F.data == "tutor_find_students")
async def tutor_find_students_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer("🚧 Розділ 'Пошук учнів' ще в розробці...")


@dp.callback_query(F.data == "tutor_my_requests")
async def tutor_my_requests_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer("🚧 Розділ 'Мої заявки' ще в розробці...")


@dp.callback_query(F.data == "tutor_help")
async def tutor_help_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        "❓ <b>Довідка для репетиторів</b>\n\n"
        "• <b>Мій профіль</b> - перегляд та редагування вашої анкети\n"
        "• <b>Пошук учнів</b> - пошук учнів за предметами та критеріями\n"
        "• <b>Мої заявки</b> - перегляд вихідних заявок та відповідей\n"
        "• <b>Налаштування</b> - налаштування сповіщень та приватності\n\n"
        "📞 Підтримка: /help",
        parse_mode="HTML"
    )


# Обробники меню учня
@dp.callback_query(F.data == "student_profile")
async def student_profile_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer("🚧 Розділ 'Мій профіль' ще в розробці...")


@dp.callback_query(F.data == "student_my_lessons")
async def student_my_lessons_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer("🚧 Розділ 'Мої уроки' ще в розробці...")


@dp.callback_query(F.data == "student_help")
async def student_help_handler(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        "❓ <b>Довідка для учнів</b>\n\n"
        "• <b>Мій профіль</b> - перегляд та редагування вашої анкети\n"
        "• <b>Пошук репетиторів</b> - пошук викладачів за предметами\n"
        "• <b>Оптимальна ціна</b> - фільтр репетиторів за ціновими діапазонами\n"
        "• <b>Мої заявки</b> - перегляд вихідних заявок та відповідей\n"
        "• <b>Налаштування</b> - налаштування сповіщень та приватності\n\n"
        "📞 Підтримка: /help",
        parse_mode="HTML"
    )


# Команди для повернення в головне меню
@dp.message(Command("menu"))
async def menu_command(message: types.Message):
    """Команда /menu для повернення в головне меню"""
    user_id = message.from_user.id
    logger.info(f"Користувач {user_id} викликав /menu")

    if database.db_manager is None:
        await message.answer("❌ Помилка підключення до бази даних.")
        return

    try:
        # Перевіряємо роль користувача
        tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
        if tutor_data and tutor_data.get('approved'):
            await show_tutor_main_menu(message, tutor_data)
            return

        student_data = database.db_manager.get_student_by_user_id(user_id)
        if student_data and student_data.get('approved'):
            await show_student_main_menu(message, student_data)
            return

        # Якщо користувач не знайдений або не підтверджений
        await message.answer(
            "Ви ще не зареєстровані в системі або ваша заявка на розгляді.\n"
            "Використайте /start для реєстрації."
        )

    except Exception as e:
        logger.error(f"Помилка в menu_command для {user_id}: {e}")
        await message.answer("Виникла помилка. Спробуйте ще раз.")


@dp.callback_query(F.data == "role_tutor")
async def tutor_role(callback: types.CallbackQuery, state: FSMContext):
    """Вибір ролі репетитора"""
    user_id = callback.from_user.id
    username = callback.from_user.username
    logger.info(f"Користувач {user_id} (@{username}) вибрав роль репетитора")

    if database.db_manager is None:
        await callback.answer("❌ Помилка підключення до бази даних. Спробуйте пізніше.", show_alert=True)
        return

    try:
        await callback.message.edit_text(
            "Ти вибрав Репетитор 👨‍🏫. Почнемо анкету.\nВведи своє ПІБ:"
        )
        await state.set_state(TutorForm.name)
        await callback.answer()
    except Exception as e:
        logger.error(f"Помилка обробки вибору ролі репетитора для {user_id}: {e}")
        await callback.answer("Виникла помилка. Спробуйте ще раз.")


@dp.callback_query(F.data == "role_student")
async def student_role(callback: types.CallbackQuery, state: FSMContext):
    """Вибір ролі учня"""
    user_id = callback.from_user.id
    username = callback.from_user.username
    logger.info(f"Користувач {user_id} (@{username}) вибрав роль учня")

    if database.db_manager is None:
        await callback.answer("❌ Помилка підключення до бази даних. Спробуйте пізніше.", show_alert=True)
        return

    try:
        await callback.message.edit_text(
            "Ти вибрав Учень 👨‍🎓. Почнемо анкету.\nВведи своє ім'я:"
        )
        await state.set_state(StudentForm.name)
        await callback.answer()
    except Exception as e:
        logger.error(f"Помилка обробки вибору ролі учня для {user_id}: {e}")
        await callback.answer("Виникла помилка. Спробуйте ще раз.")


# Команди для діагностики
@dp.message(Command("chatid"))
async def send_chat_id(message: Message):
    """Отримання ID чату"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    logger.info(f"Користувач {user_id} запросив ID чату: {chat_id}")

    try:
        await message.answer(f"ID цього чату: <code>{chat_id}</code>", parse_mode="HTML")
    except Exception as e:
        logger.error(f"Помилка відправки ID чату: {e}")


@dp.message(Command("dbstats"))
async def db_stats(message: types.Message):
    """Статистика бази даних"""
    if message.from_user.id not in ADMINS:
        await message.answer("❌ Недостатньо прав для виконання цієї команди.")
        return

    try:
        approved_tutors = database.db_manager.get_tutors_count(approved_only=True)
        all_tutors = database.db_manager.get_tutors_count(approved_only=False)
        approved_students = database.db_manager.get_students_count(approved_only=True)
        all_students = database.db_manager.get_students_count(approved_only=False)
        pending_counts = database.db_manager.get_pending_counts()

        text = (
            f"📈 <b>Статистика бази даних</b>\n\n"
            f"👨‍🏫 <b>Репетитори:</b>\n"
            f"  • Підтверджених: {approved_tutors}\n"
            f"  • Всього: {all_tutors}\n"
            f"  • На розгляді: {pending_counts['tutors']}\n\n"
            f"👨‍🎓 <b>Учні:</b>\n"
            f"  • Підтверджених: {approved_students}\n"
            f"  • Всього: {all_students}\n"
            f"  • На розгляді: {pending_counts['students']}\n\n"
            f"⏳ <b>Загалом на розгляді:</b> {pending_counts['total']}"
        )

        await message.answer(text, parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Помилка БД: {e}")


@dp.message(Command("pending"))
async def show_pending(message: types.Message):
    """Показати неперевірені заявки (тільки для адмінів)"""
    if message.from_user.id not in ADMINS:
        await message.answer("❌ Недостатньо прав для виконання цієї команди.")
        return

    try:
        pending_tutors = database.db_manager.get_pending_tutors(10)
        pending_students = database.db_manager.get_pending_students(10)

        text = "⏳ <b>Неперевірені заявки:</b>\n\n"

        if pending_tutors:
            text += "👨‍🏫 <b>Репетитори:</b>\n"
            for tutor in pending_tutors:
                subjects = ", ".join(tutor.get('subjects', []))[:50] + "..."
                text += f"• {tutor['name']} ({subjects})\n"
            text += "\n"

        if pending_students:
            text += "👨‍🎓 <b>Учні:</b>\n"
            for student in pending_students:
                subjects = ", ".join(student.get('subjects', []))[:50] + "..."
                text += f"• {student['name']} ({subjects})\n"

        if not pending_tutors and not pending_students:
            text += "Немає неперевірених заявок ✅"

        await message.answer(text, parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Помилка: {e}")


async def main():
    """Головна функція запуску бота"""
    logger.info("🚀 Початок запуску бота...")

    try:
        # 1. Ініціалізуємо базу даних
        logger.info("📊 Підключення до бази даних...")
        init_db(**DB_CONFIG)

        if database.db_manager is None:
            logger.error("❌ Не вдалося ініціалізувати базу даних")
            sys.exit(1)

        logger.info("✅ База даних підключена успішно")

        # 2. Ініціалізуємо менеджер заявок
        logger.info("📋 Ініціалізація менеджера заявок...")
        init_application_manager(database.db_manager)
        logger.info("✅ Менеджер заявок ініціалізовано")

        # 3. Ініціалізація системи рейтингу (ПЕРЕД перевіркою уроків)
        logger.info("⭐ Ініціалізація системи рейтингу...")
        try:
            from rating_system import init_rating_manager
            rating_manager = init_rating_manager(database.db_manager)
            logger.info("✅ Система рейтингу ініціалізована")
        except Exception as e:
            logger.error(f"❌ Помилка ініціалізації системи рейтингу: {e}")
            rating_manager = None

        # 4. Ініціалізація менеджера уроків з lessons.py
        logger.info("📚 Ініціалізація менеджера уроків...")
        try:
            from tutor.lessons import LessonManager, lesson_manager as lm
            # Якщо lesson_manager вже ініціалізований в lessons.py
            if lm:
                lesson_manager = lm
            else:
                # Створюємо новий
                from tutor.lessons import init_lesson_manager
                lesson_manager = init_lesson_manager(database.db_manager)
            logger.info("✅ Менеджер уроків ініціалізовано")
        except Exception as e:
            logger.warning(f"Створюємо LessonManager напряму: {e}")
            try:
                from tutor.lessons import LessonManager
                lesson_manager = LessonManager(database.db_manager)
            except:
                lesson_manager = None

        # 5. Налаштування перевірки уроків (Lesson Checker)
        logger.info("🕒 Налаштування перевірки уроків...")
        setup_lesson_checker(bot, database.db_manager, rating_manager)

        # 6. Ініціалізація системи комісії
        logger.info("💳 Ініціалізація системи комісії...")
        try:
            from commission import init_commission_manager
            init_commission_manager(database.db_manager)
            logger.info("✅ Система комісії ініціалізована")
        except Exception as e:
            logger.error(f"❌ Помилка ініціалізації комісії: {e}")

        # 7. Передача менеджера уроків в модуль my_tutors
        try:
            from student.my_tutors import set_lesson_manager
            if lesson_manager:
                set_lesson_manager(lesson_manager)
                logger.info("✅ Менеджер уроків передано в my_tutors")
        except Exception as e:
            logger.error(f"Помилка передачі менеджера уроків: {e}")

        # 7. Реєстрація роутерів
        logger.info("🔌 Реєстрація роутерів...")
        register_tutor_router(dp)
        register_student_router(dp)

        from rating_system import register_rating_router
        register_rating_router(dp)

        from support import register_support_router
        register_support_router(dp)

        from settings import register_settings_router
        register_settings_router(dp)

        from commission import register_commission_router
        register_commission_router(dp)
        logger.info("✅ Роутери зареєстровано")

        # Запускаємо бота
        logger.info("🤖 Запуск бота...")
        await dp.start_polling(bot)

    except Exception as e:
        logger.error(f"❌ Критична помилка при запуску бота: {e}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.warning("⛔ Бот вимкнено вручну")
    except Exception as e:
        logger.exception(f"❌ Непередбачувана помилка: {e}")