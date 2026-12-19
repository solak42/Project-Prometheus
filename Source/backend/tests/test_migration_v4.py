"""Automated tests for Schema v4 migration, founder preservation, save/load determinism & Chronicle API."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import time

from fastapi.testclient import TestClient

from app.main import create_app
from app.simulation.citizens import CitizenSystem
from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_v3_to_v4_migration_preserves_founders_and_grants_first_generation_title(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v3.db"
    gen_aethel = generate_world(seed="AWAKENING-002")
    gen_prom = generate_world(seed="PROMETHEUS-001")
    cs = CitizenSystem("AWAKENING-002", 64, 64, CitizenSystem.__init__.__defaults__ or None) if False else None

    # Build an authentic Schema v3 database using v0.3 table layout
    from app.simulation.species import get_default_species_registry

    registry = get_default_species_registry()
    cs = CitizenSystem("AWAKENING-002", 64, 64, registry)
    sample_founders = cs.awaken_founders("aethel-id", gen_aethel.tiles, 0, "high_fantasy_isekai", 12, "balanced")
    # Simulate v0.3 founders that did NOT yet have the First Generation title in progression.titles
    for f in sample_founders:
        f.progression.titles = []
        f.titles_earned = []

    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);")
            conn.execute(
                "INSERT INTO schema_migrations VALUES (1,'2026-12-16T00:00:00Z'),(2,'2026-12-16T01:00:00Z'),(3,'2026-12-16T02:00:00Z');"
            )
            conn.execute(
                """
                CREATE TABLE worlds (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, seed TEXT NOT NULL,
                    width INTEGER NOT NULL, height INTEGER NOT NULL, current_tick INTEGER NOT NULL DEFAULT 0,
                    world_hash TEXT NOT NULL, simulation_hash TEXT NOT NULL DEFAULT '',
                    world_theme TEXT NOT NULL DEFAULT 'natural_civilization',
                    awakened INTEGER NOT NULL DEFAULT 0, awakening_tick INTEGER,
                    summary_json TEXT NOT NULL,
                    autosave_interval INTEGER NOT NULL DEFAULT 30, last_autosave_tick INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE tiles (
                    world_id TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
                    biome TEXT NOT NULL, elevation REAL NOT NULL, moisture REAL NOT NULL, temperature REAL NOT NULL,
                    base_moisture REAL, base_temperature REAL, aridity REAL NOT NULL DEFAULT 0.0,
                    fertility REAL NOT NULL DEFAULT 0.5, seasonal_condition TEXT NOT NULL DEFAULT 'temperate',
                    mana_concentration REAL NOT NULL DEFAULT 0.0, water_kind TEXT NOT NULL DEFAULT 'land',
                    freshwater_amount INTEGER NOT NULL DEFAULT 0, max_freshwater_amount INTEGER NOT NULL DEFAULT 0,
                    resource_type TEXT NOT NULL, resource_amount INTEGER NOT NULL, max_resource_amount INTEGER,
                    PRIMARY KEY (world_id, x, y), FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE world_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL, tick INTEGER NOT NULL,
                    category TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE climate_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL, tick INTEGER NOT NULL,
                    year INTEGER NOT NULL, north_season TEXT NOT NULL, south_season TEXT NOT NULL,
                    mean_temperature REAL NOT NULL, north_temperature REAL NOT NULL, equator_temperature REAL NOT NULL,
                    south_temperature REAL NOT NULL, mean_moisture REAL NOT NULL, mean_aridity REAL NOT NULL,
                    mean_fertility REAL NOT NULL, renewable_total INTEGER NOT NULL, nonrenewable_total INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE citizens (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, species_id TEXT NOT NULL,
                    biological_sex TEXT NOT NULL, age_days INTEGER NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
                    health REAL NOT NULL, max_health REAL NOT NULL, mana REAL NOT NULL, max_mana REAL NOT NULL,
                    stamina REAL NOT NULL, max_stamina REAL NOT NULL, level INTEGER NOT NULL DEFAULT 1,
                    experience INTEGER NOT NULL DEFAULT 0, experience_to_next INTEGER NOT NULL DEFAULT 100,
                    class_designation TEXT NOT NULL DEFAULT 'Unawakened', occupation TEXT NOT NULL DEFAULT 'Wanderer',
                    life_status TEXT NOT NULL DEFAULT 'alive', cause_of_death TEXT, death_tick INTEGER,
                    current_action TEXT NOT NULL DEFAULT 'idle', decision_reason TEXT NOT NULL DEFAULT '',
                    attributes_json TEXT NOT NULL, aptitudes_json TEXT NOT NULL, traits_json TEXT NOT NULL,
                    needs_json TEXT NOT NULL, inventory_json TEXT NOT NULL, memory_json TEXT NOT NULL,
                    recent_positions_json TEXT NOT NULL, stuck_ticks INTEGER NOT NULL DEFAULT 0,
                    progression_json TEXT NOT NULL, recent_events_json TEXT NOT NULL,
                    PRIMARY KEY (world_id, id), FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                "INSERT INTO worlds VALUES ('aethel-id','Aethelgard Prime','AWAKENING-002',64,64,0,?,'','high_fantasy_isekai',1,0,?,30,0,'2026-12-16T00:00:00Z','2026-12-16T03:00:00Z');",
                (gen_aethel.world_hash, gen_aethel.summary.model_dump_json()),
            )
            conn.execute(
                "INSERT INTO worlds VALUES ('prom-id','Prometheus Prime','PROMETHEUS-001',64,64,210,?,'','natural_civilization',0,NULL,?,30,210,'2026-12-16T00:00:00Z','2026-12-16T02:00:00Z');",
                (gen_prom.world_hash, gen_prom.summary.model_dump_json()),
            )
            for wid, tiles in (("aethel-id", gen_aethel.tiles), ("prom-id", gen_prom.tiles)):
                conn.executemany(
                    "INSERT INTO tiles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);",
                    [
                        (
                            wid, t.x, t.y, t.biome, t.elevation, t.moisture, t.temperature,
                            t.base_moisture, t.base_temperature, t.aridity, t.fertility, t.seasonal_condition,
                            t.mana_concentration, t.water_kind, t.freshwater_amount, t.max_freshwater_amount,
                            t.resource_type, t.resource_amount, t.max_resource_amount,
                        )
                        for t in tiles
                    ],
                )
            conn.executemany(
                "INSERT INTO citizens VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);",
                [
                    (
                        "aethel-id", c.id, c.name, c.species_id, c.biological_sex, c.age_days, c.x, c.y,
                        c.health, c.max_health, c.mana, c.max_mana, c.stamina, c.max_stamina, c.level,
                        c.experience, c.experience_to_next, c.class_designation, c.occupation,
                        c.life_status, c.cause_of_death, c.death_tick, c.current_action, c.decision_reason,
                        c.attributes.model_dump_json(), c.aptitudes.model_dump_json(), c.traits.model_dump_json(),
                        c.needs.model_dump_json(), json.dumps(c.inventory),
                        json.dumps([m.model_dump() for m in c.memory]),
                        json.dumps(c.recent_positions), c.stuck_ticks,
                        c.progression.model_dump_json(),
                        json.dumps([e.model_dump() for e in c.recent_events]),
                    )
                    for c in sample_founders
                ],
            )
    finally:
        conn.close()

    # Open with current Database: must create integrity-checked backup from v3 and migrate cleanly
    db = Database(db_path=db_path)
    assert db.last_backup_path is not None and db.last_backup_path.exists()
    assert "pre_v" in db.last_backup_path.name and "_from_v3" in db.last_backup_path.name
    assert Database.verify_integrity(db.last_backup_path) is True
    assert Database.verify_integrity(db_path) is True

    eng = SimulationEngine(WorldRepository(db))
    aethel = eng.load_world("aethel-id")
    assert aethel is not None
    assert len(aethel.citizens) == 12
    assert aethel.world.world_hash == gen_aethel.world_hash
    by_id_orig = {f.id: f for f in sample_founders}
    for migrated in aethel.citizens:
        orig = by_id_orig[migrated.id]
        # Exact original identity, attributes, aptitudes, inventory, and coordinates preserved
        assert migrated.name == orig.name
        assert migrated.species_id == orig.species_id
        assert migrated.age_days == orig.age_days
        assert migrated.attributes == orig.attributes
        assert migrated.aptitudes == orig.aptitudes
        assert migrated.inventory == orig.inventory
        assert (migrated.x, migrated.y) == (orig.x, orig.y)
        assert migrated.level == 1
        assert any(t.title_id == "first_generation" for t in migrated.titles_earned)
        assert "First Generation" in migrated.progression.titles

    # Verify Prometheus Prime remained uninhabited Natural Civilization at tick 210
    prom = eng.load_world("prom-id")
    assert prom is not None
    assert prom.world.world_theme == "natural_civilization"
    assert prom.world.awakened is False
    assert prom.clock.tick == 210
    assert prom.citizens == []
    assert prom.world.world_hash == gen_prom.world_hash


def test_v04_saveload_determinism_across_relationships_and_progression(tmp_path: Path) -> None:
    db_a = Database(db_path=tmp_path / "det_a.db")
    db_b = Database(db_path=tmp_path / "det_b.db")
    eng_a = SimulationEngine(WorldRepository(db_a))
    eng_b = SimulationEngine(WorldRepository(db_b))

    wa = eng_a.create_world("Det A", seed="BLOODLINES-DET-42", world_theme="high_fantasy_isekai")
    wb = eng_b.create_world("Det B", seed="BLOODLINES-DET-42", world_theme="high_fantasy_isekai")

    eng_a.awaken_population(wa.world.id, 40, "balanced", confirmed=True)
    eng_b.awaken_population(wb.world.id, 40, "balanced", confirmed=True)

    # Engine A runs 120 ticks uninterrupted
    for _ in range(120):
        eng_a._advance_single_tick()

    # Engine B runs 60 ticks, saves, reloads from fresh engine instance, then runs 60 more ticks
    for _ in range(60):
        eng_b._advance_single_tick()
    eng_b.save_world(wb.world.id)

    eng_b2 = SimulationEngine(WorldRepository(Database(db_path=tmp_path / "det_b.db")))
    eng_b2.load_world(wb.world.id)
    for _ in range(60):
        eng_b2._advance_single_tick()

    state_a = eng_a.get_active_state()
    state_b = eng_b2.get_active_state()
    assert state_a is not None and state_b is not None
    assert state_a.world.simulation_hash == state_b.world.simulation_hash
    assert state_a.population.living == state_b.population.living
    assert state_a.population.total_births == state_b.population.total_births
    assert state_a.population.active_families == state_b.population.active_families


def test_v04_api_speeds_pagination_detail_family_tree_and_chronicle(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "v04_api.db")
    with TestClient(app) as client:
        # Registries endpoint
        reg = client.get("/api/registries")
        assert reg.status_code == 200
        assert len(reg.json()["skills"]) >= 34
        assert len(reg.json()["classes"]) >= 26

        # Create & awaken world
        created = client.post(
            "/api/worlds",
            json={"name": "Chronicle Test", "seed": "CHRON-001", "world_theme": "high_fantasy_isekai"},
        )
        assert created.status_code == 201
        wid = created.json()["world"]["id"]

        aw = client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 30, "allocation_mode": "balanced", "confirmed": True},
        )
        assert aw.status_code == 200

        # Test new high speeds including MAX (999)
        for spd in (25, 50, 100, 999):
            res = client.post("/api/simulation/control", json={"action": "set_speed", "speed": spd})
            assert res.status_code == 200
            assert res.json()["speed"] == spd

        # Run 1-year Chronicle Mode fast-forward via API
        ch = client.post("/api/simulation/chronicle", json={"years": 1})
        assert ch.status_code == 200
        assert ch.json()["target_tick"] == 360

        # Poll until Chronicle finishes (typically < 1 second for 30 citizens)
        for _ in range(80):
            st = client.get("/api/simulation/chronicle/status").json()
            if not st["active"]:
                break
            time.sleep(0.05)

        summary = client.get("/api/simulation/chronicle/summary").json()
        assert summary is not None
        assert summary["completed"] is True
        assert summary["end_tick"] == 360

        # Compact map frame & paginated directory
        frame = client.get("/api/worlds/active/map-frame").json()
        assert frame["tick"] == 360
        assert len(frame["markers"]) == frame["population"]["living"]

        paged = client.get("/api/worlds/active/citizens/paged?page=1&limit=10").json()
        assert paged["total"] >= 30
        assert len(paged["items"]) == 10

        first_cid = paged["items"][0]["id"]
        detail = client.get(f"/api/worlds/active/citizens/{first_cid}").json()
        assert detail["citizen"]["id"] == first_cid
        assert any(t["title_id"] == "first_generation" for t in detail["citizen"]["titles_earned"])

        tree = client.get(f"/api/worlds/active/citizens/{first_cid}/family-tree").json()
        assert tree["root_id"] == first_cid
        assert len(tree["nodes"]) >= 1

        notifs = client.get("/api/worlds/active/notifications").json()
        assert len(notifs) >= 1
