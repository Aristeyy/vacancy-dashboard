import sqlite3
import json
import re

DB_PATH = "vacancies.db"


def normalize_requirement(req: str) -> str:
    r = req.lower().strip()
    return re.sub(r"^[-–—•*·]\s*", "", r)


def search_similar_vacancies(skills_input: str, top_n: int = 5) -> list[dict]:
    skills = [normalize_requirement(s) for s in re.split(r"[,;]+", skills_input) if s.strip()]
    if not skills:
        return []

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    likes = " OR ".join(["r.requirement LIKE ?"] * len(skills))
    params = [f"%{s}%" for s in skills]

    cur.execute(f"""
        SELECT v.id, v.name, v.employer, v.profession,
               v.requirements, v.conditions, COUNT(*) AS match_count
        FROM vacancies_category v
        JOIN requirements_all r ON v.id = r.vacancy_id
        WHERE {likes}
        GROUP BY v.id
        ORDER BY match_count DESC
        LIMIT ?
    """, params + [top_n])

    results = [{
        "id":           row["id"],
        "name":         row["name"],
        "employer":     row["employer"],
        "profession":   row["profession"],
        "score":        round(min(row["match_count"] / len(skills), 1.0), 3),
        "requirements": json.loads(row["requirements"] or "[]"),
        "conditions":   json.loads(row["conditions"] or "[]"),
    } for row in cur.fetchall()]

    conn.close()
    return results


def group_requirements() -> dict[str, list[tuple[str, int]]]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT profession, req_text, req_count FROM generalized_reqs "
        "ORDER BY profession, req_count DESC"
    )
    rows = cur.fetchall()
    conn.close()

    grouped: dict[str, list[tuple[str, int]]] = {}
    for r in rows:
        grouped.setdefault(r["profession"], []).append((r["req_text"], r["req_count"]))
    return grouped
