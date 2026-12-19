"""Version 0.6 physical trade caravans, trade routes & agreements, guild treasuries, atomic inheritance & unclaimed estates tests."""

from __future__ import annotations

from app.models.schemas import BuildingData, GuildData, GuildMemberView, SettlementData, SkillEntry
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.crafting import CraftingSystem, RecipeRegistry
from app.simulation.economy import EconomySystem
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildRegistry, GuildSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.trade import TradeSystem
from app.simulation.wealth import WealthSystem
from app.simulation.world_gen import generate_world


def _build_full_stack(seed: str = "TRADE-INH-01"):
    gen = generate_world(seed=seed)
    species = get_default_species_registry()
    prog = ProgressionSystem()
    blood = BloodlinesSystem(seed, species, prog)
    ss = SettlementSystem(seed, 64, 64, species, prog, blood, BuildingRegistry())
    gov = GovernanceSystem(seed, 64, 64, ss, blood, prog)
    guilds = GuildSystem(seed, ss, blood, prog, GuildRegistry())
    craft = CraftingSystem(seed, ss, prog, RecipeRegistry())
    wealth = WealthSystem(ss, blood, guilds, craft)
    econ = EconomySystem(seed, 64, ss, gov, guilds, craft, wealth, prog)
    trade = TradeSystem(seed, 64, 64, species, ss, econ, wealth, craft, prog)
    cs = CitizenSystem(seed, 64, 64, species, prog, blood, ss, gov, guilds, craft, wealth, econ, trade)
    return gen, ss, gov, guilds, craft, wealth, econ, trade, cs, blood


