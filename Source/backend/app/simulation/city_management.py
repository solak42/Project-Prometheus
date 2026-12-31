"""Player-directed city building & management (v1.1): placement rules, demolition, repair, jobs, and settlers.

Pure simulation rules shared by the build menu (what is allowed) and the action itself (enforcing it), so the
two can never disagree. The engine wraps every action in the audited Observer Intervention pipeline.
"""

from __future__ import annotations

import math
from typing import Container, Dict, List, Optional, Set, Tuple

from app.models.schemas import (
    CITY_JOBS,
    BuildingData,
    BuildingDefinition,
    BuildOption,
    CitizenData,
    CityBuildOptions,
    CityRankGoal,
    MATERIAL_STORAGE_KEYS,
    SettlementData,
    SettlementTierType,
    TileData,
)
from app.simulation.agriculture import settlement_material_used, spend_settlement_materials
from app.simulation.settlements import _TIER_ORDER, SettlementSystem

# How far from the centre (in tiles) a city may build; it grows as the city does.
BUILD_REACH: Dict[SettlementTierType, int] = {
    "encampment": 4,
    "hamlet": 4,
    "village": 5,
    "town": 6,
    "city": 7,
}
WALL_REACH = 2  # Walls may stand this much further out than anything else.
MAX_OPEN_SITES = 8
SETTLER_FOOD_COST = 10
MAX_SETTLERS_PER_ORDER = 10
REPAIR_STEP = 0.38  # Condition restored per maintenance payment, as when residents repair.
REPAIRABLE_BELOW = 0.95
DEMOLISH_REFUND = 0.5
WORKING_STAGES = ("adolescence", "adulthood", "elderhood")

Tile = Tuple[int, int]


def require_city(ss: SettlementSystem, settlement_id: Optional[str]) -> SettlementData:
    s = ss.settlements.get(settlement_id or "")
    if s is None or s.status == "abandoned":
        raise ValueError("Choose an active city first.")
    return s


def require_building(ss: SettlementSystem, s: SettlementData, building_id: Optional[str]) -> BuildingData:
    b = ss.buildings.get(building_id or "")
    if b is None or b.settlement_id != s.id or b.status == "abandoned":
        raise ValueError("That building no longer stands.")
    return b


def _gate_blocks(blocked: Dict[Tile, str]) -> Set[Tile]:
    """What keeps a gate off a tile: anything but a road, which is where gates belong."""
    return {t for t, what in blocked.items() if what != "road"}


def _reachable_tiles(
    ss: SettlementSystem, s: SettlementData, tiles: List[TileData], blocked: Container[Tile], extra: int = 0,
    replacing: Container[Tile] = (),
) -> List[TileData]:
    """Free land within the city's reach, before any building-specific needs."""
    r = BUILD_REACH[s.tier] + extra
    centres = {(o.x, o.y) for o in ss.settlements.values() if o.status != "abandoned"}
    out: List[TileData] = []
    for y in range(max(0, s.y - r), min(ss.height, s.y + r + 1)):
        for x in range(max(0, s.x - r), min(ss.width, s.x + r + 1)):
            if (x - s.x) ** 2 + (y - s.y) ** 2 > r * r + 1:
                continue
            if (x, y) in centres or (
                (x, y) in ss.occupied_building_tiles and (x, y) not in replacing
            ) or (x, y) in blocked:
                continue
            t = tiles[y * ss.width + x]
            if t.biome != "water":
                out.append(t)
    return out


def _wall_tiles(
    ss: SettlementSystem, s: SettlementData, bdef: BuildingDefinition, tiles: List[TileData], blocked: Dict[Tile, str]
) -> List[TileData]:
    """Land for a wall or gate. It may take the place of another kind of wall, so gates and upgrades need no demolition."""
    others = {
        (b.x, b.y)
        for b in ss.buildings_by_settlement.get(s.id, ())
        if b.status != "abandoned" and b.building_type != bdef.id and ss.building_registry.get(b.building_type).category == "wall"
    }
    keep_off = _gate_blocks(blocked) if bdef.id == "gate" else blocked
    return _reachable_tiles(ss, s, tiles, keep_off, WALL_REACH, others)


# A harbour needs open water beside it: this many water tiles within two steps, one of them next door.
HARBOUR_WATER = 6


def _by_open_water(t: TileData, tiles: List[TileData], w: int, h: int) -> bool:
    if not any(
        0 <= t.x + dx < w and 0 <= t.y + dy < h and tiles[(t.y + dy) * w + t.x + dx].biome == "water" for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0))
    ):
        return False
    near = (tiles[y * w + x] for y in range(max(0, t.y - 2), min(h, t.y + 3)) for x in range(max(0, t.x - 2), min(w, t.x + 3)))
    return sum(1 for n in near if n.biome == "water") >= HARBOUR_WATER


