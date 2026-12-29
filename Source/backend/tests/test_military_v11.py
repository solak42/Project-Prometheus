"""Walls, towers, armies, raids and sieges: rules, fights, supplies, persistence and the fixes that came with them."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.models.schemas import ArmyData, ExecuteInterventionRequest, FactionConflictData, MonsterEntityData
from app.simulation.engine import SimulationEngine
from app.simulation.military import RAIDER_HP, apart
from app.storage.database import SCHEMA_VERSION, Database
from app.storage.repository import WorldRepository
from tests.test_city_building_v11 import _act, _city, _option, _stock


def _tick(eng, n=1):
    for _ in range(n):
        eng._advance_single_tick(in_chronicle=False)


def _fortress(tmp_path: Path, people: int = 24):
    """A well-stocked city with a finished barracks, and no wandering monsters to disturb the test."""
    eng, s = _city(tmp_path, people=people, tier="town")
    for m in eng._monsters.values():
        m.status = "defeated"
        eng._dirty_monsters.add(m.id)
    _stock(s, food=200, water=200, timber=100, stone=100, ore=40, clay=20)
    x, y = _option(eng, s, "barracks", True).tiles[0]
    _act(eng, "place_building", target_settlement_id=s.id, building_type="barracks", x=x, y=y, free=True)
    return eng, s


def _train(eng, s, unit="spearman", count=5, **kw):
    rec = _act(eng, "train_soldiers", target_settlement_id=s.id, unit_type=unit, population_count=count, **kw)
    return eng._military.armies[rec.parameters["army_id"]]


def _order(eng, s, a, order, x=None, y=None, **kw):
    return _act(eng, "command_army", target_settlement_id=s.id, army_id=a.id, army_order=order, x=x, y=y, **kw)


def _band(eng, s, count, x, y):
    band = ArmyData(
        id="army-0900", world_id=eng.active_world_id, name="Raiders", side="raiders", home_settlement_id=s.id, x=x, y=y,
        post_x=s.x, post_y=s.y, order="attack", status="marching", target_kind="settlement", target_id=s.id,
        target_name=s.name, count=count, first_count=count, hit_points=count * RAIDER_HP,
    )
    eng._military.armies[band.id] = band
    return band


def _land(eng, s, near, far):
    """A tile between near and far steps from the city that an army can walk to."""
    ctx = eng._war_context([], [])
    for t in eng._active_tiles:
        if near <= apart(t.x, t.y, s.x, s.y) <= far and t.biome != "water":
            if eng._military._route(ctx, (s.x, s.y), (t.x, t.y), None):
                return t.x, t.y
    raise AssertionError("no land")


def test_wall_line_is_laid_paid_and_gates_may_stand_on_roads(tmp_path: Path) -> None:
    eng, s = _city(tmp_path, tier="town")
    _stock(s, timber=16, stone=0)
    spots = [tuple(t) for t in _option(eng, s, "palisade").tiles][:8]
    centre = (s.x, s.y)
    rec = _act(eng, "place_walls", target_settlement_id=s.id, building_type="palisade", path=[centre, *spots])
    assert rec.parameters["sections"] == 5  # 16 timber pays for five sections of three; the centre tile is skipped
    assert rec.parameters["stopped"] and s.reserves.timber == 1
    assert s.buildings_constructing == 0, "walls do not count as the city's buildings"
    with pytest.raises(ValueError):
        _act(eng, "place_walls", target_settlement_id=s.id, building_type="palisade", path=[centre])
    with pytest.raises(ValueError, match="kind of wall"):
        _act(eng, "place_walls", target_settlement_id=s.id, building_type="smithy", path=spots)

    road = spots[6]
    eng._city_blocked_tiles = lambda: {road: "road", spots[7]: "dungeon"}
    walls = {tuple(t) for t in _option(eng, s, "stone_wall").tiles}
    gates = {tuple(t) for t in _option(eng, s, "gate").tiles}
    assert road not in walls and road in gates and spots[7] not in gates
    _stock(s, timber=20, stone=20)
    rec = _act(eng, "place_walls", target_settlement_id=s.id, building_type="gate", path=[road])
    assert rec.parameters["sections"] == 1

    # A gate goes straight into a finished wall, and the replaced section's materials come back.
    x, y = spots[0]
    assert [x, y] in _option(eng, s, "gate").tiles and [x, y] not in _option(eng, s, "palisade").tiles
    _act(eng, "place_walls", target_settlement_id=s.id, building_type="gate", path=[(x, y)], free=True)
    here = [b for b in eng.settlements.buildings_by_settlement[s.id] if (b.x, b.y) == (x, y) and b.status != "abandoned"]
    assert [b.building_type for b in here] == ["gate"] and (x, y) in eng.settlements.occupied_building_tiles


def test_training_turns_residents_into_soldiers_and_back(tmp_path: Path) -> None:
    eng, s = _city(tmp_path, people=12, tier="town")
    assert "barracks" in eng.get_city_build_options(s.id).units[0].blocked_reason
    with pytest.raises(ValueError, match="barracks"):
        _train(eng, s)

    eng, s = _fortress(tmp_path / "b", people=12)
    with pytest.raises(ValueError, match="Smithy|Blacksmith|Needs"):
        _train(eng, s, "swordsman", 1)
    free_adults = eng.get_city_build_options(s.id).recruits
    a = _train(eng, s, "spearman", 4)
    assert (s.reserves.timber, s.reserves.food) == (84, 180)
    assert eng.get_city_build_options(s.id).recruits == free_adults - 4
    assert a.count == 4 and a.status == "mustering" and a.power > 0
    b = _train(eng, s, "archer", 2)
    assert b is a and a.count == 6, "recruits join the army at home"
    with pytest.raises(ValueError, match="free to serve"):
        _train(eng, s, "spearman", 10)

    _tick(eng, 10)
    ids = [x.citizen_id for x in a.soldiers]
    assert a.status == "idle" and all(eng._citizen_by_id[i].current_action == "soldier_guard" for i in ids)
    _act(eng, "disband_army", target_settlement_id=s.id, army_id=a.id)
    assert not eng._military.armies and all(eng._citizen_by_id[i].party_id is None for i in ids)
    _tick(eng, 3)
    assert not any(eng._citizen_by_id[i].current_action.startswith("soldier") for i in ids)


def test_army_marches_holds_and_comes_home_fed(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "spearman", 6)
    x, y = _land(eng, s, 6, 8)
    held = s.reserves.food
    _order(eng, s, a, "go", x, y)
    assert a.food == 48 and s.reserves.food == held - 48, "rations come out of the city's stock"
    _tick(eng, 45)
    assert (a.x, a.y) == (x, y) and a.order == "guard" and a.status == "idle"
    assert all(eng._citizen_by_id[c.citizen_id].needs.hunger > 0.2 for c in a.soldiers)
    with pytest.raises(ValueError, match="home"):
        _act(eng, "disband_army", target_settlement_id=s.id, army_id=a.id)
    _order(eng, s, a, "return")
    _tick(eng, 40)
    assert eng._military.is_home(a, s) and a.count == 6 and a.food == 0
    water = next(t for t in eng._active_tiles if t.biome == "water")
    with pytest.raises(ValueError):
        _order(eng, s, a, "go", water.x, water.y)


def test_army_leaving_a_poor_city_says_so_and_lives_off_the_land(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "spearman", 8)
    _tick(eng, 6)
    _stock(s, food=0, water=0)
    a.food = a.water = 0
    _order(eng, s, a, "go", *_land(eng, s, 6, 8))
    assert "few supplies" in a.note
    _tick(eng, 60)
    assert a.count == 8 and a.order == "guard" and "heading home" not in a.note


def test_hungry_army_turns_back(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "spearman", 4)
    _tick(eng, 6)
    x, y = _land(eng, s, 7, 9)
    _order(eng, s, a, "go", x, y)
    _tick(eng, 3)
    a.food = 0
    for sol in a.soldiers:
        c = eng._citizen_by_id[sol.citizen_id]
        c.needs.hunger = 0.1
        c.inventory["food"] = 0
    eng._military._live_off_the_land = lambda *args: None
    _tick(eng)
    assert a.order == "return" and "supplies" in a.note


def test_soldiers_beat_raiders_and_undefended_city_is_plundered(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "spearman", 10)
    _tick(eng, 6)
    band = _band(eng, s, 5, *_land(eng, s, 6, 7))
    for _ in range(40):
        _tick(eng)
        if band.id not in eng._military.armies:
            break
    assert band.id not in eng._military.armies and a.kills >= 3 and "Victory" in a.note
    assert any("raid" in h.message.lower() and "beaten" in h.message for h in s.recent_history)

    eng, s = _fortress(tmp_path / "b", people=8)
    band = _band(eng, s, 12, *_land(eng, s, 6, 7))
    before, people = s.reserves.food, s.resident_count
    _tick(eng, 25)
    assert not eng._military.armies, "raiders leave once they have what they came for"
    assert s.reserves.food < before and s.status != "abandoned" and s.resident_count >= people - 2
    assert any("Raiders broke in" in h.message for h in s.recent_history)


def _ring(s, r=3):
    return [
        (x, y) for x in range(s.x - r, s.x + r + 1) for y in range(s.y - r, s.y + r + 1) if max(abs(x - s.x), abs(y - s.y)) == r
    ]


def test_walls_delay_raiders_who_take_a_gap_when_there_is_one(tmp_path: Path) -> None:
    def days_until_inside(where, gap):
        eng, s = _fortress(tmp_path / where, people=8)
        ctx = eng._war_context([], [])
        out = _land(eng, s, 8, 9)
        way = eng._military._route(ctx, out, (s.x, s.y), None)
        tiles = [t for t in _ring(s) if gap is None or t not in way] if gap != "open" else []
        for x, y in tiles:
            opts = eng.settlements
            if eng._active_tiles[y * 64 + x].biome != "water" and (x, y) not in opts.occupied_building_tiles:
                _act(eng, "place_walls", target_settlement_id=s.id, building_type="stone_wall", path=[(x, y)], free=True)
        band = _band(eng, s, 6, *out)
        broken = 0
        for day in range(1, 120):
            _tick(eng)
            if apart(band.x, band.y, s.x, s.y) <= 1 or band.id not in eng._military.armies:
                walls = [b for b in eng.settlements.buildings_by_settlement[s.id] if b.building_type == "stone_wall"]
                broken = sum(b.condition < 0.9 for b in walls) + len(
                    [h for h in s.recent_history if "broke through" in h.message]
                )
                return day, broken
        raise AssertionError("raiders never arrived")

    open_days, _ = days_until_inside("open", "open")
    gap_days, gap_broken = days_until_inside("gap", "gap")
    shut_days, shut_broken = days_until_inside("shut", None)
    assert gap_broken == 0 and shut_broken >= 1
    assert open_days <= gap_days < shut_days


def test_tower_shoots_raiders_and_monsters(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path, people=8)
    x, y = _option(eng, s, "watchtower", True).tiles[0]
    _act(eng, "place_building", target_settlement_id=s.id, building_type="watchtower", x=x, y=y, free=True)
    band = _band(eng, s, 3, x + 2, y)
    _tick(eng)
    assert band.hit_points < 3 * RAIDER_HP
    assert eng.get_compact_map_frame().tower_shots[0][:2] == [x, y]


def test_army_hunts_a_monster(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "spearman", 8)
    x, y = _land(eng, s, 6, 8)
    m = MonsterEntityData(
        id="mon-9000", world_id=eng.active_world_id, species_id="dire_wolf", name="Test Beast", x=x, y=y, home_x=x, home_y=y,
        territory_radius=0, health=300.0, max_health=300.0,
    )
    eng._monsters[m.id] = m
    _order(eng, s, a, "go", x, y)
    assert a.order == "attack" and a.target_kind == "monster"
    for _ in range(60):
        _tick(eng)
        if m.status == "defeated":
            break
    assert "slain" in a.note, a.note
    assert m.status == "defeated" and a.kills == 1
    assert eng._combat_records


def _rival(eng, s, people=8):
    x, y = _land(eng, s, 9, 14)
    rec = _act(
        eng, "found_settlement", x=x, y=y, settlement_name="Rivalton", settlement_tier="village", population_count=people,
        species_id="human",
    )
    return eng.settlements.settlements[rec.target_id]


def test_siege_needs_an_explicit_attack_and_captures_the_city(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path, people=30)
    t = _rival(eng, s)
    a = _train(eng, s, "spearman", 10)
    _train(eng, s, "archer", 8)
    _order(eng, s, a, "go", t.x, t.y)
    assert a.order == "move" and not eng._conflict_system.conflicts, "walking up to a city is not an attack"
    _order(eng, s, a, "go", t.x, t.y, attack_city=True)
    assert a.order == "attack" and a.target_id == t.id
    for _ in range(150):
        _tick(eng)
        if a.order != "attack":
            break
    assert "is yours" in a.note, a.note
    assert t.polity_id and t.polity_id == s.polity_id and t.status != "abandoned" and t.resident_count >= 4
    realm = eng._governance_system.polities[s.polity_id]
    assert t.id in realm.member_settlement_ids and realm.member_settlement_ids.count(t.id) == 1
    with pytest.raises(ValueError, match="your own realm"):
        _order(eng, s, a, "go", t.x, t.y, attack_city=True)


def test_raids_only_come_when_asked_for_and_grow(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    ctx = eng._war_context([], [])

    def seasons(n):
        """Only the raid calendar, without the cost of simulating everyone's day."""
        seen = []
        for t in range(ctx.tick + 1, ctx.tick + 1 + n):
            ctx.tick = t
            eng._military.step(ctx)
            for r in eng._military.raiders():
                seen.append((t, r.count))
                eng._military._remove(r)
        return seen

    assert seasons(400) == []
    start = ctx.tick
    s.management.raids, s.management.last_raid_tick = True, start
    raids = seasons(900)
    assert len(raids) >= 3 and raids[0][0] - start >= 90
    assert [n for _, n in raids] == sorted(n for _, n in raids) and raids[-1][1] > raids[0][1]


