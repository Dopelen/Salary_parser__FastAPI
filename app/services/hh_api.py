import logging
from typing import List

import httpx

from app.config import settings
from app.exceptions import VacancySourceError
from app.models.vacancy import Vacancy

logger = logging.getLogger(__name__)


def _parse_item(item: dict) -> Vacancy:
    salary = item.get("salary") or {}
    return Vacancy(
        id=str(item.get("id")),
        name=item.get("name"),
        employer=(item.get("employer") or {}).get("name"),
        salary_from=salary.get("from"),
        salary_to=salary.get("to"),
        salary_currency=salary.get("currency"),
    )


async def fetch_vacancies(query: str, per_page: int, pages: int = 1) -> List[Vacancy]:
    """Забирает вакансии с hh.ru.
    Что изменилось:
      * добавлен User-Agent - hh.ru просит представляться, без него запросы
        могут отклоняться;
      * забирается несколько страниц;
      * ошибки сети и коды 4xx/5xx превращаются в VacancySourceError.
    """
    headers = {"User-Agent": settings.hh_user_agent}
    collected: List[Vacancy] = []

    async with httpx.AsyncClient(timeout=settings.hh_timeout_seconds, headers=headers) as client:
        for page in range(pages):
            params = {
                "text": query,
                "search_field": "name",
                "per_page": per_page,
                "page": page,
            }
            try:
                response = await client.get(settings.hh_api_url, params=params)
                response.raise_for_status()
                data = response.json()
            except httpx.HTTPStatusError as error:
                raise VacancySourceError(
                    f"hh.ru ответил {error.response.status_code}"
                ) from error
            except httpx.HTTPError as error:
                raise VacancySourceError(f"hh.ru недоступен: {error}") from error

            items = data.get("items", [])
            collected.extend(_parse_item(item) for item in items)

            # Страниц может оказаться меньше запрошенного - тогда ходить дальше незачем.
            if len(items) < per_page or page + 1 >= data.get("pages", 1):
                break

    logger.info("Получено вакансий: %s (запрос %r)", len(collected), query)
    return collected
