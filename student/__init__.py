import logging
from aiogram import Dispatcher

from .handlers import student_router
from .admin import student_admin_router
from .my_applications import register_student_applications_router
from .search_tutors import register_search_tutors_router
from .price_filter import register_price_filter_router
from .my_tutors import register_student_tutors_router  # <-- ДОДАНО

logger = logging.getLogger(__name__)


def register_student_router(dp: Dispatcher):
    try:
        # Основний роутер з обробкою анкет
        dp.include_router(student_router)
        logger.info("✅ Student handlers router registered")

        # Адміністративний роутер
        dp.include_router(student_admin_router)
        logger.info("✅ Student admin router registered")

        # Роутер заявок учня
        register_student_applications_router(dp)
        logger.info("✅ Student applications router registered")

        # Роутер пошуку репетиторів
        register_search_tutors_router(dp)
        logger.info("✅ Student search tutors router registered")

        # Роутер фільтра цін
        register_price_filter_router(dp)
        logger.info("✅ Student price filter router registered")

        # Роутер "Мої репетитори"  # <-- ДОДАНО
        register_student_tutors_router(dp)
        logger.info("✅ Student my tutors router registered")

        logger.info("🎓 All student routers successfully registered")

    except Exception as e:
        logger.error(f"❌ Error registering student routers: {e}")
        raise