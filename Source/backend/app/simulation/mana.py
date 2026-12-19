"""Deterministic regional mana field, consumable tile reserves, meditation, and fatigue (v0.7)."""

from __future__ import annotations

from typing import List, Optional, Set, Tuple

from app.core.config import (
    MANA_FATIGUE_DECAY_TICK,
    MANA_FATIGUE_REST_BONUS,
    MANA_TILE_REGEN_RATE,
    MANA_TILE_RESERVE_BASE,
    MANA_TILE_RESERVE_SCALE,
)
from app.models.schemas import CitizenData, SpeciesConfig, TileData
from app.simulation.agriculture import ResourceLedger
from app.simulation.climate import clamp01
from app.simulation.noise import Noise2D
from app.simulation.rng import SeededRNG


def compute_max_tile_mana_reserve(mana_concentration: float) -> float:
    """Derive deterministic tile consumable mana capacity from permanent ambient concentration."""
    return round(MANA_TILE_RESERVE_BASE + max(0.0, min(1.0, mana_concentration)) * MANA_TILE_RESERVE_SCALE, 1)


class ManaSystem:
    """
    Manages deterministic planetary mana concentration, consumable per-tile mana reserves
    (O(D) regeneration on depleted tiles only), citizen mana meditation, fatigue decay,
    and bounded passive recovery.
    """

    def __init__(self, seed: str, width: int, height: int) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        self.depleted_tiles: Set[int] = set()

    def populate_mana_field(self, tiles: List[TileData]) -> None:
        """
        Deterministically compute regional mana_concentration in [0.08, 1.0] from world seed
        and initialize consumable mana_reserve = max_mana_reserve.
        Isolated from terrain PRNG streams so v0.1-v0.6 world_hash stays identical.
        """
        mana_rng = SeededRNG(self.seed, stream_name="mana_field_v03")
        noise = Noise2D(mana_rng)
        pocket_noise = Noise2D(mana_rng.derive("mana_pockets"))

        raw_vals: List[float] = []
        for tile in tiles:
            nx = tile.x / float(self.width)
            ny = tile.y / float(self.height)
            broad = noise.fbm(nx * 3.1 + 5.2, ny * 3.1 + 13.7, octaves=3, persistence=0.55, lacunarity=2.0)
            pockets = pocket_noise.fbm(nx * 6.4 + 21.1, ny * 6.4 + 2.9, octaves=2, persistence=0.5, lacunarity=2.0)
            biome_resonance = {
                "mountain": 0.14,
                "forest": 0.09,
                "water": 0.04,
                "plains": 0.0,
                "desert": 0.05,
            }.get(tile.biome, 0.0)
            raw_vals.append(broad * 0.65 + pockets * 0.35 + biome_resonance)

        low = min(raw_vals) if raw_vals else 0.0
        high = max(raw_vals) if raw_vals else 1.0
        span = high - low

        self.depleted_tiles.clear()
        for tile, raw in zip(tiles, raw_vals):
            norm = (raw - low) / span if span > 1e-12 else 0.5
            shaped = clamp01(0.08 + 0.92 * (norm ** 1.12))
            tile.mana_concentration = round(shaped, 4)
            cap = compute_max_tile_mana_reserve(tile.mana_concentration)
            tile.max_mana_reserve = cap
            tile.mana_reserve = cap

    def sync_depleted_tiles(self, tiles: List[TileData]) -> None:
        """Rebuild the O(D) depleted mana tile index after loading a saved world."""
        self.depleted_tiles.clear()
        for idx, tile in enumerate(tiles):
            cap = tile.max_mana_reserve if tile.max_mana_reserve is not None else compute_max_tile_mana_reserve(tile.mana_concentration)
            tile.max_mana_reserve = cap
            if tile.mana_reserve is None:
                tile.mana_reserve = cap
            elif tile.mana_reserve < cap - 1e-6:
                self.depleted_tiles.add(idx)

    def draw_tile_mana(
        self,
        tile: TileData,
        requested: float,
        tile_idx: Optional[int] = None,
        ledger: Optional[ResourceLedger] = None,
    ) -> float:
        """
        Strictly conserved withdrawal from a tile's consumable mana_reserve.
        Never produces negative reserve values or returns more mana than actually exists.
        """
        if requested <= 0.0:
            return 0.0
        cap = tile.max_mana_reserve if tile.max_mana_reserve is not None else compute_max_tile_mana_reserve(tile.mana_concentration)
        tile.max_mana_reserve = cap
        avail = tile.mana_reserve if tile.mana_reserve is not None else cap
        if avail <= 1e-6:
            tile.mana_reserve = 0.0
            return 0.0
        drawn = round(min(avail, requested), 3)
        tile.mana_reserve = round(max(0.0, avail - drawn), 3)
        if tile_idx is not None and tile.mana_reserve < cap - 1e-6:
            self.depleted_tiles.add(tile_idx)
        if ledger is not None and drawn > 0.0:
            ledger.mana_drawn_from_tiles = round(ledger.mana_drawn_from_tiles + drawn, 3)
        return drawn

    def step_tile_mana_regeneration(self, tiles: List[TileData], dirty_tiles: Set[int]) -> None:
        """
        O(D) ambient mana replenishment on depleted tiles only (zero work when no tile is depleted).
        Regeneration scales with permanent mana_concentration and caps strictly at max_mana_reserve.
        """
        if not self.depleted_tiles:
            return
        restored: List[int] = []
        for idx in sorted(self.depleted_tiles):
            tile = tiles[idx]
            cap = tile.max_mana_reserve if tile.max_mana_reserve is not None else compute_max_tile_mana_reserve(tile.mana_concentration)
            cur = tile.mana_reserve if tile.mana_reserve is not None else cap
            if cur >= cap - 1e-6:
                tile.mana_reserve = cap
                restored.append(idx)
                continue
            # Higher permanent concentration replenishes faster, bounded strictly by cap
            regen = round(max(0.35, cap * MANA_TILE_REGEN_RATE * (0.45 + 0.85 * tile.mana_concentration)), 3)
            nxt = round(min(cap, cur + regen), 3)
            tile.mana_reserve = nxt
            dirty_tiles.add(idx)
            if nxt >= cap - 1e-6:
                tile.mana_reserve = cap
                restored.append(idx)
        for idx in restored:
            self.depleted_tiles.discard(idx)

    def meditate_mana(
        self,
        citizen: CitizenData,
        species: SpeciesConfig,
        tile: TileData,
        tile_idx: int,
        ledger: Optional[ResourceLedger] = None,
        recovery_bonus_mult: float = 0.0,
        conversion_efficiency: float = 0.88,
    ) -> Tuple[float, float]:
        """
        Strictly conserved mana meditation: transfers real available environmental tile mana
        into the citizen's personal mana reserve (with modest loss, never creating mana).
        Returns (drawn_from_tile, gained_by_citizen).
        """
        if citizen.life_status != "alive":
            return 0.0, 0.0
        eff = max(0.5, min(0.95, conversion_efficiency))
        missing = max(0.0, citizen.max_mana - citizen.mana)
        # Decay fatigue more strongly during calm meditation even if mana is nearly full
        citizen.mana_fatigue = round(max(0.0, citizen.mana_fatigue - (MANA_FATIGUE_DECAY_TICK + MANA_FATIGUE_REST_BONUS * 1.4)), 4)
        if missing <= 0.05:
            return 0.0, 0.0
        stat_pull = 8.0 + (citizen.attributes.WIS * 0.45) + (citizen.aptitudes.magical * 10.0)
        desired_gain = min(missing, stat_pull * species.mana_recovery_multiplier * (1.0 + recovery_bonus_mult))
        needed_tile_mana = round(desired_gain / eff, 3)
        drawn = self.draw_tile_mana(tile, needed_tile_mana, tile_idx=tile_idx, ledger=ledger)
        if drawn <= 0.0:
            return 0.0, 0.0
        gained = round(min(missing, drawn * eff), 2)
        citizen.mana = round(min(citizen.max_mana, citizen.mana + gained), 2)
        return drawn, gained

    @staticmethod
    def calculate_max_mana(
        species: SpeciesConfig,
        intelligence: int,
        wisdom: int,
        magical_aptitude: float,
        item_mana_bonus: float = 0.0,
    ) -> float:
        base = 20.0 + intelligence * 2.5 + wisdom * 1.5 + magical_aptitude * 18.0
        return round(base * species.mana_capacity_multiplier + max(0.0, item_mana_bonus), 1)

    @staticmethod
    def decay_mana_fatigue(citizen: CitizenData) -> None:
        if citizen.mana_fatigue <= 0.0:
            return
        decay = MANA_FATIGUE_DECAY_TICK
        if citizen.current_action in ("rest", "meditate_mana"):
            decay += MANA_FATIGUE_REST_BONUS
        citizen.mana_fatigue = round(max(0.0, citizen.mana_fatigue - decay), 4)

    def recover_citizen_mana(
        self,
        citizen: CitizenData,
        species: SpeciesConfig,
        tile: TileData,
        tile_idx: Optional[int] = None,
        ledger: Optional[ResourceLedger] = None,
        recovery_bonus_mult: float = 0.0,
    ) -> None:
        """
        Naturally recover citizen mana each tick based on tile mana reserve, WIS, species,
        aptitude, and magical fatigue. Draws passively from tile.mana_reserve when awakened
        so heavy local casting genuinely depletes local ambient reserves.
        """
        if citizen.life_status != "alive":
            return
        self.decay_mana_fatigue(citizen)
        if citizen.mana >= citizen.max_mana:
            return
        cap = tile.max_mana_reserve if tile.max_mana_reserve is not None else compute_max_tile_mana_reserve(tile.mana_concentration)
        avail = tile.mana_reserve if tile.mana_reserve is not None else cap
        reserve_ratio = (avail / cap) if cap > 1e-6 else 0.0
        fatigue_damp = max(0.25, 1.0 - citizen.mana_fatigue * 0.70)
        ambient_factor = 0.35 + 1.15 * tile.mana_concentration * (0.35 + 0.65 * reserve_ratio)
        stat_factor = 0.8 + (citizen.attributes.WIS * 0.06) + (citizen.aptitudes.magical * 0.7)
        rest_bonus = 1.45 if citizen.current_action == "rest" else 1.0
        raw_recovery = (
            1.8
            * ambient_factor
            * stat_factor
            * species.mana_recovery_multiplier
            * rest_bonus
            * fatigue_damp
            * (1.0 + max(0.0, recovery_bonus_mult))
        )
        missing = citizen.max_mana - citizen.mana
        gain = round(min(missing, raw_recovery), 2)
        if gain <= 0.0:
            return
        if citizen.magical_awakened and tile_idx is not None:
            # Awakened casters draw 70% of passive recovery from real local tile mana
            # (with Leyline Sensitivity reducing tile draw slightly while keeping conservation)
            draw_req = round(gain * 0.70, 3)
            drawn = self.draw_tile_mana(tile, draw_req, tile_idx=tile_idx, ledger=ledger)
            internal = round(gain * 0.30, 2)
            actual_gain = round(min(missing, drawn + internal), 2)
            citizen.mana = round(min(citizen.max_mana, citizen.mana + actual_gain), 2)
        else:
            citizen.mana = round(min(citizen.max_mana, citizen.mana + gain), 2)
