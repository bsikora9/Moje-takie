from __future__ import annotations

import itertools
import sqlite3
from typing import Any

from app.services.macro_calc import calc_product_macros, round1, scale_macros


def _get_pantry_enriched(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT pi.id AS pantry_id, pi.product_id, pi.quantity_grams, pi.always_in_stock, pi.use_soon,
               p.name, p.category, p.kcal_per_100g, p.protein_per_100g, p.fat_per_100g,
               p.carbs_per_100g, p.macro_role, p.unit_name, p.unit_grams
        FROM pantry_items pi
        JOIN products p ON p.id = pi.product_id
        WHERE pi.always_in_stock = 1 OR pi.quantity_grams > 0
        """
    ).fetchall()
    return [dict(r) for r in rows]


def _pantry_limit_for_meal(item: dict[str, Any]) -> float:
    if int(item["always_in_stock"]) == 1:
        role = item["macro_role"]
        if role == "fat":
            return 35.0
        if role == "seasoning":
            return 25.0
        return 250.0
    return max(0.0, float(item["quantity_grams"]))


def _pick_addon_from_pantry(
    pantry_items: list[dict[str, Any]],
    used_grams_map: dict[int, float],
    rem_kcal: float,
    rem_p: float,
    rem_f: float,
    rem_c: float,
) -> dict[str, Any] | None:
    if rem_kcal < 45 and rem_p < 10 and rem_f < 8 and rem_c < 18:
        return None

    # Determine primary macro deficit
    need_type = "kcal"
    if rem_p >= 10:
        need_type = "protein"
    elif rem_f >= 8 and rem_kcal >= 60:
        need_type = "fat"
    elif rem_c >= 18 and rem_kcal >= 60:
        need_type = "carb"

    best_addon: dict[str, Any] | None = None
    best_score = -1e9

    for item in pantry_items:
        pid = int(item["product_id"])
        total_avail = _pantry_limit_for_meal(item)
        already_used = used_grams_map.get(pid, 0.0)
        leftover = total_avail if int(item["always_in_stock"]) == 1 else max(0.0, total_avail - already_used)
        if leftover < 5:
            continue

        kcal_100 = float(item["kcal_per_100g"])
        p_100 = float(item["protein_per_100g"])
        f_100 = float(item["fat_per_100g"])
        c_100 = float(item["carbs_per_100g"])
        if kcal_100 <= 5:
            continue

        target_g = 0.0
        if need_type == "protein":
            if p_100 < 9:
                continue
            target_g = (rem_p / p_100) * 100.0
        elif need_type == "fat":
            if f_100 < 14:
                continue
            target_g = (rem_f / f_100) * 100.0
        elif need_type == "carb":
            if c_100 < 15:
                continue
            target_g = (rem_c / c_100) * 100.0
        else:
            target_g = (rem_kcal / kcal_100) * 100.0

        # Cap by kcal headroom if we have kcal budget
        if rem_kcal > 40:
            max_by_kcal = ((rem_kcal * 1.15) / kcal_100) * 100.0
            target_g = min(target_g, max_by_kcal)

        max_reasonable = 30.0 if item["macro_role"] == "fat" and kcal_100 > 500 else 250.0
        grams = min(leftover, max_reasonable, target_g)

        # Round nicely
        if grams <= 25:
            grams = round(grams)
        else:
            grams = round(grams / 5.0) * 5.0
        grams = min(grams, leftover)
        if grams < 5:
            continue

        macros = calc_product_macros(item, grams)
        if rem_kcal > 0 and macros["kcal"] > rem_kcal + 95:
            continue

        score = 0.0
        if need_type == "protein":
            score += min(macros["protein"], rem_p) * 3.0
            if item["macro_role"] in ("dairy_protein", "protein"):
                score += 15.0
            reason = f"+{round1(macros['protein'])} g białka"
        elif need_type == "fat":
            score += min(macros["fat"], rem_f) * 3.0
            reason = f"+{round1(macros['fat'])} g tłuszczu"
        elif need_type == "carb":
            score += min(macros["carbs"], rem_c) * 2.0
            reason = f"+{round1(macros['carbs'])} g węglowodanów"
        else:
            score += min(macros["kcal"], rem_kcal) * 0.2
            reason = f"+{round1(macros['kcal'])} kcal"

        if int(item["use_soon"]) == 1:
            score += 12.0

        # Penalize overshooting kcal
        if rem_kcal > 0 and macros["kcal"] > rem_kcal:
            score -= (macros["kcal"] - rem_kcal) * 0.3

        if score > best_score:
            best_score = score
            best_addon = {
                "product_id": pid,
                "name": item["name"],
                "grams": round1(grams),
                "reason": reason,
                "macros": macros,
                "use_soon": bool(item["use_soon"]),
            }

    return best_addon


def match_recipes_to_pantry(
    conn: sqlite3.Connection,
    target_kcal: float,
    target_protein: float,
    target_fat: float,
    target_carbs: float,
    min_protein: float = 0.0,
) -> list[dict[str, Any]]:
    pantry_items = _get_pantry_enriched(conn)
    pantry_by_pid = {int(p["product_id"]): p for p in pantry_items}

    recipes = conn.execute("SELECT * FROM recipes ORDER BY name ASC").fetchall()
    results: list[dict[str, Any]] = []

    mult_grid = [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0]

    for rec in recipes:
        ings = conn.execute(
            """
            SELECT ri.product_id, ri.grams, p.name, p.kcal_per_100g, p.protein_per_100g,
                   p.fat_per_100g, p.carbs_per_100g, p.macro_role
            FROM recipe_ingredients ri
            JOIN products p ON p.id = ri.product_id
            WHERE ri.recipe_id = ?
            """,
            (rec["id"],),
        ).fetchall()
        if not ings:
            continue

        base_servings = max(float(rec["base_servings"] or 1.0), 0.1)
        per_serving_ings = []
        base_macros = {"kcal": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}

        in_pantry_count = 0
        use_soon_count = 0
        missing_ingredients: list[dict[str, Any]] = []
        max_mult_from_pantry = 4.0

        for ing in ings:
            g_per_serv = float(ing["grams"]) / base_servings
            m = calc_product_macros(ing, g_per_serv)
            for k in base_macros:
                base_macros[k] += m[k]

            pid = int(ing["product_id"])
            p_item = pantry_by_pid.get(pid)
            per_serving_ings.append(
                {
                    "product_id": pid,
                    "name": ing["name"],
                    "grams_per_serving": round1(g_per_serv),
                    "in_pantry": p_item is not None,
                    "use_soon": bool(p_item["use_soon"]) if p_item else False,
                }
            )
            if p_item is not None:
                in_pantry_count += 1
                if int(p_item["use_soon"]) == 1:
                    use_soon_count += 1
                if int(p_item["always_in_stock"]) == 0 and g_per_serv > 0:
                    ratio = float(p_item["quantity_grams"]) / g_per_serv
                    max_mult_from_pantry = min(max_mult_from_pantry, ratio)
            else:
                missing_ingredients.append(
                    {"product_id": pid, "name": ing["name"], "grams_needed": round1(g_per_serv)}
                )

        if base_macros["kcal"] <= 0:
            continue

        coverage_pct = round((in_pantry_count / len(ings)) * 100.0)
        # Choose optimal multiplier within pantry capacity if fully covered
        allowed_mults = mult_grid
        if len(missing_ingredients) == 0:
            feasible = [m for m in mult_grid if m <= max_mult_from_pantry + 1e-6]
            if feasible:
                allowed_mults = feasible
            else:
                allowed_mults = [max(0.25, round(max_mult_from_pantry * 4) / 4)]

        best_mult = allowed_mults[0]
        best_addon: dict[str, Any] | None = None
        best_err = 1e9
        prot_goal = max(min_protein, target_protein * 0.85)

        for mult in allowed_mults:
            sm = scale_macros(base_macros, mult)
            if sm["kcal"] > target_kcal * 1.25 and mult != allowed_mults[0]:
                continue
            used_map_m = {
                ing["product_id"]: round1(ing["grams_per_serving"] * mult)
                for ing in per_serving_ings
            }
            cand_addon = _pick_addon_from_pantry(
                pantry_items=pantry_items,
                used_grams_map=used_map_m,
                rem_kcal=target_kcal - sm["kcal"],
                rem_p=max(target_protein, min_protein) - sm["protein"],
                rem_f=target_fat - sm["fat"],
                rem_c=target_carbs - sm["carbs"],
            )
            for opt_addon in (None, cand_addon) if cand_addon else (None,):
                comb = dict(sm)
                if opt_addon:
                    for k in comb:
                        comb[k] = round1(comb[k] + opt_addon["macros"][k])
                kcal_err = abs(comb["kcal"] - target_kcal) / max(target_kcal, 100.0)
                p_shortfall = max(0.0, prot_goal - comb["protein"]) / max(prot_goal, 25.0)
                err = kcal_err * 2.5 + p_shortfall * 2.8 + (0.04 if opt_addon else 0.0)
                if err < best_err:
                    best_err = err
                    best_mult = mult
                    best_addon = opt_addon

        scaled = scale_macros(base_macros, best_mult)
        addon = best_addon

        combined_macros = dict(scaled)
        if addon:
            for k in combined_macros:
                combined_macros[k] = round1(combined_macros[k] + addon["macros"][k])

        kcal_fit = max(0.0, 1.0 - abs(combined_macros["kcal"] - target_kcal) / max(target_kcal, 100.0))
        prot_target = max(min_protein, target_protein)
        prot_fit = min(1.0, combined_macros["protein"] / max(prot_target, 1.0)) if prot_target > 0 else 1.0
        score = coverage_pct * 1.2 + use_soon_count * 18.0 + kcal_fit * 45.0 + prot_fit * 25.0
        if len(missing_ingredients) == 0 and max_mult_from_pantry >= best_mult:
            score += 20.0

        results.append(
            {
                "recipe_id": rec["id"],
                "name": rec["name"],
                "notes": rec["notes"],
                "coverage_pct": coverage_pct,
                "missing_count": len(missing_ingredients),
                "missing_ingredients": missing_ingredients,
                "use_soon_count": use_soon_count,
                "optimal_multiplier": best_mult,
                "max_pantry_multiplier": round(max_mult_from_pantry, 2),
                "scaled_macros": scaled,
                "addon": addon,
                "combined_macros": combined_macros,
                "ingredients_scaled": [
                    {
                        "product_id": ing["product_id"],
                        "name": ing["name"],
                        "grams": round1(ing["grams_per_serving"] * best_mult),
                        "in_pantry": ing["in_pantry"],
                        "use_soon": ing["use_soon"],
                    }
                    for ing in per_serving_ings
                ],
                "score": round(score, 2),
            }
        )

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:10]


def _is_sweet_protein(item: dict[str, Any]) -> bool:
    name = item["name"].lower()
    if item["macro_role"] == "dairy_protein":
        if any(w in name for w in ("mozzarella", "feta", "ser żółty", "wiejski")):
            return False
        return True
    if "odżywka białkowa" in name:
        return True
    return False


def _is_egg(item: dict[str, Any]) -> bool:
    name = item["name"].lower()
    return "jajk" in name or "białko jaja" in name


def _is_sweet_only_carb(item: dict[str, Any]) -> bool:
    name = item["name"].lower()
    return any(
        w in name
        for w in (
            "płatki",
            "manna",
            "granola",
            "musli",
            "miód",
            "dżem",
            "syrop",
            "daktyl",
            "kleik",
        )
    ) or item["macro_role"] == "fruit"


def _is_savory_only_fat(item: dict[str, Any]) -> bool:
    name = item["name"].lower()
    return any(
        w in name
        for w in ("oliwa", "olej", "majonez", "boczek", "feta", "parmezan", "pesto", "ser żółty", "oliwki")
    )


def _is_bread_or_potato(item: dict[str, Any]) -> bool:
    name = item["name"].lower()
    return item["category"] == "Pieczywo" or any(w in name for w in ("ziemniak", "batat", "tortilla", "chleb", "bułk", "bagietk"))


def _build_plate_title_and_instructions(plate_items: list[dict[str, Any]], is_sweet_meal: bool) -> tuple[str, str]:
    clean = [x["name"].split("(")[0].strip() for x in plate_items]
    roles = {x["macro_role"]: x["name"].split("(")[0].strip() for x in plate_items}
    p_name = clean[0]
    c_name = clean[1] if len(clean) > 1 else ""
    fat_item = next((x for x in plate_items if x["macro_role"] == "fat"), None)
    veg_item = next((x for x in plate_items if x["macro_role"] in ("veggie", "fruit")), None)

    if is_sweet_meal:
        if any("jajk" in x["name"].lower() for x in plate_items) and any("płatki" in x["name"].lower() for x in plate_items):
            title = f"Omlet owsiany z {veg_item['name'].split('(')[0].strip().lower()}" if veg_item else "Szybki omlet owsiany na słodko"
            steps = (
                "1. Zblenduj lub wymieszaj jajka z płatkami owsianymi i szczyptą cynamonu.\n"
                "2. Smaż pod przykryciem na małym ogniu po 3 min z każdej strony.\n"
                "3. Podawaj z dodatkami na wierzchu."
            )
            return title, steps
        if any("płatki" in x["name"].lower() for x in plate_items):
            title = f"Owsianka proteinowa: {p_name} i {veg_item['name'].split('(')[0].strip().lower()}" if veg_item else f"Owsianka proteinowa ({p_name})"
            steps = (
                "1. Zalej płatki wrzątkiem lub podgotuj 5 min z odrobiną wody/mleka i cynamonem.\n"
                "2. Po lekkim przestudzeniu wmieszaj bazę białkową i ułóż dodatki na wierzchu."
            )
            return title, steps
        title = f"Miska na słodko: {p_name} z {c_name.lower()}" if c_name else f"Przekąska proteinowa: {p_name}"
        steps = "1. Wymieszaj bazę białkową w misce, dodaj owoce/dodatki i szczyptę cynamonu."
        return title, steps

    # Savory meals
    if any("jajk" in x["name"].lower() for x in plate_items):
        veg_txt = f" i {veg_item['name'].split('(')[0].strip().lower()}" if veg_item else ""
        title = f"Jajecznica / omlet z {c_name.lower()}{veg_txt}" if c_name else f"Jajecznica z patelni{veg_txt}"
        steps = (
            "1. Podsmaż warzywa na odrobinie tłuszczu (2–3 min), wbij roztrzepane jajka z solą i pieprzem.\n"
            "2. Smaż powoli na małym ogniu aż będą kremowe; podawaj z dodatkiem węglowodanowym."
        )
        return title, steps

    if any(w in p_name.lower() for w in ("kurczak", "indyk", "wołow", "schab", "polędwicz", "tofu")):
        veg_txt = f" i {veg_item['name'].split('(')[0].strip().lower()}" if veg_item else ""
        title = f"Patelnia: {p_name} z {c_name.lower()}{veg_txt}" if c_name else f"Smażone {p_name}{veg_txt}"
        steps = (
            "1. Ugotuj źródło węglowodanów (ryż/kasza/makaron/ziemniaki) w osolonej wodzie.\n"
            "2. Pokrój białko w kawałki, dopraw solą, pieprzem, papryką i czosnkiem; obsmaż na rozgrzanym tłuszczu 5–6 min.\n"
            "3. Dorzuć warzywa na ostatnie 3–4 min na patelnię (lub podaj jako surówkę) i połącz z dodatkiem."
        )
        return title, steps

    if any(w in p_name.lower() for w in ("łosoś", "dorsz", "mintaj", "pstrąg", "tuńczyk", "krewetki")):
        veg_txt = f" i {veg_item['name'].split('(')[0].strip().lower()}" if veg_item else ""
        title = f"Miska / patelnia: {p_name} z {c_name.lower()}{veg_txt}" if c_name else f"{p_name}{veg_txt}"
        steps = (
            "1. Przygotuj dodatek węglowodanowy (ryż/ziemniaki/pieczywo).\n"
            "2. Rybę/krewetki skrop cytryną, oprósz solą i pieprzem; krótko podsmaż lub upiecz (tuńczyka podaj na zimno w misce).\n"
            "3. Podawaj razem z warzywami i odrobiną oliwy/tłuszczu."
        )
        return title, steps

    title = " + ".join(clean[:3]) + (f" + {clean[3]}" if len(clean) > 3 else "")
    steps = "1. Połącz składniki na talerzu lub szybko podgrzej na patelni, dopraw solą, pieprzem i ulubionymi ziołami."
    return title, steps


def _optimize_grams(
    items: list[dict[str, Any]],
    bounds: list[tuple[float, float]],
    target_kcal: float,
    target_p: float,
    target_f: float,
    target_c: float,
    min_protein: float,
) -> list[float]:
    n = len(items)
    # Initial guess: midpoint of bounds capped sensibly
    g = [min(hi, max(lo, min(hi * 0.5, 120.0))) for (lo, hi) in bounds]

    # Normalized coefficients per 1 g
    k_vec = [float(it["kcal_per_100g"]) / 100.0 for it in items]
    p_vec = [float(it["protein_per_100g"]) / 100.0 for it in items]
    f_vec = [float(it["fat_per_100g"]) / 100.0 for it in items]
    c_vec = [float(it["carbs_per_100g"]) / 100.0 for it in items]

    eff_p = max(target_p, min_protein)
    w_k = 5.0 / (max(target_kcal, 150.0) ** 2)
    w_p = 3.5 / (max(eff_p, 25.0) ** 2)
    w_f = 1.6 / (max(target_f, 15.0) ** 2)
    w_c = 1.6 / (max(target_c, 30.0) ** 2)

    for _ in range(35):
        for i in range(n):
            # Residual excluding item i
            rk = target_kcal - sum(k_vec[j] * g[j] for j in range(n) if j != i)
            rp = eff_p - sum(p_vec[j] * g[j] for j in range(n) if j != i)
            rf = target_f - sum(f_vec[j] * g[j] for j in range(n) if j != i)
            rc = target_c - sum(c_vec[j] * g[j] for j in range(n) if j != i)

            ki, pi, fi, ci = k_vec[i], p_vec[i], f_vec[i], c_vec[i]
            denom = w_k * ki * ki + w_p * pi * pi + w_f * fi * fi + w_c * ci * ci
            if denom <= 1e-12:
                continue
            numer = w_k * ki * rk + w_p * pi * rp + w_f * fi * rf + w_c * ci * rc
            gi = numer / denom
            lo, hi = bounds[i]
            g[i] = max(lo, min(hi, gi))

    # Smart rounding strictly respecting pantry upper bound
    rounded: list[float] = []
    for i, val in enumerate(g):
        lo, hi = bounds[i]
        is_dense_fat = items[i]["macro_role"] == "fat" and float(items[i]["kcal_per_100g"]) >= 450
        if is_dense_fat or val <= 25:
            rv = round(val)
        else:
            rv = round(val / 5.0) * 5.0
        # Enforce strict upper bound (never exceed pantry stock!)
        if rv > hi:
            rv = int(hi) if is_dense_fat or hi <= 25 else (int(hi) // 5) * 5
            if rv > hi:
                rv = round(hi, 1)
        if rv < lo and lo <= hi:
            rv = min(lo, hi)
        rounded.append(round1(max(0.0, rv)))
    return rounded


def solve_plate_combinations(
    conn: sqlite3.Connection,
    target_kcal: float,
    target_protein: float,
    target_fat: float,
    target_carbs: float,
    min_protein: float = 0.0,
) -> list[dict[str, Any]]:
    pantry = _get_pantry_enriched(conn)
    if not pantry:
        return []

    proteins = [
        p for p in pantry
        if p["macro_role"] in ("protein", "dairy_protein")
        or (p["macro_role"] == "mixed" and float(p["protein_per_100g"]) >= 14)
    ]
    carbs = [
        p for p in pantry
        if p["macro_role"] == "carb"
        or (p["macro_role"] in ("fruit", "mixed") and float(p["carbs_per_100g"]) >= 16)
    ]
    fats = [
        p for p in pantry
        if p["macro_role"] == "fat" and float(p["fat_per_100g"]) >= 12
    ]
    veggies = [p for p in pantry if p["macro_role"] == "veggie"]
    fruits = [p for p in pantry if p["macro_role"] == "fruit"]

    # Sort pools: prioritize use_soon and higher availability
    def pool_sort(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            items,
            key=lambda x: (int(x["use_soon"]), _pantry_limit_for_meal(x)),
            reverse=True,
        )[:10]

    proteins = pool_sort(proteins)
    carbs = pool_sort(carbs)
    fats = pool_sort(fats)[:6]
    veggies = pool_sort(veggies)[:5]
    fruits = pool_sort(fruits)[:5]

    if not proteins and not carbs:
        return []

    candidates_sets: list[list[dict[str, Any]]] = []

    if proteins and carbs:
        for p_item, c_item in itertools.product(proteins[:8], carbs[:8]):
            if p_item["product_id"] == c_item["product_id"]:
                continue
            sweet_p = _is_sweet_protein(p_item)
            egg_p = _is_egg(p_item)
            sweet_c = _is_sweet_only_carb(c_item)
            savory_c = not sweet_c

            # Strict culinary compatibility rules:
            # 1. Savory meats/fish/cheese NEVER pair with sweet-only carbs (oats, fruits, honey, granola)
            if not sweet_p and not egg_p and sweet_c:
                continue
            # 2. Sweet dairy / whey NEVER pairs with dinner starches (pasta, potatoes, buckwheat, rice, bulgur, beans)
            if sweet_p and any(
                w in c_item["name"].lower()
                for w in ("ziemniak", "batat", "makaron", "gryczan", "bulgur", "pęczak", "kuskus", "fasol", "ciecierzyc", "kopytk", "chleb", "bułk", "bagietk", "tortilla")
            ):
                continue
            # 3. Eggs pair cleanly with bread/potatoes/tortilla (savory) OR oats (sweet oat omelet), NOT raw rice/pasta/beans
            if egg_p and not sweet_c and not _is_bread_or_potato(c_item):
                continue

            is_sweet_meal = sweet_p or (egg_p and sweet_c)
            base_combo = [p_item, c_item]
            side_pool = fruits if is_sweet_meal else veggies
            side_item = next(
                (s for s in side_pool if s["product_id"] not in (p_item["product_id"], c_item["product_id"])),
                None,
            )

            # Try without extra fat and with culinary-compatible fat options
            fat_options: list[dict[str, Any] | None] = [None]
            for f_item in fats[:4]:
                if f_item["product_id"] in (p_item["product_id"], c_item["product_id"]):
                    continue
                f_low = f_item["name"].lower()
                if is_sweet_meal and _is_savory_only_fat(f_item):
                    continue
                if not is_sweet_meal and any(w in f_low for w in ("czekolad", "wiórki", "masło orzechowe")):
                    continue
                fat_options.append(f_item)

            for f_item in fat_options:
                combo = list(base_combo)
                if f_item:
                    combo.append(f_item)
                if side_item and side_item["product_id"] not in {x["product_id"] for x in combo}:
                    combo.append(side_item)
                candidates_sets.append((combo, is_sweet_meal))
    else:
        # Fallback when only proteins or only carbs are in pantry
        primary = proteins or carbs
        for item in primary[:6]:
            is_sweet_meal = _is_sweet_protein(item) or _is_sweet_only_carb(item)
            combo = [item]
            if fats:
                f0 = next(
                    (
                        f for f in fats
                        if f["product_id"] != item["product_id"]
                        and (not is_sweet_meal or not _is_savory_only_fat(f))
                    ),
                    None,
                )
                if f0:
                    combo.append(f0)
            side_pool = fruits if is_sweet_meal else veggies
            if side_pool:
                s0 = next((s for s in side_pool if s["product_id"] != item["product_id"]), None)
                if s0:
                    combo.append(s0)
            candidates_sets.append((combo, is_sweet_meal))

    scored: list[dict[str, Any]] = []
    eff_p_target = max(target_protein, min_protein)

    for combo, is_sweet_meal in candidates_sets[:160]:
        bounds: list[tuple[float, float]] = []
        for idx, it in enumerate(combo):
            avail = _pantry_limit_for_meal(it)
            role = it["macro_role"]
            kcal100 = float(it["kcal_per_100g"])
            low_name = it["name"].lower()
            if role == "veggie":
                hi = min(avail, 200.0)
                lo = min(hi, 80.0)
            elif role == "fruit" and idx == len(combo) - 1 and len(combo) >= 3:
                hi = min(avail, 150.0)
                lo = min(hi, 60.0)
            elif role == "fat" and kcal100 >= 450:
                # Cap oils / butter / peanut butter to human single-meal amount (max 20 g)
                hi = min(avail, 20.0 if any(w in low_name for w in ("oliwa", "olej", "masło ekstra")) else 30.0)
                lo = min(hi, 5.0)
            elif role == "protein" and "odżywka" in low_name:
                hi = min(avail, 45.0)
                lo = min(hi, 20.0)
            elif _is_egg(it):
                # Max 4 eggs (220 g)
                hi = min(avail, 220.0)
                lo = min(hi, 55.0)
            elif role == "carb" and kcal100 >= 300:
                # Dry grains / rice / oats / pasta: realistic max 110 g per meal
                hi = min(avail, 110.0)
                lo = min(hi, 40.0)
            elif role == "carb":
                # Bread / potatoes / sweet potatoes
                hi = min(avail, 320.0 if any(w in low_name for w in ("ziemniak", "batat")) else 140.0)
                lo = min(hi, 50.0)
            elif role == "protein":
                hi = min(avail, 240.0)
                lo = min(hi, 80.0)
            else:
                hi = min(avail, 280.0)
                lo = min(hi, 50.0)
            bounds.append((lo, hi))

        grams_list = _optimize_grams(
            items=combo,
            bounds=bounds,
            target_kcal=target_kcal,
            target_p=target_protein,
            target_f=target_fat,
            target_c=target_carbs,
            min_protein=min_protein,
        )

        total = {"kcal": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}
        plate_items: list[dict[str, Any]] = []
        use_soon_hits = 0

        for it, g in zip(combo, grams_list):
            if g <= 0:
                continue
            m = calc_product_macros(it, g)
            for k in total:
                total[k] += m[k]
            if int(it["use_soon"]) == 1:
                use_soon_hits += 1
            plate_items.append(
                {
                    "product_id": int(it["product_id"]),
                    "name": it["name"],
                    "grams": g,
                    "available_grams": round1(_pantry_limit_for_meal(it)),
                    "always_in_stock": bool(it["always_in_stock"]),
                    "use_soon": bool(it["use_soon"]),
                    "macro_role": it["macro_role"],
                    "macros": m,
                }
            )

        if not plate_items or total["kcal"] < max(80.0, target_kcal * 0.35):
            continue

        total = {k: round1(v) for k, v in total.items()}
        kcal_diff_pct = abs(total["kcal"] - target_kcal) / max(target_kcal, 100.0)
        p_diff_pct = abs(total["protein"] - eff_p_target) / max(eff_p_target, 25.0)
        f_diff_pct = abs(total["fat"] - target_fat) / max(target_fat, 15.0)
        c_diff_pct = abs(total["carbs"] - target_carbs) / max(target_carbs, 30.0)

        penalty = kcal_diff_pct * 55.0 + p_diff_pct * 30.0 + f_diff_pct * 15.0 + c_diff_pct * 15.0
        if min_protein > 0 and total["protein"] < min_protein:
            penalty += ((min_protein - total["protein"]) / max(min_protein, 1.0)) * 40.0

        score = 100.0 - penalty + use_soon_hits * 7.0
        title, instructions = _build_plate_title_and_instructions(plate_items, is_sweet_meal)

        scored.append(
            {
                "title": title,
                "instructions": instructions,
                "items": plate_items,
                "macros": total,
                "kcal_diff_pct": round(kcal_diff_pct * 100.0, 1),
                "within_tolerance": kcal_diff_pct <= 0.08 and (min_protein <= 0 or total["protein"] >= min_protein * 0.92),
                "use_soon_count": use_soon_hits,
                "score": round(score, 2),
                "_sig": (plate_items[0]["product_id"], plate_items[1]["product_id"] if len(plate_items) > 1 else None),
            }
        )

    scored.sort(key=lambda x: x["score"], reverse=True)

    # Pick top 3 diverse suggestions
    chosen: list[dict[str, Any]] = []
    seen_sigs: set[tuple[Any, Any]] = set()
    used_main_proteins: dict[int, int] = {}

    for cand in scored:
        sig = cand["_sig"]
        if sig in seen_sigs:
            continue
        main_pid = cand["items"][0]["product_id"]
        # Try to diversify primary protein across top 3
        if used_main_proteins.get(main_pid, 0) >= 2 and len(scored) > 6:
            continue
        seen_sigs.add(sig)
        used_main_proteins[main_pid] = used_main_proteins.get(main_pid, 0) + 1
        out = {k: v for k, v in cand.items() if k != "_sig"}
        chosen.append(out)
        if len(chosen) == 3:
            break

    # If diversity filter yielded < 3, backfill
    if len(chosen) < 3:
        for cand in scored:
            if cand["_sig"] in seen_sigs:
                continue
            seen_sigs.add(cand["_sig"])
            chosen.append({k: v for k, v in cand.items() if k != "_sig"})
            if len(chosen) == 3:
                break

    return chosen
