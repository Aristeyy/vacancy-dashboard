import sqlite3
import json
import re
import os
import sys

from bs4 import BeautifulSoup

DB_PATH = "vacancies.db"
DEFAULT_JSONL = "hh_raw_vacancies.jsonl"

IOS_TECH = ["swift", "objective-c", "swiftui", "uikit", "xcode", "app store",
            "cocoapods", "combine", "arkit", "spritekit"]

ANDROID_TECH = ["kotlin", "android studio", "jetpack compose", "gradle",
                "dagger", "room database", "coroutines", "livedata"]

EMBEDDED_TECH = ["stm32", "esp32", "esp8266", "arduino", "freertos", "zephyr rtos",
                 "arm cortex", "cmsis", "hal stm", "uart", "spi i2c", "i2c can",
                 "микроконтроллер", "прошивк", "firmware", "embedded system",
                 "real-time os", "rtos"]

NAME_IT_MARKERS = [
    "разработчик", "developer", "программист", "engineer", "инженер-программист"
]

NAME_PROFESSION_MARKERS = {
    "Mobile-разработчик (iOS)": ["ios", "айос"],
    "Mobile-разработчик (Android)": ["android", "андроид"],
    "Embedded-разработчик": ["embedded", "встраиваем", "firmware"],
    "Mobile-разработчик (iOS)__mobile": ["mobile", "flutter", "react native", "xamarin"],
}


def clean_html(html_text: str) -> str:
    if not html_text:
        return ""
    return BeautifulSoup(html_text, "html.parser").get_text(separator="\n").strip()


def detect_profession(name: str, desc_text: str) -> str | None:
    name_low = name.lower()
    desc_low = desc_text.lower()
    name_is_it = any(m in name_low for m in NAME_IT_MARKERS)

    if name_is_it:
        if any(kw in name_low for kw in ["ios", "айос", "swift"]):
            return "Mobile-разработчик (iOS)"
        if any(kw in name_low for kw in ["android", "андроид", "kotlin"]):
            return "Mobile-разработчик (Android)"
        if any(kw in name_low for kw in ["embedded", "встраиваем", "firmware", "микроконтроллер"]):
            return "Embedded-разработчик"
        if any(kw in name_low for kw in ["mobile", "flutter", "react native", "xamarin", "dart"]):
            return "Mobile-разработчик (iOS)"
    if re.search(r"\bios\b", name_low):
        return "Mobile-разработчик (iOS)"
    if re.search(r"\bandroid\b", name_low) and any(m in name_low for m in ["engineer", "lead", "senior", "middle", "junior", "dev", "специалист"]):
        return "Mobile-разработчик (Android)"
    if re.search(r"\bembedded\b", name_low):
        return "Embedded-разработчик"
    if any(kw in desc_low for kw in IOS_TECH):
        return "Mobile-разработчик (iOS)"
    if any(kw in desc_low for kw in ANDROID_TECH):
        return "Mobile-разработчик (Android)"
    if any(kw in desc_low for kw in EMBEDDED_TECH):
        return "Embedded-разработчик"

    return None


def extract_salary(text: str) -> tuple:
    text = text.replace('\xa0', ' ').replace('&nbsp;', ' ')
    text = re.sub(r'(\d)\s+(\d)', r'\1\2', text)
    text = re.sub(r'(\d)\s+(\d)', r'\1\2', text)

    if re.search(r'\$|USD', text):
        currency = '$'
    elif re.search(r'€|EUR', text):
        currency = '€'
    else:
        currency = '₽'

    patterns = [
        (r'(\d{4,7})\s*[-–—]\s*(\d{4,7})\s*(?:руб|₽|р\.)', 2),
        (r'от\s*(\d{4,7})\s*до\s*(\d{4,7})',                 2),
        (r'от\s*(\d{4,7})\s*(?:руб|₽|р\.|тыс)',              1),
        (r'до\s*(\d{4,7})\s*(?:руб|₽|р\.|тыс)',              0),
        (r'(?:зарплат|оклад|доход)[^\d]{0,20}(\d{4,7})',      1),
    ]

    for pat, mode in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if not m:
            continue
        nums = [int(g.replace(' ', '')) for g in m.groups() if g]
        if mode == 2:
            sal_min = nums[0]
            sal_max = nums[1] if len(nums) > 1 else None
        elif mode == 1:
            sal_min, sal_max = nums[0], None
        else:
            sal_min, sal_max = None, nums[0]

        if sal_min and sal_min > 10_000_000:
            continue
        if sal_max and sal_max > 10_000_000:
            sal_max = None

        return sal_min, sal_max, currency

    return None, None, None


