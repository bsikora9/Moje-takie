from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_pin_auth
from app.database import db_session
from app.schemas import ShoppingGenerateRequest, ShoppingItemCreate, ShoppingItemUpdate
from app.services.shopping_service import (
    format_quantity_label,
    generate_shopping_list,
    get_shopping_items,
    move_checked_to_pantry,
)

router = APIRouter(prefix="/api/shopping", tags=["shopping"], dependencies=[Depends(require_pin_auth)])


@router.get("")
def list_shopping():
    with db_session() as conn:
        return get_shopping_items(conn)


@router.post("/generate")
def generate_shopping(payload: ShoppingGenerateRequest):
    with db_session() as conn:
        items = generate_shopping_list(
            conn=conn,
            date_from=payload.date_from,
            date_to=payload.date_to,
            subtract_pantry=payload.subtract_pantry,
            replace_existing=payload.replace_existing,
        )
        return {"items": items, "count": len(items)}


@router.post("", status_code=201)
def add_shopping_item(payload: ShoppingItemCreate):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        category = payload.category
        unit_name = None
        unit_grams = None
        if payload.product_id is not None:
            prod = conn.execute(
                "SELECT name, category, unit_name, unit_grams FROM products WHERE id = ?",
                (payload.product_id,),
            ).fetchone()
            if prod:
                category = prod["category"]
                unit_name = prod["unit_name"]
                unit_grams = prod["unit_grams"]

        label = payload.quantity_label
        if not label:
            label = format_quantity_label(payload.quantity_grams, unit_name, unit_grams)

        cur = conn.execute(
            """
            INSERT INTO shopping_items (product_id, name, category, quantity_grams, quantity_label, is_checked, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (
                payload.product_id,
                payload.name.strip(),
                category,
                payload.quantity_grams,
                label,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM shopping_items WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.patch("/{item_id}")
def update_shopping_item(item_id: int, payload: ShoppingItemUpdate):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM shopping_items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Pozycja nie istnieje")
        is_checked = int(payload.is_checked) if payload.is_checked is not None else int(row["is_checked"])
        qty_grams = payload.quantity_grams if payload.quantity_grams is not None else row["quantity_grams"]
        qty_label = payload.quantity_label if payload.quantity_label is not None else row["quantity_label"]
        conn.execute(
            "UPDATE shopping_items SET is_checked = ?, quantity_grams = ?, quantity_label = ? WHERE id = ?",
            (is_checked, qty_grams, qty_label, item_id),
        )
        updated = conn.execute("SELECT * FROM shopping_items WHERE id = ?", (item_id,)).fetchone()
        return dict(updated)


@router.delete("/{item_id}")
def delete_shopping_item(item_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM shopping_items WHERE id = ?", (item_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pozycja nie istnieje")
        return {"deleted": True}


@router.post("/move-checked-to-pantry")
def move_checked():
    with db_session() as conn:
        return move_checked_to_pantry(conn)


@router.delete("")
def clear_all_shopping():
    with db_session() as conn:
        conn.execute("DELETE FROM shopping_items")
        return {"cleared": True}
