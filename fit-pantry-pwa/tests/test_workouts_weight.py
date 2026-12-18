from __future__ import annotations


def test_workouts_last_hint_normalization_and_1rm_progress(client):
    # Log two gym sessions with inconsistent spacing & casing
    client.post(
        "/api/workouts",
        json={
            "workout_date": "2026-07-01",
            "activity_type": "gym",
            "duration_min": 55,
            "exercises": [
                {"exercise_name": "  Wyciskanie Sztangi ", "set_number": 1, "reps": 8, "weight_kg": 70},
                {"exercise_name": "Wyciskanie sztangi", "set_number": 2, "reps": 8, "weight_kg": 70},
                {"exercise_name": "wyciskanie sztangi", "set_number": 3, "reps": 8, "weight_kg": 70},
            ],
        },
    )
    client.post(
        "/api/workouts",
        json={
            "workout_date": "2026-07-04",
            "activity_type": "gym",
            "duration_min": 60,
            "exercises": [
                {"exercise_name": "wyciskanie sztangi", "set_number": 1, "reps": 8, "weight_kg": 75},
                {"exercise_name": "wyciskanie sztangi", "set_number": 2, "reps": 8, "weight_kg": 75},
                {"exercise_name": "wyciskanie sztangi", "set_number": 3, "reps": 8, "weight_kg": 75},
            ],
        },
    )
    # Also log swim & climb in the same week
    client.post(
        "/api/workouts",
        json={"workout_date": "2026-07-02", "activity_type": "swim", "duration_min": 40, "distance_m": 1500},
    )
    client.post(
        "/api/workouts",
        json={"workout_date": "2026-07-03", "activity_type": "climb", "duration_min": 75, "difficulty": "6A+"},
    )

    # Autocomplete should deduplicate case-insensitively
    names = client.get("/api/workouts/exercises").json()
    assert len(names) == 1

    # Last hint works with different casing & trailing spaces
    last = client.get("/api/workouts/exercises/last", params={"name": " WYCISKANIE SZTANGI  "}).json()
    assert last["found"] is True
    assert last["summary"] == "3×8 @ 75 kg"

    # Progress points combine both normalized sessions and compute Epley 1RM
    prog = client.get("/api/workouts/exercises/progress", params={"name": "Wyciskanie Sztangi"}).json()
    assert len(prog["points"]) == 2
    assert prog["points"][0]["est_1rm"] == round(70 * (1 + 8 / 30), 1)
    assert prog["points"][1]["est_1rm"] == round(75 * (1 + 8 / 30), 1)
    assert prog["points"][1]["volume"] == 1800.0

    # Week summary for 2026-07-04 should show 4/5 workouts
    w_list = client.get("/api/workouts", params={"ref_date": "2026-07-04"}).json()
    assert w_list["week_summary"]["completed"] == 4
    assert w_list["week_summary"]["goal"] == 5


def test_weight_7day_moving_average_and_wow_delta(client):
    entries = [
        ("2026-07-01", 80.0),
        ("2026-07-02", 80.2),
        ("2026-07-03", 79.8),
        ("2026-07-04", 79.6),
        ("2026-07-05", 79.4),
        ("2026-07-06", 79.2),
        ("2026-07-07", 79.0),  # 7-day avg = 79.60
        ("2026-07-08", 79.0),
        ("2026-07-09", 78.8),
        ("2026-07-10", 78.8),
        ("2026-07-11", 78.6),
        ("2026-07-12", 78.6),
        ("2026-07-13", 78.4),
        ("2026-07-14", 78.2),  # 7-day avg = 78.63
    ]
    for dt, kg in entries:
        res = client.post("/api/weight", json={"log_date": dt, "weight_kg": kg})
        assert res.status_code == 201

    stats = client.get("/api/weight", params={"range_days": "30"}).json()
    assert stats["latest_weight"] == 78.2
    expected_w1 = round((80.0 + 80.2 + 79.8 + 79.6 + 79.4 + 79.2 + 79.0) / 7, 2)
    expected_w2 = round((79.0 + 78.8 + 78.8 + 78.6 + 78.6 + 78.4 + 78.2) / 7, 2)
    assert stats["points"][6]["ma7"] == expected_w1
    assert stats["latest_ma7"] == expected_w2
    assert stats["wow_ma_delta"] == round(expected_w2 - expected_w1, 2)


def test_pin_lock_and_json_backup_excludes_secrets(client):
    # Configure AI key and enable 4-digit PIN
    client.put("/api/settings", json={"ai_api_key": "SUPER_SECRET_GEMINI_KEY", "target_kcal": 2800})
    pin_res = client.post("/api/settings/pin", json={"enabled": True, "pin": "1357"})
    assert pin_res.status_code == 200
    token = pin_res.json()["token"]
    assert token

    # Without token -> 401
    assert client.get("/api/settings").status_code == 401

    # Verify wrong PIN -> 401; correct PIN -> 200 + token
    assert client.post("/api/auth/verify", json={"pin": "0000"}).status_code == 401
    ver = client.post("/api/auth/verify", json={"pin": "1357"})
    assert ver.status_code == 200
    headers = {"X-Pin-Token": ver.json()["token"]}

    # JSON export must NOT contain ai_api_key or pin_hash/pin_salt/pin_token
    backup = client.get("/api/settings/export", headers=headers).json()
    assert "ai_api_key" not in backup["settings"]
    assert "pin_hash" not in backup["settings"]
    assert "pin_salt" not in backup["settings"]
    assert "pin_token" not in backup["settings"]
    assert backup["settings"]["target_kcal"] == "2800.0"

    # SQLite export downloads valid binary
    db_resp = client.get("/api/settings/export-db", headers=headers)
    assert db_resp.status_code == 200
    assert db_resp.content.startswith(b"SQLite format 3")


def test_env_app_pin_enables_lock_on_startup(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.database import init_db
    from app.main import app

    db_file = tmp_path / "cloud_pin.db"
    monkeypatch.setenv("APP_DB_PATH", str(db_file))
    monkeypatch.setenv("APP_PIN", "4242")
    init_db(db_file)

    with TestClient(app) as tc:
        assert tc.get("/api/settings").status_code == 401
        ok = tc.post("/api/auth/verify", json={"pin": "4242"})
        assert ok.status_code == 200
        assert tc.get("/api/settings", headers={"X-Pin-Token": ok.json()["token"]}).status_code == 200
