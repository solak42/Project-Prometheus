"""Dedicated regression tests for v0.8 pre-release stabilization Fix 1 (Party Survival) & Fix 2 (Total Wipe Conservation)."""

from __future__ import annotations

from pathlib import Path

from app.core.config import CARAVAN_ABORT_HUNGER, CARAVAN_REST_FATIGUE
from app.models.schemas import AdventurerPartyData, ItemInstance, ItemProvenanceEntry, QuestData
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _make_world_with_settlement_and_adventurers(tmp_path: Path, name: str, seed: str):
    db_path = tmp_path / f"{name}.db"
    db = Database(db_path)
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world(name, seed=seed, world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 40, "balanced", None, None, True)
    # Advance briefly to let initial state settle, then ensure at least one active settlement
    for _ in range(15):
        eng._advance_single_tick(in_chronicle=True)
    assert eng._settlement_system is not None
    assert eng._wealth_system is not None
    assert eng._guild_system is not None
    assert eng._bloodlines_system is not None
    assert eng._crafting_system is not None

    # Create a guaranteed settlement on a clear plains/land tile near the middle of the map
    land_tile = next(
        t for t in eng._active_tiles if t.biome != "water" and 12 <= t.x <= 48 and 12 <= t.y <= 48
    )
    adults = [c for c in eng._living_citizens if c.life_stage == "adulthood"][:6]
    for a in adults:
        a.x, a.y = land_tile.x, land_tile.y
        a.adventurer_rank = "C"
        a.adventurer_retired = False
        a.health = a.max_health
        a.stamina = a.max_stamina
        a.needs.hunger = 0.90
        a.needs.thirst = 0.90
        a.needs.fatigue = 0.90
        a.injury_severity = 0.0
        a.pregnancy_ticks_remaining = 0
        a.party_id = None

    sett = next(iter(eng._settlement_system.settlements.values()), None)
    if sett is None:
        from app.models.schemas import SettlementData
        sett = SettlementData(
            id="sett-test-01",
            world_id=st.world.id,
            name="Test Haven",
            x=land_tile.x,
            y=land_tile.y,
            founded_tick=1,
            founder_ids=[adults[0].id],
            founder_names=[adults[0].name],
            resident_count=len(adults),
        )
        eng._settlement_system.settlements[sett.id] = sett
        eng._settlement_system.dirty_settlements.add(sett.id)
    else:
        for a in adults:
            a.x, a.y = sett.x, sett.y
            a.home_settlement_id = sett.id

    for a in adults:
        a.home_settlement_id = sett.id
    sett.reserves.food = 180
    sett.reserves.water = 180
    sett.treasury_copper = 500
    eng._settlement_system.ledger.currency_minted += 500
    return db_path, eng, st.world.id, sett, adults


