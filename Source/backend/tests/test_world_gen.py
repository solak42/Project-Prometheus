"""Tests for 64x64 world geometry, biome coverage, and biome-resource invariants."""

from app.simulation.world_gen import ALL_BIOMES, generate_world

ALLOWED_RESOURCES_BY_BIOME = {
    "water": {"none", "fish"},
    "plains": {"none", "grain", "clay"},
    "forest": {"none", "timber", "forage"},
    "desert": {"none", "stone", "minerals"},
    "mountain": {"none", "stone", "ore"},
}


def test_world_dimensions_and_tile_coordinates() -> None:
    world = generate_world(seed="PROMETHEUS-GEO-01")
    assert world.width == 64
    assert world.height == 64
    assert len(world.tiles) == 4096

    coords = [(t.x, t.y) for t in world.tiles]
    expected = [(x, y) for y in range(64) for x in range(64)]
    assert coords == expected


def test_all_five_biomes_and_valid_ranges() -> None:
    world = generate_world(seed="PROMETHEUS-GEO-01")

    for biome in ALL_BIOMES:
        assert world.summary.biome_counts[biome] > 0, f"Expected biome '{biome}' to be present"

    for tile in world.tiles:
        assert 0.0 <= tile.elevation <= 1.0
        assert 0.0 <= tile.moisture <= 1.0
        assert 0.0 <= tile.temperature <= 1.0
        assert tile.resource_type in ALLOWED_RESOURCES_BY_BIOME[tile.biome]
        if tile.resource_type == "none":
            assert tile.resource_amount == 0
        else:
            assert 1 <= tile.resource_amount <= 100


def test_summary_totals_match_tile_data() -> None:
    world = generate_world(seed="SUMMARY-CHECK-99")
    assert world.summary.total_tiles == 4096
    assert world.summary.land_tiles + world.summary.water_tiles == 4096
    assert sum(world.summary.biome_counts.values()) == 4096


def test_multi_seed_biome_generation_diversity() -> None:
    """Verify 25 distinct seeds generate valid worlds with diverse multi-biome geography."""
    desert_present_count = 0
    for idx in range(1, 26):
        world = generate_world(seed=f"MULTI-SEED-{idx:03d}")
        assert len(world.tiles) == 4096
        assert world.summary.biome_counts["water"] > 0
        assert world.summary.biome_counts["plains"] > 0
        assert world.summary.biome_counts["forest"] > 0
        assert world.summary.biome_counts["mountain"] > 0
        if world.summary.biome_counts["desert"] > 0:
            desert_present_count += 1
    # Virtually all worlds should naturally feature all 5 biomes including desert
    assert desert_present_count >= 20

