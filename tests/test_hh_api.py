"""Разбор ответа hh.ru и обработка её отказов. Сеть не используется."""

import httpx
import pytest

from app.exceptions import VacancySourceError
from app.services import hh_api


def response_with(items, pages=1):
    return {"items": items, "pages": pages}


ITEM = {
    "id": "123",
    "name": "Python-разработчик",
    "employer": {"name": "ACME"},
    "salary": {"from": 100_000, "to": 200_000, "currency": "RUR"},
}


def fake_transport(handler):
    """Подменяет сеть у httpx: настоящих запросов не будет."""
    return httpx.MockTransport(handler)


@pytest.fixture
def patched_client(monkeypatch):
    def install(handler):
        original = httpx.AsyncClient

        def factory(*args, **kwargs):
            kwargs["transport"] = fake_transport(handler)
            return original(*args, **kwargs)

        monkeypatch.setattr(hh_api.httpx, "AsyncClient", factory)

    return install


async def test_parses_items(patched_client):
    patched_client(lambda request: httpx.Response(200, json=response_with([ITEM])))

    vacancies = await hh_api.fetch_vacancies("python", per_page=1)

    assert len(vacancies) == 1
    vacancy = vacancies[0]
    assert vacancy.id == "123"
    assert vacancy.employer == "ACME"
    assert vacancy.average_salary == 150_000


async def test_handles_missing_salary_and_employer(patched_client):
    """У части вакансий на hh.ru нет ни зарплаты, ни работодателя."""
    bare = {"id": "9", "name": "Стажёр", "employer": None, "salary": None}
    patched_client(lambda request: httpx.Response(200, json=response_with([bare])))

    vacancy = (await hh_api.fetch_vacancies("python", per_page=1))[0]

    assert vacancy.employer is None
    assert vacancy.salary_from is None
    assert vacancy.average_salary is None


async def test_sends_user_agent(patched_client):
    """hh.ru просит представляться; без User-Agent запросы могут отклоняться."""
    seen = {}

    def handler(request):
        seen["user_agent"] = request.headers.get("user-agent")
        return httpx.Response(200, json=response_with([]))

    patched_client(handler)
    await hh_api.fetch_vacancies("python", per_page=1)

    assert "Salary-parser" in seen["user_agent"]


async def test_walks_several_pages(patched_client):
    pages_seen = []

    def handler(request):
        page = int(request.url.params["page"])
        pages_seen.append(page)
        item = {**ITEM, "id": f"id-{page}"}
        return httpx.Response(200, json=response_with([item], pages=3))

    patched_client(handler)
    vacancies = await hh_api.fetch_vacancies("python", per_page=1, pages=3)

    assert pages_seen == [0, 1, 2]
    assert [v.id for v in vacancies] == ["id-0", "id-1", "id-2"]


async def test_stops_early_when_pages_run_out(patched_client):
    """Запросили три страницы, а есть одна - лишних запросов быть не должно."""
    pages_seen = []

    def handler(request):
        pages_seen.append(int(request.url.params["page"]))
        return httpx.Response(200, json=response_with([ITEM], pages=1))

    patched_client(handler)
    await hh_api.fetch_vacancies("python", per_page=1, pages=3)

    assert pages_seen == [0]


async def test_http_error_becomes_domain_error(patched_client):
    patched_client(lambda request: httpx.Response(429, json={"error": "too many"}))

    with pytest.raises(VacancySourceError) as error:
        await hh_api.fetch_vacancies("python", per_page=1)

    assert "429" in str(error.value)


async def test_network_error_becomes_domain_error(patched_client):
    def handler(request):
        raise httpx.ConnectError("нет сети")

    patched_client(handler)

    with pytest.raises(VacancySourceError):
        await hh_api.fetch_vacancies("python", per_page=1)
