from aiogram.fsm.state import StatesGroup, State

class StudentForm(StatesGroup):
    name = State()
    telegram_username = State()
    age = State()
    grade = State()  # Додано стан для класу
    subjects = State()
    services = State()
    level = State()
    goals = State()
    confirm = State()
    edit_choice = State()