"""
Phase E (v1.1): Physical Road Network — Organic Construction, Maintenance & Travel Efficiency.

Roads are physically constructed between settlements using actual harvested timber and stone
from settlement reserves plus resident labor ticks. Completed roads reduce terrain travel cost
for caravans and travelers, gradually deteriorate over time, and require real materials to repair.
"""

from __future__ import annotations

import heapq
from typing import Dict, List, Optional, Set, Tuple

from app.models.schemas import (
    CitizenData,
    NotificationCategoryType,
    RoadSegmentData,
    SettlementData,
    TileData,
    TradeRouteData,
)
from app.simulation.settlements import ResourceLedger

ROAD_CADENCE_TICKS = 30
ROAD_MAINTENANCE_CADENCE_TICKS = 90

# Real material costs per road type (deducted from settlement reserves & audited in ResourceLedger)
ROAD_MATERIAL_COSTS: Dict[str, Dict[str, int]] = {
    "dirt_road": {"timber": 3, "stone": 1},
    "stone_road": {"timber": 4, "stone": 6},
}

# Travel cost multipliers on completed roads (< 1.0 = faster travel)
ROAD_SPEED_MULTIPLIER: Dict[str, float] = {
    "dirt_road": 0.72,
    "stone_road": 0.55,
}

_BIOME_PATH_COST: Dict[str, float] = {
    "plains": 1.0,
    "forest": 1.45,
    "desert": 1.65,
    "mountain": 2.35,
}


def compute_road_path(
    tiles: List[TileData],
    width: int,
    height: int,
    start: Tuple[int, int],
    goal: Tuple[int, int],
    max_expansions: int = 1600,
) -> Optional[List[List[int]]]:
    """Deterministic A* land pathfinder avoiding water tiles."""
    if start == goal:
        return [[start[0], start[1]]]
    sx, sy = start
    gx, gy = goal
    if not (0 <= sx < width and 0 <= sy < height and 0 <= gx < width and 0 <= gy < height):
        return None
    if tiles[sy * width + sx].biome == "water" or tiles[gy * width + gx].biome == "water":
        return None

    open_heap: List[Tuple[float, float, int, int]] = [(float(abs(gx - sx) + abs(gy - sy)), 0.0, sx, sy)]
    came_from: Dict[Tuple[int, int], Tuple[int, int]] = {}
    g_score: Dict[Tuple[int, int], float] = {(sx, sy): 0.0}
    expansions = 0

    while open_heap and expansions < max_expansions:
        _, cur_g, cx, cy = heapq.heappop(open_heap)
        if (cx, cy) == (gx, gy):
            path: List[List[int]] = [[cx, cy]]
            node = (cx, cy)
            while node in came_from:
                node = came_from[node]
                path.append([node[0], node[1]])
            path.reverse()
            return path
        if cur_g > g_score.get((cx, cy), 1e18):
            continue
        expansions += 1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            t = tiles[ny * width + nx]
            if t.biome == "water":
                continue
            step_cost = _BIOME_PATH_COST.get(t.biome, 1.3)
            tentative = cur_g + step_cost
            if tentative < g_score.get((nx, ny), 1e18):
                g_score[(nx, ny)] = tentative
                came_from[(nx, ny)] = (cx, cy)
                h = float(abs(gx - nx) + abs(gy - ny))
                heapq.heappush(open_heap, (tentative + h, tentative, nx, ny))
    return None


