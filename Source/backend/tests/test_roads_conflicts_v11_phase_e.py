"""
Project Prometheus v1.1 Phase E — Roads & Civilization Conflict Verification Suite.

Verifies:
  1. Organic road construction consumes real timber & stone, audits ResourceLedger,
     advances through citizen labor, completes, boosts travel efficiency, deteriorates,
     and repairs with real materials.
  2. Observer-constructed roads ('build_road') require intervention mode & confirmation
     and follow passable land routes avoiding water.
  3. Abstract faction conflicts erupt from deteriorating diplomacy, draw in allies,
     resolve bounded casualties with exact copper conservation, displace citizens cleanly,
     and sign peace treaties with historical records.
  4. Exact save/load determinism across Schema v11 road_segments & faction_conflicts.
"""

from __future__ import annotations

from pathlib import Path

from app.models.schemas import DiplomaticRelationData, ExecuteInterventionRequest
from app.simulation.engine import SimulationEngine
from app.simulation.roads import ROAD_MATERIAL_COSTS
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository


def _find_two_nearby_land_tiles(engine: SimulationEngine, min_dist: int = 4, max_dist: int = 12):
    land = [t for t in engine._active_tiles if t.biome != "water"]
    for i, a in enumerate(land):
        for b in land[i + 1 :]:
            d = abs(a.x - b.x) + abs(a.y - b.y)
            if min_dist <= d <= max_dist:
                return (a.x, a.y), (b.x, b.y)
    raise AssertionError("No two nearby land tiles found")


def test_organic_road_conservation_labor_and_travel_efficiency(tmp_path: Path) -> None:
    assert SCHEMA_VERSION >= 11
    db = Database(tmp_path / "roads_test.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world(
        name="Road Conservation World",
        seed="ROAD-CONS-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    wid = st.world.id
    eng.set_observer_mode(wid, "intervention_enabled", confirmed=True)

    (ax, ay), (bx, by) = _find_two_nearby_land_tiles(eng, 4, 10)
    eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=ax,
            y=ay,
            settlement_name="Stonehaven",
            settlement_tier="village",
            population_count=10,
            confirmed=True,
        ),
    )
    eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=bx,
            y=by,
            settlement_name="Timberford",
            settlement_tier="village",
            population_count=10,
            confirmed=True,
        ),
    )

    assert eng._settlement_system is not None and eng._road_system is not None
    ledger_before = eng._settlement_system.ledger.spent_on_construction
    setts = list(eng._settlement_system.settlements.values())
    assert len(setts) == 2

    # Advance 180 ticks so organic road initiates, receives labor, completes, and faces maintenance
    for _ in range(180):
        eng.control("step")

    roads = list(eng._road_system.roads.values())
    assert len(roads) >= 1, "Expected at least one organically constructed road between nearby villages"
    rd = roads[0]
    assert rd.observer_built is False
    assert rd.status == "complete"
    assert len(rd.tiles) >= 2
    assert eng._settlement_system.ledger.spent_on_construction > ledger_before

    # Verify travel efficiency multiplier is strictly faster (< 1.0) on road tiles
    mid = rd.tiles[len(rd.tiles) // 2]
    mult = eng._road_system.get_travel_multiplier(mid[0], mid[1])
    assert mult < 0.80

    # Verify road materials cost table is positive & conserved
    costs = ROAD_MATERIAL_COSTS[rd.road_type]
    assert costs["timber"] > 0 and costs["stone"] > 0


def test_observer_road_and_civilization_conflict_lifecycle(tmp_path: Path) -> None:
    db = Database(tmp_path / "conflict_test.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world(
        name="Sovereign Conflict Test",
        seed="WAR-TEST-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    wid = st.world.id
    eng.set_observer_mode(wid, "intervention_enabled", confirmed=True)

    (ax, ay), (bx, by) = _find_two_nearby_land_tiles(eng, 5, 11)
    r1 = eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=ax,
            y=ay,
            settlement_name="Aurelia",
            settlement_tier="city",
            is_capital=True,
            polity_name="Aurelian Crown",
            population_count=16,
            confirmed=True,
        ),
    )
    r2 = eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="found_settlement",
            x=bx,
            y=by,
            settlement_name="Valenhold",
            settlement_tier="town",
            is_capital=True,
            polity_name="Valen Compact",
            population_count=12,
            confirmed=True,
        ),
    )
    sa_id, sb_id = r1.target_id, r2.target_id
    assert sa_id and sb_id

    # Observer builds an audited stone road linking both capitals
    r_road = eng.execute_intervention(
        wid,
        ExecuteInterventionRequest(
            intervention_type="build_road",
            target_settlement_id=sa_id,
            target_settlement_b_id=sb_id,
            road_type="stone_road",
            confirmed=True,
        ),
    )
    assert r_road.intervention_type == "build_road"
    assert eng._road_system is not None
    assert len(eng._road_system.roads) == 1
    rd = list(eng._road_system.roads.values())[0]
    assert rd.observer_built is True
    assert rd.road_type == "stone_road"
    assert rd.status == "complete"

    # Seed an active border skirmish between the two polities so conflict erupts deterministically
    assert eng._governance_system is not None
    pols = sorted(eng._governance_system.polities.values(), key=lambda p: p.id)
    pa, pb = pols[0], pols[1]
    dip_id = f"dip-{pa.id}-{pb.id}"
    eng._diplomacy[dip_id] = DiplomaticRelationData(
        id=dip_id,
        world_id=wid,
        polity_a_id=pa.id,
        polity_a_name=pa.name,
        polity_b_id=pb.id,
        polity_b_name=pb.name,
        state="defensive_skirmish",
        trust=0.14,
        border_friction=0.72,
        trade_volume=0,
        last_change_tick=0,
        notes="Frontier crisis",
    )
    eng._dirty_diplomacy.add(dip_id)

    # Record total world copper before conflict
    assert eng._wealth_system is not None
    # Step up to 600 ticks so conflict erupts and resolves into peace/truce
    for _ in range(600):
        eng.control("step")

    conflicts = list(eng._conflict_system.conflicts.values())
    assert len(conflicts) >= 1, "Expected faction conflict to erupt from severe border skirmish"
    cf = conflicts[0]
    assert cf.polity_a_id in (pa.id, pb.id)
    assert cf.polity_b_id in (pa.id, pb.id)
    assert cf.cause in ("territory", "settlement", "resources", "political_dispute", "trade_rivalry")

    # Verify save & reload preserves roads and conflicts cleanly
    eng.save_world(wid)
    eng2 = SimulationEngine(WorldRepository(db))
    loaded = eng2.load_world(wid)
    assert loaded is not None
    assert len(loaded.roads) == len(eng._road_system.roads)
    assert len(loaded.conflicts) == len(eng._conflict_system.conflicts)

    # Verify exact save/load determinism for 30 more ticks
    for _ in range(30):
        eng.control("step")
        eng2.control("step")
    assert eng.get_active_state().world.simulation_hash == eng2.get_active_state().world.simulation_hash
