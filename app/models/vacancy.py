from typing import Optional

from pydantic import BaseModel, ConfigDict, model_validator


class Vacancy(BaseModel):
    """Вакансия: и то, что приходит из hh.ru, и то, что лежит в базе."""

    # from_attributes позволяет собирать модель прямо из строки результата.
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    employer: Optional[str] = None
    salary_from: Optional[int] = None
    salary_to: Optional[int] = None
    salary_currency: Optional[str] = None
    average_salary: Optional[int] = None

    @model_validator(mode="after")
    def calculate_average_salary(self) -> "Vacancy":
        """Средняя зарплата: середина вилки, либо единственная известная граница.
        Считаем только для рублёвых вакансий
        hh.ru обозначает рубли как RUR, а не RUB.
        """
        if self.salary_currency != "RUR":
            return self

        if self.salary_from and self.salary_to:
            self.average_salary = (self.salary_from + self.salary_to) // 2
        elif self.salary_from or self.salary_to:
            self.average_salary = self.salary_from or self.salary_to

        return self


class AddVacanciesResponse(BaseModel):
    """Ответ на сбор вакансий."""

    fetched: int
    added: int


class SalaryAggregates(BaseModel):
    currency: str
    vacancy_count: int
    avg_salary: Optional[int]
    min_salary: Optional[int]
    max_salary: Optional[int]