def test_war_survives_reload_and_stays_deterministic(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "archer", 6)
    band = _band(eng, s, 6, *_land(eng, s, 9, 10))
    _order(eng, s, a, "go", *_land(eng, s, 5, 6))
    _tick(eng, 6)
    eng.save_world(eng.active_world_id)

    twin = SimulationEngine(WorldRepository(Database(tmp_path / "city.db")))
    twin.load_world(eng.active_world_id)
    assert twin._military.armies == eng._military.armies and band.id in twin._military.armies
    _tick(eng, 20)
    _tick(twin, 20)
    assert twin._military.armies == eng._military.armies
    assert twin._ensure_sim_hash() == eng._ensure_sim_hash()


def test_two_worlds_in_one_file_keep_their_own_wars_and_can_be_cloned(tmp_path: Path) -> None:
    repo = WorldRepository(Database(tmp_path / "two.db"))
    eng = SimulationEngine(repo)
    ids = [eng.create_world(name=n, seed=n, width=64, height=64, world_theme="high_fantasy_isekai").world.id for n in ("A", "B")]
    for wid in ids:
        repo.save_conflicts(wid, [
            FactionConflictData(
                id="war-0001", world_id=wid, polity_a_id="a", polity_a_name="A", polity_b_id="b", polity_b_name="B",
                cause="settlement", cause_detail=wid, started_tick=1,
            )
        ])
        repo.save_armies(wid, [ArmyData(id="army-0001", world_id=wid, name=wid, home_settlement_id="s", x=1, y=1, post_x=1, post_y=1)], [])
    assert [repo.load_conflicts(w)[0].cause_detail for w in ids] == ids
    assert [repo.load_armies(w)[0].name for w in ids] == ids
    copy = eng.clone_world(ids[0], "Copy")
    assert len(repo.load_conflicts(copy.id)) == 1 and repo.load_armies(copy.id)[0].world_id == copy.id
    repo.save_armies(ids[0], [], ["army-0001"])
    assert not repo.load_armies(ids[0]) and repo.load_armies(ids[1])


