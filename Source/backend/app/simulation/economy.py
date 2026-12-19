"""Bounded scarcity markets, distinct currency issuance vs. acceptance, barter & guild economics (v0.6)."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    MAX_STORED_MARKET_TRANSACTIONS,
    PRICE_MAX_MULT,
    PRICE_MIN_MULT,
    SEASONAL_MINT_CAP_PER_RESIDENT,
)
from app.models.schemas import (
    ALL_COMMODITY_KEYS,
    CitizenData,
    ItemInstance,
    MarketTransactionData,
    NotificationCategoryType,
    SettlementData,
    TileData,
)
from app.simulation.agriculture import (
    ResourceLedger,
    local_season_for_tile,
    settlement_material_used,
    spend_settlement_materials,
)
from app.simulation.crafting import CraftingSystem
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG, derive_int_seed
from app.simulation.settlements import SettlementSystem
from app.simulation.wealth import WealthSystem, format_copper, record_citizen_tx

_CURRENCY_SUFFIXES = ("Crowns", "Marks", "Pence", "Shillings", "Coins", "Talents", "Sovereigns")


class EconomySystem:
    """
    Coordinates bounded local scarcity pricing, lawful resource-backed currency issuance,
    separate trade-based currency acceptance, emergency ration shielding, autonomous market
    buy/sell/barter, and guild economic cooperation.
    """

    def __init__(
        self,
        seed: str,
        height: int,
        settlements: SettlementSystem,
        governance: GovernanceSystem,
        guilds: GuildSystem,
        crafting: CraftingSystem,
        wealth: WealthSystem,
        progression: ProgressionSystem,
    ) -> None:
        self.seed = seed
        self.height = height
        self.settlements = settlements
        self.governance = governance
        self.guilds = guilds
        self.crafting = crafting
        self.wealth = wealth
        self.progression = progression
        self._base_seed_int = derive_int_seed(seed, "economy_v06_base")

        self.transactions: List[MarketTransactionData] = []
        self.pending_transactions: List[MarketTransactionData] = []

    def reset_stores(self, transactions: List[MarketTransactionData]) -> None:
        self.transactions = list(transactions)[:MAX_STORED_MARKET_TRANSACTIONS]
        self.pending_transactions.clear()

    def _record_tx(
        self,
        world_id: str,
        tick: int,
        settlement: SettlementData,
        kind: str,
        actor_id: Optional[str],
        actor_name: str,
        commodity_or_item: str,
        quantity: int,
        copper_amount: int,
        summary: str,
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        tx = MarketTransactionData(
            world_id=world_id,
            tick=tick,
            settlement_id=settlement.id,
            settlement_name=settlement.name,
            kind=kind,  # type: ignore[arg-type]
            actor_id=actor_id,
            actor_name=actor_name,
            commodity_or_item=commodity_or_item,
            quantity=quantity,
            copper_amount=copper_amount,
            summary=summary,
        )
        self.transactions.insert(0, tx)
        if len(self.transactions) > MAX_STORED_MARKET_TRANSACTIONS:
            del self.transactions[MAX_STORED_MARKET_TRANSACTIONS:]
        self.pending_transactions.append(tx)
        if chronicle_stats is not None and kind in ("buy", "sell", "barter", "caravan"):
            chronicle_stats["trade_transactions"] = chronicle_stats.get("trade_transactions", 0) + 1

    def get_price(self, settlement: SettlementData, commodity: str) -> int:
        if commodity in settlement.market_prices and settlement.market_prices[commodity] > 0:
            return int(settlement.market_prices[commodity])
        cdef = self.crafting.registry.commodities.get(commodity)
        return cdef.base_price if cdef is not None else 10

    def emergency_food_floor(self, settlement: SettlementData) -> int:
        """Minimum communal food reserve shielded from commercial export or non-emergency sales."""
        return max(12, settlement.resident_count * 2)

    def emergency_water_floor(self, settlement: SettlementData) -> int:
        """Minimum communal water reserve shielded from commercial export or non-emergency sales."""
        return max(10, settlement.resident_count * 2)

    def exportable_stock(self, settlement: SettlementData, commodity: str) -> int:
        """Return how many integer units may be traded commercially without breaching emergency reserves."""
        raw = int(getattr(settlement.reserves, commodity, 0))
        if commodity == "food":
            return max(0, raw - self.emergency_food_floor(settlement))
        if commodity == "water":
            return max(0, raw - self.emergency_water_floor(settlement))
        return max(0, raw)

    def step_prices(self, tiles: List[TileData], width: int, tick: int) -> None:
        """
        Every 15 ticks: update bounded local scarcity prices [0.35x .. 3.20x base]
        for all active settlements using smoothed EMA so prices respond smoothly to seasons & scarcity.
        """
        commodities = self.crafting.registry.commodities
        for sett in self.settlements.settlements.values():
            if sett.status == "abandoned":
                continue
            local_season, is_eq = local_season_for_tile(sett.y, self.height, tick)
            tile = tiles[sett.y * width + sett.x]
            pop = max(4, sett.resident_count)
            has_market = self.settlements.has_completed_building(sett.id, "marketplace")
            has_smithy = self.settlements.has_completed_building(sett.id, "smithy")
            has_smeltery = self.settlements.has_completed_building(sett.id, "smeltery")

            new_prices: Dict[str, int] = dict(sett.market_prices)
            for cid, cdef in commodities.items():
                stock = int(getattr(sett.reserves, cid, 0))
                # Target reserve scales naturally with population, season, and local infrastructure
                if cid == "food":
                    target = pop * (3.2 if (not is_eq and local_season in ("Autumn", "Winter")) else 2.4)
                elif cid == "water":
                    target = pop * (2.6 if tile.seasonal_condition in ("arid", "arid_heat") else 1.8)
                elif cid == "preserved_food":
                    target = pop * (1.6 if (not is_eq and local_season in ("Autumn", "Winter")) else 1.0)
                elif cid == "timber":
                    target = max(16.0, pop * (1.8 if local_season == "Winter" else 1.3))
                elif cid in ("stone", "clay"):
                    target = max(12.0, pop * 0.9)
                elif cid == "ore":
                    target = max(10.0, pop * (1.1 if has_smeltery else 0.55))
                elif cid == "metal_ingot":
                    target = max(8.0, pop * (0.95 if has_smithy else 0.45))
                elif cid in ("planks", "woven_cloth", "pottery", "minerals"):
                    target = max(8.0, pop * 0.65)
                else:
                    target = max(5.0, pop * 0.35)

                eps = 6.0
                ratio = (target + eps) / (stock + eps)
                season_mult = 1.0
                if cid in ("food", "preserved_food", "timber") and not is_eq and local_season == "Winter":
                    season_mult = 1.15
                elif cid in ("water", "preserved_food") and tile.seasonal_condition in ("arid", "arid_heat"):
                    season_mult = 1.18

                # Formal marketplaces slightly tighten price spreads through market competition
                spread_damp = 0.92 if has_market else 1.0
                raw_target = cdef.base_price * (ratio ** (cdef.elasticity * spread_damp)) * season_mult
                min_p = max(2, int(round(cdef.base_price * PRICE_MIN_MULT)))
                max_p = max(min_p + 1, int(round(cdef.base_price * PRICE_MAX_MULT)))
                clamped_target = max(min_p, min(max_p, raw_target))

                old_p = new_prices.get(cid, cdef.base_price)
                smoothed = int(round(old_p * 0.75 + clamped_target * 0.25))
                new_prices[cid] = max(min_p, min(max_p, smoothed))

            sett.market_prices = new_prices
            self.settlements.dirty_settlements.add(sett.id)

    def adopt_currency_via_trade(
        self,
        settlement: SettlementData,
        currency_name: str,
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """
        Allow ANY non-minting settlement to accept an established currency obtained through
        inter-settlement trade or polity membership without needing its own Smeltery.
        """
        if settlement.currency_accepted:
            return
        settlement.currency_accepted = True
        if not settlement.currency_name:
            settlement.currency_name = currency_name
        self.settlements.dirty_settlements.add(settlement.id)
        msg = f"{settlement.name} began accepting {settlement.currency_name} through regional trade."
        self.settlements.add_history(settlement, tick, "CURRENCY", msg)
        global_events.append(("ECONOMY", msg))
        notifications.append(("CURRENCY_ADOPTED", f"CURRENCY ACCEPTED — {settlement.name}", msg, settlement.leader_id))
        if chronicle_stats is not None:
            chronicle_stats["currencies_adopted"] = chronicle_stats.get("currencies_adopted", 0) + 1

    def step_currency_and_minting(
        self,
        world_id: str,
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        ledger: Optional[ResourceLedger] = None,
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """
        Every 30 ticks:
        - Reset seasonal minting counters every 90 ticks.
        - Authorize currency issuance ONLY when Marketplace + Smeltery + active legitimate Leader exist.
        - Mint strictly resource-backed coinage (consuming real ore/minerals + timber) within seasonal cap.
        - Spread currency acceptance peacefully across polity member settlements (without granting minting).
        """
        is_season_boundary = tick > 0 and tick % 90 == 0
        rng = FastRNG.mix(self._base_seed_int, tick, len(self.settlements.settlements) + 1)

        # 1. Propagate currency acceptance across polity settlements whose capital already accepts currency
        for pol in self.governance.polities.values():
            if pol.status != "active":
                continue
            cap = self.settlements.settlements.get(pol.capital_settlement_id)
            if cap and cap.currency_accepted and cap.currency_name:
                for sid in pol.member_settlement_ids:
                    member = self.settlements.settlements.get(sid)
                    if member and member.status != "abandoned" and not member.currency_accepted:
                        self.adopt_currency_via_trade(
                            member, cap.currency_name, tick, notifications, global_events, chronicle_stats
                        )

        # 2. Evaluate authorized issuance & ore-backed minting
        for sett in self.settlements.settlements.values():
            if sett.status == "abandoned":
                continue
            if is_season_boundary and sett.minted_this_season > 0:
                sett.minted_this_season = 0
                self.settlements.dirty_settlements.add(sett.id)

            has_market = self.settlements.has_completed_building(sett.id, "marketplace")
            has_smeltery = self.settlements.has_completed_building(sett.id, "smeltery")
            has_leader = bool(sett.leader_id) and sett.legitimacy >= 0.40

            # Authorize lawful currency issuance
            if not sett.currency_issuing and has_market and has_smeltery and has_leader and sett.resident_count >= 5:
                sett.currency_issuing = True
                sett.currency_accepted = True
                if not sett.currency_name:
                    prefix = sett.name.split()[0]
                    sett.currency_name = f"{prefix} {rng.choice(_CURRENCY_SUFFIXES)}"
                self.settlements.dirty_settlements.add(sett.id)
                msg = (
                    f"{sett.name} authorized lawful coinage ({sett.currency_name}) backed by "
                    f"Smeltery assay and {sett.leader_name or 'civic'} leadership."
                )
                self.settlements.add_history(sett, tick, "CURRENCY", msg)
                global_events.append(("ECONOMY", msg))
                notifications.append(
                    ("CURRENCY_ADOPTED", f"CURRENCY ISSUED — {sett.currency_name}", msg, sett.leader_id)
                )
                if chronicle_stats is not None:
                    chronicle_stats["currencies_adopted"] = chronicle_stats.get("currencies_adopted", 0) + 1

            # Lawful resource-backed minting under seasonal issuance cap
            if sett.currency_issuing and has_market and has_smeltery and has_leader:
                season_cap = max(100, sett.resident_count * SEASONAL_MINT_CAP_PER_RESIDENT)
                residents = self.settlements.residents_by_settlement.get(sett.id, [])
                local_coins = sett.treasury_copper + sum(r.copper_balance for r in residents)
                target_liquidity = max(250, sett.resident_count * 65)

                if local_coins < target_liquidity and sett.minted_this_season + 100 <= season_cap:
                    # Prefer high-grade batch (1 ore + 1 minerals + 1 timber -> 500c) if within cap & stock
                    if (
                        sett.reserves.ore >= 2
                        and sett.reserves.minerals >= 2
                        and sett.reserves.timber >= 4
                        and sett.minted_this_season + 500 <= season_cap
                        and local_coins + 350 <= target_liquidity
                    ):
                        if spend_settlement_materials(
                            sett, {"ore": 1, "minerals": 1, "timber": 1}, ledger=ledger
                        ):
                            self.wealth.mint_to_settlement(sett, 500, ledger=ledger)
                            self._record_tx(
                                world_id,
                                tick,
                                sett,
                                "mint",
                                sett.leader_id,
                                sett.leader_name or sett.name,
                                sett.currency_name or "Coinage",
                                500,
                                500,
                                f"Minted {format_copper(500)} from 1 ore, 1 minerals & 1 timber.",
                                chronicle_stats,
                            )
                            if chronicle_stats is not None:
                                chronicle_stats["currency_minted"] = chronicle_stats.get("currency_minted", 0) + 500
                    elif sett.reserves.ore >= 2 and sett.reserves.timber >= 4:
                        if spend_settlement_materials(sett, {"ore": 1, "timber": 1}, ledger=ledger):
                            self.wealth.mint_to_settlement(sett, 100, ledger=ledger)
                            self._record_tx(
                                world_id,
                                tick,
                                sett,
                                "mint",
                                sett.leader_id,
                                sett.leader_name or sett.name,
                                sett.currency_name or "Coinage",
                                100,
                                100,
                                f"Minted {format_copper(100)} from 1 ore & 1 timber.",
                                chronicle_stats,
                            )
                            if chronicle_stats is not None:
                                chronicle_stats["currency_minted"] = chronicle_stats.get("currency_minted", 0) + 100

    def perform_market_trade(
        self,
        world_id: str,
        citizen: CitizenData,
        settlement: SettlementData,
        tick: int,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        ledger: Optional[ResourceLedger] = None,
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> Tuple[bool, str]:
        """
        Execute one autonomous market decision (buy equipment, buy needed supplies, sell surplus,
        or bilateral barter when currency is unavailable/unadopted).
        Strictly conserves all goods, items, and integer copper.
        """
        use_coin = settlement.currency_accepted

        # 1. Try buying a needed functional item from settlement market stock
        owned_slots = {
            self.crafting.items[iid].equip_slot
            for iid in self.crafting.items_by_owner.get(("citizen", citizen.id), ())
            if iid in self.crafting.items and self.crafting.items[iid].durability > 0
        }
        market_items = self.crafting.get_owned_items("settlement", settlement.id)
        desired_item: Optional[ItemInstance] = None
        for it in sorted(market_items, key=lambda x: (-x.quality, x.value_copper, x.id)):
            if it.durability <= 0:
                continue
            if it.equip_slot not in owned_slots:
                desired_item = it
                break

        if desired_item is not None:
            price = max(10, desired_item.value_copper)
            # 1A. Purchase with Currency
            if use_coin and citizen.copper_balance >= price:
                if self.wealth.transfer_citizen_to_settlement(
                    citizen, settlement, price, tick, "buy", f"Bought {desired_item.name}", dirty_citizens
                ):
                    self.crafting.set_item_owner(
                        desired_item,
                        "citizen",
                        citizen.id,
                        citizen.x,
                        citizen.y,
                        tick,
                        f"Purchased by {citizen.name} at {settlement.name} for {format_copper(price)}.",
                        actor_id=citizen.id,
                        actor_name=citizen.name,
                    )
                    self.crafting.auto_equip_best(citizen)
                    self.progression.award_skill_xp(citizen, "trading", 3.5, tick, notifications)
                    self._record_tx(
                        world_id,
                        tick,
                        settlement,
                        "buy",
                        citizen.id,
                        citizen.name,
                        desired_item.name,
                        1,
                        price,
                        f"{citizen.name} bought {desired_item.rarity} {desired_item.name} for {format_copper(price)}.",
                        chronicle_stats,
                    )
                    return True, f"Bought {desired_item.name} at {settlement.name} for {format_copper(price)}."

            # 1B. Direct Bilateral Barter for Equipment (valid even with 0 coins!)
            barter_candidates = (
                "metal_ingot",
                "ore",
                "minerals",
                "planks",
                "pottery",
                "woven_cloth",
                "timber",
                "stone",
                "clay",
            )
            for mat in barter_candidates:
                have = int(citizen.inventory.get(mat, 0))
                if have <= 0:
                    continue
                unit_val = self.get_price(settlement, mat)
                need_qty = max(1, (price + unit_val - 1) // max(1, unit_val))
                mat_space = settlement.reserves.material_capacity - settlement_material_used(settlement)
                if have >= need_qty and mat_space >= need_qty:
                    citizen.inventory[mat] = have - need_qty
                    setattr(settlement.reserves, mat, int(getattr(settlement.reserves, mat, 0)) + need_qty)
                    self.crafting.set_item_owner(
                        desired_item,
                        "citizen",
                        citizen.id,
                        citizen.x,
                        citizen.y,
                        tick,
                        f"Bartered by {citizen.name} at {settlement.name} for {need_qty} {mat}.",
                        actor_id=citizen.id,
                        actor_name=citizen.name,
                    )
                    self.crafting.auto_equip_best(citizen)
                    record_citizen_tx(citizen, tick, "barter", f"Bartered {need_qty} {mat} for {desired_item.name}", 0)
                    dirty_citizens.add(citizen.id)
                    self.settlements.dirty_settlements.add(settlement.id)
                    self.progression.award_skill_xp(citizen, "trading", 3.5, tick, notifications)
                    self._record_tx(
                        world_id,
                        tick,
                        settlement,
                        "barter",
                        citizen.id,
                        citizen.name,
                        desired_item.name,
                        1,
                        0,
                        f"{citizen.name} bartered {need_qty} {mat} for {desired_item.name}.",
                        chronicle_stats,
                    )
                    return True, f"Bartered {need_qty} {mat} for {desired_item.name} at {settlement.name}."

        # 2. Buy Herbal Salve if injured & available
        if citizen.health < citizen.max_health * 0.72 and citizen.inventory.get("herbal_salve", 0) == 0:
            if settlement.reserves.herbal_salve >= 1:
                salve_p = self.get_price(settlement, "herbal_salve")
                if use_coin and citizen.copper_balance >= salve_p:
                    if self.wealth.transfer_citizen_to_settlement(
                        citizen, settlement, salve_p, tick, "buy", "Bought Herbal Salve", dirty_citizens
                    ):
                        settlement.reserves.herbal_salve -= 1
                        citizen.inventory["herbal_salve"] = 1
                        self._record_tx(
                            world_id,
                            tick,
                            settlement,
                            "buy",
                            citizen.id,
                            citizen.name,
                            "herbal_salve",
                            1,
                            salve_p,
                            f"{citizen.name} bought 1 herbal salve for {format_copper(salve_p)}.",
                            chronicle_stats,
                        )
                        return True, f"Purchased Herbal Salve at {settlement.name}."

        # 3. Sell surplus raw/refined goods to settlement market for Copper (or barter for food!)
        sell_order = (
            "metal_ingot",
            "ore",
            "minerals",
            "planks",
            "pottery",
            "woven_cloth",
            "herbal_salve",
            "timber",
            "stone",
            "clay",
        )
        for mat in sell_order:
            have = int(citizen.inventory.get(mat, 0))
            if have <= 0:
                continue
            mat_space = settlement.reserves.material_capacity - settlement_material_used(settlement)
            qty = min(have, 4, mat_space)
            if qty <= 0:
                continue
            unit_p = self.get_price(settlement, mat)
            total_p = qty * unit_p

            # 3A. Sell for Coin when currency accepted & treasury can afford
            if use_coin and settlement.treasury_copper >= total_p:
                if self.wealth.transfer_settlement_to_citizen(
                    settlement, citizen, total_p, tick, "sell", f"Sold {qty} {mat}", dirty_citizens
                ):
                    citizen.inventory[mat] = have - qty
                    setattr(settlement.reserves, mat, int(getattr(settlement.reserves, mat, 0)) + qty)
                    self.progression.award_skill_xp(citizen, "trading", 3.0, tick, notifications)
                    self._record_tx(
                        world_id,
                        tick,
                        settlement,
                        "sell",
                        citizen.id,
                        citizen.name,
                        mat,
                        qty,
                        total_p,
                        f"{citizen.name} sold {qty} {mat} to {settlement.name} for {format_copper(total_p)}.",
                        chronicle_stats,
                    )
                    return True, f"Sold {qty} {mat} at {settlement.name} for {format_copper(total_p)}."

            # 3B. Barter surplus materials for non-emergency surplus food/preserved_food
            if citizen.inventory.get("food", 0) < 3 and self.exportable_stock(settlement, "food") >= 2:
                food_p = max(1, self.get_price(settlement, "food"))
                food_gain = max(1, min(3, total_p // food_p, self.exportable_stock(settlement, "food")))
                citizen.inventory[mat] = have - qty
                setattr(settlement.reserves, mat, int(getattr(settlement.reserves, mat, 0)) + qty)
                settlement.reserves.food -= food_gain
                citizen.inventory["food"] = int(citizen.inventory.get("food", 0)) + food_gain
                record_citizen_tx(citizen, tick, "barter", f"Bartered {qty} {mat} for {food_gain} food", 0)
                dirty_citizens.add(citizen.id)
                self.settlements.dirty_settlements.add(settlement.id)
                self.progression.award_skill_xp(citizen, "trading", 2.8, tick, notifications)
                self._record_tx(
                    world_id,
                    tick,
                    settlement,
                    "barter",
                    citizen.id,
                    citizen.name,
                    mat,
                    qty,
                    0,
                    f"{citizen.name} bartered {qty} {mat} for {food_gain} food at {settlement.name}.",
                    chronicle_stats,
                )
                return True, f"Bartered {qty} {mat} for {food_gain} food at {settlement.name}."

        # 4. Buy commercial surplus food/preserved_food if hungry and wealthy (emergency floor strictly shielded!)
        if citizen.inventory.get("food", 0) < 2 and use_coin:
            if settlement.reserves.preserved_food >= 2:
                pf_p = self.get_price(settlement, "preserved_food")
                if citizen.copper_balance >= pf_p:
                    if self.wealth.transfer_citizen_to_settlement(
                        citizen, settlement, pf_p, tick, "buy", "Bought preserved rations", dirty_citizens
                    ):
                        settlement.reserves.preserved_food -= 1
                        citizen.inventory["preserved_food"] = int(citizen.inventory.get("preserved_food", 0)) + 1
                        self._record_tx(
                            world_id,
                            tick,
                            settlement,
                            "buy",
                            citizen.id,
                            citizen.name,
                            "preserved_food",
                            1,
                            pf_p,
                            f"{citizen.name} bought 1 preserved rations for {format_copper(pf_p)}.",
                            chronicle_stats,
                        )
                        return True, f"Bought preserved rations at {settlement.name}."
            elif self.exportable_stock(settlement, "food") >= 2:
                f_p = self.get_price(settlement, "food")
                if citizen.copper_balance >= f_p:
                    if self.wealth.transfer_citizen_to_settlement(
                        citizen, settlement, f_p, tick, "buy", "Bought provisions", dirty_citizens
                    ):
                        settlement.reserves.food -= 1
                        citizen.inventory["food"] = int(citizen.inventory.get("food", 0)) + 1
                        self._record_tx(
                            world_id,
                            tick,
                            settlement,
                            "buy",
                            citizen.id,
                            citizen.name,
                            "food",
                            1,
                            f_p,
                            f"{citizen.name} bought 1 food for {format_copper(f_p)}.",
                            chronicle_stats,
                        )
                        return True, f"Bought provisions at {settlement.name}."

        return False, f"Browsed {settlement.name} market stalls."

    def step_guild_economics(
        self,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
    ) -> None:
        """
        Every 30 ticks: voluntary member contributions to guild treasuries when members hold
        surplus coins, plus small guild stipends supporting apprentices/merchants in need.
        """
        for g in self.guilds.guilds.values():
            if g.member_count <= 0:
                continue
            living = [
                citizen_by_id[m.citizen_id]
                for m in g.members
                if m.citizen_id in citizen_by_id and citizen_by_id[m.citizen_id].life_status == "alive"
            ]
            # Voluntary dues from prosperous members (>= 50c)
            for m in living:
                if m.copper_balance >= 50:
                    dues = min(15, m.copper_balance // 8)
                    if self.wealth.transfer_citizen_to_guild(m, g, dues, tick, "Voluntary guild dues", dirty_citizens):
                        if dues >= 10:
                            self.progression.grant_title(
                                m,
                                "guild_patron",
                                tick,
                                f"Contributed {format_copper(dues)} to {g.name} treasury",
                                notifications,
                            )
            # Modest guild support stipends for active members with low funds (strictly from real guild treasury)
            if g.treasury_copper >= 40:
                for m in living:
                    if m.copper_balance < 15 and g.treasury_copper >= 25:
                        self.wealth.transfer_guild_to_citizen(
                            g, m, 15, tick, "Guild craft/trade stipend", dirty_citizens
                        )
                        break