def on_the_coast(ss: SettlementSystem, s: SettlementData, tiles: List[TileData]) -> bool:
    return any(_by_open_water(t, tiles, ss.width, ss.height) for t in _reachable_tiles(ss, s, tiles, ()))


def _suits(bdef: BuildingDefinition, t: TileData, tiles: List[TileData], w: int, h: int) -> bool:
    if bdef.id == "harbour" and not _by_open_water(t, tiles, w, h):
        return False
    moisture = t.base_moisture if t.base_moisture is not None else t.moisture
    return (
        not (bdef.id == "farm_plot" and t.biome == "mountain")
        and t.fertility >= bdef.min_fertility
        and moisture >= bdef.min_base_moisture
    )


def _shortfall(s: SettlementData, cost: Dict[str, int]) -> Dict[str, int]:
    return {m: q - int(getattr(s.reserves, m, 0)) for m, q in cost.items() if q > int(getattr(s.reserves, m, 0))}


def _payable_cost(s: SettlementData, bdef: BuildingDefinition) -> Tuple[Dict[str, int], Dict[str, int]]:
    """The recipe the city can pay for (else whichever is closest), and what it still lacks."""
    options = [bdef.material_costs] + ([bdef.alt_material_costs] if bdef.alt_material_costs else [])
    best = min(options, key=lambda c: sum(_shortfall(s, c).values()))
    return dict(best), _shortfall(s, best)


def _limit_reason(
    ss: SettlementSystem, s: SettlementData, bdef: BuildingDefinition, theme: str, free: bool
) -> Optional[str]:
    if bdef.id == "arcane_academy":
        if theme != "high_fantasy_isekai":
            return "Magic does not exist in this world."
        if not free and "arcane_academics" not in s.discovered_tech_ids:
            return "Your people must discover Arcane Academics first."
    standing = [b for b in ss.buildings_by_settlement.get(s.id, ()) if b.status != "abandoned"]
    if sum(1 for b in standing if b.building_type == bdef.id) >= bdef.max_per_settlement:
        return f"Limit reached ({bdef.max_per_settlement} per city)."
    if not free and bdef.category != "wall" and sum(
        1 for b in standing if b.status == "under_construction" and ss.building_registry.get(b.building_type).category != "wall"
    ) >= MAX_OPEN_SITES:
        return f"Finish some of your {MAX_OPEN_SITES} open building sites first."
    return None


def eligible_workers(ss: SettlementSystem, settlement_id: str) -> List[CitizenData]:
    return sorted(
        (
            c
            for c in ss.residents_by_settlement.get(settlement_id, ())
            if c.life_status == "alive" and c.life_stage in WORKING_STAGES and c.party_id is None
        ),
        key=lambda c: c.id,
    )


def repair_cost(ss: SettlementSystem, b: BuildingData) -> Dict[str, int]:
    steps = max(1, math.ceil((1.0 - b.condition) / REPAIR_STEP))
    return {m: q * steps for m, q in ss.building_registry.get(b.building_type).maintenance_cost.items()}


def demolition_refund(ss: SettlementSystem, b: BuildingData) -> Dict[str, int]:
    """Everything back for a cancelled site, half for a standing building. Free buildings return nothing."""
    paid = b.materials_paid
    if paid is None:
        # Raised before payments were recorded: assume the cheaper of both recipes, material by material.
        bdef = ss.building_registry.get(b.building_type)
        alt = bdef.alt_material_costs
        paid = {m: q if alt is None else min(q, alt.get(m, 0)) for m, q in bdef.material_costs.items()}
    share = 1.0 if b.status == "under_construction" else DEMOLISH_REFUND
    return {m: int(q * share) for m, q in paid.items() if int(q * share) > 0}


def rank_goal(ss: SettlementSystem, s: SettlementData) -> Optional[CityRankGoal]:
    """Needs of the current rank when they are no longer met, otherwise those of the next one up."""
    unmet = ss.tier_gaps(s, s.tier)
    if unmet:
        return CityRankGoal(tier=s.tier, at_risk=True, needs=unmet)
    above = _TIER_ORDER[_TIER_ORDER.index(s.tier) + 1 :]
    return CityRankGoal(tier=above[0], needs=ss.tier_gaps(s, above[0])) if above else None