def test_physical_caravan_movement_trade_agreements_and_currency_spread() -> None:
    """Goods never teleport: caravan physically walks tile-by-tile, delivers cargo, spreads currency acceptance & forms trade agreement."""
    gen, ss, gov, guilds, craft, wealth, econ, trade, cs, blood = _build_full_stack("CARAVAN-01")
    # Pick two nearby land tiles so route is guaranteed walkable
    land = [t for t in gen.tiles if t.biome in ("plains", "forest") and 12 <= t.x <= 48 and 12 <= t.y <= 48]
    t_a = land[0]
    t_b = next(t for t in land if 6 <= abs(t.x - t_a.x) + abs(t.y - t_a.y) <= 10)

    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 6, "balanced")
    sett_a = SettlementData(
        id="s-a",
        world_id="w1",
        name="Goldport",
        x=t_a.x,
        y=t_a.y,
        founded_tick=0,
        tier="village",
        resident_count=3,
        currency_issuing=True,
        currency_accepted=True,
        currency_name="Goldport Crowns",
    )
    sett_a.reserves.timber = 40
    sett_a.reserves.food = 40
    sett_a.reserves.water = 30
    sett_a.reserves.preserved_food = 10
    sett_a.market_prices = {"timber": 5, "food": 8, "stone": 12}

    # Sett B does NOT have a Smeltery and has NOT yet adopted currency!
    sett_b = SettlementData(
        id="s-b",
        world_id="w1",
        name="Highrock",
        x=t_b.x,
        y=t_b.y,
        founded_tick=0,
        tier="hamlet",
        resident_count=3,
        currency_issuing=False,
        currency_accepted=False,
    )
    sett_b.reserves.timber = 0
    sett_b.reserves.stone = 25
    sett_b.reserves.food = 40
    sett_b.reserves.water = 30
    sett_b.market_prices = {"timber": 20, "food": 8, "stone": 6}

    ss.settlements[sett_a.id] = sett_a
    ss.settlements[sett_b.id] = sett_b
    ss.buildings["b-mkta"] = BuildingData(
        id="b-mkta", settlement_id=sett_a.id, building_type="marketplace", name="Market Square", x=t_a.x, y=t_a.y, status="complete"
    )
    for idx, c in enumerate(souls):
        c.home_settlement_id = sett_a.id if idx < 3 else sett_b.id
        c.x, c.y = (t_a.x, t_a.y) if idx < 3 else (t_b.x, t_b.y)
        c.needs.hunger = 0.95
        c.needs.thirst = 0.95
        c.health = c.max_health
    ss.rebuild_indexes(souls)
    wealth.mint_to_settlement(sett_a, 500, ledger=ss.ledger)
    wealth.mint_to_settlement(sett_b, 300, ledger=ss.ledger)
    initial_total_copper = wealth.total_currency_in_world(souls)

    # Dispatch caravan from Goldport to Highrock
    timber_a_before = sett_a.reserves.timber
    dispatched = trade.dispatch_caravans("w1", gen.tiles, 30, set())
    assert dispatched >= 1
    cv = next(c for c in trade.caravans.values() if c.origin_settlement_id == sett_a.id)
    assert cv.status == "outbound"
    assert cv.x == t_a.x and cv.y == t_a.y
    assert sett_a.reserves.timber < timber_a_before  # Cargo physically deducted at departure!
    assert sett_b.reserves.timber == 0  # Zero teleportation!

    merchant = next(c for c in souls if c.id == cv.merchant_id)
    notifs, events = [], []
    rng = FastRNG(9991)
    # Step caravan physically tick-by-tick until completed
    for tick in range(31, 120):
        prev_x, prev_y = merchant.x, merchant.y
        trade.step_caravan_for_merchant("w1", merchant, gen.tiles, tick, rng, set(), notifs, events)
        # Strictly physical movement: at most 1 Manhattan tile per tick!
        assert abs(merchant.x - prev_x) + abs(merchant.y - prev_y) <= 1
        if cv.status == "completed":
            break

    assert cv.status == "completed"
    assert sett_b.reserves.timber > 0  # Cargo physically delivered!
    # Highrock adopted Goldport Crowns through physical trade WITHOUT needing a Smeltery!
    assert sett_b.currency_accepted is True
    assert sett_b.currency_issuing is False
    assert sett_b.currency_name == "Goldport Crowns"

    # Persistent route created & total copper strictly conserved
    assert len(trade.routes) == 1
    route = list(trade.routes.values())[0]
    assert route.trips_completed == 1
    assert route.agreement_active is False
    assert wealth.total_currency_in_world(souls, caravans_copper=trade.total_caravan_copper()) == initial_total_copper

    # Complete 2 more trips to trigger formal trade agreement (>= 3 trips)
    for trip_tick in (150, 210):
        sett_a.reserves.timber = 40
        sett_b.reserves.timber = 0
        sett_a.market_prices["timber"] = 5
        sett_b.market_prices["timber"] = 20
        merchant.needs.hunger = 0.95
        merchant.needs.thirst = 0.95
        merchant.x, merchant.y = t_a.x, t_a.y
        trade.dispatch_caravans("w1", gen.tiles, trip_tick, set())
        active_cv = trade.caravans[trade.active_caravan_by_merchant[merchant.id]]
        for t_step in range(trip_tick + 1, trip_tick + 90):
            trade.step_caravan_for_merchant("w1", merchant, gen.tiles, t_step, rng, set(), notifs, events)
            if active_cv.status == "completed":
                break
    assert route.trips_completed >= 3
    assert route.agreement_active is True