class RoadSystem:
    """Manages physically constructed, maintained inter-settlement roads."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.roads: Dict[str, RoadSegmentData] = {}
        self.dirty_roads: Set[str] = set()
        self.road_tile_multiplier: Dict[Tuple[int, int], float] = {}
        self._pair_index: Dict[Tuple[str, str], str] = {}
        self._next_road_seq: int = 1

    @staticmethod
    def _pair_key(a: str, b: str) -> Tuple[str, str]:
        return (a, b) if a < b else (b, a)

    def load_state(self, roads: List[RoadSegmentData]) -> None:
        self.roads = {r.id: r for r in sorted(roads, key=lambda x: x.id)}
        self.dirty_roads.clear()
        mx = 0
        for rid in self.roads:
            if rid.startswith("rd-"):
                try:
                    mx = max(mx, int(rid.split("-", 1)[1]))
                except ValueError:
                    pass
        self._next_road_seq = mx + 1
        self._rebuild_indices()

    def _rebuild_indices(self) -> None:
        self._pair_index.clear()
        self.road_tile_multiplier.clear()
        for r in sorted(self.roads.values(), key=lambda x: x.id):
            if r.status != "abandoned":
                self._pair_index[self._pair_key(r.settlement_a_id, r.settlement_b_id)] = r.id
            if r.status in ("complete", "damaged"):
                base_mult = ROAD_SPEED_MULTIPLIER.get(r.road_type, 0.72)
                eff_mult = base_mult if r.status == "complete" else min(0.90, base_mult + 0.14)
                for pt in r.tiles:
                    if len(pt) == 2:
                        key = (int(pt[0]), int(pt[1]))
                        prev = self.road_tile_multiplier.get(key, 1.0)
                        if eff_mult < prev:
                            self.road_tile_multiplier[key] = eff_mult

    def get_travel_multiplier(self, x: int, y: int) -> float:
        """Return travel cost multiplier for tile (x, y); 1.0 if no active road."""
        return self.road_tile_multiplier.get((x, y), 1.0)

    def create_observer_road(
        self,
        world_id: str,
        sa: SettlementData,
        sb: SettlementData,
        tiles: List[TileData],
        tick: int,
        road_type: str = "stone_road",
    ) -> RoadSegmentData:
        """Create a completed audited Observer road between two settlements."""
        if sa.id == sb.id:
            raise ValueError("Cannot build a road from a settlement to itself.")
        pkey = self._pair_key(sa.id, sb.id)
        existing_id = self._pair_index.get(pkey)
        if existing_id and existing_id in self.roads:
            existing = self.roads[existing_id]
            if existing.status == "complete" and existing.road_type == road_type:
                raise ValueError(f"A completed {road_type} already connects {sa.name} and {sb.name}.")

        path = compute_road_path(tiles, self.width, self.height, (sa.x, sa.y), (sb.x, sb.y))
        if path is None or len(path) < 2:
            raise ValueError(f"No passable land route exists between {sa.name} and {sb.name}.")

        if existing_id and existing_id in self.roads:
            rd = self.roads[existing_id]
            rd.road_type = "stone_road" if road_type == "stone_road" else "dirt_road"
            rd.status = "complete"
            rd.tiles = path
            rd.work_required = round(max(6.0, len(path) * 0.8), 2)
            rd.work_progress = rd.work_required
            rd.condition = 1.0
            rd.built_tick = tick
            rd.observer_built = True
            self.dirty_roads.add(rd.id)
            self._rebuild_indices()
            return rd

        rid = f"rd-{self._next_road_seq:04d}"
        self._next_road_seq += 1
        req_work = round(max(6.0, len(path) * 0.8), 2)
        rd = RoadSegmentData(
            id=rid,
            world_id=world_id,
            settlement_a_id=sa.id,
            settlement_b_id=sb.id,
            settlement_a_name=sa.name,
            settlement_b_name=sb.name,
            road_type="stone_road" if road_type == "stone_road" else "dirt_road",
            status="complete",
            tiles=path,
            work_progress=req_work,
            work_required=req_work,
            condition=1.0,
            built_tick=tick,
            observer_built=True,
        )
        self.roads[rid] = rd
        self.dirty_roads.add(rid)
        self._rebuild_indices()
        return rd

    def step(
        self,
        tick: int,
        world_id: str,
        tiles: List[TileData],
        settlements: Dict[str, SettlementData],
        residents_by_settlement: Dict[str, List[CitizenData]],
        trade_routes: Dict[str, TradeRouteData],
        ledger: ResourceLedger,
        dirty_settlements: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
    ) -> None:
        """Advance organic road initiation, labor construction, wear, and maintenance."""
        if tick <= 0 or (tick % ROAD_CADENCE_TICKS != 0):
            return

        indices_dirty = False

        # 1. Advance construction labor on active road projects
        for rid in sorted(self.roads.keys()):
            rd = self.roads[rid]
            if rd.status != "under_construction":
                continue
            sa = settlements.get(rd.settlement_a_id)
            sb = settlements.get(rd.settlement_b_id)
            workers = 0
            for s in (sa, sb):
                if s is None or s.status == "abandoned":
                    continue
                for c in residents_by_settlement.get(s.id, ()):
                    if c.life_status == "alive" and c.life_stage in ("adolescence", "adulthood"):
                        workers += 1
            if workers <= 0:
                continue
            # Bounded labor contribution proportional to real adult workforce
            labor_gain = min(6.0, max(1.0, workers * 0.35))
            rd.work_progress = round(min(rd.work_required, rd.work_progress + labor_gain), 2)
            self.dirty_roads.add(rid)
            if rd.work_progress >= rd.work_required:
                rd.status = "complete"
                rd.built_tick = tick
                rd.condition = 1.0
                indices_dirty = True
                label = "Stone Road" if rd.road_type == "stone_road" else "Dirt Road"
                msg = f"{label} completed linking {rd.settlement_a_name} and {rd.settlement_b_name} ({len(rd.tiles)} tiles)."
                global_events.append(("ROAD", msg))
                notifications.append(("ROAD_COMPLETED", f"ROAD COMPLETED — {label}", msg, None))

        # 2. Organic road initiation between active traded or neighboring settlements
        active_setts = sorted(
            [s for s in settlements.values() if s.status != "abandoned" and s.resident_count >= 3],
            key=lambda s: s.id,
        )
        candidate_pairs: List[Tuple[SettlementData, SettlementData]] = []
        seen_pairs: Set[Tuple[str, str]] = set()

        # Priority A: Active trade routes
        for tr in sorted(trade_routes.values(), key=lambda x: (-x.trips_completed, x.id)):
            if tr.trips_completed < 1:
                continue
            sa = settlements.get(tr.settlement_a_id)
            sb = settlements.get(tr.settlement_b_id)
            if sa and sb and sa.status != "abandoned" and sb.status != "abandoned":
                pk = self._pair_key(sa.id, sb.id)
                if pk not in self._pair_index and pk not in seen_pairs:
                    seen_pairs.add(pk)
                    candidate_pairs.append((sa, sb))

        # Priority B: Nearby settlements within 18 tiles
        for i in range(len(active_setts)):
            sa = active_setts[i]
            for j in range(i + 1, len(active_setts)):
                sb = active_setts[j]
                if abs(sa.x - sb.x) + abs(sa.y - sb.y) > 18:
                    continue
                pk = self._pair_key(sa.id, sb.id)
                if pk not in self._pair_index and pk not in seen_pairs:
                    seen_pairs.add(pk)
                    candidate_pairs.append((sa, sb))

        # Initiate at most 1 new organic road per cadence to avoid bursts
        for sa, sb in candidate_pairs:
            # Prefer stone road if initiating settlement has abundant stone & timber, else dirt road
            chosen_type: Optional[str] = None
            payer: Optional[SettlementData] = None
            for cand_payer in (sa, sb):
                sc = ROAD_MATERIAL_COSTS["stone_road"]
                dc = ROAD_MATERIAL_COSTS["dirt_road"]
                if (
                    cand_payer.tier in ("village", "town", "city")
                    and cand_payer.reserves.stone >= sc["stone"] + 2
                    and cand_payer.reserves.timber >= sc["timber"] + 2
                ):
                    chosen_type = "stone_road"
                    payer = cand_payer
                    break
                if (
                    cand_payer.reserves.timber >= dc["timber"] + 2
                    and cand_payer.reserves.stone >= dc["stone"]
                ):
                    chosen_type = "dirt_road"
                    payer = cand_payer
                    break
            if chosen_type is None or payer is None:
                continue

            path = compute_road_path(tiles, self.width, self.height, (sa.x, sa.y), (sb.x, sb.y))
            if path is None or len(path) < 2 or len(path) > 36:
                continue

            costs = ROAD_MATERIAL_COSTS[chosen_type]
            payer.reserves.timber -= costs["timber"]
            payer.reserves.stone -= costs["stone"]
            ledger.spent_on_construction += costs["timber"] + costs["stone"]
            dirty_settlements.add(payer.id)

            rid = f"rd-{self._next_road_seq:04d}"
            self._next_road_seq += 1
            rd = RoadSegmentData(
                id=rid,
                world_id=world_id,
                settlement_a_id=sa.id,
                settlement_b_id=sb.id,
                settlement_a_name=sa.name,
                settlement_b_name=sb.name,
                road_type="stone_road" if chosen_type == "stone_road" else "dirt_road",
                status="under_construction",
                tiles=path,
                work_progress=0.0,
                work_required=round(max(6.0, len(path) * 0.8), 2),
                condition=1.0,
                built_tick=None,
                observer_built=False,
            )
            self.roads[rid] = rd
            self.dirty_roads.add(rid)
            indices_dirty = True
            global_events.append(
                (
                    "ROAD",
                    f"{payer.name} committed {costs['timber']} timber & {costs['stone']} stone to build a {chosen_type.replace('_', ' ')} to {sb.name if payer.id == sa.id else sa.name}.",
                )
            )
            break

        # 3. Seasonal deterioration & resource-conserving maintenance
        if tick % ROAD_MAINTENANCE_CADENCE_TICKS == 0:
            for rid in sorted(self.roads.keys()):
                rd = self.roads[rid]
                if rd.status not in ("complete", "damaged"):
                    continue
                wear = 0.014 if rd.road_type == "stone_road" else 0.024
                rd.condition = round(max(0.0, rd.condition - wear), 3)
                sa = settlements.get(rd.settlement_a_id)
                sb = settlements.get(rd.settlement_b_id)

                if rd.condition < 0.58:
                    repaired = False
                    for maintainer in (sa, sb):
                        if maintainer is None or maintainer.status == "abandoned":
                            continue
                        if rd.road_type == "stone_road" and maintainer.reserves.stone >= 1:
                            maintainer.reserves.stone -= 1
                            ledger.spent_on_maintenance += 1
                            dirty_settlements.add(maintainer.id)
                            repaired = True
                            break
                        if rd.road_type == "dirt_road" and maintainer.reserves.timber >= 1:
                            maintainer.reserves.timber -= 1
                            ledger.spent_on_maintenance += 1
                            dirty_settlements.add(maintainer.id)
                            repaired = True
                            break
                    if repaired:
                        rd.condition = round(min(1.0, rd.condition + 0.35), 3)
                        if rd.status == "damaged" and rd.condition >= 0.45:
                            rd.status = "complete"
                            indices_dirty = True

                if rd.condition <= 0.05:
                    rd.status = "abandoned"
                    indices_dirty = True
                    global_events.append(
                        (
                            "ROAD",
                            f"The neglected road between {rd.settlement_a_name} and {rd.settlement_b_name} fell into ruin.",
                        )
                    )
                elif rd.condition < 0.35 and rd.status == "complete":
                    rd.status = "damaged"
                    indices_dirty = True
                self.dirty_roads.add(rid)

        if indices_dirty:
            self._rebuild_indices()
