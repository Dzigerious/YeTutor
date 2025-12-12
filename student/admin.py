# student/admin.py - Адміністрування учнів
import logging
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import database

logger = logging.getLogger(__name__)

student_admin_router = Router()

ADMINS = [1108634314]


class StudentAdminStates(StatesGroup):
    """FSM стани для адмін функцій учнів"""
    sending_message = State()


# ===== ДОПОМІЖНІ ФУНКЦІЇ =====

def is_admin(user_id: int) -> bool:
    """Перевірити чи є користувач адміном"""
    return user_id in ADMINS


def get_all_students() -> list:
    """Отримати всіх учнів"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("""
                SELECT s.user_id, s.name, s.telegram_username, s.grade, s.approved,
                       s.created_at,
                       (SELECT COUNT(DISTINCT tutor_id) FROM applications 
                        WHERE student_id = s.user_id AND status = 'accepted') as tutors_count,
                       (SELECT COUNT(*) FROM lessons 
                        WHERE student_id = s.user_id AND status = 'completed') as lessons_count,
                       (SELECT COUNT(*) FROM lessons 
                        WHERE student_id = s.user_id AND status = 'scheduled') as scheduled_count
                FROM students s
                ORDER BY s.created_at DESC
            """)
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка отримання учнів: {e}")
        return []


def get_student_full_info(student_id: int) -> dict:
    """Отримати повну інформацію про учня"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            cursor.execute("""
                SELECT * FROM students WHERE user_id = %s
            """, (student_id,))
            student = cursor.fetchone()

            if not student:
                return None

            # Кількість репетиторів
            cursor.execute("""
                SELECT COUNT(DISTINCT tutor_id) as cnt
                FROM applications 
                WHERE student_id = %s AND status = 'accepted'
            """, (student_id,))
            result = cursor.fetchone()
            student['tutors_count'] = result['cnt'] if result else 0

            # Кількість уроків
            cursor.execute("""
                SELECT 
                    COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed,
                    COUNT(CASE WHEN status = 'scheduled' THEN 1 END) as scheduled,
                    COUNT(CASE WHEN status = 'cancelled' THEN 1 END) as cancelled
                FROM lessons WHERE student_id = %s
            """, (student_id,))
            result = cursor.fetchone()
            student['completed_lessons'] = result['completed'] if result else 0
            student['scheduled_lessons'] = result['scheduled'] if result else 0
            student['cancelled_lessons'] = result['cancelled'] if result else 0

            # Загальна сума - беремо з репетиторів
            cursor.execute("""
                SELECT SUM(t.price) as total 
                FROM lessons l
                JOIN tutors t ON l.tutor_id = t.user_id
                WHERE l.student_id = %s AND l.status = 'completed'
            """, (student_id,))
            result = cursor.fetchone()
            student['total_spent'] = float(result['total']) if result and result['total'] else 0

            return student
    except Exception as e:
        logger.error(f"Помилка отримання інформації про учня {student_id}: {e}")
        return None


def get_student_tutors(student_id: int) -> list:
    """Отримати репетиторів учня"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("""
                SELECT t.user_id, t.name, t.telegram_username, t.subjects, t.price,
                       (SELECT COUNT(*) FROM lessons 
                        WHERE tutor_id = t.user_id AND student_id = %s AND status = 'completed') as lessons_count
                FROM tutors t
                JOIN applications a ON t.user_id = a.tutor_id
                WHERE a.student_id = %s AND a.status = 'accepted'
                ORDER BY lessons_count DESC
            """, (student_id, student_id))
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка: {e}")
        return []


def get_student_lessons(student_id: int, limit: int = 10) -> list:
    """Отримати останні уроки учня"""
    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("""
                SELECT l.*, t.name as tutor_name, t.price as price
                FROM lessons l
                JOIN tutors t ON l.tutor_id = t.user_id
                WHERE l.student_id = %s
                ORDER BY l.scheduled_time DESC
                LIMIT %s
            """, (student_id, limit))
            return cursor.fetchall()
    except Exception as e:
        logger.error(f"Помилка: {e}")
        return []


# ===== КЛАВІАТУРИ =====

def build_students_admin_main_keyboard() -> InlineKeyboardMarkup:
    """Головна клавіатура адмін-панелі учнів"""
    keyboard = [
        [InlineKeyboardButton(text="👨‍🎓 Список учнів", callback_data="adm_students:0")],
        [InlineKeyboardButton(text="📊 Статистика учнів", callback_data="adm_students_stats")],
        [InlineKeyboardButton(text="🔍 Пошук учня", callback_data="adm_search_student")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_students_list_keyboard(students: list, page: int = 0, per_page: int = 10) -> InlineKeyboardMarkup:
    """Клавіатура списку учнів з пагінацією"""
    keyboard = []

    start = page * per_page
    end = start + per_page
    page_students = students[start:end]

    for student in page_students:
        lessons = student.get('lessons_count', 0) or 0
        tutors = student.get('tutors_count', 0) or 0

        # Статус
        status = "🟢" if tutors > 0 else "⚪"

        name = student.get('name', 'Без імені')[:18]
        btn_text = f"{status} {name} | 📚{lessons}"

        keyboard.append([InlineKeyboardButton(
            text=btn_text,
            callback_data=f"adm_student:{student['user_id']}"
        )])

    # Пагінація
    nav_buttons = []
    total_pages = (len(students) + per_page - 1) // per_page

    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"adm_students:{page - 1}"))

    nav_buttons.append(InlineKeyboardButton(text=f"{page + 1}/{max(total_pages, 1)}", callback_data="adm_noop"))

    if end < len(students):
        nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"adm_students:{page + 1}"))

    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="adm_students_menu")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def build_student_admin_keyboard(student_id: int) -> InlineKeyboardMarkup:
    """Клавіатура управління учнем"""
    keyboard = [
        [InlineKeyboardButton(text="✉️ Написати повідомлення", callback_data=f"adm_st_msg:{student_id}")],
        [InlineKeyboardButton(text="👨‍🏫 Репетитори учня", callback_data=f"adm_st_tutors:{student_id}")],
        [InlineKeyboardButton(text="📚 Історія уроків", callback_data=f"adm_st_lessons:{student_id}")],
        [InlineKeyboardButton(text="🗑️ Видалити учня", callback_data=f"adm_del_student:{student_id}")],
        [InlineKeyboardButton(text="🔙 До списку", callback_data="adm_students:0")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ===== ОБРОБНИКИ =====

@student_admin_router.callback_query(F.data == "adm_students_menu")
async def students_admin_menu(callback: types.CallbackQuery):
    """Меню адміністрування учнів"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    await callback.message.answer(
        "👨‍🎓 <b>Адміністрування учнів</b>\n\n"
        "Оберіть дію:",
        parse_mode="HTML",
        reply_markup=build_students_admin_main_keyboard()
    )