def build_options(
    ss: SettlementSystem, s: SettlementData, tiles: List[TileData], blocked: Dict[Tile, str], theme: str, free: bool
) -> CityBuildOptions:
    land = _reachable_tiles(ss, s, tiles, blocked)
    options: List[BuildOption] = []
    for bdef in ss.building_registry.list_all():
        if bdef.id == "arcane_academy" and theme != "high_fantasy_isekai":
            continue
        reason = _limit_reason(ss, s, bdef, theme, free)
        spots = [] if reason else [
            [t.x, t.y]
            for t in (_wall_tiles(ss, s, bdef, tiles, blocked) if bdef.category == "wall" else land)
            if _suits(bdef, t, tiles, ss.width, ss.height)
        ]
        if not reason and not spots:
            reason = "Needs free land beside open water, within reach of the city." if bdef.id == "harbour" else "No suitable free land within reach."
        cost, missing = _payable_cost(s, bdef)
        options.append(
            BuildOption(
                building_type=bdef.id,
                name=bdef.name,
                description=bdef.description,
                cost={} if free else cost,
                missing={} if free else missing,
                blocked_reason=reason,
                tiles=spots,
                is_wall=bdef.category == "wall",
            )
        )
    standing = [b for b in ss.buildings_by_settlement.get(s.id, ()) if b.status != "abandoned"]
    return CityBuildOptions(
        settlement_id=s.id,
        options=options,
        worker_count=len(eligible_workers(ss, s.id)),
        settler_food_cost=0 if free else SETTLER_FOOD_COST,
        repair_costs={
            b.id: {} if free else repair_cost(ss, b)
            for b in standing
            if b.status != "under_construction" and b.condition < REPAIRABLE_BELOW
        },
        refunds={b.id: demolition_refund(ss, b) for b in standing},
        rank_goal=rank_goal(ss, s),
    )


def place_building(
    ss: SettlementSystem,
    s: SettlementData,
    building_type: Optional[str],
    x: Optional[int],
    y: Optional[int],
    tiles: List[TileData],
    blocked: Dict[Tile, str],
    theme: str,
    free: bool,
    tick: int,
    by_player: bool = True,
) -> BuildingData:
    """Lay a foundation for residents to build, paid from city reserves (or free, still unbuilt)."""
    bdef = ss.building_registry.definitions.get(building_type or "")
    if bdef is None:
        raise ValueError("Unknown building.")
    reason = _limit_reason(ss, s, bdef, theme, free)
    if reason:
        raise ValueError(reason)
    wall = bdef.category == "wall"
    land = _wall_tiles(ss, s, bdef, tiles, blocked) if wall else _reachable_tiles(ss, s, tiles, blocked)
    spot = next((t for t in land if (t.x, t.y) == (x, y)), None)
    if spot is None:
        raise ValueError(f"{s.name} cannot build there: the tile is taken, under water, or out of reach.")
    if not _suits(bdef, spot, tiles, ss.width, ss.height):
        raise ValueError(f"The land at ({x}, {y}) does not suit a {bdef.name}.")
    cost: Dict[str, int] = {}
    if not free:
        cost, missing = _payable_cost(s, bdef)
        if missing or not spend_settlement_materials(s, cost, ledger=ss.ledger):
            need = ", ".join(f"{q} more {m}" for m, q in missing.items())
            raise ValueError(f"{bdef.name} needs {need}.")
    old = next((o for o in ss.buildings_by_settlement.get(s.id, ()) if (o.x, o.y) == (x, y) and o.status != "abandoned"), None) if wall else None
    if old is not None:
        if (old.x, old.y) in ss.breached_tiles:
            raise ValueError(f"{old.name} cannot be replaced while it is under attack.")
        demolish_building(ss, s, old, tick)
    b = ss._create_building_site(s, bdef.id, spot.x, spot.y)
    b.player_ordered = by_player
    b.materials_paid = cost
    if not wall and by_player:
        ss.add_history(s, tick, "CONSTRUCTION", f"The Observer ordered a {bdef.name} at ({spot.x}, {spot.y}).")
    return b


def place_walls(
    ss: SettlementSystem,
    s: SettlementData,
    building_type: Optional[str],
    path: Optional[List[Tile]],
    tiles: List[TileData],
    blocked: Dict[Tile, str],
    theme: str,
    free: bool,
    tick: int,
) -> Tuple[List[BuildingData], Optional[str]]:
    """Lay a line of wall, skipping tiles that cannot hold it. Returns the sections and why the line stopped early."""
    bdef = ss.building_registry.definitions.get(building_type or "")
    if bdef is None or bdef.category != "wall":
        raise ValueError("Choose a kind of wall first.")
    if not path:
        raise ValueError("Choose where the wall should run.")
    open_land = {(t.x, t.y) for t in _wall_tiles(ss, s, bdef, tiles, blocked)}
    laid: List[BuildingData] = []
    problem: Optional[str] = None
    for x, y in dict.fromkeys(tuple(t) for t in path):
        if (x, y) not in open_land:
            continue
        try:
            laid.append(place_building(ss, s, bdef.id, x, y, tiles, blocked, theme, free, tick))
        except ValueError as err:
            problem = str(err)
            break
    if not laid:
        raise ValueError(problem or f"{s.name} cannot build a wall there: the land is taken, under water, or out of reach.")
    ss.add_history(s, tick, "CONSTRUCTION", f"The Observer ordered {len(laid)} sections of {bdef.name}.")
    return laid, problem


