# tutor/handlers.py
import logging
from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

from .states import TutorForm
from .keyboards import build_subjects_kb, build_services_kb
from .services import SUBJECTS, SERVICES
import database

# Імпортуємо спільні хендлери
from common.handlers import (
    create_toggle_handler,
    create_done_handler,
    create_edit_done_handler,
    create_back_to_form_handler,
    create_edit_field_handler,
)

tutor_router = Router()
logger = logging.getLogger(__name__)

ADMIN_CHAT_ID = -4831401432


async def show_final_form(state: FSMContext, message: types.Message):
    """Показати фінальну анкету з фото"""
    data = await state.get_data()
    subjects = ", ".join(data.get("subjects", [])) if data.get("subjects") else "—"
    services = ", ".join(data.get("services", [])) if data.get("services") else "—"
    text = (
        f"<b>Перевірте свою анкету</b>\n\n"
        f"👤 Ім'я: {data.get('name')}\n"
        f"🔗 Telegram: {data.get('telegram_username')}\n"
        f"📞 Телефон: {data.get('phone')}\n"
        f"📘 Предмети: {subjects}\n"
        f"🛠 Послуги: {services}\n"
        f"🎂 Вік: {data.get('age')}\n"
        f"📄 Про себе: {data.get('bio')}\n"
        f"🎓 Освіта: {data.get('education')}\n"
        f"💼 Досвід: {data.get('experience')}\n"
        f"🚻 Стать: {data.get('gender')}\n"
        f"💵 Ціна: {data.get('price')} грн/год\n"
        f"📸 Фото: {'✅ Додано' if data.get('photo') else '❌ Не додано'}\n"
    )
    kb = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text="✅ Підтвердити", callback_data="tutor_confirm_ok")],
            [types.InlineKeyboardButton(text="✏️ Виправити", callback_data="tutor_confirm_edit")],
        ]
    )
    if data.get('photo'):
        await message.answer_photo(photo=data.get('photo'), caption=text, parse_mode="HTML", reply_markup=kb)
    else:
        await message.answer(text, parse_mode="HTML", reply_markup=kb)
    await state.set_state(TutorForm.confirm)
    logger.info(f"Анкета показана користувачу {message.from_user.id}")


