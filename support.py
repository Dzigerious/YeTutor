# support.py - Система підтримки для учнів та репетиторів
import logging
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import database

logger = logging.getLogger(__name__)

support_router = Router()

# ID адмінських чатів
TUTOR_ADMIN_CHAT_ID = -4831401432  # Чат для репетиторів
STUDENT_ADMIN_CHAT_ID = -4831401432  # Чат для учнів (можна змінити на інший)


class SupportStates(StatesGroup):
    """Стани для підтримки"""
    waiting_for_message = State()


def build_cancel_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура для скасування"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel_support")]
    ])


def build_back_to_menu_keyboard(role: str) -> InlineKeyboardMarkup:
    """Клавіатура для повернення в меню"""
    callback = "back_to_tutor_menu" if role == "tutor" else "back_to_student_main_menu"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Повернутись до меню", callback_data=callback)]
    ])


# ===== КОМАНДА /support =====

@support_router.message(Command("support"))
async def support_command(message: types.Message, state: FSMContext):
    """Команда /support - універсальний вхід в підтримку"""
    user_id = message.from_user.id

    # Визначаємо роль користувача
    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
    student_data = database.db_manager.get_student_by_user_id(user_id)

    if tutor_data:
        role = "tutor"
        # Перевіряємо ліміт для заблокованих репетиторів
        try:
            from tutor.admin import check_support_limit, BLOCKED_SUPPORT_LIMIT, is_tutor_blocked

            can_send, remaining = check_support_limit(user_id)

            if not can_send:
                await message.answer(
                    f"🚫 <b>Ліміт звернень вичерпано</b>\n\n"
                    f"Ви використали всі {BLOCKED_SUPPORT_LIMIT} звернення в підтримку.\n"
                    f"Для розблокування сплатіть комісію.\n\n"
                    f"📞 Для оплати зв'яжіться з адміністратором.",
                    parse_mode="HTML"
                )
                return

            # Якщо заблокований - показуємо залишок
            if is_tutor_blocked(user_id) and remaining > 0:
                extra_text = f"\n\n⚠️ <i>Залишилось звернень: {remaining}/{BLOCKED_SUPPORT_LIMIT}</i>"
            else:
                extra_text = ""
        except ImportError:
            extra_text = ""
    elif student_data:
        role = "student"
        extra_text = ""
    else:
        await message.answer(
            "❌ Ви не зареєстровані в системі.\n"
            "Використовуйте /start для реєстрації."
        )
        return

    await state.set_state(SupportStates.waiting_for_message)
    await state.update_data(role=role)

    await message.answer(
        f"🎯 <b>Підтримка</b>\n\n"
        f"Опишіть вашу проблему або запитання.\n"
        f"Ви можете надіслати текст, фото або документ.\n"
        f"Наша команда розгляне ваше звернення якнайшвидше.\n\n"
        f"📝 <i>Напишіть ваше повідомлення:</i>{extra_text}",
        parse_mode="HTML",
        reply_markup=build_cancel_keyboard()
    )


# ===== РЕПЕТИТОР (через кнопку) =====

@support_router.callback_query(F.data == "tutor_support")
async def tutor_support_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок звернення в підтримку для репетитора"""
    await callback.answer()

    user_id = callback.from_user.id

    # Перевіряємо чи заблокований і чи є ліміт звернень
    try:
        from tutor.admin import check_support_limit, BLOCKED_SUPPORT_LIMIT, is_tutor_blocked

        can_send, remaining = check_support_limit(user_id)

        if not can_send:
            await callback.message.answer(
                f"🚫 <b>Ліміт звернень вичерпано</b>\n\n"
                f"Ви використали всі {BLOCKED_SUPPORT_LIMIT} звернення в підтримку.\n"
                f"Для розблокування сплатіть комісію.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="💳 Комісія сервісу", callback_data="tutor_balance")],
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_tutor_menu")]
                ])
            )
            return

        # Якщо заблокований - показуємо залишок
        if is_tutor_blocked(user_id) and remaining > 0:
            extra_text = f"\n\n⚠️ <i>Залишилось звернень: {remaining}/{BLOCKED_SUPPORT_LIMIT}</i>"
        else:
            extra_text = ""
    except ImportError:
        extra_text = ""

    await state.set_state(SupportStates.waiting_for_message)
    await state.update_data(role="tutor")

    await callback.message.answer(
        f"🎯 <b>Підтримка</b>\n\n"
        f"Опишіть вашу проблему або запитання.\n"
        f"Ви можете надіслати текст, фото або документ.\n"
        f"Наша команда розгляне ваше звернення якнайшвидше.\n\n"
        f"📝 <i>Напишіть ваше повідомлення:</i>{extra_text}",
        parse_mode="HTML",
        reply_markup=build_cancel_keyboard()
    )


# ===== УЧЕНЬ (через кнопку) =====

@support_router.callback_query(F.data == "student_support")
async def student_support_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок звернення в підтримку для учня"""
    await callback.answer()

    await state.set_state(SupportStates.waiting_for_message)
    await state.update_data(role="student")

    await callback.message.answer(
        "🎯 <b>Підтримка</b>\n\n"
        "Опишіть вашу проблему або запитання.\n"
        "Ви можете надіслати текст, фото або документ.\n"
        "Наша команда розгляне ваше звернення якнайшвидше.\n\n"
        "📝 <i>Напишіть ваше повідомлення:</i>",
        parse_mode="HTML",
        reply_markup=build_cancel_keyboard()
    )


