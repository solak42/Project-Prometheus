"""Phase B Verification Gate: Logged Observer Interventions & KI-029 Expedition Recovery Quests (v0.9)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.models.schemas import (
    AdventurerPartyData,
    ExecuteInterventionRequest,
    QuestData,
    SettlementData,
    UnclaimedEstateData,
)
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_observe_only_blocks_interventions_until_explicitly_unlocked(tmp_path: Path) -> None:
    """Observe Only must remain the strict default and reject interventions with PermissionError."""
    db = Database(tmp_path / "obs_only.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Strict Watch", seed="OBS-GATE-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 20, "balanced", None, None, True)

    assert st.world.observer_mode == "observe_only"
    req = ExecuteInterventionRequest(
        intervention_type="summon_otherworlder",
        confirmed=True,
    )
    with pytest.raises(PermissionError, match="Observe Only"):
        eng.execute_intervention(st.world.id, req)

    # Unlocking requires explicit confirmation
    with pytest.raises(ValueError, match="confirmation"):
        eng.set_observer_mode(st.world.id, "intervention_enabled", confirmed=False)

    updated = eng.set_observer_mode(st.world.id, "intervention_enabled", confirmed=True)
    assert updated.observer_mode == "intervention_enabled"

    # Unconfirmed intervention still rejected
    with pytest.raises(ValueError, match="confirmation"):
        eng.execute_intervention(
            st.world.id,
            ExecuteInterventionRequest(intervention_type="summon_otherworlder", confirmed=False),
        )


def test_all_five_interventions_audited_bounded_and_persisted(tmp_path: Path) -> None:
    """Verify all 5 interventions respect bounds, theme separation, ResourceLedger audit & SQLite persistence."""
    db_path = tmp_path / "intv_all.db"
    db = Database(db_path)
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Veil Lab", seed="INTV-ALL-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 30, "balanced", None, None, True)
    eng.set_observer_mode(st.world.id, "intervention_enabled", confirmed=True)
    assert eng._settlement_system is not None
    ledger = eng._settlement_system.ledger

    land_t = next(t for t in eng._active_tiles if t.biome != "water" and 10 <= t.x <= 50 and 10 <= t.y <= 50)
    sett = SettlementData(
        id="sett-intv-01",
        world_id=st.world.id,
        name="Veil Bastion",
        x=land_t.x,
        y=land_t.y,
        founded_tick=0,
        resident_count=5,
    )
    sett.reserves.food = 10
    eng._settlement_system.settlements[sett.id] = sett
    eng._settlement_system.dirty_settlements.add(sett.id)

    # 1. Authorized Summoning
    r1 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="summon_otherworlder",
            x=land_t.x,
            y=land_t.y,
            background_id="theoretical_physicist",
            confirmed=True,
        ),
    )
    assert r1.target_id is not None
    summoned = eng._citizen_by_id[r1.target_id]
    assert summoned.origin_kind == "summoned"
    assert summoned.observer_influenced is True
    assert summoned.level == 1

    # 2. Temporary Blessing (bounded duration, no immortality)
    r2 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="grant_blessing",
            target_citizen_id=eng._living_citizens[0].id,
            duration_ticks=30,
            confirmed=True,
        ),
    )
    blessed = eng._living_citizens[0]
    assert blessed.observer_influenced is True
    assert any(b.effect_type == "observer_blessing" and b.expires_tick == 30 for b in blessed.active_buffs)

    # 3. Sanctuary Ward
    r3 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="sanctuary_ward",
            target_settlement_id=sett.id,
            duration_ticks=50,
            confirmed=True,
        ),
    )
    assert len(eng._sanctuary_wards) == 1

    # 4. Mana Disturbance (audited in ledger, strictly clamped to [0, max_mana_reserve])
    # First lower one tile slightly so positive injection is measurable
    land_t.mana_reserve = max(0.0, float(land_t.mana_reserve or 20.0) - 15.0)
    r4 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="mana_disturbance",
            x=land_t.x,
            y=land_t.y,
            mana_delta=10.0,
            confirmed=True,
        ),
    )
    assert ledger.observer_mana_injected > 0.0
    assert r4.ledger_delta["observer_mana_injected"] > 0.0

    # 5. Audited Resource Grant (capacity-clamped & tracked in ledger.observer_resources_granted)
    food_before = sett.reserves.food
    r5 = eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="resource_grant",
            target_settlement_id=sett.id,
            resource_type="food",
            amount=25,
            confirmed=True,
        ),
    )
    assert sett.reserves.food == food_before + 25
    assert ledger.observer_resources_granted == 25
    assert r5.ledger_delta["observer_resources_granted"] == 25

    # Reload into fresh engine -> interventions & sanctuary wards persist cleanly!
    eng.save_world(st.world.id)
    eng2 = SimulationEngine(WorldRepository(Database(db_path)))
    loaded = eng2.load_world(st.world.id)
    assert loaded is not None
    assert loaded.world.intervention_count == 5
    assert len(eng2.get_interventions()) == 5
    assert len(eng2._sanctuary_wards) == 1
    assert any(ev.source_kind == "intervention" for ev in loaded.events)

    # Natural Civilization rejects supernatural interventions strictly!
    nat = eng2.create_world("Natural Realm", seed="INTV-NAT-01", world_theme="natural_civilization")
    eng2.set_observer_mode(nat.world.id, "intervention_enabled", confirmed=True)
    for forbidden in ("summon_otherworlder", "sanctuary_ward", "mana_disturbance"):
        with pytest.raises(ValueError, match="Natural Civilization"):
            eng2.execute_intervention(
                nat.world.id,
                ExecuteInterventionRequest(intervention_type=forbidden, x=20, y=20, confirmed=True),
            )


def test_ki029_expedition_recovery_quest_exact_conservation(tmp_path: Path) -> None:
    """KI-029: Physical party recovers unclaimed expedition estate with exact zero-duplication conservation."""
    db = Database(tmp_path / "ki029.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Recovery Test", seed="KI029-TEST-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 24, "balanced", None, None, True)
    assert eng._settlement_system is not None and eng._wealth_system is not None
    assert eng._trade_system is not None and eng._guild_system is not None
    assert eng._bloodlines_system is not None

    ledger = eng._settlement_system.ledger
    for t in eng._active_tiles:
        if t.biome == "water":
            t.biome = "plains"
    sett = SettlementData(
        id="sett-rec-01",
        world_id=st.world.id,
        name="Salvage Hold",
        x=20,
        y=20,
        founded_tick=0,
        resident_count=6,
        treasury_copper=300,
    )
    ledger.currency_minted += 300
    sett.reserves.food = 120
    sett.reserves.water = 120
    eng._settlement_system.settlements[sett.id] = sett

    # Seed an unclaimed fallen expedition estate 4 tiles away with 85c + 2 mana_core + 3 monster_hide
    est = UnclaimedEstateData(
        id="est-party-pty-fallen-01",
        world_id=st.world.id,
        deceased_citizen_id="soul-fallen-01",
        deceased_name="Fallen Dawn Watch",
        death_tick=5,
        copper_balance=85,
        item_ids=[],
        materials={"mana_core": 2, "monster_hide": 3},
        x=24,
        y=20,
        status="unclaimed",
    )
    eng._wealth_system.unclaimed_estates[est.id] = est
    ledger.currency_minted += 85

    # Generate quests at tick 15 -> MUST post an expedition_recovery quest for est!
    eng._adventurer_system.generate_and_expire_quests(
        tick=15,
        world_id=st.world.id,
        seed=st.world.seed,
        world_theme="high_fantasy_isekai",
        settlements=eng._settlement_system,
        guilds=eng._guild_system,
        wildlife_by_id=eng._wildlife,
        monsters_by_id=eng._monsters,
        caravans_by_id=eng._trade_system.caravans,
        research_projects=eng._research_projects,
        dungeon=eng._dungeon,
        quests_by_id=eng._quests,
        dirty_quests=set(),
        deleted_quests=set(),
        ledger=ledger,
        transactions_out=[],
        unclaimed_estates=eng._wealth_system.unclaimed_estates,
    )
    rec_q = next((q for q in eng._quests.values() if q.quest_type == "expedition_recovery"), None)
    assert rec_q is not None and rec_q.target_entity_id == est.id

    # Assign a party right at the estate site -> recovers 100% copper & materials atomically!
    m1, m2 = eng._living_citizens[0], eng._living_citizens[1]
    m1.x, m1.y = est.x, est.y
    m2.x, m2.y = est.x, est.y
    rec_q.status = "accepted"
    party = AdventurerPartyData(
        id="pty-salvage-01",
        world_id=st.world.id,
        name="Relic Wardens",
        leader_id=m1.id,
        leader_name=m1.name,
        member_ids=[m1.id, m2.id],
        member_names=[m1.name, m2.name],
        x=est.x,
        y=est.y,
        home_settlement_id=sett.id,
        target_x=est.x,
        target_y=est.y,
        active_quest_id=rec_q.id,
        status="traveling",
        provisions_food=6,
        provisions_water=6,
        formed_tick=15,
    )
    m1.party_id = party.id
    m2.party_id = party.id
    eng._parties[party.id] = party

    copper_before = eng._wealth_system.total_currency_in_world(
        eng._living_citizens + eng._deceased_citizens,
        caravans_copper=0,
        escrow_copper=sum(q.escrow_copper for q in eng._quests.values() if q.status in ("open", "accepted")),
        party_copper=sum(p.loot_copper for p in eng._parties.values() if p.status != "disbanded"),
    )
    assert copper_before == ledger.currency_minted - ledger.currency_retired

    eng._adventurer_system.form_and_step_parties(
        tick=16,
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
        deleted_wildlife=set(),
        dirty_wildlife=set(),
        monsters_by_id=eng._monsters,
        dirty_monsters=set(),
        parties_by_id=eng._parties,
        dirty_parties=set(),
        deleted_parties=set(),
        quests_by_id=eng._quests,
        dirty_quests=set(),
        dirty_citizens=set(),
        dirty_tiles=set(),
        notifications=[],
        global_events=[],
        combat_records_out=[],
        transactions_out=[],
        ledger=ledger,
    )
    assert est.status == "claimed" and est.copper_balance == 0 and est.materials == {}
    assert party.loot_copper == 85
    assert party.loot_materials == {"mana_core": 2, "monster_hide": 3}
    assert rec_q.status == "completed"
    assert ledger.expedition_estates_recovered == 1

    copper_after = eng._wealth_system.total_currency_in_world(
        eng._living_citizens + eng._deceased_citizens,
        caravans_copper=0,
        escrow_copper=sum(q.escrow_copper for q in eng._quests.values() if q.status in ("open", "accepted")),
        party_copper=sum(p.loot_copper for p in eng._parties.values() if p.status != "disbanded"),
    )
    assert copper_after == copper_before, "Exact integer currency conservation across KI-029 estate recovery!"
