import sqlalchemy

from app.database.database import metadata

vacancies_table = sqlalchemy.Table(
    "vacancies",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.String(255), primary_key=True),
    sqlalchemy.Column("name", sqlalchemy.String(255), nullable=False),
    sqlalchemy.Column("employer", sqlalchemy.String(255)),
    sqlalchemy.Column("salary_from", sqlalchemy.Integer),
    sqlalchemy.Column("salary_to", sqlalchemy.Integer),
    sqlalchemy.Column("salary_currency", sqlalchemy.String(10)),
    sqlalchemy.Column("average_salary", sqlalchemy.Integer),
    # Ограничения в самой базе, а не только в Pydantic. Схема защищает вход
    # по HTTP, но не защищает от скрипта или ручного UPDATE.
    sqlalchemy.CheckConstraint("salary_from IS NULL OR salary_from >= 0", name="ck_salary_from_nonnegative"),
    sqlalchemy.CheckConstraint("salary_to IS NULL OR salary_to >= 0", name="ck_salary_to_nonnegative"),
    sqlalchemy.CheckConstraint("average_salary IS NULL OR average_salary >= 0", name="ck_average_nonnegative"),
    # Агрегаты фильтруются по валюте, выборка вакансий сортируется по зарплате.
    sqlalchemy.Index("ix_vacancies_currency", "salary_currency"),
    sqlalchemy.Index("ix_vacancies_average_salary", "average_salary"),
)
