from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

CATEGORY_ORDER = [
    "Warzywa i owoce",
    "Mięso i ryby",
    "Nabiał",
    "Pieczywo",
    "Produkty suche",
    "Tłuszcze i dodatki",
    "Inne",
]


def format_quantity_label(
    grams: float | None,
    unit_name: str | None = None,
    unit_grams: float | None = None,
) -> str:
    if grams is None:
        return "1 szt."
    g_round = round(grams)
    if unit_name and unit_grams and unit_grams > 0:
        units = grams / unit_grams
        if 0.4 <= units <= 30:
            units_str = f"{units:.1f}".rstrip("0").rstrip(".")
            return f"{g_round} g (~{units_str} {unit_name})"
    return f"{g_round} g"


def generate_shopping_list(
    conn: sqlite3.Connection,
    date_from: str,
    date_to: str,
    subtract_pantry: bool = True,
    replace_existing: bool = False,
) -> list[dict[str, Any]]:
    # Only include meals where cook_servings > 0 (respecting meal-prep leftovers with cook_servings = 0)
    meals = conn.execute(
        """
        SELECT id, entry_type, product_id, recipe_id, custom_name, grams, cook_servings
        FROM meal_logs
        WHERE log_date >= ? AND log_date <= ? AND cook_servings > 0
        """,
        (date_from, date_to),
    ).fetchall()

    aggregated: dict[tuple[str, Any], dict[str, Any]] = {}

    for meal in meals:
        cook_servings = float(meal["cook_servings"])
        if cook_servings <= 0:
            continue

        items = conn.execute(
            """
            SELECT mli.product_id, mli.name, mli.grams_per_serving,
                   p.name AS prod_name, p.category, p.unit_name, p.unit_grams
            FROM meal_log_items mli
            LEFT JOIN products p ON p.id = mli.product_id
            WHERE mli.meal_log_id = ?
            """,
            (meal["id"],),
        ).fetchall()

        if items:
            for item in items:
                needed = float(item["grams_per_serving"]) * cook_servings
                if needed <= 0:
                    continue
                if item["product_id"] is not None:
                    key = ("pid", int(item["product_id"]))
                    name = item["prod_name"] or item["name"]
                    category = item["category"] or "Inne"
                else:
                    key = ("name", item["name"].strip().lower())
                    name = item["name"]
                    category = "Inne"
                if key not in aggregated:
                    aggregated[key] = {
                        "product_id": item["product_id"],
                        "name": name,
                        "category": category,
                        "grams": 0.0,
                        "unit_name": item["unit_name"],
                        "unit_grams": item["unit_grams"],
                    }
                aggregated[key]["grams"] += needed
        elif meal["entry_type"] == "recipe" and meal["recipe_id"] is not None:
            r_row = conn.execute(
                "SELECT base_servings FROM recipes WHERE id = ?",
                (meal["recipe_id"],),
            ).fetchone()
            base_servings = float(r_row["base_servings"]) if r_row and r_row["base_servings"] else 1.0
            ings = conn.execute(
                """
                SELECT ri.product_id, ri.grams, p.name, p.category, p.unit_name, p.unit_grams
                FROM recipe_ingredients ri
                JOIN products p ON p.id = ri.product_id
                WHERE ri.recipe_id = ?
                """,
                (meal["recipe_id"],),
            ).fetchall()
            for ing in ings:
                needed = (float(ing["grams"]) / base_servings) * cook_servings
                key = ("pid", int(ing["product_id"]))
                if key not in aggregated:
                    aggregated[key] = {
                        "product_id": ing["product_id"],
                        "name": ing["name"],
                        "category": ing["category"],
                        "grams": 0.0,
                        "unit_name": ing["unit_name"],
                        "unit_grams": ing["unit_grams"],
                    }
                aggregated[key]["grams"] += needed
        elif meal["entry_type"] == "product" and meal["product_id"] is not None and meal["grams"]:
            prod = conn.execute(
                "SELECT id, name, category, unit_name, unit_grams FROM products WHERE id = ?",
                (meal["product_id"],),
            ).fetchone()
            if prod:
                needed = float(meal["grams"]) * cook_servings
                key = ("pid", int(prod["id"]))
                if key not in aggregated:
                    aggregated[key] = {
                        "product_id": prod["id"],
                        "name": prod["name"],
                        "category": prod["category"],
                        "grams": 0.0,
                        "unit_name": prod["unit_name"],
                        "unit_grams": prod["unit_grams"],
                    }
                aggregated[key]["grams"] += needed

    # Subtract pantry stock if requested
    pantry_map: dict[int, sqlite3.Row] = {}
    if subtract_pantry:
        for row in conn.execute(
            "SELECT product_id, quantity_grams, always_in_stock FROM pantry_items"
        ).fetchall():
            pantry_map[int(row["product_id"])] = row

    final_entries: list[dict[str, Any]] = []
    for entry in aggregated.values():
        needed = entry["grams"]
        pid = entry["product_id"]
        if subtract_pantry and pid is not None and int(pid) in pantry_map:
            p_row = pantry_map[int(pid)]
            if int(p_row["always_in_stock"]) == 1:
                continue
            needed = max(0.0, needed - float(p_row["quantity_grams"]))
        if needed >= 1.0:
            entry["grams"] = round(needed, 1)
            final_entries.append(entry)

    if replace_existing:
        conn.execute("DELETE FROM shopping_items WHERE is_checked = 0")

    now = datetime.now(timezone.utc).isoformat()
    for entry in final_entries:
        pid = entry["product_id"]
        existing = None
        if pid is not None:
            existing = conn.execute(
                "SELECT id, quantity_grams FROM shopping_items WHERE product_id = ? AND is_checked = 0",
                (pid,),
            ).fetchone()
        if existing:
            new_grams = round(float(existing["quantity_grams"] or 0.0) + entry["grams"], 1)
            label = format_quantity_label(new_grams, entry["unit_name"], entry["unit_grams"])
            conn.execute(
                "UPDATE shopping_items SET quantity_grams = ?, quantity_label = ? WHERE id = ?",
                (new_grams, label, existing["id"]),
            )
        else:
            label = format_quantity_label(entry["grams"], entry["unit_name"], entry["unit_grams"])
            conn.execute(
                """
                INSERT INTO shopping_items (product_id, name, category, quantity_grams, quantity_label, is_checked, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (pid, entry["name"], entry["category"], entry["grams"], label, now),
            )

    return get_shopping_items(conn)


def get_shopping_items(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT s.*, p.unit_name, p.unit_grams
        FROM shopping_items s
        LEFT JOIN products p ON p.id = s.product_id
        ORDER BY s.is_checked ASC, s.category ASC, s.name ASC
        """
    ).fetchall()
    result = [dict(r) for r in rows]
    cat_rank = {c: idx for idx, c in enumerate(CATEGORY_ORDER)}
    result.sort(key=lambda x: (int(x["is_checked"]), cat_rank.get(x["category"], 99), x["name"].lower()))
    return result


