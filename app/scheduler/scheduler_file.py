"""Периодический сбор вакансий."""

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.database.database import AsyncSessionLocal
from app.exceptions import VacancySourceError
from app.services.vacancies import collect_vacancies

logger = logging.getLogger(__name__)


async def scheduled_collect() -> None:
    """Задача планировщика.

    Зовёт сервисную функцию, а не HTTP-обработчик.

    Ошибку источника гасим здесь: планировщик должен пережить недоступность
    hh.ru и попробовать снова через час, а не падать.
    """
    try:
        async with AsyncSessionLocal() as session:
            await collect_vacancies(
                session,
                settings.default_query,
                settings.default_per_page,
                settings.default_pages,
            )
    except VacancySourceError as error:
        logger.warning("Плановый сбор пропущен: %s", error)
    except Exception:
        logger.exception("Плановый сбор завершился ошибкой")


def create_scheduler() -> AsyncIOScheduler:
    """Собирает планировщик.

    Функция, а не готовый объект на уровне модуля
    """
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        scheduled_collect,
        "interval",
        hours=settings.scheduler_interval_hours,
        # Если проход затянулся дольше интервала, второй экземпляр не стартует.
        max_instances=1,
    )
    return scheduler
