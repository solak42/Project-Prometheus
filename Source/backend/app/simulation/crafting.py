"""Data-driven crafting, production chains, quality/rarity, provenance & equipment system (v0.6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import RECIPES_REGISTRY_PATH
from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    CommodityDefinition,
    EquipSlotType,
    ItemInstance,
    ItemOwnerType,
    ItemProvenanceEntry,
    ItemRarityType,
    ItemTemplateDefinition,
    NotificationCategoryType,
    RecipeDefinition,
    SettlementData,
)
from app.simulation.agriculture import (
    ResourceLedger,
    settlement_material_used,
    spend_settlement_materials,
)
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG, derive_int_seed
from app.simulation.settlements import SettlementSystem


class RecipeRegistry:
    """Data-driven registry of commodities, crafting recipes, and persistent item templates."""

    def __init__(self, path: Path = RECIPES_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.commodities: Dict[str, CommodityDefinition] = {
            c["id"]: CommodityDefinition(**c) for c in raw["commodities"]
        }
        self.recipes: Dict[str, RecipeDefinition] = {
            r["id"]: RecipeDefinition(**r) for r in raw["recipes"]
        }
        self.item_templates: Dict[str, ItemTemplateDefinition] = {
            t["id"]: ItemTemplateDefinition(**t) for t in raw["item_templates"]
        }

    def list_commodities(self) -> List[CommodityDefinition]:
        return list(self.commodities.values())

    def list_recipes(self) -> List[RecipeDefinition]:
        return list(self.recipes.values())

    def list_item_templates(self) -> List[ItemTemplateDefinition]:
        return list(self.item_templates.values())


def classify_rarity(
    quality: int,
    crafter_skill_rank: str,
    material_tier: int,
    has_advanced_workshop: bool,
) -> ItemRarityType:
    """
    Strictly justified rarity classification (v0.6 implements Common through Epic).
    Legendary, Mythic, and Divine CANNOT roll randomly in v0.6 and are reserved
    for future multi-generation / Arcana / Legends mechanics.
    """
    rk = RANK_INDEX.get(crafter_skill_rank, 0)
    if quality >= 89 and rk >= RANK_INDEX["B"] and material_tier >= 2 and has_advanced_workshop:
        return "epic"
    if quality >= 75 and rk >= RANK_INDEX["C"] and material_tier >= 2:
        return "rare"
    if quality >= 55 and rk >= RANK_INDEX["D"]:
        return "uncommon"
    return "common"


_RARITY_VALUE_MULT: Dict[ItemRarityType, float] = {
    "common": 1.0,
    "uncommon": 1.35,
    "rare": 1.90,
    "epic": 2.75,
    "legendary": 4.20,
    "mythic": 6.50,
    "divine": 10.0,
}

_RARITY_DURABILITY_MULT: Dict[ItemRarityType, float] = {
    "common": 1.0,
    "uncommon": 1.15,
    "rare": 1.35,
    "epic": 1.60,
    "legendary": 2.0,
    "mythic": 2.5,
    "divine": 3.0,
}

_RARITY_BONUS_MULT: Dict[ItemRarityType, float] = {
    "common": 1.0,
    "uncommon": 1.12,
    "rare": 1.25,
    "epic": 1.42,
    "legendary": 1.65,
    "mythic": 1.9,
    "divine": 2.2,
}


class CraftingSystem:
    """Manages resource-conserving crafting, persistent items, equipment bonuses, wear & repair."""

    def __init__(
        self,
        seed: str,
        settlements: SettlementSystem,
        progression: ProgressionSystem,
        registry: Optional[RecipeRegistry] = None,
    ) -> None:
        self.seed = seed
        self.settlements = settlements
        self.progression = progression
        self.registry = registry or RecipeRegistry()
        self._base_seed_int = derive_int_seed(seed, "crafting_v06_base")

        self.items: Dict[str, ItemInstance] = {}
        self.items_by_owner: Dict[Tuple[str, str], List[str]] = {}
        self.dirty_items: Set[str] = set()
        self.deleted_items: Set[str] = set()
        self._next_item_seq = 1

    def reset_stores(self, items: List[ItemInstance]) -> None:
        self.items = {it.id: it for it in items}
        self.dirty_items.clear()
        self.deleted_items.clear()
        self._rebuild_owner_index()
        mx = 0
        for iid in self.items:
            if iid.startswith("itm-"):
                try:
                    mx = max(mx, int(iid[4:]))
                except ValueError:
                    pass
        self._next_item_seq = mx + 1

    def _rebuild_owner_index(self) -> None:
        idx: Dict[Tuple[str, str], List[str]] = {}
        for it in self.items.values():
            idx.setdefault((it.owner_type, it.owner_id), []).append(it.id)
        self.items_by_owner = idx

    def get_owned_items(self, owner_type: ItemOwnerType, owner_id: str) -> List[ItemInstance]:
        ids = self.items_by_owner.get((owner_type, owner_id), ())
        return [self.items[iid] for iid in ids if iid in self.items]

    def set_item_owner(
        self,
        item: ItemInstance,
        new_owner_type: ItemOwnerType,
        new_owner_id: str,
        x: int,
        y: int,
        tick: int,
        event_text: str,
        actor_id: Optional[str] = None,
        actor_name: str = "",
    ) -> None:
        """Atomically move an item from one owner container to another with full provenance logging."""
        old_key = (item.owner_type, item.owner_id)
        if old_key in self.items_by_owner:
            self.items_by_owner[old_key] = [iid for iid in self.items_by_owner[old_key] if iid != item.id]
        item.owner_type = new_owner_type
        item.owner_id = new_owner_id
        item.location_x = x
        item.location_y = y
        new_key = (new_owner_type, new_owner_id)
        self.items_by_owner.setdefault(new_key, []).append(item.id)
        item.provenance.insert(
            0,
            ItemProvenanceEntry(tick=tick, event=event_text, actor_id=actor_id, actor_name=actor_name),
        )
        if len(item.provenance) > 25:
            del item.provenance[25:]
        self.dirty_items.add(item.id)

    def get_citizen_bonuses(self, citizen: CitizenData) -> Dict[str, float]:
        """Aggregate genuine supported functional and enchantment bonuses from all equipped unbroken items."""
        totals: Dict[str, float] = {}
        for slot, iid in citizen.equipped_items.items():
            if not iid:
                continue
            item = self.items.get(iid)
            if item is None or item.durability <= 0 or item.owner_type != "citizen" or item.owner_id != citizen.id:
                continue
            for k, v in item.functional_bonuses.items():
                totals[k] = totals.get(k, 0.0) + float(v)
            if item.enchantment_id and item.enchantment_bonuses:
                for k, v in item.enchantment_bonuses.items():
                    totals[k] = totals.get(k, 0.0) + float(v)
        return totals

    def auto_equip_best(self, citizen: CitizenData) -> None:
        """Independently equip a citizen's highest-quality usable items into matching slots."""
        owned = self.get_owned_items("citizen", citizen.id)
        best_per_slot: Dict[str, ItemInstance] = {}
        for it in owned:
            if it.durability <= 0:
                continue
            cur = best_per_slot.get(it.equip_slot)
            if cur is None or (it.quality, it.value_copper, it.durability) > (
                cur.quality,
                cur.value_copper,
                cur.durability,
            ):
                best_per_slot[it.equip_slot] = it
        for slot in ("tool", "clothing", "boots", "accessory", "weapon", "shield", "armor"):
            cur_id = citizen.equipped_items.get(slot)
            best = best_per_slot.get(slot)
            if best is not None:
                if cur_id != best.id:
                    citizen.equipped_items[slot] = best.id
            elif cur_id is not None:
                # Unequip missing or broken item
                old_it = self.items.get(cur_id)
                if old_it is None or old_it.durability <= 0 or old_it.owner_id != citizen.id:
                    citizen.equipped_items[slot] = None

    def apply_equipment_wear(
        self,
        citizen: CitizenData,
        slot: EquipSlotType,
        amount: int,
        tick: int,
        ledger: Optional[ResourceLedger] = None,
    ) -> bool:
        """Apply real usage or weather wear to an equipped item. Returns True if the item broke."""
        iid = citizen.equipped_items.get(slot)
        if not iid or amount <= 0:
            return False
        item = self.items.get(iid)
        if item is None or item.owner_id != citizen.id:
            return False
        # v0.7: Enduring Seal enchantment cuts equipment wear by 35% deterministically
        wear_red = float(item.enchantment_bonuses.get("wear_reduction", 0.0)) if item.enchantment_id else 0.0
        if wear_red > 0.0 and amount == 1 and (tick % 3 == 0):
            return False
        actual_wear = max(1, int(round(amount * (1.0 - min(0.5, wear_red)))))
        item.durability = max(0, item.durability - actual_wear)
        self.dirty_items.add(item.id)
        if item.durability <= 0:
            citizen.equipped_items[slot] = None
            item.provenance.insert(
                0,
                ItemProvenanceEntry(
                    tick=tick,
                    event=f"Worn out and broke in use by {citizen.name}.",
                    actor_id=citizen.id,
                    actor_name=citizen.name,
                ),
            )
            # Remove broken item cleanly from active inventory
            key = (item.owner_type, item.owner_id)
            if key in self.items_by_owner:
                self.items_by_owner[key] = [x for x in self.items_by_owner[key] if x != item.id]
            self.items.pop(item.id, None)
            self.deleted_items.add(item.id)
            self.dirty_items.discard(item.id)
            if ledger is not None:
                ledger.items_broken += 1
            citizen.recent_events.insert(
                0, CitizenPersonalEvent(tick=tick, message=f"{item.name} broke from sustained wear.")
            )
            return True
        return False

    def repair_owned_item(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        item: ItemInstance,
        tick: int,
        ledger: Optional[ResourceLedger] = None,
    ) -> bool:
        """Repair a worn item at a workshop using 1 real unit of its repair material."""
        if item.durability >= int(item.max_durability * 0.85):
            return False
        tmpl = self.registry.item_templates.get(item.template_id)
        if tmpl is None:
            return False
        req_bld = "smithy" if tmpl.material_tier >= 3 else "basic_workshop"
        if not self.settlements.has_completed_building(settlement.id, req_bld):
            if not self.settlements.has_completed_building(settlement.id, "basic_workshop"):
                return False
        mat = tmpl.repair_material
        paid = False
        if citizen.inventory.get(mat, 0) >= 1:
            citizen.inventory[mat] -= 1
            paid = True
        elif getattr(settlement.reserves, mat, 0) >= 1:
            if spend_settlement_materials(settlement, {mat: 1}, ledger=ledger, is_maintenance=True):
                paid = True
        if not paid:
            return False
        if ledger is not None:
            ledger.items_repaired += 1
        item.durability = item.max_durability
        item.repairs_count += 1
        item.provenance.insert(
            0,
            ItemProvenanceEntry(
                tick=tick,
                event=f"Repaired at {settlement.name} by {citizen.name} using 1 {mat}.",
                actor_id=citizen.id,
                actor_name=citizen.name,
            ),
        )
        del item.provenance[25:]
        self.dirty_items.add(item.id)
        self.settlements.dirty_settlements.add(settlement.id)
        return True

    def _citizen_skill_rank(self, citizen: CitizenData, skill_id: str) -> str:
        for s in citizen.skills:
            if s.skill_id == skill_id:
                return s.rank
        return "F"

    def can_craft_recipe(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        recipe: RecipeDefinition,
    ) -> bool:
        """Verify infrastructure, skill rank, and strict real material availability (without mutating)."""
        if not self.settlements.has_completed_building(settlement.id, recipe.required_building):
            return False
        rk = self._citizen_skill_rank(citizen, recipe.skill_id)
        if RANK_INDEX.get(rk, 0) < RANK_INDEX.get(recipe.min_skill_rank, 0):
            return False
        # Shield emergency food reserves from being consumed by non-food recipes (like weaving cloth!)
        min_food_shield = max(14, settlement.resident_count * 2)
        for mat, qty in recipe.inputs.items():
            have_personal = int(citizen.inventory.get(mat, 0))
            have_sett = int(getattr(settlement.reserves, mat, 0))
            if mat == "food" and recipe.output_id != "preserved_food":
                have_sett = max(0, have_sett - min_food_shield)
            if have_personal + have_sett < qty:
                return False
        return True

    def pick_best_recipe(
        self,
        citizen: CitizenData,
        settlement: SettlementData,
        rng: FastRNG,
    ) -> Optional[RecipeDefinition]:
        """Select the highest-utility craftable recipe given local shortages, citizen needs, and skills."""
        res = settlement.reserves
        owned_slots = {
            self.items[iid].equip_slot
            for iid in self.items_by_owner.get(("citizen", citizen.id), ())
            if iid in self.items and self.items[iid].durability > 0
        }
        sett_items = self.get_owned_items("settlement", settlement.id)
        candidates: List[Tuple[float, RecipeDefinition]] = []

        for r in self.registry.list_recipes():
            if not self.can_craft_recipe(citizen, settlement, r):
                continue
            score = 0.25 + 0.12 * RANK_INDEX.get(self._citizen_skill_rank(citizen, r.skill_id), 0)
            if r.output_kind == "commodity":
                cur_stock = int(getattr(res, r.output_id, 0))
                if r.output_id == "metal_ingot" and cur_stock < 14:
                    score += 0.72
                elif r.output_id == "planks" and cur_stock < 18:
                    score += 0.58
                elif r.output_id == "woven_cloth" and cur_stock < 14:
                    score += 0.56
                elif r.output_id == "pottery" and cur_stock < 10:
                    score += 0.54
                elif r.output_id == "preserved_food" and cur_stock < max(12, settlement.resident_count):
                    score += 0.62
                elif r.output_id == "herbal_salve" and cur_stock < 8:
                    score += 0.48
                else:
                    continue  # Avoid over-producing stockpiled commodities
            else:
                tmpl = self.registry.item_templates.get(r.output_id)
                if tmpl is None:
                    continue
                # High priority if citizen themselves lacks this equipment slot
                if tmpl.equip_slot not in owned_slots and tmpl.equip_slot in ("tool", "clothing", "boots", "accessory"):
                    score += 0.75 + 0.12 * tmpl.material_tier
                elif len(sett_items) < max(6, settlement.resident_count // 2):
                    # Craft for settlement market / fellow residents
                    same_type = sum(1 for it in sett_items if it.template_id == tmpl.id)
                    if same_type >= 3:
                        continue
                    score += 0.45 + 0.10 * tmpl.material_tier
                else:
                    continue
            score += rng.random() * 0.08
            candidates.append((score, r))

        if not candidates:
            return None
        candidates.sort(key=lambda pair: (-pair[0], pair[1].id))
        return candidates[0][1]

    def execute_craft(
        self,
        world_id: str,
        citizen: CitizenData,
        settlement: SettlementData,
        recipe: RecipeDefinition,
        tick: int,
        rng: FastRNG,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        ledger: Optional[ResourceLedger] = None,
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> Tuple[bool, Optional[ItemInstance], str]:
        """
        Atomically deduct real inputs from personal bag + settlement reserves, record waste,
        and produce either refined commodities or a persistent ItemInstance with full provenance.
        """
        if not self.can_craft_recipe(citizen, settlement, recipe):
            return False, None, "Insufficient materials or missing workshop."

        # 1. Atomically deduct exact required inputs (personal inventory first, remainder from settlement)
        min_food_shield = max(14, settlement.resident_count * 2)
        plan_personal: Dict[str, int] = {}
        plan_sett: Dict[str, int] = {}
        total_in = 0
        for mat, qty in recipe.inputs.items():
            have_p = int(citizen.inventory.get(mat, 0))
            take_p = min(have_p, qty)
            rem = qty - take_p
            have_s = int(getattr(settlement.reserves, mat, 0))
            if mat == "food" and recipe.output_id != "preserved_food":
                have_s = max(0, have_s - min_food_shield)
            if rem > have_s:
                return False, None, f"Insufficient {mat}."
            if take_p > 0:
                plan_personal[mat] = take_p
            if rem > 0:
                plan_sett[mat] = rem
            total_in += qty

        for mat, take_p in plan_personal.items():
            citizen.inventory[mat] = int(citizen.inventory.get(mat, 0)) - take_p
        for mat, take_s in plan_sett.items():
            setattr(settlement.reserves, mat, int(getattr(settlement.reserves, mat, 0)) - take_s)

        if ledger is not None:
            ledger.crafted_inputs_consumed += total_in
            ledger.production_waste += max(0, recipe.waste_units)

        # Award grounded crafting skill XP & experience
        self.progression.award_skill_xp(citizen, recipe.skill_id, 5.5, tick, notifications)
        self.progression.award_experience(
            citizen, 5.0, tick, f"crafted {recipe.name} at {settlement.name}", notifications
        )

        # 2A. Commodity Refining Output
        if recipe.output_kind == "commodity":
            out_id = recipe.output_id
            qty = recipe.output_qty
            res = settlement.reserves
            if out_id == "preserved_food":
                space = max(0, res.food_capacity - (res.food + res.preserved_food))
                to_sett = min(qty, space)
                res.preserved_food += to_sett
                rem = qty - to_sett
                if rem > 0:
                    citizen.inventory[out_id] = int(citizen.inventory.get(out_id, 0)) + rem
            else:
                space = max(0, res.material_capacity - settlement_material_used(settlement))
                to_sett = min(qty, space)
                setattr(res, out_id, int(getattr(res, out_id, 0)) + to_sett)
                rem = qty - to_sett
                if rem > 0:
                    citizen.inventory[out_id] = int(citizen.inventory.get(out_id, 0)) + rem

            settlement.production_counts[out_id] = settlement.production_counts.get(out_id, 0) + qty
            if ledger is not None:
                ledger.crafted_outputs_produced += qty
            if chronicle_stats is not None:
                chronicle_stats["goods_refined"] = chronicle_stats.get("goods_refined", 0) + qty
            self.settlements.dirty_settlements.add(settlement.id)
            return True, None, f"Refined +{qty} {out_id.replace('_', ' ')} at {settlement.name}."

        # 2B. Persistent ItemInstance Output
        tmpl = self.registry.item_templates[recipe.output_id]
        sk_rank = self._citizen_skill_rank(citizen, recipe.skill_id)
        rk_idx = RANK_INDEX.get(sk_rank, 0)
        bonuses = self.get_citizen_bonuses(citizen)
        hammer_q = int(bonuses.get("craft_quality_bonus", 0.0))
        has_smithy = self.settlements.has_completed_building(settlement.id, "smithy")
        has_ws = self.settlements.has_completed_building(settlement.id, "basic_workshop")

        # Deterministic craftsmanship quality [20..100] anchored in real skill, aptitude, material, workshop, tech & magic
        tech_q = 0
        if "kiln_metallurgy" in settlement.discovered_tech_ids and recipe.required_building in ("smeltery", "smithy"):
            tech_q += 6
        if settlement.active_kiln_until_tick >= tick and recipe.required_building in ("basic_workshop", "smeltery", "smithy"):
            tech_q += 5
        if any(b.effect_type == "craft_boost" and b.expires_tick >= tick for b in citizen.active_buffs):
            tech_q += 5
        if getattr(self, "_active_magitech_by_settlement", None):
            m_devs = self._active_magitech_by_settlement.get(settlement.id, ())
            if "arcane_furnace" in m_devs and recipe.required_building in ("smeltery", "smithy"):
                tech_q += 8
            if "mana_lamps" in m_devs:
                tech_q += 3
        raw_q = (
            28
            + rk_idx * 9
            + int(round(citizen.aptitudes.crafting * 18))
            + tmpl.material_tier * 4
            + (5 if has_smithy and recipe.required_building == "smithy" else 2 if has_ws else 0)
            + hammer_q
            + tech_q
            + rng.randint(-5, 5)
        )
        quality = max(15, min(100, raw_q))
        rarity = classify_rarity(
            quality,
            sk_rank,
            tmpl.material_tier,
            has_advanced_workshop=(has_smithy or has_ws),
        )

        # Scale durability, value, and functional bonuses cleanly with justified rarity & quality
        q_scale = 0.85 + (quality / 100.0) * 0.35
        max_dur = max(20, int(round(tmpl.max_durability * _RARITY_DURABILITY_MULT[rarity] * q_scale)))
        val_copper = max(
            10, int(round(tmpl.base_value_copper * _RARITY_VALUE_MULT[rarity] * (0.8 + quality / 120.0)))
        )
        scaled_bonuses = {
            k: round(v * _RARITY_BONUS_MULT[rarity], 3) if k != "carry_capacity_bonus" else round(v + (1 if rarity in ("rare", "epic") else 0))
            for k, v in tmpl.functional_bonuses.items()
        }

        # Decide initial owner: citizen keeps if they need that slot, else lists in settlement market stock
        owned_slots = {
            self.items[iid].equip_slot
            for iid in self.items_by_owner.get(("citizen", citizen.id), ())
            if iid in self.items and self.items[iid].durability > 0
        }
        keep_personal = tmpl.equip_slot not in owned_slots
        owner_type: ItemOwnerType = "citizen" if keep_personal else "settlement"
        owner_id = citizen.id if keep_personal else settlement.id

        iid = f"itm-{self._next_item_seq:05d}"
        self._next_item_seq += 1
        item = ItemInstance(
            id=iid,
            world_id=world_id,
            template_id=tmpl.id,
            name=tmpl.name,
            category=tmpl.category,
            equip_slot=tmpl.equip_slot,
            icon=tmpl.icon,
            materials=list(tmpl.materials),
            creator_id=citizen.id,
            creator_name=citizen.name,
            created_settlement_id=settlement.id,
            created_settlement_name=settlement.name,
            created_tick=tick,
            quality=quality,
            original_quality=quality,
            rarity=rarity,
            durability=max_dur,
            max_durability=max_dur,
            repairs_count=0,
            owner_type=owner_type,
            owner_id=owner_id,
            location_x=settlement.x,
            location_y=settlement.y,
            value_copper=val_copper,
            functional_bonuses=scaled_bonuses,
            reserved_combat_stats=dict(tmpl.reserved_combat_stats),
            is_heirloom=(rarity in ("rare", "epic")),
            provenance=[
                ItemProvenanceEntry(
                    tick=tick,
                    event=f"Crafted ({rarity.title()}, Q{quality}) by {citizen.name} at {settlement.name}.",
                    actor_id=citizen.id,
                    actor_name=citizen.name,
                )
            ],
        )
        self.items[iid] = item
        self.items_by_owner.setdefault((owner_type, owner_id), []).append(iid)
        self.dirty_items.add(iid)

        if keep_personal:
            self.auto_equip_best(citizen)

        settlement.production_counts[tmpl.id] = settlement.production_counts.get(tmpl.id, 0) + 1
        self.settlements.dirty_settlements.add(settlement.id)
        if ledger is not None:
            ledger.crafted_outputs_produced += 1
            ledger.items_crafted += 1
        if chronicle_stats is not None:
            chronicle_stats["items_crafted"] = chronicle_stats.get("items_crafted", 0) + 1

        # Grant Master Crafter / Masterwork Artisan titles & notifications for Rare / Epic feats
        if rarity in ("rare", "epic"):
            title_id = "masterwork_artisan" if rarity == "epic" else "master_crafter"
            self.progression.grant_title(
                citizen,
                title_id,
                tick,
                f"Crafted {rarity.title()} {item.name} (Q{quality}) at {settlement.name}",
                notifications,
            )
            msg = f"{citizen.name} crafted a {rarity.upper()} {item.name} (Quality {quality}) in {settlement.name}!"
            self.settlements.add_history(settlement, tick, "CRAFTING", msg)
            if rarity == "epic":
                global_events.append(("CRAFTING", msg))
                notifications.append(("MASTERWORK_CRAFTED", f"MASTERWORK — {item.name}", msg, citizen.id))
                if chronicle_stats is not None and isinstance(chronicle_stats.get("notable_items_crafted"), list):
                    if len(chronicle_stats["notable_items_crafted"]) < 10:
                        chronicle_stats["notable_items_crafted"].append(msg)

        return True, item, f"Crafted {rarity.title()} {item.name} (Q{quality}) at {settlement.name}."
