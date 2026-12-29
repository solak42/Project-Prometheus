"""Physical inter-settlement trade routes, traveling merchants & caravans (v0.6)."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    CARAVAN_ABORT_HEALTH_RATIO,
    CARAVAN_ABORT_HUNGER,
    CARAVAN_ABORT_THIRST,
    CARAVAN_REST_FATIGUE,
    CARAVAN_REST_STAMINA_RATIO,
    HERBAL_SALVE_COOLDOWN_TICKS,
    TRADE_ROUTE_MAX_RANGE,
)
from app.models.schemas import (
    CaravanData,
    CitizenData,
    CitizenPersonalEvent,
    NotificationCategoryType,
    SettlementData,
    TileData,
    TradeRouteData,
)
from app.simulation.agriculture import settlement_material_used
from app.simulation.climate import clamp01
from app.simulation.crafting import CraftingSystem
from app.simulation.economy import EconomySystem
from app.simulation.freshwater import consume_tile_freshwater
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG, derive_int_seed
from app.simulation.settlements import SettlementSystem
from app.simulation.species import SpeciesRegistry
from app.simulation.wealth import WealthSystem, format_copper, record_citizen_tx

_BIOME_TRAVEL_COST: Dict[str, float] = {
    "plains": 1.0,
    "forest": 1.45,
    "desert": 1.70,
    "mountain": 2.40,
    "water": 9.9,
}

_TRADEABLE_COMMODITIES = (
    "metal_ingot",
    "ore",
    "minerals",
    "planks",
    "pottery",
    "woven_cloth",
    "herbal_salve",
    "preserved_food",
    "timber",
    "stone",
    "clay",
    "food",
)


class TradeSystem:
    """
    Drives strictly physical inter-settlement trade caravans.
    Goods never teleport: autonomous merchants load conserved cargo, walk tile-by-tile
    across terrain consuming travel provisions, settle sales/barter on arrival, build
    persistent TradeRouteData records & trade agreements, and physically return home.
    """

    def __init__(
        self,
        seed: str,
        width: int,
        height: int,
        species_registry: SpeciesRegistry,
        settlements: SettlementSystem,
        economy: EconomySystem,
        wealth: WealthSystem,
        crafting: CraftingSystem,
        progression: ProgressionSystem,
    ) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        # Exact 28 tiles on 64x64; scales gently on 128x128 (~45) & 256x256 (~74)
        self.max_trade_range = (
            TRADE_ROUTE_MAX_RANGE
            if (width * height) <= 4096
            else int(round(TRADE_ROUTE_MAX_RANGE * (((width * height) / 4096.0) ** 0.35)))
        )
        self.max_route_cost = (
            52.0
            if (width * height) <= 4096
            else round(52.0 * (self.max_trade_range / float(TRADE_ROUTE_MAX_RANGE)), 1)
        )
        self.species_registry = species_registry
        self.settlements = settlements
        self.economy = economy
        self.wealth = wealth
        self.crafting = crafting
        self.progression = progression
        self.road_system: Optional[object] = None
        self._base_seed_int = derive_int_seed(seed, "trade_v06_base")

        self.routes: Dict[str, TradeRouteData] = {}
        self.caravans: Dict[str, CaravanData] = {}
        self.active_caravan_by_merchant: Dict[str, str] = {}
        self.dirty_routes: Set[str] = set()
        self.dirty_caravans: Set[str] = set()
        self._next_route_seq = 1
        self._next_caravan_seq = 1

    def reset_stores(self, routes: List[TradeRouteData], caravans: List[CaravanData]) -> None:
        self.routes = {r.id: r for r in routes}
        self.caravans = {c.id: c for c in caravans}
        self.active_caravan_by_merchant = {
            c.merchant_id: c.id for c in caravans if c.status in ("outbound", "returning")
        }
        self.dirty_routes.clear()
        self.dirty_caravans.clear()
        self._next_route_seq = self._max_seq(self.routes.keys(), "rte-") + 1
        self._next_caravan_seq = self._max_seq(self.caravans.keys(), "crv-") + 1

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

    def _route_key(self, sid_a: str, sid_b: str) -> Tuple[str, str]:
        return (sid_a, sid_b) if sid_a < sid_b else (sid_b, sid_a)

    def _find_route(self, sid_a: str, sid_b: str) -> Optional[TradeRouteData]:
        ka, kb = self._route_key(sid_a, sid_b)
        for r in self.routes.values():
            if r.settlement_a_id == ka and r.settlement_b_id == kb:
                return r
        return None

    def _estimate_route_cost(self, origin: SettlementData, dest: SettlementData, tiles: List[TileData]) -> float:
        """Sample terrain tiles along the direct corridor to estimate realistic transport cost."""
        steps = max(1, abs(dest.x - origin.x) + abs(dest.y - origin.y))
        samples = min(steps, 10)
        cost_sum = 0.0
        for i in range(1, samples + 1):
            frac = i / samples
            sx = int(round(origin.x + (dest.x - origin.x) * frac))
            sy = int(round(origin.y + (dest.y - origin.y) * frac))
            sx = max(0, min(self.width - 1, sx))
            sy = max(0, min(self.height - 1, sy))
            t = tiles[sy * self.width + sx]
            rm = self.road_system.get_travel_multiplier(sx, sy) if self.road_system is not None else 1.0  # type: ignore[attr-defined]
            cost_sum += _BIOME_TRAVEL_COST.get(t.biome, 1.2) * rm
        return (cost_sum / samples) * steps

    def _find_accessible_freshwater(self, tiles: List[TileData], x: int, y: int) -> Optional[TileData]:
        """Return a drinkable freshwater tile at (x, y) or an orthogonally adjacent inland lake/spring/oasis."""
        here = tiles[y * self.width + x]
        if here.freshwater_amount > 0 and here.water_kind != "saltwater":
            return here
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.width and 0 <= ny < self.height:
                nt = tiles[ny * self.width + nx]
                if nt.freshwater_amount > 0 and nt.water_kind != "saltwater":
                    return nt
        return None

    def _merchant_provision_cap(self, merchant: CitizenData) -> int:
        bonuses = self.crafting.get_citizen_bonuses(merchant)
        return 6 + (merchant.attributes.STR // 3) + int(bonuses.get("carry_capacity_bonus", 0.0))

    def _estimate_leg_provisions(
        self,
        origin: SettlementData,
        dest: SettlementData,
        route_cost: float,
        tiles: List[TileData],
    ) -> Tuple[int, int, int, int]:
        """
        Compute realistic food and water requirements for one leg and for safe dispatch.
        Units validated against citizens.py:
        - hunger decays ~0.095/tick, 1 food restores +0.48..0.52 (~4.5 ticks/unit)
        - thirst decays ~0.130/tick (up to 0.18 in arid heat), 1 water restores +0.52 (~3.0-4.0 ticks/unit)
        If the destination lacks exportable water/food AND nearby freshwater, require full round-trip reserves.
        """
        dist = max(1, abs(dest.x - origin.x) + abs(dest.y - origin.y))
        est_leg_ticks = max(dist, int(round(route_cost * 0.90)))
        food_per_leg = max(2, (est_leg_ticks + 4) // 5 + 1)
        water_per_leg = max(2, (est_leg_ticks + 3) // 4 + 1)

        dest_has_water = (
            self.economy.exportable_stock(dest, "water") >= water_per_leg
            or self._find_accessible_freshwater(tiles, dest.x, dest.y) is not None
        )
        dest_has_food = (
            dest.reserves.preserved_food + self.economy.exportable_stock(dest, "food") >= food_per_leg
        )
        dispatch_food = food_per_leg if dest_has_food else (food_per_leg * 2)
        dispatch_water = water_per_leg + 1 if dest_has_water else (water_per_leg * 2)
        return food_per_leg, water_per_leg, dispatch_food, dispatch_water

    def _draw_provisions_from_settlement(
        self,
        merchant: CitizenData,
        settlement: SettlementData,
        target_food: int,
        target_water: int,
        prov_cap: int,
        strict: bool,
    ) -> bool:
        """
        Atomically draw conserved travel provisions from settlement's exportable stock without
        breaching emergency communal reserves. When strict=True, refuses if full target cannot be met.
        """
        cur_food = int(merchant.inventory.get("food", 0)) + int(merchant.inventory.get("preserved_food", 0))
        cur_water = int(merchant.inventory.get("water", 0))

        # Respect personal carrying capacity cleanly
        if target_food + target_water > prov_cap:
            if strict:
                return False
            # Non-strict resupply: prioritize water first, then food within remaining capacity
            target_water = min(target_water, max(2, (prov_cap * 3) // 5))
            target_food = min(target_food, max(1, prov_cap - target_water))

        need_food = max(0, target_food - cur_food)
        need_water = max(0, target_water - cur_water)

        avail_pf = max(0, int(settlement.reserves.preserved_food))
        avail_raw_food = self.economy.exportable_stock(settlement, "food")
        avail_water = self.economy.exportable_stock(settlement, "water")

        if strict and (avail_pf + avail_raw_food < need_food or avail_water < need_water):
            return False

        take_pf = min(need_food, avail_pf)
        rem_food = need_food - take_pf
        take_raw_food = min(rem_food, avail_raw_food)
        take_water = min(need_water, avail_water)

        if take_pf > 0:
            settlement.reserves.preserved_food -= take_pf
            merchant.inventory["preserved_food"] = int(merchant.inventory.get("preserved_food", 0)) + take_pf
        if take_raw_food > 0:
            settlement.reserves.food -= take_raw_food
            merchant.inventory["food"] = int(merchant.inventory.get("food", 0)) + take_raw_food
        if take_water > 0:
            settlement.reserves.water -= take_water
            merchant.inventory["water"] = int(merchant.inventory.get("water", 0)) + take_water

        total_drawn = take_pf + take_raw_food + take_water
        if total_drawn > 0:
            self.settlements.ledger.withdrawn_from_reserves += total_drawn
            self.settlements.dirty_settlements.add(settlement.id)
        return True

    def total_caravan_copper(self) -> int:
        return sum(
            max(0, int(c.purse_copper))
            for c in self.caravans.values()
            if c.status in ("outbound", "returning")
        )

    def dispatch_caravans(
        self,
        world_id: str,
        tiles: List[TileData],
        tick: int,
        dirty_citizens: Set[str],
    ) -> int:
        """
        Every 30 ticks: dispatch physical trade caravans from active settlements with genuine
        exportable surpluses when a neighboring settlement within 28 tiles offers profitable
        price arbitrage (or complementary barter needs). Bounded O(S * 6) search.
        """
        active_setts = [s for s in self.settlements.settlements.values() if s.status != "abandoned"]
        if len(active_setts) < 2:
            return 0

        dispatched = 0
        for origin in sorted(active_setts, key=lambda s: s.id):
            has_market = self.settlements.has_completed_building(origin.id, "marketplace")
            if not has_market and origin.tier == "encampment" and origin.resident_count < 6:
                continue

            # Limit concurrent outbound/returning caravans per origin settlement
            cur_from_origin = sum(
                1
                for cv in self.caravans.values()
                if cv.origin_settlement_id == origin.id and cv.status in ("outbound", "returning")
            )
            max_caravans = 2 if has_market else 1
            if cur_from_origin >= max_caravans:
                continue

            # Find an eligible healthy adult resident near origin who isn't already on a caravan
            residents = self.settlements.residents_by_settlement.get(origin.id, [])
            eligible = [
                r
                for r in residents
                if r.life_status == "alive"
                and r.life_stage in ("adulthood", "elderhood")
                and r.pregnancy_ticks_remaining == 0
                and r.id not in self.active_caravan_by_merchant
                and not (r.party_id or "").startswith("army-")  # Soldiers do not lead caravans.
                and r.health >= r.max_health * 0.72
                and r.needs.hunger > 0.50
                and r.needs.thirst > 0.50
                and abs(r.x - origin.x) + abs(r.y - origin.y) <= 4
            ]
            if not eligible:
                continue

            def _merchant_score(c: CitizenData) -> Tuple[float, str]:
                tr = next((RANK_INDEX.get(s.rank, 0) for s in c.skills if s.skill_id == "trading"), 0)
                return (
                    -(tr * 1.5 + c.traits.ambition * 0.9 + c.traits.sociability * 0.7 + c.traits.diligence * 0.5),
                    c.id,
                )

            eligible.sort(key=_merchant_score)
            merchant = eligible[0]

            # Bounded neighbor scan: up to 6 closest active settlements within self.max_trade_range
            neighbors = sorted(
                [
                    s
                    for s in active_setts
                    if s.id != origin.id and (abs(s.x - origin.x) + abs(s.y - origin.y)) <= self.max_trade_range
                ],
                key=lambda s: (abs(s.x - origin.x) + abs(s.y - origin.y), s.id),
            )[:6]
            if not neighbors:
                continue

            # Evaluate best exportable commodity + destination pair with route-aware provision feasibility
            bonuses = self.crafting.get_citizen_bonuses(merchant)
            ledger_mult = 1.15 if "weights_and_ledgers" in origin.discovered_tech_ids else 1.0
            carry_limit = int(round((6 + merchant.attributes.STR // 4 + int(bonuses.get("carry_capacity_bonus", 0.0))) * ledger_mult))
            prov_cap = self._merchant_provision_cap(merchant)
            cur_food = int(merchant.inventory.get("food", 0)) + int(merchant.inventory.get("preserved_food", 0))
            cur_water = int(merchant.inventory.get("water", 0))
            avail_origin_food = max(0, int(origin.reserves.preserved_food)) + self.economy.exportable_stock(origin, "food")
            avail_origin_water = self.economy.exportable_stock(origin, "water")

            best_plan: Optional[Tuple[int, SettlementData, str, int, int, int]] = None
            for dest in neighbors:
                route_cost = self._estimate_route_cost(origin, dest, tiles)
                if "paved_trade_roads" in origin.discovered_tech_ids or "paved_trade_roads" in dest.discovered_tech_ids:
                    route_cost *= 0.80
                if route_cost > self.max_route_cost:
                    continue  # Impassable water/mountain barrier

                _f_leg, _w_leg, req_food, req_water = self._estimate_leg_provisions(
                    origin, dest, route_cost, tiles
                )
                # Carrying-capacity & real supply feasibility check BEFORE selecting route
                if req_food + req_water > prov_cap:
                    continue
                if max(0, req_food - cur_food) > avail_origin_food:
                    continue
                if max(0, req_water - cur_water) > avail_origin_water:
                    continue

                dest_space = dest.reserves.material_capacity - settlement_material_used(dest)
                for comm in _TRADEABLE_COMMODITIES:
                    avail = self.economy.exportable_stock(origin, comm)
                    # If exporting food/preserved_food, ensure export does not eat into the merchant's own travel rations
                    if comm == "food":
                        avail = max(0, avail - max(0, req_food - cur_food))
                    if avail < 3:
                        continue
                    if comm not in ("food", "preserved_food") and dest_space < 2:
                        continue
                    p_orig = self.economy.get_price(origin, comm)
                    p_dest = self.economy.get_price(dest, comm)
                    margin = p_dest - p_orig
                    if margin < max(2, int(route_cost * 0.14)):
                        continue
                    qty = min(avail, max(2, carry_limit - 3))
                    est_profit = margin * qty
                    if best_plan is None or est_profit > best_plan[0]:
                        best_plan = (est_profit, dest, comm, qty, req_food, req_water)

            if best_plan is None:
                continue

            est_profit, dest, comm, qty, req_food, req_water = best_plan

            # Strictly conserved, route-aware food & water provisioning; refuse dispatch if supplies cannot be met!
            if not self._draw_provisions_from_settlement(
                merchant, origin, req_food, req_water, prov_cap, strict=True
            ):
                continue

            # Re-verify cargo availability after provision draw (protects emergency food floor)
            real_exportable = self.economy.exportable_stock(origin, comm)
            qty = min(qty, real_exportable)
            if qty < 2:
                continue

            # Atomically transfer cargo from origin reserves into physical CaravanData
            setattr(origin.reserves, comm, int(getattr(origin.reserves, comm, 0)) - qty)
            # Advance modest travel purse from origin treasury if available (strictly conserved)
            purse = 0
            if origin.currency_accepted and origin.treasury_copper >= 60:
                purse = min(40, origin.treasury_copper // 4)
                origin.treasury_copper -= purse

            cid = f"crv-{self._next_caravan_seq:05d}"
            self._next_caravan_seq += 1
            caravan = CaravanData(
                id=cid,
                world_id=world_id,
                merchant_id=merchant.id,
                merchant_name=merchant.name,
                origin_settlement_id=origin.id,
                origin_name=origin.name,
                destination_settlement_id=dest.id,
                destination_name=dest.name,
                x=merchant.x,
                y=merchant.y,
                dest_x=dest.x,
                dest_y=dest.y,
                status="outbound",
                cargo={comm: qty},
                purse_copper=purse,
                departed_tick=tick,
                expected_profit_copper=est_profit,
            )
            self.caravans[cid] = caravan
            self.active_caravan_by_merchant[merchant.id] = cid
            self.dirty_caravans.add(cid)
            self.settlements.dirty_settlements.add(origin.id)
            merchant.current_action = "trade_travel"
            merchant.decision_reason = f"Leading trade caravan with {qty} {comm} from {origin.name} to {dest.name}."
            dirty_citizens.add(merchant.id)
            dispatched += 1

        return dispatched

    def step_caravan_for_merchant(
        self,
        world_id: str,
        merchant: CitizenData,
        tiles: List[TileData],
        tick: int,
        rng: FastRNG,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
        dirty_tiles: Optional[Set[int]] = None,
    ) -> bool:
        """
        Advance an active merchant's physical caravan by 1 tile per tick while honoring survival needs:
        - Drinks & refills from accessible freshwater sources en route.
        - Eats carried provisions and rests when fatigued/exhausted.
        - Safely aborts caravan and returns False (invoking immediate citizen survival AI) whenever
          thirst, hunger, or health crosses validated emergency thresholds.
        Returns True if this tick was handled by caravan transit/rest/delivery, or False if aborted
        for immediate emergency survival handling.
        """
        cid = self.active_caravan_by_merchant.get(merchant.id)
        if not cid or cid not in self.caravans:
            return False
        cv = self.caravans[cid]
        if cv.status not in ("outbound", "returning"):
            self.active_caravan_by_merchant.pop(merchant.id, None)
            return False

        # Abort gracefully if origin or destination vanished/abandoned
        origin = self.settlements.settlements.get(cv.origin_settlement_id)
        dest = self.settlements.settlements.get(cv.destination_settlement_id)
        if origin is None or dest is None or (cv.status == "outbound" and dest.status == "abandoned"):
            self._abort_caravan(cv, merchant, origin, tick, dirty_citizens, reason="destination unavailable")
            return False

        target_x, target_y = (dest.x, dest.y) if cv.status == "outbound" else (origin.x, origin.y)
        dist = abs(target_x - merchant.x) + abs(target_y - merchant.y)
        prov_cap = self._merchant_provision_cap(merchant)

        # 1. En-route drinking & water refill from accessible real freshwater (never creates free water)
        fw_tile = self._find_accessible_freshwater(tiles, merchant.x, merchant.y)
        cur_food_total = int(merchant.inventory.get("food", 0)) + int(merchant.inventory.get("preserved_food", 0))
        cur_water = int(merchant.inventory.get("water", 0))
        desired_water = max(2, min(prov_cap - min(cur_food_total, prov_cap - 2), (dist + 2) // 3 + 2))
        if fw_tile is not None and (merchant.needs.thirst < 0.72 or cur_water < desired_water):
            taken = consume_tile_freshwater(fw_tile, 3)
            if taken > 0:
                if dirty_tiles is not None:
                    dirty_tiles.add(fw_tile.y * self.width + fw_tile.x)
                merchant.needs.thirst = round(clamp01(merchant.needs.thirst + 0.58), 4)
                max_add = max(0, min(prov_cap - cur_food_total - cur_water, desired_water - cur_water))
                refill = min(max_add, 2 if taken >= 2 else 1)
                if refill > 0:
                    merchant.inventory["water"] = cur_water + refill
                    cur_water += refill
                dirty_citizens.add(merchant.id)

        # 2. Consume carried provisions (food, water, herbal salve) before evaluating emergency abort
        if merchant.needs.hunger < 0.48:
            if merchant.inventory.get("preserved_food", 0) > 0:
                merchant.inventory["preserved_food"] -= 1
                merchant.needs.hunger = round(clamp01(merchant.needs.hunger + 0.52), 4)
                merchant.stamina = round(min(merchant.max_stamina, merchant.stamina + 6.0), 2)
                dirty_citizens.add(merchant.id)
            elif merchant.inventory.get("food", 0) > 0:
                merchant.inventory["food"] -= 1
                merchant.needs.hunger = round(clamp01(merchant.needs.hunger + 0.48), 4)
                merchant.stamina = round(min(merchant.max_stamina, merchant.stamina + 6.0), 2)
                dirty_citizens.add(merchant.id)

        if merchant.needs.thirst < 0.50 and merchant.inventory.get("water", 0) > 0:
            merchant.inventory["water"] -= 1
            merchant.needs.thirst = round(clamp01(merchant.needs.thirst + 0.52), 4)
            dirty_citizens.add(merchant.id)

        if (
            merchant.inventory.get("herbal_salve", 0) > 0
            and merchant.health < merchant.max_health * 0.68
            and (tick - merchant.last_salve_tick) >= HERBAL_SALVE_COOLDOWN_TICKS
        ):
            merchant.inventory["herbal_salve"] -= 1
            merchant.last_salve_tick = tick
            merchant.health = round(min(merchant.max_health, merchant.health + 18.0), 2)
            merchant.healing_acts_count += 1
            self.settlements.ledger.herbal_salves_used += 1
            dirty_citizens.add(merchant.id)

        # 3. Emergency survival diversion: NEVER bypass survival AI when critically thirsty, hungry, or injured!
        rem_food = int(merchant.inventory.get("food", 0)) + int(merchant.inventory.get("preserved_food", 0))
        rem_water = int(merchant.inventory.get("water", 0))
        thirst_emergency = merchant.needs.thirst < CARAVAN_ABORT_THIRST and rem_water <= 0
        hunger_emergency = merchant.needs.hunger < CARAVAN_ABORT_HUNGER and rem_food <= 0
        health_emergency = merchant.health < merchant.max_health * CARAVAN_ABORT_HEALTH_RATIO
        if thirst_emergency or hunger_emergency or health_emergency:
            reason = (
                "critical dehydration risk"
                if thirst_emergency
                else ("critical starvation risk" if hunger_emergency else "critical health emergency")
            )
            self._abort_caravan(cv, merchant, origin, tick, dirty_citizens, reason=reason)
            return False

        # 4. Arrived at target!
        if dist <= 1:
            if cv.status == "outbound":
                self._arrive_at_destination(
                    world_id, cv, merchant, origin, dest, tiles, tick, dirty_citizens, notifications, global_events, chronicle_stats, dirty_tiles
                )
            else:
                self._arrive_back_home(
                    world_id, cv, merchant, origin, dest, tick, dirty_citizens, notifications, global_events, chronicle_stats
                )
            return True

        # 5. Rest along the road when fatigued or low on stamina (prevents march-to-exhaustion)
        stamina_ratio = merchant.stamina / max(1.0, merchant.max_stamina)
        if merchant.needs.fatigue < CARAVAN_REST_FATIGUE or stamina_ratio < CARAVAN_REST_STAMINA_RATIO:
            merchant.needs.fatigue = round(clamp01(merchant.needs.fatigue + 0.42), 4)
            merchant.stamina = round(min(merchant.max_stamina, merchant.stamina + 26.0), 2)
            if merchant.needs.hunger > 0.35 and merchant.needs.thirst > 0.35 and merchant.needs.safety > 0.55:
                merchant.health = round(min(merchant.max_health, merchant.health + 4.5), 2)
            merchant.current_action = "rest"
            merchant.decision_reason = f"Caravan camping at ({merchant.x}, {merchant.y}) to recover stamina before continuing."
            self.dirty_caravans.add(cv.id)
            dirty_citizens.add(merchant.id)
            return True

        # 6. Physical tile-by-tile movement (avoiding water; applying boots stamina reduction!)
        best_step: Optional[Tuple[int, int]] = None
        best_score = 1e9
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = merchant.x + dx, merchant.y + dy
            if not (0 <= nx < self.width and 0 <= ny < self.height):
                continue
            nt = tiles[ny * self.width + nx]
            if nt.biome == "water" or nt.elevation >= 0.88:
                continue
            nd = abs(target_x - nx) + abs(target_y - ny)
            fw_bonus = -0.35 if (merchant.inventory.get("water", 0) <= 2 and nt.freshwater_amount > 0 and nt.water_kind != "saltwater") else 0.0
            rm = self.road_system.get_travel_multiplier(nx, ny) if self.road_system is not None else 1.0  # type: ignore[attr-defined]
            score = nd + _BIOME_TRAVEL_COST.get(nt.biome, 1.2) * 0.35 * rm + fw_bonus + rng.random() * 0.05
            if score < best_score:
                best_score = score
                best_step = (nx, ny)

        if best_step is None or (tick - cv.departed_tick) > 120:
            self._abort_caravan(cv, merchant, origin, tick, dirty_citizens, reason="route blocked or overdue")
            return False

        merchant.x, merchant.y = best_step
        cv.x, cv.y = best_step
        bonuses = self.crafting.get_citizen_bonuses(merchant)
        boot_red = min(0.45, bonuses.get("travel_stamina_reduction", 0.0))
        nt = tiles[merchant.y * self.width + merchant.x]
        road_mult = self.road_system.get_travel_multiplier(merchant.x, merchant.y) if self.road_system is not None else 1.0  # type: ignore[attr-defined]
        stam_cost = max(1.2, (4.5 if nt.biome != "mountain" else 8.0) * (1.0 - boot_red) * road_mult)
        merchant.stamina = round(max(0.0, merchant.stamina - stam_cost), 2)
        merchant.needs.fatigue = round(clamp01(merchant.needs.fatigue - (0.045 if nt.biome != "mountain" else 0.070) * road_mult), 4)
        if tick % 10 == 0:
            self.crafting.apply_equipment_wear(merchant, "boots", 1, tick, self.settlements.ledger)

        merchant.current_action = "trade_travel"
        leg = f"to {dest.name}" if cv.status == "outbound" else f"back to {origin.name}"
        cargo_desc = ", ".join(f"{q} {k}" for k, q in cv.cargo.items() if q > 0) or "trade purse"
        merchant.decision_reason = f"Caravan traveling {leg} with {cargo_desc} ({dist} tiles left)."
        self.dirty_caravans.add(cv.id)
        dirty_citizens.add(merchant.id)
        return True

    def _arrive_at_destination(
        self,
        world_id: str,
        cv: CaravanData,
        merchant: CitizenData,
        origin: SettlementData,
        dest: SettlementData,
        tiles: List[TileData],
        tick: int,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
        dirty_tiles: Optional[Set[int]] = None,
    ) -> None:
        """Unload physical cargo into destination, settle coin or barter return cargo, and start return leg."""
        goods_delivered = 0
        sale_value = 0
        delivered_names: List[str] = []

        for comm, qty in list(cv.cargo.items()):
            if qty <= 0:
                continue
            if comm in ("food", "preserved_food"):
                space = max(0, dest.reserves.food_capacity - (dest.reserves.food + dest.reserves.preserved_food))
            else:
                space = max(0, dest.reserves.material_capacity - settlement_material_used(dest))
            delivered = min(qty, space)
            if delivered > 0:
                setattr(dest.reserves, comm, int(getattr(dest.reserves, comm, 0)) + delivered)
                cv.cargo[comm] = qty - delivered
                goods_delivered += delivered
                sale_value += delivered * self.economy.get_price(dest, comm)
                delivered_names.append(comm)
            if cv.cargo.get(comm, 0) <= 0:
                cv.cargo.pop(comm, None)

        # Settlement payment: Coin if destination accepts & has treasury, else Barter return cargo!
        copper_paid = 0
        if sale_value > 0:
            # Non-minting destination can adopt currency when trading with a currency-using partner!
            if origin.currency_accepted and origin.currency_name and not dest.currency_accepted and cv.purse_copper > 0:
                self.economy.adopt_currency_via_trade(
                    dest, origin.currency_name, tick, notifications, global_events, chronicle_stats
                )

            if dest.currency_accepted and dest.treasury_copper > 0:
                copper_paid = min(sale_value, dest.treasury_copper)
                dest.treasury_copper -= copper_paid
                cv.purse_copper += copper_paid
                self.settlements.dirty_settlements.add(dest.id)

            # Barter or buy return cargo for any remaining value (or using caravan purse)
            remaining_credit = max(0, sale_value - copper_paid)
            bonuses = self.crafting.get_citizen_bonuses(merchant)
            carry_cap = 6 + merchant.attributes.STR // 4 + int(bonuses.get("carry_capacity_bonus", 0.0))
            cur_load = sum(cv.cargo.values())
            for r_comm in _TRADEABLE_COMMODITIES:
                if cur_load >= carry_cap or (remaining_credit <= 0 and cv.purse_copper < 20):
                    break
                if r_comm in delivered_names:
                    continue
                avail = self.economy.exportable_stock(dest, r_comm)
                if avail < 2:
                    continue
                p_here = max(1, self.economy.get_price(dest, r_comm))
                p_home = self.economy.get_price(origin, r_comm)
                if remaining_credit >= p_here:
                    take = min(avail, carry_cap - cur_load, remaining_credit // p_here)
                    if take > 0:
                        setattr(dest.reserves, r_comm, int(getattr(dest.reserves, r_comm, 0)) - take)
                        cv.cargo[r_comm] = cv.cargo.get(r_comm, 0) + take
                        remaining_credit -= take * p_here
                        cur_load += take
                elif p_home > p_here + 2 and cv.purse_copper >= p_here and dest.currency_accepted:
                    take = min(avail, carry_cap - cur_load, cv.purse_copper // p_here)
                    if take > 0:
                        cost = take * p_here
                        cv.purse_copper -= cost
                        dest.treasury_copper += cost
                        setattr(dest.reserves, r_comm, int(getattr(dest.reserves, r_comm, 0)) - take)
                        cv.cargo[r_comm] = cv.cargo.get(r_comm, 0) + take
                        cur_load += take

        # Record transaction & begin physical return journey
        if goods_delivered > 0:
            # v0.7: Trigger local knowledge diffusion hook if wired
            on_arrival = getattr(self, "on_trade_arrival", None)
            if on_arrival is not None:
                on_arrival(origin, dest, tick)
            self.economy._record_tx(
                world_id,
                tick,
                dest,
                "caravan",
                merchant.id,
                merchant.name,
                delivered_names[0] if delivered_names else "goods",
                goods_delivered,
                copper_paid,
                f"Caravan from {origin.name} ({merchant.name}) delivered {goods_delivered} goods to {dest.name}.",
                chronicle_stats,
            )
            self.settlements.dirty_settlements.add(dest.id)

        # Destination resupply before starting the physical return leg (strictly conserved, respects emergency floors)
        ret_route_cost = self._estimate_route_cost(dest, origin, tiles)
        ret_food_need, ret_water_need, _df, _dw = self._estimate_leg_provisions(dest, origin, ret_route_cost, tiles)
        prov_cap = self._merchant_provision_cap(merchant)
        self._draw_provisions_from_settlement(
            merchant, dest, ret_food_need + 1, ret_water_need + 1, prov_cap, strict=False
        )
        # Also allow drinking/refilling from local freshwater near destination if still short on water
        if merchant.inventory.get("water", 0) < ret_water_need:
            fw_dest = self._find_accessible_freshwater(tiles, merchant.x, merchant.y) or self._find_accessible_freshwater(
                tiles, dest.x, dest.y
            )
            if fw_dest is not None:
                taken = consume_tile_freshwater(fw_dest, 3)
                if taken > 0:
                    if dirty_tiles is not None:
                        dirty_tiles.add(fw_dest.y * self.width + fw_dest.x)
                    merchant.needs.thirst = round(clamp01(merchant.needs.thirst + 0.58), 4)
                    cur_f = int(merchant.inventory.get("food", 0)) + int(merchant.inventory.get("preserved_food", 0))
                    cur_w = int(merchant.inventory.get("water", 0))
                    add_w = min(max(0, prov_cap - cur_f - cur_w), 2 if taken >= 2 else 1)
                    if add_w > 0:
                        merchant.inventory["water"] = cur_w + add_w

        cv.status = "returning"
        cv.dest_x, cv.dest_y = origin.x, origin.y
        self.dirty_caravans.add(cv.id)
        merchant.decision_reason = f"Delivered cargo to {dest.name}, resupplied, and returning to {origin.name}."
        dirty_citizens.add(merchant.id)

    def _arrive_back_home(
        self,
        world_id: str,
        cv: CaravanData,
        merchant: CitizenData,
        origin: SettlementData,
        dest: SettlementData,
        tick: int,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """Complete round-trip caravan, unload return cargo, pay merchant commission, and update TradeRoute."""
        goods_returned = 0
        return_val = 0
        return_goods: List[str] = []
        for comm, qty in list(cv.cargo.items()):
            if qty <= 0:
                continue
            if comm in ("food", "preserved_food"):
                space = max(0, origin.reserves.food_capacity - (origin.reserves.food + origin.reserves.preserved_food))
            else:
                space = max(0, origin.reserves.material_capacity - settlement_material_used(origin))
            unloaded = min(qty, space)
            if unloaded > 0:
                setattr(origin.reserves, comm, int(getattr(origin.reserves, comm, 0)) + unloaded)
                goods_returned += unloaded
                return_val += unloaded * self.economy.get_price(origin, comm)
                return_goods.append(comm)
            rem = qty - unloaded
            if rem > 0:
                merchant.inventory[comm] = int(merchant.inventory.get(comm, 0)) + rem
            cv.cargo.pop(comm, None)

        # Split returned purse cleanly between merchant commission (35%) and origin treasury (65%)
        purse = max(0, int(cv.purse_copper))
        cv.purse_copper = 0
        if purse > 0:
            if not origin.currency_accepted and dest.currency_accepted and dest.currency_name:
                self.economy.adopt_currency_via_trade(
                    origin, dest.currency_name, tick, notifications, global_events, chronicle_stats
                )
            merchant_cut = max(1, (purse * 35) // 100)
            sett_cut = purse - merchant_cut
            merchant.copper_balance += merchant_cut
            merchant.lifetime_earnings += merchant_cut
            origin.treasury_copper += sett_cut
            record_citizen_tx(
                merchant, tick, "caravan", f"Caravan profit ({origin.name} ↔ {dest.name})", merchant_cut
            )
            self.settlements.dirty_settlements.add(origin.id)

        # Update or create persistent TradeRouteData
        ka, kb = self._route_key(origin.id, dest.id)
        sa = self.settlements.settlements.get(ka) or origin
        sb = self.settlements.settlements.get(kb) or dest
        route = self._find_route(ka, kb)
        is_new_route = route is None
        if route is None:
            rid = f"rte-{self._next_route_seq:04d}"
            self._next_route_seq += 1
            route = TradeRouteData(
                id=rid,
                world_id=world_id,
                settlement_a_id=ka,
                settlement_a_name=sa.name,
                settlement_b_id=kb,
                settlement_b_name=sb.name,
                ax=sa.x,
                ay=sa.y,
                bx=sb.x,
                by=sb.y,
                distance=abs(sa.x - sb.x) + abs(sa.y - sb.y),
                established_tick=tick,
            )
            self.routes[rid] = route

        route.trips_completed += 1
        route.total_goods_moved += max(1, goods_returned)
        route.total_copper_volume += purse + return_val
        route.last_trip_tick = tick
        for g in return_goods:
            if g not in route.primary_goods:
                route.primary_goods.append(g)
        del route.primary_goods[5:]

        # Formal Trade Agreement after >= 3 successful round trips
        if not route.agreement_active and route.trips_completed >= 3:
            route.agreement_active = True
            if dest.id not in origin.trade_partner_ids:
                origin.trade_partner_ids.append(dest.id)
            if origin.id not in dest.trade_partner_ids:
                dest.trade_partner_ids.append(origin.id)
            msg = f"{origin.name} and {dest.name} formalized a Trade Agreement after {route.trips_completed} caravan trips."
            self.settlements.add_history(origin, tick, "TRADE", msg)
            self.settlements.add_history(dest, tick, "TRADE", msg)
            global_events.append(("TRADE", msg))

        self.dirty_routes.add(route.id)
        cv.status = "completed"
        self.dirty_caravans.add(cv.id)
        self.active_caravan_by_merchant.pop(merchant.id, None)

        # Progression XP & Caravan Pioneer title
        self.progression.award_skill_xp(merchant, "trading", 9.0, tick, notifications)
        self.progression.award_skill_xp(merchant, "navigation", 5.0, tick, notifications)
        self.progression.award_experience(
            merchant, 10.0, tick, f"completed trade caravan to {dest.name}", notifications
        )
        if is_new_route:
            self.progression.grant_title(
                merchant,
                "caravan_pioneer",
                tick,
                f"Established trade route between {origin.name} and {dest.name}",
                notifications,
            )
            msg = f"Trade route established between {origin.name} and {dest.name} by merchant {merchant.name}."
            global_events.append(("TRADE", msg))
            notifications.append(("TRADE_ROUTE_ESTABLISHED", f"TRADE ROUTE — {origin.name} ↔ {dest.name}", msg, merchant.id))
            if chronicle_stats is not None:
                chronicle_stats["trade_routes_established"] = chronicle_stats.get("trade_routes_established", 0) + 1

        if chronicle_stats is not None:
            chronicle_stats["caravans_completed"] = chronicle_stats.get("caravans_completed", 0) + 1

        merchant.recent_events.insert(
            0, CitizenPersonalEvent(tick=tick, message=f"Completed trade caravan to {dest.name}.")
        )
        merchant.decision_reason = f"Completed trade journey from {dest.name} to {origin.name}."
        dirty_citizens.add(merchant.id)

    def _abort_caravan(
        self,
        cv: CaravanData,
        merchant: CitizenData,
        origin: Optional[SettlementData],
        tick: int,
        dirty_citizens: Set[str],
        reason: str = "interrupted",
    ) -> None:
        """Safely abort a caravan while strictly conserving every copper and cargo unit."""
        purse = max(0, int(cv.purse_copper))
        cv.purse_copper = 0
        if purse > 0:
            if merchant.life_status == "alive":
                merchant.copper_balance += purse
                dirty_citizens.add(merchant.id)
            elif origin is not None and origin.status != "abandoned":
                origin.treasury_copper += purse
                self.settlements.dirty_settlements.add(origin.id)
            else:
                # Attach to deceased merchant before inheritance settles so zero copper vanishes!
                merchant.copper_balance += purse
                dirty_citizens.add(merchant.id)
        for comm, qty in list(cv.cargo.items()):
            if qty > 0:
                # Transfer physical cargo onto the merchant (never teleport or silently discard!)
                merchant.inventory[comm] = int(merchant.inventory.get(comm, 0)) + qty
                dirty_citizens.add(merchant.id)
            cv.cargo.pop(comm, None)
        cv.status = "aborted"
        self.dirty_caravans.add(cv.id)
        self.active_caravan_by_merchant.pop(merchant.id, None)
        if merchant.life_status == "alive":
            merchant.recent_events.insert(
                0,
                CitizenPersonalEvent(
                    tick=tick,
                    message=f"Aborted caravan to {cv.destination_name} ({reason}); conserving cargo and purse.",
                ),
            )
            merchant.decision_reason = f"Diverted from caravan ({reason}) to attend to survival."
            dirty_citizens.add(merchant.id)

    def handle_merchant_death(
        self,
        deceased: CitizenData,
        tick: int,
        dirty_citizens: Set[str],
    ) -> None:
        """If a merchant dies mid-journey, preserve all caravan purse & cargo on their estate before inheritance."""
        cid = self.active_caravan_by_merchant.get(deceased.id)
        if not cid or cid not in self.caravans:
            return
        cv = self.caravans[cid]
        purse = max(0, int(cv.purse_copper))
        cv.purse_copper = 0
        if purse > 0:
            deceased.copper_balance += purse
            dirty_citizens.add(deceased.id)
        for comm, qty in list(cv.cargo.items()):
            if qty > 0:
                deceased.inventory[comm] = int(deceased.inventory.get(comm, 0)) + qty
                dirty_citizens.add(deceased.id)
            cv.cargo.pop(comm, None)
        cv.status = "aborted"
        self.dirty_caravans.add(cv.id)
        self.active_caravan_by_merchant.pop(deceased.id, None)
