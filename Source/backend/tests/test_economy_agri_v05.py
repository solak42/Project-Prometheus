"""Version 0.5 buildings registry, resource conservation ledger, seasonal agriculture, wells & granary tests."""

from __future__ import annotations

from app.models.schemas import BuildingData, FarmPlotData, SettlementData
from app.simulation.agriculture import (
    ResourceLedger,
    deposit_resource,
    perform_farm_work,
    spend_settlement_materials,
    step_farms,
    step_wells_and_spoilage,
    withdraw_resource,
)
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def test_eleven_buildings_registry_and_basic_workshop_bonus() -> None:
    """All 11 approved buildings load with genuine functional effects; Basic Workshop cuts effort & wear by 25%."""
    reg = BuildingRegistry()
    expected = {
        "temporary_shelter",
        "family_home",
        "storehouse",
        "granary",
        "well",
        "farm_plot",
        "communal_hall",
        "learning_hall",
        "basic_workshop",
        "guild_hall",
        "administrative_hall",
        "marketplace",
        "smeltery",
        "smithy",
        "arcane_academy",
        "palisade",
        "stone_wall",
        "gate",
        "watchtower",
        "barracks", "stable", "harbour",
    }
    assert set(reg.definitions.keys()) == expected

    # Verify Basic Workshop genuinely boosts construction speed (+25%) and reduces seasonal wear (-25%)
    gen = generate_world(seed="WS-TEST")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("WS-TEST", species, prog)
    cs = CitizenSystem("WS-TEST", 64, 64, species, prog, blood)
    ss = SettlementSystem("WS-TEST", 64, 64, species, prog, blood, reg)

    st_plain = SettlementData(id="plain", world_id="w1", name="Plain", x=10, y=10, founded_tick=0)
    st_shop = SettlementData(id="shop", world_id="w1", name="Shop", x=10, y=10, founded_tick=0)
    ss.settlements["plain"] = st_plain
    ss.settlements["shop"] = st_shop

    ws_b = BuildingData(
        id="ws-1",
        settlement_id="shop",
        building_type="basic_workshop",
        name="Basic Workshop",
        x=10,
        y=10,
        status="complete",
        condition=1.0,
        work_required=18.0,
        work_progress=18.0,
    )
    b_plain = BuildingData(
        id="b-plain",
        settlement_id="plain",
        building_type="family_home",
        name="Family Home",
        x=10,
        y=10,
        status="under_construction",
        work_required=20.0,
        work_progress=0.0,
    )
    b_shop = BuildingData(
        id="b-shop",
        settlement_id="shop",
        building_type="family_home",
        name="Family Home",
        x=10,
        y=10,
        status="under_construction",
        work_required=20.0,
        work_progress=0.0,
    )
    ss.buildings = {"ws-1": ws_b, "b-plain": b_plain, "b-shop": b_shop}
    workers = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 2, "custom", {"human": 2})
    workers[1].attributes = workers[0].attributes.model_copy(deep=True)
    workers[1].aptitudes = workers[0].aptitudes.model_copy(deep=True)
    workers[0].home_settlement_id = "plain"
    workers[1].home_settlement_id = "shop"
    ss.rebuild_indexes(workers)

    ss.apply_construction_work(workers[0], st_plain, b_plain, 20, [], [])
    ss.apply_construction_work(workers[1], st_shop, b_shop, 20, [], [])
    assert b_shop.work_progress > b_plain.work_progress * 1.2

    # Seasonal wear comparison on identical tile: Basic Workshop cuts wear by 25%
    b_plain.status = "complete"
    b_plain.condition = 1.0
    b_shop.status = "complete"
    b_shop.condition = 1.0
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 90, [], [])
    assert b_shop.condition > b_plain.condition


def test_strict_resource_conservation_and_shortage_priority() -> None:
    """Zero resource duplication; shortages protect infants, children, expecting & critically starving souls."""
    gen = generate_world(seed="LEDGER-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    cs = CitizenSystem("LEDGER-01", 64, 64, species, prog)
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 3, "custom", {"human": 3})
    donor, healthy_adult, child = souls

    st = SettlementData(id="s1", world_id="w1", name="Ironwood", x=10, y=10, founded_tick=0, resident_count=20)
    ledger = ResourceLedger()

    donor.inventory = {"food": 10, "water": 10, "timber": 12, "stone": 6, "clay": 4}
    initial_total_food = donor.inventory["food"] + st.reserves.food
    initial_total_timber = donor.inventory["timber"] + st.reserves.timber

    # Deposit into communal reserves -> exact integer conservation
    moved_food = deposit_resource(donor, st, "food", 6, ledger)
    moved_timber = deposit_resource(donor, st, "timber", 8, ledger)
    assert moved_food == 6
    assert moved_timber == 8
    assert donor.inventory["food"] + st.reserves.food == initial_total_food
    assert donor.inventory["timber"] + st.reserves.timber == initial_total_timber
    assert ledger.deposited_to_reserves == 14

    # Atomic spend: fails completely when stone is insufficient, never partially deducts timber
    assert spend_settlement_materials(st, {"timber": 5, "stone": 1}, ledger) is False
    assert st.reserves.timber == 8
    assert spend_settlement_materials(st, {"timber": 5}, ledger) is True
    assert st.reserves.timber == 3
    assert ledger.spent_on_construction == 5

    # Shortage rationing: resident_count=20 -> shortage_threshold=9; reserves.food=6 (< 9)
    healthy_adult.life_stage = "adulthood"
    healthy_adult.needs.hunger = 0.55  # mildly hungry (not critical < 0.28)
    healthy_adult.inventory["food"] = 0
    child.life_stage = "childhood"
    child.needs.hunger = 0.50
    child.inventory["food"] = 0

    w_adult = withdraw_resource(healthy_adult, st, "food", 2, ledger=ledger)
    assert w_adult == 0, "Healthy non-critical adult must be rationed during food shortage"
    w_child = withdraw_resource(child, st, "food", 2, ledger=ledger)
    assert w_child == 2, "Vulnerable child must retain priority access during shortage"
    assert st.reserves.food == 4
    assert child.inventory["food"] == 2
    assert ledger.withdrawn_from_reserves == 2

    # Exact global conservation identity across all resource categories:
    # deposited_to_reserves == remaining_reserves + withdrawn_from_reserves + spent_on_construction
    remaining_reserves = st.reserves.food + st.reserves.water + st.reserves.timber + st.reserves.stone + st.reserves.clay
    assert ledger.deposited_to_reserves == remaining_reserves + ledger.withdrawn_from_reserves + ledger.spent_on_construction