@student_admin_router.callback_query(F.data.startswith("adm_students:"))
async def admin_students_list(callback: types.CallbackQuery):
    """Список всіх учнів"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    page = int(callback.data.split(":")[1])
    students = get_all_students()

    if not students:
        await callback.message.answer(
            "📋 Список учнів порожній",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_students_menu")]
            ])
        )
        return

    total = len(students)
    active = sum(1 for s in students if s.get('tutors_count', 0) > 0)
    total_lessons = sum(s.get('lessons_count', 0) or 0 for s in students)

    text = (
        f"👨‍🎓 <b>Учні</b>\n\n"
        f"📊 Всього: {total} | 🟢 Активних: {active}\n"
        f"📚 Загалом уроків: {total_lessons}\n\n"
        f"<i>🟢 - є репетитори | ⚪ - без репетиторів</i>\n"
        f"<i>Натисніть для управління:</i>"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_students_list_keyboard(students, page)
    )


@student_admin_router.callback_query(F.data == "adm_students_stats")
async def admin_students_statistics(callback: types.CallbackQuery):
    """Статистика учнів"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor(dictionary=True, buffered=True)

            # Загальна кількість
            cursor.execute("SELECT COUNT(*) as cnt FROM students")
            total_students = cursor.fetchone()['cnt']

            # Активні (є репетитори)
            cursor.execute("""
                SELECT COUNT(DISTINCT student_id) as cnt 
                FROM applications WHERE status = 'accepted'
            """)
            active_students = cursor.fetchone()['cnt']

            # За класами
            cursor.execute("""
                SELECT grade, COUNT(*) as cnt FROM students 
                GROUP BY grade ORDER BY cnt DESC LIMIT 5
            """)
            by_grade = cursor.fetchall()

            # Нові за тиждень
            cursor.execute("""
                SELECT COUNT(*) as cnt FROM students 
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            """)
            new_week = cursor.fetchone()['cnt']

            # Нові за місяць
            cursor.execute("""
                SELECT COUNT(*) as cnt FROM students 
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
            """)
            new_month = cursor.fetchone()['cnt']

            # Уроки
            cursor.execute("""
                SELECT 
                    COUNT(CASE WHEN l.status = 'completed' THEN 1 END) as completed,
                    COUNT(CASE WHEN l.status = 'scheduled' THEN 1 END) as scheduled,
                    COALESCE(SUM(CASE WHEN l.status = 'completed' THEN t.price ELSE 0 END), 0) as total_sum
                FROM lessons l
                LEFT JOIN tutors t ON l.tutor_id = t.user_id
            """)
            lessons_stats = cursor.fetchone()

            # Середня кількість уроків на учня
            cursor.execute("""
                SELECT AVG(lesson_count) as avg_lessons FROM (
                    SELECT student_id, COUNT(*) as lesson_count 
                    FROM lessons WHERE status = 'completed'
                    GROUP BY student_id
                ) as subq
            """)
            avg_lessons = cursor.fetchone()
            avg_lessons_count = float(avg_lessons['avg_lessons']) if avg_lessons and avg_lessons['avg_lessons'] else 0

        # Формуємо статистику за класами
        grades_text = ""
        for g in by_grade:
            grade = g['grade'] or "Не вказано"
            grades_text += f"  • {grade}: {g['cnt']}\n"

        text = (
            f"📊 <b>Статистика учнів</b>\n\n"
            f"👨‍🎓 <b>Учні:</b>\n"
            f"├ Всього: {total_students}\n"
            f"├ Активних: {active_students}\n"
            f"├ Нових за тиждень: {new_week}\n"
            f"└ Нових за місяць: {new_month}\n\n"
            f"🎒 <b>За класами (топ-5):</b>\n{grades_text}\n"
            f"📚 <b>Уроки:</b>\n"
            f"├ Завершено: {lessons_stats['completed'] or 0}\n"
            f"├ Заплановано: {lessons_stats['scheduled'] or 0}\n"
            f"├ Загальна сума: {float(lessons_stats['total_sum'] or 0):.0f} грн\n"
            f"└ Середньо на учня: {avg_lessons_count:.1f}"
        )
    except Exception as e:
        logger.error(f"Помилка статистики: {e}")
        text = "❌ Помилка отримання статистики"

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_students_menu")]
        ])
    )


