from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.turso_adapter import TursoConnection

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "app.db"


def is_turso_enabled() -> bool:
    return bool(
        os.environ.get("TURSO_DATABASE_URL", "").strip()
        and os.environ.get("TURSO_AUTH_TOKEN", "").strip()
    )


def get_db_path() -> Path:
    env_path = os.environ.get("APP_DB_PATH")
    path = Path(env_path) if env_path else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def connect_db(db_path: Path | None = None) -> Any:
    if db_path is None and is_turso_enabled():
        return TursoConnection(
            database_url=os.environ["TURSO_DATABASE_URL"],
            auth_token=os.environ["TURSO_AUTH_TOKEN"],
        )
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[Any]:
    conn = connect_db(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    kcal_per_100g REAL NOT NULL,
    protein_per_100g REAL NOT NULL,
    fat_per_100g REAL NOT NULL,
    carbs_per_100g REAL NOT NULL,
    macro_role TEXT NOT NULL,
    unit_name TEXT,
    unit_grams REAL,
    ean TEXT,
    source TEXT NOT NULL DEFAULT 'seed',
    last_used_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    base_servings REAL NOT NULL DEFAULT 1.0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    grams REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS meal_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    log_date TEXT NOT NULL,
    meal_slot TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    custom_name TEXT NOT NULL,
    grams REAL,
    cook_servings REAL NOT NULL DEFAULT 1.0,
    eat_servings REAL NOT NULL DEFAULT 1.0,
    kcal REAL NOT NULL,
    protein REAL NOT NULL,
    fat REAL NOT NULL,
    carbs REAL NOT NULL,
    deducted_from_pantry INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meal_log_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    meal_log_id INTEGER NOT NULL REFERENCES meal_logs(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    grams_per_serving REAL NOT NULL,
    deducted_grams REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pantry_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL UNIQUE REFERENCES products(id) ON DELETE CASCADE,
    quantity_grams REAL NOT NULL DEFAULT 0,
    always_in_stock INTEGER NOT NULL DEFAULT 0,
    use_soon INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shopping_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity_grams REAL,
    quantity_label TEXT NOT NULL,
    is_checked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS supplements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    dose TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS supplement_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplement_id INTEGER NOT NULL REFERENCES supplements(id) ON DELETE CASCADE,
    log_date TEXT NOT NULL,
    taken INTEGER NOT NULL DEFAULT 1,
    UNIQUE(supplement_id, log_date)
);

CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_date TEXT NOT NULL,
    activity_type TEXT NOT NULL,
    custom_type_name TEXT NOT NULL DEFAULT '',
    duration_min INTEGER,
    distance_m INTEGER,
    difficulty TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workout_exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
    exercise_name TEXT NOT NULL,
    set_number INTEGER NOT NULL,
    reps INTEGER NOT NULL,
    weight_kg REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS weight_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    log_date TEXT NOT NULL UNIQUE,
    weight_kg REAL NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
CREATE INDEX IF NOT EXISTS idx_products_ean ON products(ean);
CREATE INDEX IF NOT EXISTS idx_meal_logs_date ON meal_logs(log_date);
CREATE INDEX IF NOT EXISTS idx_meal_log_items_meal ON meal_log_items(meal_log_id);
CREATE INDEX IF NOT EXISTS idx_workouts_date ON workouts(workout_date);
CREATE INDEX IF NOT EXISTS idx_workout_exercises_name ON workout_exercises(LOWER(TRIM(exercise_name)));
CREATE INDEX IF NOT EXISTS idx_weight_logs_date ON weight_logs(log_date);
"""


DEFAULT_SETTINGS = {
    "target_kcal": "2600",
    "target_protein": "170",
    "target_fat": "75",
    "target_carbs": "310",
    "weekly_workout_goal": "5",
    "ai_api_key": "",
    "ai_model": "gemini-2.5-flash",
    "pin_enabled": "0",
    "pin_hash": "",
    "pin_salt": "",
    "pin_token": "",
}


DEFAULT_SUPPLEMENTS = [
    ("Kreatyna", "5 g", 1),
    ("Magnez", "400 mg", 2),
    ("Witamina D3", "2000 IU", 3),
    ("Omega-3", "2 kaps.", 4),
]


def init_db(db_path: Path | None = None) -> None:
    from app.auth import enable_pin, get_setting
    from app.seed_products import seed_initial_products
    from app.seed_recipes import seed_initial_recipes

    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)

        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )

        # Optional initial 4-digit PIN from cloud environment variable APP_PIN
        env_pin = os.environ.get("APP_PIN", "").strip()
        if len(env_pin) == 4 and env_pin.isdigit() and get_setting(conn, "pin_enabled", "0") != "1":
            enable_pin(conn, env_pin)

        sup_count = conn.execute("SELECT COUNT(*) FROM supplements").fetchone()[0]
        if sup_count == 0:
            conn.executemany(
                "INSERT INTO supplements (name, dose, active, sort_order) VALUES (?, ?, 1, ?)",
                DEFAULT_SUPPLEMENTS,
            )

        seed_initial_products(conn)
        seed_initial_recipes(conn)
