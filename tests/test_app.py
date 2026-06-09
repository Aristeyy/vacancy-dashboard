"""
Тесты для приложения анализа вакансий.
Покрытие: setup_db.py, analyze.py, Flask-маршруты (app.py).
"""
import pytest
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3
from setup_db import (
    clean_html, extract_requirements, extract_conditions,
    detect_profession, init_db, precompute_generalized, extract_salary,
    load_jsonl,
)
from analyze import normalize_requirement, search_similar_vacancies, group_requirements
import app as flask_app


# ══════════════════════════════════════════════════════
# setup_db.py
# ══════════════════════════════════════════════════════

class TestCleanHtml:
    def test_removes_tags(self):
        result = clean_html("<p><b>Hello</b> World</p>")
        assert "Hello" in result and "World" in result

    def test_empty_string(self):
        assert clean_html("") == ""

    def test_none_input(self):
        assert clean_html(None) == ""

    def test_nested_tags(self):
        result = clean_html("<ul><li>Item 1</li><li>Item 2</li></ul>")
        assert "Item 1" in result and "Item 2" in result

    def test_html_entities(self):
        assert "&" in clean_html("<p>&amp;</p>")


class TestDetectProfession:
    def test_ios_in_name(self):
        assert detect_profession("iOS-разработчик", "") == "Mobile-разработчик (iOS)"

    def test_ios_developer_english(self):
        assert detect_profession("iOS Developer (Middle)", "") == "Mobile-разработчик (iOS)"

    def test_swift_in_desc(self):
        assert detect_profession("Мобильный разработчик", "swift uikit xcode") == "Mobile-разработчик (iOS)"

    def test_android_in_name(self):
        assert detect_profession("Android-разработчик (Senior)", "") == "Mobile-разработчик (Android)"

    def test_kotlin_in_desc(self):
        assert detect_profession("Разработчик мобильных приложений", "kotlin jetpack gradle") == "Mobile-разработчик (Android)"

    def test_embedded_in_name(self):
        assert detect_profession("Embedded Software Engineer", "") == "Embedded-разработчик"

    def test_stm32_in_desc(self):
        assert detect_profession("Разработчик ПО", "stm32 freertos uart") == "Embedded-разработчик"

    def test_flutter_in_name(self):
        assert detect_profession("Flutter разработчик", "") == "Mobile-разработчик (iOS)"

    def test_arm_cortex_in_desc(self):
        assert detect_profession("Программист", "arm cortex cmsis c++") == "Embedded-разработчик"

    def test_courier_android_app(self):
        assert detect_profession("Курьер", "приложение android 8.0 смартфон") is None

    def test_manager_mobile_phone(self):
        assert detect_profession("Менеджер", "оплата мобильной связи") is None

    def test_medical_rep(self):
        assert detect_profession("Медицинский представитель", "мобильность активность") is None

    def test_unrelated(self):
        assert detect_profession("Повар", "готовка блюд") is None


class TestExtractRequirements:
    def test_extracts_from_section(self):
        text = "Требования:\n- Знание Python\n- Опыт от 2 лет\nУсловия:\n- ДМС"
        reqs = extract_requirements(text)
        assert any("python" in r.lower() or "опыт" in r.lower() for r in reqs)

    def test_empty(self):
        assert extract_requirements("") == []

    def test_max_20(self):
        text = "Требования:\n" + "\n".join(["- Требование {}".format(i) for i in range(30)])
        assert len(extract_requirements(text)) <= 20


class TestExtractConditions:
    def test_extracts(self):
        text = "Что мы предлагаем:\n- Гибкий график\n- Офис в центре"
        assert len(extract_conditions(text)) > 0

    def test_empty(self):
        assert extract_conditions("") == []


class TestExtractSalary:
    def test_range(self):
        sal_min, sal_max, cur = extract_salary("Зарплата 150000 – 250000 руб.")
        assert sal_min == 150000 and sal_max == 250000 and cur == "₽"

    def test_from_only(self):
        sal_min, sal_max, cur = extract_salary("от 200000 руб.")
        assert sal_min == 200000 and sal_max is None

    def test_to_only(self):
        sal_min, sal_max, cur = extract_salary("до 180 000 ₽")
        assert sal_max == 180000 and sal_min is None

    def test_no_salary(self):
        sal_min, sal_max, cur = extract_salary("Обязанности: кодить, тестировать")
        assert sal_min is None and sal_max is None

    def test_spaced_numbers(self):
        sal_min, sal_max, _ = extract_salary("200 000 – 280 000 руб.")
        assert sal_min == 200000 and sal_max == 280000


# ══════════════════════════════════════════════════════
# analyze.py
# ══════════════════════════════════════════════════════

class TestNormalize:
    def test_lowercase(self):
        assert normalize_requirement("Swift 5.x") == "swift 5.x"

    def test_strips(self):
        assert normalize_requirement("  java  ") == "java"

    def test_removes_dash(self):
        assert "знание git" in normalize_requirement("– Знание Git")


