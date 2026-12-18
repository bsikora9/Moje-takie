from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_pin_auth
from app.database import db_session
from app.schemas import PantryAdjust, PantryUpsert
from app.services.shopping_service import CATEGORY_ORDER

router = APIRouter(prefix="/api/pantry", tags=["pantry"], dependencies=[Depends(require_pin_auth)])


def _fetch_pantry_item(conn, pantry_id: int) -> dict:
    row = conn.execute(
        """
        SELECT pi.*, p.name, p.category, p.kcal_per_100g, p.protein_per_100g,
               p.fat_per_100g, p.carbs_per_100g, p.macro_role, p.unit_name, p.unit_grams
        FROM pantry_items pi
        JOIN products p ON p.id = pi.product_id
        WHERE pi.id = ?
        """,
        (pantry_id,),
    ).fetchone()
    return dict(row)


@router.get("")
def list_pantry():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT pi.*, p.name, p.category, p.kcal_per_100g, p.protein_per_100g,
                   p.fat_per_100g, p.carbs_per_100g, p.macro_role, p.unit_name, p.unit_grams
            FROM pantry_items pi
            JOIN products p ON p.id = pi.product_id
            """
        ).fetchall()
        items = [dict(r) for r in rows]
        cat_rank = {c: idx for idx, c in enumerate(CATEGORY_ORDER)}
        items.sort(key=lambda x: (-int(x["use_soon"]), cat_rank.get(x["category"], 99), x["name"].lower()))
        return items


@router.post("", status_code=201)
def upsert_pantry_item(payload: PantryUpsert):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        prod = conn.execute("SELECT id FROM products WHERE id = ?", (payload.product_id,)).fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Produkt nie istnieje")

        existing = conn.execute(
            "SELECT * FROM pantry_items WHERE product_id = ?",
            (payload.product_id,),
        ).fetchone()
        if existing:
            new_qty = (
                float(existing["quantity_grams"])
                if payload.always_in_stock
                else round(float(existing["quantity_grams"]) + float(payload.quantity_grams), 1)
            )
            conn.execute(
                """
                UPDATE pantry_items
                SET quantity_grams = ?, always_in_stock = ?, use_soon = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_qty, int(payload.always_in_stock), int(payload.use_soon), now, existing["id"]),
            )
            return _fetch_pantry_item(conn, existing["id"])

        cur = conn.execute(
            """
            INSERT INTO pantry_items (product_id, quantity_grams, always_in_stock, use_soon, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.product_id,
                round(float(payload.quantity_grams), 1),
                int(payload.always_in_stock),
                int(payload.use_soon),
                now,
            ),
        )
        return _fetch_pantry_item(conn, cur.lastrowid)


@router.patch("/{pantry_id}")
def adjust_pantry_item(pantry_id: int, payload: PantryAdjust):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM pantry_items WHERE id = ?", (pantry_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Pozycja w lodówce nie istnieje")

        always = int(payload.always_in_stock) if payload.always_in_stock is not None else int(existing["always_in_stock"])
        use_soon = int(payload.use_soon) if payload.use_soon is not None else int(existing["use_soon"])
        qty = float(existing["quantity_grams"])

        if payload.quantity_grams is not None:
            qty = max(0.0, round(float(payload.quantity_grams), 1))
        elif payload.delta_grams is not None and always == 0:
            qty = max(0.0, round(qty + float(payload.delta_grams), 1))

        conn.execute(
            """
            UPDATE pantry_items
            SET quantity_grams = ?, always_in_stock = ?, use_soon = ?, updated_at = ?
            WHERE id = ?
            """,
            (qty, always, use_soon, now, pantry_id),
        )
        return _fetch_pantry_item(conn, pantry_id)


@router.delete("/{pantry_id}")
def delete_pantry_item(pantry_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM pantry_items WHERE id = ?", (pantry_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pozycja nie istnieje")
        return {"deleted": True, "id": pantry_id}
