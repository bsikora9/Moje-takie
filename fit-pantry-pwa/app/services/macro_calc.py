from __future__ import annotations

from typing import Any, Mapping


def round1(val: float) -> float:
    return round(float(val), 1)


def calc_product_macros(product: Mapping[str, Any], grams: float) -> dict[str, float]:
    factor = float(grams) / 100.0
    return {
        "kcal": round1(float(product["kcal_per_100g"]) * factor),
        "protein": round1(float(product["protein_per_100g"]) * factor),
        "fat": round1(float(product["fat_per_100g"]) * factor),
        "carbs": round1(float(product["carbs_per_100g"]) * factor),
    }


def calc_recipe_macros_per_serving(
    ingredients: list[Mapping[str, Any]],
    base_servings: float = 1.0,
) -> dict[str, float]:
    servings = max(float(base_servings or 1.0), 0.01)
    total_kcal = 0.0
    total_p = 0.0
    total_f = 0.0
    total_c = 0.0
    for item in ingredients:
        m = calc_product_macros(item, float(item["grams"]))
        total_kcal += m["kcal"]
        total_p += m["protein"]
        total_f += m["fat"]
        total_c += m["carbs"]
    return {
        "kcal": round1(total_kcal / servings),
        "protein": round1(total_p / servings),
        "fat": round1(total_f / servings),
        "carbs": round1(total_c / servings),
    }


def scale_macros(macros: Mapping[str, float], multiplier: float) -> dict[str, float]:
    mult = float(multiplier)
    return {
        "kcal": round1(float(macros["kcal"]) * mult),
        "protein": round1(float(macros["protein"]) * mult),
        "fat": round1(float(macros["fat"]) * mult),
        "carbs": round1(float(macros["carbs"]) * mult),
    }


def infer_macro_role(kcal: float, protein: float, fat: float, carbs: float, category: str = "") -> str:
    if kcal <= 35:
        if "Warzywa" in category:
            return "veggie"
        return "seasoning"
    p_kcal = protein * 4.0
    f_kcal = fat * 9.0
    c_kcal = carbs * 4.0
    total = max(p_kcal + f_kcal + c_kcal, 1.0)
    if category == "Nabiał" and protein >= 8 and p_kcal / total >= 0.35:
        return "dairy_protein"
    if p_kcal / total >= 0.45 and protein >= 12:
        return "protein"
    if f_kcal / total >= 0.55:
        return "fat"
    if c_kcal / total >= 0.55:
        if "Warzywa" in category and kcal < 95:
            return "fruit" if carbs >= 7 else "veggie"
        return "carb"
    return "mixed"
