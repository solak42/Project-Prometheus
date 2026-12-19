"""Phase B verification tests for Project Prometheus v0.8: Legends (Combat, Spells, Crafting & Divine Gate)."""

from __future__ import annotations

from app.models.schemas import CitizenSpellEntry, ItemInstance, MonsterEntityData, SkillEntry
from app.simulation.agriculture import ResourceLedger
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.combat import CombatSystem
from app.simulation.crafting import CraftingSystem, RecipeRegistry
from app.simulation.ecology_fauna import FaunaEcologySystem
from app.simulation.enchanting import EnchantmentRegistry
from app.simulation.magic import MagicRegistry
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def _make_hero(seed: str = "COMBAT-B-01"):
    gen = generate_world(seed=seed)
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem(seed, species, prog)
    ss = SettlementSystem(seed, 64, 64, species, prog, blood, BuildingRegistry())
    craft = CraftingSystem(seed, ss, prog, RecipeRegistry())
    cs = CitizenSystem(seed, 64, 64, species, prog, blood, ss, None, None, craft)
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 3, "balanced")
    return gen, prog, craft, souls


def test_phase_b_registries_expanded_and_bounded() -> None:
    prog = ProgressionSystem()
    magic_reg = MagicRegistry()
    ench_reg = EnchantmentRegistry()
    rec_reg = RecipeRegistry()
    assert len(prog.skills) == 44
    assert len(prog.classes) == 37
    assert len(prog.titles) >= 34
    assert len(magic_reg.spells) == 30
    assert len(ench_reg.enchantments) == 12
    assert len(rec_reg.commodities) == 19
    assert len(rec_reg.recipes) == 33
    assert len(rec_reg.item_templates) == 26


def test_combat_determinism_tactical_retreat_and_theme_separation() -> None:
    _, prog, craft, souls = _make_hero("COMBAT-DET-77")
    fauna = FaunaEcologySystem()
    combat = CombatSystem(prog, MagicRegistry())
    hero = souls[0]
    hero.level = 10
    hero.attributes.STR = 18
    hero.attributes.INT = 18
    hero.magical_awakened = True
    hero.mana = 120.0
    hero.max_mana = 120.0
    hero.known_spells.append(
        CitizenSpellEntry(
            spell_id="ember_bolt",
            name="Ember Bolt",
            discipline="fire",
            complexity_tier=2,
            mastery_xp=40.0,
            mastery_rank="D",
            learned_tick=1,
        )
    )

    # Identical encounter in Natural Civilization must cast ZERO combat spells
    mon_nat = MonsterEntityData(
        id="m-nat",
        world_id="w1",
        species_id="thornback_direwolf",
        name="Direwolf",
        threat_rank="D",
        level=4,
        x=hero.x,
        y=hero.y,
        home_x=hero.x,
        home_y=hero.y,
        health=60.0,
        max_health=60.0,
        attack=10.0,
        defense=6.0,
    )
    res_nat = combat.resolve_monster_encounter(
        fighters=[hero.model_copy(deep=True)],
        monster=mon_nat,
        tick=50,
        world_id="w1",
        world_theme="natural_civilization",
        location_label="Frontier",
        encounter_kind="monster",
        rng=FastRNG.from_stream("COMBAT-DET-77", "nat_test"),
        fauna=fauna,
        crafting=craft,
        ledger=ResourceLedger(),
        dirty_citizens=set(),
        notifications=[],
        global_events=[],
    )
    assert res_nat.record.notable_spells == []

    # High Fantasy identical pair produces bit-for-bit identical outcomes & casts Ember Bolt
    h1, h2 = hero.model_copy(deep=True), hero.model_copy(deep=True)
    m1 = mon_nat.model_copy(deep=True, update={"id": "m-fan-1", "status": "alive", "health": 80.0, "max_health": 80.0})
    m2 = mon_nat.model_copy(deep=True, update={"id": "m-fan-1", "status": "alive", "health": 80.0, "max_health": 80.0})
    r1 = combat.resolve_monster_encounter(
        [h1], m1, 50, "w1", "high_fantasy_isekai", "Wilds", "monster",
        FastRNG.from_stream("COMBAT-DET-77", "fan_pair"), fauna, craft, ResourceLedger(), set(), [], []
    )
    r2 = combat.resolve_monster_encounter(
        [h2], m2, 50, "w1", "high_fantasy_isekai", "Wilds", "monster",
        FastRNG.from_stream("COMBAT-DET-77", "fan_pair"), fauna, craft, ResourceLedger(), set(), [], []
    )
    assert r1.record.summary == r2.record.summary
    assert r1.record.damage_dealt == r2.record.damage_dealt
    assert "Ember Bolt" in r1.record.notable_spells

    # Survival-first retreat triggers when hero starts below 40% HP
    wounded = hero.model_copy(deep=True)
    wounded.health = wounded.max_health * 0.25
    m_boss = mon_nat.model_copy(deep=True, update={"id": "m-boss", "status": "alive", "health": 400.0, "max_health": 400.0})
    r_ret = combat.resolve_monster_encounter(
        [wounded], m_boss, 60, "w1", "high_fantasy_isekai", "Crags", "monster",
        FastRNG.from_stream("COMBAT-DET-77", "retreat"), fauna, craft, ResourceLedger(), set(), [], []
    )
    assert r_ret.retreated is True
    assert wounded.combat_retreats == 1