# Хендлери введення даних
@tutor_router.message(StateFilter(TutorForm.name), F.text)
async def tutor_name_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field == "name":
        await state.update_data(name=message.text, editing_field=None)
        await message.answer("✅ Ім'я успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(name=message.text)
    if message.from_user.username:
        await state.update_data(telegram_username=f"@{message.from_user.username}")
        await message.answer("Введи номер телефону:")
        await state.set_state(TutorForm.phone)
    else:
        await message.answer("Введи свій Telegram нік (починається з @):")
        await state.set_state(TutorForm.telegram_username)


@tutor_router.message(StateFilter(TutorForm.telegram_username), F.text)
async def tutor_username_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    username = message.text.strip()
    if not username.startswith("@"):
        await message.answer("❌ Нік має починатися з @. Спробуй ще раз:")
        return

    if editing_field == "telegram_username":
        await state.update_data(telegram_username=username, editing_field=None)
        await message.answer("✅ Telegram-нік успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(telegram_username=username)
    await message.answer("Введи номер телефону:")
    await state.set_state(TutorForm.phone)

@tutor_router.message(StateFilter(TutorForm.phone), F.text)
async def tutor_phone_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field == "phone":
        await state.update_data(phone=message.text, editing_field=None)
        await message.answer("✅ Телефон успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(phone=message.text)
    kb = build_subjects_kb()
    await message.answer("Оберіть предмети (можна кілька):", reply_markup=kb)
    await state.set_state(TutorForm.subjects)

# --- Спільні хендлери для предметів ---
subject_toggle = create_toggle_handler(SUBJECTS, "subjects", build_subjects_kb)
async def next_step_after_subjects(callback: types.CallbackQuery, state: FSMContext):
    kb = build_services_kb()
    await callback.message.answer("Оберіть послуги, які ви надаєте:", reply_markup=kb)
    await state.set_state(TutorForm.services)
subject_done = create_done_handler("subjects", "предмет", show_final_form, next_step_after_subjects)
subject_edit_done = create_edit_done_handler("subjects", "предмет", show_final_form)

# Реєстрація хендлерів
tutor_router.callback_query(StateFilter(TutorForm.subjects), F.data.startswith("subject_toggle"))(subject_toggle)
tutor_router.callback_query(StateFilter(TutorForm.subjects), F.data == "subject_done")(subject_done)
tutor_router.callback_query(StateFilter(TutorForm.subjects), F.data == "subject_edit_done")(subject_edit_done)

# --- Спільні хендлери для послуг ---
service_toggle = create_toggle_handler(SERVICES, "services", build_services_kb)
async def next_step_after_services(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Вкажи свій вік (тільки цифри):")
    await state.set_state(TutorForm.age)
service_done = create_done_handler("services", "послугу", show_final_form, next_step_after_services)
service_edit_done = create_edit_done_handler("services", "послугу", show_final_form)

# Реєстрація хендлерів
tutor_router.callback_query(StateFilter(TutorForm.services), F.data.startswith("service_toggle"))(service_toggle)
tutor_router.callback_query(StateFilter(TutorForm.services), F.data == "service_done")(service_done)
tutor_router.callback_query(StateFilter(TutorForm.services), F.data == "service_edit_done")(service_edit_done)

# Інші message-хендлери (унікальні)
@tutor_router.message(StateFilter(TutorForm.age), F.text)
async def tutor_age_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    txt = message.text.strip()
    if not txt.isdigit():
        await message.answer("❌ Вік має складатися лише з цифр. Спробуй ще раз:")
        return

    if editing_field == "age":
        await state.update_data(age=int(txt), editing_field=None)
        await message.answer("✅ Вік успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(age=int(txt))
    await message.answer("Напиши про себе:")
    await state.set_state(TutorForm.bio)


@tutor_router.message(StateFilter(TutorForm.bio), F.text)
async def tutor_bio_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field == "bio":
        await state.update_data(bio=message.text, editing_field=None)
        await message.answer("✅ Про себе успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(bio=message.text)
    await message.answer("Напиши про свою освіту:")
    await state.set_state(TutorForm.education)

@tutor_router.message(StateFilter(TutorForm.education), F.text)
async def tutor_education_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field == "education":
        await state.update_data(education=message.text, editing_field=None)
        await message.answer("✅ Освіта успішно оновлена.")
        await show_final_form(state, message)
        return

    await state.update_data(education=message.text)
    await message.answer("Вкажи свій досвід роботи:")
    await state.set_state(TutorForm.experience)


@tutor_router.message(StateFilter(TutorForm.experience), F.text)
async def tutor_experience_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field == "experience":
        await state.update_data(experience=message.text, editing_field=None)
        await message.answer("✅ Досвід успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(experience=message.text)
    await message.answer("📸 Надішліть своє фото для анкети:")
    await state.set_state(TutorForm.photo)


@tutor_router.message(StateFilter(TutorForm.photo), F.photo)
async def tutor_photo_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")
    photo_file_id = message.photo[-1].file_id  # найбільша версія

    if editing_field == "photo":
        await state.update_data(photo=photo_file_id, editing_field=None)
        await message.answer("✅ Фото успішно оновлено.")
        await show_final_form(state, message)
        return

    await state.update_data(photo=photo_file_id)
    # Переходимо до наступного кроку: стать
    kb = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text="Чоловік", callback_data="gender_male")],
            [types.InlineKeyboardButton(text="Жінка", callback_data="gender_female")],
        ]
    )
    await message.answer("Вкажіть свою стать:", reply_markup=kb)
    await state.set_state(TutorForm.gender)

@tutor_router.message(StateFilter(TutorForm.photo), ~F.photo)
async def invalid_photo_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    await message.answer("❌ Будь ласка, надішліть фото (не файл, не стікер). Натисніть на скріпку і оберіть 'Фото'.")

@tutor_router.callback_query(StateFilter(TutorForm.gender), F.data.startswith("gender_"))
async def gender_chosen(callback: types.CallbackQuery, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    gender = "Чоловік" if callback.data == "gender_male" else "Жінка"

    if editing_field == "gender":
        await state.update_data(gender=gender, editing_field=None)
        await callback.message.answer(f"✅ Стать оновлена: {gender}")
        await show_final_form(state, callback.message)
        await callback.answer()
        return

    await state.update_data(gender=gender)
    await callback.message.answer(f"Ваша стать: {gender} ✅")
    await callback.message.answer("Вкажи ціну за заняття (грн/год):")
    await state.set_state(TutorForm.price)
    await callback.answer()

@tutor_router.message(StateFilter(TutorForm.price), F.text)
async def tutor_price_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field == "price":
        await state.update_data(price=message.text, editing_field=None)
        await message.answer("✅ Ціна успішно оновлена.")
        await show_final_form(state, message)
        return

    await state.update_data(price=message.text)
    await show_final_form(state, message)


# Callback-хендлери підтвердження (унікальні)
@tutor_router.callback_query(StateFilter(TutorForm.confirm), F.data == "tutor_confirm_ok")
async def tutor_confirm_ok(callback: types.CallbackQuery, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    data["user_id"] = callback.from_user.id

    if database.db_manager is None:
        await callback.message.answer("❌ Помилка підключення до БД")
        return

    success = database.db_manager.save_tutor(data, approved=False)

    if not success:
        await callback.message.answer("❌ Помилка збереження в БД. Спробуйте ще раз.")
        return

    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    await callback.message.answer("✅ Заявку відправлено на розгляд адміністратору! Очікуйте підтвердження.")
    await state.clear()
    await callback.answer("Заявку відправлено!")

    subjects = ", ".join(data.get("subjects", [])) if data.get("subjects") else "—"
    services = ", ".join(data.get("services", [])) if data.get("services") else "—"
    admin_text = (
        f"<b>Нова заявка репетитора</b>\n\n"
        f"👤 Ім'я: {data.get('name')}\n"
        f"🔗 Telegram: {data.get('telegram_username')}\n"
        f"📞 Телефон: {data.get('phone')}\n"
        f"📘 Предмети: {subjects}\n"
        f"🛠 Послуги: {services}\n"
        f"🎂 Вік: {data.get('age')}\n"
        f"📄 Про себе: {data.get('bio')}\n"
        f"🎓 Освіта: {data.get('education')}\n"
        f"💼 Досвід: {data.get('experience')}\n"
        f"🚻 Стать: {data.get('gender')}\n"
        f"💵 Ціна: {data.get('price')} грн/год\n"
        f"\n⚠️ <b>Заявка збережена в БД з approved=FALSE</b>"
    )

    kb_admin = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text="✅ Підтвердити", callback_data=f"admin_approve_tutor:{data['user_id']}"),
                types.InlineKeyboardButton(text="❌ Відхилити", callback_data=f"admin_reject_tutor:{data['user_id']}"),
            ]
        ]
    )

    try:
        if data.get('photo'):
            await callback.bot.send_photo(ADMIN_CHAT_ID, photo=data.get('photo'), caption=admin_text, parse_mode="HTML", reply_markup=kb_admin)
        else:
            await callback.bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="HTML", reply_markup=kb_admin)
    except Exception as e:
        logger.exception("Не вдалося відправити в адмінський чат: %s", e)


