# student/handlers.py
import logging
from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from .states import StudentForm
from .keyboards import build_subjects_kb, build_services_kb, build_grade_kb
from .services import SUBJECTS, SERVICES, GRADES
import database

# Імпортуємо спільні хендлери
from common.handlers import (
    create_toggle_handler,
    create_done_handler,
    create_edit_done_handler,
    create_back_to_form_handler,
    create_edit_field_handler,
)

student_router = Router()
logger = logging.getLogger(__name__)

ADMIN_CHAT_ID = -4983393334


async def show_student_form(state: FSMContext, message: types.Message):
    """Показати фінальну анкету учня"""
    data = await state.get_data()
    subjects = ", ".join(data.get("subjects", [])) if data.get("subjects") else "—"
    services = ", ".join(data.get("services", [])) if data.get("services") else "—"
    text = (
        f"<b>Перевірте свою анкету</b>\n\n"
        f"📋 <b>Анкета учня</b>\n\n"
        f"👤 Ім'я: {data.get('name')}\n"
        f"🔗 Telegram: {data.get('telegram_username') or '—'}\n"
        f"🎂 Вік: {data.get('age')}\n"
        f"🎒 Клас: {data.get('grade', '—')}\n"
        f"📘 Предмети: {subjects}\n"
        f"🛠 Послуги: {services}\n"
        f"📊 Рівень знань: {data.get('level')}\n"
        f"🎯 Цілі навчання: {data.get('goals')}\n"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Підтвердити", callback_data="student_confirm_ok")],
            [InlineKeyboardButton(text="✏️ Виправити", callback_data="student_confirm_edit")],
        ]
    )
    await message.answer(text, parse_mode="HTML", reply_markup=kb)
    await state.set_state(StudentForm.confirm)
    logger.info(f"Анкета показана користувачу {message.from_user.id}")


# Обробники станів (унікальні)
@student_router.message(StateFilter(StudentForm.name), F.text)
async def student_name_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field:
        await state.update_data(name=message.text, editing_field=None)
        await message.answer("✅ Ім'я успішно оновлено.")
        await show_student_form(state, message)
        return

    await state.update_data(name=message.text)
    if message.from_user.username:
        await state.update_data(telegram_username=f"@{message.from_user.username}")
        await message.answer("🎂 Вкажи свій вік (тільки цифри):")
        await state.set_state(StudentForm.age)
    else:
        await message.answer("Введи свій Telegram нік (починається з @:)")
        await state.set_state(StudentForm.telegram_username)

@student_router.message(StateFilter(StudentForm.telegram_username), F.text)
async def student_username_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    username = message.text.strip()
    if not username.startswith("@"):
        await message.answer("❌ Нік має починатися з @. Спробуй ще раз:")
        return

    if editing_field:
        await state.update_data(telegram_username=username, editing_field=None)
        await message.answer("✅ Telegram-нік успішно оновлено.")
        await show_student_form(state, message)
        return

    await state.update_data(telegram_username=username)
    await message.answer("🎂 Вкажи свій вік (тільки цифри):")
    await state.set_state(StudentForm.age)

@student_router.message(StateFilter(StudentForm.age), F.text)
async def student_age_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    txt = message.text.strip()
    if not txt.isdigit():
        await message.answer("❌ Вік має складатися лише з цифр. Спробуй ще раз:")
        return

    age = int(txt)
    if age < 3 or age > 100:
        await message.answer("❌ Введи реальний вік (від 3 до 100 років):")
        return

    if editing_field:
        await state.update_data(age=age, editing_field=None)
        await message.answer("✅ Вік успішно оновлено.")
        await show_student_form(state, message)
        return

    await state.update_data(age=age)
    kb = build_grade_kb()
    await message.answer("🎒 Обери свій клас/рівень освіти:", reply_markup=kb)
    await state.set_state(StudentForm.grade)


