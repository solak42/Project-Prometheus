"""
Project Prometheus v1.1 Phase B — Observer Interventions Verification Suite.

Verifies:
  1. Observe Only remains the default and rejects add_citizens / found_settlement.
  2. Explicit confirmation (confirmed=True) is strictly required.
  3. Founding settlements, cities, and polity capitals on an UNINHABITED world
     before souls awaken (0 initial founders), with audited starter reserves,
     buildings, territory cells, and historical event records.
  4. Introducing citizens (1-50) with species selection and map/settlement placement,
     permanently tagged observer_influenced=True, rejecting water tiles.
  5. Exact save/load determinism after Phase B interventions.
  6. Phase A continuous playback regression guard (resume clears tick samples).
"""

from __future__ import annotations

from pathlib import Path
import pytest

from app.models.schemas import ExecuteInterventionRequest
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _make_engine(tmp_path: Path) -> SimulationEngine:
    db = Database(tmp_path / "phase_b_test.db")
    repo = WorldRepository(db)
    return SimulationEngine(repo)


def _find_land_tiles(engine: SimulationEngine, count: int = 3):
    tiles = engine._active_tiles
    found = []
    for t in tiles:
        if t.biome != "water":
            found.append((t.x, t.y))
            if len(found) >= count:
                break
    assert len(found) >= count
    return found


def _find_water_tile(engine: SimulationEngine):
    for t in engine._active_tiles:
        if t.biome == "water":
            return t.x, t.y
    pytest.skip("No water tile in generated test world")


def test_observe_only_and_confirmation_enforced(tmp_path: Path) -> None:
    eng = _make_engine(tmp_path)
    state = eng.create_world(
        name="Sovereign Guard Test",
        seed="SOV-GUARD-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    wid = state.world.id
    assert state.world.observer_mode == "observe_only"

    lx, ly = _find_land_tiles(eng, 1)[0]

    # Rejects when in observe_only
    with pytest.raises(PermissionError):
        eng.execute_intervention(
            wid,
            ExecuteInterventionRequest(
                intervention_type="found_settlement",
                x=lx,
                y=ly,
                settlement_name="Blocked Citadel",
                settlement_tier="city",
                is_capital=True,
                confirmed=True,
            ),
        )

    with pytest.raises(PermissionError):
        eng.execute_intervention(
            wid,
            ExecuteInterventionRequest(
                intervention_type="add_citizens",
                x=lx,
                y=ly,
                population_count=5,
                species_id="human",
                confirmed=True,
            ),
        )

    # Enable intervention mode, then verify confirmed=False is rejected
    eng.set_observer_mode(wid, "intervention_enabled", confirmed=True)

    with pytest.raises(ValueError, match="confirmation"):
        eng.execute_intervention(
            wid,
            ExecuteInterventionRequest(
                intervention_type="found_settlement",
                x=lx,
                y=ly,
                settlement_name="Unconfirmed Keep",
                confirmed=False,
            ),
        )


def test_found_city_and_capital_before_awakening(tmp_path: Path) -> None:
    eng = _make_engine(tmp_path)
    state = eng.create_world(
        name="Pre-Awakening Empire",
        seed="SOV-PREAWAKE-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    wid = state.world.id
    assert state.world.awakened is False
    eng.set_observer_mode(wid, "intervention_enabled", confirmed=True)

    (lx1, ly1), (lx2, ly2) = _find_land_tiles(eng, 2)
    wx, wy = _find_water_tile(eng)

    # Reject water tile
    with pytest.raises(ValueError, match="water"):
        eng.execute_intervention(
            wid,
            ExecuteInterventionRequest(
                intervention_type="found_settlement",
                x=wx,
                y=wy,
                settlement_name="Atlantis Fail",
                confirmed=True,
            ),
        )

    # Found an uninhabited Capital City before souls awaken
    rec = eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=lx1,
            y=ly1,
            settlement_name="Aurelia Spire",
            settlement_tier="city",
            is_capital=True,
            polity_name="Aurelian Sovereignty",
            population_count=0,
            confirmed=True,
        ),
    )
    assert rec.intervention_type == "found_settlement"
    assert rec.target_id is not None
    assert "Aurelia Spire" in rec.effect_summary
    assert "Aurelian Sovereignty" in rec.effect_summary

    # World remains unawakened (0 citizens), but city, buildings, polity, and territory exist
    full = eng.get_active_state()
    assert full is not None
    assert full.world.awakened is False
    assert full.world.intervention_count == 1
    assert len(full.settlements) == 1
    sett = full.settlements[0]
    assert sett.name == "Aurelia Spire"
    assert sett.tier == "city"
    assert sett.is_capital is True
    assert sett.polity_name == "Aurelian Sovereignty"
    assert sett.buildings_complete == 13
    assert sett.resident_count == 0
    assert sett.reserves.food == 160
    assert len(full.polities) == 1
    assert full.polities[0].name == "Aurelian Sovereignty"
    assert eng._settlement_system is not None
    assert eng._settlement_system.ledger.observer_resources_granted == (160 + 160 + 120 + 90)
    assert any("Aurelia Spire" in ev.message and ev.category == "INTERVENTION" for ev in full.events)

    # Duplicate placement on the same tile is rejected
    with pytest.raises(ValueError, match="already exists"):
        eng.execute_intervention(
            wid,
            ExecuteInterventionRequest(
                intervention_type="found_settlement",
                x=lx1,
                y=ly1,
                settlement_name="Overlap City",
                confirmed=True,
            ),
        )

    # Now introduce 8 Elven citizens directly into Aurelia Spire
    rec2 = eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="add_citizens",
            target_settlement_id=sett.id,
            population_count=8,
            species_id="elf",
            confirmed=True,
        ),
    )
    assert rec2.intervention_type == "add_citizens"
    assert rec2.ledger_delta["citizens_added"] == 8

    full2 = eng.get_active_state()
    assert full2 is not None
    assert full2.world.awakened is True
    assert full2.world.intervention_count == 2
    assert len(eng._living_citizens) == 8
    assert all(c.species_id == "elf" for c in eng._living_citizens)
    assert all(c.observer_influenced is True for c in eng._living_citizens)
    assert all(c.home_settlement_id == sett.id for c in eng._living_citizens)
    assert full2.settlements[0].resident_count == 8

    # Add 4 Dwarf citizens at separate map coordinates
    rec3 = eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="add_citizens",
            x=lx2,
            y=ly2,
            population_count=4,
            species_id="dwarf",
            confirmed=True,
        ),
    )
    assert rec3.ledger_delta["citizens_added"] == 4
    assert len(eng._living_citizens) == 12
    dwarves = [c for c in eng._living_citizens if c.species_id == "dwarf"]
    assert len(dwarves) == 4
    assert all(c.observer_influenced for c in dwarves)


