# common/handlers.py
from aiogram import types, F
from aiogram.fsm.context import FSMContext
from typing import List, Callable, Awaitable, Dict, Any


# --- Фабрика для обробників вибору предметів/послуг (toggle) ---

def create_toggle_handler(
        item_list: List[str],
        state_key: str,
        kb_builder: Callable
) -> Callable[[types.CallbackQuery, FSMContext], Awaitable[None]]:
    """Створює хендлер для перемикання елементів у списку (предмети/послуги)."""

    async def toggle_handler(callback: types.CallbackQuery, state: FSMContext):
        try:
            _, idx = callback.data.split(":", 1)
            idx = int(idx) - 1
            item = item_list[idx]
        except Exception:
            await callback.answer("Невірна кнопка.", show_alert=True)
            return

        data = await state.get_data()
        selected = list(data.get(state_key, []))
        if item in selected:
            selected.remove(item)
        else:
            selected.append(item)

        await state.update_data({state_key: selected})
        editing_field = data.get("editing_field")
        kb = kb_builder(selected, editing=bool(editing_field))
        try:
            await callback.message.edit_reply_markup(reply_markup=kb)
        except Exception:
            pass
        await callback.answer(f"Вибрано: {', '.join(selected) if selected else 'нічого'}")

    return toggle_handler


# --- Фабрика для обробників завершення вибору предметів/послуг ---

def create_done_handler(
        state_key: str,
        item_name_plural: str,
        show_form_func: Callable,
        next_step_func: Callable[[types.CallbackQuery, FSMContext], Awaitable[None]]
) -> Callable[[types.CallbackQuery, FSMContext], Awaitable[None]]:
    """Створює хендлер для кнопки 'Готово' при виборі предметів/послуг."""

    async def done_handler(callback: types.CallbackQuery, state: FSMContext):
        data = await state.get_data()
        items = data.get(state_key, [])
        if not items:
            await callback.answer(f"❌ Оберіть хоча б один {item_name_plural}!", show_alert=True)
            return
        await state.update_data({state_key: items})

        editing_field = data.get("editing_field")
        if editing_field == state_key:
            await state.update_data(editing_field=None)
            try:
                await callback.message.delete()
            except Exception:
                pass
            await show_form_func(state, callback.message)
            await callback.answer(f"✅ {item_name_plural.capitalize()} успішно оновлено!")
            return

        try:
            await callback.message.edit_text(f"Вибрані {item_name_plural}: {', '.join(items)} ✅")
        except Exception:
            await callback.message.answer(f"Вибрані {item_name_plural}: {', '.join(items)} ✅")

        await next_step_func(callback, state)
        await callback.answer()

    return done_handler


def create_edit_done_handler(
        state_key: str,
        item_name_plural: str,
        show_form_func: Callable
) -> Callable[[types.CallbackQuery, FSMContext], Awaitable[None]]:
    """Створює хендлер для кнопки 'Готово' в режимі редагування."""

    async def edit_done_handler(callback: types.CallbackQuery, state: FSMContext):
        data = await state.get_data()
        items = data.get(state_key, [])
        if not items:
            await callback.answer(f"❌ Оберіть хоча б один {item_name_plural}!", show_alert=True)
            return

        await state.update_data({state_key: items, "editing_field": None})
        try:
            await callback.message.delete()
        except Exception:
            pass
        await show_form_func(state, callback.message)
        await callback.answer(f"✅ {item_name_plural.capitalize()} успішно оновлено!")

    return edit_done_handler


# --- Фабрика для обробників редагування анкети ---

def create_back_to_form_handler(
        show_form_func: Callable
) -> Callable[[types.CallbackQuery, FSMContext], Awaitable[None]]:
    """Створює хендлер для повернення до фінальної анкети."""

    async def back_to_form(callback: types.CallbackQuery, state: FSMContext):
        try:
            await callback.message.delete()
        except Exception:
            pass
        await show_form_func(state, callback.message)
        await callback.answer()

    return back_to_form


def create_edit_field_handler(
        prompts: Dict[str, str],
        form_states: Any,
        special_handlers: Dict[str, Callable]
) -> Callable[[types.CallbackQuery, FSMContext], Awaitable[None]]:
    """Створює хендлер для вибору поля для редагування."""

    async def edit_field(callback: types.CallbackQuery, state: FSMContext):
        field = callback.data.split("_", 1)[1]
        await state.update_data(editing_field=field)

        if field in special_handlers:
            await special_handlers[field](callback, state)
        else:
            await callback.message.answer(prompts[field])
            await state.set_state(getattr(form_states, field))

        await callback.answer()

    return edit_field