@student_router.callback_query(StateFilter(StudentForm.grade), F.data.startswith("grade_"))
async def grade_chosen(callback: types.CallbackQuery, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    try:
        grade_idx = int(callback.data.split("_")[1])
        grade = GRADES[grade_idx]
    except (ValueError, IndexError):
        await callback.answer("Невірний клас.", show_alert=True)
        return

    if editing_field:
        await state.update_data(grade=grade, editing_field=None)
        try:
            await callback.message.delete()
        except:
            await callback.message.edit_reply_markup(reply_markup=None)

        await callback.message.answer(f"✅ Клас оновлено: {grade}")
        await show_student_form(state, callback.message)
        await callback.answer()
        return

    await state.update_data(grade=grade)

    try:
        await callback.message.edit_text(f"Ваш клас/рівень: {grade} ✅")
    except:
        await callback.message.answer(f"Ваш клас/рівень: {grade} ✅")

    kb = build_subjects_kb()
    await callback.message.answer("Обери предмети (можна кілька):", reply_markup=kb)
    await state.set_state(StudentForm.subjects)
    await callback.answer()


# --- Спільні хендлери для предметів ---
student_subject_toggle = create_toggle_handler(SUBJECTS, "subjects", build_subjects_kb)
async def next_step_after_subjects_student(callback: types.CallbackQuery, state: FSMContext):
    kb = build_services_kb()
    await callback.message.answer("Обери послуги, які тебе цікавлять:", reply_markup=kb)
    await state.set_state(StudentForm.services)
student_subject_done = create_done_handler("subjects", "предмет", show_student_form, next_step_after_subjects_student)
student_subject_edit_done = create_edit_done_handler("subjects", "предмет", show_student_form)

# Реєстрація хендлерів
student_router.callback_query(StateFilter(StudentForm.subjects), F.data.startswith("subject_toggle"))(student_subject_toggle)
student_router.callback_query(StateFilter(StudentForm.subjects), F.data == "subject_done")(student_subject_done)
student_router.callback_query(StateFilter(StudentForm.subjects), F.data == "subject_edit_done")(student_subject_edit_done)

# --- Спільні хендлери для послуг ---
student_service_toggle = create_toggle_handler(SERVICES, "services", build_services_kb)
async def next_step_after_services_student(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("📊 Вкажи свій рівень знань (початковий, середній, просунутий):")
    await state.set_state(StudentForm.level)
student_service_done = create_done_handler("services", "послугу", show_student_form, next_step_after_services_student)
student_service_edit_done = create_edit_done_handler("services", "послугу", show_student_form)

# Реєстрація хендлерів
student_router.callback_query(StateFilter(StudentForm.services), F.data.startswith("service_toggle"))(student_service_toggle)
student_router.callback_query(StateFilter(StudentForm.services), F.data == "service_done")(student_service_done)
student_router.callback_query(StateFilter(StudentForm.services), F.data == "service_edit_done")(student_service_edit_done)

@student_router.message(StateFilter(StudentForm.level), F.text)
async def student_level_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field:
        await state.update_data(level=message.text, editing_field=None)
        await message.answer("✅ Рівень знань успішно оновлено.")
        await show_student_form(state, message)
        return

    await state.update_data(level=message.text)
    await message.answer("🎯 Напиши свою ціль навчання:")
    await state.set_state(StudentForm.goals)


@student_router.message(StateFilter(StudentForm.goals), F.text)
async def student_goals_handler(message: types.Message, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    editing_field = data.get("editing_field")

    if editing_field:
        await state.update_data(goals=message.text, editing_field=None)
        await message.answer("✅ Цілі навчання успішно оновлено.")
        await show_student_form(state, message)
        return

    await state.update_data(goals=message.text, user_id=message.from_user.id)
    await show_student_form(state, message)


# Callback-обробники підтвердження (унікальні)
@student_router.callback_query(StateFilter(StudentForm.confirm), F.data == "student_confirm_ok")
async def student_confirm_ok(callback: types.CallbackQuery, state: FSMContext):
    # ... (код без змін)
    data = await state.get_data()
    data["user_id"] = callback.from_user.id

    if database.db_manager is None:
        await callback.message.answer("❌ Помилка підключення до БД")
        return

    success = database.db_manager.save_student(data, approved=False)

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
        f"<b>Нова заявка учня</b>\n\n"
        f"👤 Ім'я: {data.get('name')}\n"
        f"🔗 Telegram: {data.get('telegram_username')}\n"
        f"🎂 Вік: {data.get('age')}\n"
        f"🎒 Клас: {data.get('grade')}\n"
        f"📘 Предмети: {subjects}\n"
        f"🛠 Послуги: {services}\n"
        f"📊 Рівень знань: {data.get('level')}\n"
        f"🎯 Цілі навчання: {data.get('goals')}\n"
        f"\n⚠️ <b>Заявка збережена в БД з approved=FALSE</b>"
    )

    kb_admin = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Підтвердити", callback_data=f"admin_approve_student:{callback.from_user.id}"),
                InlineKeyboardButton(text="❌ Відхилити", callback_data=f"admin_reject_student:{callback.from_user.id}")
            ]
        ]
    )

    try:
        await callback.bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="HTML", reply_markup=kb_admin)
    except Exception as e:
        logger.exception("Не вдалося відправити в адмінський чат: %s", e)

