"""Phase D & E backend tests for v1.0: Persisted Event Search, Civilization Analytics & System Diagnostics."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import APP_VERSION
from app.main import create_app


def test_event_search_civilization_analytics_and_diagnostics(tmp_path: Path) -> None:
    """Verify full persisted SQLite event search, civilization analytics payload, and system diagnostics endpoint."""
    app = create_app(db_path=tmp_path / "obs_v10.db")
    with TestClient(app) as client:
        st = client.post(
            "/api/worlds",
            json={"name": "Observatory Realm", "seed": "OBS-V10-01", "world_theme": "high_fantasy_isekai"},
        ).json()
        wid = st["world"]["id"]
        client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 40, "allocation_mode": "balanced", "confirmed": True},
        )
        for _ in range(25):
            client.post("/api/simulation/control", json={"action": "step"})

        # 1. Full persisted event search with category, query, and tick range filters
        ev_all = client.get("/api/worlds/active/events/search", params={"limit": 20}).json()
        assert ev_all["total"] >= 2
        assert len(ev_all["items"]) >= 2

        ev_aw = client.get("/api/worlds/active/events/search", params={"category": "AWAKENING"}).json()
        assert ev_aw["total"] == 1
        assert "First Generation" in ev_aw["items"][0]["message"]

        ev_q = client.get(
            "/api/worlds/active/events/search",
            params={"query": "Founder species", "source_kind": "organic", "min_tick": 0, "max_tick": 10},
        ).json()
        assert ev_q["total"] == 1

        # 2. Civilization analytics payload
        ana = client.get("/api/worlds/active/analytics")
        assert ana.status_code == 200
        ad = ana.json()
        assert ad["world_id"] == wid
        assert ad["tick"] == 25
        assert ad["width"] == 64 and ad["height"] == 64
        assert sum(ad["species_living"].values()) > 0
        assert "AWAKENING" in ad["event_category_counts"]
        assert "total_currency_copper" in ad["economy_metrics"]
        assert "awakened_living" in ad["arcana_metrics"]

        # 3. System diagnostics endpoint
        diag = client.get("/api/system/diagnostics")
        assert diag.status_code == 200
        dd = diag.json()
        assert dd["version"] == APP_VERSION
        assert dd["milestone"] == "Sovereign Worlds — Imperial Edition"
        assert dd["host_binding"] == "127.0.0.1:8000"
        assert dd["offline_ready"] is True
        assert dd["db_integrity_ok"] is True
        assert dd["schema_version"] >= 10
        assert dd["saved_worlds_count"] == 1
        assert dd["process_memory_mb"] > 0.0
        assert dd["active_world_size"] == "64x64"
        assert dd["static_frontend_served"] is True

        # 4. Standalone pre-built offline frontend served directly on 127.0.0.1:8000 without Node.js
        root = client.get("/")
        assert root.status_code == 200
        assert "text/html" in root.headers.get("content-type", "")
        assert "PROJECT PROMETHEUS" in root.text
