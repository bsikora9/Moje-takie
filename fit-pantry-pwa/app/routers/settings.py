from __future__ import annotations

import hmac
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.auth import (
    disable_pin,
    enable_pin,
    get_setting,
    require_pin_auth,
    set_setting,
    verify_pin_and_get_token,
)
from app.database import SCHEMA_SQL, db_session, get_db_path, is_turso_enabled
from app.schemas import PinSetupRequest, PinVerifyRequest, SettingsUpdate

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_pin_auth)])

SENSITIVE_SETTINGS_KEYS = {"ai_api_key", "pin_hash", "pin_salt", "pin_token"}

EXPORT_TABLES = [
    "products",
    "recipes",
    "recipe_ingredients",
    "meal_logs",
    "meal_log_items",
    "pantry_items",
    "shopping_items",
    "supplements",
    "supplement_logs",
    "workouts",
    "workout_exercises",
    "weight_logs",
]


@auth_router.get("/status")
def auth_status(x_pin_token: str | None = Header(default=None, alias="X-Pin-Token")):
    with db_session() as conn:
        enabled = get_setting(conn, "pin_enabled", "0") == "1"
        if not enabled:
            return {"pin_enabled": False, "authenticated": True}
        expected = get_setting(conn, "pin_token", "")
        ok = bool(expected and x_pin_token and hmac.compare_digest(x_pin_token, expected))
        return {"pin_enabled": True, "authenticated": ok}


@auth_router.post("/verify")
def verify_pin(payload: PinVerifyRequest):
    with db_session() as conn:
        token = verify_pin_and_get_token(conn, payload.pin)
        if token is None:
            raise HTTPException(status_code=401, detail="Nieprawidłowy PIN")
        return {"authenticated": True, "token": token}


@router.get("")
def get_settings():
    with db_session() as conn:
        ai_key = get_setting(conn, "ai_api_key", "")
        return {
            "target_kcal": float(get_setting(conn, "target_kcal", "2600")),
            "target_protein": float(get_setting(conn, "target_protein", "170")),
            "target_fat": float(get_setting(conn, "target_fat", "75")),
            "target_carbs": float(get_setting(conn, "target_carbs", "310")),
            "weekly_workout_goal": int(get_setting(conn, "weekly_workout_goal", "5") or 5),
            "ai_model": get_setting(conn, "ai_model", "gemini-2.5-flash"),
            "ai_key_configured": bool(ai_key.strip()),
            "ai_key_masked": f"...{ai_key[-4:]}" if len(ai_key.strip()) >= 4 else "",
            "pin_enabled": get_setting(conn, "pin_enabled", "0") == "1",
        }


@router.put("")
def update_settings(payload: SettingsUpdate):
    with db_session() as conn:
        if payload.target_kcal is not None:
            set_setting(conn, "target_kcal", str(round(payload.target_kcal, 1)))
        if payload.target_protein is not None:
            set_setting(conn, "target_protein", str(round(payload.target_protein, 1)))
        if payload.target_fat is not None:
            set_setting(conn, "target_fat", str(round(payload.target_fat, 1)))
        if payload.target_carbs is not None:
            set_setting(conn, "target_carbs", str(round(payload.target_carbs, 1)))
        if payload.weekly_workout_goal is not None:
            set_setting(conn, "weekly_workout_goal", str(int(payload.weekly_workout_goal)))
        if payload.ai_api_key is not None:
            set_setting(conn, "ai_api_key", payload.ai_api_key.strip())
        if payload.ai_model is not None and payload.ai_model.strip():
            set_setting(conn, "ai_model", payload.ai_model.strip())
    return get_settings()


@router.post("/pin")
def configure_pin(payload: PinSetupRequest):
    with db_session() as conn:
        if payload.enabled:
            if not payload.pin:
                raise HTTPException(status_code=400, detail="Podaj 4-cyfrowy PIN")
            token = enable_pin(conn, payload.pin)
            return {"pin_enabled": True, "token": token}
        disable_pin(conn)
        return {"pin_enabled": False, "token": ""}


