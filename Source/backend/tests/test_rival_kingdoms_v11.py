"""Rival kingdoms: off by default, bound by the player's own rules, able to build, fight, win, lose and make peace."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.models.schemas import DiplomaticRelationData
from app.simulation.engine import SimulationEngine
from app.simulation.kingdoms import TEMPERS
from app.simulation.military import apart
from app.storage.database import SCHEMA_VERSION, Database
from app.storage.repository import WorldRepository
from tests.test_city_building_v11 import _act, _stock
from tests.test_military_v11 import _fortress, _land, _order, _tick, _train


def _realms(tmp_path: Path, mine: int = 24, theirs: int = 24, level: str = "bold", quiet: bool = False):
    """The player's fortress and a rival capital within marching distance."""
    eng, s = _fortress(tmp_path, people=mine)
    ctx = eng._war_context([], [])
    x, y = next(  # Not across a lake: rivals refuse marches that take too long.
        (t.x, t.y) for t in eng._active_tiles
        if 9 <= apart(t.x, t.y, s.x, s.y) <= 13 and 6 <= t.x < 58 and 6 <= t.y < 58 and t.biome == "plains" and 0 < len(eng._military._route(ctx, (s.x, s.y), (t.x, t.y), None) or ()) <= 24
    )
    rec = _act(
        eng, "found_settlement", x=x, y=y, settlement_name="Rivalton", settlement_tier="town", population_count=theirs,
        species_id="human", is_capital=True, polity_name="Rival Realm",
    )
    t = eng.settlements.settlements[rec.target_id]
    _stock(t, food=300, water=300, timber=300, stone=60, ore=0, clay=20)
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals=level)
    if not quiet:
        eng._kingdoms.state.since_tick -= int(TEMPERS[level]["grace"])
    return eng, s, t


def _rule(eng, days: int):
    """Only rival rule and warfare, without the cost of simulating everyone's day. Orders for buildings are finished at once."""
    ctx = eng._war_context([], [])
    ss = eng.settlements
    for tick in range(ctx.tick + 1, ctx.tick + 1 + days):
        ctx.tick = tick
        eng._clock._tick = tick
        ctx.yours = eng._kingdoms.your_cities()
        eng._kingdoms.step(ctx, eng._city_blocked_tiles)
        eng._military.step(ctx)
        for b in list(ss.buildings.values()):
            if b.status == "under_construction":
                ss.complete_building(ss.settlements[b.settlement_id], b, tick, [], [])
        for c in eng._living_citizens:
            c.needs.hunger = c.needs.thirst = 0.9
    return ctx


def _built(eng, s, *kinds):
    return [b for b in eng.settlements.buildings_by_settlement[s.id] if b.building_type in kinds and b.status != "abandoned"]


def _host(eng, t, count=12, unit="spearman"):
    """An army of the rival city, raised the same way it would do it."""
    for b in _built(eng, t, "barracks") or [None]:
        if b is None:
            ctx = eng._war_context([], [])
            assert eng._kingdoms._raise(ctx, t, "barracks", eng._city_blocked_tiles())
            eng.settlements.complete_building(t, _built(eng, t, "barracks")[0], ctx.tick, [], [])
    left = count
    while left > 0:
        army, n = eng._military.train(eng._war_context([], []), t, unit, min(10, left), None, True)
        army.ai, left = True, left - n
    army.ready_tick, army.status = 0, "idle"
    return army


def test_nothing_happens_until_the_player_asks(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals="off")
    before = len(eng.settlements.buildings)
    _rule(eng, 120)
    assert len(eng.settlements.buildings) == before and not eng._military.armies
    assert eng.get_compact_map_frame().rivalry["level"] == "off"


def test_rivals_fortify_and_enlist_at_the_players_prices(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path, quiet=True)
    timber, food = t.reserves.timber, t.reserves.food
    _rule(eng, 85)
    assert len(_built(eng, t, "barracks")) == 1 and _built(eng, t, "watchtower")
    walls = _built(eng, t, "palisade", "gate")
    assert len(walls) >= 12 and all(apart(b.x, b.y, t.x, t.y) == 4 for b in walls) and any(b.building_type == "gate" for b in walls)
    armies = eng._military.of_city(t.id)
    assert armies and armies[0].ai and 3 <= len(armies[0].soldiers) <= 24 * TEMPERS["bold"]["serve"] + 1
    spent = sum((b.materials_paid or {}).get("timber", 0) for b in eng.settlements.buildings_by_settlement[t.id] if not b.player_ordered)
    assert 0 < spent < timber and t.reserves.timber < timber - spent and t.reserves.food < food, "soldiers cost timber and food as well"
    assert not any("Observer ordered" in h.message for h in t.recent_history)
    assert not _built(eng, s, "palisade", "watchtower") and not eng._military.of_city(s.id), "the player's own city is left alone"
    assert not eng._conflict_system.conflicts, "peace holds while the quiet period lasts"


