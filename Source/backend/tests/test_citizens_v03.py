"""Tests for v0.3 Awakening, autonomous AI, survival/mortality, save/load determinism, migration, and API."""

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models.schemas import APTITUDE_KEYS, ATTRIBUTE_KEYS, ELEMENTAL_AFFINITY_KEYS
from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_deterministic_awakening_and_duplicate_guard(tmp_path: Path) -> None:
    eng_a = SimulationEngine(WorldRepository(Database(tmp_path / "aw_a.db")))
    eng_b = SimulationEngine(WorldRepository(Database(tmp_path / "aw_b.db")))

    wa = eng_a.create_world(name="Aethel A", seed="AWAKEN-DET-01", world_theme="high_fantasy_isekai")
    wb = eng_b.create_world(name="Aethel B", seed="AWAKEN-DET-01", world_theme="high_fantasy_isekai")

    # Requires explicit confirmation
    with pytest.raises(ValueError):
        eng_a.awaken_population(wa.world.id, population_size=60, confirmed=False)

    sa = eng_a.awaken_population(wa.world.id, population_size=60, allocation_mode="balanced", confirmed=True)
    sb = eng_b.awaken_population(wb.world.id, population_size=60, allocation_mode="balanced", confirmed=True)

    assert len(sa.citizens) == 60
    assert len({c.id for c in sa.citizens}) == 60
    assert sa.world.simulation_hash == sb.world.simulation_hash
    assert sa.population.species_living == sb.population.species_living
    assert len(sa.population.species_living) == 6  # all 6 species allocated

    for ca, cb in zip(sa.citizens, sb.citizens):
        assert ca.id == cb.id
        assert ca.name == cb.name
        assert ca.species_id == cb.species_id
        assert (ca.x, ca.y) == (cb.x, cb.y)
        assert ca.level == 1 and ca.experience == 0
        assert ca.class_designation == "Unawakened"
        assert ca.progression.generation == 1
        assert ca.attributes == cb.attributes
        assert ca.aptitudes == cb.aptitudes
        for k in ATTRIBUTE_KEYS:
            assert 4 <= getattr(ca.attributes, k) <= 20
        for k in APTITUDE_KEYS:
            assert 0.0 <= getattr(ca.aptitudes, k) <= 1.0
        assert set(ca.progression.elemental_affinities.keys()) == set(ELEMENTAL_AFFINITY_KEYS)
        # Valid passable land spawn
        spawn_tile = sa.tiles[ca.y * 64 + ca.x]
        assert spawn_tile.biome != "water"

    # Prevent accidental duplicate founder awakening
    with pytest.raises(RuntimeError):
        eng_a.awaken_population(wa.world.id, population_size=20, confirmed=True)


def test_movement_resources_mortality_and_saveload_determinism(tmp_path: Path) -> None:
    db_cont = Database(tmp_path / "cont.db")
    db_split = Database(tmp_path / "split.db")

    eng_cont = SimulationEngine(WorldRepository(db_cont))
    eng_split = SimulationEngine(WorldRepository(db_split))

    w_cont = eng_cont.create_world(name="Cont", seed="SAVELOAD-V03-77", world_theme="high_fantasy_isekai")
    w_split = eng_split.create_world(name="Split", seed="SAVELOAD-V03-77", world_theme="high_fantasy_isekai")

    eng_cont.awaken_population(w_cont.world.id, population_size=40, allocation_mode="balanced", confirmed=True)
    eng_split.awaken_population(w_split.world.id, population_size=40, allocation_mode="balanced", confirmed=True)

    # Run continuous engine 60 ticks straight
    for _ in range(60):
        eng_cont.control("step")

    # Run split engine 30 ticks -> explicit save -> reload from fresh Database -> 30 more ticks
    for _ in range(30):
        eng_split.control("step")
    eng_split.save_world(w_split.world.id)

    reopened_eng = SimulationEngine(WorldRepository(Database(tmp_path / "split.db")))
    reloaded = reopened_eng.load_world(w_split.world.id)
    assert reloaded is not None
    assert reloaded.clock.tick == 30
    assert len(reloaded.citizens) == 40

    for _ in range(30):
        reopened_eng.control("step")

    final_cont = eng_cont.get_active_state()
    final_split = reopened_eng.get_active_state()
    assert final_cont is not None and final_split is not None

    # Save/load continuation MUST match uninterrupted run identically!
    assert final_cont.clock.tick == final_split.clock.tick == 60
    assert final_cont.world.world_hash == final_split.world.world_hash
    assert final_cont.world.simulation_hash == final_split.world.simulation_hash
    assert final_cont.population == final_split.population

    # Verify terrain restrictions (no citizen on water) & decision explanations present
    for c_cont, c_split in zip(final_cont.citizens, final_split.citizens):
        assert (c_cont.x, c_cont.y) == (c_split.x, c_split.y)
        assert c_cont.health == c_split.health
        assert c_cont.mana == c_split.mana
        assert c_cont.needs == c_split.needs
        assert c_cont.inventory == c_split.inventory
        assert len(c_cont.decision_reason) > 0
        tile = final_cont.tiles[c_cont.y * 64 + c_cont.x]
        assert tile.biome != "water"


