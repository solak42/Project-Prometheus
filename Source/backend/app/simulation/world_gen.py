"""Deterministic 64x64 procedural world generator for Project Prometheus."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

from app.core.config import CONTINENTAL_NOISE_SCALE, WORLD_HEIGHT, WORLD_WIDTH
from app.models.schemas import (
    BiomeType,
    RENEWABLE_RESOURCE_TYPES,
    ResourceType,
    TileData,
    WorldSummary,
)
from app.simulation.climate import classify_seasonal_condition, compute_aridity
from app.simulation.ecology import compute_tile_fertility
from app.simulation.freshwater import FreshwaterSystem
from app.simulation.mana import ManaSystem
from app.simulation.noise import Noise2D
from app.simulation.rng import SeededRNG, normalize_seed

ALL_BIOMES: Tuple[BiomeType, ...] = ("water", "plains", "forest", "desert", "mountain")
ALL_RESOURCES: Tuple[ResourceType, ...] = (
    "fish",
    "grain",
    "clay",
    "timber",
    "forage",
    "stone",
    "minerals",
    "ore",
)

# (resource_type, cumulative_probability, min_amount, max_amount)
_BIOME_RESOURCE_TABLES: Dict[BiomeType, Tuple[Tuple[ResourceType, float, int, int], ...]] = {
    "water": (
        ("fish", 0.42, 20, 85),
    ),
    "plains": (
        ("grain", 0.48, 30, 95),
        ("clay", 0.62, 25, 80),
    ),
    "forest": (
        ("timber", 0.58, 35, 100),
        ("forage", 0.78, 25, 85),
    ),
    "desert": (
        ("stone", 0.18, 20, 70),
        ("minerals", 0.32, 15, 75),
    ),
    "mountain": (
        ("stone", 0.42, 40, 100),
        ("ore", 0.76, 35, 100),
    ),
}


@dataclass(frozen=True)
class GeneratedWorld:
    seed: str
    width: int
    height: int
    tiles: List[TileData]
    summary: WorldSummary
    world_hash: str


def _normalize_grid(values: List[float]) -> List[float]:
    low = min(values)
    high = max(values)
    span = high - low
    if span <= 1e-12:
        return [0.5 for _ in values]
    return [(v - low) / span for v in values]


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    if value < low:
        return low
    if value > high:
        return high
    return value


def _classify_biome(elevation: float, moisture: float, temperature: float) -> BiomeType:
    if elevation < 0.34:
        return "water"
    if elevation >= 0.76:
        return "mountain"
    if moisture < 0.35 and temperature >= 0.44:
        return "desert"
    if moisture >= 0.55:
        return "forest"
    return "plains"


def _roll_resource(biome: BiomeType, rng: SeededRNG) -> Tuple[ResourceType, int]:
    roll = rng.random()
    for resource_type, threshold, min_amt, max_amt in _BIOME_RESOURCE_TABLES[biome]:
        if roll < threshold:
            return resource_type, rng.randint(min_amt, max_amt)
    return "none", 0


def compute_world_hash(width: int, height: int, tiles: List[TileData]) -> str:
    """
    Compute canonical SHA-256 fingerprint over the permanent genesis terrain matrix.
    Preserves identical hashes with v0.1 worlds by hashing genesis baseline fields.
    """
    hasher = hashlib.sha256()
    hasher.update(f"prometheus-v0.1|{width}x{height}|".encode("utf-8"))
    for tile in tiles:
        base_m = tile.base_moisture if tile.base_moisture is not None else tile.moisture
        base_t = tile.base_temperature if tile.base_temperature is not None else tile.temperature
        cap = tile.max_resource_amount if tile.max_resource_amount is not None else tile.resource_amount
        line = (
            f"{tile.x},{tile.y},{tile.biome},"
            f"{tile.elevation:.4f},{base_m:.4f},{base_t:.4f},"
            f"{tile.resource_type},{cap};"
        )
        hasher.update(line.encode("utf-8"))
    return hasher.hexdigest()


def build_world_summary(tiles: List[TileData]) -> WorldSummary:
    """Aggregate biome coverage and live resource inventories for telemetry."""
    total_tiles = len(tiles)
    biome_counts: Dict[str, int] = {b: 0 for b in ALL_BIOMES}
    resource_counts: Dict[str, int] = {r: 0 for r in ALL_RESOURCES}
    resource_totals: Dict[str, int] = {r: 0 for r in ALL_RESOURCES}

    for tile in tiles:
        biome_counts[tile.biome] = biome_counts.get(tile.biome, 0) + 1
        if tile.resource_type != "none":
            resource_counts[tile.resource_type] = resource_counts.get(tile.resource_type, 0) + 1
            resource_totals[tile.resource_type] = (
                resource_totals.get(tile.resource_type, 0) + tile.resource_amount
            )

    water_tiles = biome_counts["water"]
    land_tiles = total_tiles - water_tiles
    biome_percentages = {
        b: round((count / total_tiles) * 100.0, 2) if total_tiles > 0 else 0.0
        for b, count in biome_counts.items()
    }

    return WorldSummary(
        total_tiles=total_tiles,
        land_tiles=land_tiles,
        water_tiles=water_tiles,
        biome_counts=biome_counts,
        biome_percentages=biome_percentages,
        resource_counts=resource_counts,
        resource_totals=resource_totals,
    )


def generate_world(
    seed: str,
    width: int = WORLD_WIDTH,
    height: int = WORLD_HEIGHT,
) -> GeneratedWorld:
    """Procedurally generate a deterministic tile-based world from a seed."""
    canonical_seed = normalize_seed(seed)
    root_rng = SeededRNG(canonical_seed, stream_name="world_root")

    elev_noise = Noise2D(root_rng.derive("elevation"))
    moist_noise = Noise2D(root_rng.derive("moisture"))
    temp_noise = Noise2D(root_rng.derive("temperature"))
    resource_rng = root_rng.derive("resources")

    raw_elevations: List[float] = []
    raw_moistures: List[float] = []
    raw_temp_noise: List[float] = []

    # Continental noise scaling: 1.0x on 64x64 (100% bit-for-bit legacy compatibility),
    # 1.35x on 128x128, 1.85x on 256x256 for richer multi-continent geography.
    freq_scale = CONTINENTAL_NOISE_SCALE.get(max(width, height), 1.0)
    elev_freq = 3.4 * freq_scale
    moist_freq = 3.8 * freq_scale
    temp_freq = 2.5 * freq_scale

    for y in range(height):
        ny = y / height
        dy = (ny - 0.5) * 2.0
        for x in range(width):
            nx = x / width
            dx = (nx - 0.5) * 2.0
            radial_dist = math.sqrt(dx * dx + dy * dy)

            e = elev_noise.fbm(nx * elev_freq, ny * elev_freq, octaves=4, persistence=0.52, lacunarity=2.05)
            e -= 0.16 * (radial_dist ** 2.2)
            raw_elevations.append(e)

            m = moist_noise.fbm(
                nx * moist_freq + 11.3,
                ny * moist_freq + 7.1,
                octaves=4,
                persistence=0.5,
                lacunarity=2.0,
            )
            raw_moistures.append(m)

            tn = temp_noise.fbm(
                nx * temp_freq + 3.7,
                ny * temp_freq + 19.2,
                octaves=3,
                persistence=0.5,
                lacunarity=2.0,
            )
            raw_temp_noise.append(tn)

    norm_elevations = _normalize_grid(raw_elevations)
    norm_moistures = _normalize_grid(raw_moistures)

    tiles: List[TileData] = []
    idx = 0
    for y in range(height):
        ny = y / (height - 1) if height > 1 else 0.5
        latitude_warmth = 1.0 - abs(ny * 2.0 - 1.0)
        for x in range(width):
            elevation = round(norm_elevations[idx], 4)
            moisture = round(norm_moistures[idx], 4)
            temp_val = (
                0.72 * latitude_warmth
                + 0.28
                + 0.22 * raw_temp_noise[idx]
                - 0.28 * elevation
            )
            temperature = round(_clamp(temp_val, 0.0, 1.0), 4)

            biome = _classify_biome(elevation, moisture, temperature)
            resource_type, resource_amount = _roll_resource(biome, resource_rng)
            aridity = compute_aridity(biome, temperature, moisture)
            seasonal_condition = classify_seasonal_condition(biome, temperature, moisture, aridity)

            tile = TileData(
                x=x,
                y=y,
                biome=biome,
                elevation=elevation,
                moisture=moisture,
                temperature=temperature,
                base_moisture=moisture,
                base_temperature=temperature,
                aridity=aridity,
                fertility=0.5,
                seasonal_condition=seasonal_condition,
                resource_type=resource_type,
                resource_amount=resource_amount,
                max_resource_amount=resource_amount,
                resource_renewable=resource_type in RENEWABLE_RESOURCE_TYPES,
            )
            tile.fertility = compute_tile_fertility(tile)
            tiles.append(tile)
            idx += 1

    # v0.3 deterministic mana and freshwater fields (isolated streams; preserves v0.1/v0.2 world_hash)
    ManaSystem(seed=canonical_seed, width=width, height=height).populate_mana_field(tiles)
    FreshwaterSystem(seed=canonical_seed, width=width, height=height).populate_freshwater(tiles)

    summary = build_world_summary(tiles)
    world_hash = compute_world_hash(width, height, tiles)

    return GeneratedWorld(
        seed=canonical_seed,
        width=width,
        height=height,
        tiles=tiles,
        summary=summary,
        world_hash=world_hash,
    )
