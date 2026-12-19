"""Tests for v0.1 -> v0.2 SQLite migration, pre-migration backup, and seasonal/periodic autosave."""

import sqlite3
from pathlib import Path

from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _create_legacy_v1_database(db_path: Path) -> tuple[str, str]:
    """Build an authentic v0.1.0 SQLite database containing a saved Prometheus Prime world."""
    generated = generate_world(seed="PROMETHEUS-001")
    world_id = "legacy-prometheus-prime-v01"
    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute(
                "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);"
            )
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (1, '2026-12-16T00:00:00Z');"
            )
            conn.execute(
                """
                CREATE TABLE worlds (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    seed TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    current_tick INTEGER NOT NULL DEFAULT 0,
                    world_hash TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE tiles (
                    world_id TEXT NOT NULL,
                    x INTEGER NOT NULL,
                    y INTEGER NOT NULL,
                    biome TEXT NOT NULL,
                    elevation REAL NOT NULL,
                    moisture REAL NOT NULL,
                    temperature REAL NOT NULL,
                    resource_type TEXT NOT NULL,
                    resource_amount INTEGER NOT NULL,
                    PRIMARY KEY (world_id, x, y),
                    FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE world_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    world_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                """
                INSERT INTO worlds VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    world_id,
                    "Prometheus Prime",
                    generated.seed,
                    64,
                    64,
                    81,
                    generated.world_hash,
                    generated.summary.model_dump_json(),
                    "2026-12-16T19:44:11Z",
                    "2026-12-16T19:47:37Z",
                ),
            )
            conn.executemany(
                "INSERT INTO tiles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    (
                        world_id,
                        t.x,
                        t.y,
                        t.biome,
                        t.elevation,
                        t.base_moisture,
                        t.base_temperature,
                        t.resource_type,
                        t.max_resource_amount,
                    )
                    for t in generated.tiles
                ],
            )
            conn.execute(
                "INSERT INTO world_events (world_id, tick, category, message, created_at) VALUES (?, 0, 'GENESIS', 'Legacy v0.1 genesis', '2026-12-16T19:44:11Z');",
                (world_id,),
            )
    finally:
        conn.close()
    return world_id, generated.world_hash


def test_v1_to_v2_migration_creates_backup_and_preserves_world(tmp_path: Path) -> None:
    db_path = tmp_path / "prometheus.db"
    world_id, expected_hash = _create_legacy_v1_database(db_path)

    # Opening with v0.2 Database must back up first, then migrate non-destructively
    db = Database(db_path=db_path)
    assert db.last_backup_path is not None
    assert db.last_backup_path.exists()
    assert "pre_v" in db.last_backup_path.name

    # Confirm the backup itself is a valid readable SQLite database containing the v1 world
    bconn = sqlite3.connect(str(db.last_backup_path))
    try:
        row = bconn.execute("SELECT name, seed, current_tick FROM worlds WHERE id = ?;", (world_id,)).fetchone()
        assert row == ("Prometheus Prime", "PROMETHEUS-001", 81)
    finally:
        bconn.close()

    # Load migrated world via v0.2 SimulationEngine
    repo = WorldRepository(db)
    engine = SimulationEngine(repo)
    loaded = engine.load_world(world_id)
    assert loaded is not None
    assert loaded.world.name == "Prometheus Prime"
    assert loaded.world.seed == "PROMETHEUS-001"
    assert loaded.world.world_hash == expected_hash
    assert loaded.clock.tick == 81
    assert len(loaded.tiles) == 4096
    assert len(loaded.climate_history) >= 1


def test_seasonal_and_periodic_autosave_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "autosave_test.db"
    db = Database(db_path=db_path)
    repo = WorldRepository(db)
    engine = SimulationEngine(repo)

    created = engine.create_world(name="Autosave World", seed="AUTOSAVE-SEED-90")
    world_id = created.world.id

    # Configure periodic autosave to every 15 ticks
    engine.control("set_autosave", autosave_interval=15)
    assert engine.get_autosave_status().interval_ticks == 15

    # Step 15 ticks -> periodic autosave must fire and persist tick=15 on disk
    for _ in range(15):
        engine.control("step")

    assert engine.get_autosave_status().last_saved_tick == 15
    assert engine.get_autosave_status().last_save_reason == "PERIODIC"
    assert engine.get_autosave_status().dirty is False

    reopened_repo = WorldRepository(Database(db_path=db_path))
    persisted = reopened_repo.get_world(world_id)
    assert persisted is not None
    assert persisted[0].current_tick == 15

    # Step remaining 75 ticks to tick 90 -> seasonal autosave (90-tick boundary) must fire
    for _ in range(75):
        engine.control("step")

    assert engine.get_clock_state().tick == 90
    assert engine.get_autosave_status().last_saved_tick == 90
    assert engine.get_autosave_status().last_save_reason == "SEASONAL"
    assert engine.get_autosave_status().dirty is False

    persisted_90 = reopened_repo.get_world(world_id)
    assert persisted_90 is not None
    assert persisted_90[0].current_tick == 90
    categories = {ev.category for ev in persisted_90[2]}
    assert {"SEASON", "ECOLOGY", "AUTOSAVE"}.issubset(categories)
    assert len(reopened_repo.get_climate_history(world_id)) == 2  # tick 0 and tick 90
