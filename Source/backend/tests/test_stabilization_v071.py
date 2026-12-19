"""Version 0.7.1 Stabilization regression tests covering all 4 Phase Zero root causes."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.core.config import BUILDING_WEAR_PER_SEASON, CARAVAN_ABORT_THIRST
from app.models.schemas import (
    BuildingData,
    CaravanData,
    FarmPlotData,
    SettlementData,
    SettlementReserves,
)
from app.simulation.bloodlines import BloodlinesSystem, canonical_pair
from app.simulation.citizens import CitizenSystem
from app.simulation.crafting import CraftingSystem
from app.simulation.economy import EconomySystem
from app.simulation.engine import SimulationEngine
from app.simulation.freshwater import FreshwaterSystem
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildSystem
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.settlements import SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.trade import TradeSystem
from app.simulation.wealth import WealthSystem
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _make_trade_rig(seed: str = "STAB-CARAVAN-01"):
    gen = generate_world(seed)
    FreshwaterSystem(seed, gen.width, gen.height).populate_freshwater(gen.tiles)
    ManaSystem(seed, gen.width, gen.height).populate_mana_field(gen.tiles)
    # Normalize a clean plains corridor across y=32 so terrain never blocks movement
    for x in range(10, 48):
        t = gen.tiles[32 * gen.width + x]
        t.biome = "plains"
        t.elevation = 0.45
        t.water_kind = "land"
        t.freshwater_amount = 0
        t.max_freshwater_amount = 0
        t.seasonal_condition = "temperate"

    sp_reg = get_default_species_registry()
    prog = ProgressionSystem()
    bl = BloodlinesSystem(seed, sp_reg, prog)
    ss = SettlementSystem(seed, gen.width, gen.height, sp_reg, prog, bl)
    gov = GovernanceSystem(seed, gen.width, gen.height, ss, bl, prog)
    gld = GuildSystem(seed, ss, bl, prog)
    crf = CraftingSystem(seed, ss, prog)
    wl = WealthSystem(ss, bl, gld, crf)
    eco = EconomySystem(seed, gen.height, ss, gov, gld, crf, wl, prog)
    trd = TradeSystem(seed, gen.width, gen.height, sp_reg, ss, eco, wl, crf, prog)
    cs = CitizenSystem(
        seed, gen.width, gen.height, sp_reg, prog, bl, ss, gov, gld, crf, wl, eco, trd
    )

    founders = cs.awaken_founders("w-stab", gen.tiles, 0, "high_fantasy_isekai", 6, "balanced")
    for f in founders:
        f.life_stage = "adulthood"
        f.health = f.max_health
        f.stamina = f.max_stamina
        f.needs.hunger = 0.90
        f.needs.thirst = 0.90
        f.needs.fatigue = 0.90
        f.inventory = {"food": 0, "water": 0, "preserved_food": 0}
        f.x, f.y = 14, 32

    s_a = SettlementData(
        id="set-0001",
        world_id="w-stab",
        name="Westford",
        tier="village",
        status="active",
        x=14,
        y=32,
        founded_tick=0,
        resident_count=6,
        housing_capacity=12,
        reserves=SettlementReserves(food=80, water=80, timber=40, stone=30, ore=30, food_capacity=300, water_capacity=300, material_capacity=300),
        treasury_copper=200,
        currency_accepted=True,
        currency_name="West Marks",
        market_prices={"ore": 5, "timber": 5, "stone": 5, "food": 4},
    )
    s_b = SettlementData(
        id="set-0002",
        world_id="w-stab",
        name="Eastwatch",
        tier="village",
        status="active",
        x=32,
        y=32,
        founded_tick=0,
        resident_count=6,
        housing_capacity=12,
        reserves=SettlementReserves(food=80, water=80, timber=40, stone=30, ore=0, food_capacity=300, water_capacity=300, material_capacity=300),
        treasury_copper=250,
        currency_accepted=True,
        currency_name="West Marks",
        market_prices={"ore": 24, "timber": 14, "stone": 14, "food": 4},
    )
    b_mkt = BuildingData(
        id="bld-0001",
        settlement_id=s_a.id,
        building_type="marketplace",
        name="Market Square",
        x=14,
        y=32,
        status="complete",
        work_progress=18.0,
        work_required=18.0,
        condition=1.0,
        built_tick=0,
    )
    for f in founders:
        f.home_settlement_id = s_a.id
        f.home_x, f.home_y = s_a.x, s_a.y
    ss.reset_stores([s_a, s_b], [b_mkt], [], founders)
    return gen, founders, s_a, s_b, ss, eco, wl, trd, cs


def test_caravan_dispatch_refusal_protects_emergency_reserves_and_carry_cap() -> None:
    """Caravan dispatch must refuse when water/food is below emergency reserves or exceeds carry cap."""
    gen, founders, s_a, s_b, ss, eco, wl, trd, cs = _make_trade_rig()
    dirty: set[str] = set()

    # Case 1: Origin water is strictly at/below emergency floor -> MUST refuse dispatch!
    s_a.reserves.water = eco.emergency_water_floor(s_a)
    dispatched = trd.dispatch_caravans("w-stab", gen.tiles, 30, dirty)
    assert dispatched == 0, "Must refuse dispatch when origin lacks exportable water above emergency floor"
    assert s_a.reserves.water == eco.emergency_water_floor(s_a), "Emergency water reserve must never be breached"

    # Case 2: Origin has water, but destination is 26 tiles away (round-trip provisions exceed carry cap when dest has 0 water)
    s_a.reserves.water = 120
    s_b.x = 40
    s_b.reserves.water = 0
    s_b.reserves.food = 0
    dispatched_far = trd.dispatch_caravans("w-stab", gen.tiles, 60, dirty)
    assert dispatched_far == 0, "Must refuse route whose safe round-trip provisions exceed merchant carrying capacity"


def test_caravan_extended_journey_resupply_freshwater_rest_and_conservation() -> None:
    """Extended 14-tile caravan uses real provisions, resupplies at destination, drinks en route, rests, and conserves all copper."""
    gen, founders, s_a, s_b, ss, eco, wl, trd, cs = _make_trade_rig()
    s_b.x = 28  # 14 tiles away (28-tile round trip)
    # Give merchant a modest strength so carry cap cleanly fits outbound+buffer provisions
    for f in founders:
        f.attributes.STR = 15
    # Place a real spring halfway along the corridor at (21, 32)
    spring = gen.tiles[32 * gen.width + 21]
    spring.water_kind = "spring"
    spring.freshwater_amount = 40
    spring.max_freshwater_amount = 40

    initial_copper = wl.total_currency_in_world(founders, trd.total_caravan_copper())
    dirty_c: set[str] = set()
    dispatched = trd.dispatch_caravans("w-stab", gen.tiles, 30, dirty_c)
    assert dispatched == 1

    cv = next(iter(trd.caravans.values()))
    merchant = next(f for f in founders if f.id == cv.merchant_id)
    assert merchant.inventory.get("water", 0) >= 4
    assert merchant.inventory.get("food", 0) + merchant.inventory.get("preserved_food", 0) >= 3

    cit_map = {f.id: f for f in founders}
    dirty_tiles: set[int] = set()
    rested_on_road = False
    for t in range(31, 130):
        cs.step_citizens([merchant], cit_map, gen.tiles, t, "w-stab", 1, dirty_tiles=dirty_tiles, dirty_citizens=dirty_c)
        if merchant.current_action == "rest" and cv.status in ("outbound", "returning"):
            rested_on_road = True
        if cv.status == "completed":
            break

    assert merchant.life_status == "alive", f"Merchant died unexpectedly: {merchant.cause_of_death} ({merchant.decision_reason})"
    assert cv.status == "completed", f"Caravan failed to complete round trip: status={cv.status}"
    assert rested_on_road, "Merchant should rest during extended journey rather than marching to 0 fatigue"
    assert spring.freshwater_amount < 40 or (32 * gen.width + 21) in dirty_tiles or s_b.reserves.water < 80
    final_copper = wl.total_currency_in_world(founders, trd.total_caravan_copper())
    assert final_copper == initial_copper, "Total currency must be strictly conserved across round-trip caravan"


def test_caravan_emergency_abort_and_merchant_death_conserve_all_cargo_and_copper() -> None:
    """Depleted provisions with inaccessible water trigger safe abort & immediate survival AI, conserving 100% of cargo & copper."""
    gen, founders, s_a, s_b, ss, eco, wl, trd, cs = _make_trade_rig()
    merchant = founders[0]
    merchant.x, merchant.y = 22, 32
    merchant.needs.thirst = CARAVAN_ABORT_THIRST - 0.08
    merchant.needs.hunger = 0.80
    merchant.inventory = {"food": 2, "water": 0, "preserved_food": 0}
    merchant.copper_balance = 10

    cv = CaravanData(
        id="crv-00001",
        world_id="w-stab",
        merchant_id=merchant.id,
        merchant_name=merchant.name,
        origin_settlement_id=s_a.id,
        origin_name=s_a.name,
        destination_settlement_id=s_b.id,
        destination_name=s_b.name,
        x=22,
        y=32,
        dest_x=s_b.x,
        dest_y=s_b.y,
        status="outbound",
        cargo={"ore": 5},
        purse_copper=35,
        departed_tick=10,
        expected_profit_copper=50,
    )
    trd.caravans[cv.id] = cv
    trd.active_caravan_by_merchant[merchant.id] = cv.id

    copper_before = wl.total_currency_in_world(founders, trd.total_caravan_copper())
    dirty_c: set[str] = set()
    handled = trd.step_caravan_for_merchant(
        "w-stab", merchant, gen.tiles, 25, FastRNG(42), dirty_c, [], []
    )
    assert handled is False, "Emergency abort must return False so citizen survival AI runs immediately"
    assert cv.status == "aborted"
    assert merchant.id not in trd.active_caravan_by_merchant
    assert merchant.copper_balance == 45, "Purse copper (35) must transfer cleanly to living merchant (10 + 35)"
    assert merchant.inventory.get("ore", 0) == 5, "Cargo (5 ore) must be preserved on merchant, never discarded"
    assert wl.total_currency_in_world(founders, trd.total_caravan_copper()) == copper_before

    # Now verify merchant death mid-caravan ALSO preserves both purse AND cargo before inheritance
    m2 = founders[1]
    m2.copper_balance = 5
    cv2 = CaravanData(
        id="crv-00002",
        world_id="w-stab",
        merchant_id=m2.id,
        merchant_name=m2.name,
        origin_settlement_id=s_a.id,
        origin_name=s_a.name,
        destination_settlement_id=s_b.id,
        destination_name=s_b.name,
        x=24,
        y=32,
        dest_x=s_b.x,
        dest_y=s_b.y,
        status="outbound",
        cargo={"stone": 4},
        purse_copper=25,
        departed_tick=20,
        expected_profit_copper=40,
    )
    trd.caravans[cv2.id] = cv2
    trd.active_caravan_by_merchant[m2.id] = cv2.id
    m2.life_status = "deceased"
    trd.handle_merchant_death(m2, 30, dirty_c)
    assert m2.copper_balance == 30
    assert m2.inventory.get("stone", 0) == 4
    assert cv2.status == "aborted"
    assert cv2.purse_copper == 0
    assert cv2.cargo == {}


def test_building_elapsed_time_decay_and_non_deadlocking_maintenance() -> None:
    """Wear depends strictly on elapsed ticks, neglected structures still collapse, and missing stone never deadlocks timber repairs."""
    gen = generate_world("STAB-MAINT-01")
    for t in gen.tiles:
        t.seasonal_condition = "temperate"
    sp_reg = get_default_species_registry()
    prog = ProgressionSystem()
    bl = BloodlinesSystem("STAB-MAINT-01", sp_reg, prog)

    # Compare 3 calls of elapsed_ticks=30 vs 1 call of elapsed_ticks=90
    ss_a = SettlementSystem("STAB-MAINT-01", gen.width, gen.height, sp_reg, prog, bl)
    ss_b = SettlementSystem("STAB-MAINT-01", gen.width, gen.height, sp_reg, prog, bl)

    def _mk_sett(sid: str):
        return SettlementData(
            id=sid,
            world_id="w-m",
            name="MaintTown",
            tier="hamlet",
            status="active",
            x=20,
            y=20,
            founded_tick=0,
            resident_count=6,
            reserves=SettlementReserves(timber=10, stone=0, clay=0),
        )

    dummy_builder = CitizenSystem("STAB-MAINT-01", gen.width, gen.height, sp_reg, prog, bl).awaken_founders("w-m", gen.tiles, 0, "high_fantasy_isekai", 1, "balanced")[0]
    dummy_builder.home_settlement_id = "set-0001"
    sa, sb = _mk_sett("set-0001"), _mk_sett("set-0001")
    ba = BuildingData(id="bld-0001", settlement_id="set-0001", building_type="family_home", name="Family Home", x=20, y=20, status="complete", work_progress=14, work_required=14, condition=1.0, built_tick=0)
    bb = BuildingData(id="bld-0001", settlement_id="set-0001", building_type="family_home", name="Family Home", x=20, y=20, status="complete", work_progress=14, work_required=14, condition=1.0, built_tick=0)
    ss_a.reset_stores([sa], [ba], [], [dummy_builder])
    ss_b.reset_stores([sb], [bb], [], [dummy_builder])

    for step in (30, 60, 90):
        ss_a.step_seasonal_maintenance_and_tiers(gen.tiles, step, [], [], elapsed_ticks=30)
    ss_b.step_seasonal_maintenance_and_tiers(gen.tiles, 90, [], [], elapsed_ticks=90)
    assert abs(ba.condition - bb.condition) <= 0.0005, "Total wear must reflect elapsed ticks, not call frequency"
    assert abs((1.0 - bb.condition) - BUILDING_WEAR_PER_SEASON) <= 0.0005

    # Verify neglected buildings still decay naturally to damaged & abandoned
    for season_idx in range(1, 40):
        ss_b.step_seasonal_maintenance_and_tiers(gen.tiles, 90 * (season_idx + 1), [], [], elapsed_ticks=90)
    assert bb.status == "abandoned" and bb.condition == 0.0

    # Verify non-deadlocking affordable maintenance target selection:
    # Well (stone cost=1, unaffordable because stone=0) is FIRST in list; Family Home (timber cost=2, affordable) is SECOND
    b_well = BuildingData(id="bld-0001", settlement_id="set-0001", building_type="well", name="Well", x=20, y=20, status="damaged", work_progress=18, work_required=18, condition=0.15, built_tick=0)
    b_home = BuildingData(id="bld-0002", settlement_id="set-0001", building_type="family_home", name="Family Home", x=21, y=20, status="complete", work_progress=14, work_required=14, condition=0.50, built_tick=0)
    sa.reserves.timber = 6
    sa.reserves.stone = 0
    ss_a.reset_stores([sa], [b_well, b_home], [], [dummy_builder])
    chosen = ss_a.select_best_maintenance_target(sa)
    assert chosen is not None and chosen.id == "bld-0002", "Unaffordable stone building must not deadlock affordable timber repair"

    repaired = ss_a.apply_maintenance_work(dummy_builder, sa, chosen, 100)
    assert repaired is True
    assert sa.reserves.timber == 4, "Genuine maintenance timber cost (2) must be deducted"
    assert chosen.condition > 0.85


def test_farm_persistence_retirement_rebuild_and_reload_sync(tmp_path: Path) -> None:
    """Retired/collapsed/abandoned farm plots are deleted from SQLite, never resurrect on reload, and never duplicate coordinates."""
    db = Database(tmp_path / "stab_farms.db")
    repo = WorldRepository(db)
    eng = SimulationEngine(repo)
    w = eng.create_world("Farm Sync World", "STAB-FARM-01", "high_fantasy_isekai")
    eng.awaken_population(w.world.id, 12, "balanced", None, None, True)

    ss = eng._settlement_system
    assert ss is not None
    sett = SettlementData(
        id="set-0001",
        world_id=w.world.id,
        name="Agrivale",
        tier="hamlet",
        status="active",
        x=24,
        y=24,
        founded_tick=0,
        resident_count=4,
        total_harvested=42,
        reserves=SettlementReserves(timber=30, food=40, water=40),
    )
    b_farm = BuildingData(
        id="bld-0001",
        settlement_id=sett.id,
        building_type="farm_plot",
        name="Farm Plot",
        x=25,
        y=24,
        status="complete",
        work_progress=10,
        work_required=10,
        condition=0.01,
        built_tick=0,
    )
    fp = FarmPlotData(id="frm-0001", settlement_id=sett.id, x=25, y=24, crop_state="growing", total_harvested=12)
    # Inject a duplicate & an orphan farm row to verify load-time reconciliation too!
    fp_dup = FarmPlotData(id="frm-0002", settlement_id=sett.id, x=25, y=24, crop_state="fallow", total_harvested=0)
    fp_orphan = FarmPlotData(id="frm-0003", settlement_id=sett.id, x=26, y=24, crop_state="fallow", total_harvested=0)

    ss.settlements[sett.id] = sett
    ss.buildings[b_farm.id] = b_farm
    ss.farms = {fp.id: fp, fp_dup.id: fp_dup, fp_orphan.id: fp_orphan}
    # Assign 4 living citizens to Agrivale so the settlement stays active while testing farm collapse/rebuild
    for resident in eng._living_citizens[:4]:
        resident.home_settlement_id = sett.id
        resident.home_x, resident.home_y = sett.x, sett.y
    ss.rebuild_indexes(eng._living_citizens)
    eng.save_world(w.world.id)

    # Reload -> reconciliation must keep ONLY frm-0001 and queue frm-0002 & frm-0003 for deletion!
    eng.load_world(w.world.id)
    assert list(eng._settlement_system.farms.keys()) == ["frm-0001"]
    assert eng._settlement_system.deleted_farms == {"frm-0002", "frm-0003"}
    eng.save_world(w.world.id)

    con = sqlite3.connect(str(tmp_path / "stab_farms.db"))
    rows = con.execute("SELECT id FROM farm_plots WHERE world_id=?", (w.world.id,)).fetchall()
    con.close()
    assert [r[0] for r in rows] == ["frm-0001"], "Stale & duplicate farm rows must be deleted from SQLite"

    # Now let b_farm collapse via seasonal wear -> frm-0001 must disappear from BOTH memory AND SQLite!
    eng._settlement_system.step_seasonal_maintenance_and_tiers(eng._active_tiles, 90, [], [], elapsed_ticks=90)
    assert eng._settlement_system.buildings["bld-0001"].status == "abandoned"
    assert len(eng._settlement_system.farms) == 0
    assert "frm-0001" in eng._settlement_system.deleted_farms
    eng.save_world(w.world.id)

    eng.load_world(w.world.id)
    assert len(eng._settlement_system.farms) == 0, "Collapsed farm plot must NEVER resurrect on reload"
    # Historical settlement data must remain intact
    assert eng._settlement_system.settlements["set-0001"].total_harvested == 42
    assert eng._settlement_system.buildings["bld-0001"].status == "abandoned"

    # Rebuilding a new farm_plot at (25, 24) yields exactly 1 active farm_plot row across repeated saves/reloads
    builder = eng._living_citizens[0]
    new_site = eng._settlement_system._create_building_site(eng._settlement_system.settlements["set-0001"], "farm_plot", 25, 24, initial_progress=9.5)
    assert eng._settlement_system.apply_construction_work(builder, eng._settlement_system.settlements["set-0001"], new_site, 120, [], [])
    eng.save_world(w.world.id)
    eng.load_world(w.world.id)
    assert len(eng._settlement_system.farms) == 1

    # Settlement abandonment retires active farm plots in SQLite while keeping settlement history!
    for resident in eng._living_citizens:
        if resident.home_settlement_id == "set-0001":
            resident.home_settlement_id = None
            resident.home_x = None
            resident.home_y = None
    eng._settlement_system.rebuild_indexes(eng._living_citizens)
    eng._settlement_system.step_seasonal_maintenance_and_tiers(eng._active_tiles, 210, [], [], elapsed_ticks=90)
    assert eng._settlement_system.settlements["set-0001"].status == "abandoned"
    assert len(eng._settlement_system.farms) == 0
    eng.save_world(w.world.id)
    eng.load_world(w.world.id)
    assert len(eng._settlement_system.farms) == 0
    assert eng._settlement_system.settlements["set-0001"].total_harvested == 42


def test_widowhood_household_branching_and_isolation_consolidation(tmp_path: Path) -> None:
    """Partner death clears active partner_id, preserves 'widowed' history, Gen-2 marriage forms new household branch, and isolated adults consolidate."""
    db = Database(tmp_path / "stab_widow.db")
    repo = WorldRepository(db)
    eng = SimulationEngine(repo)
    w = eng.create_world("Bloodlines Stab", "STAB-WIDOW-01", "high_fantasy_isekai")
    eng.awaken_population(w.world.id, 12, "balanced", None, None, True)

    bl = eng._bloodlines_system
    assert bl is not None
    # Pick two unrelated same-species opposite-sex adults
    humans = [c for c in eng._living_citizens if c.species_id == "human"]
    a, b = humans[0], humans[1]
    a.biological_sex, b.biological_sex = "female", "male"
    a.life_stage = b.life_stage = "adulthood"
    a.partner_id = b.partner_id = None
    rel = bl.get_or_create_rel(a.id, b.id, 10)
    rel.familiarity = 0.8
    rel.friendship = 0.8
    rel.trust = 0.8
    rel.affection = 0.8
    dirty: set[str] = set()
    bl._form_partnership(a, b, rel, 10, FastRNG(7), [], [], dirty)
    orig_fam = a.family_id
    assert orig_fam is not None and b.family_id == orig_fam
    assert a.partner_id == b.id and b.partner_id == a.id

    # Spouse b dies -> a.partner_id cleared, historical relationship preserved as 'widowed'
    b.life_status = "deceased"
    b.death_tick = 20
    changed = bl.handle_partner_death(b, eng._citizen_by_id, 20, dirty)
    assert changed is True
    assert a.partner_id is None, "Surviving spouse must no longer be locked to deceased partner_id"
    hist_rel = bl.relationships[canonical_pair(a.id, b.id)]
    assert hist_rel.family_bond == "widowed", "Historical relationship must be preserved with 'widowed' bond"
    assert hist_rel.affection >= 0.8, "Historical affection/memory must never be deleted"

    # Surviving adult a (still holding orig_fam) can form a new partnership with c -> new distinct household branch!
    c = next(x for x in eng._living_citizens if x.id not in (a.id, b.id))
    c.species_id = "human"
    c.biological_sex = "male"
    c.life_stage = "adulthood"
    c.partner_id = None
    c.mother_id = "soul-9991"  # simulate Gen-2 parentage
    c.family_id = orig_fam  # even if holding an existing family_id, new marriage forms a new branch!
    rel_ac = bl.get_or_create_rel(a.id, c.id, 30)
    rel_ac.familiarity = 0.8
    rel_ac.friendship = 0.8
    rel_ac.trust = 0.8
    rel_ac.affection = 0.8
    fam_count_before = len(bl.families)
    bl._form_partnership(a, c, rel_ac, 30, FastRNG(9), [], [], dirty)
    assert len(bl.families) == fam_count_before + 1, "New adult partnership must establish a distinct household branch"
    assert a.family_id != orig_fam and c.family_id == a.family_id
    assert c.mother_id == "soul-9991", "Ancestral genealogy links must remain untouched"

    # Verify load-time reconciliation cleans pre-existing dangling partner_id on living citizens
    d = next(x for x in eng._living_citizens if x.id not in (a.id, b.id, c.id))
    d.partner_id = b.id  # dangling pointer to already-deceased b
    repaired = bl.reconcile_dangling_partners([d], eng._citizen_by_id, dirty)
    assert repaired == 1 and d.partner_id is None


def test_v071_save_load_determinism(tmp_path: Path) -> None:
    """Continuous 360 ticks vs. 180 ticks + SQLite save/reload + 180 ticks produce identical v0.7.1 world state."""
    eng_a = SimulationEngine(WorldRepository(Database(tmp_path / "det_a.db")))
    eng_b = SimulationEngine(WorldRepository(Database(tmp_path / "det_b.db")))
    wa = eng_a.create_world("Stab Det A", "STAB-DET-01", "high_fantasy_isekai")
    wb = eng_b.create_world("Stab Det B", "STAB-DET-01", "high_fantasy_isekai")
    eng_a.awaken_population(wa.world.id, 40, "balanced", None, None, True)
    eng_b.awaken_population(wb.world.id, 40, "balanced", None, None, True)

    for _ in range(360):
        eng_a._advance_single_tick(in_chronicle=True)

    for _ in range(180):
        eng_b._advance_single_tick(in_chronicle=True)
    eng_b.save_world(wb.world.id)
    eng_b.load_world(wb.world.id)
    for _ in range(180):
        eng_b._advance_single_tick(in_chronicle=True)

    sa = eng_a.get_active_state()
    sb = eng_b.get_active_state()
    assert sa is not None and sb is not None
    assert sa.world.simulation_hash == sb.world.simulation_hash
    assert sa.population == sb.population
    assert sa.civic == sb.civic
    assert sa.economy == sb.economy
    assert sa.arcana == sb.arcana
