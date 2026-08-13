"""Расчёт средней зарплаты. Ничего внешнего не требуется."""

from app.models.vacancy import Vacancy


def make(**kwargs) -> Vacancy:
    base = {"id": "1", "name": "Python-разработчик", "salary_currency": "RUR"}
    return Vacancy(**{**base, **kwargs})


def test_average_is_middle_of_range():
    assert make(salary_from=100_000, salary_to=200_000).average_salary == 150_000


def test_average_uses_lower_bound_when_upper_missing():
    assert make(salary_from=120_000, salary_to=None).average_salary == 120_000


def test_average_uses_upper_bound_when_lower_missing():
    assert make(salary_from=None, salary_to=90_000).average_salary == 90_000


def test_no_average_without_any_bound():
    assert make(salary_from=None, salary_to=None).average_salary is None


def test_no_average_for_other_currency():
    """Не складывем рубли с долларами в один средний."""
    assert make(salary_from=1_000, salary_to=2_000, salary_currency="USD").average_salary is None
    assert make(salary_from=1_000, salary_to=2_000, salary_currency=None).average_salary is None


def test_rubles_are_marked_as_rur_not_rub():
    """hh.ru обозначает рубли как RUR - на RUB расчёт не сработает."""
    assert make(salary_from=100, salary_to=200, salary_currency="RUB").average_salary is None


def test_stored_average_survives_when_nothing_to_recompute():
    """Модель создаётся и из строки базы: посчитанное значение не должно теряться."""
    vacancy = Vacancy(id="7", name="Dev", average_salary=555)
    assert vacancy.average_salary == 555
