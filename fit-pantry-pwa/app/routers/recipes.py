from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_pin_auth
from app.database import db_session
from app.schemas import RecipeCreate, RecipeUpdate
from app.services.macro_calc import calc_product_macros, calc_recipe_macros_per_serving, round1

router = APIRouter(prefix="/api/recipes", tags=["recipes"], dependencies=[Depends(require_pin_auth)])


def _hydrate_recipe(conn, rec_row) -> dict:
    ings = conn.execute(
        """
        SELECT ri.id, ri.product_id, ri.grams,
               p.name, p.category, p.kcal_per_100g, p.protein_per_100g,
               p.fat_per_100g, p.carbs_per_100g, p.unit_name, p.unit_grams
        FROM recipe_ingredients ri
        JOIN products p ON p.id = ri.product_id
        WHERE ri.recipe_id = ?
        ORDER BY ri.id ASC
        """,
        (rec_row["id"],),
    ).fetchall()
    base_servings = float(rec_row["base_servings"] or 1.0)
    per_serving = calc_recipe_macros_per_serving([dict(i) for i in ings], base_servings)
    ing_list = []
    for i in ings:
        d = dict(i)
        d["grams_per_serving"] = round1(float(i["grams"]) / base_servings)
        d["macros"] = calc_product_macros(i, float(i["grams"]))
        ing_list.append(d)
    return {
        "id": rec_row["id"],
        "name": rec_row["name"],
        "notes": rec_row["notes"],
        "base_servings": base_servings,
        "created_at": rec_row["created_at"],
        "macros_per_serving": per_serving,
        "ingredients": ing_list,
    }


@router.get("")
def list_recipes():
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM recipes ORDER BY name ASC").fetchall()
        return [_hydrate_recipe(conn, r) for r in rows]


@router.get("/{recipe_id}")
def get_recipe(recipe_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Przepis nie istnieje")
        return _hydrate_recipe(conn, row)


@router.post("", status_code=201)
def create_recipe(payload: RecipeCreate):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        for ing in payload.ingredients:
            exists = conn.execute("SELECT 1 FROM products WHERE id = ?", (ing.product_id,)).fetchone()
            if not exists:
                raise HTTPException(status_code=400, detail=f"Produkt {ing.product_id} nie istnieje")

        cur = conn.execute(
            "INSERT INTO recipes (name, notes, base_servings, created_at) VALUES (?, ?, ?, ?)",
            (payload.name.strip(), payload.notes.strip(), payload.base_servings, now),
        )
        rec_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, product_id, grams) VALUES (?, ?, ?)",
            [(rec_id, ing.product_id, ing.grams) for ing in payload.ingredients],
        )
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (rec_id,)).fetchone()
        return _hydrate_recipe(conn, row)


@router.put("/{recipe_id}")
def update_recipe(recipe_id: int, payload: RecipeUpdate):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Przepis nie istnieje")

        name = payload.name.strip() if payload.name is not None else row["name"]
        notes = payload.notes.strip() if payload.notes is not None else row["notes"]
        base_servings = payload.base_servings if payload.base_servings is not None else row["base_servings"]

        conn.execute(
            "UPDATE recipes SET name = ?, notes = ?, base_servings = ? WHERE id = ?",
            (name, notes, base_servings, recipe_id),
        )
        if payload.ingredients is not None:
            for ing in payload.ingredients:
                exists = conn.execute("SELECT 1 FROM products WHERE id = ?", (ing.product_id,)).fetchone()
                if not exists:
                    raise HTTPException(status_code=400, detail=f"Produkt {ing.product_id} nie istnieje")
            conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, product_id, grams) VALUES (?, ?, ?)",
                [(recipe_id, ing.product_id, ing.grams) for ing in payload.ingredients],
            )

        updated = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        return _hydrate_recipe(conn, updated)


@router.delete("/{recipe_id}")
def delete_recipe(recipe_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Przepis nie istnieje")
        return {"deleted": True, "id": recipe_id}
