# settings.py - Налаштування для учнів та репетиторів
import logging
import json
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import database

logger = logging.getLogger(__name__)

settings_router = Router()

# ID адмінських чатів для сповіщень про видалення
ADMIN_CHAT_ID = -4831401432


# ===== FSM СТАНИ =====

class TutorSettingsStates(StatesGroup):
    """Стани для налаштувань репетитора"""
    edit_name = State()
    edit_phone = State()
    edit_price = State()
    edit_bio = State()
    edit_education = State()
    edit_experience = State()
    edit_photo = State()
    select_subjects = State()
    confirm_delete = State()


class StudentSettingsStates(StatesGroup):
    """Стани для налаштувань учня"""
    edit_name = State()
    edit_grade = State()
    edit_level = State()
    edit_goals = State()
    select_subjects = State()
    confirm_delete = State()


# ===== ПРЕДМЕТИ =====

SUBJECTS_LIST = [
    "Математика", "Українська мова", "Українська література",
    "Англійська мова", "Німецька мова", "Французька мова",
    "Фізика", "Хімія", "Біологія", "Історія України",
    "Всесвітня історія", "Географія", "Інформатика",
    "Польська мова", "Іспанська мова", "Програмування",
    "Вища математика", "Дошкільна освіта"
]

# Класи
GRADES_LIST = [
    "Дошкільна освіта",
    "1 клас", "2 клас", "3 клас", "4 клас",
    "5 клас", "6 клас", "7 клас", "8 клас",
    "9 клас", "10 клас", "11 клас",
    "Студент", "Дорослий"
]

# Рівні підготовки
LEVELS_LIST = [
    "Початковий", "Базовий", "Середній", "Достатній", "Високий"
]


# ===== КЛАВІАТУРИ =====

