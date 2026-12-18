from __future__ import annotations

import json
import sqlite3
from typing import Any
import httpx

from app.auth import get_setting
from app.services.macro_calc import calc_product_macros, round1


async def generate_ai_recipes(
    conn: sqlite3.Connection,
    target_kcal: float,
    target_protein: float,
    target_fat: float,
    target_carbs: float,
) -> list[dict[str, Any]]:
    api_key = get_setting(conn, "ai_api_key", "").strip()
    if not api_key:
        raise ValueError("Brak klucza API w Ustawieniach.")

    model = get_setting(conn, "ai_model", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    pantry_rows = conn.execute(
        """
        SELECT pi.product_id, pi.quantity_grams, pi.always_in_stock, pi.use_soon,
               p.name, p.kcal_per_100g, p.protein_per_100g, p.fat_per_100g, p.carbs_per_100g
        FROM pantry_items pi
        JOIN products p ON p.id = pi.product_id
        WHERE pi.always_in_stock = 1 OR pi.quantity_grams > 0
        ORDER BY pi.use_soon DESC, p.name ASC
        """
    ).fetchall()

    if not pantry_rows:
        raise ValueError("Lodówka jest pusta — dodaj najpierw produkty do lodówki.")

    pantry_by_id = {int(r["product_id"]): dict(r) for r in pantry_rows}
    pantry_payload = [
        {
            "product_id": int(r["product_id"]),
            "name": r["name"],
            "available_grams": "zawsze na stanie" if int(r["always_in_stock"]) == 1 else round1(r["quantity_grams"]),
            "use_soon": bool(r["use_soon"]),
            "kcal_100g": r["kcal_per_100g"],
            "p_100g": r["protein_per_100g"],
            "f_100g": r["fat_per_100g"],
            "c_100g": r["carbs_per_100g"],
        }
        for r in pantry_rows
    ]

    prompt = (
        "Jesteś doświadczonym szefem kuchni (w stylu Andy Cooks) i dietetykiem sportowym. "
        "Stwórz 2 lub 3 PRAWDZIWE, apetyczne, spójne kulinarnie przepisy po polsku "
        "WYŁĄCZNIE ze składników dostępnych w poniższej lodówce (nie przekraczaj available_grams). "
        "ZASADY KULINARNE (OBOWIĄZKOWE):\n"
        "- Nigdy nie twórz dziwnych, niesmacznych miksów (np. płatki owsiane z oliwą/cukinią, mięso z owocami na słodko itp.).\n"
        "- Dobieraj realistyczne proporcje na 1 normalny posiłek (np. suche zboża/ryż/płatki 60–110 g, oliwa 5–15 g, mięso 150–230 g).\n"
        "- Możesz zakładać podstawowe przyprawy z szafki (sól, pieprz, zioła, papryka, cynamon, woda) — nie dodawaj ich jako osobnych składników jeśli nie ma ich na liście.\n"
        "- Priorytetowo wykorzystaj składniki z use_soon=true.\n"
        "- Napisz konkretną, praktyczną instrukcję krok po kroku (kolejność na patelni, czas gotowania/smażenia, technika).\n"
        f"Cel na 1 posiłek: ~{round(target_kcal)} kcal, Białko ~{round(target_protein)} g, "
        f"Tłuszcze ~{round(target_fat)} g, Węglowodany ~{round(target_carbs)} g.\n"
        f"Lodówka (JSON): {json.dumps(pantry_payload, ensure_ascii=False)}\n"
        "Zwróć wyłącznie poprawny JSON zgodny ze schematem:\n"
        '{"recipes": [{"name": "Apetyczna nazwa realnego dania", "instructions": "1. Krok...\\n2. Krok...\\n3. Krok...", '
        '"ingredients": [{"product_id": 1, "grams": 180}]}]}'
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.4,
        },
    }

    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.post(url, params={"key": api_key}, json=body)
        resp.raise_for_status()
        data = resp.json()

    text = data["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(text)
    raw_recipes = parsed.get("recipes") if isinstance(parsed, dict) else parsed

    validated: list[dict[str, Any]] = []
    for rec in raw_recipes or []:
        ings_out = []
        totals = {"kcal": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}
        for ing in rec.get("ingredients") or []:
            pid = int(ing.get("product_id", 0))
            if pid not in pantry_by_id:
                continue
            prod = pantry_by_id[pid]
            grams = max(1.0, float(ing.get("grams", 0)))
            if int(prod["always_in_stock"]) == 0:
                grams = min(grams, float(prod["quantity_grams"]))
            grams = round1(grams)
            if grams <= 0:
                continue
            m = calc_product_macros(prod, grams)
            for k in totals:
                totals[k] += m[k]
            ings_out.append(
                {
                    "product_id": pid,
                    "name": prod["name"],
                    "grams": grams,
                    "macros": m,
                    "use_soon": bool(prod["use_soon"]),
                }
            )
        if ings_out:
            validated.append(
                {
                    "name": str(rec.get("name") or "Przepis AI")[:140],
                    "instructions": str(rec.get("instructions") or ""),
                    "ingredients": ings_out,
                    "macros": {k: round1(v) for k, v in totals.items()},
                }
            )
    return validated
