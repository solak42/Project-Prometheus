"""Deterministic RPG combat, hunting, injury recovery & Divine artifact ascension for v0.8: Legends."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import (
    COMBAT_RETREAT_HP_RATIO,
    COMBAT_RETREAT_STAMINA_RATIO,
    DAYS_PER_YEAR,
    DIVINE_MIN_DAMAGE_SHARE,
    DIVINE_MIN_DECISIVE_SPELLS,
    DIVINE_MIN_MITIGATION_SHARE,
)
from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    CombatRecordData,
    ItemInstance,
    ItemProvenanceEntry,
    MonsterEntityData,
    NotificationCategoryType,
    WildlifeEntityData,
    WorldThemeType,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.crafting import CraftingSystem
from app.simulation.ecology_fauna import FaunaEcologySystem
from app.simulation.magic import MagicRegistry, MagicSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG

ELEMENT_COUNTER: Dict[str, str] = {
    "fire": "ice",
    "ice": "wind",
    "wind": "earth",
    "earth": "lightning",
    "lightning": "water",
    "water": "fire",
    "light": "shadow",
    "shadow": "light",
    "nature": "earth",
    "arcane": "arcane",
}

COMBAT_SPELL_EFFECT_PREFIX = "combat_"


@dataclass(slots=True)
class CitizenCombatProfile:
    attack: float
    defense: float
    spell_power: float
    evasion: float
    weapon_item: Optional[ItemInstance] = None
    armor_item: Optional[ItemInstance] = None
    shield_item: Optional[ItemInstance] = None
    focus_item: Optional[ItemInstance] = None
    weapon_skill_id: str = "swordsmanship"
    is_ranged: bool = False
    combat_rating: float = 0.0


@dataclass(slots=True)
class ItemContribution:
    damage_dealt: float = 0.0
    damage_mitigated: float = 0.0
    decisive_spells: int = 0


@dataclass(slots=True)
class CombatEncounterResult:
    record: CombatRecordData
    victory: bool
    retreated: bool
    casualties: List[CitizenData] = field(default_factory=list)
    loot_gained: Dict[str, int] = field(default_factory=dict)
    ascended_items: List[ItemInstance] = field(default_factory=list)


class CombatSystem:
    """Deterministic attribute-, skill-, equipment-, and spell-driven combat engine."""

    def __init__(
        self,
        progression: ProgressionSystem,
        magic_registry: Optional[MagicRegistry] = None,
    ) -> None:
        self.progression = progression
        self.magic_registry = magic_registry

    @staticmethod
    def _skill_rank_idx(citizen: CitizenData, skill_id: str) -> int:
        for s in citizen.skills:
            if s.skill_id == skill_id:
                return RANK_INDEX.get(s.rank, 0)
        return 0

    def compute_citizen_combat_profile(
        self,
        citizen: CitizenData,
        crafting: Optional[CraftingSystem],
        world_theme: WorldThemeType = "high_fantasy_isekai",
    ) -> CitizenCombatProfile:
        """Compute deterministic combat attack, defense, spell power, evasion, and overall rating."""
        weapon_item: Optional[ItemInstance] = None
        armor_item: Optional[ItemInstance] = None
        shield_item: Optional[ItemInstance] = None
        focus_item: Optional[ItemInstance] = None

        w_atk = 0.0
        a_def = 0.0
        s_def = 0.0
        sp_bonus = 0.0
        ev_bonus = 0.0
        is_ranged = False
        weapon_skill = "swordsmanship"

        if crafting is not None:
            for slot in ("weapon", "armor", "shield", "boots", "clothing", "accessory"):
                iid = citizen.equipped_items.get(slot)
                if not iid:
                    continue
                it = crafting.items.get(iid)
                if it is None or it.durability <= 0:
                    continue
                q_mult = 0.85 + (it.quality / 100.0) * 0.35
                rcs = it.reserved_combat_stats or {}
                eb = it.enchantment_bonuses or {}

                if slot == "weapon":
                    weapon_item = it
                    w_atk += float(rcs.get("attack_rating", 0.0)) * q_mult + float(eb.get("attack_rating_bonus", 0.0))
                    sp_bonus += float(rcs.get("spell_power", 0.0)) * q_mult + float(eb.get("spell_power_bonus", 0.0))
                    if float(rcs.get("range_bonus", 0.0)) > 0.0:
                        is_ranged = True
                        weapon_skill = "archery"
                    elif "spear" in it.template_id:
                        weapon_skill = "spearmanship"
                    else:
                        weapon_skill = "swordsmanship"
                    if float(rcs.get("is_focus", 0.0)) > 0.0:
                        focus_item = it
                elif slot == "armor":
                    armor_item = it
                    a_def += float(rcs.get("defense_rating", 0.0)) * q_mult + float(eb.get("defense_rating_bonus", 0.0))
                    ev_bonus += float(rcs.get("evasion_bonus", 0.0)) + float(eb.get("evasion_bonus", 0.0))
                elif slot == "shield":
                    shield_item = it
                    s_def += float(rcs.get("defense_rating", 0.0)) * q_mult + float(eb.get("defense_rating_bonus", 0.0))
                    ev_bonus += float(rcs.get("evasion_bonus", 0.0)) + float(eb.get("evasion_bonus", 0.0))
                else:
                    ev_bonus += float(rcs.get("evasion_bonus", 0.0)) + float(eb.get("evasion_bonus", 0.0))
                    sp_bonus += float(eb.get("spell_power_bonus", 0.0))
                    if slot == "accessory" and focus_item is None and (
                        float(eb.get("spell_power_bonus", 0.0)) > 0.0 or float(eb.get("max_mana_bonus", 0.0)) > 0.0
                    ):
                        focus_item = it

        w_rank = self._skill_rank_idx(citizen, weapon_skill)
        sh_rank = self._skill_rank_idx(citizen, "shieldcraft")
        ev_rank = self._skill_rank_idx(citizen, "evasion")
        lore_rank = self._skill_rank_idx(citizen, "monster_lore")
        mc_rank = self._skill_rank_idx(citizen, "mana_control")

        injury_mult = max(0.55, 1.0 - citizen.injury_severity * 0.45)
        stamina_mult = 0.78 + 0.22 * (citizen.stamina / max(1.0, citizen.max_stamina))

        base_atk = (
            (citizen.attributes.DEX * 1.15 if is_ranged else citizen.attributes.STR * 1.15)
            + citizen.level * 1.35
            + w_rank * 2.8
            + lore_rank * 1.1
            + w_atk
        ) * injury_mult * stamina_mult

        base_def = (
            citizen.attributes.VIT * 0.95
            + citizen.level * 0.95
            + sh_rank * 2.4
            + a_def
            + s_def
        ) * injury_mult

        base_sp = 0.0
        if world_theme == "high_fantasy_isekai" and citizen.magical_awakened:
            base_sp = (
                citizen.attributes.INT * 1.15
                + citizen.attributes.WIS * 0.55
                + citizen.level * 1.4
                + mc_rank * 3.0
                + sp_bonus
            ) * injury_mult

        evasion = min(
            0.48,
            max(
                0.04,
                0.05
                + citizen.attributes.AGI * 0.008
                + citizen.attributes.LUK * 0.003
                + ev_rank * 0.025
                + ev_bonus
                - citizen.injury_severity * 0.12,
            ),
        )
        rating = round(base_atk + base_def * 0.85 + base_sp * 0.75 + evasion * 45.0, 1)
        return CitizenCombatProfile(
            attack=round(base_atk, 2),
            defense=round(base_def, 2),
            spell_power=round(base_sp, 2),
            evasion=round(evasion, 4),
            weapon_item=weapon_item,
            armor_item=armor_item,
            shield_item=shield_item,
            focus_item=focus_item,
            weapon_skill_id=weapon_skill,
            is_ranged=is_ranged,
            combat_rating=rating,
        )

    def _pick_combat_spell(
        self,
        citizen: CitizenData,
        world_theme: WorldThemeType,
        target_element: str,
        ally_needs_heal: bool,
    ) -> Optional[dict]:
        """Select a known, affordable combat or healing spell in High Fantasy worlds."""
        if world_theme != "high_fantasy_isekai" or not citizen.magical_awakened or self.magic_registry is None:
            return None
        if citizen.mana_fatigue >= 0.82:
            return None
        best_spell: Optional[dict] = None
        best_score = 0.0
        for known in citizen.known_spells:
            sdef = self.magic_registry.spells.get(known.spell_id)
            if sdef is None:
                continue
            if citizen.mana < sdef.mana_cost:
                continue
            if ally_needs_heal and sdef.effect_type == "bounded_heal":
                return sdef.model_dump()
            if sdef.effect_type.startswith(COMBAT_SPELL_EFFECT_PREFIX):
                score = sdef.effect_magnitude + RANK_INDEX.get(known.mastery_rank, 0) * 3.5
                if ELEMENT_COUNTER.get(sdef.discipline) == target_element:
                    score *= 1.35
                if score > best_score:
                    best_score = score
                    best_spell = sdef.model_dump()
        return best_spell

    def resolve_wildlife_hunt(
        self,
        citizen: CitizenData,
        wildlife: WildlifeEntityData,
        tick: int,
        world_id: str,
        world_theme: WorldThemeType,
        rng: FastRNG,
        fauna: FaunaEcologySystem,
        crafting: Optional[CraftingSystem],
        ledger: ResourceLedger,
        deleted_wildlife: Set[str],
        wildlife_by_id: Dict[str, WildlifeEntityData],
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
    ) -> CombatEncounterResult:
        """Resolve a quick, realistic wilderness hunt yielding conserved meat + raw_hide."""
        profile = self.compute_citizen_combat_profile(citizen, crafting, world_theme)
        sp = fauna.wildlife_registry.get(wildlife.species_id)
        prey_atk = float(sp.get("attack", 5.0)) if sp else 5.0
        prey_def = float(sp.get("defense", 4.0)) if sp else 4.0
        prey_hp = max(12.0, float(sp.get("health", 30.0)) if sp else 30.0)

        dealt_total = 0.0
        taken_total = 0.0
        rounds = 0
        retreated = False
        victory = False

        for r in range(1, 5):
            rounds = r
            if citizen.health / max(1.0, citizen.max_health) < COMBAT_RETREAT_HP_RATIO or citizen.stamina < 8.0:
                retreated = True
                break
            hit = max(4.0, (profile.attack * (0.90 + rng.random() * 0.25)) - prey_def * 0.45)
            if profile.is_ranged:
                hit *= 1.18
            dealt_total += hit
            prey_hp -= hit
            citizen.stamina = round(max(0.0, citizen.stamina - 4.5), 2)
            if prey_hp <= 0.0:
                victory = True
                break
            # Shy/timid prey attempt to flee instead of counterattacking heavily
            if wildlife.diet in ("predator", "omnivore") or rng.random() < 0.35:
                if rng.random() >= profile.evasion:
                    incoming = max(1.0, prey_atk * (0.85 + rng.random() * 0.30) - profile.defense * 0.45)
                    taken_total += incoming
                    citizen.health = round(max(1.0, citizen.health - incoming), 2)

        loot: Dict[str, int] = {}
        if victory:
            loot = fauna.harvest_wildlife(wildlife, citizen.inventory, ledger, deleted_wildlife, wildlife_by_id)
            citizen.combat_victories += 1
            self.progression.award_skill_xp(citizen, "hunting", 6.5, tick, notifications)
            self.progression.award_skill_xp(citizen, profile.weapon_skill_id, 4.0, tick, notifications)
            self.progression.award_experience(citizen, 8.0, tick, f"hunted {wildlife.name}", notifications)
            if crafting is not None and profile.weapon_item is not None and (tick % 3 == 0):
                crafting.apply_equipment_wear(citizen, "weapon", 1, tick, ledger)
        elif retreated:
            citizen.combat_retreats += 1
            self.progression.award_skill_xp(citizen, "evasion", 3.5, tick, notifications)

        ledger.combat_encounters += 1
        dirty_citizens.add(citizen.id)
        loot_str = ", ".join(f"+{v} {k}" for k, v in sorted(loot.items())) if loot else "none"
        outcome = "victory" if victory else ("retreat" if retreated else "draw")
        record = CombatRecordData(
            id=f"cmb-{tick}-{rng.randint(10000, 99999)}",
            world_id=world_id,
            tick=tick,
            x=citizen.x,
            y=citizen.y,
            location_label=f"Wilderness ({citizen.x},{citizen.y})",
            encounter_kind="hunt",
            attacker_ids=[citizen.id],
            attacker_names=[citizen.name],
            defender_id=wildlife.id,
            defender_name=wildlife.name,
            defender_rank=wildlife.threat_rank,
            rounds=rounds,
            outcome=outcome,
            damage_dealt=round(dealt_total, 1),
            damage_taken=round(taken_total, 1),
            loot_summary=loot_str,
            summary=f"{citizen.name} hunted {wildlife.name}: {outcome} ({loot_str}).",
        )
        return CombatEncounterResult(
            record=record,
            victory=victory,
            retreated=retreated,
            loot_gained=loot,
        )

    def resolve_monster_encounter(
        self,
        fighters: List[CitizenData],
        monster: MonsterEntityData,
        tick: int,
        world_id: str,
        world_theme: WorldThemeType,
        location_label: str,
        encounter_kind: str,
        rng: FastRNG,
        fauna: FaunaEcologySystem,
        crafting: Optional[CraftingSystem],
        ledger: ResourceLedger,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        loot_target_inventory: Optional[Dict[str, int]] = None,
        is_floor5_sovereign: bool = False,
        is_floor3_plus_guardian: bool = False,
        attack_multipliers: Optional[Dict[str, float]] = None,
    ) -> CombatEncounterResult:
        """
        Resolve a deterministic multi-round tactical encounter between 1-5 citizens and a monster/guardian.
        Tracks exact per-item combat contribution for strict Divine artifact ascension!
        """
        alive_fighters = [c for c in fighters if c.life_status == "alive"]
        if not alive_fighters or monster.status != "alive":
            rec = CombatRecordData(
                id=f"cmb-{tick}-{rng.randint(10000, 99999)}",
                world_id=world_id,
                tick=tick,
                x=monster.x,
                y=monster.y,
                location_label=location_label,
                encounter_kind=encounter_kind,  # type: ignore[arg-type]
                defender_id=monster.id,
                defender_name=monster.name,
                defender_rank=monster.threat_rank,
                rounds=0,
                outcome="draw",
                summary="Encounter skipped (no active combatants).",
            )
            return CombatEncounterResult(record=rec, victory=False, retreated=False)

        profiles: Dict[str, CitizenCombatProfile] = {
            c.id: self.compute_citizen_combat_profile(c, crafting, world_theme)
            for c in alive_fighters
        }
        for cid, mult in (attack_multipliers or {}).items():
            if cid in profiles:
                profiles[cid].attack = round(profiles[cid].attack * mult, 2)
        item_contribs: Dict[str, ItemContribution] = {}
        item_owner_map: Dict[str, CitizenData] = {}
        notable_spells: List[str] = []
        notable_items: List[str] = []

        for c in alive_fighters:
            pr = profiles[c.id]
            for it in (pr.weapon_item, pr.armor_item, pr.shield_item, pr.focus_item):
                if it is not None:
                    item_contribs.setdefault(it.id, ItemContribution())
                    item_owner_map[it.id] = c

        total_damage_dealt = 0.0
        total_damage_taken = 0.0
        total_raw_incoming = 0.0
        casualties: List[CitizenData] = []
        retreated = False
        victory = False
        rounds = 0
        party_ward = 0.0

        max_rounds = 10 if monster.is_unique_guardian else 7
        for r in range(1, max_rounds + 1):
            rounds = r
            active_now = [c for c in alive_fighters if c.life_status == "alive"]
            if not active_now:
                break

            # Survival-first tactical retreat evaluation
            low_hp_cnt = sum(
                1 for c in active_now
                if (c.health / max(1.0, c.max_health) < COMBAT_RETREAT_HP_RATIO)
                or (c.stamina / max(1.0, c.max_stamina) < COMBAT_RETREAT_STAMINA_RATIO)
            )
            if low_hp_cnt >= max(1, (len(active_now) + 1) // 2):
                retreated = True
                break

            # Citizens act in deterministic ID order
            for c in active_now:
                if monster.health <= 0.0:
                    break
                pr = profiles[c.id]
                wounded_ally = min(active_now, key=lambda x: x.health / max(1.0, x.max_health))
                needs_heal = (wounded_ally.health / max(1.0, wounded_ally.max_health)) < 0.62
                spell = self._pick_combat_spell(c, world_theme, monster.elemental_affinity, needs_heal)

                if spell is not None:
                    m_cost = float(spell["mana_cost"])
                    c.mana = round(max(0.0, c.mana - m_cost), 2)
                    c.mana_fatigue = round(min(1.0, c.mana_fatigue + 0.055), 4)
                    c.spells_cast_count += 1
                    ledger.mana_spent_casting = round(ledger.mana_spent_casting + m_cost, 3)
                    ledger.spells_cast += 1
                    sp_name = spell["name"]
                    if sp_name not in notable_spells and len(notable_spells) < 6:
                        notable_spells.append(sp_name)

                    if spell["effect_type"] == "bounded_heal":
                        heal_amt = min(float(spell["effect_magnitude"]) + pr.spell_power * 0.25, wounded_ally.max_health - wounded_ally.health)
                        if heal_amt > 0.0:
                            wounded_ally.health = round(wounded_ally.health + heal_amt, 2)
                            c.healing_acts_count += 1
                        if pr.focus_item is not None:
                            item_contribs[pr.focus_item.id].decisive_spells += 1
                    elif spell["effect_type"] == "combat_ward":
                        party_ward += float(spell["effect_magnitude"]) + pr.spell_power * 0.22
                        if pr.focus_item is not None:
                            item_contribs[pr.focus_item.id].decisive_spells += 1
                    else:
                        elem_mult = 1.30 if ELEMENT_COUNTER.get(spell["discipline"]) == monster.elemental_affinity else 1.0
                        dmg = max(
                            5.0,
                            (float(spell["effect_magnitude"]) + pr.spell_power * 0.65)
                            * elem_mult
                            * (0.88 + rng.random() * 0.24)
                            - monster.defense * 0.25,
                        )
                        monster.health = round(max(0.0, monster.health - dmg), 1)
                        total_damage_dealt += dmg
                        if pr.focus_item is not None:
                            item_contribs[pr.focus_item.id].damage_dealt += dmg
                            item_contribs[pr.focus_item.id].decisive_spells += 1
                        elif pr.weapon_item is not None:
                            item_contribs[pr.weapon_item.id].damage_dealt += dmg * 0.65
                else:
                    # Physical melee or ranged strike
                    crit_mult = 1.35 if rng.random() < (0.06 + c.attributes.LUK * 0.004) else 1.0
                    raw_atk = pr.attack * crit_mult * (0.88 + rng.random() * 0.24)
                    dmg = max(2.5, raw_atk - monster.defense * 0.48)
                    monster.health = round(max(0.0, monster.health - dmg), 1)
                    total_damage_dealt += dmg
                    c.stamina = round(max(0.0, c.stamina - 5.5), 2)
                    if pr.weapon_item is not None:
                        item_contribs[pr.weapon_item.id].damage_dealt += dmg
                        if pr.weapon_item.name not in notable_items and pr.weapon_item.rarity in ("epic", "legendary", "mythic", "divine"):
                            notable_items.append(pr.weapon_item.name)

            if monster.health <= 0.0:
                victory = True
                break

            # Monster counterattack targeting vanguard (highest defense/shield first)
            vanguard = max(active_now, key=lambda x: profiles[x.id].defense)
            v_pr = profiles[vanguard.id]
            use_magic_atk = monster.mana >= 12.0 and monster.magic_power > monster.attack and rng.random() < 0.50
            if use_magic_atk:
                monster.mana = round(max(0.0, monster.mana - 12.0), 1)
                raw_in = monster.magic_power * (0.86 + rng.random() * 0.28)
            else:
                raw_in = monster.attack * (0.86 + rng.random() * 0.28)

            total_raw_incoming += raw_in
            if rng.random() < v_pr.evasion:
                # Cleanly evaded
                self.progression.award_skill_xp(vanguard, "evasion", 3.5, tick, notifications)
            else:
                mitigated = min(raw_in * 0.72, v_pr.defense * 0.55 + party_ward * 0.45)
                if party_ward > 0.0:
                    party_ward = max(0.0, party_ward - raw_in * 0.35)
                net_dmg = max(2.0, raw_in - mitigated)
                vanguard.health = round(max(0.0, vanguard.health - net_dmg), 2)
                total_damage_taken += net_dmg

                # Credit actively equipped armor/shield for actual damage mitigated
                if v_pr.armor_item is not None and v_pr.shield_item is not None:
                    item_contribs[v_pr.armor_item.id].damage_mitigated += mitigated * 0.55
                    item_contribs[v_pr.shield_item.id].damage_mitigated += mitigated * 0.45
                elif v_pr.armor_item is not None:
                    item_contribs[v_pr.armor_item.id].damage_mitigated += mitigated
                elif v_pr.shield_item is not None:
                    item_contribs[v_pr.shield_item.id].damage_mitigated += mitigated

                # Apply bounded injury on heavy blow (>22% max HP)
                if net_dmg >= vanguard.max_health * 0.22 and vanguard.health > 0.0:
                    vanguard.injury_severity = round(min(0.75, vanguard.injury_severity + 0.18), 3)
                    vanguard.injury_ticks = max(vanguard.injury_ticks, 18)

                if vanguard.health <= 0.0:
                    vanguard.life_status = "deceased"
                    vanguard.current_action = "deceased"
                    vanguard.cause_of_death = "combat"
                    vanguard.death_tick = tick
                    vanguard.decision_reason = f"Fell in combat against {monster.name} at {location_label}."
                    vanguard.milestones.insert(
                        0,
                        CitizenPersonalEvent(
                            tick=tick,
                            message=f"Fell heroically fighting {monster.name} ({monster.threat_rank}) at {location_label} (age {vanguard.age_days // DAYS_PER_YEAR}y, Lv.{vanguard.level}).",
                        ),
                    )
                    vanguard.recent_events.insert(
                        0,
                        CitizenPersonalEvent(
                            tick=tick,
                            message=f"Slain in combat by {monster.name} at {location_label}.",
                        ),
                    )
                    monster.kills_count += 1
                    casualties.append(vanguard)
                    ledger.citizens_fallen_combat += 1
                    global_events.append(
                        (
                            "COMBAT",
                            f"{vanguard.name} (Lv.{vanguard.level}, Rank {vanguard.adventurer_rank or 'Civilian'}) fell fighting {monster.name} at {location_label}.",
                        )
                    )

        # Apply equipment durability wear cleanly for participating fighters
        if crafting is not None:
            for c in alive_fighters:
                pr = profiles[c.id]
                if pr.weapon_item is not None:
                    crafting.apply_equipment_wear(c, "weapon", 2 if monster.is_unique_guardian else 1, tick, ledger)
                if pr.armor_item is not None and total_damage_taken > 0:
                    crafting.apply_equipment_wear(c, "armor", 1, tick, ledger)
                if pr.shield_item is not None and total_damage_taken > 0:
                    crafting.apply_equipment_wear(c, "shield", 1, tick, ledger)

        loot_gained: Dict[str, int] = {}
        ascended_items: List[ItemInstance] = []
        survivors = [c for c in alive_fighters if c.life_status == "alive"]

        if victory:
            monster.status = "defeated"
            monster.health = 0.0
            monster.defeated_tick = tick
            monster.defeated_by_names = [c.name for c in alive_fighters]
            ledger.monsters_slain += 1

            target_inv = loot_target_inventory if loot_target_inventory is not None else (survivors[0].inventory if survivors else {})
            if target_inv is not None:
                loot_gained = fauna.harvest_monster(monster, target_inv, ledger)

            sp = fauna.monster_registry.get(monster.species_id)
            xp_pool = int(sp.get("xp_reward", 90)) if sp else 260
            xp_each = max(12, xp_pool // max(1, len(survivors)))

            for c in survivors:
                pr = profiles[c.id]
                c.combat_victories += 1
                c.monsters_defeated += 1
                c.adventurer_reputation = round(c.adventurer_reputation + (4.0 if monster.is_unique_guardian else 1.2), 2)
                self.progression.award_skill_xp(c, pr.weapon_skill_id, 8.0 if monster.is_unique_guardian else 4.5, tick, notifications)
                self.progression.award_skill_xp(c, "monster_lore", 6.5 if monster.is_unique_guardian else 3.5, tick, notifications)
                if pr.shield_item is not None:
                    self.progression.award_skill_xp(c, "shieldcraft", 5.0, tick, notifications)
                if len(survivors) >= 2:
                    self.progression.award_skill_xp(c, "tactical_command", 4.0, tick, notifications)
                self.progression.award_experience(c, float(xp_each), tick, f"defeated {monster.name}", notifications)
                if c.monsters_defeated >= 3:
                    self.progression.grant_title(c, "monster_slayer", tick, f"Defeated {c.monsters_defeated} wild monsters.", notifications)
                if monster.species_id == "ancient_ley_guardian":
                    self.progression.grant_title(c, "guardian_vanquisher", tick, f"Helped vanquish {monster.name}.", notifications)
                if is_floor5_sovereign:
                    self.progression.grant_title(c, "sovereign_slayer", tick, f"Conquered {monster.name} at The Sovereign's Gate.", notifications)

            # Evaluate Legendary/Mythic/Divine artifact ascension strictly using recorded combat contributions!
            if crafting is not None and world_theme == "high_fantasy_isekai":
                is_divine_eligible_foe = is_floor5_sovereign or (monster.species_id == "ancient_ley_guardian")
                for iid, contrib in item_contribs.items():
                    it = crafting.items.get(iid)
                    bearer = item_owner_map.get(iid)
                    if it is None or bearer is None:
                        continue
                    dmg_share = contrib.damage_dealt / max(1.0, total_damage_dealt)
                    mit_share = contrib.damage_mitigated / max(1.0, total_raw_incoming)
                    meaningful = (
                        dmg_share >= DIVINE_MIN_DAMAGE_SHARE
                        or mit_share >= DIVINE_MIN_MITIGATION_SHARE
                        or contrib.decisive_spells >= DIVINE_MIN_DECISIVE_SPELLS
                    )
                    if not meaningful:
                        continue

                    contrib_note = (
                        f"dealt {dmg_share * 100:.1f}% dmg"
                        if dmg_share >= DIVINE_MIN_DAMAGE_SHARE
                        else (
                            f"mitigated {mit_share * 100:.1f}% incoming dmg"
                            if mit_share >= DIVINE_MIN_MITIGATION_SHARE
                            else f"channeled {contrib.decisive_spells} decisive combat spells"
                        )
                    )
                    if is_divine_eligible_foe and it.rarity == "mythic" and it.enchantment_id and it.quality >= 85:
                        it.rarity = "divine"
                        it.cultural_significance = "historic_relic"
                        it.is_heirloom = True
                        if not it.artifact_title:
                            it.artifact_title = f"Sovereign's {it.name}"
                        it.value_copper = int(round(it.value_copper * 2.2))
                        it.provenance.append(
                            ItemProvenanceEntry(
                                tick=tick,
                                event=(
                                    f"Ascended to DIVINE rarity after {bearer.name} wielded it against "
                                    f"{monster.name} ({contrib_note}; crafted by {it.creator_name})."
                                ),
                                actor_id=bearer.id,
                                actor_name=bearer.name,
                            )
                        )
                        crafting.dirty_items.add(it.id)
                        ascended_items.append(it)
                        self.progression.grant_title(
                            bearer, "divine_bearer", tick, f"Wielded {it.artifact_title or it.name} to Divine ascension.", notifications
                        )
                        notifications.append(
                            (
                                "ARTIFACT_ASCENDED",
                                f"DIVINE ARTIFACT: {it.artifact_title or it.name}",
                                f"{it.name} (crafted by {it.creator_name}, wielded by {bearer.name}) ascended to DIVINE rarity after defeating {monster.name} ({contrib_note}).",
                                bearer.id,
                            )
                        )
                        global_events.append(
                            (
                                "ARTIFACT",
                                f"DIVINE ASCENSION: {it.artifact_title or it.name} ascended to Divine rarity during the defeat of {monster.name} ({contrib_note}).",
                            )
                        )
                    elif (is_floor3_plus_guardian or is_divine_eligible_foe) and it.rarity in ("epic", "legendary") and it.enchantment_id and it.quality >= 78:
                        next_rar = "legendary" if it.rarity == "epic" else "mythic"
                        it.rarity = next_rar  # type: ignore[assignment]
                        it.cultural_significance = "historic_relic"
                        it.is_heirloom = True
                        it.value_copper = int(round(it.value_copper * 1.45))
                        it.provenance.append(
                            ItemProvenanceEntry(
                                tick=tick,
                                event=f"Elevated to {next_rar.upper()} rarity after defeating {monster.name} ({contrib_note}).",
                                actor_id=bearer.id,
                                actor_name=bearer.name,
                            )
                        )
                        crafting.dirty_items.add(it.id)
                        ascended_items.append(it)
                        notifications.append(
                            (
                                "ARTIFACT_ASCENDED",
                                f"{next_rar.upper()} ARTIFACT: {it.name}",
                                f"{it.name} wielded by {bearer.name} rose to {next_rar.title()} rarity against {monster.name} ({contrib_note}).",
                                bearer.id,
                            )
                        )

        elif retreated:
            for c in survivors:
                c.combat_retreats += 1
                self.progression.award_skill_xp(c, "evasion", 4.5, tick, notifications)

        for c in alive_fighters:
            dirty_citizens.add(c.id)

        ledger.combat_encounters += 1
        outcome = "victory" if victory else ("retreat" if retreated else ("defeat" if not survivors else "draw"))
        loot_str = ", ".join(f"+{v} {k}" for k, v in sorted(loot_gained.items())) if loot_gained else "none"
        names_str = ", ".join(c.name for c in alive_fighters[:3]) + (f" +{len(alive_fighters) - 3}" if len(alive_fighters) > 3 else "")
        record = CombatRecordData(
            id=f"cmb-{tick}-{rng.randint(10000, 99999)}",
            world_id=world_id,
            tick=tick,
            x=monster.x,
            y=monster.y,
            location_label=location_label,
            encounter_kind=encounter_kind,  # type: ignore[arg-type]
            attacker_ids=[c.id for c in alive_fighters],
            attacker_names=[c.name for c in alive_fighters],
            defender_id=monster.id,
            defender_name=monster.name,
            defender_rank=monster.threat_rank,
            rounds=rounds,
            outcome=outcome,  # type: ignore[arg-type]
            damage_dealt=round(total_damage_dealt, 1),
            damage_taken=round(total_damage_taken, 1),
            casualties=[c.name for c in casualties],
            notable_spells=notable_spells,
            notable_items=notable_items,
            loot_summary=loot_str,
            summary=f"{names_str} vs {monster.name} ({monster.threat_rank}): {outcome} in {rounds}r (dmg {total_damage_dealt:.0f}/{total_damage_taken:.0f}).",
        )
        return CombatEncounterResult(
            record=record,
            victory=victory,
            retreated=retreated,
            casualties=casualties,
            loot_gained=loot_gained,
            ascended_items=ascended_items,
        )

    @staticmethod
    def step_injury_recovery(citizen: CitizenData, resting: bool = False) -> None:
        """Gradual bounded injury healing during rest/recovery."""
        if citizen.injury_ticks <= 0 and citizen.injury_severity <= 0.0:
            return
        step = 2 if resting else 1
        citizen.injury_ticks = max(0, citizen.injury_ticks - step)
        heal_rate = 0.055 if resting else 0.025
        citizen.injury_severity = round(max(0.0, citizen.injury_severity - heal_rate), 3)
        if citizen.injury_ticks == 0 and citizen.injury_severity < 0.04:
            citizen.injury_severity = 0.0
