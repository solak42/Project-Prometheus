"""Version 0.6 crafting recipes, resource conservation, spoilage, salve healing, rarity justification & equipment tests."""

from __future__ import annotations

from app.models.schemas import BuildingData, SettlementData, SkillEntry
from app.simulation.agriculture import step_wells_and_spoilage
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.crafting import CraftingSystem, RecipeRegistry, classify_rarity
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def test_recipes_registry_grounded_and_zero_leather() -> None:
    """All 33 recipes, 19 commodities, and 26 item templates load cleanly with grounded plant/wildlife/monster inputs."""
    reg = RecipeRegistry()
    assert len(reg.commodities) == 19
    assert len(reg.recipes) == 33
    assert len(reg.item_templates) == 26

    # Leather is strictly grounded in cured raw_hide (from v0.8 wildlife); plant cloth consumes food
    cure_rec = reg.recipes["cure_leather"]
    assert cure_rec.inputs.get("raw_hide", 0) >= 2
    assert cure_rec.output_id == "leather"
    cloth_rec = reg.recipes["weave_cloth"]
    assert cloth_rec.inputs.get("food", 0) >= 2
    assert cloth_rec.output_id == "woven_cloth"


def test_rarity_strictly_justified_and_legendary_gated() -> None:
    """Common..Epic depend on skill rank, material tier, quality & workshop; Legendary/Mythic/Divine NEVER roll randomly."""
    assert classify_rarity(45, "F", 1, False) == "common"
    assert classify_rarity(62, "D", 1, False) == "uncommon"
    # High quality alone without skill rank or tier-2 materials cannot become Rare/Epic!
    assert classify_rarity(95, "F", 2, True) == "common"
    assert classify_rarity(95, "C", 1, True) == "uncommon"
    assert classify_rarity(80, "C", 2, False) == "rare"
    # Epic requires quality >= 89, Rank B+, tier-2 materials, AND advanced workshop
    assert classify_rarity(92, "B", 2, False) == "rare"
    assert classify_rarity(92, "B", 2, True) == "epic"
    # Even SSS rank with quality 100 NEVER rolls Legendary/Mythic/Divine in v0.6
    assert classify_rarity(100, "SSS", 3, True) == "epic"


def test_crafting_conservation_equipment_provenance_wear_and_repair() -> None:
    """Crafting consumes exact inputs, records waste, equips bonuses, tracks provenance, wears down, and repairs."""
    gen = generate_world(seed="CRAFT-TEST-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("CRAFT-TEST-01", species, prog)
    ss = SettlementSystem("CRAFT-TEST-01", 64, 64, species, prog, blood, BuildingRegistry())
    craft = CraftingSystem("CRAFT-TEST-01", ss, prog, RecipeRegistry())
    cs = CitizenSystem("CRAFT-TEST-01", 64, 64, species, prog, blood, ss, None, None, craft)

    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 2, "balanced")
    artisan = souls[0]
    artisan.skills.append(
        SkillEntry(skill_id="smithing", name="Smithing", xp=800.0, rank="B", historical_highest_rank="B")
    )
    artisan.aptitudes.crafting = 0.92

    sett = SettlementData(id="s-craft", world_id="w1", name="Forgehold", x=20, y=20, founded_tick=0, resident_count=2)
    sett.reserves.timber = 20
    sett.reserves.ore = 10
    sett.reserves.metal_ingot = 10
    sett.reserves.planks = 10
    sett.reserves.food = 30
    ss.settlements[sett.id] = sett
    ss.buildings["b-ws"] = BuildingData(
        id="b-ws", settlement_id=sett.id, building_type="basic_workshop", name="Basic Workshop", x=20, y=20, status="complete"
    )
    ss.buildings["b-sm"] = BuildingData(
        id="b-sm", settlement_id=sett.id, building_type="smithy", name="Blacksmith Forge", x=20, y=20, status="complete"
    )
    artisan.home_settlement_id = sett.id
    artisan.x, artisan.y = 20, 20
    ss.rebuild_indexes(souls)

    # 1. Craft Woven Cloth -> consumes exact real food and logs waste!
    rng = FastRNG(12345)
    total_food_before = sett.reserves.food + artisan.inventory.get("food", 0)
    ok, _, msg = craft.execute_craft(
        "w1", artisan, sett, craft.registry.recipes["weave_cloth"], 10, rng, [], [], ledger=ss.ledger
    )
    assert ok is True
    assert total_food_before - (sett.reserves.food + artisan.inventory.get("food", 0)) == 3
    assert sett.reserves.woven_cloth == 2
    assert ss.ledger.crafted_inputs_consumed >= 3
    assert ss.ledger.crafted_outputs_produced >= 2
    assert ss.ledger.production_waste >= 1

    # 2. Craft Iron Pickaxe -> persistent item with provenance, auto-equipped, provides mining_yield_bonus
    ingots_before = sett.reserves.metal_ingot
    planks_before = sett.reserves.planks
    ok2, item, _ = craft.execute_craft(
        "w1", artisan, sett, craft.registry.recipes["forge_iron_pickaxe"], 20, rng, [], [], ledger=ss.ledger
    )
    assert ok2 is True and item is not None
    assert sett.reserves.metal_ingot == ingots_before - 2
    assert sett.reserves.planks == planks_before - 1
    assert item.creator_id == artisan.id
    assert item.created_settlement_id == sett.id
    assert item.created_tick == 20
    assert item.quality == item.original_quality
    assert item.rarity in ("common", "uncommon", "rare", "epic")
    assert len(item.provenance) >= 1
    assert artisan.equipped_items.get("tool") == item.id

    bonuses = craft.get_citizen_bonuses(artisan)
    assert bonuses.get("mining_yield_bonus", 0.0) > 0.0

    # 3. Craft Iron Sword -> clearly separates v0.8 reserved combat stats from current bonuses
    ok3, sword, _ = craft.execute_craft(
        "w1", artisan, sett, craft.registry.recipes["forge_iron_sword"], 25, rng, [], [], ledger=ss.ledger
    )
    assert ok3 is True and sword is not None
    assert sword.reserved_combat_stats.get("attack_rating", 0) > 0

    # 4. Durability wear & material-conserving repair
    orig_dur = item.durability
    craft.apply_equipment_wear(artisan, "tool", 50, 30, ledger=ss.ledger)
    assert item.durability == orig_dur - 50
    ingots_pre_repair = sett.reserves.metal_ingot
    repaired = craft.repair_owned_item(artisan, sett, item, 35, ledger=ss.ledger)
    assert repaired is True
    assert item.durability > orig_dur - 50
    assert item.repairs_count == 1
    assert sett.reserves.metal_ingot == ingots_pre_repair - 1
    assert any("Repaired" in p.event for p in item.provenance)


