import os
import sys

import app
import setup_db

DEFAULT_JSONL = "hh_raw_vacancies.jsonl"


def ensure_db() -> None:
    if os.path.exists(setup_db.DB_PATH):
        print(f"[OK] База данных найдена: {setup_db.DB_PATH}")
        return

    jsonl = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_JSONL
    if not os.path.exists(jsonl):
        print(f"[ERROR] Нет базы '{setup_db.DB_PATH}' и не найден файл с вакансиями '{jsonl}'.")
        print("  Положите hh_raw_vacancies.jsonl рядом со скриптом или укажите путь:")
        print("    python run.py путь/к/файлу.jsonl")
        sys.exit(1)

    print(f"[INFO] Базы нет — собираю из {jsonl} ...")
    conn = setup_db.sqlite3.connect(setup_db.DB_PATH)
    setup_db.init_db(conn)
    total_ok, cat_count = setup_db.load_jsonl(jsonl, conn)
    setup_db.precompute_generalized(conn)
    conn.close()
    print(f"[OK] Готово: доступных {total_ok:,}, по категории {cat_count:,}")


if __name__ == "__main__":
    ensure_db()
    print("[INFO] Сервер: http://localhost:5000")
    app.app.run(host="0.0.0.0", port=5000, threaded=True)
