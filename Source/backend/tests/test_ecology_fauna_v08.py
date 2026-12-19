"""Phase A verification tests for Project Prometheus v0.8: Legends (Schema v8, Opt-In Gate & Fauna Ecology)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.core.config import MONSTER_MAX_OVERWORLD, MONSTER_SETTLEMENT_BUFFER, WILDLIFE_MAX_GROUPS_WORLD
from app.simulation.engine import SimulationEngine
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository


def test_schema_v8_migration_preserves_legacy_world_without_auto_ecosystems(tmp_path: Path) -> None:
    """Migrating a v7 database to v8 must create backup, preserve worlds, and keep ecosystems_initialized=False."""
    db_path = tmp_path / "legacy_v7.db"
    db = Database(db_path)
    repo = WorldRepository(db)
    engine = SimulationEngine(repo)
    state = engine.create_world("Legacy Aethelgard", seed="LEGACY-V7-SEED", world_theme="high_fantasy_isekai")
    world_id = state.world.id
    orig_hash = state.world.world_hash

    # Simulate a pre-v8 database state (version 7, no v8 tables/columns filled, ecosystems_initialized=0)
    conn = sqlite3.connect(str(db_path))
    with conn:
        conn.execute("DELETE FROM wildlife_entities WHERE world_id = ?;", (world_id,))
        conn.execute("DELETE FROM monsters WHERE world_id = ?;", (world_id,))
        conn.execute("UPDATE worlds SET ecosystems_initialized = 0 WHERE id = ?;", (world_id,))
        conn.execute("DELETE FROM schema_migrations WHERE version >= 8;")
    conn.close()

    # Re-open Database -> triggers pre_v8_from_v7 backup + idempotent _apply_v8
    db2 = Database(db_path)
    assert SCHEMA_VERSION >= 8
    assert db2.last_backup_path is not None and db2.last_backup_path.exists()
    assert Database.verify_integrity(db2.last_backup_path)

    repo2 = WorldRepository(db2)
    engine2 = SimulationEngine(repo2)
    loaded = engine2.load_world(world_id)
    assert loaded is not None
    assert loaded.world.world_hash == orig_hash
    assert loaded.world.ecosystems_initialized is False
    assert len(loaded.wildlife) == 0
    assert len(loaded.monsters) == 0

    # Advancing ticks on a migrated world must NOT spawn wildlife or monsters automatically
    for _ in range(30):
        engine2.control("step")
    st_after = engine2.get_active_state()
    assert st_after is not None
    assert st_after.world.ecosystems_initialized is False
    assert len(st_after.wildlife) == 0
    assert len(st_after.monsters) == 0

    # Calling opt-in without confirmation must be rejected
    with pytest.raises(ValueError):
        engine2.initialize_legends_ecosystems(world_id, confirmed=False)

    # Explicit confirmation initializes ecosystems cleanly while preserving terrain hash
    inited = engine2.initialize_legends_ecosystems(world_id, confirmed=True)
    assert inited.world.ecosystems_initialized is True
    assert inited.world.world_hash == orig_hash
    assert len(inited.wildlife) > 0
    assert len(inited.monsters) > 0


def test_theme_separation_natural_civilization_has_zero_monsters(tmp_path: Path) -> None:
    """Natural Civilization worlds initialize wildlife only and strictly zero fantasy monsters across decades."""
    db = Database(tmp_path / "nat_v08.db")
    engine = SimulationEngine(WorldRepository(db))
    state = engine.create_world("Natural Terra", seed="NAT-ECO-01", world_theme="natural_civilization")
    assert state.world.ecosystems_initialized is True
    assert len(state.wildlife) > 0
    assert len(state.monsters) == 0

    # Run 2 simulated years (720 ticks)
    for _ in range(720):
        engine._advance_single_tick(in_chronicle=True)

    final_state = engine.get_active_state()
    assert final_state is not None
    assert len(final_state.monsters) == 0
    assert 0 < len(final_state.wildlife) <= WILDLIFE_MAX_GROUPS_WORLD
    # Verify tile food and mana never go negative
    assert all(t.resource_amount >= 0 for t in final_state.tiles)
    assert all((t.mana_reserve or 0.0) >= 0.0 for t in final_state.tiles)


def test_fantasy_ecology_determinism_and_carrying_capacity(tmp_path: Path) -> None:
    """Identical seeds produce bit-for-bit identical fauna states, bounded populations, and conserved mana."""
    db1 = Database(tmp_path / "fan1.db")
    db2 = Database(tmp_path / "fan2.db")
    e1 = SimulationEngine(WorldRepository(db1))
    e2 = SimulationEngine(WorldRepository(db2))

    s1 = e1.create_world("Aethelgard Det", seed="LEGENDS-DET-01", world_theme="high_fantasy_isekai")
    s2 = e2.create_world("Aethelgard Det", seed="LEGENDS-DET-01", world_theme="high_fantasy_isekai")
    assert s1.world.world_hash == s2.world.world_hash
    assert len(s1.wildlife) == len(s2.wildlife) > 0
    assert len(s1.monsters) == len(s2.monsters) > 0

    for _ in range(360):
        e1._advance_single_tick(in_chronicle=True)
        e2._advance_single_tick(in_chronicle=True)

    # Save & reload engine 1 to confirm SQLite persistence preserves exact simulation_hash
    e1.save_world(s1.world.id)
    e1_reloaded = SimulationEngine(WorldRepository(db1))
    r1 = e1_reloaded.load_world(s1.world.id)
    assert r1 is not None

    st1 = e1.get_active_state()
    st2 = e2.get_active_state()
    assert st1 is not None and st2 is not None
    assert st1.world.simulation_hash == st2.world.simulation_hash
    assert r1.world.simulation_hash == st1.world.simulation_hash
    assert len(st1.wildlife) <= WILDLIFE_MAX_GROUPS_WORLD
    assert len([m for m in st1.monsters if m.status == "alive"]) <= MONSTER_MAX_OVERWORLD
    assert e1._settlement_system is not None
    assert e1._settlement_system.ledger.mana_drawn_from_tiles >= 0.0
