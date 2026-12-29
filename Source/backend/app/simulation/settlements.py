"""Organic settlement founding, housing, construction, maintenance, residency & migration (v0.5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    BUILDINGS_REGISTRY_PATH,
    BUILDING_WEAR_PER_SEASON,
    SEASONAL_AUTOSAVE_TICKS,
    SETTLEMENT_ABANDON_TICKS,
    SETTLEMENT_MIN_FOUNDERS,
    SETTLEMENT_MIN_RICH_SPACING,
    SETTLEMENT_PREFERRED_SPACING,
    SETTLEMENT_SUSTAINED_TICKS,
)
from app.models.schemas import (
    BuildingData,
    BuildingDefinition,
    CitizenData,
    CitizenMemoryEntry,
    CitizenPersonalEvent,
    FarmPlotData,
    NotificationCategoryType,
    SettlementData,
    SettlementHistoryEntry,
    SettlementReserves,
    SettlementTierType,
    TileData,
)
from app.simulation.agriculture import ResourceLedger, spend_settlement_materials
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.climate import clamp01
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG, derive_int_seed
from app.simulation.spatial import SpatialIndex
from app.simulation.species import SpeciesRegistry

_SETTLEMENT_SUFFIXES = (
    "haven",
    "vale",
    "hearth",
    "crossing",
    "reach",
    "hollow",
    "rest",
    "watch",
    "stead",
    "ford",
    "glade",
    "spire",
)

_TIER_ORDER: Tuple[SettlementTierType, ...] = (
    "encampment",
    "hamlet",
    "village",
    "town",
    "city",
)

# People, then completed buildings (type, count, singular, plural). Hamlet and village alternatives: see tier_gaps.
_HALLS = (
    ("administrative_hall", 1, "admin hall", "admin halls"),
    ("learning_hall", 1, "school", "schools"),
    ("guild_hall", 1, "guild hall", "guild halls"),
    ("basic_workshop", 1, "workshop", "workshops"),
)
_TIER_NEEDS: Dict[str, Tuple[int, Tuple[Tuple[str, int, str, str], ...]]] = {
    "hamlet": (12, ()),
    "village": (
        25,
        (
            ("family_home", 5, "house", "houses"),
            ("granary", 1, "granary", "granaries"),
            ("communal_hall", 1, "town hall", "town halls"),
            ("farm_plot", 2, "farm", "farms"),
        ),
    ),
    "town": (60, (("family_home", 12, "house", "houses"), *_HALLS)),
    "city": (
        140,
        (
            ("family_home", 28, "house", "houses"),
            ("granary", 2, "granary", "granaries"),
            ("storehouse", 2, "storehouse", "storehouses"),
            *_HALLS,
        ),
    ),
}


def compute_nomadic_preference(citizen: CitizenData) -> float:
    """Deterministic emergent nomadic tendency from independent personality traits."""
    t = citizen.traits
    return round(clamp01(0.55 * t.curiosity + 0.30 * (1.0 - t.caution) + 0.15 * t.ambition), 3)


class BuildingRegistry:
    """Data-driven registry of all 11 functional v0.5 buildings."""

    def __init__(self, path: Path = BUILDINGS_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.definitions: Dict[str, BuildingDefinition] = {
            b["id"]: BuildingDefinition(**b) for b in raw["buildings"]
        }

    def get(self, building_type: str) -> BuildingDefinition:
        return self.definitions[building_type]

    def list_all(self) -> List[BuildingDefinition]:
        return list(self.definitions.values())


class SettlementSystem:
    """Manages organic settlement founding, construction, maintenance, tiers, residency & migration."""

    def __init__(
        self,
        seed: str,
        width: int,
        height: int,
        species_registry: SpeciesRegistry,
        progression: ProgressionSystem,
        bloodlines: BloodlinesSystem,
        building_registry: Optional[BuildingRegistry] = None,
    ) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        self.species_registry = species_registry
        self.progression = progression
        self.bloodlines = bloodlines
        self.building_registry = building_registry or BuildingRegistry()
        self._base_seed_int = derive_int_seed(seed, "settlements_v05_base")

        self.settlements: Dict[str, SettlementData] = {}
        self.buildings: Dict[str, BuildingData] = {}
        self.farms: Dict[str, FarmPlotData] = {}

        # Fast lookup caches
        self.buildings_by_settlement: Dict[str, List[BuildingData]] = {}
        self.farms_by_settlement: Dict[str, List[FarmPlotData]] = {}
        self.residents_by_settlement: Dict[str, List[CitizenData]] = {}
        self.occupied_building_tiles: Set[Tuple[int, int]] = set()
        # Walls being broken down right now, which nobody can repair. Kept current by the engine.
        self.breached_tiles: Set[Tuple[int, int]] = set()
        self._deposit_cache: Dict[Tuple[str, str], Optional[Tuple[int, int]]] = {}

        # Dirty persistence tracking
        self.dirty_settlements: Set[str] = set()
        self.dirty_buildings: Set[str] = set()
        self.dirty_farms: Set[str] = set()
        self.deleted_farms: Set[str] = set()
        self.last_reconciled_stale_farms: int = 0
        self.ledger = ResourceLedger()

        self._next_settlement_seq = 1
        self._next_building_seq = 1
        self._next_farm_seq = 1

    def reset_stores(
        self,
        settlements: List[SettlementData],
        buildings: List[BuildingData],
        farms: List[FarmPlotData],
        living_citizens: List[CitizenData],
    ) -> int:
        """
        Restore civic stores into memory and non-destructively reconcile active farm_plots so that
        every active FarmPlotData corresponds 1-to-1 with an active (non-abandoned) farm_plot building
        in an active settlement. Historical settlement records & buildings are never deleted.
        Returns the count of stale/duplicate farm_plot records retired for deletion on next save.
        """
        self.settlements = {s.id: s for s in settlements}
        self.buildings = {b.id: b for b in buildings}
        self.dirty_settlements.clear()
        self.dirty_buildings.clear()
        self.dirty_farms.clear()
        self.deleted_farms.clear()
        self._deposit_cache.clear()
        self.ledger = ResourceLedger()

        # Compute sequence high-water marks BEFORE pruning stale farm IDs so IDs are never reused
        self._next_settlement_seq = self._max_seq(self.settlements.keys(), "set-") + 1
        self._next_building_seq = self._max_seq(self.buildings.keys(), "bld-") + 1
        self._next_farm_seq = self._max_seq([f.id for f in farms], "frm-") + 1

        active_farm_keys: Set[Tuple[str, int, int]] = {
            (b.settlement_id, b.x, b.y)
            for b in buildings
            if b.building_type == "farm_plot"
            and b.status in ("complete", "damaged")
            and b.settlement_id in self.settlements
            and self.settlements[b.settlement_id].status != "abandoned"
        }

        # Keep at most ONE active FarmPlotData per valid active farm_plot coordinate (deterministic order)
        kept_by_key: Dict[Tuple[str, int, int], FarmPlotData] = {}
        stale_ids: Set[str] = set()
        for fp in sorted(
            farms,
            key=lambda item: (
                -item.total_harvested,
                0 if item.crop_state in ("ready", "growing", "planted") else 1,
                item.id,
            ),
        ):
            key = (fp.settlement_id, fp.x, fp.y)
            if key not in active_farm_keys:
                stale_ids.add(fp.id)
                continue
            if key in kept_by_key:
                stale_ids.add(fp.id)
                continue
            kept_by_key[key] = fp

        self.farms = {fp.id: fp for fp in kept_by_key.values()}
        self.deleted_farms = set(stale_ids)
        self.last_reconciled_stale_farms = len(stale_ids)

        self.rebuild_indexes(living_citizens)
        return len(stale_ids)

    @staticmethod
    def _max_seq(keys, prefix: str) -> int:
        mx = 0
        for k in keys:
            if k.startswith(prefix):
                try:
                    mx = max(mx, int(k[len(prefix) :]))
                except ValueError:
                    pass
        return mx

    def rebuild_indexes(self, living_citizens: List[CitizenData]) -> None:
        b_map: Dict[str, List[BuildingData]] = {}
        occ: Set[Tuple[int, int]] = set()
        for b in self.buildings.values():
            b_map.setdefault(b.settlement_id, []).append(b)
            if b.status != "abandoned":
                occ.add((b.x, b.y))
        self.buildings_by_settlement = b_map
        self.occupied_building_tiles = occ

        f_map: Dict[str, List[FarmPlotData]] = {}
        for f in self.farms.values():
            f_map.setdefault(f.settlement_id, []).append(f)
        self.farms_by_settlement = f_map

        r_map: Dict[str, List[CitizenData]] = {}
        for c in living_citizens:
            if c.home_settlement_id and c.home_settlement_id in self.settlements:
                r_map.setdefault(c.home_settlement_id, []).append(c)
        self.residents_by_settlement = r_map

        for s in self.settlements.values():
            self._recompute_settlement_capacities(s)

    def _recompute_settlement_capacities(self, s: SettlementData) -> None:
        blds = self.buildings_by_settlement.get(s.id, [])
        housing = 0
        food_cap = 80
        water_cap = 60
        mat_cap = 120
        complete = 0
        constructing = 0

        for b in blds:
            bdef = self.building_registry.get(b.building_type)
            if bdef.category == "wall":
                continue  # Dozens of wall sections are not dozens of buildings.
            if b.status == "under_construction":
                constructing += 1
            elif b.status in ("complete", "damaged"):
                complete += 1
                eff = 0.5 if b.status == "damaged" else 1.0
                housing += int(round(bdef.housing_bonus * eff))
                food_cap += int(round(bdef.food_storage_bonus * eff))
                water_cap += int(round(bdef.water_storage_bonus * eff))
                mat_cap += int(round(bdef.material_storage_bonus * eff))

        arch_mult = 1.20 if "architectural_engineering" in s.discovered_tech_ids else 1.0
        s.housing_capacity = int(round(housing * arch_mult))
        s.reserves.food_capacity = int(round(food_cap * arch_mult))
        s.reserves.water_capacity = int(round(water_cap * arch_mult))
        s.reserves.material_capacity = int(round(mat_cap * arch_mult))
        s.buildings_complete = complete
        s.buildings_constructing = constructing
        s.farms_count = len(self.farms_by_settlement.get(s.id, []))
        s.resident_count = len(self.residents_by_settlement.get(s.id, []))

    def add_history(self, settlement: SettlementData, tick: int, category: str, message: str) -> None:
        settlement.recent_history.insert(0, SettlementHistoryEntry(tick=tick, category=category, message=message))
        if len(settlement.recent_history) > 35:
            del settlement.recent_history[35:]
        self.dirty_settlements.add(settlement.id)

    def get_shelter_mitigation(self, citizen: CitizenData) -> float:
        """Return climate exposure mitigation [0.0..0.60] when resident is near their settled shelter."""
        if not citizen.home_settlement_id:
            return 0.0
        sett = self.settlements.get(citizen.home_settlement_id)
        if sett is None or sett.status == "abandoned":
            return 0.0
        if abs(citizen.x - sett.x) + abs(citizen.y - sett.y) > 4:
            return 0.0
        best = 0.0
        for b in self.buildings_by_settlement.get(sett.id, ()):
            if b.status in ("complete", "damaged"):
                bdef = self.building_registry.get(b.building_type)
                eff = 0.5 if b.status == "damaged" else 1.0
                best = max(best, bdef.exposure_mitigation * eff)
        return best

    def has_completed_building(self, settlement_id: str, building_type: str) -> bool:
        return any(
            b.building_type == building_type and b.status == "complete"
            for b in self.buildings_by_settlement.get(settlement_id, ())
        )

    def tier_gaps(self, s: SettlementData, tier: SettlementTierType) -> List[str]:
        """What the settlement still lacks for a tier, in plain words; empty when it qualifies."""
        gaps: List[str] = []
        need = _TIER_NEEDS.get(tier)
        if need is None:
            return gaps
        people, buildings = need

        def lack(count: int, one: str, many: str) -> None:
            if count > 0:
                gaps.append(f"{count} more {one if count == 1 else many}")

        lack(people - s.resident_count, "person", "people")
        for building_type, wanted, one, many in buildings:
            if building_type == "farm_plot":
                have = s.farms_count
            else:
                have = self.count_completed_building(s.id, building_type)
            lack(wanted - have, one, many)
        wells = self.count_completed_building(s.id, "well")
        if tier == "hamlet":
            homes = self.count_completed_building(s.id, "family_home")
            if not (homes >= 2 or (homes >= 1 and self.count_completed_building(s.id, "temporary_shelter") >= 2)):
                lack(2 - homes, "house", "houses")
            if not (self.count_completed_building(s.id, "storehouse") or wells or s.farms_count):
                gaps.append("a storehouse, well or farm")
        elif tier == "village" and not (wells or s.reserves.water > 0):
            gaps.append("a well")
        return gaps

    def earned_tier(self, s: SettlementData) -> SettlementTierType:
        """Highest tier whose population AND infrastructure needs are both met."""
        return next((t for t in reversed(_TIER_ORDER) if not self.tier_gaps(s, t)), "encampment")

    def count_completed_building(self, settlement_id: str, building_type: str) -> int:
        return sum(
            1
            for b in self.buildings_by_settlement.get(settlement_id, ())
            if b.building_type == building_type and b.status == "complete"
        )

    def _has_local_food_and_water(self, tiles: List[TileData], cx: int, cy: int, radius: int = 3) -> Tuple[bool, bool, float]:
        has_food = False
        has_water = False
        fert_sum = 0.0
        fert_cnt = 0
        w, h = self.width, self.height
        for y in range(max(0, cy - radius), min(h, cy + radius + 1)):
            row = y * w
            for x in range(max(0, cx - radius), min(w, cx + radius + 1)):
                if abs(x - cx) + abs(y - cy) > radius:
                    continue
                t = tiles[row + x]
                if t.freshwater_amount > 0 and t.water_kind != "saltwater":
                    has_water = True
                if t.resource_type in ("grain", "forage", "fish") and t.resource_amount > 0:
                    has_food = True
                if t.biome != "water":
                    fert_sum += t.fertility
                    fert_cnt += 1
        avg_fert = fert_sum / max(1, fert_cnt)
        return has_food, has_water, avg_fert

    def _spacing_ok(self, cx: int, cy: int, avg_fertility: float, cluster_size: int) -> bool:
        """
        Preferred spacing is 7 Manhattan tiles; rich fertile corridors or high local density
        can justify closer placement down to 4 tiles while preventing overlapping duplicates.
        """
        for s in self.settlements.values():
            if s.status == "abandoned":
                if s.x == cx and s.y == cy:
                    return False
                continue
            dist = abs(s.x - cx) + abs(s.y - cy)
            if dist < SETTLEMENT_MIN_RICH_SPACING:
                return False
            if dist < SETTLEMENT_PREFERRED_SPACING:
                if not (avg_fertility >= 0.56 and cluster_size >= 6):
                    return False
        return True

    def _generate_settlement_name(self, founders: List[CitizenData], tick: int, x: int, y: int) -> str:
        rng = FastRNG.mix(self._base_seed_int, tick + 17, x * 131 + y)
        # A settlement founded before anyone lives there borrows human naming.
        sp = self.species_registry.get(founders[0].species_id if founders else "human")
        prefix = rng.choice(sp.name_prefixes)
        suffix = rng.choice(_SETTLEMENT_SUFFIXES)
        raw = f"{prefix}{suffix}"
        name = raw[0].upper() + raw[1:]
        existing = {s.name for s in self.settlements.values()}
        if name in existing:
            name = f"{name} {rng.choice(('North', 'South', 'East', 'West', 'Reach', 'Vale'))}"
        return name

    def _find_nearest_deposit(
        self,
        settlement: SettlementData,
        tiles: List[TileData],
        mat_name: str,
        max_radius: int = 14,
    ) -> Optional[Tuple[int, int]]:
        """Locate the nearest real unexhausted resource deposit within max_radius of a settlement."""
        w, h = self.width, self.height
        sx, sy = settlement.x, settlement.y
        best: Optional[Tuple[int, int]] = None
        best_dist = 999
        x0 = max(0, sx - max_radius)
        x1 = min(w - 1, sx + max_radius)
        y0 = max(0, sy - max_radius)
        y1 = min(h - 1, sy + max_radius)
        for ty in range(y0, y1 + 1):
            dy = abs(ty - sy)
            row = ty * w
            for tx in range(x0, x1 + 1):
                d = abs(tx - sx) + dy
                if d > max_radius or d >= best_dist:
                    continue
                t = tiles[row + tx]
                if t.resource_type == mat_name and t.resource_amount > 0:
                    best_dist = d
                    best = (tx, ty)
        return best

    def get_known_deposit(
        self,
        settlement: SettlementData,
        tiles: List[TileData],
        mat_name: str,
    ) -> Optional[Tuple[int, int]]:
        """O(1) cached lookup of a real nearby resource vein for settlement miners/quarriers."""
        if not hasattr(self, "_deposit_cache"):
            self._deposit_cache: Dict[Tuple[str, str], Optional[Tuple[int, int]]] = {}
        key = (settlement.id, mat_name)
        cached = self._deposit_cache.get(key)
        if cached is not None:
            ct = tiles[cached[1] * self.width + cached[0]]
            if ct.resource_type == mat_name and ct.resource_amount > 0:
                return cached
        found = self._find_nearest_deposit(settlement, tiles, mat_name, max_radius=14)
        self._deposit_cache[key] = found
        return found

    def _pick_building_tile(
        self,
        settlement: SettlementData,
        bdef: BuildingDefinition,
        tiles: List[TileData],
        max_radius: int = 3,
    ) -> Optional[Tuple[int, int]]:
        w, h = self.width, self.height
        best: Optional[Tuple[int, int]] = None
        best_score = -1e9
        for r in range(0, max_radius + 1):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if abs(dx) + abs(dy) != r:
                        continue
                    tx, ty = settlement.x + dx, settlement.y + dy
                    if not (0 <= tx < w and 0 <= ty < h):
                        continue
                    if (tx, ty) in self.occupied_building_tiles and bdef.id != "temporary_shelter":
                        continue
                    t = tiles[ty * w + tx]
                    if t.biome == "water":
                        continue
                    if bdef.id == "farm_plot" and t.biome == "mountain":
                        continue
                    if t.fertility < bdef.min_fertility:
                        continue
                    base_m = t.base_moisture if t.base_moisture is not None else t.moisture
                    if base_m < bdef.min_base_moisture:
                        continue
                    score = t.fertility * 2.0 + base_m - r * 0.4
                    if score > best_score:
                        best_score = score
                        best = (tx, ty)
            if best is not None and bdef.id != "farm_plot":
                return best
        return best

    def _create_building_site(
        self,
        settlement: SettlementData,
        building_type: str,
        x: int,
        y: int,
        initial_progress: float = 0.0,
    ) -> BuildingData:
        bdef = self.building_registry.get(building_type)
        bid = f"bld-{self._next_building_seq:04d}"
        self._next_building_seq += 1
        bld = BuildingData(
            id=bid,
            settlement_id=settlement.id,
            building_type=building_type,
            name=bdef.name,
            x=x,
            y=y,
            status="under_construction",
            work_progress=initial_progress,
            work_required=float(bdef.work_required),
            condition=1.0,
            built_tick=None,
        )
        self.buildings[bid] = bld
        self.buildings_by_settlement.setdefault(settlement.id, []).append(bld)
        self.occupied_building_tiles.add((x, y))
        self.dirty_buildings.add(bid)
        self._recompute_settlement_capacities(settlement)
        self.dirty_settlements.add(settlement.id)
        return bld

    def evaluate_founding(
        self,
        world_id: str,
        living_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        spatial: SpatialIndex,
        tiles: List[TileData],
        tick: int,
        year: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> List[SettlementData]:
        """
        Evaluate organic settlement founding every 15 ticks.
        Requires >=4 cooperative unsettled souls (with >=1 family/partnership), sustained local presence,
        food & freshwater access, preferred spacing, and real timber/material commitment for a Temporary Shelter.
        """
        founded: List[SettlementData] = []
        unsettled = [
            c
            for c in living_citizens
            if c.home_settlement_id is None
            and c.life_stage in ("adolescence", "adulthood", "elderhood")
            and c.nomadic_preference < 0.72
        ]
        if len(unsettled) < SETTLEMENT_MIN_FOUNDERS or tick < SETTLEMENT_SUSTAINED_TICKS:
            return founded

        w = self.width
        candidates: List[Tuple[int, int, List[CitizenData]]] = []

        # Group nearby unsettled souls using SpatialIndex (radius 2 -> 5x5 neighborhood)
        checked_seeds: Set[str] = set()
        for c in sorted(unsettled, key=lambda item: item.id):
            if c.id in checked_seeds:
                continue
            near_ids = spatial.nearby(c.x, c.y, radius=2, exclude_id="")
            cluster = [
                citizen_by_id[nid]
                for nid in near_ids
                if nid in citizen_by_id
                and citizen_by_id[nid].life_status == "alive"
                and citizen_by_id[nid].home_settlement_id is None
                and citizen_by_id[nid].life_stage in ("adolescence", "adulthood", "elderhood")
            ]
            if len(cluster) < SETTLEMENT_MIN_FOUNDERS:
                continue
            for m in cluster:
                checked_seeds.add(m.id)

            # Must include at least 1 established family or partnership
            has_family = any(m.family_id is not None or m.partner_id is not None for m in cluster)
            if not has_family:
                continue

            # Pick central non-water tile
            cx, cy = c.x, c.y
            t = tiles[cy * w + cx]
            if t.biome == "water" or t.elevation >= 0.85:
                continue

            # Verify sustained local presence purely from persisted recent_positions (100% save/load deterministic!)
            local_dwellers = [
                m
                for m in cluster
                if len(m.recent_positions) >= 3
                and all(abs(p[0] - cx) + abs(p[1] - cy) <= 5 for p in m.recent_positions)
            ]
            if len(local_dwellers) >= SETTLEMENT_MIN_FOUNDERS:
                candidates.append((cx, cy, local_dwellers))

        for cx, cy, cluster in candidates:
            has_food, has_water, avg_fert = self._has_local_food_and_water(tiles, cx, cy, radius=3)
            if not (has_food and has_water):
                continue
            if not self._spacing_ok(cx, cy, avg_fert, len(cluster)):
                continue

            # Require genuine local materials for founding Temporary Shelter (8 timber, or harvested from local forest/plains)
            shelter_cost = self.building_registry.get("temporary_shelter").material_costs["timber"]
            pooled_timber = sum(m.inventory.get("timber", 0) for m in cluster)
            # Allow founders standing adjacent to timber tiles to fell initial shelter framing directly (consuming real tile stock!)
            if pooled_timber < shelter_cost:
                needed = shelter_cost - pooled_timber
                for ty in range(max(0, cy - 2), min(self.height, cy + 3)):
                    for tx in range(max(0, cx - 2), min(w, cx + 3)):
                        if needed <= 0:
                            break
                        nt = tiles[ty * w + tx]
                        if nt.resource_type == "timber" and nt.resource_amount > 0:
                            take = min(needed, nt.resource_amount)
                            nt.resource_amount -= take
                            self.ledger.harvested_from_tiles += take
                            needed -= take
                            pooled_timber += take
                    if needed <= 0:
                        break

            if pooled_timber < shelter_cost:
                continue

            # Deduct pooled timber from founders' personal bags first (exact conservation)
            to_deduct = min(shelter_cost, sum(m.inventory.get("timber", 0) for m in cluster))
            for m in cluster:
                if to_deduct <= 0:
                    break
                have = m.inventory.get("timber", 0)
                if have > 0:
                    take = min(have, to_deduct)
                    m.inventory["timber"] = have - take
                    to_deduct -= take
            self.ledger.spent_on_construction += shelter_cost

            sid = f"set-{self._next_settlement_seq:04d}"
            self._next_settlement_seq += 1
            name = self._generate_settlement_name(cluster, tick, cx, cy)
            founder_ids = [m.id for m in cluster[:6]]

            sett = SettlementData(
                id=sid,
                world_id=world_id,
                name=name,
                tier="encampment",
                status="active",
                x=cx,
                y=cy,
                founded_tick=tick,
                founder_ids=founder_ids,
                governance_type="informal_leadership",
                leader_id=cluster[0].id,
                leader_name=cluster[0].name,
                legitimacy=0.75,
                reserves=SettlementReserves(),
            )
            self.settlements[sid] = sett
            self.residents_by_settlement[sid] = []

            # Initiate the founding Temporary Shelter construction site (real labor still required to finish!)
            self._create_building_site(sett, "temporary_shelter", cx, cy, initial_progress=1.0)

            # Settle founders and their dependent children / partners
            for m in cluster:
                self._assign_home(m, sett, citizen_by_id, tick, dirty_citizens)
                self.progression.grant_title(
                    m, "settlement_founder", tick, f"Co-founded {name} in Year {year}", notifications
                )
                m.milestones.insert(
                    0, CitizenPersonalEvent(tick=tick, message=f"Co-founded Encampment of {name} at ({cx}, {cy}).")
                )

            self._recompute_settlement_capacities(sett)
            msg = (
                f"Encampment of {name} founded at ({cx}, {cy}) by {len(cluster)} cooperative souls "
                f"(led by {cluster[0].name})."
            )
            self.add_history(sett, tick, "FOUNDING", msg)
            global_events.append(("SETTLEMENT", msg))
            notifications.append(("SETTLEMENT_FOUNDED", f"SETTLEMENT FOUNDED — {name}", msg, cluster[0].id))
            if chronicle_stats is not None:
                chronicle_stats["settlements_founded"] += 1
            founded.append(sett)

        return founded

    def _assign_home(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        dirty_citizens: Set[str],
    ) -> None:
        old_id = citizen.home_settlement_id
        if old_id == settlement.id:
            return
        if old_id and old_id in self.residents_by_settlement:
            self.residents_by_settlement[old_id] = [
                r for r in self.residents_by_settlement[old_id] if r.id != citizen.id
            ]
        citizen.home_settlement_id = settlement.id
        citizen.home_x = settlement.x
        citizen.home_y = settlement.y
        self.residents_by_settlement.setdefault(settlement.id, []).append(citizen)
        # Record settlement in citizen memory
        if not any(m.kind == "settlement" and m.x == settlement.x and m.y == settlement.y for m in citizen.memory):
            citizen.memory.insert(
                0, CitizenMemoryEntry(x=settlement.x, y=settlement.y, kind="settlement", last_seen_tick=tick)
            )
        dirty_citizens.add(citizen.id)
        self.dirty_settlements.add(settlement.id)

        # Keep dependent children connected to their settling parent!
        for other in citizen_by_id.values():
            if (
                other.life_status == "alive"
                and other.life_stage in ("infancy", "childhood")
                and (other.mother_id == citizen.id or other.father_id == citizen.id)
                and other.home_settlement_id != settlement.id
            ):
                other.home_settlement_id = settlement.id
                other.home_x = settlement.x
                other.home_y = settlement.y
                self.residents_by_settlement.setdefault(settlement.id, []).append(other)
                dirty_citizens.add(other.id)

    def evaluate_residency_and_migration(
        self,
        living_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        dirty_citizens: Set[str],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """
        Every 15 ticks:
        - Unsettled citizens near active settlements decide voluntarily whether to join.
        - Settled citizens facing sustained shortages, overcrowding, or low legitimacy may migrate
          (relocating with partners & dependent children where practical).
        """
        active_setts = [s for s in self.settlements.values() if s.status != "abandoned"]
        if not active_setts:
            return

        rng_base = FastRNG.mix(self._base_seed_int ^ 0x55AA55, tick, len(active_setts))

        for c in sorted(living_citizens, key=lambda item: item.id):
            if c.life_stage in ("infancy", "childhood"):
                continue
            if c.party_id is not None and c.party_id.startswith("army-"):
                continue  # Soldiers do not move house while they serve.

            # Case 1: Unsettled soul evaluates joining a nearby settlement
            if c.home_settlement_id is None:
                best_sett: Optional[SettlementData] = None
                best_score = 0.0
                for s in active_setts:
                    dist = abs(s.x - c.x) + abs(s.y - c.y)
                    if dist > 8:
                        continue
                    partner_here = bool(
                        c.partner_id
                        and c.partner_id in citizen_by_id
                        and citizen_by_id[c.partner_id].home_settlement_id == s.id
                    )
                    family_here = bool(
                        c.family_id
                        and any(r.family_id == c.family_id for r in self.residents_by_settlement.get(s.id, ()))
                    )
                    # Strong nomads preserve their wandering lifestyle unless pulled in by partner or family
                    if c.nomadic_preference >= 0.72 and not (partner_here or family_here):
                        continue
                    score = 0.30 - dist * 0.03 - c.nomadic_preference * 0.45
                    # Family & partner pull
                    if partner_here:
                        score += 0.55
                    if family_here:
                        score += 0.35
                    if s.housing_capacity > s.resident_count:
                        score += 0.22
                    if s.reserves.food > 10 and s.reserves.water > 8:
                        score += 0.18
                    if score > best_score:
                        best_score = score
                        best_sett = s

                if best_sett is not None and best_score >= 0.28:
                    self._assign_home(c, best_sett, citizen_by_id, tick, dirty_citizens)
                    c.recent_events.insert(
                        0, CitizenPersonalEvent(tick=tick, message=f"Settled into {best_sett.name}.")
                    )
                continue

            # Case 2: Settled soul evaluates migration under real hardship
            cur = self.settlements.get(c.home_settlement_id)
            if cur is None or cur.status == "abandoned":
                c.home_settlement_id = None
                c.home_x = None
                c.home_y = None
                dirty_citizens.add(c.id)
                continue

            overcrowded = cur.housing_capacity > 0 and cur.resident_count > int(cur.housing_capacity * 1.45)
            starving = cur.shortage_ticks >= 45 and (c.needs.hunger < 0.38 or c.needs.thirst < 0.38)
            unhappy = cur.legitimacy < 0.28
            isolated = cur.resident_count <= 2 and c.nomadic_preference < 0.72
            isolation_dest: Optional[SettlementData] = None
            if isolated:
                for cand in active_setts:
                    if cand.id == cur.id:
                        continue
                    cdist = abs(cand.x - cur.x) + abs(cand.y - cur.y)
                    if (
                        cdist <= 24
                        and cand.resident_count >= 3
                        and cand.shortage_ticks == 0
                        and cand.housing_capacity >= cand.resident_count
                    ):
                        if isolation_dest is None or cdist < (abs(isolation_dest.x - cur.x) + abs(isolation_dest.y - cur.y)):
                            isolation_dest = cand
            pressure = (
                (0.35 if overcrowded else 0.0)
                + (0.45 if starving else 0.0)
                + (0.30 if unhappy else 0.0)
                + (0.42 if (isolated and isolation_dest is not None) else 0.0)
            )
            if pressure < 0.40:
                continue
            if rng_base.random() > clamp01(pressure * 0.35 + c.nomadic_preference * 0.20):
                continue

            # Look for a healthier destination settlement or depart to open frontier
            dest: Optional[SettlementData] = isolation_dest if (isolated and not (overcrowded or starving or unhappy)) else None
            if dest is None:
                for cand in active_setts:
                    if cand.id == cur.id:
                        continue
                    if cand.shortage_ticks == 0 and cand.housing_capacity >= cand.resident_count:
                        if dest is None or (abs(cand.x - cur.x) + abs(cand.y - cur.y)) < (abs(dest.x - cur.x) + abs(dest.y - cur.y)):
                            dest = cand

            # Relocate citizen (and partner if willing)
            movers = [c]
            if c.partner_id and c.partner_id in citizen_by_id:
                partner = citizen_by_id[c.partner_id]
                if partner.life_status == "alive" and partner.home_settlement_id == cur.id:
                    movers.append(partner)

            for mover in movers:
                self.residents_by_settlement[cur.id] = [
                    r for r in self.residents_by_settlement.get(cur.id, []) if r.id != mover.id
                ]
                if dest is not None:
                    self._assign_home(mover, dest, citizen_by_id, tick, dirty_citizens)
                    mover.current_action = "migrate"
                    reason_phrase = (
                        "seeking a larger community"
                        if (isolated and not (overcrowded or starving or unhappy))
                        else "due to local hardship"
                    )
                    mover.decision_reason = f"Migrating from {cur.name} to {dest.name} ({reason_phrase})."
                    mover.recent_events.insert(
                        0, CitizenPersonalEvent(tick=tick, message=f"Migrated from {cur.name} to {dest.name}.")
                    )
                else:
                    mover.home_settlement_id = None
                    mover.home_x = None
                    mover.home_y = None
                    mover.current_action = "migrate"
                    mover.decision_reason = f"Departed {cur.name} to seek greener frontier lands."
                    mover.recent_events.insert(
                        0, CitizenPersonalEvent(tick=tick, message=f"Left {cur.name} for the open frontier.")
                    )
                    dirty_citizens.add(mover.id)
                if chronicle_stats is not None:
                    chronicle_stats["migrations"] += 1
            self.dirty_settlements.add(cur.id)

    def plan_settlement_construction(
        self,
        tiles: List[TileData],
        tick: int,
        world_theme: str = "high_fantasy_isekai",
    ) -> None:
        """
        Every 15 ticks, each active settlement with sufficient communal materials and <2 active sites
        initiates the highest-priority needed building, deducting materials atomically.
        """
        for s in self.settlements.values():
            if s.status == "abandoned" or s.resident_count == 0:
                continue
            self._recompute_settlement_capacities(s)
            if s.buildings_constructing >= 2 or not s.management.auto_build:
                continue

            desired: Optional[str] = None
            blds = self.buildings_by_settlement.get(s.id, [])
            counts: Dict[str, int] = {}
            for b in blds:
                if b.status != "abandoned":
                    counts[b.building_type] = counts.get(b.building_type, 0) + 1

            # Ordered priority queue grounded in community survival, infrastructure & commerce.
            # Pick the highest-priority building that is currently affordable & placeable so a
            # missing local material (e.g., clay for a Granary) never deadlocks workshops or markets.
            candidates: List[str] = []
            if s.housing_capacity < s.resident_count + 2:
                if counts.get("temporary_shelter", 0) == 0:
                    candidates.append("temporary_shelter")
                elif s.reserves.timber >= 14 and (s.reserves.clay >= 4 or s.reserves.stone >= 4):
                    candidates.append("family_home")
                elif counts.get("temporary_shelter", 0) < 4:
                    candidates.append("temporary_shelter")
            if counts.get("farm_plot", 0) < min(12, max(1, s.resident_count // 4)):
                candidates.append("farm_plot")
            if counts.get("storehouse", 0) == 0 and s.resident_count >= 6:
                candidates.append("storehouse")
            if counts.get("well", 0) == 0 and s.resident_count >= 8:
                candidates.append("well")
            if counts.get("basic_workshop", 0) == 0 and s.resident_count >= 5:
                candidates.append("basic_workshop")
            if counts.get("granary", 0) == 0 and s.resident_count >= 8:
                candidates.append("granary")
            if counts.get("marketplace", 0) == 0 and s.resident_count >= 5:
                candidates.append("marketplace")
            if counts.get("smeltery", 0) == 0 and s.resident_count >= 5 and s.reserves.ore >= 2:
                candidates.append("smeltery")
            if counts.get("smithy", 0) == 0 and counts.get("smeltery", 0) >= 1 and s.resident_count >= 5:
                candidates.append("smithy")
            if counts.get("communal_hall", 0) == 0 and s.resident_count >= 14:
                candidates.append("communal_hall")
            if counts.get("learning_hall", 0) == 0 and s.resident_count >= 16:
                candidates.append("learning_hall")
            if (
                world_theme == "high_fantasy_isekai"
                and "arcane_academics" in s.discovered_tech_ids
                and counts.get("arcane_academy", 0) == 0
                and s.resident_count >= 10
            ):
                candidates.append("arcane_academy")
            if counts.get("guild_hall", 0) == 0 and s.resident_count >= 20:
                candidates.append("guild_hall")
            if counts.get("administrative_hall", 0) == 0 and s.resident_count >= 26:
                candidates.append("administrative_hall")
            if counts.get("granary", 0) < 2 and s.resident_count >= 50:
                candidates.append("granary")
            if counts.get("storehouse", 0) < 2 and s.resident_count >= 50:
                candidates.append("storehouse")

            for desired in candidates:
                bdef = self.building_registry.get(desired)
                if counts.get(desired, 0) >= bdef.max_per_settlement:
                    continue
                pos = self._pick_building_tile(s, bdef, tiles, max_radius=3)
                if pos is None:
                    continue
                cost = bdef.material_costs
                paid = spend_settlement_materials(s, cost, ledger=self.ledger)
                if not paid and bdef.alt_material_costs:
                    cost = bdef.alt_material_costs
                    paid = spend_settlement_materials(s, cost, ledger=self.ledger)
                if not paid:
                    continue
                site = self._create_building_site(s, desired, pos[0], pos[1], initial_progress=0.0)
                site.materials_paid = dict(cost)
                self.add_history(s, tick, "CONSTRUCTION", f"Started building {bdef.name} at ({pos[0]}, {pos[1]}).")
                break

    def apply_construction_work(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        building: BuildingData,
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> bool:
        """Advance an active construction site using real resident labor. Returns True if completed."""
        if building.status != "under_construction":
            return False
        con_rank = 0
        for s in citizen.skills:
            if s.skill_id == "construction":
                con_rank = RANK_INDEX.get(s.rank, 0)
                break
        workshop_mult = 1.25 if self.has_completed_building(settlement.id, "basic_workshop") else 1.0
        if "improved_masonry" in settlement.discovered_tech_ids:
            workshop_mult *= 1.15
        if any(b.effect_type == "build_boost" and b.expires_tick >= tick for b in citizen.active_buffs):
            workshop_mult *= 1.25
        if any(u.bonus_key == "construction_efficiency_mult" for u in citizen.unique_skills_earned):
            workshop_mult *= 1.25
        labor = (1.0 + 0.12 * con_rank + 0.45 * citizen.aptitudes.crafting + (citizen.attributes.STR - 10) * 0.03) * workshop_mult
        building.work_progress = round(min(building.work_required, building.work_progress + max(0.6, labor)), 2)
        self.dirty_buildings.add(building.id)

        if building.work_progress >= building.work_required:
            self.complete_building(settlement, building, tick, notifications, global_events, chronicle_stats, citizen)
            return True
        return False

    def next_construction_site(self, settlement: SettlementData) -> Optional[BuildingData]:
        """The site residents work on: the player's urgent one, then other player orders, then their own."""
        sites = [b for b in self.buildings_by_settlement.get(settlement.id, ()) if b.status == "under_construction"]
        urgent = settlement.management.priority_building_id
        return min(sites, key=lambda b: (b.id != urgent, not b.player_ordered), default=None)

    def complete_building(
        self,
        settlement: SettlementData,
        building: BuildingData,
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
        citizen: Optional[CitizenData] = None,
    ) -> None:
        """Open a finished building for use. citizen is the resident who completed it, if any."""
        citizen_id = citizen.id if citizen else None
        building.status = "complete"
        building.work_progress = building.work_required
        building.built_tick = tick
        building.condition = 1.0
        if settlement.management.priority_building_id == building.id:
            settlement.management.priority_building_id = None
        self.dirty_buildings.add(building.id)
        if building.building_type in ("basic_workshop", "marketplace", "smeltery", "smithy"):
            building.owner_citizen_id = citizen_id

        # If a Farm Plot finished, register its FarmPlotData entity cleanly (never duplicate coords)
        if building.building_type == "farm_plot":
            matching = [
                fp
                for fp in self.farms_by_settlement.get(settlement.id, ())
                if fp.x == building.x and fp.y == building.y
            ]
            if not matching:
                fid = f"frm-{self._next_farm_seq:04d}"
                self._next_farm_seq += 1
                fp = FarmPlotData(id=fid, settlement_id=settlement.id, x=building.x, y=building.y)
                self.farms[fid] = fp
                self.farms_by_settlement.setdefault(settlement.id, []).append(fp)
                self.dirty_farms.add(fid)
                self.deleted_farms.discard(fid)
            else:
                existing_fp = matching[0]
                existing_fp.crop_state = "fallow"
                existing_fp.growth_progress = 0.0
                existing_fp.tended_ticks = 0
                self.dirty_farms.add(existing_fp.id)
                self.deleted_farms.discard(existing_fp.id)
                # Retire any extra duplicate farm rows at the same coordinate
                for dup in matching[1:]:
                    self._retire_farm_plot(settlement.id, dup.id)

        self._recompute_settlement_capacities(settlement)
        by = f" (assisted by {citizen.name})" if citizen else ""
        msg = f"{building.name} completed in {settlement.name}{by}."
        self.add_history(settlement, tick, "BUILDING", msg)
        notifications.append(("BUILDING_COMPLETED", f"BUILDING COMPLETED — {building.name}", msg, citizen_id))
        if building.building_type == "marketplace":
            m_msg = f"Market Square opened in {settlement.name}, anchoring local pricing and commerce!"
            global_events.append(("ECONOMY", m_msg))
            notifications.append(("MARKET_OPENED", f"MARKET OPENED — {settlement.name}", m_msg, citizen_id))
            if chronicle_stats is not None:
                chronicle_stats["markets_opened"] = chronicle_stats.get("markets_opened", 0) + 1
        elif building.building_type in ("communal_hall", "learning_hall", "arcane_academy", "guild_hall", "administrative_hall", "smeltery", "smithy"):
            global_events.append(("CONSTRUCTION", msg))
        if chronicle_stats is not None:
            chronicle_stats["buildings_constructed"] += 1

    _MAINTENANCE_PRIORITY: Dict[str, int] = {
        "basic_workshop": 0,
        "well": 1,
        "granary": 2,
        "storehouse": 3,
        "marketplace": 4,
        "smeltery": 5,
        "smithy": 6,
        "learning_hall": 7,
        "arcane_academy": 8,
        "communal_hall": 9,
        "guild_hall": 10,
        "administrative_hall": 11,
        "family_home": 12,
        "farm_plot": 13,
        "temporary_shelter": 14,
    }

    def _retire_farm_plot(self, settlement_id: str, farm_id: str) -> None:
        """Retire an active FarmPlotData from memory and mark it for SQLite deletion on next save."""
        self.farms.pop(farm_id, None)
        self.dirty_farms.discard(farm_id)
        self.deleted_farms.add(farm_id)
        if settlement_id in self.farms_by_settlement:
            self.farms_by_settlement[settlement_id] = [
                fp for fp in self.farms_by_settlement[settlement_id] if fp.id != farm_id
            ]

    def retire_building(self, building: BuildingData) -> None:
        """Take a building off the map (collapse or demolition), keeping its record as history."""
        building.status = "abandoned"
        self.dirty_buildings.add(building.id)
        spot = (building.x, building.y)
        if not any(b.status != "abandoned" and (b.x, b.y) == spot for b in self.buildings.values()):
            self.occupied_building_tiles.discard(spot)
        if building.building_type == "farm_plot":
            for fp in list(self.farms_by_settlement.get(building.settlement_id, ())):
                if (fp.x, fp.y) == spot:
                    self._retire_farm_plot(building.settlement_id, fp.id)

    def can_afford_maintenance(self, settlement: SettlementData, building: BuildingData) -> bool:
        """Verify whether settlement reserves currently hold all materials required to repair building."""
        bdef = self.building_registry.get(building.building_type)
        if not bdef.maintenance_cost:
            return True
        res = settlement.reserves
        for mat, qty in bdef.maintenance_cost.items():
            if qty > 0 and int(getattr(res, mat, 0)) < qty:
                return False
        return True

    def select_best_maintenance_target(
        self,
        settlement: SettlementData,
        condition_threshold: float = 0.72,
    ) -> Optional[BuildingData]:
        """
        Select the highest-priority currently AFFORDABLE worn building in settlement so a single
        missing material (e.g., stone/clay) never deadlocks maintenance of other buildings.
        """
        candidates: List[BuildingData] = []
        for b in self.buildings_by_settlement.get(settlement.id, ()):
            if b.status not in ("complete", "damaged"):
                continue
            if b.condition >= condition_threshold or (b.x, b.y) in self.breached_tiles:
                continue
            if not self.can_afford_maintenance(settlement, b):
                continue
            candidates.append(b)
        if not candidates:
            return None
        candidates.sort(
            key=lambda b: (
                0 if (b.status == "damaged" or b.condition < 0.25) else 1,
                self._MAINTENANCE_PRIORITY.get(b.building_type, 20),
                b.condition,
                b.id,
            )
        )
        return candidates[0]

    def apply_maintenance_work(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        building: BuildingData,
        tick: int,
    ) -> bool:
        """Repair a weathered or damaged building using small real material costs."""
        if building.status not in ("complete", "damaged") or building.condition >= 0.90:
            return False
        bdef = self.building_registry.get(building.building_type)
        if bdef.maintenance_cost and not spend_settlement_materials(
            settlement, bdef.maintenance_cost, ledger=self.ledger, is_maintenance=True
        ):
            return False
        building.condition = round(min(1.0, building.condition + 0.38), 3)
        if building.status == "damaged" and building.condition >= 0.45:
            building.status = "complete"
            self._recompute_settlement_capacities(settlement)
        self.dirty_buildings.add(building.id)
        self.dirty_settlements.add(settlement.id)
        return True

    def step_seasonal_maintenance_and_tiers(
        self,
        tiles: List[TileData],
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
        elapsed_ticks: int = SEASONAL_AUTOSAVE_TICKS,
    ) -> None:
        """
        Elapsed-time seasonal wear on buildings, tier promotions/demotions, and abandonment of empty settlements.
        Total wear scales strictly with elapsed_ticks / 90.0 rather than call frequency.
        """
        w = self.width
        season_scale = max(0.0, float(elapsed_ticks)) / float(SEASONAL_AUTOSAVE_TICKS)
        for s in self.settlements.values():
            if s.status == "abandoned":
                continue

            # 1. Elapsed-time seasonal wear on completed structures
            workshop_mit = 0.75 if self.has_completed_building(s.id, "basic_workshop") else 1.0
            if "improved_masonry" in s.discovered_tech_ids:
                workshop_mit *= 0.85
            for b in self.buildings_by_settlement.get(s.id, ()):
                if b.status not in ("complete", "damaged"):
                    continue
                bt = tiles[b.y * w + b.x]
                harsh = 1.45 if bt.seasonal_condition in ("freezing", "arid_heat") else 1.0
                decay = BUILDING_WEAR_PER_SEASON * season_scale * harsh * workshop_mit
                decay *= self.building_registry.get(b.building_type).wear
                b.condition = round(max(0.0, b.condition - decay), 4)
                if b.condition <= 0.0:
                    b.condition = 0.0
                    self.retire_building(b)
                    self.add_history(s, tick, "DECAY", f"{b.name} at ({b.x}, {b.y}) collapsed from disrepair.")
                elif b.condition < 0.20 and b.status == "complete":
                    b.status = "damaged"
                self.dirty_buildings.add(b.id)

            self._recompute_settlement_capacities(s)

            # 2. Abandonment check (0 residents for SETTLEMENT_ABANDON_TICKS+)
            if s.resident_count == 0:
                s.zero_pop_ticks += max(30, int(elapsed_ticks))
                if s.zero_pop_ticks >= SETTLEMENT_ABANDON_TICKS:
                    s.status = "abandoned"
                    s.abandoned_tick = tick
                    s.is_capital = False
                    # v0.7: Handle practical knowledge loss on settlement collapse (historical discovery log preserved)
                    if "written_archives" in s.discovered_tech_ids:
                        s.spell_archive = s.spell_archive[:1]
                    else:
                        s.spell_archive.clear()
                    s.mana_crystal_charge = 0.0
                    for b in self.buildings_by_settlement.get(s.id, ()):
                        b.status = "abandoned"
                        self.occupied_building_tiles.discard((b.x, b.y))
                        self.dirty_buildings.add(b.id)
                    # v0.7.1: Retire all active farm_plot rows of the abandoned settlement (keep settlement history!)
                    for fp in list(self.farms_by_settlement.get(s.id, ())):
                        self._retire_farm_plot(s.id, fp.id)
                    self._recompute_settlement_capacities(s)
                    msg = f"{s.name} ({s.tier.title()}) was abandoned and became historical ruins at tick {tick}."
                    self.add_history(s, tick, "ABANDONED", msg)
                    global_events.append(("SETTLEMENT", msg))
                    notifications.append(("SETTLEMENT_ABANDONED", f"SETTLEMENT ABANDONED — {s.name}", msg, None))
                    if chronicle_stats is not None:
                        chronicle_stats["settlements_abandoned"] += 1
                    self.dirty_settlements.add(s.id)
                continue
            else:
                s.zero_pop_ticks = 0

            # 3. Tier evaluation strictly requiring BOTH population AND completed infrastructure
            pop = s.resident_count
            new_tier = self.earned_tier(s)

            old_idx = _TIER_ORDER.index(s.tier)
            new_idx = _TIER_ORDER.index(new_tier)
            if new_idx > old_idx:
                s.tier = new_tier
                s.status = "active"
                msg = f"{s.name} grew into a {new_tier.title()} ({pop} residents, {s.buildings_complete} buildings)."
                self.add_history(s, tick, "TIER_UP", msg)
                global_events.append(("SETTLEMENT", msg))
                notifications.append(("SETTLEMENT_UPGRADED", f"SETTLEMENT GROWTH — {s.name}", msg, s.leader_id))
            elif new_idx < old_idx:
                s.tier = new_tier
                s.status = "declining"
                self.add_history(s, tick, "DECLINE", f"{s.name} declined to {new_tier.title()} ({pop} residents).")
            else:
                s.status = "declining" if (s.shortage_ticks >= 45 or s.legitimacy < 0.30) else "active"
            self.dirty_settlements.add(s.id)
