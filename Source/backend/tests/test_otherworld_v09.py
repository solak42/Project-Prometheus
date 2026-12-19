"""Phase A Verification Gate: Schema v9 migration, opt-in gates, Otherworlder arrivals & Registry (v0.9)."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from app.simulation.engine import SimulationEngine
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository

V080_BACKUP = Path(r"c:\Projects\Prometheus\data\backups\prometheus_v0.8.0_release_20261217T142323Z.db")
REBORN_WORLD_ID = "d86190d8-0bdb-4832-b36f-0b30582f3b71"


def test_schema_v9_migration_preserves_all_five_v080_worlds_untouched(tmp_path: Path) -> None:
    """Isolated Schema v8 -> v9 migration must back up automatically and leave all 5 worlds untouched."""
    assert SCHEMA_VERSION >= 9
    if not V080_BACKUP.exists():
        pytest.skip("Local v0.8.0 release backup not present on disk")

    iso_db = tmp_path / "iso_v9_mig.db"
    shutil.copy2(V080_BACKUP, iso_db)

    db = Database(iso_db)
    assert db.last_backup_path is not None and db.last_backup_path.exists()

    conn = sqlite3.connect(iso_db)
    conn.row_factory = sqlite3.Row
    assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
    assert len(conn.execute("PRAGMA foreign_key_check;").fetchall()) == 0
    assert conn.execute("SELECT MAX(version) FROM schema_migrations;").fetchone()[0] >= 9
    worlds = conn.execute("SELECT * FROM worlds;").fetchall()
    assert len(worlds) == 5
    for w in worlds:
        assert w["ecosystems_initialized"] == 0
        assert w["otherworld_enabled"] == 0
        assert w["observer_mode"] == "observe_only"
        assert w["intervention_count"] == 0
    conn.close()

    eng = SimulationEngine(WorldRepository(db))
    loaded = eng.load_world(REBORN_WORLD_ID)
    assert loaded is not None
    assert loaded.clock.tick == 7200
    assert loaded.population.living == 445
    assert loaded.population.deceased == 117
    assert loaded.world.ecosystems_initialized is False
    assert loaded.world.otherworld_enabled is False
    assert loaded.world.observer_mode == "observe_only"


def test_new_world_otherworld_defaults_and_theme_separation(tmp_path: Path) -> None:
    """New High Fantasy worlds default to otherworld_enabled=True (toggleable); Natural strictly False; Observe Only default."""
    db = Database(tmp_path / "defaults_v09.db")
    eng = SimulationEngine(WorldRepository(db))

    f_default = eng.create_world("Fantasy Default", seed="OW-DEF-01", world_theme="high_fantasy_isekai")
    assert f_default.world.otherworld_enabled is True
    assert f_default.world.observer_mode == "observe_only"

    f_off = eng.create_world(
        "Fantasy OptOut", seed="OW-OFF-01", world_theme="high_fantasy_isekai", otherworld_enabled=False
    )
    assert f_off.world.otherworld_enabled is False
    assert f_off.world.observer_mode == "observe_only"

    # Natural Civilization MUST ignore otherworld_enabled=True!
    nat = eng.create_world(
        "Natural Pure", seed="OW-NAT-01", world_theme="natural_civilization", otherworld_enabled=True
    )
    assert nat.world.otherworld_enabled is False
    assert nat.world.observer_mode == "observe_only"

    # Attempting to enable Otherworlders on Natural Civilization raises ValueError
    with pytest.raises(ValueError, match="High Fantasy"):
        eng.set_otherworld_enabled(nat.world.id, enabled=True, confirmed=True)


def test_otherworlder_creation_reincarnation_registry_and_save_reload_determinism(tmp_path: Path) -> None:
    """Verify Summoned/Transmigrated/Reincarnated mechanics, Otherworlder Registry ancestry/history, and save/load."""
    db_path = tmp_path / "ow_core.db"
    db = Database(db_path)
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Veil Realm", seed="OW-CORE-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 36, "balanced", None, None, True)

    land_t = next(t for t in eng._active_tiles if t.biome != "water" and 10 <= t.x <= 50 and 10 <= t.y <= 50)
    notifs = []
    ow = eng._otherworld_system.create_adult_otherworlder(
        world_id=st.world.id,
        seed=st.world.seed,
        tick=180,
        origin_kind="transmigrated",
        x=land_t.x,
        y=land_t.y,
        existing_count=len(eng._living_citizens),
        species_registry=eng._species_registry,
        progression=eng._progression,
        notifications=notifs,
        background_id="materials_metallurgist",
        observer_influenced=False,
    )
    assert ow.origin_kind == "transmigrated"
    assert ow.level == 1
    assert ow.otherworld_background_id == "materials_metallurgist"
    assert len(ow.otherworld_memories) >= 3
    assert ow.otherworld_trait_id in eng._otherworld_registry.traits
    assert any(t.title_id == "beyond_the_veil" for t in ow.titles_earned)

    eng._living_citizens.append(ow)
    eng._citizen_by_id[ow.id] = ow
    eng._citizen_system.spatial.add(ow.id, ow.x, ow.y)
    eng._dirty_citizens.add(ow.id)

    # Give the Otherworlder a native child to verify ancestry/descendant tracking in Otherworlder Registry!
    child = eng._living_citizens[0]
    child.mother_id = ow.id
    child.origin_kind = "native"
    eng._dirty_citizens.add(child.id)

    reg = eng.get_otherworlder_registry()
    assert len(reg) == 1
    rec = reg[0]
    assert rec.citizen_id == ow.id
    assert rec.origin_kind == "transmigrated"
    assert rec.background_name == "Materials Metallurgist"
    assert rec.children_count == 1
    assert rec.descendants_count == 1
    assert "Soul Beyond the Veil" in rec.titles
    assert len(rec.milestones) >= 1

    # Save and reload into a fresh engine -> verify 100% persistence of Otherworlder fields & Registry!
    eng.save_world(st.world.id)
    eng2 = SimulationEngine(WorldRepository(Database(db_path)))
    loaded = eng2.load_world(st.world.id)
    assert loaded is not None
    reg2 = eng2.get_otherworlder_registry()
    assert len(reg2) == 1
    assert reg2[0].citizen_id == ow.id
    assert reg2[0].memories == rec.memories
    assert reg2[0].trait_id == rec.trait_id
    assert reg2[0].descendants_count == 1

    # Verify species-appropriate natural_lifespan_years & origin_tag for long-lived species (regression test)
    demon_ow = eng._otherworld_system.create_adult_otherworlder(
        world_id=st.world.id,
        seed=st.world.seed,
        tick=200,
        origin_kind="summoned",
        x=land_t.x,
        y=land_t.y,
        existing_count=len(eng._citizen_by_id),
        species_registry=eng._species_registry,
        progression=eng._progression,
        notifications=[],
        species_id="demon",
    )
    assert demon_ow.progression.natural_lifespan_years >= 800
    assert demon_ow.progression.origin_tag == "Otherworlder (Summoned)"
    elf_ow = eng._otherworld_system.create_adult_otherworlder(
        world_id=st.world.id,
        seed=st.world.seed,
        tick=201,
        origin_kind="transmigrated",
        x=land_t.x,
        y=land_t.y,
        existing_count=len(eng._citizen_by_id) + 1,
        species_registry=eng._species_registry,
        progression=eng._progression,
        notifications=[],
        species_id="elf",
    )
    assert elf_ow.progression.natural_lifespan_years >= 650
    assert elf_ow.progression.origin_tag == "Otherworlder (Transmigrated)"


def test_otherworlder_cap_formula_and_enforcement_across_all_channels(tmp_path: Path) -> None:
    """Verify exact approved cap min(6, max(2, living // 120)) across population changes,
    reincarnations, organic external arrivals, and authorized observer summoning."""
    from app.models.schemas import ExecuteInterventionRequest
    from app.simulation.otherworld import OtherworldSystem

    # 1. Exact formula across population tiers
    assert OtherworldSystem.max_living_otherworlders(0) == 2
    assert OtherworldSystem.max_living_otherworlders(100) == 2
    assert OtherworldSystem.max_living_otherworlders(240) == 2
    assert OtherworldSystem.max_living_otherworlders(359) == 2
    assert OtherworldSystem.max_living_otherworlders(360) == 3
    assert OtherworldSystem.max_living_otherworlders(480) == 4
    assert OtherworldSystem.max_living_otherworlders(600) == 5
    assert OtherworldSystem.max_living_otherworlders(720) == 6
    assert OtherworldSystem.max_living_otherworlders(2500) == 6

    db_path = tmp_path / "ow_cap.db"
    eng = SimulationEngine(WorldRepository(Database(db_path)))
    st = eng.create_world("Cap Enforcement Lab", seed="OW-CAP-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 30, "balanced", None, None, True)
    eng.set_observer_mode(st.world.id, "intervention_enabled", confirmed=True)
    land_t = next(t for t in eng._active_tiles if t.biome != "water" and 10 <= t.x <= 50)

    # Population=30 -> cap is 2. Summon 2 Otherworlders cleanly.
    r1 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="summon_otherworlder", x=land_t.x, y=land_t.y, confirmed=True
        ),
    )
    r2 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="summon_otherworlder", x=land_t.x, y=land_t.y, confirmed=True
        ),
    )
    assert r1.target_id and r2.target_id

    # 3rd authorized summoning MUST be refused at cap (2/2)
    with pytest.raises(ValueError, match="cap reached"):
        eng.execute_intervention(
            st.world.id,
            ExecuteInterventionRequest(
                intervention_type="summon_otherworlder", x=land_t.x, y=land_t.y, confirmed=True
            ),
        )

    # Reincarnation MUST be refused at cap (2/2)
    child = eng._living_citizens[0]
    assert (
        eng._otherworld_system.maybe_mark_reincarnated_birth(
            child=child,
            tick=10,
            seed="OW-CAP-01",
            world_theme="high_fantasy_isekai",
            otherworld_enabled=True,
            living_citizens=eng._living_citizens,
            progression=eng._progression,
            notifications=[],
            global_events=[],
        )
        is False
    )

    # Organic external arrival MUST return None at cap (2/2)
    assert eng._settlement_system is not None
    assert (
        eng._otherworld_system.step_otherworld_arrivals(
            tick=720,
            world_id=st.world.id,
            seed="OW-CAP-01",
            world_theme="high_fantasy_isekai",
            otherworld_enabled=True,
            tiles=eng._active_tiles,
            width=64,
            height=64,
            living_citizens=eng._living_citizens,
            deceased_citizens=eng._deceased_citizens,
            settlements=eng._settlement_system.settlements,
            species_registry=eng._species_registry,
            progression=eng._progression,
            dirty_citizens=set(),
            notifications=[],
            global_events=[],
        )
        is None
    )

    # If one Otherworlder dies naturally (natural turnover), living_ow drops to 1/2 -> summoning succeeds again
    ow1 = eng._citizen_by_id[r1.target_id]
    ow1.life_status = "deceased"
    eng._living_citizens = [c for c in eng._living_citizens if c.id != ow1.id]
    eng._deceased_citizens.append(ow1)
    r3 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="summon_otherworlder", x=land_t.x, y=land_t.y, confirmed=True
        ),
    )
    assert r3.target_id is not None

    # Population shrinkage below prior cap NEVER culls existing Otherworlders, while blocking further summons
    # Simulate 3 living Otherworlders when living_citizens drops to 20 (cap=2): all 3 remain alive, 4th blocked
    ow_extra = eng._otherworld_system.create_adult_otherworlder(
        world_id=st.world.id,
        seed="OW-CAP-01",
        tick=900,
        origin_kind="transmigrated",
        x=land_t.x,
        y=land_t.y,
        existing_count=len(eng._citizen_by_id),
        species_registry=eng._species_registry,
        progression=eng._progression,
        notifications=[],
    )
    eng._living_citizens.append(ow_extra)
    eng._citizen_by_id[ow_extra.id] = ow_extra
    assert sum(1 for c in eng._living_citizens if c.origin_kind != "native") == 3
    with pytest.raises(ValueError, match="cap reached"):
        eng.execute_intervention(
            st.world.id,
            ExecuteInterventionRequest(
                intervention_type="summon_otherworlder", x=land_t.x, y=land_t.y, confirmed=True
            ),
        )
    assert sum(1 for c in eng._living_citizens if c.origin_kind != "native") == 3