def demolish_building(ss: SettlementSystem, s: SettlementData, b: BuildingData, tick: int) -> Dict[str, int]:
    """Remove a building or cancel a site, returning what fits in storage. The record is kept as history."""
    was_site = b.status == "under_construction"
    refund = demolition_refund(ss, b)
    ss.retire_building(b)
    if s.management.priority_building_id == b.id:
        s.management.priority_building_id = None
    ss._recompute_settlement_capacities(s)
    returned: Dict[str, int] = {}
    room = max(0, s.reserves.material_capacity - settlement_material_used(s))
    for m, q in refund.items():
        take = min(q, room) if m in MATERIAL_STORAGE_KEYS else 0
        if take > 0:
            setattr(s.reserves, m, int(getattr(s.reserves, m)) + take)
            returned[m] = take
            room -= take
    ss.ledger.spent_on_construction -= sum(returned.values())
    ss.add_history(s, tick, "DEMOLITION", f"{b.name} at ({b.x}, {b.y}) was {'cancelled' if was_site else 'demolished'}.")
    return returned


def repair_building(ss: SettlementSystem, s: SettlementData, b: BuildingData, free: bool, tick: int) -> Dict[str, int]:
    if b.status == "under_construction" or b.condition >= REPAIRABLE_BELOW:
        raise ValueError(f"{b.name} does not need repairs.")
    if (b.x, b.y) in ss.breached_tiles:
        raise ValueError(f"{b.name} cannot be repaired while it is under attack.")
    cost = {} if free else repair_cost(ss, b)
    if cost and not spend_settlement_materials(s, cost, ledger=ss.ledger, is_maintenance=True):
        need = ", ".join(f"{q} more {m}" for m, q in _shortfall(s, cost).items())
        raise ValueError(f"Repairing {b.name} needs {need}.")
    b.condition = 1.0
    b.status = "complete"
    ss.dirty_buildings.add(b.id)
    ss._recompute_settlement_capacities(s)
    ss.add_history(s, tick, "BUILDING", f"{b.name} at ({b.x}, {b.y}) was fully repaired.")
    return cost


def set_workers(ss: SettlementSystem, s: SettlementData, workers: Optional[Dict[str, int]]) -> Dict[str, int]:
    wanted = workers or {}
    if any(job not in CITY_JOBS for job in wanted) or any(n < 0 for n in wanted.values()):
        raise ValueError("Unknown job or negative number of workers.")
    available = len(eligible_workers(ss, s.id))
    if sum(wanted.values()) > available:
        raise ValueError(f"{s.name} only has {available} residents able to work.")
    s.management.workers = {job: wanted[job] for job in CITY_JOBS if wanted.get(job, 0) > 0}
    ss.dirty_settlements.add(s.id)
    return dict(s.management.workers)


def charge_settlers(ss: SettlementSystem, s: SettlementData, count: Optional[int], free: bool) -> int:
    """Validate and pay for new settlers. Returns how many to bring in."""
    n = int(count or 1)
    if not 1 <= n <= MAX_SETTLERS_PER_ORDER:
        raise ValueError(f"Between 1 and {MAX_SETTLERS_PER_ORDER} settlers can join at a time.")
    if free:
        return n
    if len(ss.residents_by_settlement.get(s.id, ())) + n > s.housing_capacity:
        raise ValueError(f"{s.name} needs more housing before new settlers will come.")
    price = n * SETTLER_FOOD_COST
    if s.reserves.food < price:
        raise ValueError(f"Settling {n} takes {price} food; {s.name} has {s.reserves.food}.")
    s.reserves.food -= price
    ss.ledger.withdrawn_from_reserves += price
    ss.dirty_settlements.add(s.id)
    return n


def assign_jobs(ss: SettlementSystem) -> Dict[str, str]:
    """Citizen id -> job for cities whose workforce the player directs. Empty for every other city."""
    jobs: Dict[str, str] = {}
    for s in ss.settlements.values():
        if s.status == "abandoned" or not s.management.workers:
            continue
        pool = iter(eligible_workers(ss, s.id))
        for job in CITY_JOBS:
            for _ in range(s.management.workers.get(job, 0)):
                c = next(pool, None)
                if c is None:
                    break
                jobs[c.id] = job
    return jobs
