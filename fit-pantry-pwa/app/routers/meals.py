from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_setting, require_pin_auth
from app.database import db_session
from app.schemas import CopyMealsRequest, MealLogCreate, SupplementCreate, SupplementToggle
from app.services.macro_calc import calc_product_macros, calc_recipe_macros_per_serving, round1, scale_macros

router = APIRouter(prefix="/api/meals", tags=["meals"], dependencies=[Depends(require_pin_auth)])


def _deduct_from_pantry(conn: sqlite3.Connection, product_id: int | None, grams_needed: float) -> float:
    """
    Deducts grams_needed from pantry_items if present and not always_in_stock.
    Never drops below 0 g. Returns exact grams deducted so deletion can restore them.
    """
    if product_id is None or grams_needed <= 0:
        return 0.0
    row = conn.execute(
        "SELECT id, quantity_grams, always_in_stock FROM pantry_items WHERE product_id = ?",
        (product_id,),
    ).fetchone()
    if not row or int(row["always_in_stock"]) == 1:
        return 0.0

    current = float(row["quantity_grams"])
    if current <= 0:
        return 0.0
    deducted = round1(min(current, grams_needed))
    remaining = round1(max(0.0, current - deducted))
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE pantry_items SET quantity_grams = ?, updated_at = ? WHERE id = ?",
        (remaining, now, row["id"]),
    )
    return deducted


