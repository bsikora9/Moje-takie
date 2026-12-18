from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import require_pin_auth
from app.database import db_session
from app.schemas import ProductCreate, ProductUpdate
from app.services.openfoodfacts import search_openfoodfacts

router = APIRouter(prefix="/api/products", tags=["products"], dependencies=[Depends(require_pin_auth)])


@router.get("")
def list_products(
    q: str = Query(default=""),
    category: str = Query(default=""),
    recent_only: bool = Query(default=False),
    limit: int = Query(default=250, ge=1, le=500),
):
    with db_session() as conn:
        sql = """
            SELECT p.*,
                   CASE WHEN pi.id IS NOT NULL THEN 1 ELSE 0 END AS in_pantry,
                   COALESCE(pi.quantity_grams, 0) AS pantry_grams,
                   COALESCE(pi.always_in_stock, 0) AS pantry_always
            FROM products p
            LEFT JOIN pantry_items pi ON pi.product_id = p.id
            WHERE 1=1
        """
        params: list = []
        if q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (LOWER(p.name) LIKE LOWER(?) OR p.ean = ?)"
            params.extend([like, q.strip()])
        if category.strip():
            sql += " AND p.category = ?"
            params.append(category.strip())
        if recent_only:
            sql += " AND p.last_used_at IS NOT NULL ORDER BY p.last_used_at DESC LIMIT ?"
            params.append(min(limit, 20))
        else:
            sql += " ORDER BY (p.last_used_at IS NULL) ASC, p.last_used_at DESC, p.name ASC LIMIT ?"
            params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


@router.get("/openfoodfacts/search")
async def off_search(q: str = Query(default=""), ean: str = Query(default="")):
    if not q.strip() and not ean.strip():
        return {"results": []}
    try:
        results = await search_openfoodfacts(query=q, ean=ean)
        return {"results": results}
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Nie udało się połączyć z Open Food Facts: {exc}",
        )


@router.post("", status_code=201)
def create_product(payload: ProductCreate):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO products (
                name, category, kcal_per_100g, protein_per_100g, fat_per_100g, carbs_per_100g,
                macro_role, unit_name, unit_grams, ean, source, last_used_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                payload.name.strip(),
                payload.category,
                payload.kcal_per_100g,
                payload.protein_per_100g,
                payload.fat_per_100g,
                payload.carbs_per_100g,
                payload.macro_role,
                payload.unit_name.strip() if payload.unit_name else None,
                payload.unit_grams,
                payload.ean.strip() if payload.ean else None,
                payload.source,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.put("/{product_id}")
def update_product(product_id: int, payload: ProductUpdate):
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Produkt nie istnieje")

        data = payload.model_dump(exclude_unset=True)
        if not data:
            return dict(existing)

        if "name" in data and data["name"]:
            data["name"] = data["name"].strip()
        if "unit_name" in data and data["unit_name"] is not None:
            data["unit_name"] = data["unit_name"].strip() or None
        if "ean" in data and data["ean"] is not None:
            data["ean"] = data["ean"].strip() or None

        sets = ", ".join(f"{k} = ?" for k in data.keys())
        vals = list(data.values()) + [product_id]
        conn.execute(f"UPDATE products SET {sets} WHERE id = ?", vals)
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return dict(row)


@router.delete("/{product_id}")
def delete_product(product_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Produkt nie istnieje")
        return {"deleted": True, "id": product_id}