def test_legitimate_mortality_causes_recorded(tmp_path: Path) -> None:
    eng = SimulationEngine(WorldRepository(Database(tmp_path / "mort.db")))
    w = eng.create_world(name="Harsh Check", seed="MORTALITY-TEST-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(w.world.id, population_size=2, allocation_mode="balanced", confirmed=True)

    # Deprive soul-0001 of inventory and set critical thirst/health to confirm legitimate dehydration death
    state = eng.get_active_state()
    assert state is not None
    victim = state.citizens[0]
    victim.inventory = {"food": 0, "water": 0}
    victim.needs.thirst = 0.0
    victim.health = 5.0
    # Move to dry land without freshwater if needed
    dry_tile = next(t for t in state.tiles if t.biome == "desert" and t.water_kind == "land")
    victim.x, victim.y = dry_tile.x, dry_tile.y

    eng.control("step")
    after = eng.get_active_state()
    assert after is not None
    dead = next(c for c in after.citizens if c.id == victim.id)
    assert dead.life_status == "deceased"
    assert dead.cause_of_death == "dehydration"
    assert dead.death_tick == 1
    assert any(ev.category == "DEATH" for ev in after.events)


def test_v2_to_v3_migration_preserves_uninhabited_prometheus_prime(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v2.db"
    gen = generate_world(seed="PROMETHEUS-001")
    world_id = "legacy-v2-prometheus-prime"

    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);")
            conn.execute("INSERT INTO schema_migrations VALUES (1, '2026-12-16T00:00:00Z'), (2, '2026-12-16T01:00:00Z');")
            conn.execute(
                """
                CREATE TABLE worlds (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, seed TEXT NOT NULL,
                    width INTEGER NOT NULL, height INTEGER NOT NULL, current_tick INTEGER NOT NULL DEFAULT 0,
                    world_hash TEXT NOT NULL, summary_json TEXT NOT NULL,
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
                "INSERT INTO worlds VALUES (?, 'Prometheus Prime', 'PROMETHEUS-001', 64, 64, 210, ?, ?, 30, 210, '2026-12-16T00:00:00Z', '2026-12-16T02:00:00Z');",
                (world_id, gen.world_hash, gen.summary.model_dump_json()),
            )
            conn.executemany(
                "INSERT INTO tiles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    (
                        world_id, t.x, t.y, t.biome, t.elevation, t.moisture, t.temperature,
                        t.base_moisture, t.base_temperature, t.aridity, t.fertility,
                        t.seasonal_condition, t.resource_type, t.resource_amount, t.max_resource_amount,
                    )
                    for t in gen.tiles
                ],
            )
    finally:
        conn.close()

    # Opening with v0.3+ Database must create pre_v*_from_v2 backup and migrate non-destructively
    db = Database(db_path=db_path)
    assert db.last_backup_path is not None and db.last_backup_path.exists()
    assert "pre_v" in db.last_backup_path.name and "_from_v2" in db.last_backup_path.name

    eng = SimulationEngine(WorldRepository(db))
    loaded = eng.load_world(world_id)
    assert loaded is not None
    assert loaded.world.name == "Prometheus Prime"
    assert loaded.world.world_hash == gen.world_hash
    assert loaded.clock.tick == 210
    assert loaded.world.world_theme == "natural_civilization"
    assert loaded.world.awakened is False
    assert loaded.citizens == []
    assert loaded.climate.mean_mana > 0.1
    assert loaded.climate.freshwater_tiles > 0


def test_v03_api_species_awakening_and_citizen_filters(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "v03_api.db")
    with TestClient(app) as client:
        sp = client.get("/api/species")
        assert sp.status_code == 200
        assert len(sp.json()) == 6

        # Default theme for newly created worlds is high_fantasy_isekai
        created = client.post("/api/worlds", json={"name": "Aincradia", "seed": "API-V03-TEST"})
        assert created.status_code == 201
        w = created.json()
        assert w["world"]["world_theme"] == "high_fantasy_isekai"
        assert w["world"]["awakened"] is False

        # Unconfirmed awakening rejected
        bad = client.post(
            f"/api/worlds/{w['world']['id']}/awaken",
            json={"population_size": 30, "confirmed": False},
        )
        assert bad.status_code == 400

        # Confirmed awakening succeeds
        ok = client.post(
            f"/api/worlds/{w['world']['id']}/awaken",
            json={"population_size": 30, "allocation_mode": "balanced", "confirmed": True},
        )
        assert ok.status_code == 200
        aw = ok.json()
        assert aw["world"]["awakened"] is True
        assert aw["population"]["living"] == 30
        assert len(aw["citizens"]) == 30

        # Duplicate awakening rejected with 409 Conflict
        dup = client.post(
            f"/api/worlds/{w['world']['id']}/awaken",
            json={"population_size": 10, "confirmed": True},
        )
        assert dup.status_code == 409

        # Directory filters work
        elves = client.get("/api/worlds/active/citizens?species_id=elf&life_status=alive")
        assert elves.status_code == 200
        assert len(elves.json()) == 5
