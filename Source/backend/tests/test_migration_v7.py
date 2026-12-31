"""Version 0.7 tests: Non-destructive Schema v6->v7 migration, v0.7 save/load determinism & Arcana REST APIs."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import APP_VERSION
from app.main import create_app
from app.simulation.engine import SimulationEngine
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository


def test_v6_to_v7_migration_backup_preservation_and_zero_auto_magic(tmp_path: Path) -> None:
    """
    Create an authentic Schema v6 database (simulating Aethelgard Bloodlines + Prometheus Prime),
    upgrade to Schema v7, verify backup integrity, preserved world_hash, and ZERO auto-granted magic/tech.
    """
    db_path = tmp_path / "prometheus_v6_upgrade.db"
    # Build fresh DB, create two worlds, then downgrade schema_migrations marker to v6 & strip v7 columns
    # so we test a real v6 -> v7 upgrade path cleanly via SQLite.
    db_init = Database(db_path=db_path)
    eng0 = SimulationEngine(WorldRepository(db_init))
    w_aethel = eng0.create_world("Aethelgard — Bloodlines Experiment", "AWAKENING-002", "high_fantasy_isekai")
    eng0.awaken_population(w_aethel.world.id, 24, "balanced", None, None, True)
    eng0.save_world(w_aethel.world.id)

    w_prom = eng0.create_world("Prometheus Prime", "PROMETHEUS-001", "natural_civilization")
    eng0.save_world(w_prom.world.id)

    orig_aethel_hash = w_aethel.world.world_hash
    orig_prom_hash = w_prom.world.world_hash

    # Simulate an existing Schema v6 database by removing version 7 from schema_migrations and dropping v7 tables
    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute("DELETE FROM schema_migrations WHERE version >= 7;")
            for tbl in (
                "citizen_spells",
                "citizen_unique_skills",
                "settlement_technologies",
                "research_projects",
                "magitech_devices",
                "historical_discoveries",
            ):
                conn.execute(f"DROP TABLE IF EXISTS {tbl};")
            conn.execute("UPDATE tiles SET mana_reserve = NULL, max_mana_reserve = NULL;")
    finally:
        conn.close()

    # Re-open with Database -> triggers pre_v7_from_v6 backup and idempotent _apply_v7!
    db_up = Database(db_path=db_path)
    assert SCHEMA_VERSION >= 7
    assert db_up.last_backup_path is not None and db_up.last_backup_path.exists()
    assert "from_v6" in db_up.last_backup_path.name
    assert Database.verify_integrity(db_up.last_backup_path) is True
    assert Database.verify_integrity(db_path) is True

    eng = SimulationEngine(WorldRepository(db_up))
    aethel = eng.load_world(w_aethel.world.id)
    assert aethel is not None
    assert aethel.world.world_hash == orig_aethel_hash
    assert len(aethel.citizens) == 24
    # Tile mana_reserve backfilled cleanly without modifying mana_concentration
    assert all(t.mana_reserve is not None and t.mana_reserve > 0 for t in aethel.tiles)
    # ZERO auto-granted awakenings, spells, enchantments, techs, or Magitech!
    assert aethel.arcana.awakened_living == 0
    assert aethel.arcana.total_spells_known == 0
    assert aethel.arcana.enchanted_items_count == 0
    assert aethel.arcana.scientific_techs_discovered == 0
    assert aethel.arcana.arcane_techs_discovered == 0
    assert aethel.arcana.magitech_devices_active == 0

    prom = eng.load_world(w_prom.world.id)
    assert prom is not None
    assert prom.world.world_hash == orig_prom_hash
    assert prom.world.world_theme == "natural_civilization"
    assert prom.world.awakened is False


def test_v07_saveload_determinism_across_mana_magic_and_research(tmp_path: Path) -> None:
    """Continuous 360 ticks vs. 180 ticks + SQLite save/reload + 180 ticks yield identical simulation_hash & Arcana state."""
    db_a = Database(tmp_path / "det_v7_a.db")
    db_b = Database(tmp_path / "det_v7_b.db")
    eng_a = SimulationEngine(WorldRepository(db_a))
    eng_b = SimulationEngine(WorldRepository(db_b))

    wa = eng_a.create_world("Arcana Det A", "ARCANA-DET-01", "high_fantasy_isekai")
    wb = eng_b.create_world("Arcana Det B", "ARCANA-DET-01", "high_fantasy_isekai")
    eng_a.awaken_population(wa.world.id, 50, "balanced", None, None, True)
    eng_b.awaken_population(wb.world.id, 50, "balanced", None, None, True)

    for _ in range(360):
        eng_a.control("step")

    for _ in range(180):
        eng_b.control("step")
    eng_b.save_world(wb.world.id)

    eng_b2 = SimulationEngine(WorldRepository(db_b))
    eng_b2.load_world(wb.world.id)
    for _ in range(180):
        eng_b2.control("step")

    sa = eng_a.get_active_state()
    sb = eng_b2.get_active_state()
    assert sa is not None and sb is not None
    assert sa.world.simulation_hash == sb.world.simulation_hash
    assert sa.arcana == sb.arcana
    assert sa.economy == sb.economy
    assert sa.population.living == sb.population.living


def test_v07_arcana_api_endpoints_and_chronicle_report(tmp_path: Path) -> None:
    """All v0.7 REST routes (/arcana, /mages, /research, /magitech, /artifacts, /discoveries, /registries) work cleanly."""
    app = create_app(db_path=tmp_path / "v07_api.db")
    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["version"] == APP_VERSION
        assert h["milestone"] == "Sovereign Worlds — Imperial Edition"

        reg = client.get("/api/registries").json()
        assert len(reg["disciplines"]) == 10
        assert len(reg["spell_complexity_tiers"]) == 5
        assert len(reg["spells"]) >= 20
        assert len(reg["unique_skills"]) >= 8
        assert len(reg["enchantments"]) >= 7
        assert len(reg["technologies"]) >= 16
        assert len(reg["magitech_devices"]) >= 4

        created = client.post(
            "/api/worlds",
            json={"name": "Arcana API World", "seed": "ARCANA-API-01", "world_theme": "high_fantasy_isekai"},
        )
        assert created.status_code == 201
        wid = created.json()["world"]["id"]

        aw = client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 50, "allocation_mode": "balanced", "confirmed": True},
        )
        assert aw.status_code == 200

        ch = client.post("/api/simulation/chronicle", json={"years": 2})
        assert ch.status_code == 200
        for _ in range(160):
            if not client.get("/api/simulation/chronicle/status").json()["active"]:
                break
            time.sleep(0.05)

        summary = client.get("/api/simulation/chronicle/summary").json()
        assert summary["completed"] is True
        assert "magical_awakenings" in summary
        assert "technologies_discovered" in summary
        assert "spells_cast" in summary

        for path in (
            "/api/worlds/active/arcana",
            "/api/worlds/active/mages",
            "/api/worlds/active/research",
            "/api/worlds/active/magitech",
            "/api/worlds/active/artifacts",
            "/api/worlds/active/discoveries",
        ):
            r = client.get(path)
            assert r.status_code == 200, f"Failed route {path}: {r.text}"