@student_admin_router.callback_query(F.data.startswith("adm_student:"))
async def admin_student_details(callback: types.CallbackQuery):
    """Детальна інформація про учня"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    student_id = int(callback.data.split(":")[1])
    logger.info(f"Запит деталей учня: callback_data={callback.data}, student_id={student_id}")

    student = get_student_full_info(student_id)

    if not student:
        await callback.message.answer(
            f"❌ Учня не знайдено\n\n<code>ID: {student_id}</code>",
            parse_mode="HTML"
        )
        return

    # Форматуємо предмети
    subjects = student.get('subjects', [])
    if isinstance(subjects, str):
        try:
            import json
            subjects = json.loads(subjects)
        except:
            subjects = [subjects] if subjects else []
    subjects_text = ", ".join(subjects) if subjects else "Не вказано"

    # Дата реєстрації
    created = student.get('created_at')
    created_text = created.strftime('%d.%m.%Y') if created else "Невідомо"

    text = (
        f"👨‍🎓 <b>{student['name']}</b>\n\n"
        f"🆔 ID: <code>{student_id}</code>\n"
        f"📱 Telegram: @{student.get('telegram_username', 'Немає')}\n"
        f"🎒 Клас: {student.get('grade', 'Не вказано')}\n"
        f"📚 Предмети: {subjects_text}\n"
        f"📅 Зареєстровано: {created_text}\n\n"
        f"👨‍🏫 <b>Репетиторів:</b> {student['tutors_count']}\n\n"
        f"📊 <b>Уроки:</b>\n"
        f"├ Завершено: {student['completed_lessons']}\n"
        f"├ Заплановано: {student['scheduled_lessons']}\n"
        f"└ Скасовано: {student['cancelled_lessons']}\n\n"
        f"💰 Витрачено: {student['total_spent']:.0f} грн"
    )

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=build_student_admin_keyboard(student_id)
    )


@student_admin_router.callback_query(F.data.startswith("adm_st_msg:"))
async def admin_student_start_message(callback: types.CallbackQuery, state: FSMContext):
    """Почати написання повідомлення учню"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    student_id = int(callback.data.split(":")[1])

    await state.set_state(StudentAdminStates.sending_message)
    await state.update_data(student_id=student_id)

    await callback.message.answer(
        "✉️ <b>Введіть текст повідомлення:</b>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data=f"adm_student:{student_id}")]
        ])
    )