def test_war_casualty_between_realms_no_longer_stops_the_world(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    victim = next(c for c in eng._living_citizens if c.home_settlement_id == s.id)
    people = s.resident_count
    eng._bury_fallen(victim, "a border war", [], [])
    assert victim.life_status == "deceased" and s.resident_count == people - 1
    assert victim not in eng._living_citizens and victim in eng._deceased_citizens
    _tick(eng, 2)


def test_v12_database_upgrades(tmp_path: Path) -> None:
    db = tmp_path / "old.db"
    repo = WorldRepository(Database(db))
    eng = SimulationEngine(repo)
    wid = eng.create_world(name="Old", seed="OLD", width=64, height=64, world_theme="high_fantasy_isekai").world.id
    repo.save_conflicts(wid, [
        FactionConflictData(
            id="war-0001", world_id=wid, polity_a_id="a", polity_a_name="A", polity_b_id="b", polity_b_name="B",
            cause="settlement", cause_detail="kept", started_tick=1,
        )
    ])
    con = sqlite3.connect(db)
    for table in ("road_segments", "faction_conflicts"):
        sql = con.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
        cols = ", ".join(r[1] for r in con.execute(f"PRAGMA table_info({table})"))
        old = sql.replace("id TEXT NOT NULL", "id TEXT PRIMARY KEY", 1).replace("PRIMARY KEY (world_id, id),", "", 1)
        con.execute(f"ALTER TABLE {table} RENAME TO keep_{table}")
        con.execute(old)
        con.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM keep_{table}")
        con.execute(f"DROP TABLE keep_{table}")
    con.execute("DROP TABLE armies")
    con.execute("DELETE FROM schema_migrations WHERE version >= 13")
    con.commit()
    con.close()

    repo = WorldRepository(Database(db))
    assert SCHEMA_VERSION >= 13
    assert repo.load_conflicts(wid)[0].cause_detail == "kept" and repo.load_armies(wid) == []
    con = sqlite3.connect(db)
    keys = [r[1] for r in con.execute("PRAGMA table_info(faction_conflicts)") if r[5]]
    con.close()
    assert keys == ["id", "world_id"] or keys == ["world_id", "id"]
