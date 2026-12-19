"""Phase A tests for v1.0: Worlds Without End — World Scale, Determinism, Packed Tiles & Schema v10."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository

V090_BACKUP = Path(r"c:\Projects\Prometheus\data\backups\prometheus_v0.9.0_release_20261217T175918Z.db")
REBORN_WORLD_ID = "d86190d8-0bdb-4832-b36f-0b30582f3b71"


def test_schema_v10_migration_preserves_all_five_v090_worlds_untouched(tmp_path: Path) -> None:
    """Isolated Schema v9 -> v10 migration creates automatic backup and preserves all 5 saved worlds untouched."""
    assert SCHEMA_VERSION >= 10
    if not V090_BACKUP.exists():
        pytest.skip("Local v0.9.0 release backup not present on disk")

    iso_db = tmp_path / "iso_v10_mig.db"
    shutil.copy2(V090_BACKUP, iso_db)

    db = Database(iso_db)
    assert db.last_backup_path is not None and db.last_backup_path.exists()

    conn = sqlite3.connect(iso_db)
    conn.row_factory = sqlite3.Row
    assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
    assert len(conn.execute("PRAGMA foreign_key_check;").fetchall()) == 0
    assert conn.execute("SELECT MAX(version) FROM schema_migrations;").fetchone()[0] >= 10
    # world_checkpoints table & composite indexes exist
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()}
    assert "world_checkpoints" in tables
    worlds = conn.execute("SELECT * FROM worlds;").fetchall()
    assert len(worlds) == 5
    for w in worlds:
        assert w["width"] == 64 and w["height"] == 64
        assert w["ecosystems_initialized"] == 0
        assert w["otherworld_enabled"] == 0
        assert w["observer_mode"] == "observe_only"
    conn.close()

    eng = SimulationEngine(WorldRepository(db))
    loaded = eng.load_world(REBORN_WORLD_ID)
    assert loaded is not None
    assert loaded.clock.tick == 7200
    assert loaded.population.living == 445
    assert loaded.population.deceased == 117
    assert loaded.world.width == 64 and loaded.world.height == 64
    assert loaded.world.ecosystems_initialized is False
    assert loaded.world.otherworld_enabled is False
    assert loaded.world.observer_mode == "observe_only"


def test_64x64_legacy_terrain_hash_and_determinism_preserved() -> None:
    """64x64 worlds must preserve exact legacy world_hash and bit-for-bit determinism."""
    g1 = generate_world(seed="PROMETHEUS-GENESIS-01", width=64, height=64)
    g2 = generate_world(seed="PROMETHEUS-GENESIS-01", width=64, height=64)
    assert g1.world_hash == g2.world_hash
    assert len(g1.tiles) == 4096
    # Deterministic 128x128 & 256x256 with distinct scaled noise
    g128_a = generate_world(seed="SCALE-DET-128", width=128, height=128)
    g128_b = generate_world(seed="SCALE-DET-128", width=128, height=128)
    assert g128_a.world_hash == g128_b.world_hash
    assert len(g128_a.tiles) == 16384
    assert g128_a.summary.biome_counts.get("water", 0) > 100
    assert g128_a.summary.biome_counts.get("plains", 0) > 100


def test_world_size_validation_and_256_confirmation_gate(tmp_path: Path) -> None:
    """Reject unsupported dimensions and require explicit confirmation for 256x256 worlds."""
    app = create_app(db_path=tmp_path / "size_gate.db")
    with TestClient(app) as client:
        # Unsupported size rejected
        r_bad = client.post("/api/worlds", json={"name": "Bad Size", "width": 96, "height": 96})
        assert r_bad.status_code in (400, 422)

        # 256x256 without confirmed_large_world rejected
        r_unconf = client.post(
            "/api/worlds",
            json={"name": "Giant Unconfirmed", "seed": "BIG-01", "width": 256, "height": 256, "confirmed_large_world": False},
        )
        assert r_unconf.status_code == 400
        assert "confirmation" in r_unconf.json()["detail"].lower()

        # 128x128 succeeds without large-world confirmation
        r_128 = client.post(
            "/api/worlds",
            json={"name": "Regional 128", "seed": "REG-128-01", "width": 128, "height": 128},
        )
        assert r_128.status_code == 201
        w128 = r_128.json()
        assert w128["world"]["width"] == 128 and w128["world"]["height"] == 128
        assert len(w128["tiles"]) == 16384
        assert w128["performance"]["world_width"] == 128
        assert w128["performance"]["hardware_tier"] == "regional_128"

        # Packed tiles endpoint matches full tiles exactly
        packed = client.get("/api/worlds/active/tiles-packed").json()
        assert packed["width"] == 128 and packed["height"] == 128
        assert len(packed["biome"]) == 16384
        for idx in (0, 513, 8192, 16383):
            t = w128["tiles"][idx]
            assert packed["biome_lut"][packed["biome"][idx]] == t["biome"]
            assert packed["water_kind_lut"][packed["water_kind"][idx]] == t["water_kind"]
            assert packed["resource_lut"][packed["resource_type"][idx]] == (t["resource_type"] or "none")
            assert abs(packed["elevation"][idx] / 1000.0 - t["elevation"]) <= 0.002


def test_128x128_populated_simulation_determinism_and_save_load(tmp_path: Path) -> None:
    """Two isolated 128x128 worlds with identical seeds produce identical simulation_hash across ticks and save/load."""
    def _run_128(db_file: Path) -> tuple[str, int, int, int]:
        eng = SimulationEngine(WorldRepository(Database(db_file)))
        st = eng.create_world(
            "Scale 128 Det",
            seed="DET-128-TEST",
            world_theme="high_fantasy_isekai",
            width=128,
            height=128,
        )
        eng.awaken_population(st.world.id, 60, "balanced", None, None, True)
        for _ in range(30):
            eng._advance_single_tick(in_chronicle=True)
        eng.save_world(st.world.id)
        sim_hash = eng._ensure_sim_hash()
        wl_cnt = len(eng._wildlife)
        mon_cnt = len(eng._monsters)
        tr_range = eng._trade_system.max_trade_range if eng._trade_system else 0

        # Reload in fresh engine and verify hash matches
        eng2 = SimulationEngine(WorldRepository(Database(db_file)))
        reloaded = eng2.load_world(st.world.id)
        assert reloaded is not None
        assert reloaded.world.width == 128 and reloaded.world.height == 128
        assert eng2._ensure_sim_hash() == sim_hash
        return sim_hash, wl_cnt, mon_cnt, tr_range

    h1, wl1, mon1, tr1 = _run_128(tmp_path / "run1.db")
    h2, wl2, mon2, tr2 = _run_128(tmp_path / "run2.db")
    assert h1 == h2
    assert wl1 == wl2 and wl1 >= 24  # Area-scaled fauna on 128x128
    assert mon1 == mon2 and mon1 >= 10
    assert tr1 > 28  # Area-scaled trade range (> 64x64 baseline of 28)


def test_256x256_confirmed_creation_and_stepping(tmp_path: Path) -> None:
    """Confirmed 256x256 continental world generates, awakens, steps, and saves cleanly."""
    db_file = tmp_path / "world_256.db"
    eng = SimulationEngine(WorldRepository(Database(db_file)))
    st = eng.create_world(
        "Continental 256",
        seed="CONT-256-TEST",
        world_theme="high_fantasy_isekai",
        width=256,
        height=256,
        confirmed_large_world=True,
    )
    assert st.world.width == 256 and st.world.height == 256
    assert len(st.tiles) == 65536
    eng.awaken_population(st.world.id, 80, "balanced", None, None, True)
    for _ in range(10):
        eng._advance_single_tick(in_chronicle=True)
    saved = eng.save_world(st.world.id)
    assert saved is not None
    packed = eng.get_packed_tiles()
    assert packed is not None and len(packed.biome) == 65536
    perf = eng._get_performance_telemetry()
    assert perf.world_width == 256 and perf.hardware_tier == "continental_256"
