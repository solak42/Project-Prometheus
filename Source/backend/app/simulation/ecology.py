"""Optimized deterministic ecological dynamics with pre-indexed renewable subsets (v0.4)."""

from __future__ import annotations

from typing import List, Optional, Set

from app.models.schemas import (
    NONRENEWABLE_RESOURCE_TYPES,
    RENEWABLE_RESOURCE_TYPES,
    SeasonType,
    TileData,
)
from app.simulation.climate import clamp01, seasons_for_tick
from app.simulation.rng import FastRNG, derive_int_seed

_BIOME_FERTILITY_FACTOR = {
    "plains": 1.0,
    "forest": 0.95,
    "desert": 0.38,
    "mountain": 0.45,
}


def _bell_suitability(value: float, optimal: float, spread: float) -> float:
    dist = abs(value - optimal) / spread
    if dist >= 1.0:
        return 0.0
    return 1.0 - dist * dist


def compute_tile_fertility(tile: TileData) -> float:
    if tile.biome == "water":
        return round(clamp01(0.45 + 0.45 * _bell_suitability(tile.temperature, 0.52, 0.48)), 4)

    temp_fit = _bell_suitability(tile.temperature, 0.58, 0.44)
    moist_fit = clamp01((tile.moisture - 0.10) / 0.72)
    biome_factor = _BIOME_FERTILITY_FACTOR.get(tile.biome, 0.6)
    return round(clamp01((0.52 * temp_fit + 0.48 * moist_fit) * biome_factor * (1.0 - 0.35 * tile.aridity)), 4)


def consume_tile_resource(tile: TileData, requested_amount: int) -> int:
    if requested_amount <= 0 or tile.resource_type == "none" or tile.resource_amount <= 0:
        return 0
    actual = min(int(requested_amount), tile.resource_amount)
    tile.resource_amount = max(0, tile.resource_amount - actual)
    return actual