def build_tutor_settings_keyboard(tutor_data: dict = None) -> InlineKeyboardMarkup:
    """Головне меню налаштувань репетитора"""
    # Перевіряємо статус паузи (approved=False означає пауза)
    is_paused = not tutor_data.get('approved', True) if tutor_data else False
    pause_text = "▶️ Відновити прийом заявок" if is_paused else "⏸️ Пауза прийому заявок"
    pause_callback = "tutor_resume_applications" if is_paused else "tutor_pause_applications"

    keyboard = [
        [InlineKeyboardButton(text="✏️ Редагувати анкету", callback_data="tutor_edit_profile_menu")],
        [InlineKeyboardButton(text="📱 Змінити контакти", callback_data="tutor_edit_contacts")],
        [InlineKeyboardButton(text=pause_text, callback_data=pause_callback)],
        [InlineKeyboardButton(text="🗑️ Видалити акаунт", callback_data="tutor_delete_account")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_tutor_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_student_settings_keyboard() -> InlineKeyboardMarkup:
    """Головне меню налаштувань учня"""
    keyboard = [
        [InlineKeyboardButton(text="✏️ Редагувати анкету", callback_data="student_edit_profile_menu")],
        [InlineKeyboardButton(text="🗑️ Видалити акаунт", callback_data="student_delete_account")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_student_main_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutor_edit_profile_keyboard() -> InlineKeyboardMarkup:
    """Меню редагування анкети репетитора"""
    keyboard = [
        [InlineKeyboardButton(text="👤 Ім'я", callback_data="tutor_edit_name")],
        [InlineKeyboardButton(text="📚 Предмети", callback_data="tutor_edit_subjects")],
        [InlineKeyboardButton(text="💰 Ціна за урок", callback_data="tutor_edit_price")],
        [InlineKeyboardButton(text="📝 Опис", callback_data="tutor_edit_bio")],
        [InlineKeyboardButton(text="🎓 Освіта", callback_data="tutor_edit_education")],
        [InlineKeyboardButton(text="💼 Досвід", callback_data="tutor_edit_experience")],
        [InlineKeyboardButton(text="📷 Фото", callback_data="tutor_edit_photo")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_settings")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_tutor_edit_contacts_keyboard() -> InlineKeyboardMarkup:
    """Меню редагування контактів репетитора"""
    keyboard = [
        [InlineKeyboardButton(text="📞 Телефон", callback_data="tutor_edit_phone")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="tutor_settings")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_student_edit_profile_keyboard() -> InlineKeyboardMarkup:
    """Меню редагування анкети учня"""
    keyboard = [
        [InlineKeyboardButton(text="👤 Ім'я", callback_data="student_edit_name")],
        [InlineKeyboardButton(text="🎒 Клас", callback_data="student_edit_grade")],
        [InlineKeyboardButton(text="📚 Предмети", callback_data="student_edit_subjects")],
        [InlineKeyboardButton(text="📊 Рівень підготовки", callback_data="student_edit_level")],
        [InlineKeyboardButton(text="🎯 Цілі навчання", callback_data="student_edit_goals")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="student_settings")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_subjects_keyboard(selected: list = None, role: str = "tutor") -> InlineKeyboardMarkup:
    """Клавіатура вибору предметів"""
    selected = selected or []
    keyboard = []

    for i in range(0, len(SUBJECTS_LIST), 2):
        row = []
        for j in range(2):
            if i + j < len(SUBJECTS_LIST):
                subject = SUBJECTS_LIST[i + j]
                is_selected = subject in selected
                text = f"✅ {subject}" if is_selected else subject
                row.append(InlineKeyboardButton(
                    text=text,
                    callback_data=f"{role}_toggle_subject:{subject}"
                ))
        keyboard.append(row)

    keyboard.append([
        InlineKeyboardButton(text="💾 Зберегти", callback_data=f"{role}_save_subjects"),
        InlineKeyboardButton(text="❌ Скасувати", callback_data=f"{role}_cancel_subjects")
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_cancel_keyboard(callback: str) -> InlineKeyboardMarkup:
    """Клавіатура скасування"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Скасувати", callback_data=callback)]
    ])


def build_confirm_delete_keyboard(role: str) -> InlineKeyboardMarkup:
    """Клавіатура підтвердження видалення"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Так, видалити", callback_data=f"{role}_confirm_delete"),
            InlineKeyboardButton(text="❌ Ні, скасувати", callback_data=f"{role}_settings")
        ]
    ])


def build_grade_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору класу"""
    keyboard = []

    for i in range(0, len(GRADES_LIST), 3):
        row = []
        for j in range(3):
            if i + j < len(GRADES_LIST):
                grade = GRADES_LIST[i + j]
                row.append(InlineKeyboardButton(
                    text=grade,
                    callback_data=f"student_set_grade:{grade}"
                ))
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton(text="❌ Скасувати", callback_data="student_edit_profile_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_level_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору рівня"""
    keyboard = [[InlineKeyboardButton(text=level, callback_data=f"student_set_level:{level}")] for level in LEVELS_LIST]
    keyboard.append([InlineKeyboardButton(text="❌ Скасувати", callback_data="student_edit_profile_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ===== РЕПЕТИТОР - ГОЛОВНЕ МЕНЮ НАЛАШТУВАНЬ =====

@settings_router.callback_query(F.data == "tutor_settings")
async def tutor_settings_menu(callback: types.CallbackQuery, state: FSMContext):
    """Показати меню налаштувань репетитора"""
    await callback.answer()
    await state.clear()

    user_id = callback.from_user.id
    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)

    text = (
        "⚙️ <b>Налаштування</b>\n\n"
        "Оберіть що хочете змінити:"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_tutor_settings_keyboard(tutor_data)
    )


# ===== РЕПЕТИТОР - РЕДАГУВАННЯ АНКЕТИ =====

@settings_router.callback_query(F.data == "tutor_edit_profile_menu")
async def tutor_edit_profile_menu(callback: types.CallbackQuery):
    """Меню редагування анкети репетитора"""
    await callback.answer()

    user_id = callback.from_user.id
    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)

    if not tutor_data:
        await callback.message.answer("❌ Помилка отримання даних")
        return

    subjects = ", ".join(tutor_data.get('subjects', [])) or "Не вказано"

    text = (
        "✏️ <b>Редагування анкети</b>\n\n"
        f"👤 <b>Ім'я:</b> {tutor_data.get('name', 'Не вказано')}\n"
        f"📚 <b>Предмети:</b> {subjects}\n"
        f"💰 <b>Ціна:</b> {tutor_data.get('price', 'Не вказано')}\n"
        f"🎓 <b>Освіта:</b> {tutor_data.get('education', 'Не вказано')[:50]}...\n"
        f"💼 <b>Досвід:</b> {tutor_data.get('experience', 'Не вказано')[:50]}...\n\n"
        "Оберіть що хочете змінити:"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_tutor_edit_profile_keyboard()
    )


@settings_router.callback_query(F.data == "tutor_edit_name")
async def tutor_edit_name_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування імені"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_name)

    await callback.message.answer(
        "👤 Введіть нове ім'я:",
        reply_markup=build_cancel_keyboard("tutor_edit_profile_menu")
    )


@settings_router.message(TutorSettingsStates.edit_name)
async def tutor_edit_name_process(message: types.Message, state: FSMContext):
    """Обробка нового імені"""
    new_name = message.text.strip()

    if len(new_name) < 2 or len(new_name) > 100:
        await message.answer("❌ Ім'я має бути від 2 до 100 символів. Спробуйте ще:")
        return

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'name', new_name)

    if success:
        await message.answer(f"✅ Ім'я змінено на: <b>{new_name}</b>", parse_mode="HTML")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "tutor_edit_subjects")
async def tutor_edit_subjects_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування предметів"""
    await callback.answer()

    user_id = callback.from_user.id
    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
    current_subjects = tutor_data.get('subjects', []) if tutor_data else []

    await state.set_state(TutorSettingsStates.select_subjects)
    await state.update_data(selected_subjects=current_subjects)

    await callback.message.answer(
        "📚 Оберіть предмети (натисніть щоб вибрати/зняти):",
        reply_markup=build_subjects_keyboard(current_subjects, "tutor")
    )


@settings_router.callback_query(TutorSettingsStates.select_subjects, F.data.startswith("tutor_toggle_subject:"))
async def tutor_toggle_subject(callback: types.CallbackQuery, state: FSMContext):
    """Перемикання предмету"""
    await callback.answer()

    subject = callback.data.split(":")[1]
    data = await state.get_data()
    selected = data.get('selected_subjects', [])

    if subject in selected:
        selected.remove(subject)
    else:
        selected.append(subject)

    await state.update_data(selected_subjects=selected)

    await callback.message.edit_reply_markup(
        reply_markup=build_subjects_keyboard(selected, "tutor")
    )


@settings_router.callback_query(F.data == "tutor_save_subjects")
async def tutor_save_subjects(callback: types.CallbackQuery, state: FSMContext):
    """Збереження предметів"""
    await callback.answer()

    data = await state.get_data()
    selected = data.get('selected_subjects', [])

    if not selected:
        await callback.message.answer("❌ Оберіть хоча б один предмет")
        return

    user_id = callback.from_user.id
    success = update_tutor_field(user_id, 'subjects', json.dumps(selected, ensure_ascii=False))

    if success:
        await callback.message.answer(f"✅ Предмети оновлено: {', '.join(selected)}")
    else:
        await callback.message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "tutor_cancel_subjects")
async def tutor_cancel_subjects(callback: types.CallbackQuery, state: FSMContext):
    """Скасування редагування предметів"""
    await callback.answer("Скасовано")
    await state.clear()
    await tutor_edit_profile_menu(callback)


@settings_router.callback_query(F.data == "tutor_edit_price")
async def tutor_edit_price_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування ціни"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_price)

    await callback.message.answer(
        "💰 Введіть нову ціну за урок (наприклад: 300 грн/год):",
        reply_markup=build_cancel_keyboard("tutor_edit_profile_menu")
    )


@settings_router.message(TutorSettingsStates.edit_price)
async def tutor_edit_price_process(message: types.Message, state: FSMContext):
    """Обробка нової ціни"""
    new_price = message.text.strip()

    if len(new_price) > 100:
        await message.answer("❌ Занадто довгий текст. Спробуйте коротше:")
        return

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'price', new_price)

    if success:
        await message.answer(f"✅ Ціну змінено на: <b>{new_price}</b>", parse_mode="HTML")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "tutor_edit_bio")
async def tutor_edit_bio_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування опису"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_bio)

    await callback.message.answer(
        "📝 Введіть новий опис про себе:",
        reply_markup=build_cancel_keyboard("tutor_edit_profile_menu")
    )


@settings_router.message(TutorSettingsStates.edit_bio)
async def tutor_edit_bio_process(message: types.Message, state: FSMContext):
    """Обробка нового опису"""
    new_bio = message.text.strip()

    if len(new_bio) > 1000:
        await message.answer("❌ Занадто довгий текст (макс. 1000 символів). Спробуйте коротше:")
        return

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'bio', new_bio)

    if success:
        await message.answer("✅ Опис оновлено!")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "tutor_edit_education")
async def tutor_edit_education_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування освіти"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_education)

    await callback.message.answer(
        "🎓 Введіть інформацію про освіту:",
        reply_markup=build_cancel_keyboard("tutor_edit_profile_menu")
    )


@settings_router.message(TutorSettingsStates.edit_education)
async def tutor_edit_education_process(message: types.Message, state: FSMContext):
    """Обробка нової освіти"""
    new_education = message.text.strip()

    if len(new_education) > 500:
        await message.answer("❌ Занадто довгий текст (макс. 500 символів):")
        return

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'education', new_education)

    if success:
        await message.answer("✅ Освіту оновлено!")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "tutor_edit_experience")
async def tutor_edit_experience_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування досвіду"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_experience)

    await callback.message.answer(
        "💼 Введіть інформацію про досвід роботи:",
        reply_markup=build_cancel_keyboard("tutor_edit_profile_menu")
    )


@settings_router.message(TutorSettingsStates.edit_experience)
async def tutor_edit_experience_process(message: types.Message, state: FSMContext):
    """Обробка нового досвіду"""
    new_experience = message.text.strip()

    if len(new_experience) > 500:
        await message.answer("❌ Занадто довгий текст (макс. 500 символів):")
        return

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'experience', new_experience)

    if success:
        await message.answer("✅ Досвід оновлено!")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "tutor_edit_photo")
async def tutor_edit_photo_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування фото"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_photo)

    await callback.message.answer(
        "📷 Надішліть нове фото:",
        reply_markup=build_cancel_keyboard("tutor_edit_profile_menu")
    )


@settings_router.message(TutorSettingsStates.edit_photo, F.photo)
async def tutor_edit_photo_process(message: types.Message, state: FSMContext):
    """Обробка нового фото"""
    photo_id = message.photo[-1].file_id

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'photo_file_id', photo_id)

    if success:
        await message.answer("✅ Фото оновлено!")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


# ===== РЕПЕТИТОР - КОНТАКТИ =====

@settings_router.callback_query(F.data == "tutor_edit_contacts")
async def tutor_edit_contacts_menu(callback: types.CallbackQuery):
    """Меню редагування контактів"""
    await callback.answer()

    user_id = callback.from_user.id
    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)

    text = (
        "📱 <b>Контактні дані</b>\n\n"
        f"📞 <b>Телефон:</b> {tutor_data.get('phone', 'Не вказано')}\n"
        f"📱 <b>Telegram:</b> {tutor_data.get('telegram_username', 'Не вказано')}\n\n"
        "Оберіть що хочете змінити:"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_tutor_edit_contacts_keyboard()
    )


@settings_router.callback_query(F.data == "tutor_edit_phone")
async def tutor_edit_phone_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування телефону"""
    await callback.answer()
    await state.set_state(TutorSettingsStates.edit_phone)

    await callback.message.answer(
        "📞 Введіть новий номер телефону:",
        reply_markup=build_cancel_keyboard("tutor_edit_contacts")
    )


@settings_router.message(TutorSettingsStates.edit_phone)
async def tutor_edit_phone_process(message: types.Message, state: FSMContext):
    """Обробка нового телефону"""
    new_phone = message.text.strip()

    # Проста валідація
    if len(new_phone) < 10 or len(new_phone) > 20:
        await message.answer("❌ Введіть коректний номер телефону:")
        return

    user_id = message.from_user.id
    success = update_tutor_field(user_id, 'phone', new_phone)

    if success:
        await message.answer(f"✅ Телефон змінено на: <b>{new_phone}</b>", parse_mode="HTML")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


# ===== РЕПЕТИТОР - ПАУЗА =====

@settings_router.callback_query(F.data == "tutor_pause_applications")
async def tutor_pause_applications(callback: types.CallbackQuery):
    """Поставити на паузу прийом заявок"""
    await callback.answer()

    user_id = callback.from_user.id
    success = update_tutor_field(user_id, 'approved', 0)  # 0 = пауза

    if success:
        tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
        await callback.message.answer(
            "⏸️ <b>Прийом заявок призупинено</b>\n\n"
            "Ви більше не з'являтиметесь в пошуку учнів.\n"
            "Поточні учні та заявки залишаться без змін.\n\n"
            "Щоб відновити - зайдіть в налаштування.",
            parse_mode="HTML",
            reply_markup=build_tutor_settings_keyboard(tutor_data)
        )
    else:
        await callback.message.answer("❌ Помилка")


@settings_router.callback_query(F.data == "tutor_resume_applications")
async def tutor_resume_applications(callback: types.CallbackQuery):
    """Відновити прийом заявок"""
    await callback.answer()

    user_id = callback.from_user.id
    success = update_tutor_field(user_id, 'approved', 1)  # 1 = активний

    if success:
        tutor_data = database.db_manager.get_tutor_by_user_id(user_id)
        await callback.message.answer(
            "▶️ <b>Прийом заявок відновлено!</b>\n\n"
            "Тепер ви знову з'являтиметесь в пошуку учнів.",
            parse_mode="HTML",
            reply_markup=build_tutor_settings_keyboard(tutor_data)
        )
    else:
        await callback.message.answer("❌ Помилка")


# ===== РЕПЕТИТОР - ВИДАЛЕННЯ =====

@settings_router.callback_query(F.data == "tutor_delete_account")
async def tutor_delete_account_start(callback: types.CallbackQuery):
    """Початок видалення акаунту репетитора"""
    await callback.answer()

    await callback.message.answer(
        "🗑️ <b>Видалення акаунту</b>\n\n"
        "⚠️ <b>Увага!</b> Ця дія незворотня!\n\n"
        "Буде видалено:\n"
        "• Вашу анкету\n"
        "• Історію заявок\n"
        "• Заплановані уроки\n"
        "• Відгуки та рейтинг\n\n"
        "Ви впевнені?",
        parse_mode="HTML",
        reply_markup=build_confirm_delete_keyboard("tutor")
    )


@settings_router.callback_query(F.data == "tutor_confirm_delete")
async def tutor_confirm_delete(callback: types.CallbackQuery):
    """Підтвердження видалення акаунту репетитора"""
    await callback.answer()

    user_id = callback.from_user.id
    tutor_data = database.db_manager.get_tutor_by_user_id(user_id)

    # Видаляємо
    success = database.db_manager.delete_tutor(user_id)

    if success:
        # Сповіщаємо адміна
        try:
            admin_text = (
                f"🗑️ <b>Репетитор видалив акаунт</b>\n\n"
                f"👤 {tutor_data.get('name', 'Невідомий')}\n"
                f"🆔 {user_id}"
            )
            await callback.bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="HTML")
        except:
            pass

        await callback.message.answer(
            "✅ Ваш акаунт видалено.\n\n"
            "Дякуємо, що були з нами!\n"
            "Ви завжди можете зареєструватися знову: /start"
        )
    else:
        await callback.message.answer("❌ Помилка видалення")


# ===== УЧЕНЬ - ГОЛОВНЕ МЕНЮ НАЛАШТУВАНЬ =====

@settings_router.callback_query(F.data == "student_settings")
async def student_settings_menu(callback: types.CallbackQuery, state: FSMContext):
    """Показати меню налаштувань учня"""
    await callback.answer()
    await state.clear()

    text = (
        "⚙️ <b>Налаштування</b>\n\n"
        "Оберіть що хочете змінити:"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_student_settings_keyboard()
    )


# ===== УЧЕНЬ - РЕДАГУВАННЯ АНКЕТИ =====

@settings_router.callback_query(F.data == "student_edit_profile_menu")
async def student_edit_profile_menu(callback: types.CallbackQuery):
    """Меню редагування анкети учня"""
    await callback.answer()

    user_id = callback.from_user.id
    student_data = database.db_manager.get_student_by_user_id(user_id)

    if not student_data:
        await callback.message.answer("❌ Помилка отримання даних")
        return

    subjects = ", ".join(student_data.get('subjects', [])) or "Не вказано"

    text = (
        "✏️ <b>Редагування анкети</b>\n\n"
        f"👤 <b>Ім'я:</b> {student_data.get('name', 'Не вказано')}\n"
        f"🎒 <b>Клас:</b> {student_data.get('grade', 'Не вказано')}\n"
        f"📚 <b>Предмети:</b> {subjects}\n"
        f"📊 <b>Рівень:</b> {student_data.get('level', 'Не вказано')}\n"
        f"🎯 <b>Цілі:</b> {student_data.get('goals', 'Не вказано')[:50]}...\n\n"
        "Оберіть що хочете змінити:"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_student_edit_profile_keyboard()
    )


@settings_router.callback_query(F.data == "student_edit_name")
async def student_edit_name_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування імені учня"""
    await callback.answer()
    await state.set_state(StudentSettingsStates.edit_name)

    await callback.message.answer(
        "👤 Введіть нове ім'я:",
        reply_markup=build_cancel_keyboard("student_edit_profile_menu")
    )


@settings_router.message(StudentSettingsStates.edit_name)
async def student_edit_name_process(message: types.Message, state: FSMContext):
    """Обробка нового імені учня"""
    new_name = message.text.strip()

    if len(new_name) < 2 or len(new_name) > 100:
        await message.answer("❌ Ім'я має бути від 2 до 100 символів:")
        return

    user_id = message.from_user.id
    success = update_student_field(user_id, 'name', new_name)

    if success:
        await message.answer(f"✅ Ім'я змінено на: <b>{new_name}</b>", parse_mode="HTML")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "student_edit_grade")
async def student_edit_grade_start(callback: types.CallbackQuery):
    """Початок редагування класу"""
    await callback.answer()

    await callback.message.answer(
        "🎒 Оберіть клас:",
        reply_markup=build_grade_keyboard()
    )


@settings_router.callback_query(F.data.startswith("student_set_grade:"))
async def student_set_grade(callback: types.CallbackQuery):
    """Встановлення класу"""
    await callback.answer()

    grade = callback.data.split(":")[1]
    user_id = callback.from_user.id

    success = update_student_field(user_id, 'grade', grade)

    if success:
        await callback.message.answer(f"✅ Клас змінено на: <b>{grade}</b>", parse_mode="HTML")
    else:
        await callback.message.answer("❌ Помилка збереження")


@settings_router.callback_query(F.data == "student_edit_subjects")
async def student_edit_subjects_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування предметів учня"""
    await callback.answer()

    user_id = callback.from_user.id
    student_data = database.db_manager.get_student_by_user_id(user_id)
    current_subjects = student_data.get('subjects', []) if student_data else []

    await state.set_state(StudentSettingsStates.select_subjects)
    await state.update_data(selected_subjects=current_subjects)

    await callback.message.answer(
        "📚 Оберіть предмети:",
        reply_markup=build_subjects_keyboard(current_subjects, "student")
    )


@settings_router.callback_query(StudentSettingsStates.select_subjects, F.data.startswith("student_toggle_subject:"))
async def student_toggle_subject(callback: types.CallbackQuery, state: FSMContext):
    """Перемикання предмету учня"""
    await callback.answer()

    subject = callback.data.split(":")[1]
    data = await state.get_data()
    selected = data.get('selected_subjects', [])

    if subject in selected:
        selected.remove(subject)
    else:
        selected.append(subject)

    await state.update_data(selected_subjects=selected)

    await callback.message.edit_reply_markup(
        reply_markup=build_subjects_keyboard(selected, "student")
    )


@settings_router.callback_query(F.data == "student_save_subjects")
async def student_save_subjects(callback: types.CallbackQuery, state: FSMContext):
    """Збереження предметів учня"""
    await callback.answer()

    data = await state.get_data()
    selected = data.get('selected_subjects', [])

    if not selected:
        await callback.message.answer("❌ Оберіть хоча б один предмет")
        return

    user_id = callback.from_user.id
    success = update_student_field(user_id, 'subjects', json.dumps(selected, ensure_ascii=False))

    if success:
        await callback.message.answer(f"✅ Предмети оновлено: {', '.join(selected)}")
    else:
        await callback.message.answer("❌ Помилка збереження")

    await state.clear()


@settings_router.callback_query(F.data == "student_cancel_subjects")
async def student_cancel_subjects(callback: types.CallbackQuery, state: FSMContext):
    """Скасування редагування предметів учня"""
    await callback.answer("Скасовано")
    await state.clear()
    await student_edit_profile_menu(callback)


@settings_router.callback_query(F.data == "student_edit_level")
async def student_edit_level_start(callback: types.CallbackQuery):
    """Початок редагування рівня"""
    await callback.answer()

    await callback.message.answer(
        "📊 Оберіть рівень підготовки:",
        reply_markup=build_level_keyboard()
    )


@settings_router.callback_query(F.data.startswith("student_set_level:"))
async def student_set_level(callback: types.CallbackQuery):
    """Встановлення рівня"""
    await callback.answer()

    level = callback.data.split(":")[1]
    user_id = callback.from_user.id

    success = update_student_field(user_id, 'level', level)

    if success:
        await callback.message.answer(f"✅ Рівень змінено на: <b>{level}</b>", parse_mode="HTML")
    else:
        await callback.message.answer("❌ Помилка збереження")


@settings_router.callback_query(F.data == "student_edit_goals")
async def student_edit_goals_start(callback: types.CallbackQuery, state: FSMContext):
    """Початок редагування цілей"""
    await callback.answer()
    await state.set_state(StudentSettingsStates.edit_goals)

    await callback.message.answer(
        "🎯 Опишіть ваші цілі навчання:",
        reply_markup=build_cancel_keyboard("student_edit_profile_menu")
    )


@settings_router.message(StudentSettingsStates.edit_goals)
async def student_edit_goals_process(message: types.Message, state: FSMContext):
    """Обробка нових цілей"""
    new_goals = message.text.strip()

    if len(new_goals) > 500:
        await message.answer("❌ Занадто довгий текст (макс. 500 символів):")
        return

    user_id = message.from_user.id
    success = update_student_field(user_id, 'goals', new_goals)

    if success:
        await message.answer("✅ Цілі оновлено!")
    else:
        await message.answer("❌ Помилка збереження")

    await state.clear()


# ===== УЧЕНЬ - ВИДАЛЕННЯ =====

@settings_router.callback_query(F.data == "student_delete_account")
async def student_delete_account_start(callback: types.CallbackQuery):
    """Початок видалення акаунту учня"""
    await callback.answer()

    await callback.message.answer(
        "🗑️ <b>Видалення акаунту</b>\n\n"
        "⚠️ <b>Увага!</b> Ця дія незворотня!\n\n"
        "Буде видалено:\n"
        "• Вашу анкету\n"
        "• Історію заявок\n"
        "• Заплановані уроки\n\n"
        "Ви впевнені?",
        parse_mode="HTML",
        reply_markup=build_confirm_delete_keyboard("student")
    )


@settings_router.callback_query(F.data == "student_confirm_delete")
async def student_confirm_delete(callback: types.CallbackQuery):
    """Підтвердження видалення акаунту учня"""
    await callback.answer()

    user_id = callback.from_user.id
    student_data = database.db_manager.get_student_by_user_id(user_id)

    # Видаляємо
    success = database.db_manager.delete_student(user_id)

    if success:
        # Сповіщаємо адміна
        try:
            admin_text = (
                f"🗑️ <b>Учень видалив акаунт</b>\n\n"
                f"👤 {student_data.get('name', 'Невідомий')}\n"
                f"🆔 {user_id}"
            )
            await callback.bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="HTML")
        except:
            pass

        await callback.message.answer(
            "✅ Ваш акаунт видалено.\n\n"
            "Дякуємо, що були з нами!\n"
            "Ви завжди можете зареєструватися знову: /start"
        )
    else:
        await callback.message.answer("❌ Помилка видалення")


# ===== ДОПОМІЖНІ ФУНКЦІЇ =====

def update_tutor_field(user_id: int, field: str, value) -> bool:
    """Оновити поле репетитора"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            query = f"UPDATE tutors SET {field} = %s WHERE user_id = %s"
            cursor.execute(query, (value, user_id))
            conn.commit()
            # Повертаємо True якщо запит виконався (навіть якщо значення не змінилось)
            return True
    except Exception as e:
        logger.error(f"Помилка оновлення поля {field}: {e}")
        return False


def update_student_field(user_id: int, field: str, value) -> bool:
    """Оновити поле учня"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            query = f"UPDATE students SET {field} = %s WHERE user_id = %s"
            cursor.execute(query, (value, user_id))
            conn.commit()
            return True
    except Exception as e:
        logger.error(f"Помилка оновлення поля {field}: {e}")
        return False


def register_settings_router(dp):
    """Реєстрація роутера налаштувань"""
    dp.include_router(settings_router)
    logger.info("✅ Settings router registered")