def move_checked_to_pantry(conn: sqlite3.Connection) -> dict[str, Any]:
    checked = conn.execute(
        "SELECT * FROM shopping_items WHERE is_checked = 1"
    ).fetchall()
    now = datetime.now(timezone.utc).isoformat()
    moved_to_pantry = 0
    cleared = 0

    for item in checked:
        cleared += 1
        pid = item["product_id"]
        qty = float(item["quantity_grams"] or 0.0)
        if pid is not None:
            existing = conn.execute(
                "SELECT id, quantity_grams, always_in_stock FROM pantry_items WHERE product_id = ?",
                (pid,),
            ).fetchone()
            add_grams = qty if qty > 0 else 100.0
            if existing:
                if int(existing["always_in_stock"]) == 0:
                    new_qty = round(float(existing["quantity_grams"]) + add_grams, 1)
                    conn.execute(
                        "UPDATE pantry_items SET quantity_grams = ?, updated_at = ? WHERE id = ?",
                        (new_qty, now, existing["id"]),
                    )
            else:
                conn.execute(
                    """
                    INSERT INTO pantry_items (product_id, quantity_grams, always_in_stock, use_soon, updated_at)
                    VALUES (?, ?, 0, 0, ?)
                    """,
                    (pid, round(add_grams, 1), now),
                )
            moved_to_pantry += 1

    conn.execute("DELETE FROM shopping_items WHERE is_checked = 1")
    return {"moved_to_pantry": moved_to_pantry, "cleared_items": cleared}
