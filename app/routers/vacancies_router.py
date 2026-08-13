from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database.database import get_session
from app.database.db_operations import get_salary_aggregates, list_vacancies
from app.models.vacancy import AddVacanciesResponse, SalaryAggregates, Vacancy
from app.services.vacancies import collect_vacancies

router = APIRouter()


@router.post(
    "/db/add-vacancies",
    response_model=AddVacanciesResponse,
    summary="Добавить вакансии в базу данных",
    description=(
        "Запрашивает вакансии с hh.ru по указанному поисковому запросу "
        "и сохраняет новые. Уже известные вакансии пропускаются."
    ),
    response_description="Сколько вакансий получено и сколько из них оказались новыми",
)
async def add_vacancies_to_db(
    query: str = Query(settings.default_query, description="Текст поискового запроса"),
    per_page: int = Query(100, ge=1, le=100, description="Вакансий на страницу, от 1 до 100"),
    pages: int = Query(1, ge=1, le=20, description="Сколько страниц забрать"),
    session: AsyncSession = Depends(get_session),
):
    fetched, added = await collect_vacancies(session, query, per_page, pages)
    return AddVacanciesResponse(fetched=fetched, added=added)


@router.get(
    "/db/vacancies",
    response_model=List[Vacancy],
    summary="Получить вакансии из базы данных",
    description="Возвращает сохранённые вакансии постранично.",
)
async def get_vacancies_from_db(
    limit: int = Query(100, ge=1, le=500, description="Сколько записей вернуть"),
    offset: int = Query(0, ge=0, description="Сколько записей пропустить"),
    session: AsyncSession = Depends(get_session),
):
    return await list_vacancies(session, limit, offset)


@router.get(
    "/db/salary-aggregates",
    response_model=SalaryAggregates,
    summary="Статистика по зарплатам",
    description="Количество вакансий и средняя, минимальная, максимальная зарплата по валюте.",
)
async def salary_aggregates(
    currency: str = Query("RUR", description="Код валюты. hh.ru обозначает рубли как RUR"),
    session: AsyncSession = Depends(get_session),
):
    aggregates = await get_salary_aggregates(session, currency)
    return SalaryAggregates(currency=currency, **aggregates)
