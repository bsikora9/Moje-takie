from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from fastapi import Header, HTTPException

from app.database import db_session


def hash_pin(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        pin.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def enable_pin(conn: sqlite3.Connection, pin: str) -> str:
    salt = secrets.token_hex(16)
    hashed = hash_pin(pin, salt)
    token = secrets.token_urlsafe(32)
    set_setting(conn, "pin_enabled", "1")
    set_setting(conn, "pin_salt", salt)
    set_setting(conn, "pin_hash", hashed)
    set_setting(conn, "pin_token", token)
    return token


def disable_pin(conn: sqlite3.Connection) -> None:
    set_setting(conn, "pin_enabled", "0")
    set_setting(conn, "pin_salt", "")
    set_setting(conn, "pin_hash", "")
    set_setting(conn, "pin_token", "")


def verify_pin_and_get_token(conn: sqlite3.Connection, pin: str) -> str | None:
    enabled = get_setting(conn, "pin_enabled", "0") == "1"
    if not enabled:
        return ""
    salt = get_setting(conn, "pin_salt", "")
    stored_hash = get_setting(conn, "pin_hash", "")
    if not salt or not stored_hash:
        return None
    computed = hash_pin(pin, salt)
    if not hmac.compare_digest(computed, stored_hash):
        return None
    token = get_setting(conn, "pin_token", "")
    if not token:
        token = secrets.token_urlsafe(32)
        set_setting(conn, "pin_token", token)
    return token


def require_pin_auth(x_pin_token: str | None = Header(default=None, alias="X-Pin-Token")) -> None:
    with db_session() as conn:
        enabled = get_setting(conn, "pin_enabled", "0") == "1"
        if not enabled:
            return
        expected = get_setting(conn, "pin_token", "")
        if not expected or not x_pin_token or not hmac.compare_digest(x_pin_token, expected):
            raise HTTPException(status_code=401, detail="PIN required")