def test_divine_artifact_requires_equipped_and_meaningful_contribution() -> None:
    """
    A Mythic enchanted masterwork blade carried unequipped in inventory MUST NOT ascend to Divine.
    Only an actively equipped Mythic artifact that deals >= 15% damage against the Floor 5 Sovereign ascends!
    """
    _, prog, craft, souls = _make_hero("DIVINE-GATE-99")
    fauna = FaunaEcologySystem()
    combat = CombatSystem(prog, MagicRegistry())
    warrior = souls[0]
    warrior.level = 24
    warrior.attributes.STR = 26
    warrior.attributes.VIT = 24
    warrior.health = 240.0
    warrior.max_health = 240.0
    warrior.stamina = 180.0
    warrior.max_stamina = 180.0
    warrior.skills.append(SkillEntry(skill_id="swordsmanship", name="Swordsmanship", xp=5000.0, rank="S"))

    # Item A: Mythic enchanted blade NOT equipped (merely carried in ownership)
    carried_only = ItemInstance(
        id="itm-carried-mythic",
        world_id="w1",
        template_id="leyforged_blade",
        name="Unwielded Starblade",
        category="weapon",
        equip_slot="weapon",
        icon="sword",
        creator_name="Master Forger",
        quality=95,
        original_quality=95,
        rarity="mythic",
        durability=140,
        max_durability=140,
        owner_type="citizen",
        owner_id=warrior.id,
        value_copper=800,
        reserved_combat_stats={"attack_rating": 24, "spell_power": 8},
        enchantment_id="ember_brand",
        enchantment_name="Ember Brand",
        enchantment_bonuses={"attack_rating_bonus": 7.0},
    )
    # Item B: Mythic enchanted blade ACTIVELY equipped in weapon slot
    wielded_blade = carried_only.model_copy(deep=True, update={"id": "itm-wielded-mythic", "name": "Dawnbreaker Leyblade"})
    craft.items[carried_only.id] = carried_only
    craft.items[wielded_blade.id] = wielded_blade
    warrior.equipped_items["weapon"] = wielded_blade.id

    sovereign = MonsterEntityData(
        id="mon-sov-5",
        world_id="w1",
        species_id="ancient_ley_guardian",
        name="The Crowned Aether Sovereign",
        category="dungeon_guardian",
        threat_rank="S",
        level=24,
        x=warrior.x,
        y=warrior.y,
        home_x=warrior.x,
        home_y=warrior.y,
        health=120.0,
        max_health=120.0,
        attack=18.0,
        defense=14.0,
        is_unique_guardian=True,
        dungeon_id="labyrinth-1",
        floor_number=5,
    )
    notifs = []
    events = []
    res = combat.resolve_monster_encounter(
        fighters=[warrior],
        monster=sovereign,
        tick=500,
        world_id="w1",
        world_theme="high_fantasy_isekai",
        location_label="The Celestial Labyrinth — Floor 5",
        encounter_kind="guardian",
        rng=FastRNG.from_stream("DIVINE-GATE-99", "sovereign"),
        fauna=fauna,
        crafting=craft,
        ledger=ResourceLedger(),
        dirty_citizens=set(),
        notifications=notifs,
        global_events=events,
        is_floor5_sovereign=True,
        is_floor3_plus_guardian=True,
    )
    assert res.victory is True
    # Carried-only Mythic item MUST remain mythic (merely carrying is insufficient!)
    assert craft.items[carried_only.id].rarity == "mythic"
    # Actively wielded Mythic blade that dealt decisive damage ascends to DIVINE!
    assert craft.items[wielded_blade.id].rarity == "divine"
    assert any("Ascended to DIVINE rarity" in p.event for p in craft.items[wielded_blade.id].provenance)
    assert any(n[0] == "ARTIFACT_ASCENDED" for n in notifs)
    assert any(t.title_id == "divine_bearer" for t in warrior.titles_earned)
