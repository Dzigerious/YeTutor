# tutor/__init__.py - ВИПРАВЛЕНА ВЕРСІЯ
import logging
from .handlers import tutor_router
from .rating_view import register_tutor_rating_router

logger = logging.getLogger(__name__)


def register_tutor_router(dp):
    from . import admin
    from .applications import register_tutor_applications_router
    from .my_students import register_tutor_students_router
    from .lessons import register_lessons_router, init_lesson_manager
    import database

    dp.include_router(tutor_router)
    register_tutor_applications_router(dp)
    register_tutor_students_router(dp)
    register_lessons_router(dp)
    register_tutor_rating_router(dp)

    # Ініціалізуємо менеджер уроків
    if database.db_manager:
        init_lesson_manager(database.db_manager)
        logger.info("✅ LessonManager ініціалізовано в tutor router")

    # ПРИМІТКА: lesson_checker налаштовується в main.py
    # Не потрібно робити це тут, бо там є доступ до bot та rating_manager

    logger.info("🎓 Tutor routers registered successfully")