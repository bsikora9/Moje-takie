from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Mapping


def compute_weight_series(rows: list[Mapping[str, Any]], days: int | None = None) -> dict[str, Any]:
    """
    Computes daily weights + 7-day calendar moving average for each logged date
    and week-over-week change of the 7-day moving average.
    """
    sorted_rows = sorted(rows, key=lambda r: r["log_date"])
    parsed: list[tuple[date, float, str, str]] = []
    for r in sorted_rows:
        d = date.fromisoformat(r["log_date"])
        parsed.append((d, round(float(r["weight_kg"]), 1), r["log_date"], r.get("notes", "") or ""))

    points: list[dict[str, Any]] = []
    for idx, (cur_d, cur_w, cur_iso, notes) in enumerate(parsed):
        window_start = cur_d - timedelta(days=6)
        window_vals = [w for (d, w, _, _) in parsed[: idx + 1] if d >= window_start]
        ma7 = round(sum(window_vals) / len(window_vals), 2)
        points.append(
            {
                "log_date": cur_iso,
                "weight_kg": cur_w,
                "ma7": ma7,
                "notes": notes,
            }
        )

    wow_delta: float | None = None
    latest_weight: float | None = None
    latest_ma7: float | None = None

    if points:
        latest_weight = points[-1]["weight_kg"]
        latest_ma7 = points[-1]["ma7"]
        latest_date = date.fromisoformat(points[-1]["log_date"])
        ref_cutoff = latest_date - timedelta(days=7)
        ref_candidates = [p for p in points[:-1] if date.fromisoformat(p["log_date"]) <= ref_cutoff]
        if ref_candidates:
            prev_ma7 = ref_candidates[-1]["ma7"]
            wow_delta = round(latest_ma7 - prev_ma7, 2)
        elif len(points) >= 2:
            wow_delta = round(latest_ma7 - points[0]["ma7"], 2)

    if days is not None and points:
        latest_date = date.fromisoformat(points[-1]["log_date"])
        cutoff = latest_date - timedelta(days=days - 1)
        filtered = [p for p in points if date.fromisoformat(p["log_date"]) >= cutoff]
    else:
        filtered = points

    return {
        "points": filtered,
        "latest_weight": latest_weight,
        "latest_ma7": latest_ma7,
        "wow_ma_delta": wow_delta,
        "total_entries": len(points),
    }
