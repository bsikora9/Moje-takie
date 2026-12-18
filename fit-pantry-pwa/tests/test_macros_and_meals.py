from __future__ import annotations


def _find_product_id(client, needle: str) -> int:
    res = client.get("/api/products", params={"q": needle})
    assert res.status_code == 200
    items = res.json()
    assert items, f"Product not found: {needle}"
    return items[0]["id"]


def test_seed_has_at_least_150_products_and_pwa_root_files(client):
    res = client.get("/api/products", params={"limit": 500})
    assert res.status_code == 200
    products = res.json()
    assert len(products) >= 150

    sw = client.get("/sw.js")
    assert sw.status_code == 200
    assert sw.headers.get("service-worker-allowed") == "/"

    manifest = client.get("/manifest.json")
    assert manifest.status_code == 200
    assert manifest.json()["start_url"] == "/"


def test_macro_calc_portion_scaling_cook2_vs_eat1_and_restore_on_delete(client):
    chicken_id = _find_product_id(client, "Pierś z kurczaka")
    rice_id = _find_product_id(client, "Ryż biały basmati")

    # Stock pantry: 1000 g chicken, 500 g rice
    client.post("/api/pantry", json={"product_id": chicken_id, "quantity_grams": 1000})
    client.post("/api/pantry", json={"product_id": rice_id, "quantity_grams": 500})

    # Create 1-serving recipe: 200 g chicken + 100 g rice
    rec_res = client.post(
        "/api/recipes",
        json={
            "name": "Kurczak z ryżem",
            "base_servings": 1,
            "ingredients": [
                {"product_id": chicken_id, "grams": 200},
                {"product_id": rice_id, "grams": 100},
            ],
        },
    )
    assert rec_res.status_code == 201
    rec = rec_res.json()
    # Chicken 200g = 220 kcal, 46g P; Rice 100g = 352 kcal, 8.2g P -> total 572 kcal, 54.2g P
    assert rec["macros_per_serving"]["kcal"] == 572.0
    assert rec["macros_per_serving"]["protein"] == 54.2

    # Log meal: cook_servings=2, eat_servings=1, deduct_from_pantry=True
    log_res = client.post(
        "/api/meals",
        json={
            "log_date": "2026-05-10",
            "meal_slot": "Obiad",
            "entry_type": "recipe",
            "recipe_id": rec["id"],
            "cook_servings": 2,
            "eat_servings": 1,
            "deduct_from_pantry": True,
        },
    )
    assert log_res.status_code == 201
    meal = log_res.json()
    # Daily balance gets only 1 eaten serving
    assert meal["kcal"] == 572.0
    assert meal["protein"] == 54.2
    assert meal["cook_servings"] == 2.0
    assert meal["eat_servings"] == 1.0
    assert meal["deducted_from_pantry"] == 1

    # Pantry should have deducted 2 cooked servings: chicken 1000 - 400 = 600, rice 500 - 200 = 300
    pantry = {p["product_id"]: p["quantity_grams"] for p in client.get("/api/pantry").json()}
    assert pantry[chicken_id] == 600.0
    assert pantry[rice_id] == 300.0

    # Delete the meal -> pantry must restore exact deducted grams!
    del_res = client.delete(f"/api/meals/{meal['id']}")
    assert del_res.status_code == 200
    assert del_res.json()["restored_pantry_items"] == 2

    pantry_after = {p["product_id"]: p["quantity_grams"] for p in client.get("/api/pantry").json()}
    assert pantry_after[chicken_id] == 1000.0
    assert pantry_after[rice_id] == 500.0


def test_leftover_cook_zero_and_safe_product_delete_preserves_history(client):
    custom = client.post(
        "/api/products",
        json={
            "name": "Domowy batonik testowy",
            "category": "Inne",
            "kcal_per_100g": 400,
            "protein_per_100g": 20,
            "fat_per_100g": 10,
            "carbs_per_100g": 50,
            "macro_role": "mixed",
        },
    ).json()
    pid = custom["id"]
    client.post("/api/pantry", json={"product_id": pid, "quantity_grams": 300})

    # Leftover mode: cook_servings=0, eat_servings=1 -> counts macros, does NOT deduct pantry
    meal = client.post(
        "/api/meals",
        json={
            "log_date": "2026-05-11",
            "meal_slot": "Przekąska",
            "entry_type": "product",
            "product_id": pid,
            "grams": 50,
            "cook_servings": 0,
            "eat_servings": 1,
            "deduct_from_pantry": True,
        },
    ).json()
    assert meal["kcal"] == 200.0
    assert meal["deducted_from_pantry"] == 0

    pantry = {p["product_id"]: p["quantity_grams"] for p in client.get("/api/pantry").json()}
    assert pantry[pid] == 300.0

    # Delete product from DB -> meal history remains intact with ON DELETE SET NULL
    assert client.delete(f"/api/products/{pid}").status_code == 200
    day = client.get("/api/meals/day", params={"log_date": "2026-05-11"}).json()
    assert day["eaten"]["kcal"] == 200.0
    assert len(day["meals"]) == 1
    assert day["meals"][0]["custom_name"] == "Domowy batonik testowy"
    assert day["meals"][0]["product_id"] is None


def test_copy_yesterday_and_supplements_daily_reset(client):
    skyr_id = _find_product_id(client, "Skyr naturalny")
    client.post(
        "/api/meals",
        json={
            "log_date": "2026-05-12",
            "meal_slot": "Śniadanie",
            "entry_type": "product",
            "product_id": skyr_id,
            "grams": 150,
            "cook_servings": 1,
            "eat_servings": 1,
            "deduct_from_pantry": False,
        },
    )

    copy_res = client.post(
        "/api/meals/copy",
        json={"source_date": "2026-05-12", "target_date": "2026-05-13", "deduct_from_pantry": False},
    )
    assert copy_res.json()["copied"] == 1

    day13 = client.get("/api/meals/day", params={"log_date": "2026-05-13"}).json()
    assert day13["eaten"]["kcal"] == 96.0
    assert len(day13["supplements"]) >= 2

    # Mark first supplement taken on 2026-05-13; should remain false on 2026-05-14
    sup_id = day13["supplements"][0]["id"]
    client.post(f"/api/meals/supplements/{sup_id}/toggle", json={"log_date": "2026-05-13", "taken": True})

    d13_after = client.get("/api/meals/day", params={"log_date": "2026-05-13"}).json()
    d14_after = client.get("/api/meals/day", params={"log_date": "2026-05-14"}).json()
    assert d13_after["supplements"][0]["taken"] is True
    assert d14_after["supplements"][0]["taken"] is False
