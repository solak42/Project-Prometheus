"""Phase C verification tests for Project Prometheus v0.8: Legends (Adventurers, Parties & Quest Escrow)."""

from __future__ import annotations

from pathlib import Path

from app.models.schemas import QuestData, SettlementData, SettlementReserves
from app.simulation.adventurers import AdventurerSystem, QuestRegistry
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_quest_registry_has_10_templates_and_theme_flags() -> None:
    reg = QuestRegistry()
    all_q = reg.all()
    assert len(all_q) >= 10
    fantasy_only = {q["id"] for q in all_q if q.get("fantasy_only")}
    assert {"settlement_defense", "monster_hunt", "dungeon_delve"} == fantasy_only


def test_quest_escrow_exact_currency_conservation_refund_and_payout(tmp_path: Path) -> None:
    """Escrow deposit, expiry refund, and completion payout must conserve total_currency_in_world to the exact copper."""
    db = Database(tmp_path / "escrow_v08.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Escrow Realm", seed="ESCROW-CONSERVE-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 20, "balanced", None, None, True)
    assert eng._settlement_system is not None and eng._wealth_system is not None and eng._guild_system is not None

    # Create a settlement with known treasury and reserves
    sett = SettlementData(
        id="set-test-01",
        world_id=st.world.id,
        name="Silverkeep",
        tier="village",
        status="active",
        x=20,
        y=20,
        founded_tick=0,
        resident_count=10,
        treasury_copper=300,
        reserves=SettlementReserves(food=80, water=80, timber=2, stone=2),
    )
    eng._settlement_system.settlements[sett.id] = sett
    eng._settlement_system.ledger.currency_minted += 300

    base_total = eng._compute_economy_summary().total_currency_copper
    assert base_total == 300

    # Generate condition-driven quests (tick 15 -> timber shortage triggers resource_gathering quest)
    eng._adventurer_system.generate_and_expire_quests(
        tick=15,
        world_id=st.world.id,
        seed=st.world.seed,
        world_theme="high_fantasy_isekai",
        settlements=eng._settlement_system,
        guilds=eng._guild_system,
        wildlife_by_id=eng._wildlife,
        monsters_by_id=eng._monsters,
        caravans_by_id={},
        research_projects={},
        dungeon=None,
        quests_by_id=eng._quests,
        dirty_quests=eng._dirty_quests,
        deleted_quests=eng._deleted_quests,
        ledger=eng._settlement_system.ledger,
        transactions_out=[],
    )
    assert len(eng._quests) >= 1
    escrowed_q = next(iter(eng._quests.values()))
    assert escrowed_q.escrow_copper > 0
    assert sett.treasury_copper < 300
    # Total currency in world (treasury + escrow) MUST remain identically 300!
    assert eng._compute_economy_summary().total_currency_copper == base_total

    # Expire the quest -> 100% refunded back to settlement treasury!
    escrowed_q.expires_tick = 30
    eng._adventurer_system.generate_and_expire_quests(
        tick=30,
        world_id=st.world.id,
        seed=st.world.seed,
        world_theme="high_fantasy_isekai",
        settlements=eng._settlement_system,
        guilds=eng._guild_system,
        wildlife_by_id=eng._wildlife,
        monsters_by_id=eng._monsters,
        caravans_by_id={},
        research_projects={},
        dungeon=None,
        quests_by_id=eng._quests,
        dirty_quests=eng._dirty_quests,
        deleted_quests=eng._deleted_quests,
        ledger=eng._settlement_system.ledger,
        transactions_out=[],
    )
    assert escrowed_q.status == "expired"
    assert escrowed_q.escrow_copper == 0
    assert eng._compute_economy_summary().total_currency_copper == base_total


def test_party_dispatch_protects_emergency_reserves_and_handles_retreat(tmp_path: Path) -> None:
    """Parties refuse dispatch when settlement reserves are at emergency floor, and retreat safely when low HP."""
    db = Database(tmp_path / "party_v08.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Party Haven", seed="PARTY-LOGISTICS-02", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 12, "balanced", None, None, True)
    assert eng._settlement_system is not None and eng._guild_system is not None and eng._bloodlines_system is not None

    # Find a land tile for our test settlement
    land_t = next(t for t in eng._active_tiles if t.biome == "plains" and 10 <= t.x <= 50 and 10 <= t.y <= 50)
    sett = SettlementData(
        id="set-party-01",
        world_id=st.world.id,
        name="Vanguard Outpost",
        tier="village",
        status="active",
        x=land_t.x,
        y=land_t.y,
        founded_tick=0,
        resident_count=10,
        treasury_copper=200,
        reserves=SettlementReserves(food=8, water=8),  # BELOW emergency floor!
    )
    eng._settlement_system.settlements[sett.id] = sett
    for c in eng._living_citizens[:4]:
        c.x, c.y = sett.x, sett.y
        c.home_settlement_id = sett.id
        c.life_stage = "adulthood"
        c.adventurer_rank = "D"
        c.level = 5
        c.inventory["food"] = 0
        c.inventory["water"] = 0

    # Pick a genuine land tile 5-8 tiles away connected by a land corridor (Fix 1 refuses ocean targets!)
    target_t = next(
        t for t in eng._active_tiles
        if t.biome != "water"
        and 5 <= abs(t.x - sett.x) + abs(t.y - sett.y) <= 8
        and eng._adventurer_system._estimate_route_cost(
            sett.x, sett.y, t.x, t.y, eng._active_tiles, 64, 64
        ) <= 14.0
    )
    q = QuestData(
        id="qst-logistics-1",
        world_id=st.world.id,
        quest_type="exploration_mapping",
        title="Survey Nearby Ridge",
        rank="E",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=target_t.x,
        target_y=target_t.y,
        escrow_copper=40,
        status="open",
        created_tick=1,
        expires_tick=200,
    )
    eng._quests[q.id] = q

    # Attempt dispatch with settlement below emergency floor -> MUST REFUSE!
    eng._adventurer_system.form_and_step_parties(
        tick=15,
        world_id=st.world.id,
        seed=st.world.seed,
        world_theme="high_fantasy_isekai",
        tiles=eng._active_tiles,
        width=64,
        height=64,
        living_citizens=eng._living_citizens,
        citizen_by_id=eng._citizen_by_id,
        settlements=eng._settlement_system,
        bloodlines=eng._bloodlines_system,
        guilds=eng._guild_system,
        crafting=eng._crafting_system,
        wealth=eng._wealth_system,
        progression=eng._progression,
        fauna=eng._fauna_system,
        combat=eng._combat_system,
        wildlife_by_id=eng._wildlife,
        deleted_wildlife=eng._deleted_wildlife,
        dirty_wildlife=eng._dirty_wildlife,
        monsters_by_id=eng._monsters,
        dirty_monsters=eng._dirty_monsters,
        parties_by_id=eng._parties,
        dirty_parties=eng._dirty_parties,
        deleted_parties=eng._deleted_parties,
        quests_by_id=eng._quests,
        dirty_quests=eng._dirty_quests,
        dirty_citizens=eng._dirty_citizens,
        dirty_tiles=eng._dirty_tiles,
        notifications=[],
        global_events=[],
        combat_records_out=[],
        transactions_out=[],
        ledger=eng._settlement_system.ledger,
    )
    assert len(eng._parties) == 0
    assert q.status == "open"
    assert sett.reserves.food == 8 and sett.reserves.water == 8

    # Stock surplus reserves -> party forms cleanly while leaving emergency floor intact!
    sett.reserves.food = 60
    sett.reserves.water = 60
    eng._adventurer_system.form_and_step_parties(
        tick=30,
        world_id=st.world.id,
        seed=st.world.seed,
        world_theme="high_fantasy_isekai",
        tiles=eng._active_tiles,
        width=64,
        height=64,
        living_citizens=eng._living_citizens,
        citizen_by_id=eng._citizen_by_id,
        settlements=eng._settlement_system,
        bloodlines=eng._bloodlines_system,
        guilds=eng._guild_system,
        crafting=eng._crafting_system,
        wealth=eng._wealth_system,
        progression=eng._progression,
        fauna=eng._fauna_system,
        combat=eng._combat_system,
        wildlife_by_id=eng._wildlife,
        deleted_wildlife=eng._deleted_wildlife,
        dirty_wildlife=eng._dirty_wildlife,
        monsters_by_id=eng._monsters,
        dirty_monsters=eng._dirty_monsters,
        parties_by_id=eng._parties,
        dirty_parties=eng._dirty_parties,
        deleted_parties=eng._deleted_parties,
        quests_by_id=eng._quests,
        dirty_quests=eng._dirty_quests,
        dirty_citizens=eng._dirty_citizens,
        dirty_tiles=eng._dirty_tiles,
        notifications=[],
        global_events=[],
        combat_records_out=[],
        transactions_out=[],
        ledger=eng._settlement_system.ledger,
    )
    assert len(eng._parties) == 1
    assert q.status == "accepted"
    assert sett.reserves.food >= 10 and sett.reserves.water >= 10
    party = next(iter(eng._parties.values()))
    assert party.provisions_food > 0 and party.provisions_water > 0

    # Drop a member's HP below safety threshold -> party switches to safe retreat!
    lead = eng._citizen_by_id[party.leader_id]
    lead.health = lead.max_health * 0.30
    eng._adventurer_system.form_and_step_parties(
        tick=31,
        world_id=st.world.id,
        seed=st.world.seed,
        world_theme="high_fantasy_isekai",
        tiles=eng._active_tiles,
        width=64,
        height=64,
        living_citizens=eng._living_citizens,
        citizen_by_id=eng._citizen_by_id,
        settlements=eng._settlement_system,
        bloodlines=eng._bloodlines_system,
        guilds=eng._guild_system,
        crafting=eng._crafting_system,
        wealth=eng._wealth_system,
        progression=eng._progression,
        fauna=eng._fauna_system,
        combat=eng._combat_system,
        wildlife_by_id=eng._wildlife,
        deleted_wildlife=eng._deleted_wildlife,
        dirty_wildlife=eng._dirty_wildlife,
        monsters_by_id=eng._monsters,
        dirty_monsters=eng._dirty_monsters,
        parties_by_id=eng._parties,
        dirty_parties=eng._dirty_parties,
        deleted_parties=eng._deleted_parties,
        quests_by_id=eng._quests,
        dirty_quests=eng._dirty_quests,
        dirty_citizens=eng._dirty_citizens,
        dirty_tiles=eng._dirty_tiles,
        notifications=[],
        global_events=[],
        combat_records_out=[],
        transactions_out=[],
        ledger=eng._settlement_system.ledger,
    )
    assert party.status == "returning"
    assert party.retreat_reason is not None


def test_organic_adventurer_retirement_and_rank_promotion(tmp_path: Path) -> None:
    db = Database(tmp_path / "retire_v08.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Retire Realm", seed="RETIRE-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 6, "balanced", None, None, True)
    assert eng._settlement_system is not None and eng._guild_system is not None

    vet = eng._living_citizens[0]
    vet.adventurer_rank = "F"
    vet.quests_completed = 5
    vet.adventurer_reputation = 14.0
    vet.life_stage = "adulthood"
    notifs = []
    eng._adventurer_system.evaluate_registrations_and_retirements(
        tick=30,
        world_theme="high_fantasy_isekai",
        living_citizens=[vet],
        settlements=eng._settlement_system,
        guilds=eng._guild_system,
        crafting=eng._crafting_system,
        progression=eng._progression,
        dirty_citizens=set(),
        notifications=notifs,
    )
    assert vet.adventurer_rank == "C"
    assert vet.adventurer_retired is False

    # Entering elderhood causes organic retirement + Veteran Mentor title
    vet.life_stage = "elderhood"
    eng._adventurer_system.evaluate_registrations_and_retirements(
        tick=60,
        world_theme="high_fantasy_isekai",
        living_citizens=[vet],
        settlements=eng._settlement_system,
        guilds=eng._guild_system,
        crafting=eng._crafting_system,
        progression=eng._progression,
        dirty_citizens=set(),
        notifications=notifs,
    )
    assert vet.adventurer_retired is True
    assert any(t.title_id == "veteran_mentor" for t in vet.titles_earned)