def test_fix1_refuses_underprovisioned_and_overcapacity_expeditions(tmp_path: Path) -> None:
    """Fix 1: Genuine round-trip provisions exceeding carry capacity or surplus must refuse dispatch (no silent clamp)."""
    _, eng, wid, sett, adults = _make_world_with_settlement_and_adventurers(
        tmp_path, "fix1_refuse", "FIX1-REFUSE-01"
    )
    adv_sys = eng._adventurer_system
    ledger = eng._settlement_system.ledger

    # Clear all existing quests and parties
    # Refund any pre-existing open quests cleanly before isolating this test's escrow accounting
    for old_q in list(eng._quests.values()):
        if old_q.escrow_copper > 0:
            adv_sys._refund_quest_escrow(
                old_q, eng._settlement_system, eng._guild_system, ledger, [], 15, "test-reset"
            )
    eng._quests.clear()
    eng._parties.clear()

    # 1. Create an extremely distant quest (35 tiles away) whose round-trip food+water exceeds carrying capacity
    far_x = min(62, sett.x + 22) if sett.x <= 30 else max(1, sett.x - 22)
    far_y = min(62, sett.y + 18) if sett.y <= 30 else max(1, sett.y - 18)
    # Make a clear land corridor to isolate carrying-capacity refusal
    for t in eng._active_tiles:
        if t.biome == "water":
            t.biome = "plains"
    far_quest = QuestData(
        id="qst-too-far",
        world_id=wid,
        quest_type="monster_hunt",
        title="Distant Frontier Hunt",
        rank="D",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=far_x,
        target_y=far_y,
        escrow_copper=40,
        status="open",
        created_tick=15,
        expires_tick=200,
    )
    eng._quests[far_quest.id] = far_quest
    # Verify genuine requirement exceeds party carry capacity
    chosen = adults[:4]
    rc = adv_sys._estimate_route_cost(sett.x, sett.y, far_x, far_y, eng._active_tiles, 64, 64)
    req_f, req_w = adv_sys._estimate_party_provisions(
        sett.x, sett.y, far_x, far_y, len(chosen), rc, eng._active_tiles, 64, 64
    )
    max_c = adv_sys._party_carry_capacity(chosen, eng._crafting_system)
    assert (req_f + req_w) > max_c or rc > 48.0

    # Step at tick 30 (formation cadence % 15 == 0): must REFUSE dispatch!
    adv_sys.form_and_step_parties(
        tick=30,
        world_id=wid,
        seed="FIX1-REFUSE-01",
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
    assert far_quest.status == "open", "Over-capacity expedition must be refused rather than silently clamped!"
    assert len(eng._parties) == 0

    # 2. Moderate nearby quest (8 tiles away), but settlement food is at emergency floor -> must ALSO refuse!
    near_x = min(62, sett.x + 5)
    near_y = min(62, sett.y + 3)
    near_quest = QuestData(
        id="qst-near-ok",
        world_id=wid,
        quest_type="resource_gathering",
        title="Nearby Timber Survey",
        rank="F",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=near_x,
        target_y=near_y,
        escrow_copper=25,
        status="open",
        created_tick=30,
        expires_tick=200,
    )
    eng._quests.clear()
    eng._quests[near_quest.id] = near_quest
    for a in adults:
        a.inventory["food"] = 0
        a.inventory["preserved_food"] = 0
    sett.reserves.food = max(10, sett.resident_count)  # exactly at emergency floor -> 0 surplus!
    sett.reserves.preserved_food = 0
    adv_sys.form_and_step_parties(
        tick=45,
        world_id=wid,
        seed="FIX1-REFUSE-01",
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
    assert near_quest.status == "open", "Must protect settlement emergency food floor!"
    assert len(eng._parties) == 0

    # 3. Restore genuine surplus -> moderate quest now dispatches with FULL un-clamped round-trip provisions!
    sett.reserves.food = 180
    sett.reserves.water = 180
    adv_sys.form_and_step_parties(
        tick=60,
        world_id=wid,
        seed="FIX1-REFUSE-01",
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
    assert near_quest.status == "accepted"
    assert len(eng._parties) == 1
    p = next(iter(eng._parties.values()))
    rc2 = adv_sys._estimate_route_cost(sett.x, sett.y, near_x, near_y, eng._active_tiles, 64, 64)
    exp_f, exp_w = adv_sys._estimate_party_provisions(
        sett.x, sett.y, near_x, near_y, len(p.member_ids), rc2, eng._active_tiles, 64, 64
    )
    assert p.provisions_food >= exp_f - len(p.member_ids)  # exact transfer (maybe ate 1 if hungry)
    assert p.provisions_water >= exp_w - len(p.member_ids)


def test_fix1_enroute_foraging_personal_bag_and_emergency_disband_while_returning(tmp_path: Path) -> None:
    """Fix 1: Conserved en-route foraging, personal bag fallback, critical survival override & returning disband."""
    _, eng, wid, sett, adults = _make_world_with_settlement_and_adventurers(
        tmp_path, "fix1_survive", "FIX1-SURVIVE-01"
    )
    adv_sys = eng._adventurer_system
    ledger = eng._settlement_system.ledger
    # Refund any pre-existing open quests cleanly before isolating this test's escrow accounting
    for old_q in list(eng._quests.values()):
        if old_q.escrow_copper > 0:
            adv_sys._refund_quest_escrow(
                old_q, eng._settlement_system, eng._guild_system, ledger, [], 15, "test-reset"
            )
    eng._quests.clear()
    eng._parties.clear()

    m1, m2 = adults[0], adults[1]
    # Place party 10 tiles from home on a food-bearing tile
    px, py = max(2, sett.x - 6), max(2, sett.y - 4)
    for t in eng._active_tiles:
        if t.biome == "water":
            t.biome = "plains"
    food_tile = eng._active_tiles[py * 64 + px]
    food_tile.resource_type = "forage"
    food_tile.resource_amount = 10
    food_tile.freshwater_amount = 0

    m1.x, m1.y = px, py
    m2.x, m2.y = px, py
    m1.needs.hunger = 0.50
    m2.needs.hunger = 0.85
    m1.inventory["food"] = 0
    m2.inventory["food"] = 0

    quest = QuestData(
        id="qst-ret-test",
        world_id=wid,
        quest_type="monster_hunt",
        title="Returning Survival Test",
        rank="E",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=px,
        target_y=py,
        escrow_copper=60,
        status="accepted",
        created_tick=10,
        expires_tick=200,
    )
    sett.treasury_copper -= 60
    ledger.quest_escrow_deposited += 60
    eng._quests[quest.id] = quest

    party = AdventurerPartyData(
        id="pty-forage-test",
        world_id=wid,
        name="Audit Striders",
        leader_id=m1.id,
        leader_name=m1.name,
        member_ids=[m1.id, m2.id],
        member_names=[m1.name, m2.name],
        x=px,
        y=py,
        home_settlement_id=sett.id,
        target_x=sett.x,
        target_y=sett.y,
        active_quest_id=quest.id,
        status="returning",
        provisions_food=0,
        provisions_water=6,
        loot_copper=25,
        loot_materials={"monster_hide": 2},
        formed_tick=10,
    )
    ledger.currency_minted += 25  # account for test party loot copper
    m1.party_id = party.id
    m2.party_id = party.id
    eng._parties[party.id] = party

    # Step 1: Party must forage conserved food from local food-bearing tile neighborhood
    h_before = ledger.harvested_from_tiles
    nbhd_before = sum(
        eng._active_tiles[(py + dy) * 64 + (px + dx)].resource_amount
        for dx, dy in ((0, 0), (0, -1), (1, 0), (0, 1), (-1, 0))
        if eng._active_tiles[(py + dy) * 64 + (px + dx)].resource_type in ("grain", "forage", "fish")
    )
    adv_sys.form_and_step_parties(
        tick=21,
        world_id=wid,
        seed="FIX1-SURVIVE-01",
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
    nbhd_after = sum(
        eng._active_tiles[(py + dy) * 64 + (px + dx)].resource_amount
        for dx, dy in ((0, 0), (0, -1), (1, 0), (0, 1), (-1, 0))
        if eng._active_tiles[(py + dy) * 64 + (px + dx)].resource_type in ("grain", "forage", "fish")
    )
    foraged = nbhd_before - nbhd_after
    assert foraged > 0, "Returning party with 0 food must forage from food-bearing tile!"
    assert ledger.harvested_from_tiles - h_before == foraged
    assert m1.needs.hunger > 0.80, "Hungry member must eat the foraged food!"

    # Step 2: Now deplete surrounding food tiles + party pool, drop m1 below CARAVAN_ABORT_HUNGER AND low fatigue:
    # Critical survival MUST override fatigue rest AND immediately emergency-disband during `returning`!
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            nx, ny = party.x + dx, party.y + dy
            if 0 <= nx < 64 and 0 <= ny < 64:
                eng._active_tiles[ny * 64 + nx].resource_amount = 0
    party.provisions_food = 0
    m1.inventory["food"] = 0
    m1.inventory["preserved_food"] = 0
    m1.needs.hunger = CARAVAN_ABORT_HUNGER - 0.05
    m1.needs.fatigue = CARAVAN_REST_FATIGUE - 0.10  # also fatigued -> must NOT camp-stall!

    treasury_before = sett.treasury_copper
    m1_cop_before = m1.copper_balance
    m2_cop_before = m2.copper_balance

    adv_sys.form_and_step_parties(
        tick=22,
        world_id=wid,
        seed="FIX1-SURVIVE-01",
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
    assert party.id not in eng._parties, "Critically starving returning party MUST emergency-disband!"
    assert m1.party_id is None and m2.party_id is None, "Members must be released immediately for survival AI!"
    assert quest.status == "failed" and quest.escrow_copper == 0
    assert sett.treasury_copper == treasury_before + 60, "Quest escrow must refund 100% cleanly!"
    assert (m1.copper_balance - m1_cop_before) + (m2.copper_balance - m2_cop_before) == 25, "Loot copper conserved!"
    assert m1.inventory.get("monster_hide", 0) == 2, "Loot materials conserved without teleporting home!"
    assert m1.inventory.get("water", 0) + m2.inventory.get("water", 0) >= 6, "Remaining water conserved!"

    # Verify next tick immediately runs normal citizen survival AI on released member (no party lockout!)
    eng._active_tiles[m1.y * 64 + m1.x].resource_type = "forage"
    eng._active_tiles[m1.y * 64 + m1.x].resource_amount = 5
    eng._advance_single_tick(in_chronicle=True)
    assert m1.party_id is None
    assert m1.life_status == "alive"


def test_fix1_coastline_bfs_and_unreachable_island_escape(tmp_path: Path) -> None:
    """Fix 1: Stateless BFS routes cleanly around a water bay without oscillation & disbands if trapped."""
    _, eng, wid, sett, adults = _make_world_with_settlement_and_adventurers(
        tmp_path, "fix1_coast", "FIX1-COAST-01"
    )
    adv_sys = eng._adventurer_system
    for t in eng._active_tiles:
        t.biome = "plains"
    # Carve a U-shaped water bay at x=25, y=18..22 blocking direct east march from (23,20) to (28,20)
    for wy in range(18, 23):
        eng._active_tiles[wy * 64 + 25].biome = "water"
    for wx in range(23, 26):
        eng._active_tiles[18 * 64 + wx].biome = "water"
        eng._active_tiles[22 * 64 + wx].biome = "water"

    # Walk step-by-step from (23,20) to (28,20): must navigate OUT of the U-bay cleanly with zero loops!
    cx, cy = 23, 20
    visited = [(cx, cy)]
    for _ in range(30):
        if abs(28 - cx) + abs(20 - cy) <= 1:
            break
        nxt = adv_sys._next_land_step(eng._active_tiles, 64, 64, cx, cy, 28, 20)
        assert nxt is not None
        assert eng._active_tiles[nxt[1] * 64 + nxt[0]].biome != "water"
        assert nxt not in visited[-2:], f"Coastline oscillation detected at {nxt} in {visited[-4:]}"
        cx, cy = nxt
        visited.append((cx, cy))
    assert abs(28 - cx) + abs(20 - cy) <= 1, "BFS must successfully navigate around coastal U-bay!"

    # Now surround (40,40) completely with water -> unreachable island -> _next_land_step MUST return None!
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            if abs(dx) == 2 or abs(dy) == 2:
                eng._active_tiles[(40 + dy) * 64 + (40 + dx)].biome = "water"
    assert adv_sys._next_land_step(eng._active_tiles, 64, 64, 40, 40, 10, 10) is None


def test_fix2_total_party_wipe_exact_conservation_and_save_reload(tmp_path: Path) -> None:
    """
    Fix 2: Total party wipe must preserve 100% of loot_copper, loot_materials, unused provisions,
    personal equipment/inheritance (no double inheritance), quest escrow refund (no double refund),
    exact death coordinates, and survive full SQLite save/load + restart!
    """
    db_path, eng, wid, sett, adults = _make_world_with_settlement_and_adventurers(
        tmp_path, "fix2_wipe", "FIX2-WIPE-01"
    )
    adv_sys = eng._adventurer_system
    ledger = eng._settlement_system.ledger
    # Refund any pre-existing open quests cleanly before isolating this test's escrow accounting
    for old_q in list(eng._quests.values()):
        if old_q.escrow_copper > 0:
            adv_sys._refund_quest_escrow(
                old_q, eng._settlement_system, eng._guild_system, ledger, [], 15, "test-reset"
            )
    eng._quests.clear()
    eng._parties.clear()

    # Give 2 party members personal copper, a partner/heir for m1, and an actual crafted sword for m2
    m1, m2, heir = adults[0], adults[1], adults[2]
    m1.partner_id = heir.id
    heir.partner_id = m1.id
    m1.copper_balance += 120
    m2.copper_balance += 80
    ledger.currency_minted += 200

    # Create a real tracked ItemInstance for m2 so equipment provenance & inheritance are verified
    sword = ItemInstance(
        id="itm-audit-sword-01",
        world_id=wid,
        template_id="iron_sword",
        name="Iron Sword",
        category="weapon",
        equip_slot="weapon",
        icon="⚔",
        rarity="uncommon",
        quality=72,
        durability=100,
        max_durability=100,
        value_copper=45,
        creator_id=m2.id,
        creator_name=m2.name,
        created_tick=15,
        owner_type="citizen",
        owner_id=m2.id,
        x=m2.x,
        y=m2.y,
        provenance=[ItemProvenanceEntry(tick=15, event=f"Forged by {m2.name}.", actor_id=m2.id, actor_name=m2.name)],
    )
    eng._crafting_system.items[sword.id] = sword
    eng._crafting_system.dirty_items.add(sword.id)
    m2.equipped_items["weapon"] = sword.id

    # Create escrowed quest + party with shared loot_copper, loot_materials, and remaining provisions
    quest = QuestData(
        id="qst-wipe-01",
        world_id=wid,
        quest_type="monster_hunt",
        title="Doomed Guardian Hunt",
        rank="S",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=22,
        target_y=24,
        escrow_copper=90,
        status="accepted",
        created_tick=15,
        expires_tick=200,
    )
    sett.treasury_copper -= 90
    ledger.quest_escrow_deposited += 90
    eng._quests[quest.id] = quest

    party = AdventurerPartyData(
        id="pty-wipe-01",
        world_id=wid,
        name="Crimson Vanguard",
        leader_id=m1.id,
        leader_name=m1.name,
        member_ids=[m1.id, m2.id],
        member_names=[m1.name, m2.name],
        x=22,
        y=24,
        home_settlement_id=sett.id,
        target_x=22,
        target_y=24,
        active_quest_id=quest.id,
        status="traveling",
        provisions_food=5,
        provisions_water=4,
        provisions_salve=2,
        loot_copper=75,
        loot_materials={"mana_core": 2, "monster_hide": 3},
        formed_tick=15,
    )
    ledger.currency_minted += 75  # account for expedition loot copper
    m1.party_id = party.id
    m2.party_id = party.id
    eng._parties[party.id] = party

    # Snapshot exact world currency BEFORE wipe
    def _world_copper(e: SimulationEngine) -> int:
        assert e._wealth_system is not None and e._trade_system is not None
        return e._wealth_system.total_currency_in_world(
            e._living_citizens + e._deceased_citizens,
            caravans_copper=e._trade_system.total_caravan_copper(),
            escrow_copper=sum(q.escrow_copper for q in e._quests.values() if q.status in ("open", "accepted")),
            party_copper=sum(p.loot_copper for p in e._parties.values() if p.status != "disbanded"),
        )

    copper_before = _world_copper(eng)
    assert copper_before == ledger.currency_minted - ledger.currency_retired

    # Simulate BOTH members falling (m1 already settled via combat; m2 not yet settled -> tests idempotency!)
    m1.life_status = "deceased"
    m1.cause_of_death = "combat"
    m1.death_tick = 25
    eng._bloodlines_system.handle_partner_death(m1, eng._citizen_by_id, 25, set())
    eng._wealth_system.settle_inheritance(wid, m1, eng._citizen_by_id, 25, [], [], set())
    assert m1.inheritance_settled is True

    m2.life_status = "deceased"
    m2.cause_of_death = "combat"
    m2.death_tick = 25
    assert m2.inheritance_settled is False

    # Move deceased to archived list as engine does
    eng._living_citizens = [c for c in eng._living_citizens if c.life_status == "alive"]
    eng._deceased_citizens.extend([m1, m2])

    gevents = []
    notifs = []
    txs = []
    treasury_before = sett.treasury_copper
    heir_copper_after_m1 = heir.copper_balance

    adv_sys.form_and_step_parties(
        tick=26,
        world_id=wid,
        seed="FIX2-WIPE-01",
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
        notifications=notifs,
        global_events=gevents,
        combat_records_out=[],
        transactions_out=txs,
        ledger=ledger,
    )

    # Assertions immediately after total wipe:
    assert party.id not in eng._parties
    assert quest.status == "failed" and quest.escrow_copper == 0
    assert sett.treasury_copper == treasury_before + 90 + 80, (
        "Escrow (90c) refunded ONCE + heirless m2's unsettled personal estate (80c) transferred to home settlement!"
    )
    assert ledger.quest_escrow_deposited == ledger.quest_escrow_refunded + ledger.quest_escrow_paid
    assert heir.copper_balance == heir_copper_after_m1, "m1 must NOT be double-inherited!"
    assert m2.inheritance_settled is True, "Unsettled fallen member m2 must be settled cleanly!"
    assert sword.id in eng._crafting_system.items, "Fallen member's equipment preserved with provenance!"

    eid = f"est-party-{party.id}"
    assert eid in eng._wealth_system.unclaimed_estates
    est = eng._wealth_system.unclaimed_estates[eid]
    assert est.copper_balance == 75
    assert est.x == 22 and est.y == 24
    assert est.death_tick == 26
    assert est.materials == {
        "mana_core": 2,
        "monster_hide": 3,
        "food": 5,
        "water": 4,
        "herbal_salve": 2,
    }
    assert any(cat == "EXPEDITION" and "(22,24)" in msg for cat, msg in gevents)
    assert _world_copper(eng) == copper_before, "Exact integer currency conservation across total party wipe!"

    # Save to SQLite, simulate full server restart with fresh Database + Repository + SimulationEngine!
    for cat, msg in gevents:
        eng._pending_events.append((26, cat, msg))
    eng._dirty_citizens.update([m1.id, m2.id, heir.id])
    eng._dirty_quests.add(quest.id)
    eng._deleted_parties.add(party.id)
    eng.save_world(wid)

    db2 = Database(db_path)
    eng2 = SimulationEngine(WorldRepository(db2))
    loaded = eng2.load_world(wid)
    assert loaded is not None
    assert eng2._wealth_system is not None
    assert eid in eng2._wealth_system.unclaimed_estates
    est2 = eng2._wealth_system.unclaimed_estates[eid]
    assert est2.copper_balance == 75
    assert est2.x == 22 and est2.y == 24
    assert est2.materials == {
        "mana_core": 2,
        "monster_hide": 3,
        "food": 5,
        "water": 4,
        "herbal_salve": 2,
    }
    assert _world_copper(eng2) == copper_before, "Currency conservation must survive SQLite save/load + restart!"
    assert any(ev.category == "EXPEDITION" and "(22,24)" in ev.message for ev in loaded.events)


def test_fix2_quest_payout_expiry_and_partial_party_death_conservation(tmp_path: Path) -> None:
    """Verify successful quest payout, expired quest refund, and partial party death exact conservation."""
    _, eng, wid, sett, adults = _make_world_with_settlement_and_adventurers(
        tmp_path, "fix2_quests", "FIX2-QUESTS-01"
    )
    adv_sys = eng._adventurer_system
    ledger = eng._settlement_system.ledger
    # Refund any pre-existing open quests cleanly before isolating this test's escrow accounting
    for old_q in list(eng._quests.values()):
        if old_q.escrow_copper > 0:
            adv_sys._refund_quest_escrow(
                old_q, eng._settlement_system, eng._guild_system, ledger, [], 15, "test-reset"
            )
    eng._quests.clear()
    eng._parties.clear()

    # 1. Expired open quest refunds 100% of escrow
    exp_q = QuestData(
        id="qst-exp-01",
        world_id=wid,
        quest_type="resource_gathering",
        title="Expired Survey",
        rank="F",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=sett.x + 2,
        target_y=sett.y,
        escrow_copper=50,
        status="open",
        created_tick=1,
        expires_tick=15,
    )
    sett.treasury_copper -= 50
    ledger.quest_escrow_deposited += 50
    eng._quests[exp_q.id] = exp_q
    t_before = sett.treasury_copper
    adv_sys.generate_and_expire_quests(
        tick=15,
        world_id=wid,
        seed="FIX2-QUESTS-01",
        world_theme="high_fantasy_isekai",
        settlements=eng._settlement_system,
        guilds=eng._guild_system,
        wildlife_by_id=eng._wildlife,
        monsters_by_id=eng._monsters,
        caravans_by_id=eng._trade_system.caravans if eng._trade_system else {},
        research_projects=eng._research_projects,
        dungeon=eng._dungeon,
        quests_by_id=eng._quests,
        dirty_quests=set(),
        deleted_quests=set(),
        ledger=ledger,
        transactions_out=[],
    )
    assert exp_q.status == "expired" and exp_q.escrow_copper == 0
    assert sett.treasury_copper >= t_before + 50 - sum(
        q.escrow_copper for q in eng._quests.values() if q.status == "open"
    )

    # 2. Partial party death: 1 of 2 dies, survivor completes quest & gets paid 100% escrow + party loot!
    m1, m2 = adults[0], adults[1]
    # Refund any pre-existing open quests cleanly before isolating this test's escrow accounting
    for old_q in list(eng._quests.values()):
        if old_q.escrow_copper > 0:
            adv_sys._refund_quest_escrow(
                old_q, eng._settlement_system, eng._guild_system, ledger, [], 15, "test-reset"
            )
    eng._quests.clear()
    eng._parties.clear()
    # Account for reset
    ok_q = QuestData(
        id="qst-ok-01",
        world_id=wid,
        quest_type="resource_gathering",
        title="Timber Supply",
        rank="F",
        issuer_type="settlement",
        issuer_id=sett.id,
        issuer_name=sett.name,
        target_x=sett.x,
        target_y=sett.y,
        escrow_copper=40,
        status="accepted",
        created_tick=15,
        expires_tick=200,
    )
    sett.treasury_copper -= 40
    ledger.quest_escrow_deposited += 40
    eng._quests[ok_q.id] = ok_q

    p = AdventurerPartyData(
        id="pty-partial-01",
        world_id=wid,
        name="Silver Striders",
        leader_id=m1.id,
        leader_name=m1.name,
        member_ids=[m1.id, m2.id],
        member_names=[m1.name, m2.name],
        x=sett.x,
        y=sett.y,
        home_settlement_id=sett.id,
        target_x=sett.x,
        target_y=sett.y,
        active_quest_id=ok_q.id,
        status="traveling",
        provisions_food=4,
        provisions_water=4,
        loot_copper=15,
        loot_materials={"timber": 3},
        formed_tick=15,
    )
    ledger.currency_minted += 15
    m1.party_id = p.id
    m2.party_id = p.id
    eng._parties[p.id] = p

    # Kill m1 before arrival -> m2 is sole survivor
    m1.life_status = "deceased"
    m1.cause_of_death = "combat"
    eng._wealth_system.settle_inheritance(wid, m1, eng._citizen_by_id, 20, [], [], set())
    eng._living_citizens = [c for c in eng._living_citizens if c.life_status == "alive"]
    eng._deceased_citizens.append(m1)

    m2_cop_before = m2.copper_balance
    # Tick 21: m2 arrives at target -> completes quest -> receives 40c escrow -> flips to returning
    adv_sys.form_and_step_parties(
        tick=21,
        world_id=wid,
        seed="FIX2-QUESTS-01",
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
    assert ok_q.status == "completed" and ok_q.escrow_copper == 0
    assert m2.copper_balance == m2_cop_before + 40
    assert p.leader_id == m2.id

    # Tick 22: m2 arrives home -> disbands cleanly -> receives 15c loot_copper & timber deposited!
    adv_sys.form_and_step_parties(
        tick=22,
        world_id=wid,
        seed="FIX2-QUESTS-01",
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
    assert p.id not in eng._parties
    assert m2.party_id is None
    assert m2.copper_balance == m2_cop_before + 55
    assert ledger.quest_escrow_deposited == ledger.quest_escrow_paid + ledger.quest_escrow_refunded
