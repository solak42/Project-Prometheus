"""Version 0.6 economy, integer copper conservation, currency issuance vs. acceptance, barter, pricing & ration-shield tests."""

from __future__ import annotations

from app.core.config import PRICE_MAX_MULT, PRICE_MIN_MULT
from app.models.schemas import BuildingData, SettlementData
from app.simulation.agriculture import withdraw_resource
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.crafting import CraftingSystem, RecipeRegistry
from app.simulation.economy import EconomySystem
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildRegistry, GuildSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import get_default_species_registry
from app.simulation.wealth import WealthSystem, format_copper
from app.simulation.world_gen import generate_world


def _build_stack(seed: str = "ECON-TEST-01"):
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
    cs = CitizenSystem(seed, 64, 64, species, prog, blood, ss, gov, guilds, craft, wealth, econ, None)
    return gen, ss, gov, guilds, craft, wealth, econ, cs


def test_integer_currency_conservation_and_formatting() -> None:
    """100c = 1s, 100s = 1g; every transfer strictly conserves total copper across all containers."""
    assert format_copper(0) == "0c"
    assert format_copper(99) == "99c"
    assert format_copper(100) == "1s 0c"
    assert format_copper(10000) == "1g 0s 0c"
    assert format_copper(23456) == "2g 34s 56c"

    gen, ss, gov, guilds, craft, wealth, econ, cs = _build_stack("COIN-CONS-01")
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 4, "balanced")
    sett = SettlementData(id="s1", world_id="w1", name="Ironvale", x=20, y=20, founded_tick=0, resident_count=4)
    ss.settlements["s1"] = sett
    ss.rebuild_indexes(souls)

    # Mint 1,000c explicitly through ledger
    assert wealth.mint_to_settlement(sett, 1000, ledger=ss.ledger) is True
    dirty = set()
    assert wealth.transfer_settlement_to_citizen(sett, souls[0], 350, 10, "wage", "Stipend", dirty) is True
    assert wealth.transfer_citizen_to_citizen(souls[0], souls[1], 125, 11, "Payment", dirty) is True
    # Overdraft & negative amounts strictly rejected
    assert wealth.transfer_citizen_to_citizen(souls[1], souls[2], 999, 12, "Too much", dirty) is False
    assert wealth.transfer_citizen_to_citizen(souls[1], souls[2], -5, 12, "Negative", dirty) is False

    # Retire 100c explicitly
    assert wealth.retire_from_settlement(sett, 100, ledger=ss.ledger) is True

    total = wealth.total_currency_in_world(souls)
    assert total == ss.ledger.currency_minted - ss.ledger.currency_retired == 900
    assert sett.treasury_copper == 550
    assert souls[0].copper_balance == 225
    assert souls[1].copper_balance == 125


