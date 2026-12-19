"""Hemisphere-seasonal agriculture, bounded wells, spoilage & conservation accounting (v0.5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from app.models.schemas import (
    ALL_COMMODITY_KEYS,
    BuildingData,
    CitizenData,
    FarmPlotData,
    MATERIAL_STORAGE_KEYS,
    SettlementData,
    TileData,
)
from app.simulation.climate import clamp01, seasons_for_tick
from app.simulation.progression import RANK_INDEX

SEED_COST_FOOD = 2


@dataclass(slots=True)
class ResourceLedger:
    """Auditable conservation ledger verifying zero duplicated resources, items, or currency."""

    harvested_from_tiles: int = 0
    harvested_from_farms: int = 0
    drawn_from_wells: int = 0
    deposited_to_reserves: int = 0
    withdrawn_from_reserves: int = 0
    spent_on_seeds: int = 0
    spent_on_construction: int = 0
    spent_on_maintenance: int = 0
    spoiled_food: int = 0
    # v0.6 Prosperity conservation counters
    crafted_inputs_consumed: int = 0
    crafted_outputs_produced: int = 0
    production_waste: int = 0
    currency_minted: int = 0
    currency_retired: int = 0
    items_crafted: int = 0
    items_repaired: int = 0
    items_broken: int = 0
    herbal_salves_used: int = 0
    # v0.7 Arcana mana & arcane conservation counters
    mana_drawn_from_tiles: float = 0.0
    mana_spent_casting: float = 0.0
    mana_spent_enchanting: float = 0.0
    mana_spent_magitech: float = 0.0
    mana_charged_crystals: float = 0.0
    spells_cast: int = 0
    spells_failed: int = 0
    enchantments_applied: int = 0
    magitech_cycles: int = 0
    # v0.8 Legends fauna, combat, quest escrow & dungeon conservation counters
    harvested_from_wildlife: int = 0
    harvested_from_monsters: int = 0
    harvested_from_dungeons: int = 0
    quest_escrow_deposited: int = 0
    quest_escrow_paid: int = 0
    quest_escrow_refunded: int = 0
    combat_encounters: int = 0
    monsters_slain: int = 0
    citizens_fallen_combat: int = 0
    # v0.9 Otherworld & audited Observer Intervention counters
    observer_resources_granted: int = 0
    observer_mana_injected: float = 0.0
    observer_mana_drained: float = 0.0
    expedition_estates_recovered: int = 0


EconomicLedger = ResourceLedger


def settlement_material_used(settlement: SettlementData) -> int:
    res = settlement.reserves
    return sum(int(getattr(res, k, 0)) for k in MATERIAL_STORAGE_KEYS)


def deposit_resource(
    citizen: CitizenData,
    settlement: SettlementData,
    resource: str,
    requested: int,
    ledger: Optional[ResourceLedger] = None,
) -> int:
    """Transfer strictly conserved integer units from citizen inventory into settlement reserves."""
    if requested <= 0 or resource not in ALL_COMMODITY_KEYS:
        return 0
    have = int(citizen.inventory.get(resource, 0))
    if have <= 0:
        return 0
    res = settlement.reserves
    if resource in ("food", "preserved_food"):
        cur_food_total = res.food + res.preserved_food
        space = max(0, res.food_capacity - cur_food_total)
        moved = min(have, requested, space)
        if moved > 0:
            citizen.inventory[resource] = have - moved
            setattr(res, resource, getattr(res, resource) + moved)
    elif resource == "water":
        space = max(0, res.water_capacity - res.water)
        moved = min(have, requested, space)
        if moved > 0:
            citizen.inventory["water"] = have - moved
            res.water += moved
    elif resource in MATERIAL_STORAGE_KEYS:
        cur_mat = settlement_material_used(settlement)
        space = max(0, res.material_capacity - cur_mat)
        moved = min(have, requested, space)
        if moved > 0:
            citizen.inventory[resource] = have - moved
            setattr(res, resource, getattr(res, resource) + moved)
    else:
        return 0

    if moved > 0 and ledger is not None:
        ledger.deposited_to_reserves += moved
    return moved


def withdraw_resource(
    citizen: CitizenData,
    settlement: SettlementData,
    resource: str,
    requested: int,
    allow_shortage_priority: bool = True,
    ledger: Optional[ResourceLedger] = None,
) -> int:
    """
    Transfer strictly conserved integer units from settlement communal reserves to a resident.
    During shortages (<25% resident daily buffer), prioritizes infants, children, expecting/caregiving
    parents, and critically starving/dehydrated residents.
    """
    if requested <= 0 or resource not in ("food", "water"):
        return 0
    res = settlement.reserves
    available = res.food if resource == "food" else res.water
    if available <= 0:
        return 0

    if allow_shortage_priority:
        shortage_threshold = max(4, int(settlement.resident_count * 0.45))
        if available < shortage_threshold:
            is_vulnerable = (
                citizen.life_stage in ("infancy", "childhood")
                or citizen.pregnancy_ticks_remaining > 0
                or (resource == "food" and citizen.needs.hunger < 0.28)
                or (resource == "water" and citizen.needs.thirst < 0.28)
            )
            if not is_vulnerable:
                return 0

    moved = min(requested, available)
    if resource == "food":
        res.food -= moved
        citizen.inventory["food"] = citizen.inventory.get("food", 0) + moved
    else:
        res.water -= moved
        citizen.inventory["water"] = citizen.inventory.get("water", 0) + moved

    if moved > 0 and ledger is not None:
        ledger.withdrawn_from_reserves += moved
    return moved


def spend_settlement_materials(
    settlement: SettlementData,
    costs: Dict[str, int],
    ledger: Optional[ResourceLedger] = None,
    is_maintenance: bool = False,
) -> bool:
    """Atomically verify and deduct construction/maintenance materials from communal reserves."""
    res = settlement.reserves
    for mat, qty in costs.items():
        if qty <= 0:
            continue
        if getattr(res, mat, 0) < qty:
            return False
    total_spent = 0
    for mat, qty in costs.items():
        if qty <= 0:
            continue
        setattr(res, mat, getattr(res, mat) - qty)
        total_spent += qty
    if ledger is not None:
        if is_maintenance:
            ledger.spent_on_maintenance += total_spent
        else:
            ledger.spent_on_construction += total_spent
    return True


def local_season_for_tile(y: int, height: int, tick: int) -> Tuple[str, bool]:
    """Return (local_season, is_equatorial) respecting opposite Northern/Southern hemispheres."""
    _, north_s, south_s, _, _ = seasons_for_tick(tick)
    lat = 1.0 - (2.0 * y) / max(1, height - 1)
    is_equatorial = abs(lat) <= 0.22
    local_s = north_s if y < height // 2 else south_s
    return local_s, is_equatorial


def step_farms(
    farms: Dict[str, FarmPlotData],
    settlements: Dict[str, SettlementData],
    buildings_by_settlement: Dict[str, List[BuildingData]],
    tiles: List[TileData],
    width: int,
    height: int,
    tick: int,
    dirty_farms: Set[str],
    dirty_settlements: Set[str],
    active_magitech_by_settlement: Optional[Dict[str, Set[str]]] = None,
) -> None:
    """Advance crop growth & weather damage across all active farm plots (called every 5 ticks)."""
    for farm in farms.values():
        sett = settlements.get(farm.settlement_id)
        if sett is None or sett.status == "abandoned":
            continue
        tile = tiles[farm.y * width + farm.x]
        local_season, is_eq = local_season_for_tile(farm.y, height, tick)

        # Check water access (local freshwater or completed settlement well + v0.7 Magitech/spell irrigation)
        has_well = any(
            b.building_type == "well" and b.status == "complete"
            for b in buildings_by_settlement.get(sett.id, ())
        )
        has_real_water = (has_well and sett.reserves.water > 0) or tile.freshwater_amount > 0
        water_supply = clamp01(
            tile.moisture * 0.65
            + (0.25 if tile.freshwater_amount > 0 else 0.0)
            + (0.22 if has_well and sett.reserves.water > 0 else 0.0)
        )
        # v0.7: Mana-Assisted Irrigation & Channel Irrigation require real local freshwater or well water
        if has_real_water:
            if active_magitech_by_settlement and "mana_irrigation" in active_magitech_by_settlement.get(sett.id, ()):
                water_supply = clamp01(water_supply + 0.25)
            if sett.active_irrigation_until_tick >= tick:
                water_supply = clamp01(water_supply + 0.20)
        farm.watered_level = round(water_supply, 3)

        if farm.crop_state in ("planted", "growing"):
            # Climate hazard check: freezing or severe arid drought can wither crops
            if tile.seasonal_condition in ("freezing", "arid_heat") and water_supply < 0.35:
                farm.growth_progress = max(0.0, round(farm.growth_progress - 0.06, 3))
                if farm.growth_progress <= 0.02:
                    farm.crop_state = "withered"
                    farm.tended_ticks = 0
                dirty_farms.add(farm.id)
                continue

            if not is_eq and local_season == "Winter" and tile.temperature < 0.30:
                farm.crop_state = "withered"
                farm.growth_progress = 0.0
                dirty_farms.add(farm.id)
                continue

            # Natural growth over 5 ticks (~140-180 ticks to full maturity in good climate)
            temp_ok = 1.0 - min(1.0, abs(tile.temperature - 0.58) * 1.9)
            growth_step = max(
                0.005,
                0.026 * (0.45 + 0.55 * tile.fertility) * (0.40 + 0.60 * water_supply) * (0.50 + 0.50 * temp_ok),
            )
            if farm.tended_ticks > 0:
                growth_step *= 1.25
            farm.growth_progress = round(min(1.0, farm.growth_progress + growth_step), 3)
            if farm.growth_progress >= 1.0:
                farm.crop_state = "ready"
            elif farm.crop_state == "planted" and farm.growth_progress >= 0.12:
                farm.crop_state = "growing"
            dirty_farms.add(farm.id)
        elif farm.crop_state == "withered":
            # Reset to fallow when favorable planting season returns
            if (is_eq and tile.moisture >= 0.32) or local_season == "Spring":
                farm.crop_state = "fallow"
                farm.growth_progress = 0.0
                farm.tended_ticks = 0
                dirty_farms.add(farm.id)


def perform_farm_work(
    citizen: CitizenData,
    farm: FarmPlotData,
    settlement: SettlementData,
    tile: TileData,
    height: int,
    tick: int,
    dirty_farms: Set[str],
    dirty_settlements: Set[str],
    ledger: Optional[ResourceLedger] = None,
) -> Tuple[str, int]:
    """
    Execute citizen farming labor on a plot: plant in Spring/equatorial moist window,
    tend growing crops, or harvest ready crops. Returns (action_summary, harvested_food).
    """
    local_season, is_eq = local_season_for_tile(farm.y, height, tick)
    farming_rank = 0
    for s in citizen.skills:
        if s.skill_id == "farming":
            farming_rank = RANK_INDEX.get(s.rank, 0)
            break

    # 1. Harvest ready crop
    if farm.crop_state == "ready":
        base_yield = 11.0 + 11.0 * tile.fertility + 5.0 * farm.watered_level
        tend_bonus = min(6.0, farm.tended_ticks * 0.45)
        skill_mult = 1.0 + 0.08 * farming_rank + 0.18 * citizen.aptitudes.survival
        # v0.7: Seasonal Crop Rotation tech (+18%) and Verdant Sovereign unique skill (+20%)
        if "crop_rotation" in settlement.discovered_tech_ids:
            skill_mult *= 1.18
        if any(u.bonus_key == "farm_yield_mult" for u in citizen.unique_skills_earned):
            skill_mult *= 1.20
        harvest = max(8, min(36, int(round((base_yield + tend_bonus) * skill_mult))))
        citizen.harvests_count += 1

        # Store primarily in settlement reserves (bounded by capacity); overflow into personal bag
        res = settlement.reserves
        to_sett = min(harvest, max(0, res.food_capacity - res.food))
        res.food += to_sett
        remainder = harvest - to_sett
        if remainder > 0:
            carry_cap = 8 + citizen.attributes.STR // 4
            cur_food = citizen.inventory.get("food", 0)
            to_bag = min(remainder, max(0, carry_cap - cur_food))
            citizen.inventory["food"] = cur_food + to_bag
            actual_harvest = to_sett + to_bag
        else:
            actual_harvest = to_sett

        farm.crop_state = "fallow"
        farm.growth_progress = 0.0
        farm.tended_ticks = 0
        farm.last_harvest_yield = actual_harvest
        farm.total_harvested += actual_harvest
        settlement.total_harvested += actual_harvest
        if ledger is not None:
            ledger.harvested_from_farms += actual_harvest
        dirty_farms.add(farm.id)
        dirty_settlements.add(settlement.id)
        return f"Harvested +{actual_harvest} crops from {settlement.name} farm.", actual_harvest

    # 2. Plant fallow/withered plot during viable window (consumes real SEED_COST_FOOD)
    can_plant_season = (
        local_season in ("Spring", "Summer")
        or (is_eq and tile.moisture >= 0.30)
    ) and tile.seasonal_condition not in ("freezing", "arid_heat")
    if farm.crop_state in ("fallow", "withered") and can_plant_season:
        paid = False
        if settlement.reserves.food >= SEED_COST_FOOD:
            settlement.reserves.food -= SEED_COST_FOOD
            paid = True
        elif citizen.inventory.get("food", 0) >= SEED_COST_FOOD:
            citizen.inventory["food"] -= SEED_COST_FOOD
            paid = True
        if paid:
            if ledger is not None:
                ledger.spent_on_seeds += SEED_COST_FOOD
            farm.crop_state = "planted"
            farm.growth_progress = 0.04
            farm.tended_ticks = 1
            dirty_farms.add(farm.id)
            dirty_settlements.add(settlement.id)
            return f"Planted seasonal crops at {settlement.name} (-{SEED_COST_FOOD} seed grain).", 0
        return f"Awaiting seed grain to plant farm at {settlement.name}.", 0

    # 3. Tend planted/growing crop
    if farm.crop_state in ("planted", "growing"):
        farm.tended_ticks += 1
        farm.growth_progress = round(min(1.0, farm.growth_progress + 0.035 + 0.005 * farming_rank), 3)
        if farm.growth_progress >= 1.0:
            farm.crop_state = "ready"
        elif farm.crop_state == "planted":
            farm.crop_state = "growing"
        dirty_farms.add(farm.id)
        return f"Tended growing crops at {settlement.name} ({round(farm.growth_progress * 100)}%).", 0

    return f"Checked dormant farm plot at {settlement.name} during {local_season}.", 0


def step_wells_and_spoilage(
    settlements: Dict[str, SettlementData],
    buildings_by_settlement: Dict[str, List[BuildingData]],
    tiles: List[TileData],
    width: int,
    tick: int,
    dirty_settlements: Set[str],
    ledger: Optional[ResourceLedger] = None,
    active_magitech_by_settlement: Optional[Dict[str, Set[str]]] = None,
) -> int:
    """
    Bounded groundwater draw for completed wells + daily food spoilage (cut 65% by Granary).
    Runs every 5 ticks for O(S) efficiency; returns number of active shortage alerts.
    """
    shortage_events = 0
    for sett in settlements.values():
        if sett.status == "abandoned":
            continue
        blds = buildings_by_settlement.get(sett.id, ())
        has_granary = any(b.building_type == "granary" and b.status == "complete" for b in blds)

        # 1. Bounded well groundwater replenishment (zero in severe arid heat drought)
        for b in blds:
            if b.building_type == "well" and b.status == "complete":
                wt = tiles[b.y * width + b.x]
                if wt.seasonal_condition == "arid_heat" or wt.moisture < 0.14:
                    continue
                base_m = wt.base_moisture if wt.base_moisture is not None else wt.moisture
                # Bounded draw over 5 ticks (~12-26 water per 90-tick season per well)
                if tick % 15 == 0:
                    draw = max(1, min(4, int(round(1.5 + 3.0 * base_m * wt.moisture))))
                    space = max(0, sett.reserves.water_capacity - sett.reserves.water)
                    added = min(draw, space)
                    if added > 0:
                        sett.reserves.water += added
                        if ledger is not None:
                            ledger.drawn_from_wells += added
                        dirty_settlements.add(sett.id)

        # 2. Realistic food spoilage (cut 65% by Granary, plus bounded pottery/tech/Rime/Vault mitigations; never 0%)
        if tick % 15 == 0 and sett.reserves.food > 8:
            mit = 1.0
            if sett.reserves.pottery >= 4:
                mit *= 0.85
            if "salting_preservation" in sett.discovered_tech_ids:
                mit *= 0.80
            if sett.active_rime_until_tick >= tick:
                mit *= 0.65
            if active_magitech_by_settlement and "preservation_vault" in active_magitech_by_settlement.get(sett.id, ()):
                mit *= 0.70
            # Never eliminate spoilage completely
            mit = max(0.28, mit)
            rate = (0.008 if has_granary else 0.024) * mit
            lost = max(1, int(round(sett.reserves.food * rate))) if sett.reserves.food >= 20 else 0
            if lost > 0:
                lost = min(lost, sett.reserves.food)
                sett.reserves.food -= lost
                sett.total_spoiled += lost
                if ledger is not None:
                    ledger.spoiled_food += lost
                dirty_settlements.add(sett.id)

        if tick % 90 == 0 and sett.reserves.preserved_food >= 12:
            p_mit = 0.70 if (
                active_magitech_by_settlement
                and "preservation_vault" in active_magitech_by_settlement.get(sett.id, ())
            ) else 1.0
            p_lost = max(1, int(round(sett.reserves.preserved_food * 0.02 * p_mit)))
            p_lost = min(p_lost, sett.reserves.preserved_food)
            sett.reserves.preserved_food -= p_lost
            sett.total_spoiled += p_lost
            if ledger is not None:
                ledger.spoiled_food += p_lost
            dirty_settlements.add(sett.id)

        # 3. Track genuine shortage pressure
        if sett.resident_count >= 4 and (sett.reserves.food == 0 or sett.reserves.water == 0):
            sett.shortage_ticks += 5
            if sett.shortage_ticks % 45 == 0:
                shortage_events += 1
        elif sett.shortage_ticks > 0:
            sett.shortage_ticks = max(0, sett.shortage_ticks - 5)

    return shortage_events
