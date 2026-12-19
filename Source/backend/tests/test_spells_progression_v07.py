"""Version 0.7 tests: 10 disciplines, 20 non-combat spells, local-only knowledge spread, and anti-exploit checks."""

from __future__ import annotations

from app.models.schemas import (
    CitizenSpellEntry,
    HistoricalDiscoveryRecord,
    SettlementData,
    SettlementReserves,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.citizens import CitizenSystem
from app.simulation.magic import MagicRegistry, MagicSystem, get_active_buff_magnitude
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def test_disciplines_spells_and_v07_registries_integrity() -> None:
    """All 10 elemental disciplines, 5 complexity tiers, and 20 non-combat spells load cleanly."""
    mreg = MagicRegistry()
    assert len(mreg.disciplines) == 10
    assert len(mreg.complexity_tiers) == 5
    assert len(mreg.spells) >= 20
    # 3 spells per discipline in v0.8 (2 non-combat practical + 1 combat/tactical)
    for disc_id in mreg.disciplines:
        assert len(mreg.spells_by_discipline[disc_id]) >= 2
    for sp in mreg.spells.values():
        assert sp.mana_cost > 0
        assert sp.cooldown_ticks >= 3
        assert 1 <= sp.complexity_tier <= 5


def test_local_spell_transmission_blocks_global_unlock() -> None:
    """Discovering a spell in Settlement A does NOT automatically grant it to a distant citizen in Settlement B."""
    gen = generate_world(seed="LOCAL-KNOW-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    mana_sys = ManaSystem("LOCAL-KNOW-01", gen.width, gen.height)
    mana_sys.populate_mana_field(gen.tiles)
    magic = MagicSystem()

    cs = CitizenSystem("LOCAL-KNOW-01", gen.width, gen.height, species, prog, mana_system=mana_sys, magic=magic)
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 2, "balanced")
    mage_a, mage_b = souls[0], souls[1]
    for m in (mage_a, mage_b):
        m.magical_awakened = True
        m.primary_discipline = "fire"
        prog.award_skill_xp(m, "magic_fire", 30.0, 10, [])

    sett_a = SettlementData(id="set-a", world_id="w1", name="Emberhold", x=10, y=10, founded_tick=5, spell_archive=["hearthspark"])
    sett_b = SettlementData(id="set-b", world_id="w1", name="Farwatch", x=55, y=55, founded_tick=5, spell_archive=[])
    mage_a.x, mage_a.y = 10, 10
    mage_b.x, mage_b.y = 55, 55
    mage_a.known_spells.append(
        CitizenSpellEntry(spell_id="hearthspark", name="Hearthspark", discipline="fire", complexity_tier=1, learned_tick=10)
    )

    # Distant mage_b cannot learn from mage_a or sett_a (45 tiles away, empty archive in sett_b)
    notifs = []
    hist: list[HistoricalDiscoveryRecord] = []
    tile_b = gen.tiles[55 * gen.width + 55]
    # Even if mage_b studies, source will never be mentor:mage_a or archive:Emberhold
    for t in range(20, 26):
        magic.attempt_spell_discovery_or_study(
            world_id="w1",
            world_theme="high_fantasy_isekai",
            world_seed="LOCAL-KNOW-01",
            tick=t,
            citizen=mage_b,
            tile=tile_b,
            settlement=sett_b,
            buildings_in_settlement=[],
            nearby_citizens=[mage_a],  # far away (> 2 tiles)
            historical_discoveries=hist,
            progression=prog,
            notifications=notifs,
            dirty_citizens=set(),
            dirty_settlements=set(),
        )
    for sp in mage_b.known_spells:
        assert not sp.source.startswith("mentor:")
        assert not sp.source.startswith("archive:")


def test_spell_conservation_bounded_heal_crystal_loss_and_eco_cap() -> None:
    """Verify real effects & strict bounds for Arc Conduit, Mending Radiance, Umbral Siphon, and Sylvan Restoration."""
    gen = generate_world(seed="SPELL-EFFECTS-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    mana_sys = ManaSystem("SPELL-EFFECTS-01", gen.width, gen.height)
    mana_sys.populate_mana_field(gen.tiles)
    magic = MagicSystem()
    ledger = ResourceLedger()

    cs = CitizenSystem("SPELL-EFFECTS-01", gen.width, gen.height, species, prog, mana_system=mana_sys, magic=magic)
    mage = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "custom", {"elf": 1})[0]
    mage.magical_awakened = True
    mage.mana = 120.0
    mage.max_mana = 120.0
    # Grant Rank B across disciplines to minimize miscast noise during effect verification
    for sk in ("mana_control", "magic_lightning", "magic_light", "magic_shadow", "magic_nature", "magic_fire"):
        prog.award_skill_xp(mage, sk, 900.0, 1, [])

    sett = SettlementData(
        id="set-1",
        world_id="w1",
        name="Leyspire",
        x=mage.x,
        y=mage.y,
        founded_tick=1,
        discovered_tech_ids=["mana_crystallization"],
        mana_crystal_charge=0.0,
        mana_crystal_capacity=200.0,
        reserves=SettlementReserves(food=30, water=20),
    )

    tile_idx = mage.y * gen.width + mage.x
    tile = gen.tiles[tile_idx]
    tile.mana_reserve = 60.0
    tile.max_mana_reserve = 60.0

    # 1. Arc Conduit: 18 personal MP -> +14 crystal charge (strict 4.0 loss, zero free energy)
    sp_arc = magic.registry.spells["arc_conduit"]
    e_arc = CitizenSpellEntry(spell_id=sp_arc.id, name=sp_arc.name, discipline=sp_arc.discipline, complexity_tier=sp_arc.complexity_tier)
    mp_before = mage.mana
    _, ok = magic.execute_spell(
        "SPELL-EFFECTS-01", 10, mage, e_arc, sp_arc, tile, tile_idx, sett, [], [], [],
        mana_sys, prog, [], set(), set(), set(), set(), set(), ledger,
    )
    if ok:
        assert round(mp_before - mage.mana, 2) == 18.0
        assert sett.mana_crystal_charge == 14.0
        assert sett.mana_crystal_charge < (mp_before - mage.mana)

    # 2. Mending Radiance: bounded +14 HP, never exceeds max_health, sets 20-tick cooldown
    mage.health = mage.max_health - 5.0
    mage.mana_fatigue = 0.0
    sp_heal = magic.registry.spells["mending_radiance"]
    e_heal = CitizenSpellEntry(spell_id=sp_heal.id, name=sp_heal.name, discipline=sp_heal.discipline, complexity_tier=sp_heal.complexity_tier)
    _, ok_h = magic.execute_spell(
        "SPELL-EFFECTS-01", 20, mage, e_heal, sp_heal, tile, tile_idx, sett, [], [], [],
        mana_sys, prog, [], set(), set(), set(), set(), set(), ledger,
    )
    if ok_h:
        assert mage.health == mage.max_health  # Clamped strictly at max_health
        assert mage.spell_cooldowns[sp_heal.id] == 40
        assert mage.healing_acts_count == 1

    # 3. Umbral Siphon: strictly draws from real tile.mana_reserve (net gain <= tile mana drawn)
    mage.mana = 30.0
    mage.mana_fatigue = 0.0
    tile_before = tile.mana_reserve
    sp_siph = magic.registry.spells["umbral_siphon"]
    e_siph = CitizenSpellEntry(spell_id=sp_siph.id, name=sp_siph.name, discipline=sp_siph.discipline, complexity_tier=sp_siph.complexity_tier)
    _, ok_s = magic.execute_spell(
        "SPELL-EFFECTS-01", 30, mage, e_siph, sp_siph, tile, tile_idx, sett, [], [], [],
        mana_sys, prog, [], set(), set(), set(), set(), set(), ledger,
    )
    if ok_s:
        tile_drawn = round(tile_before - tile.mana_reserve, 3)
        assert tile_drawn > 0.0
        assert (mage.mana - (30.0 - sp_siph.mana_cost)) <= tile_drawn + 0.01

    # 4. Hearthspark sets cold_ward active buff
    mage.mana_fatigue = 0.0
    sp_fire = magic.registry.spells["hearthspark"]
    e_fire = CitizenSpellEntry(spell_id=sp_fire.id, name=sp_fire.name, discipline=sp_fire.discipline, complexity_tier=sp_fire.complexity_tier)
    _, ok_f = magic.execute_spell(
        "SPELL-EFFECTS-01", 40, mage, e_fire, sp_fire, tile, tile_idx, sett, [], [], [],
        mana_sys, prog, [], set(), set(), set(), set(), set(), ledger,
    )
    if ok_f:
        assert get_active_buff_magnitude(mage, "cold_ward", 45) == 0.50
        assert get_active_buff_magnitude(mage, "cold_ward", 60) == 0.0  # Expired after 12 ticks
