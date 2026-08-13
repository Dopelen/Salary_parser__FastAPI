from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Vacancies API"

    db_host: str = "localhost"
    db_port: int = 3306
    db_name: str = "vacancies"
    db_user: str = "user"
    db_password: str = "password"

    sql_echo: bool = False

    # Источник вакансий.
    hh_api_url: str = "https://api.hh.ru/vacancies"
    # hh.ru просит представляться: без User-Agent запросы могут отклоняться.
    hh_user_agent: str = "Salary-parser/1.0 (github.com/Dopelen/Salary_parser__FastAPI)"
    hh_timeout_seconds: float = 10.0

    # Сбор по расписанию.
    scheduler_enabled: bool = True
    scheduler_interval_hours: int = 1
    default_query: str = "Python разработчик"
    default_per_page: int = 100
    # Сколько страниц забирать за проход.
    default_pages: int = 1

    @property
    def database_url(self) -> str:
        """Строка подключения собирается из частей.
        quote_plus нужен для пароля со спецсимволами: "p@ss/word" без
        экранирования разорвёт строку по "@" и "/".
        """
        user = quote_plus(self.db_user)
        password = quote_plus(self.db_password)
        return f"mysql+aiomysql://{user}:{password}@{self.db_host}:{self.db_port}/{self.db_name}"


settings = Settings()