@student_admin_router.message(StudentAdminStates.sending_message)
async def admin_student_send_message(message: types.Message, state: FSMContext):
    """Надіслати повідомлення учню"""
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    data = await state.get_data()
    student_id = data.get('student_id')

    if not student_id:
        await state.clear()
        return

    try:
        await message.bot.send_message(
            student_id,
            f"📩 <b>Повідомлення від адміністрації</b>\n\n{message.text}",
            parse_mode="HTML"
        )
        await message.answer(
            "✅ Повідомлення надіслано!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До учня", callback_data=f"adm_student:{student_id}")]
            ])
        )
    except Exception as e:
        logger.error(f"Помилка: {e}")
        await message.answer("❌ Помилка надсилання (можливо бот заблокований)")

    await state.clear()


@student_admin_router.callback_query(F.data.startswith("adm_st_tutors:"))
async def admin_student_tutors(callback: types.CallbackQuery):
    """Перегляд репетиторів учня"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    student_id = int(callback.data.split(":")[1])

    tutors = get_student_tutors(student_id)

    if not tutors:
        await callback.message.answer(
            "👨‍🏫 У цього учня немає репетиторів",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_student:{student_id}")]
            ])
        )
        return

    text = f"👨‍🏫 <b>Репетитори учня</b>\n\nВсього: {len(tutors)}\n\n"

    for t in tutors:
        username = f"@{t['telegram_username']}" if t.get('telegram_username') else "Немає"

        # Предмети
        subjects = t.get('subjects', [])
        if isinstance(subjects, str):
            try:
                import json
                subjects = json.loads(subjects)
            except:
                subjects = [subjects] if subjects else []
        subjects_text = ", ".join(subjects[:3]) if subjects else "Н/Д"
        if len(subjects) > 3:
            subjects_text += "..."

        text += (
            f"👤 <b>{t['name']}</b>\n"
            f"   📱 {username}\n"
            f"   📚 {subjects_text}\n"
            f"   💰 {t.get('price', 0)} грн | 📖 Уроків: {t['lessons_count']}\n\n"
        )

    keyboard = []
    for t in tutors[:5]:
        keyboard.append([InlineKeyboardButton(
            text=f"👤 {t['name'][:20]}",
            callback_data=f"adm_tutor:{t['user_id']}"
        )])
    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_student:{student_id}")])

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard)
    )


@student_admin_router.callback_query(F.data.startswith("adm_st_lessons:"))
async def admin_student_lessons(callback: types.CallbackQuery):
    """Перегляд уроків учня"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    student_id = int(callback.data.split(":")[1])

    lessons = get_student_lessons(student_id, 15)

    if not lessons:
        await callback.message.answer(
            "📚 У цього учня немає уроків",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_student:{student_id}")]
            ])
        )
        return

    text = f"📚 <b>Історія уроків</b>\n\n"

    status_icons = {
        'completed': '✅',
        'scheduled': '📅',
        'cancelled': '❌',
        'pending_confirmation': '⏳'
    }

    for lesson in lessons:
        status = status_icons.get(lesson['status'], '❓')
        date = lesson['scheduled_time'].strftime('%d.%m %H:%M') if lesson.get('scheduled_time') else "Н/Д"
        tutor_name = lesson.get('tutor_name', 'Невідомий')[:15]
        price = lesson.get('price', 0) or 0

        text += f"{status} {date} | {tutor_name} | {price}грн\n"

    await callback.message.answer(
        text, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"adm_student:{student_id}")]
        ])
    )


# ===== ВИДАЛЕННЯ УЧНЯ =====

