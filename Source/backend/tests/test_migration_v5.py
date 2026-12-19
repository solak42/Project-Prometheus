"""Version 0.5 Schema v4->v5 migration, world preservation, save/load determinism, and API tests."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.engine import SimulationEngine
from app.simulation.progression import ProgressionSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_v4_to_v5_migration_preserves_worlds_skills_and_zero_auto_spawning(tmp_path: Path) -> None:
    """Authentic Schema v4 DB migrates cleanly to v5 with verified backup, preserved historical ranks, and zero auto-spawns."""
    db_path = tmp_path / "legacy_v4.db"
    gen_aethel = generate_world(seed="AWAKENING-002")
    gen_prom = generate_world(seed="PROMETHEUS-001")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("AWAKENING-002", species, prog)
    cs = CitizenSystem("AWAKENING-002", 64, 64, species, prog, blood)
    founders = cs.awaken_founders("aethel-exp", gen_aethel.tiles, 0, "high_fantasy_isekai", 10, "balanced")

    # Build an authentic Schema v4 database using Database._apply_v1.._apply_v4
    helper = Database.__new__(Database)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);")
            helper._apply_v1(conn)
            helper._apply_v2(conn)
            helper._apply_v3(conn)
            helper._apply_v4(conn)
            for v in (1, 2, 3, 4):
                conn.execute("INSERT INTO schema_migrations VALUES (?, '2026-12-16T00:00:00Z');", (v,))

            conn.execute(
                """
                INSERT INTO worlds (
                    id, name, seed, width, height, current_tick, world_hash, summary_json,
                    created_at, updated_at, autosave_interval, last_autosave_tick,
                    world_theme, awakened, awakening_tick, simulation_hash
                ) VALUES (?, ?, ?, 64, 64, 3600, ?, ?, '2026-12-16T00:00:00Z', '2026-12-16T03:00:00Z',
                          30, 3600, 'high_fantasy_isekai', 1, 0, 'v04hash');
                """,
                ("aethel-exp", "Aethelgard — Bloodlines Experiment", "AWAKENING-002", gen_aethel.world_hash, gen_aethel.summary.model_dump_json()),
            )
            conn.execute(
                """
                INSERT INTO worlds (
                    id, name, seed, width, height, current_tick, world_hash, summary_json,
                    created_at, updated_at, autosave_interval, last_autosave_tick,
                    world_theme, awakened, awakening_tick, simulation_hash
                ) VALUES (?, ?, ?, 64, 64, 210, ?, ?, '2026-12-16T00:00:00Z', '2026-12-16T02:00:00Z',
                          30, 210, 'natural_civilization', 0, NULL, '');
                """,
                ("prom-id", "Prometheus Prime", "PROMETHEUS-001", gen_prom.world_hash, gen_prom.summary.model_dump_json()),
            )
            for wid, tiles in (("aethel-exp", gen_aethel.tiles), ("prom-id", gen_prom.tiles)):
                conn.executemany(
                    """
                    INSERT INTO tiles (
                        world_id, x, y, biome, elevation, moisture, temperature, resource_type, resource_amount,
                        base_moisture, base_temperature, aridity, fertility, max_resource_amount,
                        seasonal_condition, mana_concentration, water_kind, freshwater_amount, max_freshwater_amount
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);
                    """,
                    [
                        (
                            wid, t.x, t.y, t.biome, t.elevation, t.moisture, t.temperature,
                            t.resource_type, t.resource_amount, t.base_moisture, t.base_temperature,
                            t.aridity, t.fertility, t.max_resource_amount, t.seasonal_condition,
                            t.mana_concentration, t.water_kind, t.freshwater_amount, t.max_freshwater_amount,
                        )
                        for t in tiles
                    ],
                )
            conn.executemany(
                """
                INSERT INTO citizens (
                    world_id, id, name, species_id, biological_sex, age_days, x, y,
                    health, max_health, mana, max_mana, stamina, max_stamina,
                    level, experience, experience_to_next, class_designation, occupation,
                    life_status, cause_of_death, death_tick, current_action, decision_reason,
                    attributes_json, aptitudes_json, traits_json, needs_json, inventory_json,
                    memory_json, recent_positions_json, stuck_ticks, progression_json, recent_events_json,
                    life_stage, family_id, mother_id, father_id, partner_id,
                    pregnancy_ticks_remaining, pregnancy_partner_id, reproduction_cooldown,
                    visited_sectors_count, class_history_json, milestones_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);
                """,
                [
                    (
                        "aethel-exp", c.id, c.name, c.species_id, c.biological_sex, c.age_days, c.x, c.y,
                        c.health, c.max_health, c.mana, c.max_mana, c.stamina, c.max_stamina,
                        c.level, c.experience, c.experience_to_next, c.class_designation, c.occupation,
                        c.life_status, c.cause_of_death, c.death_tick, c.current_action, c.decision_reason,
                        c.attributes.model_dump_json(), c.aptitudes.model_dump_json(), c.traits.model_dump_json(),
                        c.needs.model_dump_json(), json.dumps(c.inventory),
                        json.dumps([m.model_dump() for m in c.memory]),
                        json.dumps(c.recent_positions), c.stuck_ticks,
                        c.progression.model_dump_json(),
                        json.dumps([e.model_dump() for e in c.recent_events]),
                        c.life_stage, c.family_id, c.mother_id, c.father_id, c.partner_id,
                        c.pregnancy_ticks_remaining, c.pregnancy_partner_id, c.reproduction_cooldown,
                        c.visited_sectors_count,
                        json.dumps([ch.model_dump() for ch in c.class_history]),
                        json.dumps([m.model_dump() for m in c.milestones]),
                    )
                    for c in founders
                ],
            )
            # Authentic v0.4 Rank S skill (1,950 XP earned under v0.4 rules)
            conn.execute(
                """
                INSERT INTO citizen_skills (world_id, citizen_id, skill_id, xp, rank, acquired_tick)
                VALUES ('aethel-exp', ?, 'foraging', 1950.0, 'S', 40);
                """,
                (founders[0].id,),
            )
    finally:
        conn.close()

    # Open with v0.5 Database -> must create verified pre_v5_from_v4 backup and migrate cleanly
    db = Database(db_path=db_path)
    assert db.last_backup_path is not None and db.last_backup_path.exists()
    assert "from_v4" in db.last_backup_path.name
    assert Database.verify_integrity(db.last_backup_path) is True
    assert Database.verify_integrity(db_path) is True

    eng = SimulationEngine(WorldRepository(db))
    exp = eng.load_world("aethel-exp")
    assert exp is not None
    assert exp.world.current_tick == 3600
    assert exp.world.world_hash == gen_aethel.world_hash
    assert len(exp.citizens) == 10
    # Zero auto-spawned settlements, buildings, farms, polities, or guilds!
    assert exp.civic.active_settlements == 0
    assert exp.civic.total_buildings == 0
    assert exp.civic.total_polities == 0
    assert exp.civic.active_guilds == 0

    # Historical Rank S preserved on the migrated v0.4 skill
    f0 = next(c for c in exp.citizens if c.id == founders[0].id)
    foraging = next(s for s in f0.skills if s.skill_id == "foraging")
    assert foraging.xp == 1950.0
    assert foraging.historical_highest_rank == "S"
    assert 0.0 <= f0.nomadic_preference <= 1.0

    # Prometheus Prime remains untouched and uninhabited at tick 210
    prom = eng.load_world("prom-id")
    assert prom is not None
    assert prom.world.current_tick == 210
    assert prom.world.awakened is False
    assert len(prom.citizens) == 0


def test_v05_saveload_determinism_across_civic_simulation(tmp_path: Path) -> None:
    """Saving and reloading mid-run produces bit-for-bit identical simulation_hash and civic state."""
    db_a = Database(db_path=tmp_path / "det_a.db")
    db_b = Database(db_path=tmp_path / "det_b.db")
    eng_a = SimulationEngine(WorldRepository(db_a))
    eng_b = SimulationEngine(WorldRepository(db_b))

    wa = eng_a.create_world("Det A", "KINGDOMS-DET-01", "high_fantasy_isekai")
    wb = eng_b.create_world("Det B", "KINGDOMS-DET-01", "high_fantasy_isekai")
    eng_a.awaken_population(wa.world.id, 48, "balanced", None, None, True)
    eng_b.awaken_population(wb.world.id, 48, "balanced", None, None, True)

    # Engine A runs 240 ticks uninterrupted
    for _ in range(240):
        eng_a.control("step")

    # Engine B runs 120 ticks, saves, reloads fresh from SQLite, then runs 120 more ticks
    for _ in range(120):
        eng_b.control("step")
    eng_b.save_world(wb.world.id)

    eng_b2 = SimulationEngine(WorldRepository(db_b))
    eng_b2.load_world(wb.world.id)
    for _ in range(120):
        eng_b2.control("step")

    state_a = eng_a.get_active_state()
    state_b = eng_b2.get_active_state()
    assert state_a is not None and state_b is not None
    assert state_a.world.simulation_hash == state_b.world.simulation_hash
    assert state_a.civic.active_settlements == state_b.civic.active_settlements
    assert state_a.civic.total_buildings == state_b.civic.total_buildings
    assert state_a.civic.settled_population == state_b.civic.settled_population
    assert state_a.civic.total_polities == state_b.civic.total_polities
    assert state_a.civic.active_guilds == state_b.civic.active_guilds
    assert state_a.population.living == state_b.population.living


def test_v05_civic_api_endpoints_and_chronicle_report(tmp_path: Path) -> None:
    """New v0.5 REST routes (/settlements, /polities, /guilds, /territory, /registries) & Chronicle report work cleanly."""
    app = create_app(db_path=tmp_path / "v05_api.db")
    with TestClient(app) as client:
        reg = client.get("/api/registries")
        assert reg.status_code == 200
        body = reg.json()
        assert len(body["buildings"]) == 15
        assert len(body["guild_types"]) == 9
        assert len(body["skills"]) >= 34
        assert len(body["classes"]) >= 26
        assert len(body["titles"]) >= 26

        created = client.post(
            "/api/worlds",
            json={"name": "Civic API World", "seed": "CIVIC-API-01", "world_theme": "high_fantasy_isekai"},
        )
        assert created.status_code == 201
        wid = created.json()["world"]["id"]

        aw = client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 60, "allocation_mode": "balanced", "confirmed": True},
        )
        assert aw.status_code == 200

        # Fast-forward 1 year via Chronicle Mode and verify expanded Chronicle summary fields
        ch = client.post("/api/simulation/chronicle", json={"years": 1})
        assert ch.status_code == 200
        assert ch.json()["target_tick"] == 360
        for _ in range(120):
            st = client.get("/api/simulation/chronicle/status").json()
            if not st["active"]:
                break
            time.sleep(0.05)
        summary = client.get("/api/simulation/chronicle/summary").json()
        assert summary is not None and summary["completed"] is True
        assert summary["end_tick"] - summary["start_tick"] == 360
        for key in (
            "settlements_founded",
            "settlements_abandoned",
            "start_settled",
            "end_settled",
            "buildings_constructed",
            "agricultural_harvest_total",
            "shortage_events",
            "leadership_changes",
            "polities_formed",
            "guilds_founded",
            "migrations",
        ):
            assert key in summary

        # Civic endpoints return valid JSON lists
        st_res = client.get("/api/worlds/active/settlements")
        assert st_res.status_code == 200
        assert isinstance(st_res.json(), list)

        pol_res = client.get("/api/worlds/active/polities")
        assert pol_res.status_code == 200
        assert isinstance(pol_res.json(), list)

        g_res = client.get("/api/worlds/active/guilds")
        assert g_res.status_code == 200
        assert isinstance(g_res.json(), list)

        ter_res = client.get("/api/worlds/active/territory")
        assert ter_res.status_code == 200
        assert isinstance(ter_res.json(), list)

        if st_res.json():
            sid = st_res.json()[0]["id"]
            det = client.get(f"/api/worlds/active/settlements/{sid}")
            assert det.status_code == 200
            assert det.json()["settlement"]["id"] == sid