def test_preserved_food_slow_spoilage_and_herbal_salve_bounded_healing() -> None:
    """Preserved food spoils ~85% slower than raw food (not zero); herbal salve heals bounded HP with cooldown."""
    gen = generate_world(seed="SPOIL-SALVE-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("SPOIL-SALVE-01", species, prog)
    ss = SettlementSystem("SPOIL-SALVE-01", 64, 64, species, prog, blood, BuildingRegistry())
    craft = CraftingSystem("SPOIL-SALVE-01", ss, prog, RecipeRegistry())
    cs = CitizenSystem("SPOIL-SALVE-01", 64, 64, species, prog, blood, ss, None, None, craft)

    sett = SettlementData(id="s-spoil", world_id="w1", name="Drywatch", x=20, y=20, founded_tick=0, resident_count=5)
    sett.reserves.food = 100
    sett.reserves.preserved_food = 100
    ss.settlements[sett.id] = sett
    ss.buildings_by_settlement[sett.id] = []

    # Step 20 spoilage intervals (every 20 ticks -> 20*20 = 400 ticks)
    for step_idx in range(1, 21):
        step_wells_and_spoilage(ss.settlements, ss.buildings_by_settlement, gen.tiles, 64, step_idx * 20, set(), ss.ledger)

    raw_lost = 100 - sett.reserves.food
    preserved_lost = 100 - sett.reserves.preserved_food
    assert raw_lost > 10
    assert preserved_lost > 0, "Preserved food must still experience slow bounded spoilage, not infinite shelf life"
    assert preserved_lost < raw_lost * 0.45, "Preserved food must spoil substantially slower than raw food"

    # Herbal salve bounded healing (+18 HP, never over max_health, 15-tick cooldown)
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "balanced")
    c = souls[0]
    c.needs.hunger = 0.90
    c.needs.thirst = 0.90
    c.health = max(10.0, c.max_health * 0.40)
    c.inventory["herbal_salve"] = 2
    hp_before = c.health
    cs.step_citizens([c], {c.id: c}, gen.tiles, 40, "w1", 1, set(), set())
    assert c.current_action == "use_salve"
    assert c.inventory["herbal_salve"] == 1
    assert c.health > hp_before and c.health <= c.max_health
    assert c.last_salve_tick == 40
    assert ss.ledger.herbal_salves_used == 1

    # Immediate next tick (tick 41): cooldown blocks second salve use!
    c.health = max(10.0, c.max_health * 0.40)
    cs.step_citizens([c], {c.id: c}, gen.tiles, 41, "w1", 1, set(), set())
    assert c.current_action != "use_salve"
    assert c.inventory["herbal_salve"] == 1
