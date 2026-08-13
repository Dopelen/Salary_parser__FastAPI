# Vacancies API

Сервис собирает вакансии с hh.ru, складывает их в MySQL и считает агрегаты
по зарплатам. Сбор запускается вручную через API либо по расписанию.

```
hh.ru  ──>  сбор  ──>  MySQL  ──>  агрегаты по зарплатам
             ▲
       раз в час планировщик
```

**Стек:** FastAPI, SQLAlchemy 2.0 (async), MySQL, APScheduler, httpx, Docker Compose.

---

## Запуск

Нужен только Docker. MySQL ставить не надо — поднимется контейнером.

```bash
docker compose up -d --build
```

Документация: http://127.0.0.1:8000/docs

Собрать вакансии и посмотреть статистику:

```bash
curl -X POST "localhost:8000/vacancies/db/add-vacancies?query=Python%20разработчик&per_page=50"
```

```bash
curl localhost:8000/vacancies/db/salary-aggregates
```

Приложение стартует только после того, как MySQL начнёт принимать соединения —
за это отвечает healthcheck. `depends_on` без условия гарантирует лишь
порядок контейнеров, но не готовность базы.

> [!IMPORTANT]
> **Для сбора вакансий нужен ключ приложения hh.ru.**
>
> Эндпоинт `api.hh.ru/vacancies` закрыт антибот-защитой DDoS-Guard и на
> анонимные запросы отвечает `403`.
>
> Штатный путь — зарегистрировать приложение на [dev.hh.ru](https://dev.hh.ru),
> получить `client_id` и `client_secret` и обменять их на токен приложения:
>
> ```bash
> curl -X POST https://api.hh.ru/token -d "grant_type=client_credentials" -d "client_id=..." -d "client_secret=..."
> ```
>
> Полученный токен кладётся в `.env` как `HH_TOKEN`, и сервис добавляет его
> заголовком `Authorization: Bearer`.
>
> Без токена сервис остаётся работоспособным: сбор вернёт `502` с понятным
> текстом, а чтение и агрегаты по уже собранным данным работают как обычно.

---

## Эндпоинты

| Метод | Путь | Что делает |
|---|---|---|
| `GET` | `/health` | проверка живости |
| `POST` | `/vacancies/db/add-vacancies` | собирает вакансии с hh.ru и сохраняет новые |
| `GET` | `/vacancies/db/vacancies` | сохранённые вакансии, `limit` и `offset` |
| `GET` | `/vacancies/db/salary-aggregates` | статистика по зарплатам, параметр `currency` |

### Сбор вакансий

```
POST /vacancies/db/add-vacancies?query=Python разработчик&per_page=100&pages=2
```

```json
{"fetched": 200, "added": 37}
```

`added` — сколько записей оказались новыми. Уже известные вакансии
пропускаются по идентификатору.

`pages` управляет глубиной: одна страница — это до 100 вакансий, и агрегаты
тогда считаются по верхушке выдачи, а не по рынку.

Если hh.ru недоступен или ответил ошибкой, вернётся **502**: сломались не мы.

### Статистика

```
GET /vacancies/db/salary-aggregates?currency=RUR
```

```json
{
  "currency": "RUR",
  "vacancy_count": 150,
  "avg_salary": 120000,
  "min_salary": 50000,
  "max_salary": 250000
}
```

Средняя зарплата вакансии — середина вилки, либо единственная известная
граница. Считается только для рублёвых вакансий: рубли с долларами не складываем.

Важная деталь: **hh.ru обозначает рубли как `RUR`, а не `RUB`.**
---

## Структура

```
app/
├── config.py                  настройки из окружения
├── exceptions.py              VacancySourceError
├── main.py                    сборка приложения, lifespan
├── routers/vacancies_router.py эндпоинты
├── services/
│   ├── hh_api.py              запросы к hh.ru и разбор ответа
│   └── vacancies.py           сценарий сбора: общий для API и планировщика
├── database/
│   ├── database.py            движок, сессия, metadata
│   ├── tables.py              таблица vacancies
│   └── db_operations.py       выборка и запись
├── models/vacancy.py          схемы
└── scheduler/scheduler_file.py периодический сбор
tests/                         на SQLite в памяти, MySQL не нужен
```

**У планировщика и API общий вход.** Оба зовут `collect_vacancies` из
`services/vacancies.py`. 

**Обработчик ошибок и `/health` живут в `main.py`** — по размеру проекта это
оправдано. В проекте побольше их выносят отдельно: обработчики в `api/errors.py`,
служебные эндпоинты в свой роутер.

**Строка подключения собирается из частей** в `config.py`. Отдельной
переменной с готовым DSN нет — иначе части и DSN разъезжаются.

**Ограничения продублированы в базе.** `CHECK` на неотрицательность зарплат
защищает данные от записи мимо приложения.

---

## Разработка

```bash
poetry install
```

### Тесты

MySQL и Docker не нужны: база подменяется на SQLite в памяти, а запросы
к hh.ru — на заглушку `httpx.MockTransport`.

```bash
poetry run pytest
```

### Запуск с машины

```bash
cp .env.example .env
```

```bash
docker compose up -d mysql
```

```bash
poetry run uvicorn app.main:app --reload
```

В `.env` хост базы указан как `localhost` — для запуска снаружи Docker.
Внутри сети используется имя сервиса `mysql`, оно задаётся в
`docker-compose.yml` напрямую.

---

## Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | см. `.env.example` | из них собирается строка подключения |
| `SQL_ECHO` | `false` | печатать SQL в консоль |
| `HH_USER_AGENT` | `Salary-parser/1.0 ...` | hh.ru просит представляться |
| `HH_TOKEN` | нет | токен приложения с [dev.hh.ru](https://dev.hh.ru); без него сбор упирается в DDoS-Guard |
| `HH_TIMEOUT_SECONDS` | `10` | таймаут запроса к hh.ru |
| `SCHEDULER_ENABLED` | `true` | включать ли периодический сбор |
| `SCHEDULER_INTERVAL_HOURS` | `1` | как часто собирать |
| `DEFAULT_QUERY` | `Python разработчик` | что искать по расписанию |
| `DEFAULT_PER_PAGE` / `DEFAULT_PAGES` | `100` / `1` | сколько забирать за проход |

---

## Чего здесь нет

- **Миграций** — схема создаётся через `create_all`, для развития нужен Alembic.
- **Аутентификации** — эндпоинты открыты, в том числе тот, что инициирует
  запросы к внешнему API.
- **Ограничения частоты** — ничто не мешает дёргать сбор в цикле, и hh.ru
  ответит 429.
- **Устойчивости планировщика к перезапуску** — расписание живёт в памяти,
  при рестарте отсчёт начинается заново.
