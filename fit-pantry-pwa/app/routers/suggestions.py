from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, HTTPException

from app.auth import get_setting, require_pin_auth
from app.database import db_session
from app.schemas import SuggestionsRequest
from app.services.ai_chef import generate_ai_recipes
from app.services.macro_calc import round1
from app.services.plate_solver import match_recipes_to_pantry, solve_plate_combinations

router = APIRouter(prefix="/api/suggestions", tags=["suggestions"], dependencies=[Depends(require_pin_auth)])


def _resolve_targets(conn, payload: SuggestionsRequest) -> dict[str, float]:
    if payload.mode == "remaining_today":
        log_date = payload.log_date or date.today().isoformat()
        row = conn.execute(
            """
            SELECT COALESCE(SUM(kcal), 0) AS kcal,
                   COALESCE(SUM(protein), 0) AS protein,
                   COALESCE(SUM(fat), 0) AS fat,
                   COALESCE(SUM(carbs), 0) AS carbs
            FROM meal_logs WHERE log_date = ?
            """,
            (log_date,),
        ).fetchone()
        t_kcal = float(get_setting(conn, "target_kcal", "2600"))
        t_p = float(get_setting(conn, "target_protein", "170"))
        t_f = float(get_setting(conn, "target_fat", "75"))
        t_c = float(get_setting(conn, "target_carbs", "310"))
        rem_kcal = max(150.0, t_kcal - float(row["kcal"]))
        rem_p = max(10.0, t_p - float(row["protein"]))
        rem_f = max(5.0, t_f - float(row["fat"]))
        rem_c = max(10.0, t_c - float(row["carbs"]))

        # If a lot of calories remain for the day, split into 1 realistic human-sized meal
        split_count = 1
        if rem_kcal > 1900:
            split_count = 3
        elif rem_kcal > 1050:
            split_count = 2

        meal_kcal = round1(rem_kcal / split_count)
        meal_p = round1(rem_p / split_count)
        meal_f = round1(rem_f / split_count)
        meal_c = round1(rem_c / split_count)
        note = (
            f"Zostało {round(rem_kcal)} kcal na dziś — cel na 1 z {split_count} posiłków (~{round(meal_kcal)} kcal)"
            if split_count > 1
            else ""
        )
        return {
            "kcal": meal_kcal,
            "protein": meal_p,
            "fat": meal_f,
            "carbs": meal_c,
            "min_protein": round1(payload.min_protein if payload.min_protein is not None else meal_p * 0.75),
            "meal_split_note": note,
        }

    # single_meal mode
    kcal = float(payload.target_kcal or 650.0)
    min_p = float(payload.min_protein if payload.min_protein is not None else max(30.0, kcal * 0.06))
    t_p = float(payload.target_protein if payload.target_protein is not None else max(min_p, kcal * 0.28 / 4.0))
    t_f = float(payload.target_fat if payload.target_fat is not None else (kcal * 0.27 / 9.0))
    t_c = float(payload.target_carbs if payload.target_carbs is not None else max(15.0, (kcal - t_p * 4.0 - t_f * 9.0) / 4.0))
    return {
        "kcal": round1(kcal),
        "protein": round1(t_p),
        "fat": round1(t_f),
        "carbs": round1(t_c),
        "min_protein": round1(min_p),
        "meal_split_note": "",
    }


@router.post("/local")
def get_local_suggestions(payload: SuggestionsRequest):
    with db_session() as conn:
        targets = _resolve_targets(conn, payload)
        recipes = match_recipes_to_pantry(
            conn=conn,
            target_kcal=targets["kcal"],
            target_protein=targets["protein"],
            target_fat=targets["fat"],
            target_carbs=targets["carbs"],
            min_protein=targets["min_protein"],
        )
        plates = solve_plate_combinations(
            conn=conn,
            target_kcal=targets["kcal"],
            target_protein=targets["protein"],
            target_fat=targets["fat"],
            target_carbs=targets["carbs"],
            min_protein=targets["min_protein"],
        )
        ai_enabled = bool(get_setting(conn, "ai_api_key", "").strip())
        return {
            "targets": targets,
            "recipes": recipes,
            "plates": plates,
            "ai_enabled": ai_enabled,
        }


@router.post("/ai")
async def get_ai_suggestions(payload: SuggestionsRequest):
    with db_session() as conn:
        targets = _resolve_targets(conn, payload)
        try:
            recipes = await generate_ai_recipes(
                conn=conn,
                target_kcal=targets["kcal"],
                target_protein=targets["protein"],
                target_fat=targets["fat"],
                target_carbs=targets["carbs"],
            )
            return {"targets": targets, "recipes": recipes}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Błąd Kucharza AI: {exc}")
