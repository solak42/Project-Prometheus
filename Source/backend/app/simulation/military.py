"""Walls, towers, armies, raids and sieges (v1.1).

Soldiers are real residents: they leave the workforce, eat, get hurt and can die. Raiders come from beyond the map
and only ever threaten cities whose player asked for them. Nothing here runs in a world without armies or raids.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from app.models.schemas import (
    ArmyData,
    ArmyUnitOption,
    BuildingData,
    CitizenData,
    MonsterEntityData,
    SettlementData,
    SoldierData,
    TileData,
)
from app.simulation.agriculture import spend_settlement_materials
from app.simulation.rng import FastRNG
from app.simulation.settlements import SettlementSystem

Tile = Tuple[int, int]


@dataclass(frozen=True)
class UnitSpec:
    name: str
    description: str
    food: int
    materials: Dict[str, int]
    attack: float
    defense: float
    vs_monsters: float = 1.0
    needs: Optional[str] = None


UNITS: Dict[str, UnitSpec] = {
    "spearman": UnitSpec("Spearman", "Cheap and steady. Strong against monsters.", 5, {"timber": 4}, 1.0, 1.1, 1.5),
    "archer": UnitSpec("Archer", "Hits hard but falls easily. Best beside your own walls and towers.", 5, {"timber": 6}, 1.2, 0.75),
    "horseman": UnitSpec(
        "Horseman", "Rides twice as fast in an army of its own. Runs down archers, fears spears, and is poor at sieges. Needs a stable.",
        12, {"timber": 8}, 1.5, 1.2, 1.1, "stable",
    ),
    "swordsman": UnitSpec("Swordsman", "Your strongest soldier. Needs a blacksmith.", 6, {"timber": 2, "ore": 6}, 1.55, 1.5, 1.0, "smithy"),
}

# How much punishment a standing defence takes, and how reluctant enemies are to go through it (in steps of detour).
WALL_HP = {"palisade": 70.0, "stone_wall": 220.0, "gate": 100.0}
WALL_DETOUR = {"palisade": 10, "stone_wall": 30, "gate": 7}

# Spears hold off riders and riders run down archers: the bonus when that is all the enemy has.
SPEAR_VS_HORSE = 0.45
HORSE_VS_BOW = 0.4
HORSE_IN_SIEGE = 0.6
HORSE_AT_SEA = 0.5
# Days of detour an army accepts before it takes to its ships.
BOARDING = 3

MAX_ARMIES_PER_CITY = 3
MAX_SOLDIERS = 40
MAX_TRAIN = 10
CIVILIANS_KEPT = 2
MUSTER_TICKS = 5
RATION_FOOD = 8
RATION_WATER = 12
# Close enough that a home guard fights under its own towers.
GUARD_RANGE = 4
RETREAT_HEALTH = 0.3
HIT_SCALE = 0.22

RAIDER_HP = 40.0
RAIDER_ATTACK = 10.0
RAID_GRACE_TICKS = 90
RAID_CADENCE_TICKS = 30
RAID_CHANCE = 0.4
RAID_FLEE_SHARE = 0.3
SACK_TICKS = 4

TOWER_RANGE = 4
TOWER_DAMAGE = 14.0
CAPTURED_LEGITIMACY = 0.45


@dataclass
class WarContext:
    """Everything a tick of warfare may read or change, handed over by the engine."""

    tick: int
    world_id: str
    seed: str
    theme: str
    tiles: List[TileData]
    ss: SettlementSystem
    citizen_by_id: Dict[str, CitizenData]
    monsters: Dict[str, MonsterEntityData]
    combat: Any
    crafting: Any
    fauna: Any
    governance: Any
    conflicts: Any
    dirty_citizens: Set[str]
    dirty_monsters: Set[str]
    dirty_tiles: Set[int]
    notifications: List[Tuple[Any, str, str, Optional[str]]]
    events: List[Tuple[str, str]]
    # Settles inheritance, family and population records for someone who has just died.
    bury: Callable[[CitizenData, str], None]
    rebuild_territory: Callable[[], None]
    combat_records: List[Any] = field(default_factory=list)
    diplomacy: Dict[str, Any] = field(default_factory=dict)
    dirty_diplomacy: Set[str] = field(default_factory=set)
    # The player's cities while rival kingdoms act; news that touches none of them stays in the chronicle.
    yours: Optional[Set[str]] = None

    def announce(self, title: str, message: str, city_id: Optional[str] = None) -> None:
        self.events.append(("CONFLICT", message))
        if city_id is not None and self.yours is not None and city_id not in self.yours:
            return
        self.notifications.append(("FACTION_CONFLICT", title, message, None))


def apart(ax: int, ay: int, bx: int, by: int) -> int:
    return max(abs(ax - bx), abs(ay - by))


def people(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


class MilitarySystem:
    def __init__(self) -> None:
        self.armies: Dict[str, ArmyData] = {}
        self.dirty: Set[str] = set()
        self.deleted: Set[str] = set()
        # Tower shots of the latest tick, for display only: (from x, from y, to x, to y).
        self.shots: List[Tuple[int, int, int, int]] = []
        # Merchants on the road, who cannot be enlisted. Kept current by the engine.
        self.travelling: Set[str] = set()
        self._seq = 1
        # Pairs of armies that already traded blows this tick.
        self._clashed: Set[Tuple[str, str]] = set()

    def load_state(self, armies: List[ArmyData]) -> None:
        self.armies = {a.id: a for a in sorted(armies, key=lambda a: a.id)}
        self.dirty.clear()
        self.deleted.clear()
        self.shots = []
        self._seq = 1 + max((int(a.id.split("-")[1]) for a in armies), default=0)

    # ── Lookups ──────────────────────────────────────────────────────────────

    def of_city(self, settlement_id: str) -> List[ArmyData]:
        return [a for a in self.armies.values() if a.side == "city" and a.home_settlement_id == settlement_id]

    def breached_tiles(self) -> Set[Tile]:
        """Walls that armies or raiders are breaking down at the moment."""
        return {
            (a.path[0][0], a.path[0][1]) for a in self.armies.values() if a.status == "fighting" and a.path and a.order == "attack"
        }

    def raiders(self) -> List[ArmyData]:
        return [a for a in self.armies.values() if a.side == "raiders"]

    def enemies(self, ctx: WarContext, a: ArmyData) -> List[ArmyData]:
        """Armies of other realms in the field that this one may fight: open war, or one is after the other."""
        home = ctx.ss.settlements.get(a.home_settlement_id)
        out = []
        for b in self.armies.values():
            other = ctx.ss.settlements.get(b.home_settlement_id)
            if b.side != "city" or b.id == a.id or home is None or other is None or other.id == home.id:
                continue
            if home.polity_id is not None and home.polity_id == other.polity_id:
                continue
            if self.is_home(b, other) and not self.is_home(a, other):
                continue  # Behind its own walls; that takes a siege.
            if self._after(ctx, a, b, other) or self._after(ctx, b, a, home) or (
                home.polity_id and other.polity_id and ctx.conflicts.between(home.polity_id, other.polity_id) is not None
            ):
                out.append(b)
        return out

    @staticmethod
    def _after(ctx: WarContext, a: ArmyData, b: ArmyData, home_of_b: SettlementData) -> bool:
        if a.target_kind == "army":
            return a.target_id == b.id
        goal = ctx.ss.settlements.get(a.target_id or "") if a.target_kind == "settlement" else None
        return goal is not None and (goal.id == home_of_b.id or (goal.polity_id is not None and goal.polity_id == home_of_b.polity_id))

    @staticmethod
    def is_home(a: ArmyData, s: Optional[SettlementData]) -> bool:
        return s is not None and apart(a.x, a.y, s.x, s.y) <= 2

    @staticmethod
    def _walls(ss: SettlementSystem) -> Dict[Tile, BuildingData]:
        return {
            (b.x, b.y): b
            for blds in ss.buildings_by_settlement.values()
            for b in blds
            if b.building_type in WALL_HP and b.status in ("complete", "damaged")
        }

    def _soldiers(self, a: ArmyData, ctx: WarContext) -> List[Tuple[SoldierData, CitizenData]]:
        return [(s, ctx.citizen_by_id[s.citizen_id]) for s in a.soldiers]

    @staticmethod
    def _health(roster: List[Tuple[SoldierData, CitizenData]]) -> float:
        return sum(c.health / max(1.0, c.max_health) for _, c in roster) / max(1, len(roster))

    def _refresh(self, a: ArmyData, citizen_by_id: Dict[str, CitizenData], combat: Any, crafting: Any, theme: str) -> None:
        """Recompute the numbers shown to the player."""
        if a.side == "raiders":
            a.power = int(round(a.count * RAIDER_ATTACK))
            return
        roster = [(s, citizen_by_id[s.citizen_id]) for s in a.soldiers if s.citizen_id in citizen_by_id]
        a.count = len(roster)
        a.health = round(self._health(roster), 3)
        a.power = int(
            round(
                sum(
                    combat.compute_citizen_combat_profile(c, crafting, theme).attack
                    * UNITS[s.unit].attack
                    * (0.5 + 0.5 * c.health / max(1.0, c.max_health))
                    for s, c in roster
                )
            )
        )

    # ── Orders ───────────────────────────────────────────────────────────────

    def recruits(self, ss: SettlementSystem, s: SettlementData) -> List[CitizenData]:
        """Residents fit to serve, strongest first, always leaving a few adults at home."""
        adults = [
            c
            for c in ss.residents_by_settlement.get(s.id, ())
            if c.life_status == "alive" and c.life_stage == "adulthood" and c.party_id is None and c.id not in self.travelling
        ]
        fit = [c for c in adults if c.health >= c.max_health * 0.5 and not c.pregnancy_ticks_remaining]
        fit.sort(key=lambda c: (-(c.attributes.STR + c.attributes.VIT + c.level), c.id))
        return fit[: max(0, len(adults) - CIVILIANS_KEPT)]

    def unit_options(self, ss: SettlementSystem, s: SettlementData, free: bool) -> List[ArmyUnitOption]:
        out = []
        for uid, u in UNITS.items():
            cost = {} if free else {"food": u.food, **u.materials}
            reason = None
            if not ss.has_completed_building(s.id, "barracks"):
                reason = "Build a barracks first."
            elif u.needs and not ss.has_completed_building(s.id, u.needs):
                reason = f"Needs a {ss.building_registry.get(u.needs).name}."
            elif not self.recruits(ss, s):
                reason = "No one is free to serve. A city always keeps a few adults at home."
            out.append(
                ArmyUnitOption(
                    unit=uid,
                    name=u.name,
                    description=u.description,
                    cost=cost,
                    missing={m: q - int(getattr(s.reserves, m)) for m, q in cost.items() if q > int(getattr(s.reserves, m))},
                    blocked_reason=reason,
                )
            )
        return out

    def train(
        self, ctx: WarContext, s: SettlementData, unit: Optional[str], count: Optional[int], army_id: Optional[str], free: bool
    ) -> Tuple[ArmyData, int]:
        spec = UNITS.get(unit or "")
        if spec is None:
            raise ValueError("Unknown kind of soldier.")
        n = int(count or 1)
        if not 1 <= n <= MAX_TRAIN:
            raise ValueError(f"Train between 1 and {MAX_TRAIN} soldiers at a time.")
        option = next(o for o in self.unit_options(ctx.ss, s, free) if o.unit == unit)
        if option.blocked_reason:
            raise ValueError(option.blocked_reason)
        pool = self.recruits(ctx.ss, s)
        if len(pool) < n:
            raise ValueError(f"Only {people(len(pool), 'resident is', 'residents are')} free to serve in {s.name}.")

        mine = self.of_city(s.id)
        open_ = [a for a in mine if self.is_home(a, s) and len(a.soldiers) + n <= MAX_SOLDIERS]
        # Riders keep to themselves while there is room for another army, or they would lose their speed.
        rides = unit == "horseman"
        alike = [a for a in open_ if (self.mounted(a) if a.soldiers else rides) == rides]
        choice = alike or (open_ if len(mine) >= MAX_ARMIES_PER_CITY else [])
        army = next((a for a in choice if a.id == army_id), choice[0] if choice else None)
        if army is None and len(mine) >= MAX_ARMIES_PER_CITY:
            raise ValueError(f"{s.name} already has {MAX_ARMIES_PER_CITY} armies. Bring one home to add soldiers.")

        if not free:
            food = spec.food * n
            if s.reserves.food < food:
                raise ValueError(f"Training needs {food} food; {s.name} has {s.reserves.food}.")
            goods = {m: q * n for m, q in spec.materials.items()}
            if not spend_settlement_materials(s, goods, ledger=ctx.ss.ledger):
                raise ValueError(f"{s.name} does not have the materials to equip {people(n, 'soldier', 'soldiers')}.")
            s.reserves.food -= food
            ctx.ss.ledger.withdrawn_from_reserves += food

        if army is None:
            army = ArmyData(
                id=f"army-{self._seq:04d}", world_id=ctx.world_id, name=self._army_name(s, mine, rides), home_settlement_id=s.id,
                x=s.x, y=s.y, post_x=s.x, post_y=s.y, formed_tick=ctx.tick,
            )
            self._seq += 1
            self.armies[army.id] = army
        for c in pool[:n]:
            army.soldiers.append(SoldierData(citizen_id=c.id, unit=unit))
            c.party_id = army.id
            c.x, c.y = army.x, army.y
            self._set_action(c, "soldier_guard", f"Enlisted in {army.name} as a {spec.name.lower()}.", ctx)
        army.ready_tick = max(army.ready_tick, ctx.tick + MUSTER_TICKS)
        army.status = "mustering"
        ctx.ss.dirty_settlements.add(s.id)
        self._changed(army, ctx)
        return army, n

    @staticmethod
    def _army_name(s: SettlementData, existing: List[ArmyData], rides: bool = False) -> str:
        taken = {a.name for a in existing}
        return next(n for n in (f"{s.name} {k}" for k in (("Riders",) if rides else ()) + ("Guard", "Second", "Third", "Fourth")) if n not in taken)

    @staticmethod
    def mounted(a: ArmyData) -> bool:
        """An army of riders alone; anyone on foot sets the pace for all."""
        return bool(a.soldiers) and all(s.unit == "horseman" for s in a.soldiers)

    @staticmethod
    def at_sea(ctx: WarContext, x: int, y: int) -> bool:
        return ctx.tiles[y * ctx.ss.width + x].biome == "water"

    def can_sail(self, ctx: WarContext, a: ArmyData) -> bool:
        """Its city has a harbour, or it already came by ship and can go back the same way."""
        return a.side == "city" and (a.ships or ctx.ss.has_completed_building(a.home_settlement_id, "harbour"))

    def days_to(self, ctx: WarContext, a: ArmyData, goal: Tile, hostile: Optional[str]) -> int:
        """Days until it stands there, or 0 when there is no way."""
        path = self._route(ctx, (a.x, a.y), goal, hostile, None, self.can_sail(ctx, a)) or []
        fast = self.mounted(a)
        return math.ceil(sum(0.5 if fast or self.at_sea(ctx, *t) else 1.0 for t in path))

    def require(self, s: SettlementData, army_id: Optional[str]) -> ArmyData:
        a = self.armies.get(army_id or "")
        if a is None or a.side != "city" or a.home_settlement_id != s.id:
            raise ValueError("That army no longer exists.")
        return a

    def command(
        self, ctx: WarContext, s: SettlementData, a: ArmyData, order: Optional[str], x: Optional[int], y: Optional[int], attack_city: bool
    ) -> str:
        """Give an army its order. On 'go', whatever stands at the tile decides whether it marches or attacks."""
        kind: Optional[str] = None
        target_id: Optional[str] = None
        what = ""
        if order == "stop":
            a.order, a.post_x, a.post_y = "guard", a.x, a.y
            summary = f"{a.name} holds its ground."
        elif order == "return":
            a.order, a.post_x, a.post_y = "return", s.x, s.y
            summary = f"{a.name} marches home to {s.name}."
        elif order == "go":
            if x is None or y is None or not (0 <= x < ctx.ss.width and 0 <= y < ctx.ss.height):
                raise ValueError("Choose a place on the map.")
            foes = self.raiders() + ([] if attack_city else self.enemies(ctx, a))
            band = min((r for r in foes if apart(r.x, r.y, x, y) <= 1), key=lambda r: (apart(r.x, r.y, x, y), r.id), default=None)
            beast = min(
                (m for m in ctx.monsters.values() if m.status == "alive" and m.dungeon_id is None and apart(m.x, m.y, x, y) <= 1),
                key=lambda m: (apart(m.x, m.y, x, y), m.id),
                default=None,
            )
            city = next(
                (o for o in ctx.ss.settlements.values() if o.status != "abandoned" and o.id != s.id and apart(o.x, o.y, x, y) <= 1), None
            )
            if band is not None:
                kind, target_id, what = "army", band.id, band.name
                x, y = band.x, band.y
            elif attack_city:
                if city is None:
                    raise ValueError("There is no other city there to attack.")
                if s.polity_id is not None and city.polity_id == s.polity_id:
                    raise ValueError(f"{city.name} belongs to your own realm.")
                kind, target_id, what = "settlement", city.id, city.name
                x, y = city.x, city.y
            elif beast is not None:
                kind, target_id, what = "monster", beast.id, beast.name
                x, y = beast.x, beast.y
            sails = self.can_sail(ctx, a)
            if kind is None and not sails and self.at_sea(ctx, x, y):
                raise ValueError(f"Only armies from a city with a harbour can cross water. {s.name} has none.")
            path = self._route(ctx, (a.x, a.y), (x, y), city.id if kind == "settlement" and city else None, None, sails)
            if path is None:
                raise ValueError("There is no way there." if sails else f"There is no way there over land. With a harbour, armies of {s.name} could go by ship.")
            a.path = [list(t) for t in path]
            a.post_x, a.post_y = x, y
            a.order = "attack" if kind else "move"
            summary = f"{a.name} marches on {what}." if kind else f"{a.name} marches to ({x},{y})."
            if kind == "settlement" and city is not None:
                self._declare_war(ctx, s, city, a)
        else:
            raise ValueError("Unknown army order.")
        if order != "go":
            a.path = []
        a.target_kind, a.target_id, a.target_name = kind, target_id, what
        a.siege = 0.0
        a.note = ""
        if self.is_home(a, s) and order == "go":
            self._pack_rations(ctx, a, s)
            if min(a.food, a.water) < 3 * len(a.soldiers):
                a.note = f"Left with few supplies: {s.name} is short of {'food' if a.food <= a.water else 'water'}."
        self._changed(a, ctx)
        return summary

    def disband(self, ctx: WarContext, s: SettlementData, a: ArmyData) -> int:
        if not self.is_home(a, s):
            raise ValueError(f"Bring {a.name} home before disbanding it.")
        n = len(a.soldiers)
        self._release(ctx, a, s)
        return n

    def _release(self, ctx: WarContext, a: ArmyData, s: Optional[SettlementData]) -> None:
        shore = self._nearest_land(ctx, a.x, a.y) if self.at_sea(ctx, a.x, a.y) else None
        for sol in a.soldiers:
            c = ctx.citizen_by_id.get(sol.citizen_id)
            if c is not None and c.party_id == a.id:
                c.party_id = None
                if shore is not None:
                    c.x, c.y = shore
                if c.life_status == "alive":
                    self._set_action(c, "rest", f"Left {a.name} and returned to civilian life.", ctx)
        if s is not None:
            self._unpack(ctx, a, s)
        self._remove(a)

    @staticmethod
    def _nearest_land(ctx: WarContext, x: int, y: int) -> Tile:
        w, h = ctx.ss.width, ctx.ss.height
        return min(
            ((abs(t.x - x) + abs(t.y - y), t.y, t.x) for t in ctx.tiles if t.biome != "water"), default=(0, min(y, h - 1), min(x, w - 1))
        )[:0:-1]  # type: ignore[return-value]

    def _remove(self, a: ArmyData) -> None:
        self.armies.pop(a.id, None)
        self.dirty.discard(a.id)
        self.deleted.add(a.id)

    def _changed(self, a: ArmyData, ctx: WarContext) -> None:
        self._refresh(a, ctx.citizen_by_id, ctx.combat, ctx.crafting, ctx.theme)
        self.dirty.add(a.id)

    @staticmethod
    def _set_action(c: CitizenData, action: str, reason: str, ctx: WarContext) -> None:
        c.current_action = action  # type: ignore[assignment]
        c.decision_reason = reason
        ctx.dirty_citizens.add(c.id)

    # ── Supplies ─────────────────────────────────────────────────────────────

    @staticmethod
    def _pack_rations(ctx: WarContext, a: ArmyData, s: SettlementData) -> None:
        """Take rations for the march, but never more than half of what the city has."""
        n = len(a.soldiers)
        food = min(max(0, n * RATION_FOOD - a.food), s.reserves.food // 2)
        water = min(max(0, n * RATION_WATER - a.water), s.reserves.water // 2)
        s.reserves.food -= food
        s.reserves.water -= water
        a.food += food
        a.water += water
        ctx.ss.ledger.withdrawn_from_reserves += food + water
        ctx.ss.dirty_settlements.add(s.id)

    @staticmethod
    def _unpack(ctx: WarContext, a: ArmyData, s: SettlementData) -> None:
        food = min(a.food, max(0, s.reserves.food_capacity - s.reserves.food))
        water = min(a.water, max(0, s.reserves.water_capacity - s.reserves.water))
        if food or water:
            s.reserves.food += food
            s.reserves.water += water
            ctx.ss.ledger.deposited_to_reserves += food + water
            ctx.ss.dirty_settlements.add(s.id)
        a.food = a.water = 0

    def _upkeep(self, ctx: WarContext, a: ArmyData, home: SettlementData, roster: List[Tuple[SoldierData, CitizenData]]) -> None:
        at_home = self.is_home(a, home)
        if at_home and a.order != "attack" and a.order != "move" and (a.food or a.water):
            self._unpack(ctx, a, home)
        self._live_off_the_land(ctx, a, len(roster), home if at_home else None)
        resting = a.status in ("idle", "mustering")
        for _, c in roster:
            for need, limit, gain in (("hunger", 0.6, 0.5), ("thirst", 0.62, 0.52)):
                if getattr(c.needs, need) >= limit:
                    continue
                stock = "food" if need == "hunger" else "water"
                if at_home and getattr(home.reserves, stock) > 0:
                    setattr(home.reserves, stock, getattr(home.reserves, stock) - 1)
                    ctx.ss.ledger.withdrawn_from_reserves += 1
                    ctx.ss.dirty_settlements.add(home.id)
                elif getattr(a, stock) > 0:
                    setattr(a, stock, getattr(a, stock) - 1)
                elif int(c.inventory.get(stock, 0)) > 0:
                    c.inventory[stock] = int(c.inventory[stock]) - 1
                else:
                    continue
                setattr(c.needs, need, min(1.0, round(getattr(c.needs, need) + gain, 4)))
            c.needs.fatigue = min(1.0, round(c.needs.fatigue + (0.15 if resting else 0.05), 4))
            c.stamina = min(c.max_stamina, round(c.stamina + (12.0 if resting else 3.0), 2))
            if a.status != "fighting" and c.health < c.max_health and c.needs.hunger > 0.2 and c.needs.thirst > 0.2:
                c.health = min(c.max_health, round(c.health + (2.5 if at_home and resting else 0.5), 2))
            ctx.dirty_citizens.add(c.id)

    @staticmethod
    def _live_off_the_land(ctx: WarContext, a: ArmyData, n: int, home: Optional[SettlementData] = None) -> None:
        """Drink from springs and forage nearby. At home, soldiers fetch supplies only when the city runs short."""
        from app.simulation.adventurers import _FOOD_RESOURCE_TYPES
        from app.simulation.ecology import consume_tile_resource
        from app.simulation.freshwater import consume_tile_freshwater

        w, h = ctx.ss.width, ctx.ss.height
        # An army that stays put sends foragers further out than one on the march.
        reach = 7 if home or a.siege > 0 else 5 if a.status == "idle" else 2
        thirsty = a.water + (home.reserves.water if home else 0) < n * 3
        hungry = a.food + (home.reserves.food if home else 0) < n * 2
        if not thirsty and not hungry:
            return
        near = sorted(
            (abs(x - a.x) + abs(y - a.y), y * w + x)
            for y in range(max(0, a.y - reach), min(h, a.y + reach + 1))
            for x in range(max(0, a.x - reach), min(w, a.x + reach + 1))
        )
        if thirsty:
            idx = next((i for _, i in near if ctx.tiles[i].freshwater_amount > 0 and ctx.tiles[i].water_kind != "saltwater"), None)
            if idx is not None:
                a.water += consume_tile_freshwater(ctx.tiles[idx], n * 2)
                ctx.dirty_tiles.add(idx)
        if hungry:
            idx = next((i for _, i in near if ctx.tiles[i].resource_amount > 0 and ctx.tiles[i].resource_type in _FOOD_RESOURCE_TYPES), None)
            if idx is not None:
                got = consume_tile_resource(ctx.tiles[idx], n)
                a.food += got
                ctx.ss.ledger.harvested_from_tiles += got
                ctx.dirty_tiles.add(idx)

    # ── Movement ─────────────────────────────────────────────────────────────

    def _route(self, ctx: WarContext, start: Tile, goal: Tile, hostile: Optional[str], walls: Optional[Dict[Tile, BuildingData]] = None, sails: bool = False) -> Optional[List[Tile]]:
        """Cheapest route over land, and over water for those with ships. hostile names the city whose walls stand in the way ('*' for all, None for none)."""
        if start == goal:
            return []
        w, h, tiles = ctx.ss.width, ctx.ss.height, ctx.tiles
        k = 2 if sails else 1  # Ships cover two tiles a day, so with them a day on foot counts double.
        if hostile is not None and walls is None:
            walls = self._walls(ctx.ss)
        open_: List[Tuple[int, int, Tile]] = [(0, 0, start)]
        best: Dict[Tile, int] = {start: 0}
        came: Dict[Tile, Tile] = {}
        done: Set[Tile] = set()
        order = 0
        while open_:
            _, _, cur = heapq.heappop(open_)
            if cur in done:
                continue
            if cur == goal:
                path = [cur]
                while came[path[-1]] != start:
                    path.append(came[path[-1]])
                return path[::-1]
            done.add(cur)
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                nx, ny = cur[0] + dx, cur[1] + dy
                if not (0 <= nx < w and 0 <= ny < h) or (nx, ny) in done:
                    continue
                t = tiles[ny * w + nx]
                if t.biome == "water":
                    if not sails:
                        continue
                    cost = best[cur] + 1 + (0 if tiles[cur[1] * w + cur[0]].biome == "water" else BOARDING * k)
                else:
                    cost = best[cur] + (2 if t.biome == "mountain" else 1) * k
                if hostile is not None and walls:
                    b = walls.get((nx, ny))
                    if b is not None and (hostile == "*" or b.settlement_id == hostile):
                        cost += (1 + int(WALL_DETOUR[b.building_type] * b.condition)) * k
                if cost < best.get((nx, ny), 1 << 30):
                    best[(nx, ny)] = cost
                    came[(nx, ny)] = cur
                    order += 1
                    heapq.heappush(open_, (cost + abs(goal[0] - nx) + abs(goal[1] - ny), order, (nx, ny)))
        return None

    def _advance(self, ctx: WarContext, a: ArmyData, goal: Tile, hostile: Optional[str], walls: Dict[Tile, BuildingData], hit: float) -> str:
        """A day's march towards goal, or one blow at the wall in the way. Returns moved, breaching or stuck."""
        done = self._stride(ctx, a, goal, hostile, walls, hit)
        # Riders and ships get twice as far, unless they arrive, meet a wall or run into someone.
        if (
            done == "moved" and a.path and (self.mounted(a) or (a.ships and self.at_sea(ctx, a.x, a.y)))
            and not (a.order == "attack" and apart(a.x, a.y, *goal) <= 1)
            and not (hostile is not None and tuple(a.path[0]) in walls)
            and not any(apart(o.x, o.y, a.x, a.y) <= 1 for o in self.raiders() + self.enemies(ctx, a))
        ):
            self._stride(ctx, a, goal, hostile, walls, hit)
        return done

    def _stride(self, ctx: WarContext, a: ArmyData, goal: Tile, hostile: Optional[str], walls: Dict[Tile, BuildingData], hit: float) -> str:
        sails = self.can_sail(ctx, a)
        stranded = bool(a.path) and not sails and self.at_sea(ctx, *a.path[0])  # The harbour is gone.
        if not a.path or stranded or tuple(a.path[-1]) != goal or apart(a.x, a.y, a.path[0][0], a.path[0][1]) > 1:
            route = self._route(ctx, (a.x, a.y), goal, hostile, walls, sails)
            if not route:
                return "stuck"
            a.path = [list(t) for t in route]
        nx, ny = a.path[0]
        wall = walls.get((nx, ny))
        if hostile is not None and wall is not None and hostile in ("*", wall.settlement_id):
            wall.condition = round(wall.condition - hit / WALL_HP[wall.building_type], 4)
            ctx.ss.dirty_buildings.add(wall.id)
            self._structures_changed = True
            if wall.condition <= 0.0:
                wall.condition = 0.0
                owner = ctx.ss.settlements[wall.settlement_id]
                ctx.ss.retire_building(wall)
                ctx.ss._recompute_settlement_capacities(owner)
                walls.pop((nx, ny), None)
                ctx.ss.add_history(owner, ctx.tick, "SIEGE", f"{a.name} broke through the {wall.name} at ({nx}, {ny}).")
                ctx.events.append(("CONFLICT", f"{a.name} broke through the {wall.name} of {owner.name} at ({nx},{ny})."))
            elif wall.condition < 0.2:
                wall.status = "damaged"
            return "breaching"
        a.x, a.y = nx, ny
        del a.path[0]
        if self.at_sea(ctx, nx, ny):
            a.ships = True  # They wait on the shore wherever the army lands.
        return "moved"

    # ── The tick ─────────────────────────────────────────────────────────────

    def step(self, ctx: WarContext) -> bool:
        """Advance all warfare one tick. Returns True when buildings or cities changed visibly."""
        self.shots = []
        self._structures_changed = False
        raided = [s for s in ctx.ss.settlements.values() if s.management.raids and s.status != "abandoned"]
        if not self.armies and not raided:
            return False
        rng = FastRNG.from_stream(ctx.seed, f"military_v11:{ctx.tick}")
        if ctx.tick % RAID_CADENCE_TICKS == 0:
            for s in sorted(raided, key=lambda s: s.id):
                self._maybe_raid(ctx, s, rng)
        walls = self._walls(ctx.ss)
        self._towers(ctx, rng)
        engaged: Set[str] = set()
        self._clashed.clear()
        for aid in sorted(self.armies):
            a = self.armies.get(aid)
            if a is not None and a.side == "city":
                self._step_army(ctx, a, rng, walls, engaged)
        for aid in sorted(self.armies):
            a = self.armies.get(aid)
            if a is not None and a.side == "raiders":
                self._step_raiders(ctx, a, rng, walls, engaged)
        return self._structures_changed

    def _step_army(self, ctx: WarContext, a: ArmyData, rng: FastRNG, walls: Dict[Tile, BuildingData], engaged: Set[str]) -> None:
        home = ctx.ss.settlements.get(a.home_settlement_id)
        a.soldiers = [
            s for s in a.soldiers
            if (c := ctx.citizen_by_id.get(s.citizen_id)) is not None and c.life_status == "alive" and c.party_id == a.id
        ]
        if not a.soldiers:
            ctx.announce(f"ARMY LOST: {a.name}", f"{a.name} is no more. All of its soldiers have fallen.", a.home_settlement_id)
            self._remove(a)
            return
        if home is None or home.status == "abandoned":
            self._release(ctx, a, None)
            return
        if a.ships and self.is_home(a, home) and not self.at_sea(ctx, a.x, a.y):
            a.ships = False
        roster = self._soldiers(a, ctx)
        self._upkeep(ctx, a, home, roster)
        if ctx.tick < a.ready_tick:
            a.status = "mustering"
            self._place(ctx, a, roster)
            return

        if a.order in ("attack", "move", "guard") and not self.is_home(a, home):
            starving = any(min(c.needs.hunger, c.needs.thirst) < 0.15 for _, c in roster)
            if starving or self._health(roster) < RETREAT_HEALTH:
                a.note = "Out of supplies, heading home." if starving else "Badly hurt, falling back to heal."
                self._go_home(a, home)

        a.status = self._act(ctx, a, home, roster, rng, walls, engaged)
        self._place(ctx, a, [(s, c) for s, c in roster if c.life_status == "alive"])
        if a.id in self.armies:
            self._changed(a, ctx)

    @staticmethod
    def _go_home(a: ArmyData, home: SettlementData) -> None:
        a.order = "return"
        a.post_x, a.post_y = home.x, home.y
        a.target_kind = a.target_id = None
        a.target_name = ""
        a.siege = 0.0
        a.path = []

    def _place(self, ctx: WarContext, a: ArmyData, roster: List[Tuple[SoldierData, CitizenData]]) -> None:
        action = {"fighting": "soldier_fight", "marching": "soldier_march"}.get(a.status, "soldier_guard")
        for _, c in roster:
            c.x, c.y = a.x, a.y
            self._set_action(c, action, f"Serving in {a.name}.", ctx)
        self.dirty.add(a.id)

    def _act(self, ctx: WarContext, a: ArmyData, home: SettlementData, roster: List[Tuple[SoldierData, CitizenData]], rng: FastRNG, walls: Dict[Tile, BuildingData], engaged: Set[str]) -> str:
        here = (a.x, a.y)
        if a.order != "return" or self.is_home(a, home):
            near = min((r for r in self.raiders() if apart(r.x, r.y, *here) <= 1), key=lambda r: r.id, default=None)
            if near is not None:
                engaged.add(near.id)
                self._fight_raiders(ctx, a, near, roster, rng)
                return "fighting"

            foe = min(
                (e for e in self.enemies(ctx, a) if apart(e.x, e.y, *here) <= 1 and (e.order != "return" or e.id == a.target_id)),
                key=lambda e: e.id, default=None,
            )
            if foe is not None:
                self._clash(ctx, a, foe, roster, rng)
                return "fighting"

        if a.order == "attack":
            goal: Optional[Tile] = None
            if a.target_kind == "army":
                band = self.armies.get(a.target_id or "")
                goal = (band.x, band.y) if band else None
                if band is not None and band.side == "city" and self.is_home(band, ctx.ss.settlements.get(band.home_settlement_id)):
                    goal, a.note = None, f"{band.name} withdrew behind its walls."
            elif a.target_kind == "monster":
                m = ctx.monsters.get(a.target_id or "")
                if m is not None and m.status == "alive":
                    if apart(m.x, m.y, *here) <= 1:
                        return self._fight_monster(ctx, a, m, roster, rng)
                    goal = (m.x, m.y)
            elif a.target_kind == "settlement":
                t = ctx.ss.settlements.get(a.target_id or "")
                if t is not None and t.status != "abandoned" and (home.polity_id is None or t.polity_id != home.polity_id):
                    if apart(t.x, t.y, *here) <= 1:
                        return self._besiege(ctx, a, home, t, roster, rng)
                    goal = (t.x, t.y)
            if goal is None:
                self._stand_down(a, a.note or f"{a.target_name} is no longer a target.")
                return "idle"
            hostile = a.target_id if a.target_kind == "settlement" else None
            moved = self._advance(ctx, a, goal, hostile, walls, self._attack_power(ctx, roster, False, None, True) * HIT_SCALE)
            if moved == "stuck":
                self._stand_down(a, "There is no way there.")
                return "idle"
            return "fighting" if moved == "breaching" else "marching"

        post = (a.post_x, a.post_y)
        if a.order == "guard":
            threat = min(
                (r for r in self.raiders() + [e for e in self.enemies(ctx, a) if e.order != "return"] if apart(r.x, r.y, *post) <= GUARD_RANGE),
                key=lambda r: (apart(r.x, r.y, *here), r.id),
                default=None,
            )
            if threat is not None and self._advance(ctx, a, (threat.x, threat.y), None, walls, 0.0) == "moved":
                return "marching"
        if here == post:
            if a.order in ("move", "return"):
                self._stand_down(a, a.note)
            return "idle"
        if self._advance(ctx, a, post, None, walls, 0.0) == "stuck":
            self._stand_down(a, "The way is blocked.")
            return "idle"
        return "marching"

    @staticmethod
    def _stand_down(a: ArmyData, note: str) -> None:
        a.order = "guard"
        a.post_x, a.post_y = a.x, a.y
        a.target_kind = a.target_id = None
        a.target_name = ""
        a.siege = 0.0
        a.path = []
        a.note = note

    # ── Fighting ─────────────────────────────────────────────────────────────

    def _attack_power(
        self, ctx: WarContext, roster: List[Tuple[SoldierData, CitizenData]], cover: bool,
        against: Optional[List[Tuple[SoldierData, CitizenData]]] = None, siege: bool = False,
    ) -> float:
        """Strength of a day's blows. What each kind is worth depends on whom it meets."""
        total = 0.0
        foes = [s.unit for s, c in against or () if c.life_status == "alive"]
        horses, bows = (foes.count(u) / max(1, len(foes)) for u in ("horseman", "archer"))
        for s, c in roster:
            if c.life_status != "alive":
                continue
            p = ctx.combat.compute_citizen_combat_profile(c, ctx.crafting, ctx.theme)
            bonus = 1.5 if cover and s.unit == "archer" else 1.0
            if s.unit == "spearman":
                bonus += SPEAR_VS_HORSE * horses
            elif s.unit == "horseman":
                bonus = (bonus + HORSE_VS_BOW * bows) * (HORSE_IN_SIEGE if siege else 1.0) * (HORSE_AT_SEA if self.at_sea(ctx, c.x, c.y) else 1.0)
            total += p.attack * UNITS[s.unit].attack * bonus * (0.5 + 0.5 * c.health / max(1.0, c.max_health))
        return total

    def _wound(self, ctx: WarContext, a: ArmyData, roster: List[Tuple[SoldierData, CitizenData]], raw: float, blows: int, cover: bool, rng: FastRNG, foe: str) -> None:
        """Spread incoming damage over the ranks; armour and nearby walls soften it."""
        for _ in range(blows):
            standing = [(s, c) for s, c in roster if c.life_status == "alive"]
            if not standing:
                return
            s, c = standing[rng.randint(0, len(standing) - 1)]
            guard = ctx.combat.compute_citizen_combat_profile(c, ctx.crafting, ctx.theme).defense * UNITS[s.unit].defense
            if cover:
                guard *= 1.4
            c.health = round(c.health - raw / blows * 20.0 / (20.0 + guard) * rng.uniform(0.8, 1.2), 2)
            ctx.dirty_citizens.add(c.id)
            if c.health <= 0.0:
                self._fall(ctx, a, c, foe)

    def _fall(self, ctx: WarContext, a: ArmyData, c: CitizenData, foe: str) -> None:
        a.losses += 1
        a.soldiers = [s for s in a.soldiers if s.citizen_id != c.id]
        ctx.bury(c, f"battle against {foe}")
        ctx.ss.ledger.citizens_fallen_combat += 1
        ctx.events.append(("COMBAT", f"{c.name} of {a.name} fell in battle against {foe} at ({a.x},{a.y})."))

    def _has_cover(self, ctx: WarContext, a: ArmyData) -> bool:
        return any(
            b.status == "complete" and (b.building_type in WALL_HP or b.building_type == "watchtower") and apart(b.x, b.y, a.x, a.y) <= 2
            for b in ctx.ss.buildings_by_settlement.get(a.home_settlement_id, ())
        )

    def _fight_raiders(self, ctx: WarContext, a: ArmyData, band: ArmyData, roster: List[Tuple[SoldierData, CitizenData]], rng: FastRNG) -> None:
        cover = self._has_cover(ctx, a)
        before = band.count
        dealt = self._attack_power(ctx, roster, cover) * HIT_SCALE * rng.uniform(0.85, 1.15)
        self._wound(ctx, a, roster, before * RAIDER_ATTACK, before, cover, rng, "raiders")
        self._hurt_raiders(ctx, band, dealt)
        a.kills += before - band.count
        if band.id not in self.armies:
            a.note = "Victory! The raiders are beaten."
            for _, c in roster:
                if c.life_status == "alive":
                    ctx.combat.progression.award_experience(c, 25.0, ctx.tick, "beat back raiders", ctx.notifications)
                    c.combat_victories += 1

    def _hurt_raiders(self, ctx: WarContext, band: ArmyData, damage: float) -> None:
        band.hit_points = round(max(0.0, band.hit_points - damage), 2)
        band.count = math.ceil(band.hit_points / RAIDER_HP)
        band.health = round(band.hit_points / max(1.0, band.first_count * RAIDER_HP), 3)
        self._changed(band, ctx)
        if band.count <= band.first_count * RAID_FLEE_SHARE:
            city = ctx.ss.settlements.get(band.home_settlement_id)
            where = city.name if city else "the frontier"
            self._return_loot(ctx, band, city)
            ending = "were wiped out" if band.count == 0 else "fled"
            ctx.announce(f"RAID BEATEN: {where}", f"The raiders attacking {where} {ending}.")
            if city is not None:
                city.management.raids_beaten += 1
                ctx.ss.dirty_settlements.add(city.id)
                ctx.ss.add_history(city, ctx.tick, "RAID", f"A raid by {band.first_count} raiders was beaten.")
            self._remove(band)

    def _fight_monster(self, ctx: WarContext, a: ArmyData, m: MonsterEntityData, roster: List[Tuple[SoldierData, CitizenData]], rng: FastRNG) -> str:
        vanguard = sorted(roster, key=lambda sc: (-sc[1].health / max(1.0, sc[1].max_health), sc[1].id))[:8]
        res = ctx.combat.resolve_monster_encounter(
            fighters=[c for _, c in vanguard], monster=m, tick=ctx.tick, world_id=ctx.world_id, world_theme=ctx.theme,
            location_label=f"({m.x},{m.y})", encounter_kind="monster", rng=rng, fauna=ctx.fauna, crafting=ctx.crafting,
            ledger=ctx.ss.ledger, dirty_citizens=ctx.dirty_citizens, notifications=ctx.notifications, global_events=ctx.events,
            attack_multipliers={c.id: UNITS[s.unit].attack * UNITS[s.unit].vs_monsters for s, c in vanguard},
        )
        ctx.dirty_monsters.add(m.id)
        ctx.combat_records.append(res.record)
        for dead in res.casualties:
            a.losses += 1
            a.soldiers = [s for s in a.soldiers if s.citizen_id != dead.id]
            ctx.bury(dead, dead.cause_of_death or f"battle against {m.name}")
        if res.victory:
            a.kills += 1
            ctx.announce(f"MONSTER SLAIN: {m.name}", f"{a.name} slew {m.name} at ({m.x},{m.y}).", a.home_settlement_id)
            self._stand_down(a, f"Victory! {m.name} is slain.")
        return "fighting"

    def _clash(self, ctx: WarContext, a: ArmyData, d: ArmyData, roster: List[Tuple[SoldierData, CitizenData]], rng: FastRNG) -> None:
        """Two armies trade blows, once a day however many of them ask for it."""
        pair = (min(a.id, d.id), max(a.id, d.id))
        if pair in self._clashed:
            return
        self._clashed.add(pair)
        other = self._soldiers(d, ctx)
        ours_cover, their_cover = self._has_cover(ctx, a), self._has_cover(ctx, d)
        ours, theirs = self._attack_power(ctx, roster, ours_cover, other), self._attack_power(ctx, other, their_cover, roster)
        self._wound(ctx, a, roster, theirs * HIT_SCALE, len(other), ours_cover, rng, d.name)
        self._wound(ctx, d, other, ours * HIT_SCALE, len(roster), their_cover, rng, a.name)
        a.kills += sum(1 for _, c in other if c.life_status != "alive")
        d.kills += sum(1 for _, c in roster if c.life_status != "alive")
        d.status = "fighting"
        self._changed(d, ctx)
        a.note, d.note = f"Fighting {d.name}.", f"Fighting {a.name}."
        for winner, side, loser in ((a, roster, d), (d, other, a)):
            if not loser.soldiers and winner.soldiers:
                winner.note = f"Victory! {loser.name} is beaten."
                for _, c in side:
                    if c.life_status == "alive":
                        ctx.combat.progression.award_experience(c, 25.0, ctx.tick, f"beat {loser.name}", ctx.notifications)
                        c.combat_victories += 1

    def _besiege(self, ctx: WarContext, a: ArmyData, home: SettlementData, t: SettlementData, roster: List[Tuple[SoldierData, CitizenData]], rng: FastRNG) -> str:
        defenders = [d for d in self.of_city(t.id) if self.is_home(d, t) and d.soldiers]
        if defenders:
            self._clash(ctx, a, defenders[0], roster, rng)
            return "fighting"

        militia = [
            c for c in ctx.ss.residents_by_settlement.get(t.id, ())
            if c.life_status == "alive" and c.life_stage == "adulthood" and c.party_id is None
        ]
        ours = self._attack_power(ctx, roster, False, None, True)
        # Armies in front of the same city press on together, and share the blows of its people.
        beside = [
            o for o in self.armies.values()
            if o.id != a.id and o.side == "city" and o.order == "attack" and o.target_kind == "settlement" and o.target_id == t.id
            and o.soldiers and apart(o.x, o.y, t.x, t.y) <= 1
        ]
        together = ours + sum(self._attack_power(ctx, self._soldiers(o, ctx), False, None, True) for o in beside)
        theirs = 0.5 * sum(ctx.combat.compute_citizen_combat_profile(c, ctx.crafting, ctx.theme).attack for c in militia)
        if militia:
            self._wound(ctx, a, roster, theirs * 0.12 * ours / max(1.0, together), max(1, len(militia) // 3), False, rng, f"the people of {t.name}")
        if together < theirs * 0.6:
            a.note = f"{t.name} is too strong to take with this army."
            return "fighting"
        a.note = f"Besieging {t.name}."
        a.siege = round(min(1.0, a.siege + 0.06 * together / (together + theirs)), 4)
        # Bounded losses among the defenders, and never in a city that is already nearly empty.
        if len(militia) >= 8 and a.siege_deaths < max(1, t.resident_count // 6) and rng.random() < 0.12:
            victim = sorted(militia, key=lambda c: c.id)[rng.randint(0, len(militia) - 1)]
            a.siege_deaths += 1
            a.kills += 1
            ctx.bury(victim, f"the siege of {t.name}")
        if a.siege >= 1.0:
            self._capture(ctx, a, home, t)
        return "fighting"

    def _declare_war(self, ctx: WarContext, s: SettlementData, t: SettlementData, army: ArmyData) -> None:
        for a in self.of_city(s.id):
            a.siege_deaths = 0
        ctx.ss.add_history(t, ctx.tick, "SIEGE", f"{s.name} sent an army against {t.name}.")
        gov = ctx.governance
        pa, pb = gov.polities.get(s.polity_id or ""), gov.polities.get(t.polity_id or "")
        if pa is not None and pb is not None:
            ctx.conflicts.declare(ctx.world_id, ctx.tick, pa, pb, f"{s.name} marched on {t.name}.")
        if army.ai:
            ctx.announce(f"ENEMY ARMY: {army.name}", f"{army.name} set out for {t.name} with {people(len(army.soldiers), 'soldier', 'soldiers')}.", t.id)
        else:
            ctx.announce(f"WAR: {s.name} and {t.name}", f"{s.name} sent an army to conquer {t.name}.")

    def _capture(self, ctx: WarContext, a: ArmyData, home: SettlementData, t: SettlementData) -> None:
        gov, ss = ctx.governance, ctx.ss
        winner = gov.polities.get(home.polity_id or "")
        if winner is None or winner.status != "active":
            winner = gov._create_polity(
                ctx.world_id, "confederation", f"Dominion of {home.name}", home, [home], ctx.tick, ctx.notifications, ctx.events, None
            )
        loser = gov.polities.get(t.polity_id or "")
        if loser is not None:
            loser.member_settlement_ids = [sid for sid in loser.member_settlement_ids if sid != t.id]
            rest = [ss.settlements[sid] for sid in loser.member_settlement_ids if ss.settlements[sid].status != "abandoned"]
            if not rest:
                loser.status = "dissolved"
            elif loser.capital_settlement_id == t.id:
                loser.capital_settlement_id = max(rest, key=lambda o: (o.resident_count, o.id)).id
            gov.dirty_polities.add(loser.id)
        winner.member_settlement_ids.append(t.id)
        gov.dirty_polities.add(winner.id)
        t.polity_id, t.polity_name, t.is_capital = winner.id, winner.name, False
        t.legitimacy = min(t.legitimacy, CAPTURED_LEGITIMACY)
        message = f"{a.name} captured {t.name}. It now belongs to {winner.name}."
        ss.add_history(t, ctx.tick, "SIEGE", message)
        ss.add_history(home, ctx.tick, "SIEGE", message)
        ctx.announce(f"CITY CAPTURED: {t.name}", message)
        if loser is not None:
            ctx.conflicts.conclude(ctx.tick, winner.id, loser.id, f"{t.name} ({loser.name} -> {winner.name})", message)
        ctx.rebuild_territory()
        self._structures_changed = True
        self._stand_down(a, f"Victory! {t.name} is yours.")
        # Every other army sent against the same city has nothing left to do there.
        for other in self.armies.values():
            if other.target_kind == "settlement" and other.target_id == t.id and other.home_settlement_id == home.id:
                self._stand_down(other, a.note)
                self.dirty.add(other.id)

    # ── Towers ───────────────────────────────────────────────────────────────

    def _towers(self, ctx: WarContext, rng: FastRNG) -> None:
        for sid in sorted(ctx.ss.settlements):
            towers = [b for b in ctx.ss.buildings_by_settlement.get(sid, ()) if b.building_type == "watchtower" and b.status == "complete"]
            for b in towers:
                foes = [
                    a for a in self.armies.values()
                    if apart(a.x, a.y, b.x, b.y) <= TOWER_RANGE and (a.side == "raiders" or (a.target_kind == "settlement" and a.target_id == sid))
                ]
                if foes:
                    foe = min(foes, key=lambda a: (apart(a.x, a.y, b.x, b.y), a.id))
                    self.shots.append((b.x, b.y, foe.x, foe.y))
                    if foe.side == "raiders":
                        self._hurt_raiders(ctx, foe, TOWER_DAMAGE * rng.uniform(0.8, 1.2))
                    else:
                        self._wound(ctx, foe, self._soldiers(foe, ctx), TOWER_DAMAGE, 1, False, rng, f"the towers of {ctx.ss.settlements[sid].name}")
                    continue
                beasts = [
                    m for m in ctx.monsters.values()
                    if m.status == "alive" and m.dungeon_id is None and apart(m.x, m.y, b.x, b.y) <= TOWER_RANGE
                ]
                if beasts:
                    m = min(beasts, key=lambda m: (apart(m.x, m.y, b.x, b.y), m.id))
                    self.shots.append((b.x, b.y, m.x, m.y))
                    m.health = round(max(0.0, m.health - TOWER_DAMAGE * 20.0 / (20.0 + m.defense)), 1)
                    ctx.dirty_monsters.add(m.id)
                    if m.health <= 0.0:
                        m.status = "defeated"
                        m.defeated_tick = ctx.tick
                        m.defeated_by_names = [f"{ctx.ss.settlements[sid].name} watchtower"]
                        ctx.ss.ledger.monsters_slain += 1
                        ctx.events.append(("COMBAT", f"The watchtower of {ctx.ss.settlements[sid].name} slew {m.name}."))

    # ── Raids ────────────────────────────────────────────────────────────────

    def _maybe_raid(self, ctx: WarContext, s: SettlementData, rng: FastRNG) -> None:
        roll = rng.random()
        if ctx.tick - s.management.last_raid_tick < RAID_GRACE_TICKS or roll >= RAID_CHANCE or s.resident_count < 4:
            return
        if any(r.home_settlement_id == s.id for r in self.raiders()):
            return
        spots = self._landing_spots(ctx, s)
        if not spots:
            return
        x, y = spots[rng.randint(0, len(spots) - 1)]
        n = min(MAX_SOLDIERS, 3 + s.resident_count // 6 + s.management.raids_faced)
        band = ArmyData(
            id=f"army-{self._seq:04d}", world_id=ctx.world_id, name="Raiders", side="raiders", home_settlement_id=s.id, x=x, y=y,
            post_x=s.x, post_y=s.y, formed_tick=ctx.tick, order="attack", status="marching", target_kind="settlement", target_id=s.id,
            target_name=s.name, count=n, first_count=n, hit_points=n * RAIDER_HP,
        )
        self._seq += 1
        self.armies[band.id] = band
        s.management.last_raid_tick = ctx.tick
        s.management.raids_faced += 1
        ctx.ss.dirty_settlements.add(s.id)
        self._changed(band, ctx)
        side = ("north" if y < s.y else "south") if abs(y - s.y) >= abs(x - s.x) else ("west" if x < s.x else "east")
        ctx.announce(f"RAID: {s.name}", f"{people(n, 'raider is', 'raiders are')} marching on {s.name} from the {side}.")
        ctx.ss.add_history(s, ctx.tick, "RAID", f"{people(n, 'raider was', 'raiders were')} sighted to the {side}.")

    @staticmethod
    def _landing_spots(ctx: WarContext, s: SettlementData) -> List[Tile]:
        """Land 13 to 18 steps away that connects to the city, clear of every other settlement."""
        w, h = ctx.ss.width, ctx.ss.height
        others = [o for o in ctx.ss.settlements.values() if o.status != "abandoned"]
        dist: Dict[Tile, int] = {(s.x, s.y): 0}
        ring, frontier = [], [(s.x, s.y)]
        for step in range(1, 19):
            nxt: List[Tile] = []
            for x, y in frontier:
                for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                    t = (x + dx, y + dy)
                    if t in dist or not (0 <= t[0] < w and 0 <= t[1] < h) or ctx.tiles[t[1] * w + t[0]].biome == "water":
                        continue
                    dist[t] = step
                    nxt.append(t)
                    if step >= 13 and all(apart(*t, o.x, o.y) > 8 for o in others):
                        ring.append(t)
            frontier = nxt
        return ring

    def _step_raiders(self, ctx: WarContext, band: ArmyData, rng: FastRNG, walls: Dict[Tile, BuildingData], engaged: Set[str]) -> None:
        s = ctx.ss.settlements.get(band.home_settlement_id)
        if s is None or s.status == "abandoned":
            self._remove(band)
            return
        self.dirty.add(band.id)
        if band.id in engaged:
            band.status = "fighting"
        elif apart(band.x, band.y, s.x, s.y) <= 1:
            band.status = "fighting"
            self._sack(ctx, band, s, rng)
        else:
            moved = self._advance(ctx, band, (s.x, s.y), "*", walls, band.count * 6.0)
            if moved == "stuck":
                self._remove(band)
            else:
                band.status = "fighting" if moved == "breaching" else "marching"

    def _sack(self, ctx: WarContext, band: ArmyData, s: SettlementData, rng: FastRNG) -> None:
        for goods, share in (("food", 1.0), ("timber", 0.5), ("stone", 0.34), ("ore", 0.2)):
            take = min(int(getattr(s.reserves, goods)), max(1, int(band.count * share)))
            if take > 0:
                setattr(s.reserves, goods, int(getattr(s.reserves, goods)) - take)
                band.loot[goods] = band.loot.get(goods, 0) + take
                ctx.ss.ledger.withdrawn_from_reserves += take
        ctx.ss.dirty_settlements.add(s.id)
        blds = [
            b for b in ctx.ss.buildings_by_settlement.get(s.id, ())
            if b.status in ("complete", "damaged") and b.building_type not in WALL_HP and b.condition > 0.3
        ]
        if blds:
            b = blds[rng.randint(0, len(blds) - 1)]
            b.condition = round(max(0.1, b.condition - 0.25), 4)
            if b.condition < 0.2:
                b.status = "damaged"
            ctx.ss.dirty_buildings.add(b.id)
            ctx.ss._recompute_settlement_capacities(s)
            self._structures_changed = True
        locals_ = sorted(
            (c for c in ctx.ss.residents_by_settlement.get(s.id, ()) if c.life_status == "alive" and c.life_stage == "adulthood" and c.party_id is None),
            key=lambda c: c.id,
        )
        if locals_:
            c = locals_[rng.randint(0, len(locals_) - 1)]
            c.health = round(max(1.0, c.health - 30.0), 2)
            ctx.dirty_citizens.add(c.id)
            if len(locals_) >= 8 and rng.random() < 0.1:
                ctx.bury(c, f"the raid on {s.name}")
        band.siege = round(min(1.0, band.siege + 1.0 / SACK_TICKS), 4)
        haul = dict(band.loot)
        self._hurt_raiders(ctx, band, len(locals_) * 3.0)
        if band.id in self.armies and band.siege >= 1.0:
            names = {"timber": "wood"}
            taken = ", ".join(f"{q} {names.get(m, m)}" for m, q in haul.items()) or "nothing"
            ctx.announce(f"CITY RAIDED: {s.name}", f"Raiders broke into {s.name} and left with {taken}.")
            ctx.ss.add_history(s, ctx.tick, "RAID", f"Raiders broke in and left with {taken}.")
            self._remove(band)

    @staticmethod
    def _return_loot(ctx: WarContext, band: ArmyData, city: Optional[SettlementData]) -> None:
        """Beaten raiders drop what they stole."""
        if city is None:
            return
        for goods, q in band.loot.items():
            setattr(city.reserves, goods, int(getattr(city.reserves, goods)) + q)
            ctx.ss.ledger.deposited_to_reserves += q
        if band.loot:
            ctx.ss.dirty_settlements.add(city.id)
        band.loot = {}
