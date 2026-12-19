"""Tests for v0.2 hemisphere seasons, equatorial stability, elevation, and full-year determinism."""

from pathlib import Path

from app.simulation.climate import ClimateSystem, compute_climate_telemetry, seasons_for_tick
from app.simulation.engine import SimulationEngine
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_opposite_hemisphere_seasons_calendar() -> None:
    expected = [
        (0, "Spring", "Autumn"),
        (90, "Summer", "Winter"),
        (180, "Autumn", "Spring"),
        (270, "Winter", "Summer"),
        (360, "Spring", "Autumn"),
    ]
    for tick, exp_north, exp_south in expected:
        _, north, south, _, _ = seasons_for_tick(tick)
        assert north == exp_north
        assert south == exp_south


def test_opposite_hemisphere_temperatures_and_equatorial_stability() -> None:
    world = generate_world(seed="CLIMATE-HEMI-01")
    climate = ClimateSystem(seed=world.seed, width=world.width, height=world.height)
    original_biomes = [t.biome for t in world.tiles]

    # Mid-Northern Summer / Mid-Southern Winter (day 135)
    climate.apply_climate(world.tiles, tick=135)
    summer_telemetry = compute_climate_telemetry(world.tiles, world.height)

    # Mid-Northern Winter / Mid-Southern Summer (day 315)
    climate.apply_climate(world.tiles, tick=315)
    winter_telemetry = compute_climate_telemetry(world.tiles, world.height)

    # Opposite hemisphere thermal behavior
    assert summer_telemetry.north_temperature > winter_telemetry.north_temperature + 0.15
    assert winter_telemetry.south_temperature > summer_telemetry.south_temperature + 0.15

    # Equatorial climate remains much more stable than temperate/polar hemispheres
    eq_swing = abs(summer_telemetry.equator_temperature - winter_telemetry.equator_temperature)
    north_swing = abs(summer_telemetry.north_temperature - winter_telemetry.north_temperature)
    south_swing = abs(summer_telemetry.south_temperature - winter_telemetry.south_temperature)
    assert eq_swing < 0.04
    assert eq_swing < north_swing * 0.25
    assert eq_swing < south_swing * 0.25

    # Equatorial tiles still vary locally by elevation/terrain
    eq_tiles = [t for t in world.tiles if 29 <= t.y <= 34]
    eq_temps = [t.temperature for t in eq_tiles]
    assert max(eq_temps) - min(eq_temps) > 0.10

    # Permanent biomes never mutate due to seasonal climate
    assert [t.biome for t in world.tiles] == original_biomes

    # All climate values stay strictly clamped within [0.0, 1.0]
    for tile in world.tiles:
        assert 0.0 <= tile.temperature <= 1.0
        assert 0.0 <= tile.moisture <= 1.0
        assert 0.0 <= tile.aridity <= 1.0
        assert 0.0 <= tile.fertility <= 1.0


def test_elevation_cooling_effect() -> None:
    world = generate_world(seed="ELEVATION-COOL-01")
    climate = ClimateSystem(seed=world.seed, width=world.width, height=world.height)

    # Compare lowland plains vs mountain peaks at matching latitude rows so hemisphere season is held constant
    for tick in (45, 135, 315):
        climate.apply_climate(world.tiles, tick=tick)
        row_diffs = []
        for y in range(world.height):
            row = [t for t in world.tiles if t.y == y]
            lowlands = [t.temperature for t in row if t.biome == "plains" and t.elevation < 0.50]
            peaks = [t.temperature for t in row if t.biome == "mountain" and t.elevation >= 0.80]
            if lowlands and peaks:
                row_diffs.append((sum(lowlands) / len(lowlands)) - (sum(peaks) / len(peaks)))
        assert row_diffs, "Expected latitude rows containing both lowland plains and mountain peaks"
        mean_cooling = sum(row_diffs) / len(row_diffs)
        assert mean_cooling > 0.08, f"Expected elevation cooling > 0.08 at tick {tick}, got {mean_cooling:.4f}"


def test_full_year_360_tick_determinism(tmp_path: Path) -> None:
    db_a = Database(db_path=tmp_path / "det_a.db")
    db_b = Database(db_path=tmp_path / "det_b.db")
    eng_a = SimulationEngine(WorldRepository(db_a))
    eng_b = SimulationEngine(WorldRepository(db_b))

    eng_a.create_world(name="Planet A", seed="YEAR-DET-2026")
    eng_b.create_world(name="Planet B", seed="YEAR-DET-2026")

    for _ in range(360):
        eng_a.control("step")
        eng_b.control("step")

    state_a = eng_a.get_active_state()
    state_b = eng_b.get_active_state()
    assert state_a is not None and state_b is not None
    assert state_a.clock.tick == state_b.clock.tick == 360
    assert state_a.clock.year == state_b.clock.year == 2
    assert state_a.world.world_hash == state_b.world.world_hash
    assert state_a.climate == state_b.climate
    assert state_a.tiles == state_b.tiles
    assert len(state_a.climate_history) == len(state_b.climate_history) == 5  # tick 0, 90, 180, 270, 360
    for pa, pb in zip(state_a.climate_history, state_b.climate_history):
        assert pa.tick == pb.tick
        assert pa.mean_temperature == pb.mean_temperature
        assert pa.mean_moisture == pb.mean_moisture
        assert pa.renewable_total == pb.renewable_total