def test_authorized_issuance_vs_trade_currency_acceptance_and_barter() -> None:
    """
    Issuance requires Marketplace + Smeltery + legitimate Leader + real ore/minerals under seasonal cap.
    Non-minting settlements WITHOUT a Smeltery can still accept currency via trade, while barter remains valid.
    """
    gen, ss, gov, guilds, craft, wealth, econ, cs = _build_stack("MINT-ACCEPT-01")
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 14, "balanced")

    mint_town = SettlementData(
        id="s-mint",
        world_id="w1",
        name="Oakhaven",
        x=20,
        y=20,
        founded_tick=0,
        tier="village",
        resident_count=10,
        leader_id=souls[0].id,
        leader_name=souls[0].name,
        legitimacy=0.72,
    )
    mint_town.reserves.ore = 6
    mint_town.reserves.minerals = 6
    mint_town.reserves.timber = 15
    mint_town.reserves.food = 40

    trade_hamlet = SettlementData(
        id="s-trade",
        world_id="w1",
        name="Riverbend",
        x=26,
        y=20,
        founded_tick=0,
        tier="hamlet",
        resident_count=4,
        leader_id=souls[10].id,
        leader_name=souls[10].name,
        legitimacy=0.65,
    )
    trade_hamlet.reserves.timber = 18
    trade_hamlet.reserves.food = 30

    ss.settlements[mint_town.id] = mint_town
    ss.settlements[trade_hamlet.id] = trade_hamlet
    for idx, c in enumerate(souls):
        c.home_settlement_id = mint_town.id if idx < 10 else trade_hamlet.id
        c.x, c.y = (20, 20) if idx < 10 else (26, 20)
    ss.rebuild_indexes(souls)

    # Without Marketplace + Smeltery, Oakhaven CANNOT issue currency
    notifs, events = [], []
    econ.step_currency_and_minting("w1", 30, notifs, events, ledger=ss.ledger)
    assert mint_town.currency_issuing is False
    assert mint_town.treasury_copper == 0

    # Add Marketplace only (still missing Smeltery) -> STILL blocked
    ss.buildings["b-mkt"] = BuildingData(
        id="b-mkt", settlement_id=mint_town.id, building_type="marketplace", name="Market Square", x=20, y=20, status="complete"
    )
    ss.rebuild_indexes(souls)
    econ.step_currency_and_minting("w1", 60, notifs, events, ledger=ss.ledger)
    assert mint_town.currency_issuing is False
    assert mint_town.treasury_copper == 0

    # Add Smeltery -> Oakhaven lawfully authorizes currency and mints ore-backed coinage!
    ss.buildings["b-smelt"] = BuildingData(
        id="b-smelt", settlement_id=mint_town.id, building_type="smeltery", name="Smeltery", x=20, y=20, status="complete"
    )
    ss.rebuild_indexes(souls)
    ore_before = mint_town.reserves.ore
    econ.step_currency_and_minting("w1", 90, notifs, events, ledger=ss.ledger)
    assert mint_town.currency_issuing is True
    assert mint_town.currency_accepted is True
    assert mint_town.currency_name is not None
    assert mint_town.treasury_copper > 0
    assert mint_town.reserves.ore < ore_before  # Real mined ore consumed!
    assert wealth.total_currency_in_world(souls) == ss.ledger.currency_minted

    # Bilateral BARTER in non-monetary Riverbend works cleanly without any coins!
    barter_soul = souls[11]
    barter_soul.copper_balance = 0
    barter_soul.inventory["stone"] = 3
    barter_soul.inventory["food"] = 0
    barter_soul.needs.hunger = 0.45
    trade_hamlet.reserves.food = 35
    ok, msg = econ.perform_market_trade("w1", barter_soul, trade_hamlet, 95, set(), notifs, ledger=ss.ledger)
    assert ok is True
    assert "barter" in msg.lower() or "traded" in msg.lower()
    assert barter_soul.inventory["stone"] < 3
    assert barter_soul.inventory["food"] >= 1

    # Riverbend adopts currency via trade WITHOUT needing its own Smeltery!
    econ.adopt_currency_via_trade(trade_hamlet, mint_town.currency_name, 100, notifs, events)
    assert trade_hamlet.currency_accepted is True
    assert trade_hamlet.currency_issuing is False  # Still cannot mint!
    assert trade_hamlet.currency_name == mint_town.currency_name


def test_bounded_scarcity_pricing_and_emergency_ration_shield() -> None:
    """Prices clamp strictly inside [0.35x .. 3.20x] and emergency food/water reserves are never exported or gated by wealth."""
    gen, ss, gov, guilds, craft, wealth, econ, cs = _build_stack("PRICE-SHIELD-01")
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 8, "balanced")
    sett = SettlementData(
        id="s-price",
        world_id="w1",
        name="Clearwater",
        x=20,
        y=20,
        founded_tick=0,
        tier="hamlet",
        resident_count=8,
    )
    # Extreme food scarcity + massive timber surplus
    sett.reserves.food = 10  # Below emergency floor (8 * 2 = 16)
    sett.reserves.water = 10  # Below emergency floor (8 * 2 = 16)
    sett.reserves.timber = 400
    ss.settlements[sett.id] = sett
    for c in souls:
        c.home_settlement_id = sett.id
        c.x, c.y = 20, 20
    ss.rebuild_indexes(souls)

    # Step pricing 10 times to let EMA converge
    for i in range(1, 11):
        econ.step_prices(gen.tiles, 64, i * 15)

    food_base = craft.registry.commodities["food"].base_price
    timber_base = craft.registry.commodities["timber"].base_price
    food_p = econ.get_price(sett, "food")
    timber_p = econ.get_price(sett, "timber")

    assert food_p > food_base  # Scarcity drives price up
    assert timber_p < timber_base  # Surplus drives price down
    assert int(round(food_base * PRICE_MIN_MULT)) <= food_p <= int(round(food_base * PRICE_MAX_MULT))
    assert max(2, int(round(timber_base * PRICE_MIN_MULT))) <= timber_p <= int(round(timber_base * PRICE_MAX_MULT))

    # Emergency shield: exportable_stock MUST be 0 when below floor
    assert econ.exportable_stock(sett, "food") == 0
    assert econ.exportable_stock(sett, "water") == 0

    # Even a completely broke (0c) starving resident STILL receives free emergency communal rations!
    broke = souls[0]
    broke.copper_balance = 0
    broke.needs.hunger = 0.25
    got = withdraw_resource(broke, sett, "food", 2, ledger=ss.ledger)
    assert got == 2
    assert broke.copper_balance == 0
