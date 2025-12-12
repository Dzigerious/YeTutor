from aiogram.fsm.state import StatesGroup, State

class TutorForm(StatesGroup):
    name = State()
    telegram_username = State()
    phone = State()
    subjects = State()
    services = State()
    age = State()
    bio = State()
    education = State()
    experience = State()
    photo = State()
    gender = State()
    price = State()
    confirm = State()
    edit_choice = State()
