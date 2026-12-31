"""Horsemen, stables, harbours and armies that cross water."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.simulation.military import HIT_SCALE, apart
from tests.test_city_building_v11 import _act, _option, _stock
from tests.test_military_v11 import _band, _fortress, _land, _order, _tick, _train


def _build(eng, s, kind):
    x, y = _option(eng, s, kind, True).tiles[0]
    _act(eng, "place_building", target_settlement_id=s.id, building_type=kind, x=x, y=y, free=True)
    b = next(b for b in eng.settlements.buildings_by_settlement[s.id] if b.building_type == kind)
    b.status = "complete"
    b.condition = 1.0
    return b


def _strait(eng, s):
    """Two tiles from the city, a channel three tiles wide cuts the map in two. Returns the far side's first column."""
    x0 = s.x + 3 if s.x + 14 < eng.settlements.width else s.x - 5
    for t in eng._active_tiles:
        if x0 <= t.x < x0 + 3:
            t.biome, t.freshwater_amount, t.water_kind = "water", 0, "saltwater"
        elif t.biome == "water":
            t.biome = "plains"
    return x0 + 3 if x0 > s.x else x0 - 1


def _ready(eng, a):
    a.ready_tick = 0
    a.status = "idle"
    a.food = a.water = 400


def test_riders_need_a_stable_and_keep_their_own_army(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    with pytest.raises(ValueError, match="Stable"):
        _train(eng, s, "horseman", 1)
    foot = _train(eng, s, "spearman", 3)
    _build(eng, s, "stable")
    riders = _train(eng, s, "horseman", 3, army_id=foot.id)
    assert riders.id != foot.id and riders.name.endswith("Riders")
    assert _train(eng, s, "horseman", 1).id == riders.id
    assert _train(eng, s, "archer", 1).id == foot.id
    assert eng._military.mounted(riders) and not eng._military.mounted(foot)


def test_riders_cover_twice_the_ground(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    _build(eng, s, "stable")
    foot, riders = _train(eng, s, "spearman", 3), _train(eng, s, "horseman", 3)
    x, y = _land(eng, s, 7, 9)
    took = {}
    for a in (foot, riders):
        _ready(eng, a)
        _order(eng, s, a, "go", x, y)
    ctx = eng._war_context([], [])
    assert eng._military.days_to(ctx, riders, (x, y), None) * 2 - eng._military.days_to(ctx, foot, (x, y), None) in (0, 1)
    for day in range(1, 60):
        _tick(eng)
        for a in (foot, riders):
            if (a.x, a.y) == (x, y):
                took.setdefault(a.id, day)
        if len(took) == 2:
            break
    assert took[riders.id] <= took[foot.id] / 2 + 1


def test_each_kind_has_its_match(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    _build(eng, s, "stable")
    a = _train(eng, s, "spearman", 3)
    mil, ctx = eng._military, eng._war_context([], [])
    roster = mil._soldiers(a, ctx)

    def power(unit, against=None, **kw):
        for sol, _ in roster:
            sol.unit = unit
        foes = [(sol.model_copy(update={"unit": against}), c) for sol, c in roster] if against else None
        return mil._attack_power(ctx, roster, False, foes, **kw)

    assert power("spearman", "horseman") > 1.3 * power("spearman", "archer") == pytest.approx(1.3 * power("spearman"))
    assert power("horseman", "archer") > 1.3 * power("horseman", "spearman")
    assert power("horseman", None, siege=True) < 0.7 * power("horseman")
    assert power("swordsman", None, siege=True) == pytest.approx(power("swordsman"))
    assert HIT_SCALE > 0


def test_harbour_wants_open_water(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    for t in eng._active_tiles:
        if t.biome == "water":
            t.biome = "plains"
    assert "water" in _option(eng, s, "harbour", True).blocked_reason
    pond = next(t for t in eng._active_tiles if (t.x, t.y) == (s.x + 2, s.y))
    pond.biome = "water"
    assert _option(eng, s, "harbour", True).blocked_reason, "a pond is no sea"
    _strait(eng, s)
    spots = _option(eng, s, "harbour", True).tiles
    assert spots and all(
        any(eng._active_tiles[(y + dy) * eng.settlements.width + x + dx].biome == "water" for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))) for x, y in spots
    )


def test_ships_carry_an_army_over_and_home_again(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    x1 = _strait(eng, s)
    goal = (x1 + 2 if x1 > s.x else x1 - 2, s.y)
    a = _train(eng, s, "spearman", 4)
    _ready(eng, a)
    with pytest.raises(ValueError, match="harbour"):
        _order(eng, s, a, "go", *goal)
    with pytest.raises(ValueError, match="harbour"):
        _order(eng, s, a, "go", s.x + 3 if x1 > s.x else s.x - 3, s.y)
    harbour = _build(eng, s, "harbour")
    _order(eng, s, a, "go", *goal)
    sailed = False
    for _ in range(30):
        _tick(eng)
        view = next(v for v in eng.get_army_views() if v["id"] == a.id)
        sailed |= view["at_sea"]
        if (a.x, a.y) == goal:
            break
    assert (a.x, a.y) == goal and sailed and a.ships

    # Even without the harbour the ships still lie on the far shore.
    harbour.status = "abandoned"
    _order(eng, s, a, "return")
    for _ in range(30):
        _tick(eng)
        if a.order == "guard" and apart(a.x, a.y, s.x, s.y) <= 2:
            break
    assert apart(a.x, a.y, s.x, s.y) <= 2
    _tick(eng, 2)
    assert not a.ships, "home again, and no harbour to sail from"


def test_a_city_that_falls_while_its_army_is_at_sea_strands_no_one_in_the_water(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    x1 = _strait(eng, s)
    a = _train(eng, s, "spearman", 3)
    a.x, a.ships = (x1 - 2 if x1 > s.x else x1 + 2), True
    ctx = eng._war_context([], [])
    assert eng._military.at_sea(ctx, a.x, a.y)
    folk = [eng._citizen_by_id[sol.citizen_id] for sol in a.soldiers]
    eng._military._release(ctx, a, None)
    for c in folk:
        assert not eng._military.at_sea(ctx, c.x, c.y) and c.party_id is None


def test_raiders_stay_on_land(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    x1 = _strait(eng, s)
    band = _band(eng, s, 3, x1, s.y)
    _tick(eng)
    assert band.id not in eng._military.armies, "no way over the water: the raid is off"


def test_rivals_raise_riders(tmp_path: Path) -> None:
    from tests.test_rival_kingdoms_v11 import _built, _realms, _rule

    eng, s, t = _realms(tmp_path)
    for _ in range(12):
        t.reserves.food, t.reserves.timber = 600, 200
        _rule(eng, 30)
    assert _built(eng, t, "stable")
    theirs = eng._military.of_city(t.id)
    riders = [a for a in theirs if eng._military.mounted(a)]
    assert riders and len(riders) < len(theirs), "a band of riders beside the main army"
    assert all(a.ai for a in riders)


def test_ships_survive_saving(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    a = _train(eng, s, "spearman", 2)
    a.ships = True
    eng._military.dirty.add(a.id)
    eng.save_world(eng.active_world_id)
    assert eng._repo.load_armies(eng.active_world_id)[0].ships