def extract_requirements(text: str) -> list[str]:
    lines = text.split("\n")
    result = []
    capturing = False

    req_markers = [
        "требовани", "ожидаем", "что нужно", "нам нужен", "skills", "стек",
        "от вас", "кого мы ищем", "мы ждем", "мы ожидаем", "от кандидата",
        "суперсил", "ключевые навык", "для работы нужно", "вы знаете",
        "технологии", "tech stack", "вы умеете", "профессиональные навыки",
        "будет плюсом",
    ]
    stop_markers = [
        "условия", "что мы предлагаем", "предлагаем", "мы предлагаем",
        "обязанности", "задачи", "главные миссии", "о компании", "benefits",
        "от нас", "бонус", "преимущества", "мы гарантируем", "у нас есть",
        "почему мы", "плюсы работы",
    ]

    JUNK = [
        "будет плюсом", "будет преимуществом", "для работы потребуется",
        "желательно", "приветствуется", "рассматриваем кандидатов",
        "не обязательно", "nice to have", "плюсом будет",
    ]

    for line in lines:
        stripped = line.strip()
        low = stripped.lower()
        if not stripped:
            continue
        if any(m in low for m in req_markers):
            capturing = True
            continue
        if capturing and any(m in low for m in stop_markers):
            capturing = False
        if capturing and len(stripped) > 5:
            clean = re.sub(r"^[-–—•*·;]\s*", "", stripped).rstrip(";").strip()
            if clean and not any(j in clean.lower() for j in JUNK):
                result.append(clean)

    if not result:
        for line in lines:
            stripped = line.strip()
            if re.match(r"^[-–—•]\s+\w", stripped) and len(stripped) > 10:
                clean = re.sub(r"^[-–—•]\s*", "", stripped).rstrip(";").strip()
                if not any(j in clean.lower() for j in JUNK):
                    result.append(clean)

    return result[:20]


