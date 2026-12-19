"""Version 0.5 settlement formation, spacing, tier lifecycle, abandonment, and migration tests."""

from __future__ import annotations

from app.core.config import (
    SETTLEMENT_ABANDON_TICKS,
    SETTLEMENT_MIN_RICH_SPACING,
    SETTLEMENT_PREFERRED_SPACING,
    SETTLEMENT_SUSTAINED_TICKS,
)
from app.models.schemas import BuildingData, FarmPlotData, SettlementData
from app.simulation.bloodlines import BloodlinesSystem, FamilyState
from app.simulation.citizens import CitizenSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.spatial import SpatialIndex
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def _find_fertile_land_tile(tiles):
    """Locate a plains or forest tile with freshwater and food nearby."""
    by_pos = {(t.x, t.y): t for t in tiles}
    for t in tiles:
        if t.biome not in ("plains", "forest"):
            continue
        if t.x < 10 or t.x > 54 or t.y < 10 or t.y > 54:
            continue
        has_water = False
        has_food = False
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                nb = by_pos.get((t.x + dx, t.y + dy))
                if not nb:
                    continue
                if nb.freshwater_amount >= 10 and nb.water_kind != "saltwater":
                    has_water = True
                if nb.resource_type in ("grain", "forage", "fish") and nb.resource_amount >= 10:
                    has_food = True
        if has_water and has_food:
            return t
    return next(t for t in tiles if t.biome in ("plains", "forest"))


def test_organic_settlement_founding_requires_conditions_and_real_timber() -> None:
    """Settlements must NOT auto-spawn solely from population; they require family, sustained presence, and real timber."""
    gen = generate_world(seed="SETTLE-FOUND-01")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("SETTLE-FOUND-01", species, prog)
    cs = CitizenSystem("SETTLE-FOUND-01", 64, 64, species, prog, blood)
    ss = SettlementSystem("SETTLE-FOUND-01", 64, 64, species, prog, blood, BuildingRegistry())

    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 6, "custom", {"human": 6})
    center = _find_fertile_land_tile(gen.tiles)

    # Remove nearby tile timber around center so we strictly test the real-timber requirement
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            nt = gen.tiles[(center.y + dy) * 64 + (center.x + dx)]
            if nt.resource_type == "timber":
                nt.resource_amount = 0

    spatial = SpatialIndex(64, 64)
    citizen_by_id = {c.id: c for c in souls}
    for c in souls:
        c.x, c.y = center.x, center.y
        c.recent_positions = [[center.x, center.y], [center.x, center.y], [center.x, center.y]]
        c.nomadic_preference = 0.05
        c.inventory["timber"] = 0
    spatial.rebuild([(c.id, c.x, c.y) for c in souls])

    events, notifs, dirty = [], [], set()
    # 1. Six cooperative souls with NO family/partnership -> must NOT found
    created = ss.evaluate_founding(
        "w1", souls, citizen_by_id, spatial, gen.tiles, SETTLEMENT_SUSTAINED_TICKS, 1, notifs, events, dirty
    )
    assert len(created) == 0, "Must not auto-spawn settlement without a family/partnership"

    # 2. Add a partnership/family, still zero timber anywhere nearby -> must NOT found
    souls[0].partner_id = souls[1].id
    souls[1].partner_id = souls[0].id
    souls[0].family_id = "fam-1"
    souls[1].family_id = "fam-1"
    blood.families["fam-1"] = FamilyState(
        id="fam-1",
        surname="Oakhearth",
        species_id="human",
        founded_tick=5,
        founder_a_id=souls[0].id,
        founder_b_id=souls[1].id,
    )
    created_no_timber = ss.evaluate_founding(
        "w1", souls, citizen_by_id, spatial, gen.tiles, SETTLEMENT_SUSTAINED_TICKS, 1, notifs, events, dirty
    )
    assert len(created_no_timber) == 0, "Must not found settlement without real timber for temporary shelter"

    # 3. Supply real harvested timber (shelter costs 8 timber) -> MUST found and deduct exactly 8 timber
    souls[0].inventory["timber"] = 5
    souls[1].inventory["timber"] = 5
    created_ok = ss.evaluate_founding(
        "w1", souls, citizen_by_id, spatial, gen.tiles, SETTLEMENT_SUSTAINED_TICKS, 1, notifs, events, dirty
    )
    assert len(created_ok) == 1
    st = created_ok[0]
    assert st.tier == "encampment"
    assert st.status == "active"
    assert st.founded_tick == SETTLEMENT_SUSTAINED_TICKS
    assert len(st.founder_ids) >= 4
    # Exact timber deduction (10 - 8 = 2 remaining; zero duplication!)
    assert souls[0].inventory["timber"] + souls[1].inventory["timber"] == 2
    assert ss.ledger.spent_on_construction == 8
    # Actual temporary shelter construction site initiated
    shelters = [b for b in ss.buildings.values() if b.settlement_id == st.id and b.building_type == "temporary_shelter"]
    assert len(shelters) == 1
    assert shelters[0].status == "under_construction"
    # Founders settled and received settlement_founder title
    assert all(c.home_settlement_id == st.id for c in souls)
    assert any(t.title_id == "settlement_founder" for t in souls[0].titles_earned)
    assert any(n[0] == "SETTLEMENT_FOUNDED" for n in notifs)


