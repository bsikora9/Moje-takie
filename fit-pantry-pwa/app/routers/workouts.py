from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_setting, require_pin_auth
from app.database import db_session
from app.schemas import WorkoutCreate

router = APIRouter(prefix="/api/workouts", tags=["workouts"], dependencies=[Depends(require_pin_auth)])


@router.get("")
def list_workouts(
    ref_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    limit: int = Query(default=40, ge=1, le=200),
):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM workouts ORDER BY workout_date DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        workouts = []
        for r in rows:
            d = dict(r)
            exs = conn.execute(
                "SELECT * FROM workout_exercises WHERE workout_id = ? ORDER BY id ASC",
                (r["id"],),
            ).fetchall()
            d["exercises"] = [dict(e) for e in exs]
            workouts.append(d)

        today_d = date.fromisoformat(ref_date) if ref_date else date.today()
        week_start = today_d - timedelta(days=today_d.weekday())
        week_end = week_start + timedelta(days=6)
        week_count = conn.execute(
            "SELECT COUNT(*) FROM workouts WHERE workout_date >= ? AND workout_date <= ?",
            (week_start.isoformat(), week_end.isoformat()),
        ).fetchone()[0]
        weekly_goal = int(get_setting(conn, "weekly_workout_goal", "5") or 5)

        return {
            "workouts": workouts,
            "week_summary": {
                "completed": int(week_count),
                "goal": weekly_goal,
                "week_start": week_start.isoformat(),
                "week_end": week_end.isoformat(),
            },
        }


@router.post("", status_code=201)
def create_workout(payload: WorkoutCreate):
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO workouts (
                workout_date, activity_type, custom_type_name, duration_min,
                distance_m, difficulty, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.workout_date,
                payload.activity_type,
                payload.custom_type_name.strip(),
                payload.duration_min,
                payload.distance_m,
                payload.difficulty.strip(),
                payload.notes.strip(),
                now,
            ),
        )
        wid = cur.lastrowid
        if payload.exercises:
            conn.executemany(
                """
                INSERT INTO workout_exercises (workout_id, exercise_name, set_number, reps, weight_kg)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (wid, ex.exercise_name.strip(), ex.set_number, ex.reps, ex.weight_kg)
                    for ex in payload.exercises
                ],
            )
        row = conn.execute("SELECT * FROM workouts WHERE id = ?", (wid,)).fetchone()
        exs = conn.execute(
            "SELECT * FROM workout_exercises WHERE workout_id = ? ORDER BY id ASC",
            (wid,),
        ).fetchall()
        out = dict(row)
        out["exercises"] = [dict(e) for e in exs]
        return out


@router.delete("/{workout_id}")
def delete_workout(workout_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM workouts WHERE id = ?", (workout_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Trening nie istnieje")
        return {"deleted": True}


@router.get("/exercises")
def list_exercise_names():
    """Returns deduplicated (case-insensitive, trimmed) exercise names for autocomplete."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT TRIM(exercise_name) AS name, MAX(id) AS last_id
            FROM workout_exercises
            WHERE TRIM(exercise_name) != ''
            GROUP BY LOWER(TRIM(exercise_name))
            ORDER BY last_id DESC
            """
        ).fetchall()
        return [r["name"] for r in rows]


@router.get("/exercises/last")
def get_last_exercise(name: str = Query(..., min_length=1)):
    norm = name.strip().lower()
    with db_session() as conn:
        last_w = conn.execute(
            """
            SELECT w.id, w.workout_date
            FROM workouts w
            JOIN workout_exercises we ON we.workout_id = w.id
            WHERE LOWER(TRIM(we.exercise_name)) = ?
            ORDER BY w.workout_date DESC, w.id DESC
            LIMIT 1
            """,
            (norm,),
        ).fetchone()
        if not last_w:
            return {"found": False, "summary": None, "sets": []}

        sets = conn.execute(
            """
            SELECT set_number, reps, weight_kg
            FROM workout_exercises
            WHERE workout_id = ? AND LOWER(TRIM(exercise_name)) = ?
            ORDER BY set_number ASC, id ASC
            """,
            (last_w["id"], norm),
        ).fetchall()
        sets_list = [dict(s) for s in sets]

        # Build concise summary like "3×8 @ 70 kg" or per-set breakdown
        unique_pairs = {(s["reps"], float(s["weight_kg"])) for s in sets_list}
        if len(unique_pairs) == 1:
            r0, w0 = next(iter(unique_pairs))
            w_str = f"{w0:g}"
            summary = f"{len(sets_list)}×{r0} @ {w_str} kg"
        else:
            parts = [f"{s['reps']}@{float(s['weight_kg']):g}kg" for s in sets_list]
            summary = " / ".join(parts)

        return {
            "found": True,
            "workout_date": last_w["workout_date"],
            "summary": summary,
            "sets": sets_list,
        }


@router.get("/exercises/progress")
def get_exercise_progress(name: str = Query(..., min_length=1)):
    norm = name.strip().lower()
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT w.id AS workout_id, w.workout_date, we.reps, we.weight_kg
            FROM workout_exercises we
            JOIN workouts w ON w.id = we.workout_id
            WHERE LOWER(TRIM(we.exercise_name)) = ?
            ORDER BY w.workout_date ASC, w.id ASC
            """,
            (norm,),
        ).fetchall()

        sessions: dict[tuple[str, int], dict] = {}
        for r in rows:
            key = (r["workout_date"], int(r["workout_id"]))
            w = float(r["weight_kg"])
            reps = int(r["reps"])
            e1rm = w * (1.0 + reps / 30.0) if reps > 1 else w
            vol = w * reps
            if key not in sessions:
                sessions[key] = {
                    "workout_date": r["workout_date"],
                    "est_1rm": round(e1rm, 1),
                    "volume": round(vol, 1),
                    "max_weight": w,
                    "sets_count": 1,
                }
            else:
                s = sessions[key]
                s["est_1rm"] = round(max(s["est_1rm"], e1rm), 1)
                s["volume"] = round(s["volume"] + vol, 1)
                s["max_weight"] = max(s["max_weight"], w)
                s["sets_count"] += 1

        return {"exercise_name": name.strip(), "points": list(sessions.values())}