def extract_conditions(text: str) -> list[str]:
    lines = text.split("\n")
    result = []
    capturing = False
    cond_markers = ["условия", "предлагаем", "мы предлагаем",
                    "что мы предлагаем", "предоставляем"]
    stop_markers = ["требовани", "обязанности", "задачи", "о компании"]

    for line in lines:
        stripped = line.strip()
        low = stripped.lower()
        if not stripped:
            continue
        if any(m in low for m in cond_markers):
            capturing = True
            continue
        if capturing and any(m in low for m in stop_markers):
            capturing = False
        if capturing and len(stripped) > 5:
            clean = re.sub(r"^[-–—•*·]\s*", "", stripped).strip()
            if clean:
                result.append(clean)

    return result[:15]


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS vacancies_all (
            id               TEXT PRIMARY KEY,
            source           TEXT,
            url              TEXT,
            name             TEXT,
            employer         TEXT,
            description_html TEXT,
            description_text TEXT,
            download_status  TEXT
        );

        CREATE TABLE IF NOT EXISTS vacancies_category (
            id               TEXT PRIMARY KEY,
            name             TEXT,
            employer         TEXT,
            url              TEXT,
            description_text TEXT,
            profession       TEXT,
            requirements     TEXT,
            conditions       TEXT,
            sal_min          INTEGER,
            sal_max          INTEGER,
            currency         TEXT
        );

        CREATE TABLE IF NOT EXISTS requirements_all (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            vacancy_id  TEXT,
            profession  TEXT,
            requirement TEXT
        );

        CREATE TABLE IF NOT EXISTS generalized_reqs (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            profession TEXT,
            req_text   TEXT,
            req_count  INTEGER
        );

        CREATE TABLE IF NOT EXISTS generalized_conds (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            profession TEXT,
            cond_text  TEXT,
            cond_count INTEGER
        );

        CREATE INDEX IF NOT EXISTS idx_vac_cat_prof ON vacancies_category(profession);
        CREATE INDEX IF NOT EXISTS idx_req_prof     ON requirements_all(profession);
        CREATE INDEX IF NOT EXISTS idx_req_vac      ON requirements_all(vacancy_id);
    """)
    conn.commit()


def _is_junk_req(text: str) -> bool:
    t = text.strip().lower()
    if len(t) < 10:
        return True
    if not re.search(r"[а-яёa-z]", t):
        return True
    junk_phrases = [
        "будет плюсом", "будет преимуществом", "желательно", "приветствуется",
        "для работы потребуется", "не обязательно", "nice to have",
        "рассматриваем кандидатов", "плюсом будет", "будет большим плюсом",
        "будет являться преимуществом",
    ]
    return any(j in t for j in junk_phrases)


def precompute_generalized(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    cur.execute("DELETE FROM generalized_reqs")
    cur.execute("DELETE FROM generalized_conds")

    cur.execute("SELECT DISTINCT profession FROM vacancies_category")
    professions = [r[0] for r in cur.fetchall()]

    for prof in professions:
        cur.execute(
            "SELECT requirement FROM requirements_all WHERE profession=?", (prof,)
        )
        reqs_raw = [
            r[0].lower().strip() for r in cur.fetchall()
            if r[0] and not _is_junk_req(r[0])
        ]

        req_counter: dict[str, int] = {}
        for req in reqs_raw:
            req_counter[req] = req_counter.get(req, 0) + 1

        cur.executemany(
            "INSERT INTO generalized_reqs (profession, req_text, req_count) VALUES (?,?,?)",
            [(prof, text, count) for text, count in
             sorted(req_counter.items(), key=lambda x: -x[1])[:15]]
        )

        cur.execute(
            "SELECT conditions FROM vacancies_category WHERE profession=?", (prof,)
        )
        conds_raw = []
        for row in cur.fetchall():
            conds_raw.extend(json.loads(row[0] or "[]"))
        conds_raw = [c.lower().strip() for c in conds_raw if len(c.strip()) > 4]

        cond_counter: dict[str, int] = {}
        for cond in conds_raw:
            cond_counter[cond] = cond_counter.get(cond, 0) + 1

        cur.executemany(
            "INSERT INTO generalized_conds (profession, cond_text, cond_count) VALUES (?,?,?)",
            [(prof, text, count) for text, count in
             sorted(cond_counter.items(), key=lambda x: -x[1])[:10]]
        )

    conn.commit()
    print(f"[OK] Предподсчёт завершён для {len(professions)} профессий")


def load_jsonl(path: str, conn: sqlite3.Connection) -> tuple[int, int]:
    cur = conn.cursor()
    total_ok = 0
    cat_count = 0
    batch: list[tuple] = []
    BATCH_SIZE = 500

    def flush(b: list) -> None:
        cur.executemany("""
            INSERT OR REPLACE INTO vacancies_all
            (id, source, url, name, employer,
             description_html, description_text, download_status)
            VALUES (?,?,?,?,?,?,?,?)
        """, b)
        conn.commit()

    with open(path, encoding="utf-8", errors="replace") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                continue

            vid    = rec.get("id", "")
            name   = rec.get("name", "") or ""
            status = rec.get("download_status", "")
            desc_h = rec.get("description", "") or ""
            desc_t = clean_html(desc_h)

            batch.append((
                vid,
                rec.get("source", ""),
                rec.get("url", ""),
                name,
                rec.get("employer", ""),
                desc_h, desc_t, status,
            ))
            if len(batch) >= BATCH_SIZE:
                flush(batch)
                batch.clear()

            if status != "ok":
                continue

            total_ok += 1

            profession = detect_profession(name, desc_t)
            if profession is None:
                continue

            reqs  = extract_requirements(desc_t)
            conds = extract_conditions(desc_t)
            sal_min, sal_max, currency = extract_salary(desc_t)

            cur.execute("""
                INSERT OR REPLACE INTO vacancies_category
                (id, name, employer, url, description_text,
                 profession, requirements, conditions,
                 sal_min, sal_max, currency)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """, (
                vid, name,
                rec.get("employer", ""),
                rec.get("url", ""),
                desc_t, profession,
                json.dumps(reqs,  ensure_ascii=False),
                json.dumps(conds, ensure_ascii=False),
                sal_min, sal_max, currency,
            ))

            for req in reqs:
                cur.execute("""
                    INSERT INTO requirements_all (vacancy_id, profession, requirement)
                    VALUES (?,?,?)
                """, (vid, profession, req))

            cat_count += 1

            if lineno % 10_000 == 0:
                print(
                    f"  строк: {lineno:,} | ok: {total_ok:,} | кат.2: {cat_count}",
                    flush=True,
                )

    if batch:
        flush(batch)
    conn.commit()
    return total_ok, cat_count


def main() -> None:
    jsonl_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_JSONL

    if not os.path.exists(jsonl_path):
        print(f"[ERROR] Файл не найден: {jsonl_path}")
        print(f"  Использование: python setup_db.py [путь_к_файлу.jsonl]")
        sys.exit(1)

    if "--reset" in sys.argv and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print("[INFO] Старая БД удалена")

    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    print(f"[OK] БД инициализирована: {DB_PATH}")

    print(f"[INFO] Читаю: {jsonl_path}")
    total_ok, cat_count = load_jsonl(jsonl_path, conn)

    print("[INFO] Предподсчёт обобщённых вакансий...")
    precompute_generalized(conn)
    conn.close()

    print(f"\n{'='*50}")
    print(f"  Доступных вакансий (ok):  {total_ok:,}")
    print(f"  Найдено по Категории 2:   {cat_count:,}")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
