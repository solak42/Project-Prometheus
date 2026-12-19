"""Tests for v0.3 data-driven SpeciesRegistry, ManaSystem, FreshwaterSystem, and v0.1 hash preservation."""

import json
from pathlib import Path

from app.simulation.freshwater import FreshwaterSystem, consume_tile_freshwater
from app.simulation.mana import ManaSystem
from app.simulation.species import SpeciesRegistry
from app.simulation.world_gen import generate_world


def test_species_registry_lifespans_and_extensibility(tmp_path: Path) -> None:
    registry = SpeciesRegistry()
    all_species = registry.list_all()
    assert len(all_species) == 6

    expected_lifespans = {
        "human": 80,
        "elf": 800,
        "dwarf": 350,
        "beastfolk": 120,
        "dragonkin": 600,
        "demon": 1000,
    }
    for sid, expected_years in expected_lifespans.items():
        cfg = registry.get(sid)
        assert cfg.average_lifespan_years == expected_years
        # No species has an intelligence penalty
        assert cfg.attribute_modifiers.get("INT", 0) >= 0

    # Natural civilization theme filters cleanly to human
    nat = registry.list_all(theme="natural_civilization")
    assert [s.id for s in nat] == ["human"]

    # Custom species can be added via JSON without touching simulation code
    custom_file = tmp_path / "custom_species.json"
    raw = json.loads(registry.registry_path.read_text(encoding="utf-8"))
    raw["species"].append(
        {
            **raw["species"][0],
            "id": "celestial_test",
            "name": "Celestial Test",
            "average_lifespan_years": 500,
        }
    )
    custom_file.write_text(json.dumps(raw), encoding="utf-8")
    custom_reg = SpeciesRegistry(registry_path=custom_file)
    assert len(custom_reg.list_all()) == 7
    assert custom_reg.get("celestial_test").average_lifespan_years == 500


def test_mana_determinism_and_v01_world_hash_preservation() -> None:
    w1 = generate_world(seed="PROMETHEUS-001")
    w2 = generate_world(seed="PROMETHEUS-001")

    # Original v0.1/v0.2 terrain fingerprint for PROMETHEUS-001 must remain 100% unchanged!
    assert w1.world_hash == "24b0e54cdbe9360a1054f717708eaa846f947309848a51fbe6bc3424d6d08a12"
    assert w1.world_hash == w2.world_hash

    mana1 = [t.mana_concentration for t in w1.tiles]
    mana2 = [t.mana_concentration for t in w2.tiles]
    assert mana1 == mana2
    assert min(mana1) >= 0.0 and max(mana1) <= 1.0
    assert max(mana1) - min(mana1) > 0.45

    w_other = generate_world(seed="MANA-DIFFERENT-99")
    assert [t.mana_concentration for t in w_other.tiles] != mana1


def test_freshwater_ocean_vs_lake_springs_and_consumption() -> None:
    w = generate_world(seed="PROMETHEUS-001")
    saltwater = [t for t in w.tiles if t.water_kind == "saltwater"]
    lakes = [t for t in w.tiles if t.water_kind == "lake"]
    springs = [t for t in w.tiles if t.water_kind == "spring"]
    oases = [t for t in w.tiles if t.water_kind == "oasis"]

    assert len(saltwater) > 0
    assert len(lakes) > 0
    assert len(springs) > 0
    assert len(oases) > 0

    # Saltwater ocean is strictly undrinkable
    ocean_tile = saltwater[0]
    assert ocean_tile.freshwater_amount == 0
    assert consume_tile_freshwater(ocean_tile, 5) == 0

    # Spring is drinkable, bounded, and recharges seasonally
    spring_tile = springs[0]
    orig = spring_tile.freshwater_amount
    taken = consume_tile_freshwater(spring_tile, orig - 3)
    assert taken == orig - 3
    assert spring_tile.freshwater_amount == 3
    assert consume_tile_freshwater(spring_tile, 99) == 3
    assert spring_tile.freshwater_amount == 0

    fw = FreshwaterSystem(seed=w.seed, width=w.width, height=w.height)
    for tick in range(1, 35):
        fw.step_freshwater([spring_tile], tick=tick)
    assert spring_tile.freshwater_amount > 0
    assert spring_tile.freshwater_amount <= spring_tile.max_freshwater_amount
    assert ManaSystem is not None