def test_atomic_idempotent_inheritance_unclaimed_estates_and_guild_treasury() -> None:
    """
    Inheritance strictly conserves 100% of copper & items across partner/children, settlement escheat,
    and persistent UnclaimedEstateData for unaffiliated nomads. Strictly idempotent!
    """
    gen, ss, gov, guilds, craft, wealth, econ, trade, cs, blood = _build_full_stack("INHERIT-01")
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 6, "balanced")
    citizen_by_id = {c.id: c for c in souls}

    sett = SettlementData(id="s-inh", world_id="w1", name="Everkeep", x=20, y=20, founded_tick=0, resident_count=4)
    sett.reserves.metal_ingot = 10
    sett.reserves.planks = 10
    ss.settlements[sett.id] = sett
    ss.buildings["b-ws"] = BuildingData(
        id="b-ws",
        settlement_id=sett.id,
        building_type="basic_workshop",
        name="Basic Workshop",
        x=20,
        y=20,
        status="complete",
        owner_citizen_id=souls[0].id,
    )
    ss.buildings["b-sm"] = BuildingData(
        id="b-sm", settlement_id=sett.id, building_type="smithy", name="Blacksmith Forge", x=20, y=20, status="complete"
    )
    for c in souls[:4]:
        c.home_settlement_id = sett.id
        c.x, c.y = 20, 20
    ss.rebuild_indexes(souls)

    # Guild treasury conservation check
    g = GuildData(
        id="gld-1",
        world_id="w1",
        name="Ironwright Guild",
        guild_type="artisan_guild",
        guild_type_name="Artisan Guild",
        purpose="Crafts",
        home_settlement_id=sett.id,
        leader_id=souls[0].id,
        founded_tick=1,
        member_count=2,
        members=[
            GuildMemberView(citizen_id=souls[0].id, name=souls[0].name, species_id=souls[0].species_id, level=1, role="leader", life_status="alive", joined_tick=1),
            GuildMemberView(citizen_id=souls[1].id, name=souls[1].name, species_id=souls[1].species_id, level=1, role="member", life_status="alive", joined_tick=1),
        ],
    )
    guilds.guilds[g.id] = g
    souls[0].guild_id = g.id
    souls[1].guild_id = g.id

    wealth.mint_to_settlement(sett, 1000, ledger=ss.ledger)
    wealth.transfer_settlement_to_citizen(sett, souls[0], 101, 10, "wage", "Earnings", set())
    wealth.transfer_settlement_to_citizen(sett, souls[3], 80, 10, "wage", "Earnings", set())
    wealth.transfer_settlement_to_citizen(sett, souls[4], 75, 10, "wage", "Earnings", set())
    econ.step_guild_economics(citizen_by_id, 30, set(), [])
    assert g.treasury_copper > 0
    assert wealth.total_currency_in_world(souls) == 1000

    # Craft an item for souls[0] and an item for nomad souls[4]
    rng = FastRNG(4242)
    souls[0].skills.append(
        SkillEntry(skill_id="smithing", name="Smithing", xp=260.0, rank="D", historical_highest_rank="D")
    )
    sett.reserves.timber = 12
    sett.reserves.stone = 12
    ok, heirloom, _ = craft.execute_craft(
        "w1", souls[0], sett, craft.registry.recipes["forge_iron_axe"], 35, rng, [], [], ledger=ss.ledger
    )
    assert ok and heirloom is not None
    ok2, nomad_tool, _ = craft.execute_craft(
        "w1", souls[4], sett, craft.registry.recipes["craft_stone_axe"], 36, rng, [], [], ledger=ss.ledger
    )
    assert ok2 and nomad_tool is not None

    # Case A: Family inheritance (partner souls[1] + child souls[2])
    souls[0].partner_id = souls[1].id
    souls[1].partner_id = souls[0].id
    souls[2].mother_id = souls[0].id
    souls[2].father_id = souls[1].id
    souls[0].life_status = "deceased"
    s0_bal_before = souls[0].copper_balance
    s1_bal_before = souls[1].copper_balance
    s2_bal_before = souls[2].copper_balance
    wealth.settle_inheritance("w1", souls[0], citizen_by_id, 40, [], [], set())
    assert souls[0].copper_balance == 0
    assert souls[0].inheritance_settled is True
    assert (souls[1].copper_balance - s1_bal_before) + (souls[2].copper_balance - s2_bal_before) == s0_bal_before
    assert heirloom.owner_id == souls[1].id
    assert heirloom.is_heirloom is True
    assert ss.buildings["b-ws"].owner_citizen_id == souls[1].id
    # Idempotency: second call does nothing!
    second = wealth.settle_inheritance("w1", souls[0], citizen_by_id, 41, [], [], set())
    assert second is None

    # Case B: Settled resident with no family -> escheat to home settlement
    sett_before = sett.treasury_copper
    souls[3].life_status = "deceased"
    wealth.settle_inheritance("w1", souls[3], citizen_by_id, 45, [], [], set())
    assert souls[3].copper_balance == 0
    assert sett.treasury_copper == sett_before + 80

    # Case C: Unaffiliated nomad with no family, no settlement, no guild -> persistent UnclaimedEstateData!
    souls[4].home_settlement_id = None
    souls[4].guild_id = None
    souls[4].life_status = "deceased"
    wealth.settle_inheritance("w1", souls[4], citizen_by_id, 50, [], [], set())
    assert souls[4].copper_balance == 0
    assert len(wealth.unclaimed_estates) == 1
    est = list(wealth.unclaimed_estates.values())[0]
    assert est.copper_balance == 75
    assert nomad_tool.id in est.item_ids
    assert nomad_tool.owner_type == "unclaimed"
    assert nomad_tool.owner_id == est.id

    # Exact world copper conservation across ALL 3 inheritance cases & guild dues!
    assert wealth.total_currency_in_world(souls) == 1000
