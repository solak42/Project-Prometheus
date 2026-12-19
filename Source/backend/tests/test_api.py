"""Integration tests for FastAPI REST endpoints and WebSocket clock stream."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_full_world_lifecycle_and_determinism_api(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db")
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["offline_ready"] is True
        assert health.json()["active_world_id"] is None

        # Create first world with explicit seed
        res1 = client.post(
            "/api/worlds",
            json={"name": "Eden One", "seed": "API-DETERMINISM-2026"},
        )
        assert res1.status_code == 201
        w1 = res1.json()
        assert len(w1["tiles"]) == 4096
        assert w1["clock"]["tick"] == 0
        assert w1["clock"]["running"] is False

        # Step clock twice and change speed
        step1 = client.post("/api/simulation/control", json={"action": "step"})
        assert step1.status_code == 200
        assert step1.json()["tick"] == 1

        spd = client.post("/api/simulation/control", json={"action": "set_speed", "speed": 5})
        assert spd.status_code == 200
        assert spd.json()["speed"] == 5

        # Save progress to SQLite
        save_res = client.post(f"/api/worlds/{w1['world']['id']}/save")
        assert save_res.status_code == 200
        assert save_res.json()["world"]["current_tick"] == 1

        # Create a second world with the exact same seed and verify identical world_hash & tiles
        res2 = client.post(
            "/api/worlds",
            json={"name": "Eden Clone", "seed": "API-DETERMINISM-2026"},
        )
        assert res2.status_code == 201
        w2 = res2.json()
        assert w2["world"]["world_hash"] == w1["world"]["world_hash"]
        assert w2["tiles"] == w1["tiles"]

        # List both worlds
        listed = client.get("/api/worlds")
        assert listed.status_code == 200
        assert len(listed.json()) == 2

        # Reload first world and verify saved tick=1 is restored
        load_res = client.post(f"/api/worlds/{w1['world']['id']}/load")
        assert load_res.status_code == 200
        assert load_res.json()["clock"]["tick"] == 1
        assert load_res.json()["world"]["name"] == "Eden One"

        # Delete second world
        del_res = client.delete(f"/api/worlds/{w2['world']['id']}")
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True
        assert del_res.json()["was_active"] is False


def test_websocket_receives_clock_step_updates(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "ws_test.db")
    with TestClient(app) as client:
        res = client.post("/api/worlds", json={"name": "WS World", "seed": "WS-SEED-01"})
        assert res.status_code == 201
        world_id = res.json()["world"]["id"]

        with client.websocket_connect("/ws/simulation") as ws:
            initial = ws.receive_json()
            assert initial["type"] == "clock_update"
            assert initial["world_id"] == world_id
            assert initial["clock"]["tick"] == 0

            step = client.post("/api/simulation/control", json={"action": "step"})
            assert step.status_code == 200

            update = ws.receive_json()
            assert update["type"] == "clock_update"
            assert update["clock"]["tick"] == 1