@tutor_router.callback_query(StateFilter(TutorForm.confirm), F.data == "tutor_confirm_edit")
async def tutor_confirm_edit(callback: types.CallbackQuery, state: FSMContext):
    # ... (код без змін)
    kb = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text="👤 Ім'я", callback_data="edit_name")],
            [types.InlineKeyboardButton(text="🔗 Telegram-нік", callback_data="edit_telegram_username")],
            [types.InlineKeyboardButton(text="📞 Телефон", callback_data="edit_phone")],
            [types.InlineKeyboardButton(text="📘 Предмети", callback_data="edit_subjects")],
            [types.InlineKeyboardButton(text="🛠 Послуги", callback_data="edit_services")],
            [types.InlineKeyboardButton(text="🎂 Вік", callback_data="edit_age")],
            [types.InlineKeyboardButton(text="📄 Про себе", callback_data="edit_bio")],
            [types.InlineKeyboardButton(text="🎓 Освіта", callback_data="edit_education")],
            [types.InlineKeyboardButton(text="💼 Досвід", callback_data="edit_experience")],
            [types.InlineKeyboardButton(text="📸 Фото", callback_data="edit_photo")],
            [types.InlineKeyboardButton(text="🚻 Стать", callback_data="edit_gender")],
            [types.InlineKeyboardButton(text="💵 Ціна", callback_data="edit_price")],
            [types.InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_tutor_form")],
        ]
    )
    await callback.message.answer("✏️ Обери, що хочеш виправити:", reply_markup=kb)
    await state.set_state(TutorForm.edit_choice)
    await callback.answer()


# --- Спільні хендлери для редагування ---
back_to_tutor_form = create_back_to_form_handler(show_final_form)

# Спеціальні обробники для полів з клавіатурами
async def handle_edit_gender(callback: types.CallbackQuery, state: FSMContext):
    kb = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text="Чоловік", callback_data="gender_male")],
            [types.InlineKeyboardButton(text="Жінка", callback_data="gender_female")],
        ]
    )
    await callback.message.answer("Оберіть нову стать:", reply_markup=kb)
    await state.set_state(TutorForm.gender)

async def handle_edit_subjects(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    kb = build_subjects_kb(data.get("subjects", []), editing=True)
    await callback.message.answer("Оберіть предмети ще раз:", reply_markup=kb)
    await state.set_state(TutorForm.subjects)

async def handle_edit_services(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    kb = build_services_kb(data.get("services", []), editing=True)
    await callback.message.answer("Оберіть послуги ще раз:", reply_markup=kb)
    await state.set_state(TutorForm.services)

async def handle_edit_photo(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Надішли нове фото:")
    await state.set_state(TutorForm.photo)


edit_tutor_field = create_edit_field_handler(
    prompts={
        "name": "Введи нове ім'я:",
        "telegram_username": "Введи новий Telegram нік (з @):",
        "phone": "Введи новий номер телефону:",
        "age": "Вкажи новий вік (тільки цифри):",
        "bio": "Напиши нову інформацію про себе:",
        "education": "Вкажи нову освіту:",
        "experience": "Вкажи новий досвід роботи:",
        "price": "Вкажи нову ціну за заняття:",
    },
    form_states=TutorForm,
    special_handlers={
        "gender": handle_edit_gender,
        "subjects": handle_edit_subjects,
        "services": handle_edit_services,
        "photo": handle_edit_photo,
    }
)

# Реєстрація хендлерів
tutor_router.callback_query(StateFilter(TutorForm.edit_choice), F.data == "back_to_tutor_form")(back_to_tutor_form)
tutor_router.callback_query(StateFilter(TutorForm.edit_choice), F.data.startswith("edit_"))(edit_tutor_field)