def test_the_player_only_commands_their_own_realm(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    for kind, kw in (("set_auto_build", {"auto_build": False}), ("train_soldiers", {"unit_type": "spearman", "population_count": 1})):
        with pytest.raises(ValueError, match="not part of your realm"):
            _act(eng, kind, target_settlement_id=t.id, **kw)
    x, y = _land(eng, s, 5, 7)
    rec = _act(eng, "found_settlement", x=x, y=y, settlement_name="Daughter", settlement_tier="hamlet", population_count=4, species_id="human")
    daughter = eng.settlements.settlements[rec.target_id]
    assert daughter.polity_id == s.polity_id and daughter.id in eng._kingdoms.state.city_ids
    _act(eng, "set_auto_build", target_settlement_id=daughter.id, auto_build=False)


def test_rivals_declare_war_first_and_can_take_a_weak_city(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path, mine=6, theirs=36)
    _host(eng, t, 16)
    news = []
    for _ in range(40):
        ctx = _rule(eng, 10)
        news += [title for _, title, _, _ in ctx.notifications]
        if not eng._kingdoms.is_yours(s):
            break
    declared = next(i for i, n in enumerate(news) if n.startswith("WAR DECLARED ON YOU"))
    marched = next(i for i, n in enumerate(news) if n.startswith("ENEMY ARMY"))
    assert declared < marched
    assert s.polity_id == t.polity_id, "the city now belongs to its conqueror"
    _rule(eng, 1)
    assert eng._kingdoms.state.polity_id is None and all(a.ai for a in eng._military.of_city(s.id))
    # Without a realm the player may pick another city to lead.
    _act(eng, "set_rivals", target_settlement_id=t.id, rivals="cautious")
    assert eng._kingdoms.is_yours(t) and eng._kingdoms.is_yours(s)


def test_friends_are_not_attacked(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path, mine=6, theirs=36)
    _host(eng, t, 16)
    a, b = sorted((s.polity_id, t.polity_id))
    eng._diplomacy[f"dip-{a}-{b}"] = DiplomaticRelationData(
        id=f"dip-{a}-{b}", world_id=eng.active_world_id, polity_a_id=a, polity_a_name=a, polity_b_id=b, polity_b_name=b, state="alliance", trust=0.9,
    )
    _rule(eng, 200)
    assert not eng._conflict_system.conflicts and eng._kingdoms.is_yours(s)


def test_armies_meet_in_the_field_once_a_day(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path, quiet=True)
    foe = _host(eng, t, 5)
    a = _train(eng, s, "spearman", 10, free=True)
    a.ready_tick = 0
    _order(eng, s, a, "go", t.x, t.y, attack_city=True)
    assert eng._conflict_system.between(s.polity_id, t.polity_id)
    x, y = _land(eng, s, 5, 6)
    a.x, a.y = x, y
    foe.x, foe.y, foe.post_x, foe.post_y = x, y, x, y
    before = (a.health, foe.health)
    _rule(eng, 1)
    assert a.status == foe.status == "fighting" and a.health < before[0] and foe.health < before[1]
    assert eng._military._clashed == {(min(a.id, foe.id), max(a.id, foe.id))}
    view = {v["id"]: v for v in eng.get_army_views()}
    assert view[foe.id]["foe"] and not view[a.id]["foe"]
    # The player can send an army after one that is in the open.
    foe.x, foe.y = foe.post_x, foe.post_y = _land(eng, s, 7, 8)
    _order(eng, s, a, "go", foe.x, foe.y)
    assert a.target_kind == "army" and a.target_id == foe.id


def test_peace_can_be_offered(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path, quiet=True)
    with pytest.raises(ValueError, match="not at war"):
        _act(eng, "offer_peace", target_settlement_id=t.id)
    foe = _host(eng, t, 8)
    eng._military.command(eng._war_context([], []), t, foe, "go", s.x, s.y, True)
    with pytest.raises(ValueError, match="winning"):
        _act(eng, "offer_peace", target_settlement_id=t.id)
    foe.siege = 0.2
    with pytest.raises(ValueError, match="at your gates"):
        _act(eng, "offer_peace", target_settlement_id=t.id)
    foe.siege = 0.0
    foe.x, foe.y = _land(eng, t, 5, 6)
    _train(eng, s, "spearman", 10, free=True)
    _act(eng, "offer_peace", target_settlement_id=t.id)
    assert not eng._conflict_system.between(s.polity_id, t.polity_id) and foe.order == "return"
    eng._kingdoms.state.since_tick -= 90
    _rule(eng, 100)
    assert not eng._conflict_system.between(s.polity_id, t.polity_id), "a truce lasts"


def test_turning_rivals_off_sends_their_armies_home(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path, quiet=True)
    foe = _host(eng, t, 6)
    ids = [x.citizen_id for x in foe.soldiers]
    foe.x, foe.y = foe.post_x, foe.post_y = _land(eng, t, 4, 5)
    mine = _train(eng, s, "spearman", 3, free=True)
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals="off")
    _rule(eng, 15)
    assert list(eng._military.armies) == [mine.id]
    assert all(eng._citizen_by_id[i].party_id is None for i in ids)
    _act(eng, "set_auto_build", target_settlement_id=t.id, auto_build=True)


