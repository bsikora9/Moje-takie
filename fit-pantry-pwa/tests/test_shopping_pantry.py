from __future__ import annotations


def _find_product_id(client, needle: str) -> int:
    items = client.get("/api/products", params={"q": needle}).json()
    assert items
    return items[0]["id"]


def test_shopping_aggregation_cook_multiplier_leftovers_and_pantry_subtraction(client):
    chicken_id = _find_product_id(client, "Pierś z kurczaka")
    olive_id = _find_product_id(client, "Oliwa z oliwek")

    # Olive oil is always in stock; chicken has 150 g in pantry
    client.post("/api/pantry", json={"product_id": olive_id, "quantity_grams": 0, "always_in_stock": True})
    client.post("/api/pantry", json={"product_id": chicken_id, "quantity_grams": 150})

    # Day 1: 200 g chicken x1 + 10 g olive oil
    client.post(
        "/api/meals",
        json={
            "log_date": "2026-06-01",
            "meal_slot": "Obiad",
            "entry_type": "product",
            "product_id": chicken_id,
            "grams": 200,
            "cook_servings": 1,
            "eat_servings": 1,
            "deduct_from_pantry": False,
        },
    )
    client.post(
        "/api/meals",
        json={
            "log_date": "2026-06-01",
            "meal_slot": "Obiad",
            "entry_type": "product",
            "product_id": olive_id,
            "grams": 10,
            "cook_servings": 1,
            "eat_servings": 1,
            "deduct_from_pantry": False,
        },
    )
    # Day 2: 150 g chicken cooked x2 (= 300 g needed)
    client.post(
        "/api/meals",
        json={
            "log_date": "2026-06-02",
            "meal_slot": "Obiad",
            "entry_type": "product",
            "product_id": chicken_id,
            "grams": 150,
            "cook_servings": 2,
            "eat_servings": 1,
            "deduct_from_pantry": False,
        },
    )
    # Day 2 leftover: 200 g chicken with cook_servings=0 -> must NOT be added to shopping list!
    client.post(
        "/api/meals",
        json={
            "log_date": "2026-06-02",
            "meal_slot": "Kolacja",
            "entry_type": "product",
            "product_id": chicken_id,
            "grams": 200,
            "cook_servings": 0,
            "eat_servings": 1,
            "deduct_from_pantry": False,
        },
    )

    # Without subtracting pantry: 200 + 300 = 500 g chicken + 10 g olive oil
    gen_raw = client.post(
        "/api/shopping/generate",
        json={"date_from": "2026-06-01", "date_to": "2026-06-02", "subtract_pantry": False, "replace_existing": True},
    ).json()
    by_pid_raw = {i["product_id"]: i["quantity_grams"] for i in gen_raw["items"]}
    assert by_pid_raw[chicken_id] == 500.0
    assert by_pid_raw[olive_id] == 10.0

    # With subtracting pantry: chicken = 500 - 150 = 350 g, olive oil skipped (always_in_stock)
    gen_sub = client.post(
        "/api/shopping/generate",
        json={"date_from": "2026-06-01", "date_to": "2026-06-02", "subtract_pantry": True, "replace_existing": True},
    ).json()
    by_pid_sub = {i["product_id"]: i["quantity_grams"] for i in gen_sub["items"]}
    assert by_pid_sub[chicken_id] == 350.0
    assert olive_id not in by_pid_sub

    # Check item and move to pantry -> pantry chicken becomes 150 + 350 = 500 g, shopping list cleared
    item_id = gen_sub["items"][0]["id"]
    client.patch(f"/api/shopping/{item_id}", json={"is_checked": True})
    move_res = client.post("/api/shopping/move-checked-to-pantry").json()
    assert move_res["moved_to_pantry"] == 1
    assert move_res["cleared_items"] == 1

    pantry = {p["product_id"]: p for p in client.get("/api/pantry").json()}
    assert pantry[chicken_id]["quantity_grams"] == 500.0
    assert client.get("/api/shopping").json() == []


def test_pantry_deduction_never_below_zero_and_respects_always_in_stock(client):
    oats_id = _find_product_id(client, "Płatki owsiane")
    olive_id = _find_product_id(client, "Oliwa z oliwek")

    client.post("/api/pantry", json={"product_id": oats_id, "quantity_grams": 40})
    client.post("/api/pantry", json={"product_id": olive_id, "quantity_grams": 0, "always_in_stock": True})

    # Log 100 g oats (only 40 g in pantry) -> clamps at 0 g
    m1 = client.post(
        "/api/meals",
        json={
            "log_date": "2026-06-03",
            "meal_slot": "Śniadanie",
            "entry_type": "product",
            "product_id": oats_id,
            "grams": 100,
            "cook_servings": 1,
            "eat_servings": 1,
            "deduct_from_pantry": True,
        },
    ).json()
    # Log 15 g olive oil (always_in_stock) -> remains untouched
    client.post(
        "/api/meals",
        json={
            "log_date": "2026-06-03",
            "meal_slot": "Obiad",
            "entry_type": "product",
            "product_id": olive_id,
            "grams": 15,
            "cook_servings": 1,
            "eat_servings": 1,
            "deduct_from_pantry": True,
        },
    )

    pantry = {p["product_id"]: p for p in client.get("/api/pantry").json()}
    assert pantry[oats_id]["quantity_grams"] == 0.0
    assert pantry[olive_id]["always_in_stock"] == 1
    assert pantry[olive_id]["quantity_grams"] == 0.0

    # Deleting m1 restores only the 40 g actually deducted (not 100 g!)
    client.delete(f"/api/meals/{m1['id']}")
    pantry2 = {p["product_id"]: p for p in client.get("/api/pantry").json()}
    assert pantry2[oats_id]["quantity_grams"] == 40.0
