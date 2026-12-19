"""Functional non-combat enchanting, earned Legendary/Mythic artifacts, cultural significance, and Unique Skills (v0.7)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    ENCHANTMENTS_REGISTRY_PATH,
    MANA_FATIGUE_CAST_BASE,
    MANA_FATIGUE_HARD_LIMIT,
    MAX_ENCHANTMENTS_PER_ITEM,
    UNIQUE_SKILLS_REGISTRY_PATH,
)
from app.models.schemas import (
    BuildingData,
    CitizenData,
    CitizenPersonalEvent,
    EnchantmentDefinition,
    HistoricalDiscoveryRecord,
    ItemInstance,
    ItemProvenanceEntry,
    NotificationCategoryType,
    SettlementData,
    TileData,
    UniqueSkillDefinition,
    UniqueSkillRecord,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX


def _skill_rank_idx(citizen: CitizenData, skill_id: str) -> int:
    for s in citizen.skills:
        if s.skill_id == skill_id:
            return RANK_INDEX.get(s.rank, 0)
    return -1


def get_unique_skill_bonus(citizen: CitizenData, bonus_key: str) -> float:
    """Return bonus magnitude if the citizen has earned a matching Unique Skill."""
    for u in citizen.unique_skills_earned:
        if u.bonus_key == bonus_key:
            return float(u.bonus_value)
    return 0.0


def get_equipped_enchantment_bonus(
    citizen: CitizenData,
    items: Dict[str, ItemInstance],
    bonus_key: str,
) -> float:
    """Sum active functional enchantment bonuses across equipped unbroken items."""
    total = 0.0
    for item_id in citizen.equipped_items.values():
        if not item_id:
            continue
        item = items.get(item_id)
        if item is None or item.durability <= 0 or not item.enchantment_id:
            continue
        val = item.enchantment_bonuses.get(bonus_key)
        if val:
            total += float(val)
    return total


def evaluate_cultural_significance(item: ItemInstance, tick: int) -> None:
    """
    Separately evaluate an item's cultural & historical significance without granting
    supernatural rarity or magical bonuses to mundane heirlooms.
    """
    age_ticks = max(0, tick - item.created_tick)
    if item.generations_held >= 4 or (item.is_heirloom and age_ticks >= 7200):
        item.cultural_significance = "historic_relic"
    elif item.generations_held >= 2 or (item.is_heirloom and age_ticks >= 2400):
        item.cultural_significance = "cherished_heirloom"
    elif item.quality >= 75 or item.enchantment_id is not None or age_ticks >= 1800:
        if item.cultural_significance == "ordinary":
            item.cultural_significance = "notable"


class EnchantmentRegistry:
    """Data-driven loader for the 7 non-combat enchantments and 8 Unique Skills."""

    def __init__(
        self,
        enchantments_path: Path = ENCHANTMENTS_REGISTRY_PATH,
        unique_skills_path: Path = UNIQUE_SKILLS_REGISTRY_PATH,
    ) -> None:
        raw_ench = json.loads(Path(enchantments_path).read_text(encoding="utf-8"))
        self.max_enchantments_per_item: int = int(raw_ench.get("max_enchantments_per_item", MAX_ENCHANTMENTS_PER_ITEM))
        self.enchantments: Dict[str, EnchantmentDefinition] = {
            e["id"]: EnchantmentDefinition(**e) for e in raw_ench["enchantments"]
        }
        raw_uniq = json.loads(Path(unique_skills_path).read_text(encoding="utf-8"))
        self.unique_skills: Dict[str, UniqueSkillDefinition] = {
            u["id"]: UniqueSkillDefinition(**u) for u in raw_uniq["unique_skills"]
        }


class EnchantmentSystem:
    """
    Manages functional item enchanting (max 1 active enchantment/item), earned Legendary & Mythic
    artifact promotion (Divine strictly reserved), cultural significance, and Unique Skill evaluation.
    """

    def __init__(self, registry: Optional[EnchantmentRegistry] = None) -> None:
        self.registry = registry or EnchantmentRegistry()

    def try_enchant_item(
        self,
        world_theme: str,
        tick: int,
        enchanter: CitizenData,
        settlement: Optional[SettlementData],
        buildings_in_settlement: List[BuildingData],
        tile: TileData,
        tile_idx: int,
        items: Dict[str, ItemInstance],
        mana_system: ManaSystem,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
        dirty_settlements: Set[str],
        dirty_items: Set[str],
        dirty_tiles: Set[int],
        ledger: Optional[ResourceLedger] = None,
        target_item: Optional[ItemInstance] = None,
        enchantment_id: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[ItemInstance]]:
        """
        Bind at most ONE functional non-combat enchantment onto an unenchanted item.
        Requires High Fantasy theme, Runic Enchanting tech, Workshop/Academy, Runic Inscription
        knowledge (or Enchanting D+ & Arcane C+), real materials, personal mana, and ambient tile mana.
        """
        if world_theme != "high_fantasy_isekai" or settlement is None:
            return None, None
        if not enchanter.magical_awakened or enchanter.mana_fatigue >= MANA_FATIGUE_HARD_LIMIT:
            return None, None
        if "runic_enchanting" not in settlement.discovered_tech_ids:
            return None, None

        has_facility = any(
            b.building_type in ("basic_workshop", "arcane_academy") and b.status == "complete"
            for b in buildings_in_settlement
        )
        if not has_facility:
            return None, None

        knows_inscription = any(sp.spell_id == "runic_inscription" for sp in enchanter.known_spells)
        ench_rank = _skill_rank_idx(enchanter, "enchanting")
        arc_rank = _skill_rank_idx(enchanter, "magic_arcane")
        if not knows_inscription and not (ench_rank >= RANK_INDEX["D"] and arc_rank >= RANK_INDEX["C"]):
            return None, None

        # Choose candidate unenchanted item owned by enchanter or settlement market
        candidates: List[ItemInstance] = []
        if target_item is not None:
            candidates = [target_item]
        else:
            for item in items.values():
                if item.durability <= 0 or item.enchantment_id is not None:
                    continue
                if (item.owner_type == "citizen" and item.owner_id == enchanter.id) or (
                    item.owner_type == "settlement" and item.owner_id == settlement.id
                ):
                    candidates.append(item)
            # Prefer higher quality gear first
            candidates.sort(key=lambda it: (-it.quality, it.id))

        if not candidates:
            return None, None

        chosen_item: Optional[ItemInstance] = None
        chosen_ench: Optional[EnchantmentDefinition] = None
        for item in candidates:
            if item.enchantment_id is not None:
                # Strict max-1-enchantment enforcement (zero stacking)
                continue
            ench_pool = (
                [self.registry.enchantments[enchantment_id]]
                if (enchantment_id and enchantment_id in self.registry.enchantments)
                else list(self.registry.enchantments.values())
            )
            for edef in ench_pool:
                if item.equip_slot not in edef.allowed_slots:
                    continue
                if max(0, ench_rank) < RANK_INDEX.get(edef.min_enchanting_rank, 0):
                    continue
                personal_mana_need = round(edef.mana_cost * 0.70, 2)
                tile_mana_need = round(edef.mana_cost * 0.30, 2)
                avail_tile_mana = tile.mana_reserve if tile.mana_reserve is not None else 0.0
                if enchanter.mana < personal_mana_need or avail_tile_mana < tile_mana_need:
                    continue
                if not self._can_pay_materials(enchanter, settlement, edef.materials):
                    continue
                chosen_item = item
                chosen_ench = edef
                break
            if chosen_item is not None:
                break

        if chosen_item is None or chosen_ench is None:
            return None, None

        # Strictly consume materials, personal mana, and real tile mana
        self._pay_materials(enchanter, settlement, chosen_ench.materials, ledger)
        personal_mana_cost = round(chosen_ench.mana_cost * 0.70, 2)
        tile_mana_cost = round(chosen_ench.mana_cost * 0.30, 2)
        enchanter.mana = round(max(0.0, enchanter.mana - personal_mana_cost), 2)
        drawn_tile = mana_system.draw_tile_mana(tile, tile_mana_cost, tile_idx=tile_idx, ledger=ledger)
        enchanter.mana_fatigue = round(min(1.0, enchanter.mana_fatigue + MANA_FATIGUE_CAST_BASE * 1.45), 4)

        if ledger is not None:
            ledger.mana_spent_enchanting = round(ledger.mana_spent_enchanting + personal_mana_cost + drawn_tile, 3)
            ledger.enchantments_applied += 1

        # Apply Soulforger's Touch quality elevation if earned
        quality_boost = int(round(get_unique_skill_bonus(enchanter, "enchant_quality_bonus")))
        if quality_boost > 0:
            chosen_item.quality = min(100, chosen_item.quality + min(10, quality_boost // 2 + 4))

        chosen_item.enchantment_id = chosen_ench.id
        chosen_item.enchantment_name = chosen_ench.name
        chosen_item.enchantment_bonuses = dict(chosen_ench.bonuses)
        chosen_item.value_copper += chosen_ench.value_copper_bonus
        chosen_item.provenance.append(
            ItemProvenanceEntry(
                tick=tick,
                event=f"Enchanted with [{chosen_ench.name}] at {settlement.name} (-{chosen_ench.mana_cost:.0f} MP)",
                actor_id=enchanter.id,
                actor_name=enchanter.name,
            )
        )

        # Evaluate earned Legendary / Mythic artifact promotion (NEVER Divine in v0.7!)
        promoted = self._evaluate_artifact_promotion(
            item=chosen_item,
            enchanter=enchanter,
            tick=tick,
            progression=progression,
            notifications=notifications,
        )
        evaluate_cultural_significance(chosen_item, tick)

        progression.award_skill_xp(enchanter, "enchanting", 10.0, tick, notifications)
        progression.award_skill_xp(enchanter, "magic_arcane", 4.5, tick, notifications)
        progression.award_experience(enchanter, 14.0, tick, f"Enchanted {chosen_item.name}", notifications)

        # Master Enchanter title at Enchanting Rank B
        if _skill_rank_idx(enchanter, "enchanting") >= RANK_INDEX["B"]:
            progression.grant_title(
                enchanter, "master_enchanter", tick, "Achieved Rank B in Enchanting", notifications
            )

        enchanter.recent_events.insert(
            0,
            CitizenPersonalEvent(
                tick=tick,
                message=f"Enchanted {chosen_item.name} with {chosen_ench.name} ({chosen_item.rarity.title()}).",
            ),
        )
        if len(enchanter.recent_events) > 20:
            del enchanter.recent_events[20:]

        notifications.append(
            (
                "ENCHANTMENT_COMPLETED",
                f"ENCHANTMENT — {chosen_ench.name} on {chosen_item.name}",
                f"{enchanter.name} bound [{chosen_ench.name}] onto {chosen_item.name} ({chosen_item.rarity.title()})."
                + (" Elevated to Artifact status!" if promoted else ""),
                enchanter.id,
            )
        )

        dirty_citizens.add(enchanter.id)
        dirty_settlements.add(settlement.id)
        dirty_items.add(chosen_item.id)
        if drawn_tile > 0.0:
            dirty_tiles.add(tile_idx)
        return f"Bound {chosen_ench.name} onto {chosen_item.name} ({chosen_item.rarity}).", chosen_item

    @staticmethod
    def _can_pay_materials(citizen: CitizenData, settlement: SettlementData, mats: Dict[str, int]) -> bool:
        for res_key, qty in mats.items():
            have = int(citizen.inventory.get(res_key, 0)) + int(getattr(settlement.reserves, res_key, 0))
            if have < qty:
                return False
        return True

    @staticmethod
    def _pay_materials(
        citizen: CitizenData,
        settlement: SettlementData,
        mats: Dict[str, int],
        ledger: Optional[ResourceLedger],
    ) -> None:
        for res_key, qty in mats.items():
            rem = qty
            c_have = int(citizen.inventory.get(res_key, 0))
            take_c = min(c_have, rem)
            if take_c > 0:
                citizen.inventory[res_key] = c_have - take_c
                rem -= take_c
            if rem > 0:
                s_have = int(getattr(settlement.reserves, res_key, 0))
                take_s = min(s_have, rem)
                setattr(settlement.reserves, res_key, max(0, s_have - take_s))
                rem -= take_s
            if ledger is not None:
                ledger.crafted_inputs_consumed += qty

    @staticmethod
    def _evaluate_artifact_promotion(
        item: ItemInstance,
        enchanter: CitizenData,
        tick: int,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
    ) -> bool:
        """
        Promote genuinely extraordinary enchanted masterworks to Legendary or Mythic.
        Divine remains strictly reserved for v0.8-v0.9.
        """
        if item.enchantment_id is None:
            return False
        ench_rank = _skill_rank_idx(enchanter, "enchanting")
        has_soulforger = any(u.skill_id == "soulforgers_touch" for u in enchanter.unique_skills_earned)
        promoted = False

        # Earned Mythic: pinnacle masterwork + Soulforger's Touch + Rank A Enchanting + historic provenance
        if (
            item.quality >= 94
            and has_soulforger
            and ench_rank >= RANK_INDEX["A"]
            and (item.generations_held >= 2 or (tick - item.created_tick) >= 1800)
        ):
            if item.rarity != "mythic":
                item.rarity = "mythic"
                item.artifact_title = f"Mythic {item.enchantment_name} {item.name}"
                item.provenance.append(
                    ItemProvenanceEntry(
                        tick=tick,
                        event=f"Recognized as a Mythic Artifact ({item.artifact_title}).",
                        actor_id=enchanter.id,
                        actor_name=enchanter.name,
                    )
                )
                progression.grant_title(
                    enchanter,
                    "artifact_forger",
                    tick,
                    f"Forged Mythic Artifact {item.artifact_title}",
                    notifications,
                )
                promoted = True
        # Earned Legendary: Epic/masterwork quality >= 85 + Rank B Enchanting (or Soulforger's Touch + quality >= 82)
        elif (
            (item.quality >= 85 and ench_rank >= RANK_INDEX["B"])
            or (item.quality >= 82 and has_soulforger and ench_rank >= RANK_INDEX["C"])
        ):
            if item.rarity not in ("legendary", "mythic"):
                item.rarity = "legendary"
                item.artifact_title = f"{item.enchantment_name} {item.name} of {enchanter.name.split()[0]}"
                item.provenance.append(
                    ItemProvenanceEntry(
                        tick=tick,
                        event=f"Recognized as a Legendary Artifact ({item.artifact_title}).",
                        actor_id=enchanter.id,
                        actor_name=enchanter.name,
                    )
                )
                progression.grant_title(
                    enchanter,
                    "artifact_forger",
                    tick,
                    f"Forged Legendary Artifact {item.artifact_title}",
                    notifications,
                )
                promoted = True
        # Modest rarity elevation from Common -> Uncommon when enchanted cleanly (never jumping to Legendary)
        elif item.rarity == "common" and item.quality >= 55:
            item.rarity = "uncommon"

        return promoted

    def evaluate_unique_skills(
        self,
        world_id: str,
        world_theme: str,
        tick: int,
        living_citizens: List[CitizenData],
        items: Dict[str, ItemInstance],
        mentorship_counts: Dict[str, int],
        historical_discoveries: List[HistoricalDiscoveryRecord],
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
    ) -> int:
        """
        Check all 8 documented Unique Skill criteria deterministically (every 30 ticks).
        Strictly High Fantasy only; zero species gating; zero arbitrary random assignment.
        """
        if world_theme != "high_fantasy_isekai":
            return 0

        # Precompute citizens who have crafted a Rare/Epic/Legendary/Mythic item
        masterwork_crafters: Set[str] = {
            it.creator_id
            for it in items.values()
            if it.creator_id and it.rarity in ("rare", "epic", "legendary", "mythic")
        }

        discipline_skill_ids = (
            "magic_fire", "magic_water", "magic_earth", "magic_wind", "magic_lightning",
            "magic_ice", "magic_nature", "magic_light", "magic_shadow", "magic_arcane",
        )

        earned_count = 0
        for c in living_citizens:
            if c.life_status != "alive" or c.life_stage in ("infancy", "childhood"):
                continue
            already = {u.skill_id for u in c.unique_skills_earned}

            checks: List[Tuple[str, bool, str]] = [
                (
                    "leyline_sensitivity",
                    (
                        c.magical_awakened
                        and _skill_rank_idx(c, "mana_control") >= RANK_INDEX["B"]
                        and c.visited_sectors_count >= 30
                        and c.aptitudes.magical >= 0.78
                    ),
                    f"Mana Control B+, {c.visited_sectors_count} sectors explored, {round(c.aptitudes.magical*100)}% magical aptitude",
                ),
                (
                    "archivists_insight",
                    (
                        len(c.known_spells) >= 5
                        and _skill_rank_idx(c, "learning") >= RANK_INDEX["B"]
                        and mentorship_counts.get(c.id, 0) >= 8
                    ),
                    f"{len(c.known_spells)} known spells, Learning B+, {mentorship_counts.get(c.id, 0)} mentorship sessions",
                ),
                (
                    "soulforgers_touch",
                    (
                        _skill_rank_idx(c, "enchanting") >= RANK_INDEX["B"]
                        and c.id in masterwork_crafters
                        and c.aptitudes.crafting >= 0.75
                    ),
                    f"Enchanting B+, masterwork crafter, {round(c.aptitudes.crafting*100)}% crafting aptitude",
                ),
                (
                    "lifebinders_grace",
                    (
                        _skill_rank_idx(c, "magic_light") >= RANK_INDEX["C"]
                        and _skill_rank_idx(c, "herbalism") >= RANK_INDEX["C"]
                        and c.healing_acts_count >= 10
                    ),
                    f"Light Magic C+, Herbalism C+, {c.healing_acts_count} restorative acts",
                ),
                (
                    "earthshapers_harmony",
                    (
                        _skill_rank_idx(c, "magic_earth") >= RANK_INDEX["C"]
                        and _skill_rank_idx(c, "masonry") >= RANK_INDEX["C"]
                        and _skill_rank_idx(c, "construction") >= RANK_INDEX["C"]
                    ),
                    "Earth Magic C+, Masonry C+, and Construction C+",
                ),
                (
                    "verdant_sovereign",
                    (
                        _skill_rank_idx(c, "magic_nature") >= RANK_INDEX["C"]
                        and _skill_rank_idx(c, "farming") >= RANK_INDEX["B"]
                        and c.harvests_count >= 15
                    ),
                    f"Nature Magic C+, Farming B+, {c.harvests_count} harvests",
                ),
                (
                    "aether_weaver",
                    (
                        sum(1 for sid in discipline_skill_ids if _skill_rank_idx(c, sid) >= RANK_INDEX["C"]) >= 3
                        and c.attributes.INT >= 18
                    ),
                    f"3+ elemental disciplines at Rank C+ with INT {c.attributes.INT}",
                ),
                (
                    "arcane_architect",
                    (
                        _skill_rank_idx(c, "magitech_engineering") >= RANK_INDEX["C"]
                        and c.tech_breakthroughs_count >= 2
                    ),
                    f"Magitech Engineering C+ and {c.tech_breakthroughs_count} technological breakthroughs",
                ),
            ]

            for uid, passed, reason in checks:
                if not passed or uid in already:
                    continue
                udef = self.registry.unique_skills.get(uid)
                if udef is None:
                    continue
                c.unique_skills_earned.append(
                    UniqueSkillRecord(
                        skill_id=udef.id,
                        name=udef.name,
                        category=udef.category,
                        bonus_key=udef.bonus_key,
                        bonus_value=udef.bonus_value,
                        earned_tick=tick,
                        reason=reason,
                    )
                )
                if udef.name not in c.progression.unique_skills:
                    c.progression.unique_skills.append(udef.name)

                progression.grant_title(
                    c, "unique_soul", tick, f"Earned Unique Skill [{udef.name}]", notifications
                )
                if not any(d.kind == "unique_skill" and d.ref_id == udef.id for d in historical_discoveries):
                    historical_discoveries.append(
                        HistoricalDiscoveryRecord(
                            id=f"disc_uniq_{udef.id}_{tick}",
                            world_id=world_id,
                            kind="unique_skill",
                            ref_id=udef.id,
                            name=udef.name,
                            discoverer_id=c.id,
                            discoverer_name=c.name,
                            settlement_id=c.home_settlement_id,
                            tick=tick,
                            currently_preserved=True,
                            details=reason,
                        )
                    )
                notifications.append(
                    (
                        "UNIQUE_SKILL_ACQUIRED",
                        f"UNIQUE SKILL — {udef.name}",
                        f"{c.name} awakened Unique Skill [{udef.name}] ({reason}).",
                        c.id,
                    )
                )
                c.recent_events.insert(
                    0,
                    CitizenPersonalEvent(tick=tick, message=f"Awakened Unique Skill [{udef.name}]: {reason}."),
                )
                if len(c.recent_events) > 20:
                    del c.recent_events[20:]
                dirty_citizens.add(c.id)
                earned_count += 1

        return earned_count