def test_a_realm_that_dissolves_by_itself_stays_the_players(tmp_path: Path) -> None:
    eng, s, _ = _realms(tmp_path, quiet=True)
    old = eng._governance_system.polities[s.polity_id]
    old.status, s.polity_id, s.polity_name = "dissolved", None, None
    _rule(eng, 1)
    assert s.polity_id and s.polity_id != old.id and eng._kingdoms.is_yours(s)


def test_rivalry_survives_reload_and_stays_deterministic(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    _host(eng, t, 8)
    _tick(eng, 8)
    eng.save_world(eng.active_world_id)
    twin = SimulationEngine(WorldRepository(Database(tmp_path / "city.db")))
    twin.load_world(eng.active_world_id)
    assert twin._kingdoms.state == eng._kingdoms.state and twin._kingdoms.active
    _tick(eng, 25)
    _tick(twin, 25)
    assert twin._military.armies == eng._military.armies
    assert twin._ensure_sim_hash() == eng._ensure_sim_hash()
    copy = eng.clone_world(eng.active_world_id, "Copy")
    assert eng._repo.load_rivalry(copy.id).level == "bold"


def test_v13_database_upgrades(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    wid = eng.active_world_id
    eng.save_world(wid)
    con = sqlite3.connect(tmp_path / "city.db")
    con.execute("ALTER TABLE worlds DROP COLUMN rivalry_json")
    con.execute("DELETE FROM schema_migrations WHERE version >= 14")
    con.commit()
    con.close()
    repo = WorldRepository(Database(tmp_path / "city.db"))
    assert SCHEMA_VERSION >= 14 and repo.load_rivalry(wid).level == "off"


def _league_ground(tmp_path: Path):
    """The player's city between two rival realms that are each too weak for it."""
    eng, s, t = _realms(tmp_path, mine=30, theirs=20)
    ctx = eng._war_context([], [])
    x, y = next(
        (o.x, o.y) for o in eng._active_tiles
        if 9 <= apart(o.x, o.y, s.x, s.y) <= 15 and apart(o.x, o.y, t.x, t.y) > 6 and 6 <= o.x < 58 and 6 <= o.y < 58 and o.biome == "plains"
        and 0 < len(eng._military._route(ctx, (s.x, s.y), (o.x, o.y), None) or ()) <= 26
    )
    rec = _act(
        eng, "found_settlement", x=x, y=y, settlement_name="Otherton", settlement_tier="town", population_count=20,
        species_id="human", is_capital=True, polity_name="Other Realm",
    )
    u = eng.settlements.settlements[rec.target_id]
    if eng._kingdoms.is_yours(u):  # Founded cities join the player; this one is meant to be a rival.
        gov = eng._governance_system
        gov.polities[s.polity_id].member_settlement_ids.remove(u.id)
        u.polity_id = None
        eng._kingdoms._found_realm(eng._war_context([], []), u, [u])
        eng._kingdoms._follow_borders(eng._war_context([], []))
    _stock(u, food=300, water=300, timber=300, stone=60, ore=0, clay=20)
    return eng, s, t, u


def test_neighbours_form_a_league_and_arrive_together(tmp_path: Path) -> None:
    eng, s, t, u = _league_ground(tmp_path)
    K = eng._kingdoms
    a, b = _host(eng, t, 10), _host(eng, u, 10)
    ctx = eng._war_context([], [])
    alone = max(K._odds(ctx, eng._governance_system.polities[c.polity_id], s) for c in (t, u))
    K._resistance = lambda c, city: 1.4 * max(a.power, b.power)  # Too much for either, not for both.
    K._form_league(ctx)
    st = K.state
    assert set(st.league_ids) == {t.polity_id, u.polity_id} and st.league_target_id == s.id, alone
    title, news = ctx.notifications[-1][1:3]
    assert title == "A LEAGUE AGAINST YOU" and s.name in news and "20 soldiers" in news
    assert eng._conflict_system.between(t.polity_id, s.polity_id) and eng._conflict_system.between(u.polity_id, s.polity_id)
    assert a.order == b.order == "guard", "there is time to prepare"
    before = {}
    while ctx.tick < st.league_tick:
        ctx.tick += 1
        eng._clock._tick = ctx.tick
        K._lead_league(ctx)
        for army in (a, b):
            if army.order == "attack":
                before.setdefault(army.id, ctx.tick + K._march(ctx, army, s))
        if len(before) == 2:
            break
    assert len(before) == 2 and max(before.values()) - min(before.values()) <= 1


def test_treaties_hold_leagues_back_for_a_while(tmp_path: Path) -> None:
    eng, s, t, _ = _league_ground(tmp_path)
    K, gov, ctx = eng._kingdoms, eng._governance_system, eng._war_context([], [])
    me, them = gov.polities[s.polity_id], gov.polities[t.polity_id]
    key = "dip-" + "-".join(sorted((me.id, them.id)))
    for state, years in (("trade_pact", 2), ("alliance", 3)):
        ctx.diplomacy[key] = DiplomaticRelationData(
            id=key, world_id=eng.active_world_id, polity_a_id=me.id, polity_a_name=me.name, polity_b_id=them.id, polity_b_name=them.name, state=state,
        )
        ctx.tick = K.state.since_tick + 360 * years - 1
        assert K._loyal(ctx, them, me)
        ctx.tick += 1
        assert not K._loyal(ctx, them, me)


def _split(eng, a):
    """Half of an army under its own banner."""
    b = a.model_copy(deep=True, update={"id": "army-0777", "name": "Second Guard"})
    half = len(a.soldiers) // 2
    a.soldiers, b.soldiers = a.soldiers[:half], b.soldiers[half:]
    eng._military.armies[b.id] = b
    return b


def test_a_second_army_does_not_trip_over_a_city_its_realm_just_took(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    first = _host(eng, t, 12)
    second = _split(eng, first)
    ctx = eng._war_context([], [])
    gov = eng._governance_system
    gov.polities[t.polity_id].member_settlement_ids.append(s.id)
    gov.polities[s.polity_id].member_settlement_ids.remove(s.id)
    s.polity_id = t.polity_id
    for a in (first, second):
        a.order, a.target_kind, a.target_id, a.x, a.y = "attack", "settlement", s.id, s.x + 2, s.y
    from app.simulation.rng import FastRNG

    eng._kingdoms._command(ctx, gov.polities[t.polity_id], TEMPERS["bold"], FastRNG.from_stream("x", "y"))
    assert all(a.order != "attack" for a in (first, second)), "they go home"


def test_armies_before_the_same_city_press_on_together(tmp_path: Path) -> None:
    from app.simulation.rng import FastRNG

    eng, s, t = _realms(tmp_path)
    a = _host(eng, t, 12)
    b = _split(eng, a)
    ctx = eng._war_context([], [])
    siege = []
    for with_help in (False, True):
        a.siege = 0.0
        for army in (a, b):
            army.order, army.target_kind, army.target_id = "attack", "settlement", s.id
            army.x, army.y = (s.x + 1, s.y) if army is a or with_help else (t.x, t.y)
        for sold in eng._military.of_city(s.id):
            sold.soldiers = []
        eng._military._besiege(ctx, a, t, s, eng._military._soldiers(a, ctx), FastRNG.from_stream("x", "y"))
        siege.append((a.siege, a.note))
    assert siege[1][0] > siege[0][0]
