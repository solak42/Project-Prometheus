"""Goals: chosen by the player, measured by the simulation, won or lost without ending or changing the world."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.simulation.engine import SimulationEngine
from app.simulation.goals import RAIDS_TO_BEAT, YEAR, YEARS_TO_HOLD
from app.storage.database import SCHEMA_VERSION, Database
from app.storage.repository import WorldRepository
from tests.test_city_building_v11 import _act
from tests.test_military_v11 import _band, _fortress, _tick
from tests.test_rival_kingdoms_v11 import _realms


def _day(eng, days: int = 1, note: list | None = None):
    """Only the goal's own day, without simulating everyone."""
    for _ in range(days):
        ctx = eng._war_context(note if note is not None else [], [])
        eng._goals.step(ctx)


def _choices(eng, s):
    return {c.id: c for c in eng.get_goal_choices(s.id)}


def test_growing_a_city_wins_and_tells_what_is_missing(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    s.tier = "hamlet"
    assert _choices(eng, s)["grow"].target == 2
    rec = _act(eng, "set_goal", target_settlement_id=s.id, goal="grow")
    g = eng._goals.state
    assert "town" in rec.effect_summary and (g.status, g.progress, g.target_tier) == ("active", 0, "town")
    assert "To become a village" in g.note or "next season" in g.note
    s.tier = "village"
    _day(eng)
    assert (g.status, g.progress) == ("active", 1)
    s.tier = "town"
    news: list = []
    _day(eng, note=news)
    assert g.status == "won" and [w.goal_id for w in g.won] == ["grow"]
    assert news[0][1] == "GOAL REACHED: Raise a great city" and "now a town" in news[0][2]
    _day(eng, 3, news)
    assert len(news) == 1, "an ended goal stays quiet"
    s.tier = "city"
    assert _choices(eng, s)["grow"].blocked_reason
    with pytest.raises(ValueError, match="highest rank"):
        _act(eng, "set_goal", target_settlement_id=s.id, goal="grow")


def test_only_beaten_raids_count(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    s.management.raids_beaten = 4  # Beaten before the goal was chosen.
    _act(eng, "set_goal", target_settlement_id=s.id, goal="raids")
    g = eng._goals.state
    assert s.management.raids and g.progress == 0
    s.management.raids_faced += 3
    _day(eng)
    assert g.progress == 0
    s.management.raids = False
    _day(eng)
    assert g.note.startswith("Waiting")
    s.management.raids = True
    s.management.raids_beaten += RAIDS_TO_BEAT
    _day(eng)
    assert g.status == "won"


def test_a_real_fight_against_raiders_is_counted(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    _act(eng, "set_goal", target_settlement_id=s.id, goal="raids")
    band = _band(eng, s, 3, s.x + 1, s.y)
    eng._military._hurt_raiders(eng._war_context([], []), band, 1e6)
    _day(eng)
    assert eng._goals.state.progress == 1


def test_holding_the_realm_counts_only_bold_days(tmp_path: Path) -> None:
    eng, s, _ = _realms(tmp_path, level="cautious")
    _act(eng, "set_goal", target_settlement_id=s.id, goal="survive")
    g = eng._goals.state
    assert eng._kingdoms.state.level == "bold" and g.target == YEARS_TO_HOLD * YEAR
    _day(eng, 10)
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals="cautious")
    _day(eng, 10)
    assert g.progress == 10 and g.note.startswith("Waiting")
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals="bold")
    _day(eng, g.target - 10)
    assert g.status == "won"


def test_losing_the_last_city_loses_the_goal_not_the_world(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    _act(eng, "set_goal", target_settlement_id=s.id, goal="survive")
    ctx = eng._war_context([], [])
    mine = eng._governance_system.polities[s.polity_id]
    mine.member_settlement_ids.remove(s.id)
    s.polity_id = t.polity_id
    eng._governance_system.polities[t.polity_id].member_settlement_ids.append(s.id)
    eng._governance_system.polities[t.polity_id].founded_tick -= 100  # An old enemy, not your own realm under a new name.
    eng._kingdoms._follow_borders(ctx)
    _day(eng)
    g = eng._goals.state
    assert (g.status, g.note) == ("lost", "Your realm has fallen.") and not g.won
    _tick(eng, 1)
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals="bold")
    _act(eng, "set_goal", target_settlement_id=s.id, goal="raids")
    assert eng._goals.state.status == "active", "another goal can always follow"


def test_uniting_turns_rivals_on_and_counts_your_cities(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    _act(eng, "set_rivals", target_settlement_id=s.id, rivals="off")
    _act(eng, "set_goal", target_settlement_id=s.id, goal="unite")
    g = eng._goals.state
    assert eng._kingdoms.state.level == "cautious" and g.progress == 1 and g.target >= 2
    eng._kingdoms.state.city_ids = [c.id for c in eng.settlements.settlements.values() if c.status != "abandoned"]
    _day(eng)
    assert g.status == "won"


def test_goals_need_someone_to_play_against_and_your_own_city(tmp_path: Path) -> None:
    eng, s, t = _realms(tmp_path)
    with pytest.raises(ValueError, match="not part of your realm"):
        _act(eng, "set_goal", target_settlement_id=t.id, goal="grow")
    for c in eng.settlements.settlements.values():
        if c.id != s.id:
            c.status = "abandoned"
    assert "no other realm" in (_choices(eng, s)["unite"].blocked_reason or "")
    with pytest.raises(ValueError, match="no other realm"):
        _act(eng, "set_goal", target_settlement_id=s.id, goal="survive")


def test_giving_up_and_reloading(tmp_path: Path) -> None:
    eng, s = _fortress(tmp_path)
    with pytest.raises(ValueError, match="no goal"):
        _act(eng, "set_goal", target_settlement_id=s.id)
    _act(eng, "set_goal", target_settlement_id=s.id, goal="grow")
    wid, kept = eng.active_world_id, eng._goals.state.model_dump()
    eng.save_world(wid)
    again = SimulationEngine(WorldRepository(eng._repo.db))
    again.load_world(wid)
    assert again._goals.state.model_dump() == kept
    assert again.get_active_state().goal["goal_id"] == "grow"
    assert again.get_compact_map_frame().goal["status"] == "active"
    _act(again, "set_goal", target_settlement_id=s.id)
    assert again._goals.state.status == "none"
    assert again.get_goal_choices("nowhere") is None


def test_watching_a_goal_never_changes_the_world(tmp_path: Path) -> None:
    hashes = []
    for name, goal in (("a", None), ("b", "grow")):
        (tmp_path / name).mkdir()
        eng, s = _fortress(tmp_path / name)
        if goal:
            eng._goals.choose(eng._war_context([], []), s, goal)
        _tick(eng, 6)
        eng._ensure_sim_hash()
        hashes.append(eng._active_world.simulation_hash)
    assert hashes[0] == hashes[1]


def test_v14_saves_open_with_no_goal(tmp_path: Path) -> None:
    eng, _ = _fortress(tmp_path)
    wid, path = eng.active_world_id, eng._repo.db.db_path
    eng.save_world(wid)
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE worlds DROP COLUMN goal_json;")
        conn.execute("DELETE FROM schema_migrations WHERE version = 15;")
    conn.close()
    repo = WorldRepository(Database(path))
    assert SCHEMA_VERSION >= 15 and repo.load_goal(wid).status == "none"
    assert repo.db.last_backup_path is not None and "from_v14" in repo.db.last_backup_path.name
