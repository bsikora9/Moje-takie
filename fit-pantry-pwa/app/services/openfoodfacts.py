from __future__ import annotations

from typing import Any
import httpx

from app.services.macro_calc import infer_macro_role, round1

OFF_HEADERS = {"User-Agent": "FitPantryPWA/1.0 (local-personal-app)"}


def _map_off_category(tags: list[str] | None, name: str) -> str:
    joined = " ".join(tags or []).lower() + " " + name.lower()
    if any(w in joined for w in ("meat", "chicken", "poultry", "fish", "salmon", "tuna", "ham", "mięso", "kurczak", "indyk", "ryb", "szynk")):
        return "Mięso i ryby"
    if any(w in joined for w in ("dairy", "milk", "cheese", "yogurt", "skyr", "kefir", "twar", "ser", "mleko", "jogurt", "egg", "jaj")):
        return "Nabiał"
    if any(w in joined for w in ("bread", "bakery", "roll", "tortilla", "chleb", "bułk", "pieczyw")):
        return "Pieczywo"
    if any(w in joined for w in ("vegetable", "fruit", "produce", "warzyw", "owoc", "pomidor", "jabłk", "banan")):
        return "Warzywa i owoce"
    if any(w in joined for w in ("oil", "butter", "nut", "seed", "sauce", "oliw", "masł", "orzech", "sos", "pesto", "ketchup")):
        return "Tłuszcze i dodatki"
    if any(w in joined for w in ("pasta", "rice", "oat", "cereal", "flour", "grain", "makaron", "ryż", "kasz", "płatk", "mąk")):
        return "Produkty suche"
    return "Inne"


def _parse_off_product(p: dict[str, Any]) -> dict[str, Any] | None:
    name = (p.get("product_name_pl") or p.get("product_name") or "").strip()
    if not name:
        return None
    brand = (p.get("brands") or "").split(",")[0].strip()
    full_name = f"{name} ({brand})" if brand and brand.lower() not in name.lower() else name

    nut = p.get("nutriments") or {}
    kcal = nut.get("energy-kcal_100g")
    if kcal is None and nut.get("energy-kj_100g") is not None:
        kcal = float(nut["energy-kj_100g"]) / 4.184
    protein = nut.get("proteins_100g")
    fat = nut.get("fat_100g")
    carbs = nut.get("carbohydrates_100g")

    if kcal is None and protein is None and fat is None and carbs is None:
        return None

    kcal_f = round1(float(kcal or 0))
    prot_f = round1(float(protein or 0))
    fat_f = round1(float(fat or 0))
    carbs_f = round1(float(carbs or 0))
    if kcal_f == 0 and (prot_f + fat_f + carbs_f) > 0:
        kcal_f = round1(prot_f * 4 + fat_f * 9 + carbs_f * 4)

    category = _map_off_category(p.get("categories_tags"), full_name)
    macro_role = infer_macro_role(kcal_f, prot_f, fat_f, carbs_f, category)

    return {
        "name": full_name[:150],
        "category": category,
        "kcal_per_100g": kcal_f,
        "protein_per_100g": prot_f,
        "fat_per_100g": fat_f,
        "carbs_per_100g": carbs_f,
        "macro_role": macro_role,
        "ean": (p.get("code") or "").strip() or None,
        "source": "off",
    }


async def search_openfoodfacts(query: str = "", ean: str = "") -> list[dict[str, Any]]:
    ean_clean = "".join(ch for ch in (ean or "") if ch.isdigit())
    async with httpx.AsyncClient(timeout=10.0, headers=OFF_HEADERS) as client:
        if ean_clean:
            url = f"https://world.openfoodfacts.org/api/v2/product/{ean_clean}.json"
            resp = await client.get(url, params={"cc": "pl", "lc": "pl"})
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == 1 and data.get("product"):
                parsed = _parse_off_product(data["product"])
                return [parsed] if parsed else []
            return []

        q = (query or "").strip()
        if not q:
            return []
        url = "https://world.openfoodfacts.org/cgi/search.pl"
        params = {
            "search_terms": q,
            "search_simple": 1,
            "action": "process",
            "json": 1,
            "cc": "pl",
            "lc": "pl",
            "page_size": 15,
            "fields": "code,product_name,product_name_pl,brands,nutriments,categories_tags",
        }
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        out: list[dict[str, Any]] = []
        for raw in data.get("products") or []:
            parsed = _parse_off_product(raw)
            if parsed:
                out.append(parsed)
            if len(out) >= 12:
                break
        return out
