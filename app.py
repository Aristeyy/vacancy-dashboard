import json
import sqlite3

from flask import Flask, jsonify, request

import analyze

app = Flask(__name__, static_folder="static", static_url_path="/static")
DB_PATH = "vacancies.db"

CATEGORY_NAME = "Категория 2: Mobile/Embedded-разработка"
PROFESSIONS = [
    "Mobile-разработчик (iOS)",
    "Mobile-разработчик (Android)",
    "Embedded-разработчик",
]


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/api/overview")
def api_overview():
    conn = get_db()
    cur = conn.cursor()
    total = cur.execute("SELECT COUNT(*) FROM vacancies_all").fetchone()[0]
    ok = cur.execute("SELECT COUNT(*) FROM vacancies_all WHERE download_status='ok'").fetchone()[0]
    cat = cur.execute("SELECT COUNT(*) FROM vacancies_category").fetchone()[0]
    by_prof = {
        r["profession"]: r["cnt"]
        for r in cur.execute(
            "SELECT profession, COUNT(*) AS cnt FROM vacancies_category GROUP BY profession"
        )
    }
    conn.close()
    return jsonify({
        "total_records": total,
        "ok_records": ok,
        "category_records": cat,
        "by_profession": by_prof,
        "category_name": CATEGORY_NAME,
        "professions": PROFESSIONS,
    })


@app.route("/api/professions")
def api_professions():
    conn = get_db()
    profs = [r["profession"] for r in conn.execute(
        "SELECT DISTINCT profession FROM vacancies_category ORDER BY profession"
    )]
    conn.close()
    return jsonify(profs)


@app.route("/api/typical_vacancy")
def api_typical_vacancy():
    prof = request.args.get("profession", "")
    conn = get_db()
    row = conn.execute("""
        SELECT id, name, employer, url, description_text, requirements, conditions
        FROM vacancies_category WHERE profession=? ORDER BY id LIMIT 1
    """, (prof,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Не найдено"}), 404
    return jsonify({
        "id": row["id"],
        "name": row["name"],
        "employer": row["employer"],
        "url": row["url"],
        "description_text": row["description_text"],
        "requirements": json.loads(row["requirements"] or "[]"),
        "conditions": json.loads(row["conditions"] or "[]"),
    })


@app.route("/api/generalized_vacancy")
def api_generalized_vacancy():
    prof = request.args.get("profession", "")
    conn = get_db()
    cur = conn.cursor()
    reqs = [{"text": r["req_text"], "count": r["req_count"]} for r in cur.execute(
        "SELECT req_text, req_count FROM generalized_reqs "
        "WHERE profession=? ORDER BY req_count DESC LIMIT 15", (prof,)
    )]
    conds = [{"text": r["cond_text"], "count": r["cond_count"]} for r in cur.execute(
        "SELECT cond_text, cond_count FROM generalized_conds "
        "WHERE profession=? ORDER BY cond_count DESC LIMIT 10", (prof,)
    )]
    conn.close()
    return jsonify({"profession": prof, "requirements": reqs, "conditions": conds})


@app.route("/api/search")
def api_search():
    return jsonify(analyze.search_similar_vacancies(request.args.get("skills", "")))


@app.route("/api/salary")
def api_salary():
    prof = request.args.get("profession", "")
    conn = get_db()
    rows = conn.execute("""
        SELECT sal_min, sal_max, currency FROM vacancies_category
        WHERE profession=? AND (sal_min IS NOT NULL OR sal_max IS NOT NULL)
    """, (prof,)).fetchall()
    conn.close()

    if not rows:
        return jsonify({"profession": prof, "found": 0, "min": None, "max": None,
                        "median": None, "currency": "₽", "distribution": []})

    currency = rows[0]["currency"] or "₽"
    values = sorted(
        v for r in rows for v in (r["sal_min"], r["sal_max"]) if v
    )
    median = values[len(values) // 2]

    lo, hi = values[0], values[-1]
    bucket = max((hi - lo) // 6, 10000)
    counts: dict[int, int] = {}
    for v in values:
        key = (v // bucket) * bucket
        counts[key] = counts.get(key, 0) + 1
    distribution = [{"from": k, "to": k + bucket, "count": c}
                    for k, c in sorted(counts.items())]

    return jsonify({
        "profession": prof,
        "found": len(rows),
        "min": values[0],
        "max": values[-1],
        "median": median,
        "currency": currency,
        "distribution": distribution,
    })


@app.route("/")
def index():
    return app.send_static_file("index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)
