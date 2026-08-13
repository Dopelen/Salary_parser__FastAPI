"""Сценарий сбора вакансий.
Появился, чтобы у планировщика и у HTTP-эндпоинта был общий вход."""

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.db_operations import insert_vacancies
from app.services.hh_api import fetch_vacancies

logger = logging.getLogger(__name__)


async def collect_vacancies(
    session: AsyncSession,
    query: str,
    per_page: int,
    pages: int = 1,
) -> tuple[int, int]:
    """Забирает вакансии и сохраняет новые.
    Возвращает пару «сколько получено, сколько добавлено».
    """
    vacancies = await fetch_vacancies(query, per_page, pages)
    added = await insert_vacancies(session, vacancies)
    logger.info("Получено %s вакансий, добавлено новых: %s", len(vacancies), added)
    return len(vacancies), added
