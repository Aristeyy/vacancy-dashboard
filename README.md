<div align="center">

# 📊 Анализ вакансий — Mobile / Embedded

**Интерактивный дашборд для анализа рынка вакансий с hh.ru**
Категория 2 · iOS · Android · Embedded

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/SQLite-built--in-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

<div align="center">

![Дашборд — обзор выборки](docs/screenshot.png)

</div>

---

## ✨ Что это

Веб-приложение, которое берёт сырую выгрузку вакансий с hh.ru, фильтрует по профессиям **Mobile-разработчик (iOS / Android)** и **Embedded-разработчик**, разбирает описания и собирает из них наглядный дашборд: статистика выборки, типовые и обобщённые портреты профессий, вилки доходов и умный поиск по навыкам.

Без внешних API и тяжёлых зависимостей: Flask + SQLite + чистый JS. Запускается одной командой.

## 🚀 Возможности

- **📈 Обзор выборки** — всего записей, доступных, по категории и распределение по профессиям.
- **🧩 Типовая вакансия** — реальная вакансия из выборки с вилкой доходов по выбранной профессии.
- **🗂️ Классы вакансий** — обобщённый портрет профессии: самые частые требования и условия.
- **🔍 Поиск по навыкам** — вводишь навыки → топ-5 похожих вакансий с метрикой похожести.
- **💰 Вилка доходов** — мин / медиана / макс и распределение зарплат.

## 🛠️ Стек

| Слой | Технологии |
|------|-----------|
| Backend | Python 3.12, Flask, REST API |
| Хранилище | SQLite (собирается из JSONL) |
| Парсинг | BeautifulSoup4, регулярные выражения |
| Frontend | HTML + CSS + Vanilla JS (без фреймворков) |
| Тесты | pytest, pytest-cov |
| Деплой | Docker, docker-compose |

## ⚡ Быстрый старт

> Понадобится файл `hh_raw_vacancies.jsonl` в корне проекта (читается построчно).

### Вариант А — Docker

```bash
docker compose up
```

Открой <http://localhost:5000>. При первом старте база собирается автоматически.

### Вариант Б — локально (Python 3.12+)

```bash
pip install -r requirements.txt
python run.py
```

`run.py` сам соберёт базу (если её ещё нет) и поднимет сервер на <http://localhost:5000>.
Можно указать свой путь к данным:

```bash
python run.py путь/к/файлу.jsonl
```

## 🧮 Метрика похожести

Для каждой вакансии считается доля введённых навыков, найденных среди её требований:

```
score = min(совпавшие_навыки / введённые_навыки, 1.0)
```

Значение нормализовано в `[0.0, 1.0]` и выводится в процентах.

## 🔌 API

| Маршрут | Описание |
|---------|----------|
| `GET /api/overview` | статистика выборки и распределение по профессиям |
| `GET /api/professions` | список профессий |
| `GET /api/typical_vacancy?profession=…` | типовая вакансия профессии |
| `GET /api/generalized_vacancy?profession=…` | обобщённый портрет профессии |
| `GET /api/search?skills=swift,uikit,…` | топ-5 вакансий по навыкам |
| `GET /api/salary?profession=…` | вилка доходов: мин / медиана / макс / распределение |

## 🗂️ Структура

```
vacancy_dashboard/
├── run.py             # точка входа: сборка БД + запуск сервера
├── app.py             # Flask-сервер, REST API
├── setup_db.py        # чтение JSONL, фильтрация, разбор, обобщение → SQLite
├── analyze.py         # поиск по навыкам и обобщение требований
├── static/index.html  # веб-интерфейс дашборда
├── tests/             # тесты (pytest)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── LICENSE
```

## ✅ Тесты

53 теста в 10 классах: разбор HTML и зарплат, детекция профессий, метрика похожести и все API-маршруты.

```bash
python -m pytest tests/ -v --cov=. --cov-report=term-missing
```

## 📄 Лицензия

[MIT](LICENSE)

---

<div align="center">
<sub>Сделано в рамках учебного проекта · Mobile / Embedded-разработка</sub>
</div>
