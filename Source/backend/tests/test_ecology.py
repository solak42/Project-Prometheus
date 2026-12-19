"""Tests for v0.2 ecological dynamics, renewable regeneration, non-renewable persistence, and consumption."""

from pathlib import Path

from app.models.schemas import (
    NONRENEWABLE_RESOURCE_TYPES,
    RENEWABLE_RESOURCE_TYPES,
    TileData,
)
from app.simulation.climate import ClimateSystem
from app.simulation.ecology import EcologySystem, consume_tile_resource
from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_consume_tile_resource_bounds() -> None:
    tile = TileData(
        x=5,
        y=5,
        biome="plains",
        elevation=0.45,
        moisture=0.55,
        temperature=0.60,
        resource_type="grain",
        resource_amount=20,
        max_resource_amount=80,
    )
    assert consume_tile_resource(tile, 0) == 0
    assert consume_tile_resource(tile, -10) == 0
    assert tile.resource_amount == 20

    assert consume_tile_resource(tile, 12) == 12
    assert tile.resource_amount == 8

    # Over-requesting never goes negative
    assert consume_tile_resource(tile, 50) == 8
    assert tile.resource_amount == 0

    # Empty tile returns 0
    assert consume_tile_resource(tile, 5) == 0
    assert tile.resource_amount == 0


def test_renewable_regenerates_and_nonrenewable_stays_depleted(tmp_path: Path) -> None:
    db = Database(db_path=tmp_path / "eco_test.db")
    engine = SimulationEngine(WorldRepository(db))
    state = engine.create_world(name="Eco Prime", seed="ECO-REGEN-77")

    # Locate one tile of each renewable & non-renewable type with high initial stock
    targets = {}
    for res_type in ("grain", "forage", "timber", "fish", "stone", "ore", "minerals", "clay"):
        match = next(
            (t for t in state.tiles if t.resource_type == res_type and t.resource_amount >= 30),
            None,
        )
        assert match is not None, f"Expected tile with resource '{res_type}'"
        targets[res_type] = (match.x, match.y, match.resource_amount)

    # Deplete every target tile heavily using internal future-citizen hook
    depleted_levels = {}
    for res_type, (x, y, orig_amt) in targets.items():
        harvested = engine.consume_resource(x, y, orig_amt - 5)
        assert harvested == orig_amt - 5
        depleted_levels[res_type] = 5

    # Step through 180 ticks (half a year across changing seasons)
    for _ in range(180):
        engine.control("step")

    after = engine.get_active_state()
    assert after is not None
    tile_map = {(t.x, t.y): t for t in after.tiles}

    # All renewable resources regenerated above their depleted level of 5 and never exceeded capacity
    for res_type in RENEWABLE_RESOURCE_TYPES:
        x, y, orig_cap = targets[res_type]
        t = tile_map[(x, y)]
        assert t.resource_amount > depleted_levels[res_type], f"Expected {res_type} to regenerate"
        assert t.resource_amount <= orig_cap

    # All non-renewable resources remained strictly at their depleted level of 5
    for res_type in NONRENEWABLE_RESOURCE_TYPES:
        x, y, _ = targets[res_type]
        t = tile_map[(x, y)]
        assert t.resource_amount == depleted_levels[res_type], (
            f"Non-renewable {res_type} must not regenerate on ordinary timescales"
        )

    # Global bounds check across all 4,096 tiles
    for tile in after.tiles:
        cap = tile.max_resource_amount if tile.max_resource_amount is not None else 0
        assert 0 <= tile.resource_amount <= cap


def test_regeneration_responds_to_environmental_conditions() -> None:
    world = generate_world(seed="ENV-RESPONSE-01")
    climate = ClimateSystem(seed=world.seed, width=world.width, height=world.height)
    eco = EcologySystem(seed=world.seed, height=world.height)

    # Create two identical depleted grain tiles in favorable warm/moist vs harsh freezing conditions
    warm_tile = TileData(
        x=10,
        y=30,
        biome="plains",
        elevation=0.45,
        moisture=0.65,
        temperature=0.62,
        base_moisture=0.65,
        base_temperature=0.62,
        aridity=0.35,
        resource_type="grain",
        resource_amount=5,
        max_resource_amount=90,
    )
    cold_tile = TileData(
        x=10,
        y=2,
        biome="plains",
        elevation=0.70,
        moisture=0.25,
        temperature=0.14,
        base_moisture=0.25,
        base_temperature=0.14,
        aridity=0.75,
        seasonal_condition="freezing",
        resource_type="grain",
        resource_amount=5,
        max_resource_amount=90,
    )

    for tick in range(1, 35):
        eco.step_ecology([warm_tile, cold_tile], tick=tick)

    assert warm_tile.resource_amount > cold_tile.resource_amount + 10
    assert cold_tile.resource_amount >= 0
    assert warm_tile.resource_amount <= 90
    assert climate is not None
