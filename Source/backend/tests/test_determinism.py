"""Automated tests proving identical seeds generate byte-for-byte identical worlds."""

from app.simulation.rng import SeededRNG, derive_int_seed
from app.simulation.world_gen import generate_world


def test_seed_substream_determinism() -> None:
    assert derive_int_seed("PROMETHEUS-001", "elevation") == derive_int_seed(
        "PROMETHEUS-001", "elevation"
    )
    assert derive_int_seed("PROMETHEUS-001", "elevation") != derive_int_seed(
        "PROMETHEUS-001", "moisture"
    )

    rng_a = SeededRNG("PROMETHEUS-001").derive("resources")
    rng_b = SeededRNG("PROMETHEUS-001").derive("resources")
    seq_a = [rng_a.randint(0, 10000) for _ in range(50)]
    seq_b = [rng_b.randint(0, 10000) for _ in range(50)]
    assert seq_a == seq_b


def test_identical_seeds_generate_identical_worlds() -> None:
    world_a = generate_world(seed="GENESIS-ALPHA-42")
    world_b = generate_world(seed="  GENESIS-ALPHA-42  ")

    assert world_a.seed == world_b.seed == "GENESIS-ALPHA-42"
    assert world_a.world_hash == world_b.world_hash
    assert world_a.summary == world_b.summary
    assert len(world_a.tiles) == len(world_b.tiles) == 64 * 64
    assert world_a.tiles == world_b.tiles


def test_different_seeds_generate_different_worlds() -> None:
    world_a = generate_world(seed="GENESIS-ALPHA-42")
    world_b = generate_world(seed="GENESIS-BETA-43")

    assert world_a.world_hash != world_b.world_hash
    assert world_a.tiles != world_b.tiles