def test_phase_b_save_load_determinism_and_playback_guard(tmp_path: Path) -> None:
    """Verify bit-for-bit save/load determinism after Phase B interventions."""
    db_a = Database(tmp_path / "det_a.db")
    eng_a = SimulationEngine(WorldRepository(db_a))
    st_a = eng_a.create_world(
        name="Det Sovereign",
        seed="SOV-DET-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    eng_a.set_observer_mode(st_a.world.id, "intervention_enabled", confirmed=True)
    lx, ly = _find_land_tiles(eng_a, 1)[0]
    eng_a.execute_intervention(
        st_a.world.id,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=lx,
            y=ly,
            settlement_name="Bastion of Dawn",
            settlement_tier="town",
            is_capital=True,
            polity_name="Dawn Covenant",
            population_count=12,
            species_id="balanced",
            confirmed=True,
        ),
    )

    # Save at tick 0 right after intervention, then clone DB to B
    eng_a.save_world(st_a.world.id)

    # Advance A continuously for 45 ticks
    for _ in range(45):
        eng_a.control("step")
    hash_continuous = eng_a.get_active_state().world.simulation_hash
    pop_continuous = len(eng_a._living_citizens)

    # Now reload fresh engine on a separate DB with identical sequence + reload mid-way
    db_b = Database(tmp_path / "det_b.db")
    eng_b = SimulationEngine(WorldRepository(db_b))
    st_b = eng_b.create_world(
        name="Det Sovereign",
        seed="SOV-DET-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    eng_b.set_observer_mode(st_b.world.id, "intervention_enabled", confirmed=True)
    eng_b.execute_intervention(
        st_b.world.id,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=lx,
            y=ly,
            settlement_name="Bastion of Dawn",
            settlement_tier="town",
            is_capital=True,
            polity_name="Dawn Covenant",
            population_count=12,
            species_id="balanced",
            confirmed=True,
        ),
    )
    for _ in range(20):
        eng_b.control("step")
    eng_b.save_world(st_b.world.id)

    # Fresh engine instance reloading from SQLite at tick 20
    eng_b2 = SimulationEngine(WorldRepository(db_b))
    loaded = eng_b2.load_world(st_b.world.id)
    assert loaded is not None
    assert loaded.world.intervention_count == 1
    assert len(loaded.settlements) == 1
    assert loaded.settlements[0].name == "Bastion of Dawn"
    assert loaded.settlements[0].is_capital is True

    # Phase A playback regression guard: resume clears stale tick samples
    eng_b2._tick_ms_samples.extend([500.0, 600.0, 700.0])
    eng_b2.control("resume")
    assert len(eng_b2._tick_ms_samples) == 0
    eng_b2.control("pause")

    for _ in range(25):
        eng_b2.control("step")
    hash_reloaded = eng_b2.get_active_state().world.simulation_hash
    pop_reloaded = len(eng_b2._living_citizens)

    assert pop_reloaded == pop_continuous
    assert hash_reloaded == hash_continuous
