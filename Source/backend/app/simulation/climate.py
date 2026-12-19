"""Optimized deterministic hemisphere-aware seasonal climate system (v0.4)."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from app.core.config import DAYS_PER_SEASON, DAYS_PER_YEAR, OPPOSITE_SEASON, SEASONS
from app.models.schemas import (
    ClimateTelemetry,
    NONRENEWABLE_RESOURCE_TYPES,
    RENEWABLE_RESOURCE_TYPES,
    SeasonalConditionType,
    SeasonType,
    TileData,
)
from app.simulation.rng import SeededRNG


def clamp01(value: float) -> float:
    if value <= 0.0:
        return 0.0
    if value >= 1.0:
        return 1.0
    return value


def seasons_for_tick(tick: int) -> Tuple[int, SeasonType, SeasonType, int, int]:
    year = (tick // DAYS_PER_YEAR) + 1
    day_of_year_zero = tick % DAYS_PER_YEAR
    season_idx = day_of_year_zero // DAYS_PER_SEASON
    north_season: SeasonType = SEASONS[season_idx]
    south_season: SeasonType = OPPOSITE_SEASON[north_season]  # type: ignore[assignment]
    day_in_season = (day_of_year_zero % DAYS_PER_SEASON) + 1
    return year, north_season, south_season, day_in_season, day_of_year_zero + 1


def solar_phase_for_tick(tick: int) -> float:
    day_of_year = tick % DAYS_PER_YEAR
    return math.sin(2.0 * math.pi * (day_of_year - 45.0) / float(DAYS_PER_YEAR))


def moisture_phase_for_tick(tick: int) -> float:
    day_of_year = tick % DAYS_PER_YEAR
    return math.sin(2.0 * math.pi * (day_of_year - 10.0) / float(DAYS_PER_YEAR))


def signed_latitude(y: int, height: int) -> float:
    if height <= 1:
        return 0.0
    return 1.0 - (2.0 * float(y) / float(height - 1))


def compute_aridity(biome: str, temperature: float, moisture: float) -> float:
    if biome == "water":
        return 0.0
    raw = (1.0 - moisture) * 0.72 + temperature * 0.28
    if raw <= 0.0:
        return 0.0
    if raw >= 1.0:
        return 1.0
    return round(raw, 4)


def classify_seasonal_condition(
    biome: str, temperature: float, moisture: float, aridity: float
) -> SeasonalConditionType:
    if biome == "water":
        return "marine_ice" if temperature < 0.22 else "marine"
    if temperature < 0.20:
        return "freezing"
    if temperature < 0.32:
        return "frost"
    if aridity >= 0.72 and temperature >= 0.68:
        return "arid_heat"
    if aridity >= 0.64:
        return "arid"
    if moisture >= 0.58 and 0.36 <= temperature <= 0.76:
        return "lush"
    return "temperate"


class ClimateSystem:
    """Applies deterministic seasonal temperature, moisture, and aridity with precomputed row tables."""

    def __init__(self, seed: str, width: int, height: int) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        # Precompute per-row constants: (abs_lat, equator_damping, hemi_sign, eq_monsoon_scale, annual_t_scale)
        self._row_factors: List[Tuple[float, float, float, float, float]] = []
        for y in range(height):
            lat = signed_latitude(y, height)
            abs_lat = abs(lat)
            self._row_factors.append(
                (
                    abs_lat,
                    abs_lat ** 1.15,
                    1.0 if lat >= 0.0 else -1.0,
                    0.03 * (1.0 - abs_lat),
                    0.4 + 0.6 * abs_lat,
                )
            )
        self._year_anomalies: Dict[int, Tuple[float, float]] = {}

    def _annual_anomaly(self, year: int) -> Tuple[float, float]:
        cached = self._year_anomalies.get(year)
        if cached is not None:
            return cached
        rng = SeededRNG(self.seed, stream_name=f"climate_year_{year}")
        result = (rng.uniform(-0.025, 0.025), rng.uniform(-0.035, 0.035))
        self._year_anomalies[year] = result
        return result

    def apply_climate(self, tiles: List[TileData], tick: int) -> None:
        year = (tick // DAYS_PER_YEAR) + 1
        day_of_year = tick % DAYS_PER_YEAR
        solar = math.sin(2.0 * math.pi * (day_of_year - 45.0) / float(DAYS_PER_YEAR))
        precip = math.sin(2.0 * math.pi * (day_of_year - 10.0) / float(DAYS_PER_YEAR))
        monsoon_cos = math.cos(2.0 * math.pi * day_of_year / float(DAYS_PER_YEAR))
        annual_temp_bias, annual_moist_bias = self._annual_anomaly(year)

        # Precompute row-level seasonal constants once per tick (64 rows instead of 4096 trig evaluations)
        row_temp_delta = [0.0] * self.height
        row_alpine_mult = [0.0] * self.height
        row_annual_t = [0.0] * self.height
        row_moist_base = [0.0] * self.height

        for y, (abs_lat, eq_damp, hemi_sign, eq_monsoon_scale, ann_t_scale) in enumerate(self._row_factors):
            local_solar = hemi_sign * solar
            row_temp_delta[y] = 0.25 * eq_damp * local_solar
            neg_solar = -local_solar
            row_alpine_mult[y] = (-0.055 * neg_solar * (0.35 + 0.65 * abs_lat)) if neg_solar > 0.0 else 0.0
            row_annual_t[y] = annual_temp_bias * ann_t_scale
            row_moist_base[y] = (
                0.11 * eq_damp * (hemi_sign * precip)
                + eq_monsoon_scale * monsoon_cos
                + annual_moist_bias
            )

        for tile in tiles:
            y = tile.y
            biome = tile.biome
            base_t = tile.base_temperature if tile.base_temperature is not None else tile.temperature
            base_m = tile.base_moisture if tile.base_moisture is not None else tile.moisture

            t_delta = row_temp_delta[y] + row_alpine_mult[y] * tile.elevation
            if biome == "water":
                live_t = base_t + t_delta * 0.72 + row_annual_t[y]
            else:
                live_t = base_t + t_delta + row_annual_t[y]
            if live_t <= 0.0:
                live_t = 0.0
            elif live_t >= 1.0:
                live_t = 1.0

            if biome == "water":
                live_m = base_m if base_m > 0.85 else 0.85
                if live_m > 1.0:
                    live_m = 1.0
                arid = 0.0
                cond: SeasonalConditionType = "marine_ice" if live_t < 0.22 else "marine"
            else:
                evap = 0.05 * (live_t - base_t) if live_t > base_t else 0.0
                live_m = base_m + row_moist_base[y] - evap
                if live_m <= 0.0:
                    live_m = 0.0
                elif live_m >= 1.0:
                    live_m = 1.0
                arid_raw = (1.0 - live_m) * 0.72 + live_t * 0.28
                arid = 0.0 if arid_raw <= 0.0 else (1.0 if arid_raw >= 1.0 else round(arid_raw, 4))
                if live_t < 0.20:
                    cond = "freezing"
                elif live_t < 0.32:
                    cond = "frost"
                elif arid >= 0.72 and live_t >= 0.68:
                    cond = "arid_heat"
                elif arid >= 0.64:
                    cond = "arid"
                elif live_m >= 0.58 and 0.36 <= live_t <= 0.76:
                    cond = "lush"
                else:
                    cond = "temperate"

            tile.temperature = round(live_t, 4)
            tile.moisture = round(live_m, 4)
            tile.aridity = arid
            tile.seasonal_condition = cond


def compute_climate_telemetry(tiles: List[TileData], height: int) -> ClimateTelemetry:
    if not tiles:
        return ClimateTelemetry(
            mean_temperature=0.0,
            north_temperature=0.0,
            equator_temperature=0.0,
            south_temperature=0.0,
            mean_moisture=0.0,
            mean_aridity=0.0,
            mean_fertility=0.0,
            freezing_tiles=0,
            arid_tiles=0,
            lush_tiles=0,
            renewable_total=0,
            renewable_capacity=0,
            renewable_ratio=1.0,
            nonrenewable_total=0,
            nonrenewable_capacity=0,
            nonrenewable_ratio=1.0,
        )

    total = len(tiles)
    temp_sum = 0.0
    moist_sum = 0.0
    aridity_sum = 0.0
    land_count = 0
    fertility_sum = 0.0
    mana_sum = 0.0
    freshwater_tiles = 0
    freshwater_total = 0

    north_sum = 0.0
    north_count = 0
    eq_sum = 0.0
    eq_count = 0
    south_sum = 0.0
    south_count = 0

    freezing_tiles = 0
    arid_tiles = 0
    lush_tiles = 0
    ren_total = 0
    ren_cap = 0
    nonren_total = 0
    nonren_cap = 0

    lat_band = [
        1 if signed_latitude(y, height) > 0.25 else (-1 if signed_latitude(y, height) < -0.25 else 0)
        for y in range(height)
    ]

    for tile in tiles:
        t_val = tile.temperature
        temp_sum += t_val
        moist_sum += tile.moisture
        fertility_sum += tile.fertility
        mana_sum += tile.mana_concentration
        if tile.water_kind != "saltwater" and tile.max_freshwater_amount > 0:
            freshwater_tiles += 1
            freshwater_total += tile.freshwater_amount
        if tile.biome != "water":
            aridity_sum += tile.aridity
            land_count += 1

        band = lat_band[tile.y]
        if band == 1:
            north_sum += t_val
            north_count += 1
        elif band == -1:
            south_sum += t_val
            south_count += 1
        else:
            eq_sum += t_val
            eq_count += 1

        sc = tile.seasonal_condition
        if sc == "freezing" or sc == "marine_ice":
            freezing_tiles += 1
        elif sc == "arid" or sc == "arid_heat":
            arid_tiles += 1
        elif sc == "lush":
            lush_tiles += 1

        res = tile.resource_type
        if res != "none":
            cap = tile.max_resource_amount if tile.max_resource_amount is not None else tile.resource_amount
            if res in RENEWABLE_RESOURCE_TYPES:
                ren_total += tile.resource_amount
                ren_cap += cap
            elif res in NONRENEWABLE_RESOURCE_TYPES:
                nonren_total += tile.resource_amount
                nonren_cap += cap

    return ClimateTelemetry(
        mean_temperature=round(temp_sum / total, 4),
        north_temperature=round(north_sum / north_count, 4) if north_count else 0.0,
        equator_temperature=round(eq_sum / eq_count, 4) if eq_count else 0.0,
        south_temperature=round(south_sum / south_count, 4) if south_count else 0.0,
        mean_moisture=round(moist_sum / total, 4),
        mean_aridity=round(aridity_sum / land_count, 4) if land_count else 0.0,
        mean_fertility=round(fertility_sum / total, 4),
        mean_mana=round(mana_sum / total, 4),
        freshwater_tiles=freshwater_tiles,
        freshwater_total=freshwater_total,
        freezing_tiles=freezing_tiles,
        arid_tiles=arid_tiles,
        lush_tiles=lush_tiles,
        renewable_total=ren_total,
        renewable_capacity=ren_cap,
        renewable_ratio=round((ren_total / ren_cap), 4) if ren_cap > 0 else 1.0,
        nonrenewable_total=nonren_total,
        nonrenewable_capacity=nonren_cap,
        nonrenewable_ratio=round((nonren_total / nonren_cap), 4) if nonren_cap > 0 else 1.0,
    )
