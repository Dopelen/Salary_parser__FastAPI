"""Эндпоинты и запись в базу. MySQL не нужен - работает SQLite в памяти."""

import httpx
import pytest

from app.database.db_operations import get_salary_aggregates, insert_vacancies, list_vacancies
from app.models.vacancy import Vacancy
from app.services import hh_api


def vacancy(vacancy_id: str, salary_from=None, salary_to=None, currency="RUR") -> Vacancy:
    return Vacancy(
        id=vacancy_id,
        name=f"Разработчик {vacancy_id}",
        employer="ACME",
        salary_from=salary_from,
        salary_to=salary_to,
        salary_currency=currency,
    )


@pytest.fixture
def patched_hh(monkeypatch):
    """Подменяет сеть у httpx внутри сервиса."""

    def install(handler):
        original = httpx.AsyncClient

        def factory(*args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            return original(*args, **kwargs)

        monkeypatch.setattr(hh_api.httpx, "AsyncClient", factory)

    return install


async def test_insert_skips_known_vacancies(session_factory):
    """Повторный сбор не должен плодить дубликаты и должен честно сообщать,
    сколько записей оказалось новыми."""
    async with session_factory() as session:
        added = await insert_vacancies(session, [vacancy("1"), vacancy("2")])
        assert added == 2

        added_again = await insert_vacancies(session, [vacancy("2"), vacancy("3")])
        assert added_again == 1

        rows = await list_vacancies(session, limit=100, offset=0)
        assert {row.id for row in rows} == {"1", "2", "3"}


async def test_insert_of_empty_list_is_noop(session_factory):
    async with session_factory() as session:
        assert await insert_vacancies(session, []) == 0


async def test_aggregates_count_only_requested_currency(session_factory):
    async with session_factory() as session:
        await insert_vacancies(
            session,
            [
                vacancy("1", 100_000, 200_000),           # среднее 150000
                vacancy("2", 50_000, 50_000),             # среднее 50000
                vacancy("3", 1_000, 2_000, currency="USD"),  # не считается
            ],
        )

        aggregates = await get_salary_aggregates(session, "RUR")

    assert aggregates["vacancy_count"] == 2
    assert aggregates["avg_salary"] == 100_000
    assert aggregates["min_salary"] == 50_000
    assert aggregates["max_salary"] == 150_000


async def test_aggregates_on_empty_table(session_factory):
    """Пустая таблица не должна ронять эндпоинт."""
    async with session_factory() as session:
        aggregates = await get_salary_aggregates(session, "RUR")

    assert aggregates["vacancy_count"] == 0
    assert aggregates["avg_salary"] is None


async def test_add_vacancies_endpoint(client, patched_hh):
    item = {
        "id": "555",
        "name": "Python-разработчик",
        "employer": {"name": "ACME"},
        "salary": {"from": 100_000, "to": 200_000, "currency": "RUR"},
    }
    patched_hh(lambda request: httpx.Response(200, json={"items": [item], "pages": 1}))

    response = await client.post("/vacancies/db/add-vacancies", params={"per_page": 1})

    assert response.status_code == 200, response.text
    assert response.json() == {"fetched": 1, "added": 1}

    listing = await client.get("/vacancies/db/vacancies")
    assert listing.status_code == 200
    assert listing.json()[0]["average_salary"] == 150_000


async def test_add_vacancies_reports_zero_added_on_repeat(client, patched_hh):
    item = {
        "id": "556",
        "name": "Python-разработчик",
        "employer": None,
        "salary": None,
    }
    patched_hh(lambda request: httpx.Response(200, json={"items": [item], "pages": 1}))

    first = await client.post("/vacancies/db/add-vacancies", params={"per_page": 1})
    second = await client.post("/vacancies/db/add-vacancies", params={"per_page": 1})

    assert first.json() == {"fetched": 1, "added": 1}
    assert second.json() == {"fetched": 1, "added": 0}


async def test_source_failure_returns_502(client, patched_hh):
    """Недоступный hh.ru - не наш сбой."""
    patched_hh(lambda request: httpx.Response(503, json={"error": "unavailable"}))

    response = await client.post("/vacancies/db/add-vacancies", params={"per_page": 1})

    assert response.status_code == 502, response.text


async def test_vacancies_pagination(client, session_factory):
    async with session_factory() as session:
        await insert_vacancies(session, [vacancy(str(i)) for i in range(1, 6)])

    first = (await client.get("/vacancies/db/vacancies", params={"limit": 2})).json()
    second = (await client.get("/vacancies/db/vacancies", params={"limit": 2, "offset": 2})).json()

    assert len(first) == 2
    assert len(second) == 2
    assert {row["id"] for row in first} & {row["id"] for row in second} == set()


async def test_pagination_has_limits(client):
    assert (await client.get("/vacancies/db/vacancies", params={"limit": 5000})).status_code == 422
    assert (await client.get("/vacancies/db/vacancies", params={"offset": -1})).status_code == 422


async def test_aggregates_endpoint(client, session_factory):
    async with session_factory() as session:
        await insert_vacancies(session, [vacancy("1", 100_000, 200_000)])

    response = await client.get("/vacancies/db/salary-aggregates")

    assert response.status_code == 200
    assert response.json() == {
        "currency": "RUR",
        "vacancy_count": 1,
        "avg_salary": 150_000,
        "min_salary": 150_000,
        "max_salary": 150_000,
    }
