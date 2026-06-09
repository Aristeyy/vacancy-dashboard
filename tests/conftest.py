"""
Создаёт временную SQLite БД с тестовыми данными перед запуском тестов.
Переопределяет DB_PATH в app, analyze и setup_db на временный файл.
"""
import pytest
import sqlite3
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Кросс-платформенный путь к временной БД (на Windows нет /tmp).
TEST_DB = os.path.join(tempfile.gettempdir(), "test_vacancies.db")

SAMPLE_VACANCIES = [
    {
        "id": "T001", "name": "iOS-разработчик (Middle)", "employer": "Яндекс",
        "url": "https://hh.ru/vacancy/T001", "profession": "Mobile-разработчик (iOS)",
        "requirements": json.dumps(["Swift", "UIKit", "SwiftUI", "Git", "REST API", "MVVM"]),
        "conditions": json.dumps(["Зарплата от 200 000 руб.", "ДМС", "Удалённая работа"]),
        "description_text": "Требования: Swift UIKit SwiftUI Git REST API MVVM",
        "sal_min": 200000, "sal_max": 280000, "currency": "₽"
    },
    {
        "id": "T002", "name": "Android-разработчик (Senior)", "employer": "Сбер",
        "url": "https://hh.ru/vacancy/T002", "profession": "Mobile-разработчик (Android)",
        "requirements": json.dumps(["Kotlin", "Jetpack Compose", "Coroutines", "Git", "Dagger"]),
        "conditions": json.dumps(["Зарплата от 250 000 руб.", "ДМС", "Квартальные бонусы"]),
        "description_text": "Требования: Kotlin Jetpack Compose Coroutines Git",
        "sal_min": 250000, "sal_max": 350000, "currency": "₽"
    },
    {
        "id": "T003", "name": "Embedded Software Engineer", "employer": "Инфотекс",
        "url": "https://hh.ru/vacancy/T003", "profession": "Embedded-разработчик",
        "requirements": json.dumps(["C/C++", "STM32", "FreeRTOS", "UART", "Git"]),
        "conditions": json.dumps(["Зарплата от 180 000 руб.", "ДМС"]),
        "description_text": "Требования: C/C++ STM32 FreeRTOS UART Git",
        "sal_min": 180000, "sal_max": None, "currency": "₽"
    },
]

SAMPLE_REQS = [
    ("T001", "Mobile-разработчик (iOS)", "Swift"),
    ("T001", "Mobile-разработчик (iOS)", "UIKit"),
    ("T001", "Mobile-разработчик (iOS)", "SwiftUI"),
    ("T001", "Mobile-разработчик (iOS)", "Git"),
    ("T001", "Mobile-разработчик (iOS)", "REST API"),
    ("T002", "Mobile-разработчик (Android)", "Kotlin"),
    ("T002", "Mobile-разработчик (Android)", "Jetpack Compose"),
    ("T002", "Mobile-разработчик (Android)", "Coroutines"),
    ("T002", "Mobile-разработчик (Android)", "Git"),
    ("T003", "Embedded-разработчик", "C/C++"),
    ("T003", "Embedded-разработчик", "STM32"),
    ("T003", "Embedded-разработчик", "FreeRTOS"),
]

GENERALIZED_REQS = [
    ("Mobile-разработчик (iOS)", "swift", 2),
    ("Mobile-разработчик (iOS)", "uikit", 1),
    ("Mobile-разработчик (iOS)", "git", 1),
    ("Mobile-разработчик (Android)", "kotlin", 2),
    ("Mobile-разработчик (Android)", "coroutines", 1),
    ("Embedded-разработчик", "c/c++", 2),
    ("Embedded-разработчик", "stm32", 1),
]

GENERALIZED_CONDS = [
    ("Mobile-разработчик (iOS)", "дмс", 2),
    ("Mobile-разработчик (Android)", "квартальные бонусы", 1),
    ("Embedded-разработчик", "дмс", 1),
]


def create_test_db():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    conn = sqlite3.connect(TEST_DB)
    conn.executescript("""
        CREATE TABLE vacancies_all (
            id TEXT PRIMARY KEY, source TEXT, url TEXT, name TEXT,
            employer TEXT, description_html TEXT, description_text TEXT, download_status TEXT
        );
        CREATE TABLE vacancies_category (
            id TEXT PRIMARY KEY, name TEXT, employer TEXT, url TEXT,
            description_text TEXT, profession TEXT, requirements TEXT, conditions TEXT,
            sal_min INTEGER, sal_max INTEGER, currency TEXT
        );
        CREATE TABLE requirements_all (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vacancy_id TEXT, profession TEXT, requirement TEXT
        );
        CREATE TABLE generalized_reqs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profession TEXT, req_text TEXT, req_count INTEGER
        );
        CREATE TABLE generalized_conds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profession TEXT, cond_text TEXT, cond_count INTEGER
        );
        CREATE INDEX idx_vac_cat_prof ON vacancies_category(profession);
        CREATE INDEX idx_req_prof     ON requirements_all(profession);
        CREATE INDEX idx_req_vac      ON requirements_all(vacancy_id);
    """)
    cur = conn.cursor()
    for v in SAMPLE_VACANCIES:
        cur.execute(
            "INSERT INTO vacancies_all (id, source, url, name, employer, description_html, description_text, download_status) VALUES (?,?,?,?,?,?,?,?)",
            (v["id"], "hh", v["url"], v["name"], v["employer"], "", v["description_text"], "ok")
        )
        cur.execute(
            "INSERT INTO vacancies_category (id, name, employer, url, description_text, profession, requirements, conditions, sal_min, sal_max, currency) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (v["id"], v["name"], v["employer"], v["url"], v["description_text"], v["profession"], v["requirements"], v["conditions"], v.get("sal_min"), v.get("sal_max"), v.get("currency","₽"))
        )
    cur.executemany(
        "INSERT INTO requirements_all (vacancy_id, profession, requirement) VALUES (?,?,?)",
        SAMPLE_REQS
    )
    cur.executemany(
        "INSERT INTO generalized_reqs (profession, req_text, req_count) VALUES (?,?,?)",
        GENERALIZED_REQS
    )
    cur.executemany(
        "INSERT INTO generalized_conds (profession, cond_text, cond_count) VALUES (?,?,?)",
        GENERALIZED_CONDS
    )
    conn.commit()
    conn.close()


def pytest_configure(config):
    """Создаём тестовую БД и подменяем DB_PATH во всех модулях."""
    create_test_db()
    import app, analyze, setup_db
    app.DB_PATH      = TEST_DB
    analyze.DB_PATH  = TEST_DB
    setup_db.DB_PATH = TEST_DB


def pytest_unconfigure(config):
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
