"""Version 0.7 tests: Consumable mana reserves, O(D) regen, conserved meditation, fatigue & strict theme separation."""

from __future__ import annotations

from pathlib import Path

from app.core.config import MANA_FATIGUE_HARD_LIMIT
from app.simulation.agriculture import ResourceLedger
from app.simulation.citizens import CitizenSystem
from app.simulation.engine import SimulationEngine
from app.simulation.mana import ManaSystem, compute_max_tile_mana_reserve
from app.simulation.progression import ProgressionSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_mana_reserve_conservation_meditation_and_od_regeneration() -> None:
    """Ambient mana_concentration stays permanent while mana_reserve depletes, conserves meditation, and regens O(D)."""
    gen = generate_world(seed="MANA-CONSERVE-01")
    mana_sys = ManaSystem("MANA-CONSERVE-01", gen.width, gen.height)
    mana_sys.populate_mana_field(gen.tiles)

    t0 = next(t for t in gen.tiles if t.mana_concentration >= 0.40)
    idx = t0.y * gen.width + t0.x
    orig_conc = t0.mana_concentration
    expected_cap = compute_max_tile_mana_reserve(orig_conc)
    assert t0.max_mana_reserve == expected_cap
    assert t0.mana_reserve == expected_cap
    assert len(mana_sys.depleted_tiles) == 0

    # Drawing strictly conserves and never goes negative
    ledger = ResourceLedger()
    drawn = mana_sys.draw_tile_mana(t0, 25.0, tile_idx=idx, ledger=ledger)
    assert drawn == 25.0
    assert t0.mana_reserve == round(expected_cap - 25.0, 3)
    assert t0.mana_concentration == orig_conc  # Permanent ambient field untouched
    assert idx in mana_sys.depleted_tiles
    assert ledger.mana_drawn_from_tiles == 25.0

    # Drawing more than remaining returns exact remaining and clamps to 0.0
    rem = t0.mana_reserve
    drawn2 = mana_sys.draw_tile_mana(t0, 9999.0, tile_idx=idx, ledger=ledger)
    assert drawn2 == rem
    assert t0.mana_reserve == 0.0

    # Conserved meditation: citizen can NEVER gain more mana than drawn from real tile mana
    species = get_default_species_registry()
    prog = ProgressionSystem()
    cs = CitizenSystem("MANA-CONSERVE-01", gen.width, gen.height, species, prog, mana_system=mana_sys)
    soul = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "custom", {"human": 1})[0]
    cfg = species.get(soul.species_id)
    soul.mana = 5.0
    soul.mana_fatigue = 0.60

    # On empty tile (0.0 reserve), meditation gains 0.0 mana (strictly conserved) while easing fatigue
    d_empty, g_empty = mana_sys.meditate_mana(soul, cfg, t0, idx, ledger=ledger)
    assert d_empty == 0.0 and g_empty == 0.0
    assert soul.mana == 5.0
    assert soul.mana_fatigue < 0.60

    # O(D) regeneration restores ONLY the depleted tile
    dirty: set[int] = set()
    for _ in range(120):
        mana_sys.step_tile_mana_regeneration(gen.tiles, dirty)
    assert idx in dirty
    assert len(dirty) == 1  # O(D): zero untouched tiles modified!
    assert t0.mana_reserve == expected_cap
    assert idx not in mana_sys.depleted_tiles

    # Meditating on replenished tile transfers real tile mana with loss (gained <= drawn)
    before_tile = t0.mana_reserve
    d_full, g_full = mana_sys.meditate_mana(soul, cfg, t0, idx, ledger=ledger)
    assert d_full > 0.0 and g_full > 0.0
    assert g_full <= d_full
    assert round(before_tile - t0.mana_reserve, 3) == d_full


def test_strict_natural_civilization_vs_high_fantasy_theme_separation(tmp_path: Path) -> None:
    """Natural Civilization worlds get ZERO magical awakening, spells, or Magitech; High Fantasy awakens organically."""
    db_nat = Database(tmp_path / "nat.db")
    eng_nat = SimulationEngine(WorldRepository(db_nat))
    w_nat = eng_nat.create_world("Natural Realm", "THEME-SEP-01", "natural_civilization")
    eng_nat.awaken_population(w_nat.world.id, 60, "balanced", None, None, True)
    for _ in range(360):
        eng_nat._advance_single_tick(in_chronicle=True)

    nat_arc = eng_nat.get_arcana_summary()
    assert nat_arc.world_theme == "natural_civilization"
    assert nat_arc.awakened_living == 0
    assert nat_arc.total_spells_known == 0
    assert nat_arc.total_spells_cast == 0
    assert nat_arc.enchanted_items_count == 0
    assert nat_arc.arcane_techs_discovered == 0
    assert nat_arc.arcane_academies_count == 0
    assert nat_arc.arcane_guilds_count == 0
    assert nat_arc.magitech_devices_active == 0
    assert nat_arc.magitech_devices_dormant == 0

    # High Fantasy world with same seed develops organic awakenings with documented reasons
    db_fan = Database(tmp_path / "fan.db")
    eng_fan = SimulationEngine(WorldRepository(db_fan))
    w_fan = eng_fan.create_world("Arcane Realm", "THEME-SEP-01", "high_fantasy_isekai")
    eng_fan.awaken_population(w_fan.world.id, 80, "balanced", None, None, True)
    for _ in range(1080):  # 3 simulated years
        eng_fan._advance_single_tick(in_chronicle=True)

    fan_arc = eng_fan.get_arcana_summary()
    assert fan_arc.world_theme == "high_fantasy_isekai"
    assert fan_arc.awakened_living >= 1
    mages = eng_fan.get_awakened_citizens()
    assert len(mages) >= 1
    for m in mages:
        assert m.magical_awakened is True
        assert m.primary_discipline is not None
        assert m.awakening_reason is not None and len(m.awakening_reason) > 10
        assert 0.0 <= m.mana_fatigue <= 1.0
        assert m.mana >= 0.0
    # Verify fatigue hard limit constant is respected
    assert MANA_FATIGUE_HARD_LIMIT == 0.85
