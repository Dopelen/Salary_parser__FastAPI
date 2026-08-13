"""Доступ к данным. Решений здесь нет - только выборка и запись."""

from typing import List

from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.tables import vacancies_table
from app.models.vacancy import Vacancy


async def insert_vacancies(session: AsyncSession, vacancies: List[Vacancy]) -> int:
    """Записывает новые вакансии и возвращает их число."""
    if not vacancies:
        return 0

    incoming = {vac.id: vac for vac in vacancies}

    existing = await session.execute(
        select(vacancies_table.c.id).where(vacancies_table.c.id.in_(incoming))
    )
    known = set(existing.scalars().all())

    fresh = [vac for vac_id, vac in incoming.items() if vac_id not in known]
    if not fresh:
        return 0

    await session.execute(insert(vacancies_table), [vac.model_dump() for vac in fresh])
    await session.commit()
    return len(fresh)


async def list_vacancies(session: AsyncSession, limit: int, offset: int) -> List[Vacancy]:
    result = await session.execute(
        select(vacancies_table).order_by(vacancies_table.c.id).limit(limit).offset(offset)
    )
    return [Vacancy.model_validate(row._mapping) for row in result]


async def get_salary_aggregates(session: AsyncSession, currency: str) -> dict:
    """Агрегаты по зарплатам."""
    result = await session.execute(
        select(
            func.count(vacancies_table.c.id).label("vacancy_count"),
            func.avg(vacancies_table.c.average_salary).label("avg_salary"),
            func.min(vacancies_table.c.average_salary).label("min_salary"),
            func.max(vacancies_table.c.average_salary).label("max_salary"),
        ).where(vacancies_table.c.salary_currency == currency)
    )
    row = result.one()
    return {
        "vacancy_count": row.vacancy_count,
        # AVG в MySQL возвращает Decimal; округляем до рубля, чтобы в ответе
        # не оказалось 143857.142857142857.
        "avg_salary": int(row.avg_salary) if row.avg_salary is not None else None,
        "min_salary": row.min_salary,
        "max_salary": row.max_salary,
    }