class TestSearchSimilar:
    def test_returns_list(self):
        assert isinstance(search_similar_vacancies("swift, uikit"), list)

    def test_max_5_results(self):
        assert len(search_similar_vacancies("swift, kotlin, c++")) <= 5

    def test_empty_skills(self):
        assert search_similar_vacancies("") == []

    def test_score_in_range(self):
        for r in search_similar_vacancies("swift"):
            assert 0.0 <= r["score"] <= 1.0

    def test_sorted_descending(self):
        scores = [r["score"] for r in search_similar_vacancies("swift, uikit, git")]
        assert scores == sorted(scores, reverse=True)


class TestGroupRequirements:
    def test_returns_dict(self):
        assert isinstance(group_requirements(), dict)

    def test_values_are_lists(self):
        for v in group_requirements().values():
            assert isinstance(v, list)


# ══════════════════════════════════════════════════════
# app.py — Flask-маршруты
# ══════════════════════════════════════════════════════

@pytest.fixture
def client():
    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as c:
        yield c


class TestFlaskRoutes:
    def test_overview_200(self, client):
        assert client.get("/api/overview").status_code == 200

    def test_overview_fields(self, client):
        data = json.loads(client.get("/api/overview").data)
        assert "total_records" in data
        assert "ok_records" in data
        assert "category_records" in data
        assert "by_profession" in data

    def test_professions_list(self, client):
        data = json.loads(client.get("/api/professions").data)
        assert isinstance(data, list)

    def test_typical_not_found(self, client):
        resp = client.get("/api/typical_vacancy?profession=Несуществующая+Профессия+XYZ")
        assert resp.status_code == 404

    def test_generalized_200(self, client):
        resp = client.get("/api/generalized_vacancy?profession=Mobile-разработчик (iOS)")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert "requirements" in data
        assert "conditions" in data

    def test_search_returns_list(self, client):
        data = json.loads(client.get("/api/search?skills=swift,uikit").data)
        assert isinstance(data, list)

    def test_search_max_5(self, client):
        data = json.loads(client.get("/api/search?skills=kotlin").data)
        assert len(data) <= 5

    def test_search_empty_returns_empty(self, client):
        data = json.loads(client.get("/api/search?skills=").data)
        assert data == []

    def test_salary_200(self, client):
        resp = client.get("/api/salary?profession=Mobile-разработчик (iOS)")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert "min" in data and "max" in data and "median" in data
        assert "found" in data and "distribution" in data

    def test_salary_unknown_prof(self, client):
        data = json.loads(client.get("/api/salary?profession=Неизвестная").data)
        assert data["found"] == 0

    def test_index_html(self, client):
        assert client.get("/").status_code == 200


# ══════════════════════════════════════════════════════
# setup_db.py — конвейер загрузки (init_db → load_jsonl → precompute)
# ══════════════════════════════════════════════════════

class TestLoadPipeline:
    def _build(self, tmp_path):
        jsonl = tmp_path / "sample.jsonl"
        records = [
            {"id": "1", "name": "iOS-разработчик", "employer": "A", "download_status": "ok",
             "url": "u1", "description": "<p>Требования:</p><ul><li>Уверенное знание Swift</li>"
                                         "<li>Опыт работы с UIKit</li></ul>"
                                         "<p>Условия:</p><ul><li>Зарплата от 200000 руб.</li><li>ДМС и спорт</li></ul>"},
            {"id": "2", "name": "Embedded Engineer", "employer": "B", "download_status": "ok",
             "url": "u2", "description": "<p>Требования:</p><ul><li>Программирование STM32</li>"
                                         "<li>Опыт с FreeRTOS</li></ul>"},
            {"id": "3", "name": "Повар", "employer": "C", "download_status": "ok",
             "url": "u3", "description": "<p>Готовка</p>"},
            {"id": "4", "name": "X", "employer": "D", "download_status": "failed",
             "url": "u4", "description": "<p>skip me</p>"},
        ]
        jsonl.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records),
                         encoding="utf-8")
        conn = sqlite3.connect(str(tmp_path / "db.sqlite"))
        init_db(conn)
        stats = load_jsonl(str(jsonl), conn)
        precompute_generalized(conn)
        return conn, stats

    def test_counts(self, tmp_path):
        conn, (total_ok, cat_count) = self._build(tmp_path)
        assert total_ok == 3          # три записи со статусом ok
        assert cat_count == 2         # две относятся к Категории 2
        conn.close()

    def test_category_rows_written(self, tmp_path):
        conn, _ = self._build(tmp_path)
        profs = {r[0] for r in conn.execute("SELECT DISTINCT profession FROM vacancies_category")}
        assert "Mobile-разработчик (iOS)" in profs
        assert "Embedded-разработчик" in profs
        conn.close()

    def test_generalized_filled(self, tmp_path):
        conn, _ = self._build(tmp_path)
        n = conn.execute("SELECT COUNT(*) FROM generalized_reqs").fetchone()[0]
        assert n > 0
        conn.close()

    def test_skips_non_ok(self, tmp_path):
        conn, _ = self._build(tmp_path)
        ids = {r[0] for r in conn.execute("SELECT id FROM vacancies_category")}
        assert "4" not in ids         # запись с download_status=failed не попадает
        conn.close()
