from __future__ import annotations

import base64
import json
import sqlite3
import httpx
import pytest
from fastapi.testclient import TestClient

from app.turso_adapter import TursoConnection


def _make_mock_turso_transport():
    """
    In-memory SQLite server speaking Turso's Hrana HTTP v2 (/v2/pipeline) protocol.
    Used to verify the entire FastAPI app against TursoConnection without network.
    """
    mem = sqlite3.connect(":memory:", check_same_thread=False)

    def decode_arg(arg: dict):
        t = arg.get("type")
        if t == "null":
            return None
        if t == "integer":
            return int(arg["value"])
        if t == "float":
            return float(arg["value"])
        if t == "text":
            return str(arg["value"])
        if t == "blob":
            return base64.b64decode(arg["base64"])
        return arg.get("value")

    def encode_cell(val):
        if val is None:
            return {"type": "null"}
        if isinstance(val, int):
            return {"type": "integer", "value": str(val)}
        if isinstance(val, float):
            return {"type": "float", "value": val}
        if isinstance(val, bytes):
            return {"type": "blob", "base64": base64.b64encode(val).decode("ascii")}
        return {"type": "text", "value": str(val)}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/pipeline"
        assert request.headers.get("Authorization") == "Bearer test-turso-token"
        body = json.loads(request.content.decode("utf-8"))
        results = []
        for req in body.get("requests", []):
            rtype = req.get("type")
            if rtype == "close":
                results.append({"type": "ok", "response": {"type": "close"}})
                continue
            stmt = req["stmt"]
            sql = stmt["sql"]
            args = [decode_arg(a) for a in stmt.get("args", [])]
            try:
                cur = mem.execute(sql, args)
                cols = [{"name": d[0]} for d in (cur.description or [])]
                rows = [[encode_cell(v) for v in row] for row in cur.fetchall()]
                lid = str(cur.lastrowid) if cur.lastrowid else None
                rc = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
                results.append(
                    {
                        "type": "ok",
                        "response": {
                            "type": "execute",
                            "result": {
                                "cols": cols,
                                "rows": rows,
                                "affected_row_count": rc,
                                "last_insert_rowid": lid,
                            },
                        },
                    }
                )
            except Exception as exc:
                results.append({"type": "error", "error": {"message": str(exc)}})
        mem.commit()
        return httpx.Response(200, json={"baton": "mock-baton-1", "base_url": None, "results": results})

    return httpx.MockTransport(handler), mem


def test_full_app_flow_through_turso_hrana_v2_adapter(monkeypatch: pytest.MonkeyPatch):
    transport, mem = _make_mock_turso_transport()
    shared_http = httpx.Client(
        transport=transport,
        headers={
            "Authorization": "Bearer test-turso-token",
            "Content-Type": "application/json",
        },
    )

    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://fitpantry-test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "test-turso-token")
    monkeypatch.setenv("APP_PIN", "9876")

    import app.database as db_mod

    orig_connect = db_mod.connect_db

    def patched_connect(db_path=None):
        if db_path is None:
            return TursoConnection(
                database_url="libsql://fitpantry-test.turso.io",
                auth_token="test-turso-token",
                http_client=shared_http,
            )
        return orig_connect(db_path)

    monkeypatch.setattr(db_mod, "connect_db", patched_connect)

    from app.main import app

    with TestClient(app) as tc:
        # Health confirms Turso mode
        h = tc.get("/api/health").json()
        assert h == {"status": "ok", "storage": "turso"}

        # APP_PIN enforced on startup
        assert tc.get("/api/products").status_code == 401
        ver = tc.post("/api/auth/verify", json={"pin": "9876"})
        assert ver.status_code == 200
        headers = {"X-Pin-Token": ver.json()["token"]}

        # Seeded 177 products loaded via batched executemany
        prods = tc.get("/api/products", params={"limit": 300}, headers=headers).json()
        assert len(prods) >= 150

        # Create pantry item, log meal, verify deduction & export-db SQLite snapshot
        skyr = next(p for p in prods if "Skyr naturalny" in p["name"])
        tc.post("/api/pantry", json={"product_id": skyr["id"], "quantity_grams": 300}, headers=headers)
        meal = tc.post(
            "/api/meals",
            json={
                "log_date": "2026-08-01",
                "meal_slot": "Śniadanie",
                "entry_type": "product",
                "product_id": skyr["id"],
                "grams": 150,
                "cook_servings": 1,
                "eat_servings": 1,
                "deduct_from_pantry": True,
            },
            headers=headers,
        ).json()
        assert meal["kcal"] == 96.0

        pantry = tc.get("/api/pantry", headers=headers).json()
        assert pantry[0]["quantity_grams"] == 150.0

        # export-db synthesizes a valid SQLite file from Turso
        db_export = tc.get("/api/settings/export-db", headers=headers)
        assert db_export.status_code == 200
        assert db_export.content.startswith(b"SQLite format 3")

    shared_http.close()
    mem.close()