def test_flexible_spacing_and_zero_overlap() -> None:
    """7-tile preferred spacing, >=4 tiles permitted in rich/dense corridors, zero overlap."""
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("SETTLE-SPACE-02", species, prog)
    ss = SettlementSystem("SETTLE-SPACE-02", 64, 64, species, prog, blood, BuildingRegistry())

    ss.settlements["s1"] = SettlementData(
        id="s1",
        world_id="w1",
        name="Rivermark",
        x=20,
        y=20,
        founded_tick=20,
        tier="encampment",
        status="active",
        resident_count=8,
    )

    # Distance 2 (overlap) is ALWAYS blocked even for dense rich groups
    assert ss._spacing_ok(22, 20, avg_fertility=0.90, cluster_size=12) is False
    # Distance 5 (between 4 and 7) is blocked for small/sparse groups
    assert ss._spacing_ok(25, 20, avg_fertility=0.45, cluster_size=4) is False
    # Distance 5 IS allowed when corridor is rich (fertility >= 0.56) and dense (>= 6 souls)
    assert ss._spacing_ok(20 + SETTLEMENT_MIN_RICH_SPACING + 1, 20, avg_fertility=0.72, cluster_size=8) is True
    # Distance >= 7 (preferred spacing) is always allowed
    assert ss._spacing_ok(20 + SETTLEMENT_PREFERRED_SPACING, 20, avg_fertility=0.35, cluster_size=4) is True


def test_five_tier_lifecycle_and_abandonment_to_ruins() -> None:
    """Tiers require BOTH population and completed infrastructure; empty settlements become historical ruins."""
    gen = generate_world(seed="SETTLE-TIER-03")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("SETTLE-TIER-03", species, prog)
    cs = CitizenSystem("SETTLE-TIER-03", 64, 64, species, prog, blood)
    ss = SettlementSystem("SETTLE-TIER-03", 64, 64, species, prog, blood, BuildingRegistry())

    st = SettlementData(
        id="s-tier",
        world_id="w1",
        name="Valenhold",
        x=20,
        y=20,
        founded_tick=20,
        founder_ids=["f1", "f2", "f3", "f4"],
        tier="encampment",
        status="active",
    )
    ss.settlements[st.id] = st

    # 150 living residents with ZERO completed buildings must remain an Encampment!
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 150, "balanced")
    for c in souls:
        c.home_settlement_id = st.id
        c.home_x, c.home_y = 20, 20
    ss.rebuild_indexes(souls)

    events, notifs = [], []
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 50, notifs, events)
    assert st.tier == "encampment", "Population alone must NEVER upgrade settlement tier"

    def _add_complete(btype: str, count: int) -> None:
        for i in range(count):
            bid = f"b-{btype}-{i}-{len(ss.buildings)}"
            b = BuildingData(
                id=bid,
                settlement_id=st.id,
                building_type=btype,
                name=btype.replace("_", " ").title(),
                x=20,
                y=20,
                status="complete",
                condition=1.0,
                work_required=10.0,
                work_progress=10.0,
                built_tick=40,
            )
            ss.buildings[bid] = b
            if btype == "farm_plot":
                fid = f"frm-{len(ss.farms) + 1}"
                ss.farms[fid] = FarmPlotData(id=fid, settlement_id=st.id, x=20, y=20)
        ss.rebuild_indexes(souls)

    # Hamlet: >= 12 pop + 2 homes + storehouse
    _add_complete("family_home", 2)
    _add_complete("storehouse", 1)
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 60, notifs, events)
    assert st.tier == "hamlet"

    # Village: >= 25 pop + 5 homes + granary + communal_hall + 2 farms + well
    _add_complete("family_home", 3)
    _add_complete("granary", 1)
    _add_complete("communal_hall", 1)
    _add_complete("farm_plot", 2)
    _add_complete("well", 1)
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 70, notifs, events)
    assert st.tier == "village"

    # Town: >= 60 pop + 12 homes + admin_hall + learning_hall + basic_workshop + guild_hall
    _add_complete("family_home", 7)
    _add_complete("administrative_hall", 1)
    _add_complete("learning_hall", 1)
    _add_complete("basic_workshop", 1)
    _add_complete("guild_hall", 1)
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 80, notifs, events)
    assert st.tier == "town"

    # City: >= 140 pop + 28 homes + 2 granaries + 2 storehouses + civic halls
    _add_complete("family_home", 16)
    _add_complete("granary", 1)
    _add_complete("storehouse", 1)
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 90, notifs, events)
    assert st.tier == "city"

    # Empty settlement becomes abandoned ruins after SETTLEMENT_ABANDON_TICKS
    for c in souls:
        c.home_settlement_id = None
    ss.rebuild_indexes(souls)
    ss.step_seasonal_maintenance_and_tiers(gen.tiles, 120, notifs, events)
    assert st.status == "abandoned"
    assert st.abandoned_tick == 120
    assert st.founder_ids == ["f1", "f2", "f3", "f4"], "Historical founders must remain preserved in ruins"
    assert any(n[0] == "SETTLEMENT_ABANDONED" for n in notifs)


