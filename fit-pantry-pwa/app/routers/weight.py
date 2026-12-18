from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import require_pin_auth
from app.database import db_session
from app.schemas import WeightCreate
from app.services.weight_stats import compute_weight_series

router = APIRouter(prefix="/api/weight", tags=["weight"], dependencies=[Depends(require_pin_auth)])


@router.get("")
def get_weight_logs(range_days: str = Query(default="30")):
    days: int | None
    if range_days == "all":
        days = None
    else:
        try:
            days = max(7, int(range_days))
        except ValueError:
            days = 30

    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, log_date, weight_kg, notes FROM weight_logs ORDER BY log_date ASC"
        ).fetchall()
        return compute_weight_series([dict(r) for r in rows], days=days)


@router.post("", status_code=201)
def upsert_weight(payload: WeightCreate):
    w = round(float(payload.weight_kg), 1)
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO weight_logs (log_date, weight_kg, notes)
            VALUES (?, ?, ?)
            ON CONFLICT(log_date) DO UPDATE SET weight_kg = excluded.weight_kg, notes = excluded.notes
            """,
            (payload.log_date, w, payload.notes.strip()),
        )
        row = conn.execute("SELECT * FROM weight_logs WHERE log_date = ?", (payload.log_date,)).fetchone()
        return dict(row)


@router.delete("/{log_date}")
def delete_weight(log_date: str):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM weight_logs WHERE log_date = ?", (log_date,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Wpis wagi nie istnieje")
        return {"deleted": True}