def _restore_to_pantry(conn: sqlite3.Connection, product_id: int | None, grams: float) -> None:
    if product_id is None or grams <= 0:
        return
    prod = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
    if not prod:
        return
    now = datetime.now(timezone.utc).isoformat()
    row = conn.execute(
        "SELECT id, quantity_grams, always_in_stock FROM pantry_items WHERE product_id = ?",
        (product_id,),
    ).fetchone()
    if row:
        if int(row["always_in_stock"]) == 1:
            return
        new_qty = round1(float(row["quantity_grams"]) + grams)
        conn.execute(
            "UPDATE pantry_items SET quantity_grams = ?, updated_at = ? WHERE id = ?",
            (new_qty, now, row["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO pantry_items (product_id, quantity_grams, always_in_stock, use_soon, updated_at)
            VALUES (?, ?, 0, 0, ?)
            """,
            (product_id, round1(grams), now),
        )


def _hydrate_meal(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    d = dict(row)
    items = conn.execute(
        "SELECT * FROM meal_log_items WHERE meal_log_id = ? ORDER BY id ASC",
        (row["id"],),
    ).fetchall()
    d["items"] = [dict(i) for i in items]
    return d


@router.get("/day")
def get_day_summary(log_date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$")):
    with db_session() as conn:
        meals = conn.execute(
            "SELECT * FROM meal_logs WHERE log_date = ? ORDER BY id ASC",
            (log_date,),
        ).fetchall()
        hydrated = [_hydrate_meal(conn, m) for m in meals]

        eaten = {
            "kcal": round1(sum(float(m["kcal"]) for m in hydrated)),
            "protein": round1(sum(float(m["protein"]) for m in hydrated)),
            "fat": round1(sum(float(m["fat"]) for m in hydrated)),
            "carbs": round1(sum(float(m["carbs"]) for m in hydrated)),
        }
        targets = {
            "kcal": float(get_setting(conn, "target_kcal", "2600")),
            "protein": float(get_setting(conn, "target_protein", "170")),
            "fat": float(get_setting(conn, "target_fat", "75")),
            "carbs": float(get_setting(conn, "target_carbs", "310")),
        }
        remaining = {
            k: round1(targets[k] - eaten[k]) for k in ("kcal", "protein", "fat", "carbs")
        }

        supplements = conn.execute(
            """
            SELECT s.id, s.name, s.dose,
                   COALESCE(sl.taken, 0) AS taken
            FROM supplements s
            LEFT JOIN supplement_logs sl
              ON sl.supplement_id = s.id AND sl.log_date = ?
            WHERE s.active = 1
            ORDER BY s.sort_order ASC, s.id ASC
            """,
            (log_date,),
        ).fetchall()

        return {
            "log_date": log_date,
            "targets": targets,
            "eaten": eaten,
            "remaining": remaining,
            "meals": hydrated,
            "supplements": [
                {"id": r["id"], "name": r["name"], "dose": r["dose"], "taken": bool(r["taken"])}
                for r in supplements
            ],
        }


@router.post("", status_code=201)
def create_meal_log(payload: MealLogCreate):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        # Respect cook_servings = 0 (leftovers / meal prep): never deduct from pantry
        should_deduct = bool(payload.deduct_from_pantry and payload.cook_servings > 0)
        items_to_save: list[dict] = []

        if payload.entry_type == "product":
            if not payload.product_id or not payload.grams:
                raise HTTPException(status_code=400, detail="Wymagany product_id i grams")
            prod = conn.execute("SELECT * FROM products WHERE id = ?", (payload.product_id,)).fetchone()
            if not prod:
                raise HTTPException(status_code=404, detail="Produkt nie istnieje")
            per_serv_macros = calc_product_macros(prod, payload.grams)
            eaten_macros = scale_macros(per_serv_macros, payload.eat_servings)
            name = payload.custom_name or prod["name"]
            deducted_g = (
                _deduct_from_pantry(conn, prod["id"], float(payload.grams) * float(payload.cook_servings))
                if should_deduct
                else 0.0
            )
            items_to_save.append(
                {
                    "product_id": prod["id"],
                    "name": prod["name"],
                    "grams_per_serving": round1(payload.grams),
                    "deducted_grams": deducted_g,
                }
            )
            conn.execute("UPDATE products SET last_used_at = ? WHERE id = ?", (now, prod["id"]))

        elif payload.entry_type == "recipe":
            if not payload.recipe_id:
                raise HTTPException(status_code=400, detail="Wymagany recipe_id")
            rec = conn.execute("SELECT * FROM recipes WHERE id = ?", (payload.recipe_id,)).fetchone()
            if not rec:
                raise HTTPException(status_code=404, detail="Przepis nie istnieje")
            ings = conn.execute(
                """
                SELECT ri.product_id, ri.grams, p.name, p.kcal_per_100g, p.protein_per_100g,
                       p.fat_per_100g, p.carbs_per_100g
                FROM recipe_ingredients ri
                JOIN products p ON p.id = ri.product_id
                WHERE ri.recipe_id = ?
                """,
                (rec["id"],),
            ).fetchall()
            if not ings:
                raise HTTPException(status_code=400, detail="Przepis nie ma składników")
            base_serv = float(rec["base_servings"] or 1.0)
            per_serv_macros = calc_recipe_macros_per_serving([dict(i) for i in ings], base_serv)
            eaten_macros = scale_macros(per_serv_macros, payload.eat_servings)
            name = payload.custom_name or rec["name"]
            for ing in ings:
                g_per_serv = round1(float(ing["grams"]) / base_serv)
                deducted_g = (
                    _deduct_from_pantry(conn, ing["product_id"], g_per_serv * float(payload.cook_servings))
                    if should_deduct
                    else 0.0
                )
                items_to_save.append(
                    {
                        "product_id": ing["product_id"],
                        "name": ing["name"],
                        "grams_per_serving": g_per_serv,
                        "deducted_grams": deducted_g,
                    }
                )
                conn.execute("UPDATE products SET last_used_at = ? WHERE id = ?", (now, ing["product_id"]))

        else:  # custom_plate (from plate solver or AI Chef)
            if not payload.items:
                raise HTTPException(status_code=400, detail="Brak składników dla kompozycji")
            per_serv = {"kcal": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}
            for item in payload.items:
                if item.product_id is not None:
                    prod = conn.execute("SELECT * FROM products WHERE id = ?", (item.product_id,)).fetchone()
                else:
                    prod = None
                if prod:
                    m = calc_product_macros(prod, item.grams)
                    item_name = prod["name"]
                    pid = prod["id"]
                    conn.execute("UPDATE products SET last_used_at = ? WHERE id = ?", (now, pid))
                else:
                    m = {
                        "kcal": float(item.kcal or 0),
                        "protein": float(item.protein or 0),
                        "fat": float(item.fat or 0),
                        "carbs": float(item.carbs or 0),
                    }
                    item_name = item.name
                    pid = None
                for k in per_serv:
                    per_serv[k] += m[k]
                deducted_g = (
                    _deduct_from_pantry(conn, pid, float(item.grams) * float(payload.cook_servings))
                    if should_deduct and pid is not None
                    else 0.0
                )
                items_to_save.append(
                    {
                        "product_id": pid,
                        "name": item_name,
                        "grams_per_serving": round1(item.grams),
                        "deducted_grams": deducted_g,
                    }
                )
            eaten_macros = scale_macros(per_serv, payload.eat_servings)
            name = payload.custom_name or "Kompozycja z lodówki"

        any_deducted = 1 if any(i["deducted_grams"] > 0 for i in items_to_save) else 0

        cur = conn.execute(
            """
            INSERT INTO meal_logs (
                log_date, meal_slot, entry_type, product_id, recipe_id, custom_name,
                grams, cook_servings, eat_servings, kcal, protein, fat, carbs,
                deducted_from_pantry, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.log_date,
                payload.meal_slot,
                payload.entry_type,
                payload.product_id,
                payload.recipe_id,
                name,
                payload.grams,
                payload.cook_servings,
                payload.eat_servings,
                eaten_macros["kcal"],
                eaten_macros["protein"],
                eaten_macros["fat"],
                eaten_macros["carbs"],
                any_deducted,
                now,
            ),
        )
        meal_id = cur.lastrowid
        conn.executemany(
            """
            INSERT INTO meal_log_items (meal_log_id, product_id, name, grams_per_serving, deducted_grams)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (meal_id, i["product_id"], i["name"], i["grams_per_serving"], i["deducted_grams"])
                for i in items_to_save
            ],
        )

        row = conn.execute("SELECT * FROM meal_logs WHERE id = ?", (meal_id,)).fetchone()
        return _hydrate_meal(conn, row)


@router.delete("/{meal_id}")
def delete_meal_log(meal_id: int):
    with db_session() as conn:
        meal = conn.execute("SELECT * FROM meal_logs WHERE id = ?", (meal_id,)).fetchone()
        if not meal:
            raise HTTPException(status_code=404, detail="Wpis nie istnieje")

        restored_count = 0
        if int(meal["deducted_from_pantry"]) == 1:
            items = conn.execute(
                "SELECT product_id, deducted_grams FROM meal_log_items WHERE meal_log_id = ?",
                (meal_id,),
            ).fetchall()
            for it in items:
                if it["product_id"] is not None and float(it["deducted_grams"]) > 0:
                    _restore_to_pantry(conn, int(it["product_id"]), float(it["deducted_grams"]))
                    restored_count += 1

        conn.execute("DELETE FROM meal_logs WHERE id = ?", (meal_id,))
        return {"deleted": True, "id": meal_id, "restored_pantry_items": restored_count}


@router.post("/copy")
def copy_meals(payload: CopyMealsRequest):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        if payload.meal_log_id is not None:
            sources = conn.execute(
                "SELECT * FROM meal_logs WHERE id = ?",
                (payload.meal_log_id,),
            ).fetchall()
        else:
            sources = conn.execute(
                "SELECT * FROM meal_logs WHERE log_date = ? ORDER BY id ASC",
                (payload.source_date,),
            ).fetchall()

        if not sources:
            return {"copied": 0}

        copied = 0
        for src in sources:
            src_items = conn.execute(
                "SELECT * FROM meal_log_items WHERE meal_log_id = ?",
                (src["id"],),
            ).fetchall()
            should_deduct = bool(payload.deduct_from_pantry and float(src["cook_servings"]) > 0)
            new_items = []
            for it in src_items:
                ded = (
                    _deduct_from_pantry(conn, it["product_id"], float(it["grams_per_serving"]) * float(src["cook_servings"]))
                    if should_deduct and it["product_id"] is not None
                    else 0.0
                )
                new_items.append((it["product_id"], it["name"], it["grams_per_serving"], ded))

            any_ded = 1 if any(x[3] > 0 for x in new_items) else 0
            cur = conn.execute(
                """
                INSERT INTO meal_logs (
                    log_date, meal_slot, entry_type, product_id, recipe_id, custom_name,
                    grams, cook_servings, eat_servings, kcal, protein, fat, carbs,
                    deducted_from_pantry, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.target_date,
                    src["meal_slot"],
                    src["entry_type"],
                    src["product_id"],
                    src["recipe_id"],
                    src["custom_name"],
                    src["grams"],
                    src["cook_servings"],
                    src["eat_servings"],
                    src["kcal"],
                    src["protein"],
                    src["fat"],
                    src["carbs"],
                    any_ded,
                    now,
                ),
            )
            new_id = cur.lastrowid
            conn.executemany(
                """
                INSERT INTO meal_log_items (meal_log_id, product_id, name, grams_per_serving, deducted_grams)
                VALUES (?, ?, ?, ?, ?)
                """,
                [(new_id, a, b, c, d) for (a, b, c, d) in new_items],
            )
            copied += 1

        return {"copied": copied}


# === Supplements ===
@router.get("/supplements")
def list_supplements():
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM supplements WHERE active = 1 ORDER BY sort_order ASC, id ASC"
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/supplements", status_code=201)
def create_supplement(payload: SupplementCreate):
    with db_session() as conn:
        max_ord = conn.execute("SELECT COALESCE(MAX(sort_order), 0) FROM supplements").fetchone()[0]
        cur = conn.execute(
            "INSERT INTO supplements (name, dose, active, sort_order) VALUES (?, ?, 1, ?)",
            (payload.name.strip(), payload.dose.strip(), max_ord + 1),
        )
        row = conn.execute("SELECT * FROM supplements WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@router.delete("/supplements/{supplement_id}")
def delete_supplement(supplement_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM supplements WHERE id = ?", (supplement_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Suplement nie istnieje")
        return {"deleted": True}


@router.post("/supplements/{supplement_id}/toggle")
def toggle_supplement(supplement_id: int, payload: SupplementToggle):
    with db_session() as conn:
        sup = conn.execute("SELECT id FROM supplements WHERE id = ?", (supplement_id,)).fetchone()
        if not sup:
            raise HTTPException(status_code=404, detail="Suplement nie istnieje")
        if payload.taken:
            conn.execute(
                """
                INSERT INTO supplement_logs (supplement_id, log_date, taken)
                VALUES (?, ?, 1)
                ON CONFLICT(supplement_id, log_date) DO UPDATE SET taken = 1
                """,
                (supplement_id, payload.log_date),
            )
        else:
            conn.execute(
                "DELETE FROM supplement_logs WHERE supplement_id = ? AND log_date = ?",
                (supplement_id, payload.log_date),
            )
        return {"supplement_id": supplement_id, "log_date": payload.log_date, "taken": payload.taken}
