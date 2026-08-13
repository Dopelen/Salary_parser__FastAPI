import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.database.database import init_models
from app.exceptions import VacancySourceError
from app.routers import vacancies_router
from app.scheduler.scheduler_file import create_scheduler

# Без этой строки logger.info из наших модулей не виден: uvicorn настраивает
# только свои логгеры, а у корневого нет обработчика.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Старт и остановка приложения."""
    await init_models()
    if settings.scheduler_enabled:
        app.state.scheduler = create_scheduler()
        app.state.scheduler.start()
        logger = logging.getLogger(__name__)
        logger.info("Планировщик запущен, интервал %s ч", settings.scheduler_interval_hours)
    yield
    if getattr(app.state, "scheduler", None) is not None:
        app.state.scheduler.shutdown()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(vacancies_router.router, prefix="/vacancies")


@app.exception_handler(VacancySourceError)
async def vacancy_source_error_handler(request: Request, exc: VacancySourceError) -> JSONResponse:
    """Недоступный hh.ru - не сбой нашей программы."""
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.get("/health", summary="Проверка живости")
async def health():
    return {"status": "ok"}