def test_voluntary_joining_nomadic_autonomy_and_family_migration() -> None:
    """Nomads remain autonomous; families relocate together keeping dependent children connected."""
    gen = generate_world(seed="SETTLE-MIG-04")
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem("SETTLE-MIG-04", species, prog)
    cs = CitizenSystem("SETTLE-MIG-04", 64, 64, species, prog, blood)
    ss = SettlementSystem("SETTLE-MIG-04", 64, 64, species, prog, blood, BuildingRegistry())

    st_a = SettlementData(
        id="s-a",
        world_id="w1",
        name="Droughtvale",
        x=15,
        y=15,
        founded_tick=10,
        tier="hamlet",
        status="active",
        housing_capacity=2,
        resident_count=10,
        shortage_ticks=60,
        legitimacy=0.20,
    )
    st_b = SettlementData(
        id="s-b",
        world_id="w1",
        name="Greenhaven",
        x=25,
        y=15,
        founded_tick=10,
        tier="hamlet",
        status="active",
        housing_capacity=20,
        resident_count=2,
        shortage_ticks=0,
        legitimacy=0.85,
    )
    st_b.reserves.food = 40
    st_b.reserves.water = 40
    ss.settlements["s-a"] = st_a
    ss.settlements["s-b"] = st_b

    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 4, "custom", {"human": 4})
    nomad, parent_a, parent_b, child = souls
    citizen_by_id = {c.id: c for c in souls}

    # Nomad with high nomadic_preference stays autonomous even when standing on Greenhaven!
    nomad.x, nomad.y = 25, 15
    nomad.nomadic_preference = 0.95
    nomad.home_settlement_id = None

    # Family suffering severe hardship in Droughtvale
    parent_a.home_settlement_id = "s-a"
    parent_b.home_settlement_id = "s-a"
    child.home_settlement_id = "s-a"
    parent_a.partner_id = parent_b.id
    parent_b.partner_id = parent_a.id
    child.mother_id = parent_a.id
    child.father_id = parent_b.id
    child.life_stage = "childhood"
    parent_a.needs.hunger = 0.25
    parent_b.needs.hunger = 0.25
    parent_a.nomadic_preference = 0.30
    parent_b.nomadic_preference = 0.25
    ss.residents_by_settlement["s-a"] = [parent_a, parent_b, child]
    ss.residents_by_settlement["s-b"] = []

    dirty = set()
    cstats = {"migrations": 0}
    for t in range(105, 300, 15):
        ss.evaluate_residency_and_migration(souls, citizen_by_id, t, dirty, cstats)
        if cstats["migrations"] > 0:
            break

    assert nomad.home_settlement_id is None, "Nomadic citizen must retain personal autonomy"
    assert cstats["migrations"] >= 2
    assert parent_a.home_settlement_id == "s-b"
    assert parent_b.home_settlement_id == "s-b"
    assert child.home_settlement_id == "s-b", "Dependent child must relocate with parents"