@router.get("/export")
def export_json_backup():
    """Exports full JSON backup while excluding sensitive secrets (ai_api_key, pin_hash, pin_salt, pin_token)."""
    with db_session() as conn:
        tables: dict[str, list[dict[str, Any]]] = {}
        for t in EXPORT_TABLES:
            rows = conn.execute(f"SELECT * FROM {t}").fetchall()
            tables[t] = [dict(r) for r in rows]

        settings_rows = conn.execute("SELECT key, value FROM settings").fetchall()
        safe_settings = {
            r["key"]: r["value"]
            for r in settings_rows
            if r["key"] not in SENSITIVE_SETTINGS_KEYS
        }
        safe_settings["pin_enabled"] = "0"

        return {
            "version": 1,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "settings": safe_settings,
            "tables": tables,
        }


@router.post("/import")
def import_json_backup(backup: dict[str, Any]):
    if not isinstance(backup, dict) or "tables" not in backup:
        raise HTTPException(status_code=400, detail="Nieprawidłowy format pliku backupu JSON")

    tables_data = backup.get("tables") or {}
    settings_data = backup.get("settings") or {}

    with db_session() as conn:
        conn.execute("PRAGMA foreign_keys = OFF;")
        try:
            for t in reversed(EXPORT_TABLES):
                if t in tables_data:
                    conn.execute(f"DELETE FROM {t}")

            for t in EXPORT_TABLES:
                rows = tables_data.get(t)
                if not rows:
                    continue
                valid_cols = {
                    r["name"] for r in conn.execute(f"PRAGMA table_info({t})").fetchall()
                }
                for row in rows:
                    cols = [c for c in row.keys() if c in valid_cols]
                    if not cols:
                        continue
                    placeholders = ", ".join("?" for _ in cols)
                    col_sql = ", ".join(cols)
                    conn.execute(
                        f"INSERT INTO {t} ({col_sql}) VALUES ({placeholders})",
                        [row[c] for c in cols],
                    )

            for k, v in settings_data.items():
                if k in SENSITIVE_SETTINGS_KEYS or k == "pin_enabled":
                    continue
                set_setting(conn, str(k), str(v))
        finally:
            conn.execute("PRAGMA foreign_keys = ON;")

    return {"imported": True}


@router.get("/export-db")
def export_sqlite_db():
    tmp = tempfile.NamedTemporaryFile(prefix="fitpantry_backup_", suffix=".db", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()

    if is_turso_enabled():
        # Build a clean local SQLite snapshot from Turso data
        dst_conn = sqlite3.connect(str(tmp_path))
        try:
            dst_conn.executescript(SCHEMA_SQL)
            dst_conn.execute("PRAGMA foreign_keys = OFF;")
            with db_session() as src_conn:
                for t in EXPORT_TABLES:
                    rows = src_conn.execute(f"SELECT * FROM {t}").fetchall()
                    if not rows:
                        continue
                    cols = rows[0].keys()
                    placeholders = ", ".join("?" for _ in cols)
                    col_sql = ", ".join(cols)
                    dst_conn.executemany(
                        f"INSERT INTO {t} ({col_sql}) VALUES ({placeholders})",
                        [[r[c] for c in cols] for r in rows],
                    )
                s_rows = src_conn.execute("SELECT key, value FROM settings").fetchall()
                dst_conn.executemany(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    [
                        (r["key"], r["value"])
                        for r in s_rows
                        if r["key"] not in SENSITIVE_SETTINGS_KEYS
                    ],
                )
            dst_conn.execute("PRAGMA foreign_keys = ON;")
            dst_conn.commit()
        finally:
            dst_conn.close()
    else:
        src_path = get_db_path()
        src_conn = sqlite3.connect(str(src_path))
        dst_conn = sqlite3.connect(str(tmp_path))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

    def cleanup():
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass

    return FileResponse(
        path=str(tmp_path),
        media_type="application/octet-stream",
        filename="fitpantry-app.db",
        background=BackgroundTask(cleanup),
    )
