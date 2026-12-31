"""Version 0.6 Schema v5 -> v6 non-destructive migration, save/load determinism & REST API tests."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import time

from fastapi.testclient import TestClient

from app.core.config import APP_VERSION
from app.main import create_app
from app.simulation.citizens import CitizenSystem
from app.simulation.engine import SimulationEngine
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository


def _create_authentic_v5_db(db_path: Path) -> tuple[str, str]:
    """Create an authentic Schema v5 SQLite database mirroring the 3 preserved user worlds."""
    gen_aethel = generate_world(seed="AWAKENING-002")
    gen_prom = generate_world(seed="PROMETHEUS-001")
    species = get_default_species_registry()
    cs = CitizenSystem("AWAKENING-002", 64, 64, species)
    founders = cs.awaken_founders("aethel-exp", gen_aethel.tiles, 0, "high_fantasy_isekai", 10, "balanced")

    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
                INSERT INTO schema_migrations (version, applied_at) VALUES
                    (1, '2026-12-16T00:00:00Z'),
                    (2, '2026-12-16T00:00:00Z'),
                    (3, '2026-12-16T00:00:00Z'),
                    (4, '2026-12-16T00:00:00Z'),
                    (5, '2026-12-17T00:00:00Z');
                CREATE TABLE worlds (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, seed TEXT NOT NULL,
                    width INTEGER NOT NULL, height INTEGER NOT NULL, current_tick INTEGER NOT NULL DEFAULT 0,
                    world_hash TEXT NOT NULL, summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    autosave_interval INTEGER NOT NULL DEFAULT 30, last_autosave_tick INTEGER NOT NULL DEFAULT 0,
                    world_theme TEXT NOT NULL DEFAULT 'high_fantasy_isekai',
                    awakened INTEGER NOT NULL DEFAULT 0, awakening_tick INTEGER,
                    simulation_hash TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE tiles (
                    world_id TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
                    biome TEXT NOT NULL, elevation REAL NOT NULL, moisture REAL NOT NULL, temperature REAL NOT NULL,
                    resource_type TEXT, resource_amount INTEGER NOT NULL DEFAULT 0,
                    base_moisture REAL NOT NULL DEFAULT 0.5, base_temperature REAL NOT NULL DEFAULT 0.5,
                    aridity REAL NOT NULL DEFAULT 0.0, fertility REAL NOT NULL DEFAULT 0.5,
                    max_resource_amount INTEGER NOT NULL DEFAULT 0, seasonal_condition TEXT NOT NULL DEFAULT 'temperate',
                    mana_concentration REAL NOT NULL DEFAULT 0.0, water_kind TEXT NOT NULL DEFAULT 'land',
                    freshwater_amount INTEGER NOT NULL DEFAULT 0, max_freshwater_amount INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (world_id, x, y)
                );
                CREATE TABLE citizens (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, species_id TEXT NOT NULL,
                    biological_sex TEXT NOT NULL, age_days INTEGER NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
                    health REAL NOT NULL, max_health REAL NOT NULL, mana REAL NOT NULL, max_mana REAL NOT NULL,
                    stamina REAL NOT NULL, max_stamina REAL NOT NULL, level INTEGER NOT NULL,
                    experience INTEGER NOT NULL, experience_to_next INTEGER NOT NULL,
                    class_designation TEXT NOT NULL, occupation TEXT NOT NULL, life_status TEXT NOT NULL,
                    cause_of_death TEXT, death_tick INTEGER, current_action TEXT NOT NULL, decision_reason TEXT NOT NULL,
                    attributes_json TEXT NOT NULL, aptitudes_json TEXT NOT NULL, traits_json TEXT NOT NULL,
                    needs_json TEXT NOT NULL, inventory_json TEXT NOT NULL, memory_json TEXT NOT NULL,
                    recent_positions_json TEXT NOT NULL, stuck_ticks INTEGER NOT NULL DEFAULT 0,
                    progression_json TEXT NOT NULL, recent_events_json TEXT NOT NULL,
                    life_stage TEXT NOT NULL DEFAULT 'adulthood', family_id TEXT, mother_id TEXT, father_id TEXT,
                    partner_id TEXT, pregnancy_ticks_remaining INTEGER NOT NULL DEFAULT 0,
                    pregnancy_partner_id TEXT, reproduction_cooldown INTEGER NOT NULL DEFAULT 0,
                    visited_sectors_count INTEGER NOT NULL DEFAULT 1,
                    class_history_json TEXT NOT NULL DEFAULT '[]', milestones_json TEXT NOT NULL DEFAULT '[]',
                    home_settlement_id TEXT, guild_id TEXT, nomadic_preference REAL NOT NULL DEFAULT 0.2,
                    PRIMARY KEY (world_id, id)
                );
                CREATE TABLE citizen_skills (
                    world_id TEXT NOT NULL, citizen_id TEXT NOT NULL, skill_id TEXT NOT NULL,
                    xp REAL NOT NULL DEFAULT 0.0, rank TEXT NOT NULL DEFAULT 'F',
                    acquired_tick INTEGER NOT NULL DEFAULT 0, historical_highest_rank TEXT NOT NULL DEFAULT 'F',
                    PRIMARY KEY (world_id, citizen_id, skill_id)
                );
                CREATE TABLE citizen_titles (
                    world_id TEXT NOT NULL, citizen_id TEXT NOT NULL, title_id TEXT NOT NULL,
                    title_name TEXT NOT NULL, reason TEXT NOT NULL, earned_tick INTEGER NOT NULL,
                    PRIMARY KEY (world_id, citizen_id, title_id)
                );
                CREATE TABLE families (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, surname TEXT NOT NULL, species_id TEXT NOT NULL,
                    founded_tick INTEGER NOT NULL, founder_a_id TEXT, founder_b_id TEXT,
                    PRIMARY KEY (world_id, id)
                );
                CREATE TABLE relationships (
                    world_id TEXT NOT NULL, citizen_a_id TEXT NOT NULL, citizen_b_id TEXT NOT NULL,
                    familiarity REAL NOT NULL DEFAULT 0.0, trust REAL NOT NULL DEFAULT 0.0,
                    friendship REAL NOT NULL DEFAULT 0.0, respect REAL NOT NULL DEFAULT 0.0,
                    affection REAL NOT NULL DEFAULT 0.0, rivalry REAL NOT NULL DEFAULT 0.0,
                    family_bond TEXT NOT NULL DEFAULT 'none', last_interaction_tick INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (world_id, citizen_a_id, citizen_b_id)
                );
                CREATE TABLE mentorships (
                    world_id TEXT NOT NULL, mentor_id TEXT NOT NULL, student_id TEXT NOT NULL,
                    skill_id TEXT NOT NULL, sessions_count INTEGER NOT NULL DEFAULT 1,
                    started_tick INTEGER NOT NULL, last_session_tick INTEGER NOT NULL,
                    PRIMARY KEY (world_id, mentor_id, student_id, skill_id)
                );
                CREATE TABLE settlements (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, tier TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active', is_capital INTEGER NOT NULL DEFAULT 0,
                    x INTEGER NOT NULL, y INTEGER NOT NULL, founded_tick INTEGER NOT NULL,
                    abandoned_tick INTEGER, zero_pop_ticks INTEGER NOT NULL DEFAULT 0,
                    founder_ids_json TEXT NOT NULL DEFAULT '[]', polity_id TEXT, polity_name TEXT,
                    governance_type TEXT NOT NULL DEFAULT 'informal_leadership', leader_id TEXT, leader_name TEXT,
                    council_ids_json TEXT NOT NULL DEFAULT '[]', legitimacy REAL NOT NULL DEFAULT 0.5,
                    reserves_json TEXT NOT NULL DEFAULT '{}', housing_capacity INTEGER NOT NULL DEFAULT 0,
                    total_harvested INTEGER NOT NULL DEFAULT 0, total_spoiled INTEGER NOT NULL DEFAULT 0,
                    shortage_ticks INTEGER NOT NULL DEFAULT 0, leadership_history_json TEXT NOT NULL DEFAULT '[]',
                    knowledge_archive_json TEXT NOT NULL DEFAULT '[]', recent_history_json TEXT NOT NULL DEFAULT '[]',
                    PRIMARY KEY (world_id, id)
                );
                CREATE TABLE buildings (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, settlement_id TEXT NOT NULL,
                    building_type TEXT NOT NULL, name TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'under_construction', work_progress REAL NOT NULL DEFAULT 0.0,
                    work_required REAL NOT NULL DEFAULT 10.0, condition REAL NOT NULL DEFAULT 1.0,
                    built_tick INTEGER, PRIMARY KEY (world_id, id)
                );
                CREATE TABLE farm_plots (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, settlement_id TEXT NOT NULL,
                    x INTEGER NOT NULL, y INTEGER NOT NULL, crop_state TEXT NOT NULL DEFAULT 'fallow',
                    growth_progress REAL NOT NULL DEFAULT 0.0, planted_tick INTEGER,
                    fertility_snapshot REAL NOT NULL DEFAULT 0.5, total_harvested INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (world_id, id)
                );
                CREATE TABLE polities (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, polity_type TEXT NOT NULL,
                    capital_settlement_id TEXT NOT NULL, leader_id TEXT, leader_name TEXT,
                    founded_tick INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'active',
                    color TEXT NOT NULL DEFAULT '#22D3EE', member_settlement_ids_json TEXT NOT NULL DEFAULT '[]',
                    total_population INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (world_id, id)
                );
                CREATE TABLE guilds (
                    world_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, guild_type TEXT NOT NULL,
                    guild_type_name TEXT NOT NULL, purpose TEXT NOT NULL, home_settlement_id TEXT,
                    home_settlement_name TEXT, leader_id TEXT, leader_name TEXT, founded_tick INTEGER NOT NULL,
                    guild_rank TEXT NOT NULL DEFAULT 'F', reputation REAL NOT NULL DEFAULT 0.1,
                    member_count INTEGER NOT NULL DEFAULT 0, members_json TEXT NOT NULL DEFAULT '[]',
                    activity_log_json TEXT NOT NULL DEFAULT '[]', PRIMARY KEY (world_id, id)
                );
                CREATE TABLE notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL, tick INTEGER NOT NULL,
                    category TEXT NOT NULL, title TEXT NOT NULL, message TEXT NOT NULL,
                    citizen_id TEXT, created_at TEXT NOT NULL
                );
                CREATE TABLE population_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL, tick INTEGER NOT NULL,
                    year INTEGER NOT NULL, living INTEGER NOT NULL, deceased INTEGER NOT NULL,
                    births INTEGER NOT NULL, families INTEGER NOT NULL, max_generation INTEGER NOT NULL,
                    average_level REAL NOT NULL
                );
                CREATE TABLE climate_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL, tick INTEGER NOT NULL,
                    year INTEGER NOT NULL, north_season TEXT NOT NULL, south_season TEXT NOT NULL,
                    mean_temperature REAL NOT NULL, north_temperature REAL NOT NULL,
                    equator_temperature REAL NOT NULL, south_temperature REAL NOT NULL,
                    mean_moisture REAL NOT NULL, mean_aridity REAL NOT NULL, mean_fertility REAL NOT NULL,
                    renewable_total INTEGER NOT NULL, nonrenewable_total INTEGER NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE world_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL, tick INTEGER NOT NULL,
                    category TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL
                );
                """
            )
            now = "2026-12-17T01:00:00Z"
            conn.execute(
                """
                INSERT INTO worlds VALUES (
                    'aethel-exp', 'Aethelgard — Bloodlines Experiment', 'AWAKENING-002', 64, 64, 7200,
                    ?, ?, ?, ?, 30, 7200, 'high_fantasy_isekai', 1, 0, 'v5hash'
                );
                """,
                (gen_aethel.world_hash, gen_aethel.summary.model_dump_json(), now, now),
            )
            conn.execute(
                """
                INSERT INTO worlds VALUES (
                    'prom-id', 'Prometheus Prime', 'PROMETHEUS-001', 64, 64, 210,
                    ?, ?, ?, ?, 30, 210, 'natural_civilization', 0, NULL, ''
                );
                """,
                (gen_prom.world_hash, gen_prom.summary.model_dump_json(), now, now),
            )
            for wid, tiles in (("aethel-exp", gen_aethel.tiles), ("prom-id", gen_prom.tiles)):
                conn.executemany(
                    "INSERT INTO tiles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);",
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
            conn.execute(
                """
                INSERT INTO settlements (
                    world_id, id, name, tier, status, is_capital, x, y, founded_tick,
                    reserves_json, housing_capacity
                ) VALUES ('aethel-exp', 'set-0001', 'Dawnwatch', 'village', 'active', 1, 20, 20, 120,
                    '{"food":42,"water":28,"timber":18,"stone":12,"clay":6,"food_capacity":140,"water_capacity":80,"material_capacity":120}',
                    20);
                """
            )
            conn.executemany(
                """
                INSERT INTO citizens VALUES (
                    ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?
                );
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
                        c.visited_sectors_count, "[]", "[]", "set-0001", None, 0.15,
                    )
                    for c in founders
                ],
            )
    finally:
        conn.close()
    return gen_aethel.world_hash, gen_prom.world_hash


def test_v5_to_v6_migration_creates_verified_backup_and_grants_zero_auto_wealth(tmp_path: Path) -> None:
    """Schema v5 -> v6 creates integrity-checked backup, preserves worlds & zero auto-granted coins/items/markets."""
    db_path = tmp_path / "prometheus_v5.db"
    aethel_hash, prom_hash = _create_authentic_v5_db(db_path)

    db = Database(db_path=db_path)
    assert SCHEMA_VERSION >= 6
    assert db.last_backup_path is not None and db.last_backup_path.exists()
    assert "pre_v" in db.last_backup_path.name and "_from_v5" in db.last_backup_path.name
    assert Database.verify_integrity(db.last_backup_path) is True
    assert Database.verify_integrity(db_path) is True

    eng = SimulationEngine(WorldRepository(db))
    exp = eng.load_world("aethel-exp")
    assert exp is not None
    assert exp.world.current_tick == 7200
    assert exp.world.world_hash == aethel_hash
    assert len(exp.citizens) == 10
    assert len(exp.settlements) == 1
    assert exp.settlements[0].name == "Dawnwatch"
    # ZERO auto-granted currency, items, markets, trade routes, or caravans!
    assert exp.economy.total_currency_copper == 0
    assert exp.economy.total_items == 0
    assert exp.economy.active_markets == 0
    assert exp.economy.active_trade_routes == 0
    assert exp.economy.active_caravans == 0
    assert all(c.copper_balance == 0 for c in exp.citizens)
    assert exp.settlements[0].treasury_copper == 0
    assert exp.settlements[0].currency_issuing is False
    assert exp.settlements[0].currency_accepted is False

    prom = eng.load_world("prom-id")
    assert prom is not None
    assert prom.world.current_tick == 210
    assert prom.world.world_hash == prom_hash
    assert prom.world.awakened is False


def test_v06_saveload_determinism_across_economy_crafting_and_trade(tmp_path: Path) -> None:
    """Saving and reloading mid-run produces bit-for-bit identical v0.6 simulation_hash and economic state."""
    db_a = Database(db_path=tmp_path / "det_v6_a.db")
    db_b = Database(db_path=tmp_path / "det_v6_b.db")
    eng_a = SimulationEngine(WorldRepository(db_a))
    eng_b = SimulationEngine(WorldRepository(db_b))

    wa = eng_a.create_world("Det A", "PROSPERITY-DET-01", "high_fantasy_isekai")
    wb = eng_b.create_world("Det B", "PROSPERITY-DET-01", "high_fantasy_isekai")
    eng_a.awaken_population(wa.world.id, 60, "balanced", None, None, True)
    eng_b.awaken_population(wb.world.id, 60, "balanced", None, None, True)

    # Engine A runs 360 ticks uninterrupted
    for _ in range(360):
        eng_a.control("step")

    # Engine B runs 180 ticks, saves, reloads fresh from SQLite, then runs 180 more ticks
    for _ in range(180):
        eng_b.control("step")
    eng_b.save_world(wb.world.id)

    eng_b2 = SimulationEngine(WorldRepository(db_b))
    eng_b2.load_world(wb.world.id)
    for _ in range(180):
        eng_b2.control("step")

    state_a = eng_a.get_active_state()
    state_b = eng_b2.get_active_state()
    assert state_a is not None and state_b is not None
    assert state_a.world.simulation_hash == state_b.world.simulation_hash
    assert state_a.economy == state_b.economy
    assert state_a.civic == state_b.civic
    assert state_a.population.living == state_b.population.living


def test_v06_economy_api_endpoints_and_chronicle_report(tmp_path: Path) -> None:
    """All v0.6 REST endpoints (/economy, /trade-routes, /caravans, /items, /transactions, /unclaimed-estates) & Chronicle work cleanly."""
    app = create_app(db_path=tmp_path / "v06_api.db")
    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["version"] == APP_VERSION
        assert h["milestone"] == "Sovereign Worlds — Imperial Edition"

        reg = client.get("/api/registries").json()
        assert len(reg["commodities"]) >= 13
        assert len(reg["recipes"]) >= 23
        assert len(reg["item_templates"]) >= 17
        assert len(reg["buildings"]) >= 15
        assert len(reg["guild_types"]) >= 9
        assert len(reg["skills"]) >= 34
        assert len(reg["classes"]) >= 26
        assert len(reg["titles"]) >= 26

        created = client.post(
            "/api/worlds",
            json={"name": "Prosperity API World", "seed": "PROSP-API-01", "world_theme": "high_fantasy_isekai"},
        )
        assert created.status_code == 201
        wid = created.json()["world"]["id"]

        aw = client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 60, "allocation_mode": "balanced", "confirmed": True},
        )
        assert aw.status_code == 200

        ch = client.post("/api/simulation/chronicle", json={"years": 1})
        assert ch.status_code == 200
        for _ in range(120):
            if not client.get("/api/simulation/chronicle/status").json()["active"]:
                break
            time.sleep(0.05)

        summary = client.get("/api/simulation/chronicle/summary").json()
        assert summary is not None
        for key in (
            "currencies_adopted",
            "markets_opened",
            "trade_transactions",
            "items_crafted",
            "goods_refined",
            "trade_routes_established",
            "caravans_completed",
            "currency_minted",
            "notable_items_crafted",
        ):
            assert key in summary

        assert client.get("/api/worlds/active/economy").status_code == 200
        assert client.get("/api/worlds/active/trade-routes").status_code == 200
        assert client.get("/api/worlds/active/caravans").status_code == 200
        assert client.get("/api/worlds/active/items").status_code == 200
        assert client.get("/api/worlds/active/transactions").status_code == 200
        assert client.get("/api/worlds/active/unclaimed-estates").status_code == 200
