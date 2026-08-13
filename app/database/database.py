from collections.abc import AsyncGenerator

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

engine: AsyncEngine = create_async_engine(settings.database_url, echo=settings.sql_echo)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

metadata = MetaData()


async def init_models() -> None:
    """Создаёт таблицы, если их ещё нет.

    Для проекта такого размера достаточно, но это не миграции: create_all
    создаёт только отсутствующие таблицы и не видит изменений в существующих.
    """
    # Импорт внутри функции: tables.py импортирует отсюда metadata, и на уровне
    # модуля вышел бы циклический импорт. Без этой строки create_all зависел бы
    # от того, успел ли кто-то раньше импортировать описание таблицы.
    from app.database import tables

    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Зависимость FastAPI: одна сессия на запрос."""
    async with AsyncSessionLocal() as session:
        yield session
