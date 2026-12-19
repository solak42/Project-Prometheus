"""Optimized deterministic freshwater distribution with pre-indexed active sources (v0.4)."""

from __future__ import annotations

from collections import deque
from typing import List, Optional, Set, Tuple

from app.core.config import (
    FRESHWATER_DESERT_OASIS_CHANCE,
    FRESHWATER_MOIST_LAND_CHANCE,
    FRESHWATER_MOIST_THRESHOLD,
)
from app.models.schemas import TileData
from app.simulation.rng import FastRNG, SeededRNG, derive_int_seed


def consume_tile_freshwater(tile: TileData, requested_amount: int) -> int:
    if requested_amount <= 0 or tile.water_kind == "saltwater" or tile.freshwater_amount <= 0:
        return 0
    actual = min(int(requested_amount), tile.freshwater_amount)
    tile.freshwater_amount = max(0, tile.freshwater_amount - actual)
    return actual


class FreshwaterSystem:
    """Manages saltwater vs inland lake classification and pre-indexed spring/oasis regeneration."""

    def __init__(
        self,
        seed: str,
        width: int,
        height: int,
        moist_land_chance: float = FRESHWATER_MOIST_LAND_CHANCE,
        desert_oasis_chance: float = FRESHWATER_DESERT_OASIS_CHANCE,
        moist_threshold: float = FRESHWATER_MOIST_THRESHOLD,
    ) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        self.moist_land_chance = moist_land_chance
        self.desert_oasis_chance = desert_oasis_chance
        self.moist_threshold = moist_threshold
        self._base_seed_int = derive_int_seed(seed, "freshwater_v04_base")
        self._active_indices: Optional[List[int]] = None
        self._indexed_count: int = 0

    def _ensure_index(self, tiles: List[TileData]) -> List[int]:
        if self._active_indices is not None and self._indexed_count == len(tiles):
            return self._active_indices
        indices = [
            idx
            for idx, t in enumerate(tiles)
            if t.max_freshwater_amount > 0 and t.water_kind not in ("land", "saltwater")
        ]
        self._active_indices = indices
        self._indexed_count = len(tiles)
        return indices

    def populate_freshwater(self, tiles: List[TileData]) -> None:
        water_coords: Set[Tuple[int, int]] = {(t.x, t.y) for t in tiles if t.biome == "water"}
        edge_water = {
            (x, y)
            for (x, y) in water_coords
            if x == 0 or y == 0 or x == self.width - 1 or y == self.height - 1
        }

        ocean_coords: Set[Tuple[int, int]] = set(edge_water)
        queue: deque[Tuple[int, int]] = deque(edge_water)
        while queue:
            cx, cy = queue.popleft()
            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if (nx, ny) in water_coords and (nx, ny) not in ocean_coords:
                    ocean_coords.add((nx, ny))
                    queue.append((nx, ny))

        # Preserve exact v0.3 stream so freshwater placements remain deterministic across v0.3->v0.4
        fw_rng = SeededRNG(self.seed, stream_name="freshwater_v03")

        for tile in tiles:
            coord = (tile.x, tile.y)
            if tile.biome == "water":
                if coord in ocean_coords:
                    tile.water_kind = "saltwater"
                    tile.freshwater_amount = 0
                    tile.max_freshwater_amount = 0
                else:
                    tile.water_kind = "lake"
                    tile.freshwater_amount = 100
                    tile.max_freshwater_amount = 100
                continue

            base_m = tile.base_moisture if tile.base_moisture is not None else tile.moisture
            roll = fw_rng.random()

            if tile.biome == "desert":
                if roll < self.desert_oasis_chance:
                    cap = fw_rng.randint(35, 65)
                    tile.water_kind = "oasis"
                    tile.freshwater_amount = cap
                    tile.max_freshwater_amount = cap
                else:
                    tile.water_kind = "land"
                    tile.freshwater_amount = 0
                    tile.max_freshwater_amount = 0
            else:
                elev_bonus = 0.05 if (tile.biome == "mountain" and tile.elevation < 0.86) else 0.0
                if base_m >= self.moist_threshold and roll < (self.moist_land_chance + elev_bonus):
                    cap = fw_rng.randint(45, 85)
                    tile.water_kind = "spring"
                    tile.freshwater_amount = cap
                    tile.max_freshwater_amount = cap
                else:
                    tile.water_kind = "land"
                    tile.freshwater_amount = 0
                    tile.max_freshwater_amount = 0

        self._active_indices = None
        self._ensure_index(tiles)

    def step_freshwater(
        self,
        tiles: List[TileData],
        tick: int,
        dirty_tiles: Optional[Set[int]] = None,
    ) -> None:
        """Seasonally recharge ONLY pre-indexed freshwater sources (~628 tiles vs 4,096)."""
        rng = FastRNG.mix(self._base_seed_int, tick)
        active_indices = self._ensure_index(tiles)

        for idx in active_indices:
            tile = tiles[idx]
            cap = tile.max_freshwater_amount
            current = tile.freshwater_amount
            if current < 0:
                current = 0
            elif current > cap:
                current = cap

            wk = tile.water_kind
            if wk == "lake":
                rate = 0.8 if tile.seasonal_condition == "marine_ice" else 3.0
                target = cap
            elif wk == "oasis":
                target = max(12, int(round(cap * (0.72 if tile.seasonal_condition == "arid_heat" else 1.0))))
                rate = 0.45 + 0.55 * tile.moisture
            else:
                season_mult = 0.65 if tile.seasonal_condition in ("freezing", "arid_heat") else 1.0
                target = min(cap, max(15, int(round(cap * season_mult * (0.65 + 0.45 * tile.moisture)))))
                rate = 0.7 + 1.6 * tile.moisture

            new_val = current
            if current < target:
                whole = int(rate)
                frac = rate - whole
                delta = whole + (1 if rng.random() < frac else 0)
                new_val = min(target, current + delta)
            elif current > target and rng.random() < 0.18:
                new_val = max(target, current - 1)

            if new_val != tile.freshwater_amount:
                tile.freshwater_amount = new_val
                if dirty_tiles is not None:
                    dirty_tiles.add(idx)