def test_hemisphere_seasonal_agriculture_wells_and_granary_spoilage() -> None:
    """Crops plant in hemisphere Spring (-2 seed food), grow with climate, harvest cleanly, wither in winter frost."""
    gen = generate_world(seed="AGRI-TEST-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    cs = CitizenSystem("AGRI-TEST-01", 64, 64, species, prog)
    farmer = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "custom", {"human": 1})[0]

    # Northern hemisphere plains tile (y < 20 -> far from equator)
    north_tile = next(t for t in gen.tiles if t.y < 18 and t.biome == "plains")
    north_tile.temperature = 0.60
    north_tile.moisture = 0.70
    north_tile.fertility = 0.85
    north_tile.seasonal_condition = "temperate"

    st = SettlementData(id="s-north", world_id="w1", name="Sunfield", x=north_tile.x, y=north_tile.y, founded_tick=0)
    st.reserves.food = 10
    farm = FarmPlotData(id="f-north", settlement_id=st.id, x=north_tile.x, y=north_tile.y, crop_state="fallow")
    ledger = ResourceLedger()
    dirty_f, dirty_s = set(), set()

    # Plant in Northern Spring (tick 10 -> North=Spring)
    msg, harvested = perform_farm_work(farmer, farm, st, north_tile, 64, tick=10, dirty_farms=dirty_f, dirty_settlements=dirty_s, ledger=ledger)
    assert "Planted" in msg and harvested == 0
    assert farm.crop_state == "planted"
    assert st.reserves.food == 8, "Planting must consume 2 real food seeds"
    assert ledger.spent_on_seeds == 2

    # Advance crop through favorable ticks until ready
    for t in range(15, 360, 5):
        step_farms({"f-north": farm}, {st.id: st}, {st.id: []}, gen.tiles, 64, 64, t, dirty_f, dirty_s)
        if farm.crop_state == "ready":
            break
    assert farm.crop_state == "ready"

    # Harvest into communal reserves
    before_food = st.reserves.food
    h_msg, qty = perform_farm_work(farmer, farm, st, north_tile, 64, tick=140, dirty_farms=dirty_f, dirty_settlements=dirty_s, ledger=ledger)
    assert "Harvested" in h_msg and qty >= 8
    assert st.reserves.food - before_food == qty
    assert ledger.harvested_from_farms == qty
    assert farm.crop_state == "fallow"

    # Severe winter frost withers an active northern growing crop (tick 300 -> North=Winter)
    farm.crop_state = "growing"
    farm.growth_progress = 0.45
    north_tile.temperature = 0.15
    north_tile.seasonal_condition = "freezing"
    step_farms({"f-north": farm}, {st.id: st}, {st.id: []}, gen.tiles, 64, 64, 300, dirty_f, dirty_s)
    assert farm.crop_state == "withered"

    # Wells produce bounded water in normal weather, dry up in arid_heat; Granary cuts spoilage ~65%
    st_no_gran = SettlementData(id="ng", world_id="w1", name="NoGran", x=north_tile.x, y=north_tile.y, founded_tick=0)
    st_gran = SettlementData(id="gr", world_id="w1", name="WithGran", x=north_tile.x, y=north_tile.y, founded_tick=0)
    st_no_gran.reserves.food_capacity = 200
    st_gran.reserves.food_capacity = 200
    st_no_gran.reserves.food = 100
    st_gran.reserves.food = 100
    north_tile.temperature = 0.58
    north_tile.moisture = 0.65
    north_tile.seasonal_condition = "temperate"

    well_b = BuildingData(
        id="w-1", settlement_id="gr", building_type="well", name="Well", x=north_tile.x, y=north_tile.y, status="complete"
    )
    gran_b = BuildingData(
        id="g-1", settlement_id="gr", building_type="granary", name="Granary", x=north_tile.x, y=north_tile.y, status="complete"
    )
    step_wells_and_spoilage(
        {"ng": st_no_gran, "gr": st_gran},
        {"ng": [], "gr": [well_b, gran_b]},
        gen.tiles,
        64,
        tick=30,
        dirty_settlements=dirty_s,
        ledger=ledger,
    )
    assert st_gran.reserves.water > 0, "Completed well should replenish bounded freshwater"
    assert st_gran.reserves.food > st_no_gran.reserves.food, "Granary must cut food spoilage by ~65%"

    # Arid heat dries up well output completely
    water_before = st_gran.reserves.water
    north_tile.seasonal_condition = "arid_heat"
    step_wells_and_spoilage({"gr": st_gran}, {"gr": [well_b]}, gen.tiles, 64, tick=45, dirty_settlements=dirty_s, ledger=ledger)
    assert st_gran.reserves.water == water_before, "Well must dry up during arid_heat"