@student_admin_router.callback_query(F.data.startswith("adm_del_student:"))
async def admin_delete_student_confirm(callback: types.CallbackQuery):
    """Підтвердження видалення учня"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    student_id = int(callback.data.split(":")[1])
    student = get_student_full_info(student_id)

    if not student:
        await callback.message.answer("❌ Учня не знайдено")
        return

    text = (
        f"🗑️ <b>Видалення учня</b>\n\n"
        f"👤 {student['name']}\n"
        f"🆔 ID: {student_id}\n"
        f"👨‍🏫 Репетиторів: {student['tutors_count']}\n"
        f"📚 Уроків: {student['completed_lessons']}\n\n"
        f"⚠️ <b>УВАГА!</b> Буде видалено:\n"
        f"• Профіль учня\n"
        f"• Всі заявки та уроки\n\n"
        f"Ви впевнені?"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Так, видалити", callback_data=f"adm_confirm_del_st:{student_id}"),
            InlineKeyboardButton(text="❌ Скасувати", callback_data=f"adm_student:{student_id}")
        ]
    ])

    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@student_admin_router.callback_query(F.data.startswith("adm_confirm_del_st:"))
async def admin_delete_student_execute(callback: types.CallbackQuery):
    """Виконання видалення учня"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()
    student_id = int(callback.data.split(":")[1])
    student = get_student_full_info(student_id)
    student_name = student['name'] if student else "Невідомий"

    try:
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()

            # Видаляємо уроки
            cursor.execute("DELETE FROM lessons WHERE student_id = %s", (student_id,))

            # Видаляємо заявки
            cursor.execute("DELETE FROM applications WHERE student_id = %s", (student_id,))

            # Видаляємо учня
            cursor.execute("DELETE FROM students WHERE user_id = %s", (student_id,))

            conn.commit()

        # Сповіщаємо учня
        try:
            await callback.bot.send_message(
                student_id,
                "🗑️ <b>Ваш акаунт учня видалено адміністратором.</b>\n\n"
                "Якщо ви вважаєте це помилкою, зверніться в підтримку.",
                parse_mode="HTML"
            )
        except:
            pass

        await callback.message.answer(
            f"✅ Учня <b>{student_name}</b> видалено",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 До списку", callback_data="adm_students:0")]
            ])
        )

        logger.info(f"Адмін {callback.from_user.id} видалив учня {student_id}")

    except Exception as e:
        logger.error(f"Помилка видалення учня: {e}")
        await callback.message.answer("❌ Помилка видалення")


# ===== ПОШУК УЧНЯ =====

@student_admin_router.callback_query(F.data == "adm_search_student")
async def admin_search_student_start(callback: types.CallbackQuery):
    """Початок пошуку учня"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Немає доступу", show_alert=True)
        return

    await callback.answer()

    await callback.message.answer(
        "🔍 <b>Пошук учня</b>\n\n"
        "Надішліть ID або @username учня:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="adm_students_menu")]
        ])
    )


# ===== ПІДТВЕРДЖЕННЯ/ВІДХИЛЕННЯ РЕЄСТРАЦІЇ УЧНЯ =====

@student_admin_router.callback_query(F.data.startswith("admin_approve_student:"))
async def admin_approve_student(callback: types.CallbackQuery):
    """Підтвердити реєстрацію учня"""
    await callback.answer()

    try:
        user_id = int(callback.data.split(":")[1])

        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE students SET approved = 1 WHERE user_id = %s
            """, (user_id,))
            conn.commit()

        # Оновлюємо повідомлення в адмін-чаті
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.message.edit_text(
                callback.message.text + "\n\n✅ <b>ПІДТВЕРДЖЕНО</b>",
                parse_mode="HTML"
            )
        except:
            pass

        # Сповіщаємо учня
        try:
            await callback.bot.send_message(
                user_id,
                "🎉 <b>Вашу заявку підтверджено!</b>\n\n"
                "Тепер ви можете користуватись всіма функціями бота.\n"
                "Натисніть /start щоб почати.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити учня {user_id}: {e}")

        logger.info(f"Адмін підтвердив учня {user_id}")

    except Exception as e:
        logger.error(f"Помилка підтвердження учня: {e}")
        await callback.message.answer("❌ Помилка підтвердження")


@student_admin_router.callback_query(F.data.startswith("admin_reject_student:"))
async def admin_reject_student(callback: types.CallbackQuery):
    """Відхилити реєстрацію учня"""
    await callback.answer()

    try:
        user_id = int(callback.data.split(":")[1])

        # Видаляємо запис учня
        with database.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM students WHERE user_id = %s AND approved = 0
            """, (user_id,))
            conn.commit()

        # Оновлюємо повідомлення в адмін-чаті
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.message.edit_text(
                callback.message.text + "\n\n❌ <b>ВІДХИЛЕНО</b>",
                parse_mode="HTML"
            )
        except:
            pass

        # Сповіщаємо учня
        try:
            await callback.bot.send_message(
                user_id,
                "😔 <b>На жаль, вашу заявку відхилено.</b>\n\n"
                "Якщо ви вважаєте це помилкою, зверніться в підтримку.",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не вдалося сповістити учня {user_id}: {e}")

        logger.info(f"Адмін відхилив учня {user_id}")

    except Exception as e:
        logger.error(f"Помилка відхилення учня: {e}")
        await callback.message.answer("❌ Помилка відхилення")


def register_student_admin_router(dp):
    """Реєстрація роутера адмін-панелі учнів"""
    dp.include_router(student_admin_router)
    logger.info("✅ Student admin router registered")