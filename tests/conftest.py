"""Обвязка тестов.

MySQL не нужен: база подменяется на SQLite в памяти. Приложение собирается
из роутера напрямую, без lifespan - значит планировщик не стартует и в hh.ru
никто не ходит.
"""

import os

# Настройки читаются при импорте app.config, а .env в репозитории нет.
# Значения проставляются до любого импорта из app, иначе Settings() возьмёт
# умолчания, рассчитанные на живую базу.
os.environ.setdefault("DB_NAME", "test")
os.environ.setdefault("SCHEDULER_ENABLED", "false")

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database.database import get_session, metadata
from app.database import tables
from app.exceptions import VacancySourceError
from app.main import vacancy_source_error_handler
from app.routers.vacancies_router import router


@pytest.fixture
async def session_factory():
    # StaticPool нужен, чтобы все соединения смотрели в одну базу:
    # у SQLite ":memory:" своя база на каждое соединение.
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)

    yield async_sessionmaker(engine, expire_on_commit=False)

    await engine.dispose()


@pytest.fixture
async def client(session_factory):
    application = FastAPI()
    application.include_router(router, prefix="/vacancies")
    application.add_exception_handler(VacancySourceError, vacancy_source_error_handler)

    async def override_get_session():
        async with session_factory() as session:
            yield session

    application.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
