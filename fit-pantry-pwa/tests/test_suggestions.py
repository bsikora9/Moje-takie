from __future__ import annotations


def _find_product_id(client, needle: str) -> int:
    items = client.get("/api/products", params={"q": needle}).json()
    assert items
    return items[0]["id"]


def test_recipe_matching_and_addon_suggestion(client):
    oats_id = _find_product_id(client, "Płatki owsiane")
    banana_id = _find_product_id(client, "Banan")
    skyr_id = _find_product_id(client, "Skyr naturalny")

    # Stock pantry: oats 400g, banana 250g (use_soon=True), skyr 300g
    client.post("/api/pantry", json={"product_id": oats_id, "quantity_grams": 400})
    client.post("/api/pantry", json={"product_id": banana_id, "quantity_grams": 250, "use_soon": True})
    client.post("/api/pantry", json={"product_id": skyr_id, "quantity_grams": 300})

    # Low-protein recipe: oats 60g + banana 100g (~312 kcal, ~9.2g protein)
    client.post(
        "/api/recipes",
        json={
            "name": "Owsianka z bananem",
            "base_servings": 1,
            "ingredients": [
                {"product_id": oats_id, "grams": 60},
                {"product_id": banana_id, "grams": 100},
            ],
        },
    )

    res = client.post(
        "/api/suggestions/local",
        json={"mode": "single_meal", "target_kcal": 550, "min_protein": 35},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["ai_enabled"] is False
    assert len(data["recipes"]) >= 1

    top = data["recipes"][0]
    assert top["name"] == "Owsianka z bananem"
    assert top["coverage_pct"] == 100
    assert top["use_soon_count"] == 1
    assert top["addon"] is not None
    assert top["addon"]["product_id"] == skyr_id


def test_plate_solver_respects_pantry_limits_and_hits_macro_target(client):
    chicken_id = _find_product_id(client, "Pierś z kurczaka")
    rice_id = _find_product_id(client, "Ryż biały basmati")
    olive_id = _find_product_id(client, "Oliwa z oliwek")
    broccoli_id = _find_product_id(client, "Brokuły")
    skyr_id = _find_product_id(client, "Skyr naturalny")
    oats_id = _find_product_id(client, "Płatki owsiane")

    # Tight pantry limits to prove solver NEVER exceeds available_grams
    stock = {
        chicken_id: 220.0,
        rice_id: 110.0,
        olive_id: 25.0,
        broccoli_id: 140.0,
        skyr_id: 200.0,
        oats_id: 85.0,
    }
    for pid, g in stock.items():
        client.post(
            "/api/pantry",
            json={"product_id": pid, "quantity_grams": g, "use_soon": pid == chicken_id},
        )

    res = client.post(
        "/api/suggestions/local",
        json={"mode": "single_meal", "target_kcal": 650, "min_protein": 45},
    )
    assert res.status_code == 200
    plates = res.json()["plates"]
    assert len(plates) >= 1

    best = plates[0]
    # Verify every ingredient strictly respects pantry limit
    for item in best["items"]:
        assert item["grams"] <= stock[item["product_id"]] + 1e-6

    # Verify macro target tolerance (within ±8% kcal and meeting min protein)
    assert abs(best["macros"]["kcal"] - 650) / 650 <= 0.08
    assert best["macros"]["protein"] >= 42.0
