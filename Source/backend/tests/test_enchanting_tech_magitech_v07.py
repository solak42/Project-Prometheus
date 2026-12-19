"""Version 0.7 tests: Enchanting (max 1/item), Legendary/Mythic vs Cultural Significance, Unique Skills, Tech & Magitech."""

from __future__ import annotations

from app.models.schemas import (
    BuildingData,
    CitizenSpellEntry,
    HistoricalDiscoveryRecord,
    ItemInstance,
    MagitechDeviceData,
    ResearchProjectData,
    SettlementData,
    SettlementReserves,
    SettlementTechRecord,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.citizens import CitizenSystem
from app.simulation.enchanting import (
    EnchantmentSystem,
    evaluate_cultural_significance,
)
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.species import get_default_species_registry
from app.simulation.technology import TechnologySystem
from app.simulation.world_gen import generate_world


def test_enchanting_max_one_per_item_provenance_and_cultural_vs_magical_rarity() -> None:
    """Enforce max 1 enchantment/item, real material+mana cost, earned Legendary, and mundane heirloom separation."""
    gen = generate_world(seed="ENCH-TEST-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    mana_sys = ManaSystem("ENCH-TEST-01", gen.width, gen.height)
    mana_sys.populate_mana_field(gen.tiles)
    ench = EnchantmentSystem()
    assert len(ench.registry.enchantments) >= 7
    assert ench.registry.max_enchantments_per_item == 1
    assert len(ench.registry.unique_skills) == 8

    cs = CitizenSystem("ENCH-TEST-01", gen.width, gen.height, species, prog, mana_system=mana_sys, enchanting=ench)
    artisan = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "custom", {"dwarf": 1})[0]
    artisan.magical_awakened = True
    artisan.mana = 120.0
    artisan.max_mana = 120.0
    prog.award_skill_xp(artisan, "enchanting", 850.0, 1, [])  # Rank B
    prog.award_skill_xp(artisan, "magic_arcane", 450.0, 1, [])
    artisan.known_spells.append(
        CitizenSpellEntry(spell_id="runic_inscription", name="Runic Inscription", discipline="arcane", complexity_tier=3)
    )

    sett = SettlementData(
        id="set-e1",
        world_id="w1",
        name="Runeforge",
        x=artisan.x,
        y=artisan.y,
        founded_tick=1,
        discovered_tech_ids=["runic_enchanting"],
        reserves=SettlementReserves(minerals=6, woven_cloth=4, stone=4, metal_ingot=4),
    )
    blds = [BuildingData(id="b-ws", settlement_id=sett.id, building_type="basic_workshop", name="Basic Workshop", x=sett.x, y=sett.y, status="complete")]

    # High-quality Epic cloak eligible for earned Legendary on master enchantment
    cloak = ItemInstance(
        id="itm-00001",
        world_id="w1",
        template_id="woven_cloak",
        name="Woven Cloak",
        category="clothing",
        equip_slot="clothing",
        icon="cloak",
        quality=88,
        original_quality=88,
        rarity="epic",
        owner_type="citizen",
        owner_id=artisan.id,
        created_tick=10,
    )
    items = {cloak.id: cloak}
    tile_idx = artisan.y * gen.width + artisan.x
    tile = gen.tiles[tile_idx]
    ledger = ResourceLedger()
    notifs = []

    msg, enchanted = ench.try_enchant_item(
        world_theme="high_fantasy_isekai",
        tick=100,
        enchanter=artisan,
        settlement=sett,
        buildings_in_settlement=blds,
        tile=tile,
        tile_idx=tile_idx,
        items=items,
        mana_system=mana_sys,
        progression=prog,
        notifications=notifs,
        dirty_citizens=set(),
        dirty_settlements=set(),
        dirty_items=set(),
        dirty_tiles=set(),
        ledger=ledger,
        target_item=cloak,
        enchantment_id="warmth_ward",
    )
    assert enchanted is not None
    assert cloak.enchantment_id == "warmth_ward"
    assert cloak.enchantment_bonuses["cold_mitigation_bonus"] == 0.18
    assert cloak.rarity == "legendary"  # Earned via Rank B Enchanting + quality 88!
    assert cloak.rarity != "divine"  # Divine strictly reserved
    assert sett.reserves.minerals == 4  # Real minerals deducted (6 - 2)
    assert sett.reserves.woven_cloth == 3  # Real cloth deducted (4 - 1)
    assert ledger.mana_spent_enchanting > 0.0
    assert any("Warmth Ward" in p.event for p in cloak.provenance)

    # Attempting a SECOND enchantment on the same item MUST fail (max 1 enchantment/item!)
    msg2, enchanted2 = ench.try_enchant_item(
        world_theme="high_fantasy_isekai",
        tick=105,
        enchanter=artisan,
        settlement=sett,
        buildings_in_settlement=blds,
        tile=tile,
        tile_idx=tile_idx,
        items=items,
        mana_system=mana_sys,
        progression=prog,
        notifications=notifs,
        dirty_citizens=set(),
        dirty_settlements=set(),
        dirty_items=set(),
        dirty_tiles=set(),
        ledger=ledger,
        target_item=cloak,
        enchantment_id="enduring_seal",
    )
    assert enchanted2 is None
    assert cloak.enchantment_id == "warmth_ward"

    # Mundane multi-generation family heirloom gains cultural_significance WITHOUT gaining supernatural rarity!
    heirloom = ItemInstance(
        id="itm-00002",
        world_id="w1",
        template_id="stone_axe",
        name="Founder's Axe",
        category="tool",
        equip_slot="tool",
        icon="axe",
        quality=42,
        original_quality=42,
        rarity="common",
        is_heirloom=True,
        generations_held=4,
        created_tick=0,
    )
    evaluate_cultural_significance(heirloom, 8000)
    assert heirloom.cultural_significance == "historic_relic"
    assert heirloom.rarity == "common"
    assert heirloom.enchantment_id is None


def test_unique_skills_strict_achievement_gate_and_magitech_dormancy() -> None:
    """Unique Skills require documented achievements; Magitech consumes real charge and goes dormant when dry."""
    gen = generate_world(seed="MGT-TEST-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    mana_sys = ManaSystem("MGT-TEST-01", gen.width, gen.height)
    mana_sys.populate_mana_field(gen.tiles)
    ench = EnchantmentSystem()
    tech = TechnologySystem()

    assert len(tech.registry.technologies) == 16
    assert sum(1 for t in tech.registry.technologies.values() if t.track == "scientific") == 10
    assert len(tech.registry.magitech_devices) == 4

    cs = CitizenSystem("MGT-TEST-01", gen.width, gen.height, species, prog, mana_system=mana_sys)
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 3, "balanced")
    c0 = souls[0]
    # Unqualified citizen gets ZERO unique skills
    hist: list[HistoricalDiscoveryRecord] = []
    earned0 = ench.evaluate_unique_skills("w1", "high_fantasy_isekai", 30, souls, {}, {}, hist, prog, [], set())
    assert earned0 == 0

    # Qualify c0 for Earthshaper's Harmony (Earth C+, Masonry C+, Construction C+)
    prog.award_skill_xp(c0, "magic_earth", 300.0, 30, [])
    prog.award_skill_xp(c0, "masonry", 300.0, 30, [])
    prog.award_skill_xp(c0, "construction", 300.0, 30, [])
    earned1 = ench.evaluate_unique_skills("w1", "high_fantasy_isekai", 60, souls, {}, {}, hist, prog, [], set())
    assert earned1 == 1
    assert any(u.skill_id == "earthshapers_harmony" for u in c0.unique_skills_earned)

    # Magitech dormancy & zero self-recharge check
    sett = SettlementData(
        id="set-m1",
        world_id="w1",
        name="Crystalhold",
        x=c0.x,
        y=c0.y,
        founded_tick=1,
        discovered_tech_ids=["mana_crystallization", "aetheric_illumination"],
        mana_crystal_charge=0.5,  # Enough for 1 slice (~0.333), then dries up!
        reserves=SettlementReserves(minerals=0, metal_ingot=0),
    )
    dev = MagitechDeviceData(
        id="mgt-1",
        world_id="w1",
        settlement_id=sett.id,
        settlement_name=sett.name,
        device_type="mana_lamps",
        name="Mana Lamps",
        status="active",
        mana_upkeep_season=2.0,
        installed_tick=10,
    )
    devices = {dev.id: dev}
    projects: dict[str, ResearchProjectData] = {}
    tech_recs: dict[str, list[SettlementTechRecord]] = {}
    ledger = ResourceLedger()

    # Slice 1: drains 2.0/6 = 0.333 -> charge drops to ~0.167, device active
    tech.step_research_and_magitech(
        "w1", "high_fantasy_isekai", "MGT-TEST-01", 90,
        {sett.id: sett}, {sett.id: []}, {sett.id: souls}, gen.tiles, gen.width,
        projects, tech_recs, devices, hist, mana_sys, prog, [], set(), set(), set(), set(), set(), ledger,
    )
    assert dev.status == "active"
    assert sett.mana_crystal_charge < 0.25  # Never self-recharged!

    # Slice 2: insufficient charge (< 0.333) -> device enters DORMANT state!
    tech.step_research_and_magitech(
        "w1", "high_fantasy_isekai", "MGT-TEST-01", 105,
        {sett.id: sett}, {sett.id: []}, {sett.id: souls}, gen.tiles, gen.width,
        projects, tech_recs, devices, hist, mana_sys, prog, [], set(), set(), set(), set(), set(), ledger,
    )
    assert dev.status == "dormant"

    # Knowledge collapse preserves permanent HistoricalDiscoveryRecord while marking currently_preserved=False
    hist.append(
        HistoricalDiscoveryRecord(
            id="disc_tech_crop_rotation_50",
            world_id="w1",
            kind="technology",
            ref_id="crop_rotation",
            name="Seasonal Crop Rotation",
            tick=50,
            currently_preserved=True,
        )
    )
    sett.status = "abandoned"
    tech.refresh_knowledge_preservation({sett.id: sett}, souls, hist)
    rec = next(d for d in hist if d.ref_id == "crop_rotation")
    assert rec.currently_preserved is False  # Lost in practice, preserved in world history!