# ===== ОБРОБКА ТЕКСТОВОГО ПОВІДОМЛЕННЯ =====

@support_router.message(SupportStates.waiting_for_message, F.text)
async def process_support_text(message: types.Message, state: FSMContext):
    """Обробка текстового повідомлення підтримки"""
    await process_support_message(message, state, content_type="text")


# ===== ОБРОБКА ФОТО =====

@support_router.message(SupportStates.waiting_for_message, F.photo)
async def process_support_photo(message: types.Message, state: FSMContext):
    """Обробка фото в підтримку"""
    await process_support_message(message, state, content_type="photo")


# ===== ОБРОБКА ДОКУМЕНТА =====

@support_router.message(SupportStates.waiting_for_message, F.document)
async def process_support_document(message: types.Message, state: FSMContext):
    """Обробка документа в підтримку"""
    await process_support_message(message, state, content_type="document")


# ===== ЗАГАЛЬНА ФУНКЦІЯ ОБРОБКИ =====

async def process_support_message(message: types.Message, state: FSMContext, content_type: str = "text"):
    """Обробка повідомлення підтримки (текст, фото, документ)"""
    try:
        data = await state.get_data()
        role = data.get("role", "unknown")
        user_id = message.from_user.id
        username = message.from_user.username or "Немає"
        full_name = message.from_user.full_name or "Невідомий"

        # Отримуємо дані з БД
        if role == "tutor":
            user_data = database.db_manager.get_tutor_by_user_id(user_id)
            admin_chat_id = TUTOR_ADMIN_CHAT_ID
            role_text = "👨‍🏫 Репетитор"
        else:
            user_data = database.db_manager.get_student_by_user_id(user_id)
            admin_chat_id = STUDENT_ADMIN_CHAT_ID
            role_text = "👨‍🎓 Учень"

        # Формуємо ім'я
        name = user_data.get('name', full_name) if user_data else full_name
        telegram_username = user_data.get('telegram_username', '') if user_data else ''
        if not telegram_username:
            telegram_username = f"@{username}" if username != "Немає" else "Немає"

        # Формуємо текст повідомлення
        caption_text = message.caption or message.text or ""

        # Формуємо повідомлення для адміна
        admin_text = (
            f"🆘 <b>Нове звернення в підтримку!</b>\n\n"
            f"{role_text}\n"
            f"👤 <b>Ім'я:</b> {name}\n"
            f"📱 <b>Telegram:</b> {telegram_username}\n"
            f"🆔 <b>ID:</b> <code>{user_id}</code>\n\n"
        )

        if caption_text:
            admin_text += f"💬 <b>Повідомлення:</b>\n{caption_text}\n\n"

        admin_text += "━━━━━━━━━━━━━━━━━━━━"

        # Надсилаємо в адмін чат залежно від типу контенту
        try:
            if content_type == "photo":
                # Надсилаємо фото з підписом
                photo = message.photo[-1]  # Найбільша версія фото
                await message.bot.send_photo(
                    admin_chat_id,
                    photo=photo.file_id,
                    caption=admin_text,
                    parse_mode="HTML"
                )
            elif content_type == "document":
                # Надсилаємо документ з підписом
                await message.bot.send_document(
                    admin_chat_id,
                    document=message.document.file_id,
                    caption=admin_text,
                    parse_mode="HTML"
                )
            else:
                # Надсилаємо текст
                await message.bot.send_message(
                    admin_chat_id,
                    admin_text,
                    parse_mode="HTML"
                )

            logger.info(f"Звернення ({content_type}) від {role} {user_id} надіслано в адмін чат")

            # Якщо це репетитор - збільшуємо лічильник звернень (для заблокованих)
            if role == "tutor":
                try:
                    from tutor.admin import increment_support_requests, is_tutor_blocked
                    if is_tutor_blocked(user_id):
                        increment_support_requests(user_id)
                        logger.info(f"Збільшено лічильник звернень для заблокованого репетитора {user_id}")
                except ImportError:
                    pass

        except Exception as e:
            logger.error(f"Помилка надсилання в адмін чат: {e}")

        # Відповідаємо користувачу
        await message.answer(
            "✅ <b>Ваше звернення відправлено!</b>\n\n"
            "Дякуємо за ваше повідомлення.\n"
            "Наш менеджер зв'яжеться з вами найближчим часом.\n\n"
            "🕐 Очікуйте відповідь протягом 24 годин.",
            parse_mode="HTML",
            reply_markup=build_back_to_menu_keyboard(role)
        )

        await state.clear()

    except Exception as e:
        logger.error(f"Помилка обробки звернення в підтримку: {e}")
        await message.answer(
            "❌ Виникла помилка при відправці звернення.\n"
            "Спробуйте пізніше або зверніться напряму до адміністратора."
        )
        await state.clear()


# ===== СКАСУВАННЯ =====

@support_router.callback_query(F.data == "cancel_support")
async def cancel_support(callback: types.CallbackQuery, state: FSMContext):
    """Скасувати звернення"""
    await callback.answer("Звернення скасовано")

    data = await state.get_data()
    role = data.get("role", "tutor")

    await state.clear()

    await callback.message.answer(
        "❌ Звернення скасовано.\n\n"
        "Якщо у вас виникнуть питання, ви завжди можете звернутися в підтримку.",
        reply_markup=build_back_to_menu_keyboard(role)
    )


def register_support_router(dp):
    """Реєстрація роутера підтримки"""
    dp.include_router(support_router)
    logger.info("✅ Support router registered")