@student_router.callback_query(StateFilter(StudentForm.confirm), F.data == "student_confirm_edit")
async def student_confirm_edit(callback: types.CallbackQuery, state: FSMContext):
    # ... (код без змін)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👤 Ім'я", callback_data="edit_name")],
            [InlineKeyboardButton(text="🔗 Telegram-нік", callback_data="edit_telegram_username")],
            [InlineKeyboardButton(text="🎂 Вік", callback_data="edit_age")],
            [InlineKeyboardButton(text="🎒 Клас", callback_data="edit_grade")],
            [InlineKeyboardButton(text="📘 Предмети", callback_data="edit_subjects")],
            [InlineKeyboardButton(text="🛠 Послуги", callback_data="edit_services")],
            [InlineKeyboardButton(text="📊 Рівень знань", callback_data="edit_level")],
            [InlineKeyboardButton(text="🎯 Цілі навчання", callback_data="edit_goals")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_student_form")],
        ]
    )
    await callback.message.answer("✏️ Обери, що хочеш виправити:", reply_markup=kb)
    await state.set_state(StudentForm.edit_choice)
    await callback.answer()

# --- Спільні хендлери для редагування ---
back_to_student_form = create_back_to_form_handler(show_student_form)

# Спеціальні обробники для полів з клавіатурами
async def handle_edit_grade_student(callback: types.CallbackQuery, state: FSMContext):
    kb = build_grade_kb()
    await callback.message.answer("Обери новий клас:", reply_markup=kb)
    await state.set_state(StudentForm.grade)

async def handle_edit_subjects_student(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    kb = build_subjects_kb(data.get("subjects", []), editing=True)
    await callback.message.answer("Обери предмети ще раз:", reply_markup=kb)
    await state.set_state(StudentForm.subjects)

async def handle_edit_services_student(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    kb = build_services_kb(data.get("services", []), editing=True)
    await callback.message.answer("Обери послуги ще раз:", reply_markup=kb)
    await state.set_state(StudentForm.services)

edit_student_field = create_edit_field_handler(
    prompts={
        "name": "Введи нове ім'я:",
        "telegram_username": "Введи новий Telegram нік (з @ ,обов'язково Telegram нік має бути присутній, якщо його немає, репетитор не зможе знайти вас, якщо у вас немає нікнейму, творіть його в налаштуванні профілю): ",
        "age": "Вкажи новий вік (тільки цифри):",
        "level": "Вкажи новий рівень знань:",
        "goals": "Напиши нові цілі навчання:",
    },
    form_states=StudentForm,
    special_handlers={
        "grade": handle_edit_grade_student,
        "subjects": handle_edit_subjects_student,
        "services": handle_edit_services_student,
    }
)

# Реєстрація хендлерів
student_router.callback_query(StateFilter(StudentForm.edit_choice), F.data == "back_to_student_form")(back_to_student_form)
student_router.callback_query(StateFilter(StudentForm.edit_choice), F.data.startswith("edit_"))(edit_student_field)