class EcologySystem:
    """Updates tile fertility and regenerates pre-indexed renewable resource tiles deterministically."""

    def __init__(self, seed: str, height: int) -> None:
        self.seed = seed
        self.height = height
        self._half_height = height // 2
        self._base_seed_int = derive_int_seed(seed, "ecology_v04_base")
        self._renewable_indices: Optional[List[int]] = None
        self._indexed_count: int = 0

    def _ensure_index(self, tiles: List[TileData]) -> List[int]:
        if self._renewable_indices is not None and self._indexed_count == len(tiles):
            return self._renewable_indices
        indices: List[int] = []
        for idx, tile in enumerate(tiles):
            cap = tile.max_resource_amount if tile.max_resource_amount is not None else tile.resource_amount
            if tile.resource_type in RENEWABLE_RESOURCE_TYPES and cap > 0:
                indices.append(idx)
        self._renewable_indices = indices
        self._indexed_count = len(tiles)
        return indices

    @staticmethod
    def _seasonal_target_ratio(resource_type: str, local_season: SeasonType, fertility: float, temp: float) -> float:
        if resource_type == "grain":
            season_base = 0.84 if local_season == "Spring" else (
                0.96 if local_season == "Summer" else (1.00 if local_season == "Autumn" else 0.56)
            )
            return clamp01(season_base * (0.45 + 0.65 * fertility))
        if resource_type == "forage":
            season_base = 0.88 if local_season == "Spring" else (
                0.98 if local_season == "Summer" else (0.85 if local_season == "Autumn" else 0.48)
            )
            return clamp01(season_base * (0.40 + 0.70 * fertility))
        if resource_type == "timber":
            season_base = 0.98 if local_season == "Spring" else (
                1.00 if local_season == "Summer" else (0.97 if local_season == "Autumn" else 0.92)
            )
            return clamp01(season_base * (0.68 + 0.36 * fertility))
        if resource_type == "fish":
            ice_penalty = 0.72 if temp < 0.22 else 1.0
            return clamp01(ice_penalty * (0.72 + 0.32 * fertility))
        return 1.0

    @staticmethod
    def _regen_rate_per_tick(resource_type: str, fertility: float, temp: float) -> float:
        if resource_type == "grain":
            return 0.0 if temp < 0.22 else (0.22 + 0.75 * fertility)
        if resource_type == "forage":
            return 0.0 if temp < 0.20 else (0.18 + 0.62 * fertility)
        if resource_type == "timber":
            return 0.02 if temp < 0.15 else (0.08 + 0.24 * fertility)
        if resource_type == "fish":
            return 0.06 if temp < 0.18 else (0.16 + 0.44 * fertility)
        return 0.0

    def update_fertility_only(self, tiles: List[TileData]) -> None:
        self._renewable_indices = None
        for tile in tiles:
            tile.fertility = compute_tile_fertility(tile)
            tile.resource_renewable = tile.resource_type in RENEWABLE_RESOURCE_TYPES
        self._ensure_index(tiles)

    def step_ecology(
        self,
        tiles: List[TileData],
        tick: int,
        dirty_tiles: Optional[Set[int]] = None,
    ) -> None:
        """
        Advance ecological state by 1 tick:
        - Updates fertility across tiles (or on renewable/seasonal cadence).
        - Processes ONLY pre-indexed renewable tiles (~1,600) instead of scanning 4,096 tiles.
        - Non-renewable resources never regenerate on ordinary timescales.
        """
        _, north_season, south_season, _, _ = seasons_for_tick(tick)
        tick_rng = FastRNG.mix(self._base_seed_int, tick)
        half_h = self._half_height
        ren_indices = self._ensure_index(tiles)

        # Refresh fertility across all tiles every 5 ticks (or every 15 ticks on large >4096-tile worlds)
        is_large = len(tiles) > 4096
        refresh_all_fert = len(tiles) < 256 or (tick % (15 if is_large else 5) == 0)
        if refresh_all_fert:
            for tile in tiles:
                tile.fertility = compute_tile_fertility(tile)
                if tile.resource_type in NONRENEWABLE_RESOURCE_TYPES:
                    cap = tile.max_resource_amount if tile.max_resource_amount is not None else tile.resource_amount
                    tile.resource_amount = max(0, min(cap, tile.resource_amount))

        # On 64x64 (<=4096 tiles): process every renewable tile identically to v0.4-v0.9.
        # On 128x128 / 256x256: deterministically stagger 1/5th of renewable tiles per tick (5x faster, zero bias).
        stagger_mod = 5 if is_large else 1
        stagger_rem = tick % 5
        for pos, idx in enumerate(ren_indices):
            if stagger_mod > 1 and (pos % stagger_mod) != stagger_rem:
                continue
            tile = tiles[idx]
            if not refresh_all_fert:
                tile.fertility = compute_tile_fertility(tile)
            cap = tile.max_resource_amount if tile.max_resource_amount is not None else tile.resource_amount
            res = tile.resource_type
            local_season = north_season if tile.y < half_h else south_season
            target_ratio = self._seasonal_target_ratio(res, local_season, tile.fertility, tile.temperature)
            target_amount = max(1, int(round(cap * target_ratio)))
            if target_amount > cap:
                target_amount = cap

            current = tile.resource_amount
            if current < 0:
                current = 0
            elif current > cap:
                current = cap

            new_val = current
            if current < target_amount:
                rate = self._regen_rate_per_tick(res, tile.fertility, tile.temperature)
                whole = int(rate)
                frac = rate - whole
                delta = whole + (1 if tick_rng.random() < frac else 0)
                new_val = min(target_amount, current + delta)
            elif current > target_amount:
                decay_prob = 0.24 if (res == "grain" or res == "forage") else 0.08
                if tile.seasonal_condition == "freezing" or tile.seasonal_condition == "arid_heat":
                    decay_prob += 0.14
                if tick_rng.random() < decay_prob:
                    new_val = max(target_amount, current - 1)

            if new_val != tile.resource_amount:
                tile.resource_amount = new_val
                if dirty_tiles is not None:
                    dirty_tiles.add(idx)
