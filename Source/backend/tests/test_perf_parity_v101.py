"""Phase B tests for v1.0.1 — Revision-gated /map-frame-delta, Deterministic Pathfinding Cache & Exact v1.0.0 Parity."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.simulation.adventurers import AdventurerSystem
from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_map_frame_delta_payload_reduction_and_full_resync(tmp_path: Path) -> None:
    """Verify /api/worlds/active/map-frame-delta omits unchanged heavy arrays and returns full data on -1 resync."""
    app = create_app(db_path=tmp_path / "delta_v101.db")
    with TestClient(app) as client:
        st = client.post(
            "/api/worlds",
            json={"name": "Delta Realm", "seed": "DELTA-V101-01", "world_theme": "high_fantasy_isekai"},
        ).json()
        wid = st["world"]["id"]
        client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 40, "allocation_mode": "balanced", "confirmed": True},
        )
        for _ in range(10):
            client.post("/api/simulation/control", json={"action": "step"})

        # Initial full sync with since_* = -1 includes all heavy collections
        r_full = client.get("/api/worlds/active/map-frame-delta")
        assert r_full.status_code == 200
        full_body = r_full.json()
        revs = full_body["revisions"]
        assert "settlements" in full_body and "threat_grid" in full_body and "events" in full_body

        # Subsequent sync passing current revisions omits all unchanged heavy collections
        r_delta = client.get(
            "/api/worlds/active/map-frame-delta",
            params={
                "since_civic_rev": revs["civic"],
                "since_economy_rev": revs["economy"],
                "since_history_rev": revs["history"],
                "since_events_rev": revs["events"],
                "since_threat_rev": revs["threat"],
            },
        )
        assert r_delta.status_code == 200
        delta_body = r_delta.json()
        assert "settlements" not in delta_body
        assert "buildings" not in delta_body
        assert "threat_grid" not in delta_body
        assert "events" not in delta_body
        assert "climate_history" not in delta_body
        assert len(json.dumps(delta_body)) < len(json.dumps(full_body))


def test_deterministic_pathfinding_lru_cache_matches_uncached() -> None:
    """LRU-memoized _next_land_step must return bit-for-bit identical steps to uncached BFS."""
    gen = generate_world(seed="PATH-LRU-V101", width=64, height=64)
    land = [t for t in gen.tiles if t.biome != "water"]
    assert len(land) >= 20
    a, b = land[0], land[-1]
    uncached = AdventurerSystem._compute_next_land_step(gen.tiles, 64, 64, a.x, a.y, b.x, b.y)
    cached_1 = AdventurerSystem._next_land_step(gen.tiles, 64, 64, a.x, a.y, b.x, b.y)
    cached_2 = AdventurerSystem._next_land_step(gen.tiles, 64, 64, a.x, a.y, b.x, b.y)
    assert uncached == cached_1 == cached_2


def test_exact_64x64_determinism_parity_with_v100_baseline(tmp_path: Path) -> None:
    """Confirm Phase B optimizations preserve exact bit-for-bit v1.0.0 simulation_hash on 64x64."""
    eng = SimulationEngine(WorldRepository(Database(tmp_path / "parity.db")))
    st = eng.create_world(
        "Prof101 64x64",
        seed="V101-PROF-64",
        world_theme="high_fantasy_isekai",
        width=64,
        height=64,
    )
    eng.awaken_population(st.world.id, 200, "balanced", None, None, True)
    for _ in range(65):
        eng._advance_single_tick(in_chronicle=False)
    # Must match the exact deterministic Phase C 64x64 baseline hash!
    assert eng._ensure_sim_hash()[:16] == "dd85f9a16dd44682"
