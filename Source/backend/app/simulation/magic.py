"""Elemental disciplines, magical awakening, spell discovery, local transmission, and 20 non-combat spells (v0.7)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    DISCIPLINES_REGISTRY_PATH,
    MANA_FATIGUE_CAST_BASE,
    MANA_FATIGUE_HARD_LIMIT,
    SPELLS_REGISTRY_PATH,
)
from app.models.schemas import (
    ActiveSpellBuff,
    BuildingData,
    CitizenData,
    CitizenPersonalEvent,
    CitizenSpellEntry,
    DisciplineDefinition,
    FarmPlotData,
    GuildData,
    HistoricalDiscoveryRecord,
    NotificationCategoryType,
    RENEWABLE_RESOURCE_TYPES,
    SettlementData,
    SpellComplexityTierDef,
    SpellDefinition,
    TileData,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG, derive_int_seed


def _add_citizen_event(citizen: CitizenData, tick: int, message: str) -> None:
    citizen.recent_events.insert(0, CitizenPersonalEvent(tick=tick, message=message))
    if len(citizen.recent_events) > 20:
        del citizen.recent_events[20:]


def _skill_rank_idx(citizen: CitizenData, skill_id: str) -> int:
    for s in citizen.skills:
        if s.skill_id == skill_id:
            return RANK_INDEX.get(s.rank, 0)
    return -1


def get_active_buff_magnitude(citizen: CitizenData, effect_type: str, tick: int) -> float:
    """Return active spell buff magnitude for effect_type (non-stacking max of active buffs)."""
    best = 0.0
    for b in citizen.active_buffs:
        if b.effect_type == effect_type and b.expires_tick >= tick:
            if b.magnitude > best:
                best = b.magnitude
    return best


def prune_expired_buffs(citizen: CitizenData, tick: int) -> None:
    if citizen.active_buffs:
        citizen.active_buffs = [b for b in citizen.active_buffs if b.expires_tick >= tick]
    if citizen.spell_cooldowns:
        expired = [sid for sid, exp in citizen.spell_cooldowns.items() if exp < tick]
        for sid in expired:
            del citizen.spell_cooldowns[sid]


class MagicRegistry:
    """Data-driven loader for the 10 elemental disciplines and 20 non-combat spells."""

    def __init__(
        self,
        disciplines_path: Path = DISCIPLINES_REGISTRY_PATH,
        spells_path: Path = SPELLS_REGISTRY_PATH,
    ) -> None:
        raw_disc = json.loads(Path(disciplines_path).read_text(encoding="utf-8"))
        self.disciplines: Dict[str, DisciplineDefinition] = {
            d["id"]: DisciplineDefinition(**d) for d in raw_disc["disciplines"]
        }
        raw_spells = json.loads(Path(spells_path).read_text(encoding="utf-8"))
        self.complexity_tiers: List[SpellComplexityTierDef] = [
            SpellComplexityTierDef(**t) for t in raw_spells["complexity_tiers"]
        ]
        self.spells: Dict[str, SpellDefinition] = {
            s["id"]: SpellDefinition(**s) for s in raw_spells["spells"]
        }
        self.spells_by_discipline: Dict[str, List[SpellDefinition]] = {}
        for sp in self.spells.values():
            self.spells_by_discipline.setdefault(sp.discipline, []).append(sp)
        for sp_list in self.spells_by_discipline.values():
            sp_list.sort(key=lambda s: (s.complexity_tier, s.id))


class MagicSystem:
    """
    Deterministic magical awakening, local spell discovery & study, and non-combat spellcasting.
    Strictly disabled on Natural Civilization worlds.
    """

    def __init__(self, registry: Optional[MagicRegistry] = None) -> None:
        self.registry = registry or MagicRegistry()

    def evaluate_awakening(
        self,
        world_theme: str,
        world_seed: str,
        tick: int,
        living_citizens: List[CitizenData],
        tiles: List[TileData],
        width: int,
        settlements: Dict[str, SettlementData],
        buildings_by_settlement: Dict[str, List[BuildingData]],
        guilds: Dict[str, GuildData],
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
    ) -> int:
        """
        Evaluate organic magical awakening every 30 ticks for eligible adolescents/adults/elders.
        Balancing target: ~15-35% of living adults awaken naturally over 10-25 simulated years
        (never a forced quota; driven by affinity, aptitude, local mana, academies, and curiosity).
        """
        if world_theme != "high_fantasy_isekai":
            return 0

        # Precompute settlement arcane environment bonuses (Academy, Learning Hall, Arcane Guild, awakened mentors)
        sett_academy: Set[str] = set()
        sett_learning: Set[str] = set()
        for sid, blds in buildings_by_settlement.items():
            for b in blds:
                if b.status != "complete":
                    continue
                if b.building_type == "arcane_academy":
                    sett_academy.add(sid)
                elif b.building_type == "learning_hall":
                    sett_learning.add(sid)
        sett_arcane_guild: Set[str] = {
            g.home_settlement_id
            for g in guilds.values()
            if g.guild_type == "arcane_guild" and g.home_settlement_id
        }
        sett_awakened_count: Dict[str, int] = {}
        for c in living_citizens:
            if c.magical_awakened and c.home_settlement_id:
                sett_awakened_count[c.home_settlement_id] = sett_awakened_count.get(c.home_settlement_id, 0) + 1

        new_awakenings = 0
        for c in living_citizens:
            if c.life_status != "alive" or c.life_stage in ("infancy", "childhood"):
                continue
            affinities = c.progression.elemental_affinities
            if not affinities:
                continue

            tile = tiles[c.y * width + c.x]
            sid = c.home_settlement_id
            has_academy = sid is not None and sid in sett_academy
            has_learning = sid is not None and sid in sett_learning
            has_arcane_guild = sid is not None and sid in sett_arcane_guild
            local_mages = sett_awakened_count.get(sid, 0) if sid else 0

            # Deterministic per-citizen/tick roll (stateless, save/load identical)
            roll = FastRNG.from_stream(world_seed, f"magic_awaken_v07:{tick}:{c.id}").random()

            if not c.magical_awakened:
                # Choose candidate discipline by highest affinity + subtle local environmental resonance
                best_disc = None
                best_score = -1.0
                for disc_id, ddef in self.registry.disciplines.items():
                    aff = float(affinities.get(disc_id, 0.0))
                    env_res = 0.08 if tile.biome in ddef.resonance_biomes else 0.0
                    cond_res = 0.05 if tile.seasonal_condition in ddef.resonance_conditions else 0.0
                    score = aff + env_res + cond_res
                    if score > best_score:
                        best_score = score
                        best_disc = disc_id

                if best_disc is None:
                    continue
                top_aff = float(affinities.get(best_disc, 0.0))
                # Minimum latent resonance gate prevents everyone awakening uniformly
                if top_aff < 0.38 and c.aptitudes.magical < 0.55:
                    continue

                # Calibrated per-30-tick probability:
                # Typical high-aptitude/affinity adult in moderate mana: ~0.0022-0.0045/check
                # Over 120-300 checks (10-25y), yields ~18-32% emergent adult awakening rate with regional clustering
                base_p = 0.00045
                aff_factor = max(0.2, (top_aff - 0.25) * 2.1)
                apt_factor = 0.45 + 1.55 * c.aptitudes.magical + 0.50 * c.aptitudes.learning
                mana_factor = 0.45 + 1.35 * tile.mana_concentration
                curiosity_factor = 0.70 + 0.60 * c.traits.curiosity
                edu_bonus = 1.0
                if has_academy:
                    edu_bonus += 0.95
                elif has_learning:
                    edu_bonus += 0.30
                if has_arcane_guild:
                    edu_bonus += 0.35
                if local_mages >= 2:
                    edu_bonus += min(0.45, local_mages * 0.08)

                prob = min(0.035, base_p * aff_factor * apt_factor * mana_factor * curiosity_factor * edu_bonus)
                if roll < prob:
                    ddef = self.registry.disciplines[best_disc]
                    c.magical_awakened = True
                    c.awakening_tick = tick
                    c.primary_discipline = best_disc
                    reason_parts = [
                        f"{ddef.name} affinity {round(top_aff * 100)}%",
                        f"magical aptitude {round(c.aptitudes.magical * 100)}%",
                        f"ambient mana {round(tile.mana_concentration * 100)}%",
                    ]
                    if has_academy:
                        reason_parts.append("Arcane Academy study")
                    elif has_arcane_guild:
                        reason_parts.append("Arcane Guild mentorship")
                    elif tile.biome in ddef.resonance_biomes:
                        reason_parts.append(f"{tile.biome} elemental resonance")
                    c.awakening_reason = f"Awakened {ddef.name} discipline via " + ", ".join(reason_parts) + "."

                    progression.award_skill_xp(c, "mana_control", 12.0, tick, notifications)
                    progression.award_skill_xp(c, ddef.skill_id, 14.0, tick, notifications)
                    progression.grant_title(
                        c,
                        "arcane_awakened",
                        tick,
                        f"Awakened {ddef.name} magic at ambient mana {round(tile.mana_concentration * 100)}%",
                        notifications,
                    )
                    notifications.append(
                        (
                            "MAGICAL_AWAKENING",
                            f"MAGICAL AWAKENING — {c.name} ({ddef.name})",
                            f"{c.name} awakened to {ddef.name} magic ({c.awakening_reason})",
                            c.id,
                        )
                    )
                    _add_citizen_event(c, tick, c.awakening_reason)
                    dirty_citizens.add(c.id)
                    new_awakenings += 1
                    if sid:
                        sett_awakened_count[sid] = sett_awakened_count.get(sid, 0) + 1
            else:
                # Secondary/tertiary discipline awakening for experienced mages (max 3 disciplines)
                known_discs = [
                    d_id
                    for d_id, ddef in self.registry.disciplines.items()
                    if _skill_rank_idx(c, ddef.skill_id) >= 0
                ]
                if len(known_discs) >= 3:
                    continue
                primary_skill = self.registry.disciplines[c.primary_discipline].skill_id if c.primary_discipline else ""
                if _skill_rank_idx(c, primary_skill) < RANK_INDEX["D"]:
                    continue
                # Pick best unlearned discipline with affinity >= 0.42
                cand_disc = None
                cand_aff = 0.0
                for disc_id, ddef in self.registry.disciplines.items():
                    if disc_id in known_discs:
                        continue
                    aff = float(affinities.get(disc_id, 0.0))
                    if aff >= 0.42 and aff > cand_aff:
                        cand_aff = aff
                        cand_disc = disc_id
                if cand_disc is None:
                    continue
                sec_prob = 0.0022 * (0.6 + c.aptitudes.magical + 0.6 * c.aptitudes.learning)
                if has_academy:
                    sec_prob *= 1.8
                if roll < min(0.02, sec_prob):
                    ddef = self.registry.disciplines[cand_disc]
                    progression.award_skill_xp(c, ddef.skill_id, 12.0, tick, notifications)
                    _add_citizen_event(c, tick, f"Attuned to secondary discipline: {ddef.name} magic.")
                    dirty_citizens.add(c.id)

        return new_awakenings

    def attempt_spell_discovery_or_study(
        self,
        world_id: str,
        world_theme: str,
        world_seed: str,
        tick: int,
        citizen: CitizenData,
        tile: TileData,
        settlement: Optional[SettlementData],
        buildings_in_settlement: List[BuildingData],
        nearby_citizens: List[CitizenData],
        historical_discoveries: List[HistoricalDiscoveryRecord],
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
        dirty_settlements: Set[str],
    ) -> Tuple[Optional[str], bool]:
        """
        Attempt either:
        1) Local spell learning from settlement spell_archive or a co-located mentor, OR
        2) Original spell discovery through experimentation in an awakened discipline.
        Returns (summary_message, learned_or_discovered_new_spell).
        Strictly local — never grants global knowledge!
        """
        if world_theme != "high_fantasy_isekai" or not citizen.magical_awakened:
            return None, False

        known_ids = {sp.spell_id for sp in citizen.known_spells}
        has_academy = any(b.building_type == "arcane_academy" and b.status == "complete" for b in buildings_in_settlement)
        has_learning = any(b.building_type == "learning_hall" and b.status == "complete" for b in buildings_in_settlement)

        # Build list of eligible spells in citizen's awakened disciplines
        eligible_spells: List[SpellDefinition] = []
        for disc_id, ddef in self.registry.disciplines.items():
            rank_i = _skill_rank_idx(citizen, ddef.skill_id)
            if rank_i < 0:
                continue
            for sp in self.registry.spells_by_discipline.get(disc_id, ()):
                if sp.id in known_ids:
                    continue
                if rank_i >= RANK_INDEX.get(sp.min_skill_rank, 0):
                    eligible_spells.append(sp)

        if not eligible_spells:
            # Practice known spells/mana control gently (capped)
            progression.award_skill_xp(citizen, "mana_control", 1.8, tick, notifications)
            return "Practiced mana control and arcane theory.", False

        rng = FastRNG.from_stream(world_seed, f"spell_study_v07:{tick}:{citizen.id}")
        disc_boost = 1.0 + get_active_buff_magnitude(citizen, "discovery_boost", tick) + get_active_buff_magnitude(citizen, "research_boost", tick)
        if any(u.bonus_key == "research_speed_mult" for u in citizen.unique_skills_earned):
            disc_boost += 0.20

        # 1. Try local learning from settlement archive first
        if settlement is not None and settlement.spell_archive:
            archived_eligible = [sp for sp in eligible_spells if sp.id in settlement.spell_archive]
            if archived_eligible:
                sp = archived_eligible[0]
                study_chance = min(
                    0.55,
                    (0.14 + 0.14 * citizen.aptitudes.learning + 0.10 * citizen.aptitudes.magical)
                    * (1.45 if has_academy else (1.20 if has_learning else 1.0))
                    * disc_boost,
                )
                if rng.random() < study_chance:
                    citizen.known_spells.append(
                        CitizenSpellEntry(
                            spell_id=sp.id,
                            name=sp.name,
                            discipline=sp.discipline,
                            complexity_tier=sp.complexity_tier,
                            mastery_xp=0.0,
                            mastery_rank="F",
                            times_cast=0,
                            learned_tick=tick,
                            source=f"archive:{settlement.name}",
                        )
                    )
                    progression.award_skill_xp(citizen, self.registry.disciplines[sp.discipline].skill_id, 5.0, tick, notifications)
                    progression.award_experience(citizen, 8.0, tick, f"Learned {sp.name}", notifications)
                    notifications.append(
                        (
                            "SPELL_LEARNED",
                            f"SPELL LEARNED — {sp.name}",
                            f"{citizen.name} learned {sp.name} (Tier {sp.complexity_tier}) from {settlement.name}'s spell archive.",
                            citizen.id,
                        )
                    )
                    _add_citizen_event(citizen, tick, f"Learned {sp.name} from {settlement.name}'s archive.")
                    dirty_citizens.add(citizen.id)
                    return f"Learned {sp.name} from {settlement.name} spell archive.", True

        # 2. Try local learning from a co-located mentor citizen (within 2 tiles)
        for other in nearby_citizens:
            if other.id == citizen.id or other.life_status != "alive" or not other.known_spells:
                continue
            if abs(other.x - citizen.x) + abs(other.y - citizen.y) > 2:
                continue
            other_spell_ids = {s.spell_id for s in other.known_spells}
            mentor_eligible = [sp for sp in eligible_spells if sp.id in other_spell_ids]
            if mentor_eligible:
                sp = mentor_eligible[0]
                learn_chance = min(0.50, (0.16 + 0.14 * citizen.aptitudes.learning + 0.08 * other.aptitudes.social) * disc_boost)
                if rng.random() < learn_chance:
                    citizen.known_spells.append(
                        CitizenSpellEntry(
                            spell_id=sp.id,
                            name=sp.name,
                            discipline=sp.discipline,
                            complexity_tier=sp.complexity_tier,
                            mastery_xp=0.0,
                            mastery_rank="F",
                            times_cast=0,
                            learned_tick=tick,
                            source=f"mentor:{other.name}",
                        )
                    )
                    if settlement is not None and sp.id not in settlement.spell_archive:
                        settlement.spell_archive.append(sp.id)
                        dirty_settlements.add(settlement.id)
                    progression.award_skill_xp(citizen, self.registry.disciplines[sp.discipline].skill_id, 5.0, tick, notifications)
                    progression.award_skill_xp(other, "teaching", 4.0, tick, notifications)
                    notifications.append(
                        (
                            "SPELL_LEARNED",
                            f"SPELL LEARNED — {sp.name}",
                            f"{citizen.name} learned {sp.name} (Tier {sp.complexity_tier}) under mentor {other.name}.",
                            citizen.id,
                        )
                    )
                    _add_citizen_event(citizen, tick, f"Learned {sp.name} under mentor {other.name}.")
                    dirty_citizens.add(citizen.id)
                    dirty_citizens.add(other.id)
                    return f"Learned {sp.name} from mentor {other.name}.", True

        # 3. Original experimentation & discovery (harder for higher Complexity Tiers)
        sp = eligible_spells[0]
        tier_damp = 1.0 / (1.0 + 0.75 * max(0, sp.complexity_tier - 1))
        aff = float(citizen.progression.elemental_affinities.get(sp.discipline, 0.3))
        discover_chance = min(
            0.35,
            (0.055 + 0.085 * aff + 0.075 * citizen.aptitudes.magical + 0.06 * citizen.aptitudes.learning)
            * (0.70 + 0.55 * tile.mana_concentration)
            * (1.35 if has_academy else 1.0)
            * tier_damp
            * disc_boost,
        )
        if rng.random() < discover_chance:
            citizen.known_spells.append(
                CitizenSpellEntry(
                    spell_id=sp.id,
                    name=sp.name,
                    discipline=sp.discipline,
                    complexity_tier=sp.complexity_tier,
                    mastery_xp=0.0,
                    mastery_rank="F",
                    times_cast=0,
                    learned_tick=tick,
                    source="discovery",
                )
            )
            if settlement is not None and sp.id not in settlement.spell_archive:
                settlement.spell_archive.append(sp.id)
                dirty_settlements.add(settlement.id)

            already_world_discovered = any(
                d.kind == "spell" and d.ref_id == sp.id for d in historical_discoveries
            )
            if not already_world_discovered:
                historical_discoveries.append(
                    HistoricalDiscoveryRecord(
                        id=f"disc_spell_{sp.id}_{tick}",
                        world_id=world_id,
                        kind="spell",
                        ref_id=sp.id,
                        name=sp.name,
                        discoverer_id=citizen.id,
                        discoverer_name=citizen.name,
                        settlement_id=settlement.id if settlement else None,
                        settlement_name=settlement.name if settlement else None,
                        tick=tick,
                        currently_preserved=True,
                        details=f"First documented {sp.discipline.title()} Tier {sp.complexity_tier} spell discovery.",
                    )
                )
                progression.grant_title(
                    citizen,
                    "spell_discoverer",
                    tick,
                    f"First to discover {sp.name} ({sp.discipline.title()} Tier {sp.complexity_tier})",
                    notifications,
                )

            progression.award_skill_xp(citizen, self.registry.disciplines[sp.discipline].skill_id, 8.0, tick, notifications)
            progression.award_skill_xp(citizen, "mana_control", 4.0, tick, notifications)
            progression.award_experience(citizen, 12.0, tick, f"Discovered {sp.name}", notifications)
            notifications.append(
                (
                    "SPELL_DISCOVERED",
                    f"SPELL DISCOVERED — {sp.name}",
                    f"{citizen.name} formulated {sp.name} ({sp.discipline.title()} Tier {sp.complexity_tier}).",
                    citizen.id,
                )
            )
            _add_citizen_event(citizen, tick, f"Discovered spell [{sp.name}] ({sp.discipline.title()} Tier {sp.complexity_tier}).")
            dirty_citizens.add(citizen.id)
            return f"Discovered {sp.name} through arcane experimentation.", True

        # Modest study XP without discovery
        progression.award_skill_xp(citizen, self.registry.disciplines[sp.discipline].skill_id, 2.2, tick, notifications)
        progression.award_skill_xp(citizen, "mana_control", 1.5, tick, notifications)
        return f"Studied {sp.discipline.title()} spellcraft ({sp.name}).", False

    def choose_and_cast_spell(
        self,
        world_theme: str,
        world_seed: str,
        tick: int,
        citizen: CitizenData,
        tile: TileData,
        tile_idx: int,
        settlement: Optional[SettlementData],
        buildings_in_settlement: List[BuildingData],
        farms_in_settlement: List[FarmPlotData],
        nearby_citizens: List[CitizenData],
        mana_system: ManaSystem,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
        dirty_settlements: Set[str],
        dirty_buildings: Set[str],
        dirty_farms: Set[str],
        dirty_tiles: Set[int],
        ledger: Optional[ResourceLedger] = None,
    ) -> Tuple[Optional[str], bool]:
        """
        Select and cast one practical non-combat spell if genuinely useful, off cooldown,
        within mana & fatigue bounds. Enforces strict mana conservation and failure risk.
        Returns (summary_message, cast_succeeded).
        """
        if world_theme != "high_fantasy_isekai" or not citizen.magical_awakened or not citizen.known_spells:
            return None, False
        if citizen.mana_fatigue >= MANA_FATIGUE_HARD_LIMIT:
            return None, False

        prune_expired_buffs(citizen, tick)

        # Score candidate known spells by genuine immediate utility
        best_entry: Optional[CitizenSpellEntry] = None
        best_def: Optional[SpellDefinition] = None
        best_score = 0.0

        for sp_entry in citizen.known_spells:
            sp = self.registry.spells.get(sp_entry.spell_id)
            if sp is None:
                continue
            if sp.effect_type.startswith("combat_"):
                continue
            if citizen.spell_cooldowns.get(sp.id, -1) >= tick:
                continue
            if citizen.mana < sp.mana_cost:
                continue
            if sp.requires_settlement and settlement is None:
                continue
            # Avoid refreshing a buff that is already active
            if sp.duration_ticks > 1 and get_active_buff_magnitude(citizen, sp.effect_type, tick) > 0.0:
                continue

            score = self._score_spell_utility(
                sp, citizen, tile, settlement, buildings_in_settlement, farms_in_settlement, nearby_citizens, tick
            )
            if score > best_score:
                best_score = score
                best_entry = sp_entry
                best_def = sp

        if best_entry is None or best_def is None or best_score <= 0.15:
            return None, False

        return self.execute_spell(
            world_seed=world_seed,
            tick=tick,
            citizen=citizen,
            sp_entry=best_entry,
            sp=best_def,
            tile=tile,
            tile_idx=tile_idx,
            settlement=settlement,
            buildings_in_settlement=buildings_in_settlement,
            farms_in_settlement=farms_in_settlement,
            nearby_citizens=nearby_citizens,
            mana_system=mana_system,
            progression=progression,
            notifications=notifications,
            dirty_citizens=dirty_citizens,
            dirty_settlements=dirty_settlements,
            dirty_buildings=dirty_buildings,
            dirty_farms=dirty_farms,
            dirty_tiles=dirty_tiles,
            ledger=ledger,
        )

    def _score_spell_utility(
        self,
        sp: SpellDefinition,
        citizen: CitizenData,
        tile: TileData,
        settlement: Optional[SettlementData],
        buildings_in_settlement: List[BuildingData],
        farms_in_settlement: List[FarmPlotData],
        nearby_citizens: List[CitizenData],
        tick: int,
    ) -> float:
        et = sp.effect_type
        if et == "bounded_heal":
            if citizen.health < citizen.max_health * 0.78:
                return 0.95
            if any(o.life_status == "alive" and o.health < o.max_health * 0.78 and abs(o.x - citizen.x) + abs(o.y - citizen.y) <= 2 for o in nearby_citizens):
                return 0.88
            return 0.0
        if et == "cold_ward":
            return 0.85 if tile.seasonal_condition in ("freezing", "frost") or tile.temperature < 0.28 else 0.0
        if et == "heat_ward":
            return 0.85 if tile.seasonal_condition in ("arid_heat", "arid") or tile.temperature > 0.78 else 0.0
        if et == "thirst_conservation":
            has_fw = (
                citizen.inventory.get("water", 0) > 0
                or tile.freshwater_amount > 0
                or (settlement is not None and settlement.reserves.water > 0)
            )
            if not has_fw:
                return 0.0
            return 0.70 if citizen.needs.thirst < 0.75 or tile.seasonal_condition in ("arid", "arid_heat") else 0.25
        if et == "farm_irrigation":
            if settlement is None or settlement.active_irrigation_until_tick >= tick:
                return 0.0
            has_fw = tile.freshwater_amount > 0 or settlement.reserves.water >= 2 or any(b.building_type == "well" and b.status == "complete" for b in buildings_in_settlement)
            has_farms = any(f.crop_state in ("planted", "growing") and f.watered_level < 0.75 for f in farms_in_settlement)
            return 0.75 if (has_fw and has_farms) else 0.0
        if et == "crop_growth":
            if settlement is None or tile.seasonal_condition in ("freezing", "arid_heat"):
                return 0.0
            has_growing = any(f.crop_state in ("planted", "growing") and f.watered_level >= 0.25 and f.growth_progress < 0.96 for f in farms_in_settlement)
            return 0.65 if has_growing else 0.0
        if et == "eco_recovery":
            if (
                tile.resource_type in RENEWABLE_RESOURCE_TYPES
                and tile.max_resource_amount is not None
                and tile.resource_amount < tile.max_resource_amount - 2
                and tile.fertility >= 0.28
                and tile.seasonal_condition not in ("freezing", "arid_heat")
            ):
                return 0.60
            return 0.0
        if et == "spoilage_ward":
            if settlement is None or settlement.active_rime_until_tick >= tick:
                return 0.0
            return 0.62 if settlement.reserves.food >= 20 else 0.0
        if et == "charge_crystal":
            if settlement is None or "mana_crystallization" not in settlement.discovered_tech_ids:
                return 0.0
            if settlement.mana_crystal_charge >= settlement.mana_crystal_capacity - 10.0:
                return 0.0
            return 0.68 if citizen.mana >= sp.mana_cost * 1.4 else 0.0
        if et == "craft_boost":
            if settlement is None or settlement.active_kiln_until_tick >= tick:
                return 0.0
            has_ws = any(b.building_type in ("basic_workshop", "smeltery", "smithy") and b.status == "complete" for b in buildings_in_settlement)
            return 0.58 if has_ws else 0.0
        if et == "build_boost":
            if settlement is None:
                return 0.0
            has_work = any(b.status in ("under_construction", "damaged") for b in buildings_in_settlement)
            return 0.60 if has_work else 0.0
        if et == "enchant_ready":
            if settlement is None or "runic_enchanting" not in settlement.discovered_tech_ids:
                return 0.0
            return 0.62
        if et == "mana_siphon":
            avail = tile.mana_reserve if tile.mana_reserve is not None else 0.0
            return 0.65 if (citizen.mana < citizen.max_mana * 0.65 and avail >= 14.0) else 0.0
        if et in ("mining_boost", "travel_stamina_ward", "stamina_recovery_boost", "research_boost", "harmony_aura", "frontier_poise", "discovery_boost"):
            return 0.42 if citizen.mana >= sp.mana_cost * 1.5 else 0.0
        return 0.0

    def execute_spell(
        self,
        world_seed: str,
        tick: int,
        citizen: CitizenData,
        sp_entry: CitizenSpellEntry,
        sp: SpellDefinition,
        tile: TileData,
        tile_idx: int,
        settlement: Optional[SettlementData],
        buildings_in_settlement: List[BuildingData],
        farms_in_settlement: List[FarmPlotData],
        nearby_citizens: List[CitizenData],
        mana_system: ManaSystem,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
        dirty_settlements: Set[str],
        dirty_buildings: Set[str],
        dirty_farms: Set[str],
        dirty_tiles: Set[int],
        ledger: Optional[ResourceLedger] = None,
    ) -> Tuple[str, bool]:
        """Execute a validated spell cast with failure risk, strict mana deduction, and genuine effect."""
        if citizen.mana < sp.mana_cost or citizen.mana_fatigue >= MANA_FATIGUE_HARD_LIMIT:
            return f"Insufficient mana or too fatigued to cast {sp.name}.", False

        disc_skill = self.registry.disciplines[sp.discipline].skill_id
        rank_i = max(0, _skill_rank_idx(citizen, disc_skill))
        ctrl_i = max(0, _skill_rank_idx(citizen, "mana_control"))

        # Deterministic casting failure risk (scales down with mastery, up with complexity tier & fatigue)
        fail_prob = max(
            0.02,
            min(
                0.45,
                0.04 + 0.06 * max(0, sp.complexity_tier - 1) + 0.25 * citizen.mana_fatigue
                - 0.025 * rank_i - 0.015 * ctrl_i,
            ),
        )
        rng = FastRNG.from_stream(world_seed, f"spell_cast_v07:{tick}:{citizen.id}:{sp.id}")

        fatigue_mult = 0.80 if any(u.bonus_key == "fatigue_reduction_mult" for u in citizen.unique_skills_earned) else 1.0
        fatigue_gain = round(MANA_FATIGUE_CAST_BASE * (0.75 + 0.35 * sp.complexity_tier) * fatigue_mult, 4)

        if rng.random() < fail_prob:
            # Miscast: loses 40% mana, gains fatigue, sets short cooldown, ZERO XP (prevents exploit!)
            lost_mana = round(min(citizen.mana, sp.mana_cost * 0.40), 2)
            citizen.mana = round(max(0.0, citizen.mana - lost_mana), 2)
            citizen.mana_fatigue = round(min(1.0, citizen.mana_fatigue + fatigue_gain * 0.8), 4)
            citizen.spell_cooldowns[sp.id] = tick + max(4, sp.cooldown_ticks // 2)
            if ledger is not None:
                ledger.mana_spent_casting = round(ledger.mana_spent_casting + lost_mana, 3)
                ledger.spells_failed += 1
            dirty_citizens.add(citizen.id)
            return f"Spell {sp.name} fizzled under magical strain (-{lost_mana:.1f} MP).", False

        # Deduct exact personal mana cost (strictly non-negative)
        citizen.mana = round(max(0.0, citizen.mana - sp.mana_cost), 2)
        citizen.mana_fatigue = round(min(1.0, citizen.mana_fatigue + fatigue_gain), 4)
        citizen.spell_cooldowns[sp.id] = tick + sp.cooldown_ticks
        citizen.spells_cast_count += 1
        sp_entry.times_cast += 1

        # Update spell mastery XP (dampened steeply with mastery rank)
        m_rank_i = RANK_INDEX.get(sp_entry.mastery_rank, 0)
        m_gain = round(4.5 / (1.0 + 0.35 * m_rank_i), 2)
        sp_entry.mastery_xp = round(sp_entry.mastery_xp + m_gain, 2)
        new_m_rank, _, _ = progression.rank_for_xp(sp_entry.mastery_xp)
        sp_entry.mastery_rank = new_m_rank

        if ledger is not None:
            ledger.mana_spent_casting = round(ledger.mana_spent_casting + sp.mana_cost, 3)
            ledger.spells_cast += 1

        # Apply genuine non-combat effect
        effect_msg = self._apply_spell_effect(
            sp=sp,
            tick=tick,
            citizen=citizen,
            tile=tile,
            tile_idx=tile_idx,
            settlement=settlement,
            buildings_in_settlement=buildings_in_settlement,
            farms_in_settlement=farms_in_settlement,
            nearby_citizens=nearby_citizens,
            mana_system=mana_system,
            dirty_citizens=dirty_citizens,
            dirty_settlements=dirty_settlements,
            dirty_buildings=dirty_buildings,
            dirty_farms=dirty_farms,
            dirty_tiles=dirty_tiles,
            ledger=ledger,
        )

        # Bounded RPG progression XP for successful practical spell
        progression.award_skill_xp(citizen, disc_skill, 3.8 + 1.4 * sp.complexity_tier, tick, notifications)
        progression.award_skill_xp(citizen, "mana_control", 2.4, tick, notifications)
        progression.award_experience(citizen, 4.0 + 1.5 * sp.complexity_tier, tick, f"Cast {sp.name}", notifications)
        dirty_citizens.add(citizen.id)
        return effect_msg, True

    def _apply_spell_effect(
        self,
        sp: SpellDefinition,
        tick: int,
        citizen: CitizenData,
        tile: TileData,
        tile_idx: int,
        settlement: Optional[SettlementData],
        buildings_in_settlement: List[BuildingData],
        farms_in_settlement: List[FarmPlotData],
        nearby_citizens: List[CitizenData],
        mana_system: ManaSystem,
        dirty_citizens: Set[str],
        dirty_settlements: Set[str],
        dirty_buildings: Set[str],
        dirty_farms: Set[str],
        dirty_tiles: Set[int],
        ledger: Optional[ResourceLedger],
    ) -> str:
        et = sp.effect_type
        if sp.duration_ticks > 1:
            citizen.active_buffs = [b for b in citizen.active_buffs if b.effect_type != et]
            citizen.active_buffs.append(
                ActiveSpellBuff(
                    spell_id=sp.id,
                    name=sp.name,
                    effect_type=et,
                    magnitude=sp.effect_magnitude,
                    expires_tick=tick + sp.duration_ticks,
                )
            )

        if et == "bounded_heal":
            heal_mult = 1.25 if any(u.bonus_key == "healing_efficiency_mult" for u in citizen.unique_skills_earned) else 1.0
            heal_amt = round(sp.effect_magnitude * heal_mult, 1)
            target = citizen
            if citizen.health >= citizen.max_health * 0.85:
                injured = [
                    o for o in nearby_citizens
                    if o.life_status == "alive" and o.health < o.max_health * 0.85 and abs(o.x - citizen.x) + abs(o.y - citizen.y) <= 2
                ]
                if injured:
                    injured.sort(key=lambda o: o.health / max(1.0, o.max_health))
                    target = injured[0]
            before = target.health
            target.health = round(min(target.max_health, target.health + heal_amt), 1)
            healed = round(target.health - before, 1)
            citizen.healing_acts_count += 1
            dirty_citizens.add(target.id)
            return f"Cast {sp.name}: restored +{healed:.1f} HP to {target.name}."

        if et == "charge_crystal" and settlement is not None:
            # Strictly conserved transfer: 18 personal MP -> at most +14 crystal charge (4 thermal loss, zero self-recharge)
            space = max(0.0, settlement.mana_crystal_capacity - settlement.mana_crystal_charge)
            added = round(min(space, sp.effect_magnitude), 2)
            settlement.mana_crystal_charge = round(settlement.mana_crystal_charge + added, 2)
            if ledger is not None:
                ledger.mana_charged_crystals = round(ledger.mana_charged_crystals + added, 3)
            dirty_settlements.add(settlement.id)
            return f"Cast {sp.name}: transferred +{added:.1f} charge to {settlement.name} Mana Crystals."

        if et == "spoilage_ward" and settlement is not None:
            settlement.active_rime_until_tick = max(settlement.active_rime_until_tick, tick + sp.duration_ticks)
            dirty_settlements.add(settlement.id)
            return f"Cast {sp.name}: chilled {settlement.name} granaries for {sp.duration_ticks} ticks."

        if et == "craft_boost" and settlement is not None:
            settlement.active_kiln_until_tick = max(settlement.active_kiln_until_tick, tick + sp.duration_ticks)
            dirty_settlements.add(settlement.id)
            return f"Cast {sp.name}: stabilized {settlement.name} workshop hearths."

        if et == "farm_irrigation" and settlement is not None:
            # Uses real settlement water reserve if available
            if settlement.reserves.water > 0:
                settlement.reserves.water -= 1
            settlement.active_irrigation_until_tick = max(settlement.active_irrigation_until_tick, tick + sp.duration_ticks)
            dirty_settlements.add(settlement.id)
            return f"Cast {sp.name}: channeled freshwater to {settlement.name} fields."

        if et == "crop_growth" and settlement is not None:
            for f in farms_in_settlement:
                if f.crop_state in ("planted", "growing") and f.watered_level >= 0.25 and f.growth_progress < 1.0:
                    f.growth_progress = round(min(1.0, f.growth_progress + sp.effect_magnitude), 3)
                    if f.growth_progress >= 1.0:
                        f.crop_state = "ready"
                    dirty_farms.add(f.id)
                    return f"Cast {sp.name}: nourished farm plot in {settlement.name} ({round(f.growth_progress * 100)}%)."

        if et == "eco_recovery":
            if tile.resource_type in RENEWABLE_RESOURCE_TYPES and tile.max_resource_amount is not None:
                add = min(int(sp.effect_magnitude), max(0, tile.max_resource_amount - tile.resource_amount))
                if add > 0:
                    tile.resource_amount += add
                    dirty_tiles.add(tile_idx)
                    return f"Cast {sp.name}: nurtured +{add} {tile.resource_type} regrowth (bounded by capacity)."

        if et == "build_boost" and settlement is not None:
            for b in buildings_in_settlement:
                if b.status == "damaged" and b.condition < 0.95:
                    b.condition = round(min(1.0, b.condition + 0.06), 3)
                    if b.condition >= 0.80:
                        b.status = "complete"
                    dirty_buildings.add(b.id)
                    break
            return f"Cast {sp.name}: reinforced stonework and masonry in {settlement.name}."

        if et == "mana_siphon":
            # Strictly conserved ambient draw (90% efficiency from real tile.mana_reserve)
            missing = max(0.0, citizen.max_mana - citizen.mana)
            drawn = mana_system.draw_tile_mana(tile, min(22.0, missing / max(0.5, sp.effect_magnitude)), tile_idx=tile_idx, ledger=ledger)
            gained = round(min(missing, drawn * sp.effect_magnitude), 2)
            citizen.mana = round(min(citizen.max_mana, citizen.mana + gained), 2)
            if drawn > 0.0:
                dirty_tiles.add(tile_idx)
            return f"Cast {sp.name}: siphoned +{gained:.1f} MP from {drawn:.1f} ambient tile mana."

        return f"Cast {sp.name} ({sp.discipline.title()} Tier {sp.complexity_tier})."
