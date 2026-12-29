"""Player-directed city building: placement rules, payment, labour, jobs, demolition, settlers and persistence."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.models.schemas import ExecuteInterventionRequest
from app.simulation.city_management import eligible_workers
from app.simulation.engine import SimulationEngine
from app.storage.database import SCHEMA_VERSION, Database
from app.storage.repository import WorldRepository


def _act(eng: SimulationEngine, kind: str, **kw):
    kw.setdefault("confirmed", True)
    return eng.execute_intervention(eng.active_world_id, ExecuteInterventionRequest(intervention_type=kind, **kw))


def _city(tmp_path: Path, people: int = 10, tier: str = "village", unlock: bool = True):
    """An engine with one city on an inland site that has fresh water, food and timber nearby."""
    eng = SimulationEngine(WorldRepository(Database(tmp_path / "city.db")))
    wid = eng.create_world(name="City", seed="CITY-01", width=64, height=64, world_theme="high_fantasy_isekai").world.id
    eng.set_observer_mode(wid, "intervention_enabled", confirmed=True)
    tiles = eng._active_tiles

    def appeal(t):
        near = [tiles[y * 64 + x] for y in range(t.y - 6, t.y + 7) for x in range(t.x - 6, t.x + 7)]
        return (
            sum(n.biome != "water" for n in near)
            + 40 * any(n.freshwater_amount > 0 and n.water_kind != "saltwater" for n in near)
            + min(60, sum(n.resource_type == "timber" for n in near) * 3)
            + min(60, sum(n.resource_type in ("grain", "forage") for n in near) * 3)
        )

    site = max((t for t in tiles if 8 <= t.x < 56 and 8 <= t.y < 56 and t.biome == "plains"), key=appeal)
    rec = _act(
        eng, "found_settlement", x=site.x, y=site.y, settlement_name="Testhold", settlement_tier=tier,
        population_count=people, species_id="human",
    )
    if not unlock:
        eng.set_observer_mode(wid, "observe_only", confirmed=True)
    return eng, eng.settlements.settlements[rec.target_id]


def _option(eng, s, building_type, free=False):
    return next(o for o in eng.get_city_build_options(s.id, free).options if o.building_type == building_type)


def _stock(s, **amounts):
    for k, v in amounts.items():
        setattr(s.reserves, k, v)


def _place(eng, s, building_type, free=False):
    x, y = _option(eng, s, building_type, free).tiles[0]
    rec = _act(eng, "place_building", target_settlement_id=s.id, building_type=building_type, x=x, y=y, free=free)
    return eng.settlements.buildings[rec.parameters["building_id"]]


def test_needs_intervention_mode_and_confirmation(tmp_path: Path) -> None:
    eng, s = _city(tmp_path, unlock=False)
    with pytest.raises(PermissionError):
        _act(eng, "place_building", target_settlement_id=s.id, building_type="family_home", x=s.x + 1, y=s.y)
    eng.set_observer_mode(eng.active_world_id, "intervention_enabled", confirmed=True)
    with pytest.raises(ValueError, match="confirmation"):
        _act(eng, "rename_settlement", target_settlement_id=s.id, settlement_name="X", confirmed=False)


def test_order_is_paid_and_residents_build_it(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    _stock(s, timber=40, stone=30, clay=8, food=120, water=120)
    before = eng.settlements.ledger.spent_on_construction
    opt = _option(eng, s, "smithy")
    assert opt.cost == {"stone": 16, "clay": 8, "timber": 10} and not opt.missing

    b = _place(eng, s, "smithy")
    assert b.status == "under_construction" and b.player_ordered
    assert (s.reserves.timber, s.reserves.stone, s.reserves.clay) == (30, 14, 0)
    assert eng.settlements.ledger.spent_on_construction == before + 34

    _act(eng, "assign_workers", target_settlement_id=s.id, workers={"build": 6})
    for _ in range(120):
        eng._advance_single_tick(in_chronicle=False)
        if b.status == "complete":
            break
    assert b.status == "complete" and b.owner_citizen_id
    assert eng.settlements.has_completed_building(s.id, "smithy")


def test_uses_alternative_recipe_and_reports_shortfall(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    _stock(s, timber=10, stone=22, clay=0)
    assert _option(eng, s, "smithy").cost == {"stone": 22, "timber": 10}
    _stock(s, timber=2, stone=0, clay=0)
    opt = _option(eng, s, "family_home")
    assert opt.missing
    with pytest.raises(ValueError, match="needs"):
        _act(eng, "place_building", target_settlement_id=s.id, building_type="family_home", x=opt.tiles[0][0], y=opt.tiles[0][1])
    assert s.reserves.timber == 2


def test_placement_rules_match_the_menu(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    _stock(s, timber=100, stone=100, clay=50)
    allowed = {tuple(t) for t in _option(eng, s, "storehouse").tiles}
    tiles = eng._active_tiles
    taken = {(b.x, b.y) for b in eng.settlements.buildings.values()}
    assert allowed and not allowed & taken and (s.x, s.y) not in allowed
    assert all(tiles[y * 64 + x].biome != "water" for x, y in allowed)
    for x, y in (next(iter(taken)), (s.x, s.y), (s.x + 9, s.y)):
        with pytest.raises(ValueError):
            _act(eng, "place_building", target_settlement_id=s.id, building_type="storehouse", x=x, y=y)
    # Limits are enforced for free building too.
    _place(eng, s, "administrative_hall", free=True)
    assert "Limit" in (_option(eng, s, "administrative_hall", free=True).blocked_reason or "")


def test_free_building_is_instant_and_costs_nothing(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    before = s.reserves.model_copy()
    housing = s.housing_capacity
    home = _place(eng, s, "family_home", free=True)
    farm = _place(eng, s, "farm_plot", free=True)
    assert home.status == farm.status == "complete"
    assert (s.reserves.timber, s.reserves.clay) == (before.timber, before.clay)
    assert s.housing_capacity == housing + 6
    assert [(f.x, f.y) for f in eng.settlements.farms_by_settlement[s.id]] == [(farm.x, farm.y)]
    rec = _act(eng, "demolish_building", target_settlement_id=s.id, building_id=farm.id)
    assert rec.ledger_delta == {} and not eng.settlements.farms_by_settlement[s.id]


def test_cancel_returns_everything_and_demolish_returns_half(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    _stock(s, timber=40, stone=20, clay=0)
    ledger = eng.settlements.ledger.spent_on_construction
    b = _place(eng, s, "storehouse")
    _act(eng, "prioritize_building", target_settlement_id=s.id, building_id=b.id)
    _act(eng, "demolish_building", target_settlement_id=s.id, building_id=b.id)
    assert (s.reserves.timber, s.reserves.stone) == (40, 20)
    assert eng.settlements.ledger.spent_on_construction == ledger
    assert s.management.priority_building_id is None
    assert [b.x, b.y] in _option(eng, s, "storehouse").tiles

    b = _place(eng, s, "storehouse")
    eng.settlements.complete_building(s, b, 1, [], [])
    _act(eng, "demolish_building", target_settlement_id=s.id, building_id=b.id)
    assert (s.reserves.timber, s.reserves.stone) == (32, 17)
    with pytest.raises(ValueError):
        _act(eng, "demolish_building", target_settlement_id=s.id, building_id=b.id)


def test_repair_charges_by_damage(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    home = next(b for b in eng.settlements.buildings_by_settlement[s.id] if b.building_type == "family_home")
    with pytest.raises(ValueError, match="does not need"):
        _act(eng, "repair_building", target_settlement_id=s.id, building_id=home.id)
    home.condition, home.status = 0.1, "damaged"
    _stock(s, timber=10)
    assert eng.get_city_build_options(s.id).repair_costs[home.id] == {"timber": 6}
    _act(eng, "repair_building", target_settlement_id=s.id, building_id=home.id)
    assert (home.condition, home.status, s.reserves.timber) == (1.0, "complete", 4)


def test_assigned_workers_do_their_job(tmp_path: Path) -> None:
    eng, s = _city(tmp_path, people=12)
    _stock(s, food=60, water=60, timber=0, stone=0, clay=0)
    n = len(eligible_workers(eng.settlements, s.id))
    with pytest.raises(ValueError, match="able to work"):
        _act(eng, "assign_workers", target_settlement_id=s.id, workers={"timber": n + 1})
    with pytest.raises(ValueError):
        _act(eng, "assign_workers", target_settlement_id=s.id, workers={"sleep": 1})
    _act(eng, "set_auto_build", target_settlement_id=s.id, auto_build=False)
    _act(eng, "assign_workers", target_settlement_id=s.id, workers={"timber": 6})
    crew = {c.id for c in eligible_workers(eng.settlements, s.id)[:6]}
    chops = {True: 0, False: 0}
    for _ in range(40):
        eng._advance_single_tick(in_chronicle=False)
        for c in eng.settlements.residents_by_settlement[s.id]:
            chops[c.id in crew] += c.current_action == "gather_timber"
    assert s.reserves.timber > 0
    assert chops[True] > 3 * max(1, chops[False])


def test_auto_build_can_be_switched_off(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    _stock(s, timber=100, stone=40, clay=20)
    _act(eng, "set_auto_build", target_settlement_id=s.id, auto_build=False)
    count = len(eng.settlements.buildings_by_settlement[s.id])
    eng.settlements.plan_settlement_construction(eng._active_tiles, 15)
    assert len(eng.settlements.buildings_by_settlement[s.id]) == count
    _act(eng, "set_auto_build", target_settlement_id=s.id, auto_build=True)
    eng.settlements.plan_settlement_construction(eng._active_tiles, 30)
    assert len(eng.settlements.buildings_by_settlement[s.id]) == count + 1


def test_settlers_cost_food_and_need_housing(tmp_path: Path) -> None:
    eng, s = _city(tmp_path, people=4)
    _stock(s, food=25)
    room = s.housing_capacity - s.resident_count
    assert room >= 2
    _act(eng, "recruit_settlers", target_settlement_id=s.id, population_count=2)
    assert s.reserves.food == 5 and s.resident_count == 6
    with pytest.raises(ValueError, match="food"):
        _act(eng, "recruit_settlers", target_settlement_id=s.id, population_count=1)
    _stock(s, food=100)
    with pytest.raises(ValueError, match="housing"):
        _act(eng, "recruit_settlers", target_settlement_id=s.id, population_count=10)


def test_rename_and_unnamed_founding(tmp_path: Path) -> None:
    eng, s = _city(tmp_path, people=0)
    _act(eng, "rename_settlement", target_settlement_id=s.id, settlement_name="  New   Dawn ")
    assert s.name == "New Dawn"
    with pytest.raises(ValueError):
        _act(eng, "rename_settlement", target_settlement_id=s.id, settlement_name="   ")
    spot = next(t for t in eng._active_tiles if t.biome == "plains" and abs(t.x - s.x) + abs(t.y - s.y) > 16)
    rec = _act(eng, "found_settlement", x=spot.x, y=spot.y, settlement_tier="hamlet")
    assert eng.settlements.settlements[rec.target_id].name
    with pytest.raises(ValueError, match="already called"):
        _act(eng, "rename_settlement", target_settlement_id=rec.target_id, settlement_name="new dawn")


def test_orders_survive_reload_and_stay_deterministic(tmp_path: Path) -> None:
    eng, s = _city(tmp_path)
    _stock(s, timber=60, stone=40, clay=20)
    b = _place(eng, s, "smithy")
    _act(eng, "assign_workers", target_settlement_id=s.id, workers={"build": 3, "timber": 2})
    _act(eng, "set_auto_build", target_settlement_id=s.id, auto_build=False)
    _act(eng, "prioritize_building", target_settlement_id=s.id, building_id=b.id)
    eng.save_world(eng.active_world_id)

    twin = SimulationEngine(WorldRepository(Database(tmp_path / "city.db")))
    twin.load_world(eng.active_world_id)
    s2, b2 = twin.settlements.settlements[s.id], twin.settlements.buildings[b.id]
    assert s2.management == s.management and s2.management.priority_building_id == b.id
    assert b2.player_ordered and b2.materials_paid == b.materials_paid
    for _ in range(25):
        eng._advance_single_tick(in_chronicle=False)
        twin._advance_single_tick(in_chronicle=False)
    assert eng._ensure_sim_hash() == twin._ensure_sim_hash()


def test_v11_database_upgrades_with_defaults(tmp_path: Path) -> None:
    assert SCHEMA_VERSION >= 12
    eng, s = _city(tmp_path)
    wid = eng.active_world_id
    eng.save_world(wid)
    db = tmp_path / "city.db"
    conn = sqlite3.connect(db)
    conn.execute("ALTER TABLE settlements DROP COLUMN management_json")
    conn.execute("ALTER TABLE buildings DROP COLUMN player_ordered")
    conn.execute("ALTER TABLE buildings DROP COLUMN materials_paid_json")
    conn.execute("DELETE FROM schema_migrations WHERE version = 12")
    conn.commit()
    conn.close()

    old = SimulationEngine(WorldRepository(Database(db)))
    old.load_world(wid)
    s2 = old.settlements.settlements[s.id]
    assert s2.management.auto_build and not s2.management.workers
    assert all(b.materials_paid is None and not b.player_ordered for b in old.settlements.buildings.values())
    # Payment unknown: refund only what every recipe would have cost.
    home = next(b for b in old.settlements.buildings.values() if b.building_type == "family_home")
    assert old.get_city_build_options(s.id).refunds[home.id] == {"timber": 7}


def test_rank_goal_matches_the_seasonal_review(tmp_path: Path):
    eng, s = _city(tmp_path, people=10, tier="village")
    goal = eng.get_city_build_options(s.id, False).rank_goal
    assert goal.at_risk and goal.tier == "village"
    assert "15 more people" in goal.needs

    s.tier = "encampment"
    goal = eng.get_city_build_options(s.id, False).rank_goal
    assert not goal.at_risk and goal.tier == "hamlet" and "2 more people" in goal.needs
    assert eng.settlements.earned_tier(s) == "encampment"
    s.resident_count = 12
    if eng.settlements.count_completed_building(s.id, "family_home") >= 2:
        assert eng.settlements.earned_tier(s) == "hamlet"
