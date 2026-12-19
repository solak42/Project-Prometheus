"""Hall of Legends Historical Archive & Cross-Generational Bloodline Lineage Indexer (v0.9)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import (
    BloodlineLineageMember,
    BloodlineLineageSummary,
    CitizenData,
    DungeonData,
    HallCategoryType,
    HallOfLegendsEntryData,
    ItemInstance,
    PolityData,
    SettlementData,
)
from app.simulation.bloodlines import FamilyState
from app.simulation.otherworld import OtherworldRegistry
from app.simulation.progression import RANK_INDEX

_RARITY_SCORE = {
    "common": 0.0,
    "uncommon": 10.0,
    "rare": 35.0,
    "epic": 70.0,
    "legendary": 140.0,
    "mythic": 240.0,
    "divine": 400.0,
}


class HallOfLegendsSystem:
    """
    Indexes genuinely earned historical achievements across 8 archive categories.
    Never invents achievements; stamps every record with organic vs. observer_influenced purity;
    and preserves full artifact ownership & historical provenance.
    """

    def __init__(self, otherworld_registry: OtherworldRegistry) -> None:
        self.otherworld_registry = otherworld_registry

    def build_archive(
        self,
        world_id: str,
        current_tick: int,
        living_citizens: List[CitizenData],
        deceased_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        families: Dict[str, FamilyState],
        settlements: Dict[str, SettlementData],
        polities: Dict[str, PolityData],
        items: Dict[str, ItemInstance],
        dungeon: Optional[DungeonData],
        max_per_category: int = 25,
    ) -> List[HallOfLegendsEntryData]:
        all_citizens = living_citizens + deceased_citizens
        entries: List[HallOfLegendsEntryData] = []

        # 1. Notable Citizens (genuinely distinguished level, titles, unique skills, or quests)
        notable_candidates: List[tuple[float, CitizenData]] = []
        for c in all_citizens:
            title_cnt = len(c.progression.titles)
            uniq_cnt = len(c.unique_skills_earned)
            if c.level >= 3 or title_cnt >= 2 or uniq_cnt >= 1 or c.quests_completed >= 1:
                score = (
                    c.level * 12.0
                    + title_cnt * 15.0
                    + uniq_cnt * 45.0
                    + c.quests_completed * 18.0
                    + c.monsters_defeated * 8.0
                    + c.tech_breakthroughs_count * 25.0
                )
                notable_candidates.append((score, c))
        notable_candidates.sort(key=lambda x: (-x[0], x[1].id))
        for score, c in notable_candidates[:max_per_category]:
            purity = "observer_influenced" if c.observer_influenced else "organic"
            achieved = c.titles_earned[-1].earned_tick if c.titles_earned else (c.death_tick or current_tick)
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-notable-{c.id}",
                    world_id=world_id,
                    category="notable_citizens",
                    entity_type="citizen",
                    entity_id=c.id,
                    name=c.name,
                    subtitle=f"{c.species_id.title()} • Lv.{c.level} {c.class_designation}",
                    score=round(score, 2),
                    achieved_tick=achieved,
                    origin_purity=purity,
                    life_status=c.life_status,
                    summary=(
                        f"Gen {c.progression.generation} {c.occupation} with {len(c.progression.titles)} title(s), "
                        f"{len(c.unique_skills_earned)} unique skill(s), and {c.quests_completed} quest(s)."
                    ),
                    details={
                        "species_id": c.species_id,
                        "level": c.level,
                        "origin_kind": c.origin_kind,
                        "family_id": c.family_id,
                        "titles": list(c.progression.titles)[:6],
                        "unique_skills": list(c.progression.unique_skills)[:4],
                    },
                )
            )

        # 2. Rulers & Founders (genuine recorded polity leaders, settlement founders, and settlement leaders)
        ruler_map: Dict[str, Dict[str, Any]] = {}
        for p in polities.values():
            if p.leader_id and p.leader_id in citizen_by_id:
                rec = ruler_map.setdefault(
                    p.leader_id,
                    {"score": 0.0, "roles": [], "tick": p.founded_tick},
                )
                rec["score"] += 90.0 + len(p.member_settlement_ids) * 20.0
                rec["roles"].append(f"Ruler of {p.name}")
                rec["tick"] = min(rec["tick"], p.founded_tick)
        for s in settlements.values():
            if s.leader_id and s.leader_id in citizen_by_id:
                rec = ruler_map.setdefault(
                    s.leader_id,
                    {"score": 0.0, "roles": [], "tick": s.founded_tick},
                )
                rec["score"] += 45.0 + s.resident_count * 1.5
                rec["roles"].append(f"Leader of {s.name} ({s.tier})")
            for lh in s.leadership_history:
                if lh.leader_id and lh.leader_id in citizen_by_id:
                    rec = ruler_map.setdefault(
                        lh.leader_id,
                        {"score": 0.0, "roles": [], "tick": lh.tick},
                    )
                    rec["score"] += 25.0
                    label = f"Former Leader of {s.name}"
                    if label not in rec["roles"] and f"Leader of {s.name} ({s.tier})" not in rec["roles"]:
                        rec["roles"].append(label)
            for fid in s.founder_ids[:2]:
                if fid in citizen_by_id:
                    rec = ruler_map.setdefault(
                        fid,
                        {"score": 0.0, "roles": [], "tick": s.founded_tick},
                    )
                    rec["score"] += 30.0
                    label = f"Founder of {s.name}"
                    if label not in rec["roles"]:
                        rec["roles"].append(label)

        ruler_sorted = sorted(
            ruler_map.items(),
            key=lambda kv: (-kv[1]["score"], kv[0]),
        )
        for cid, info in ruler_sorted[:max_per_category]:
            c = citizen_by_id[cid]
            purity = "observer_influenced" if c.observer_influenced else "organic"
            roles_txt = "; ".join(info["roles"][:3])
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-ruler-{c.id}",
                    world_id=world_id,
                    category="rulers_and_founders",
                    entity_type="citizen",
                    entity_id=c.id,
                    name=c.name,
                    subtitle=f"{c.species_id.title()} • {info['roles'][0]}",
                    score=round(float(info["score"]), 2),
                    achieved_tick=int(info["tick"]),
                    origin_purity=purity,
                    life_status=c.life_status,
                    summary=f"Lv.{c.level} {c.class_designation}. Civic distinction: {roles_txt}.",
                    details={
                        "roles": info["roles"][:5],
                        "family_id": c.family_id,
                        "origin_kind": c.origin_kind,
                    },
                )
            )

        # 3. Great Bloodlines (multi-generational or established lineages)
        members_by_fam: Dict[str, List[CitizenData]] = {}
        for c in all_citizens:
            if c.family_id:
                members_by_fam.setdefault(c.family_id, []).append(c)
        bloodline_candidates: List[tuple[float, FamilyState, List[CitizenData]]] = []
        for fid, fam in families.items():
            mems = members_by_fam.get(fid, [])
            if not mems:
                continue
            max_gen = max(m.progression.generation for m in mems)
            if max_gen >= 2 or len(mems) >= 3:
                living_cnt = sum(1 for m in mems if m.life_status == "alive")
                titles_tot = sum(len(m.progression.titles) for m in mems)
                score = (
                    max_gen * 40.0
                    + len(mems) * 8.0
                    + living_cnt * 5.0
                    + titles_tot * 4.0
                    + min(100.0, fam.treasury_copper / 100.0)
                )
                bloodline_candidates.append((score, fam, mems))
        bloodline_candidates.sort(key=lambda x: (-x[0], x[1].id))
        for score, fam, mems in bloodline_candidates[:max_per_category]:
            max_gen = max(m.progression.generation for m in mems)
            living_cnt = sum(1 for m in mems if m.life_status == "alive")
            deceased_cnt = len(mems) - living_cnt
            any_inf = any(m.observer_influenced for m in mems)
            ow_cnt = sum(1 for m in mems if m.origin_kind != "native")
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-bloodline-{fam.id}",
                    world_id=world_id,
                    category="great_bloodlines",
                    entity_type="family",
                    entity_id=fam.id,
                    name=f"House {fam.surname}",
                    subtitle=f"{fam.species_id.title()} Lineage • {max_gen} Generation(s)",
                    score=round(score, 2),
                    achieved_tick=fam.founded_tick,
                    origin_purity="observer_influenced" if any_inf else "organic",
                    life_status="active" if living_cnt > 0 else "extinct",
                    summary=(
                        f"{living_cnt} living, {deceased_cnt} departed members across {max_gen} generation(s); "
                        f"household treasury {fam.treasury_copper} copper"
                        + (f"; {ow_cnt} Otherworlder kin." if ow_cnt else ".")
                    ),
                    details={
                        "family_id": fam.id,
                        "surname": fam.surname,
                        "max_generation": max_gen,
                        "living_count": living_cnt,
                        "deceased_count": deceased_cnt,
                        "otherworlder_count": ow_cnt,
                        "treasury_copper": fam.treasury_copper,
                    },
                )
            )

        # 4. Renowned Adventurers (earned rank, quests, victories, or dungeon delves)
        adv_candidates: List[tuple[float, CitizenData]] = []
        for c in all_citizens:
            rank_i = RANK_INDEX.get(c.adventurer_rank or "F", 0) if c.adventurer_rank else -1
            if (
                c.quests_completed >= 1
                or c.monsters_defeated >= 1
                or c.dungeons_explored >= 1
                or rank_i >= 1
            ):
                score = (
                    max(0, rank_i + 1) * 28.0
                    + c.quests_completed * 25.0
                    + c.monsters_defeated * 14.0
                    + c.dungeons_explored * 30.0
                    + c.adventurer_reputation * 0.5
                    + c.level * 5.0
                )
                adv_candidates.append((score, c))
        adv_candidates.sort(key=lambda x: (-x[0], x[1].id))
        for score, c in adv_candidates[:max_per_category]:
            purity = "observer_influenced" if c.observer_influenced else "organic"
            rk = c.adventurer_rank or "Unranked"
            status_tag = "Retired" if c.adventurer_retired else c.life_status.title()
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-adv-{c.id}",
                    world_id=world_id,
                    category="renowned_adventurers",
                    entity_type="citizen",
                    entity_id=c.id,
                    name=c.name,
                    subtitle=f"Rank {rk} Adventurer • Lv.{c.level} {c.class_designation}",
                    score=round(score, 2),
                    achieved_tick=c.death_tick or current_tick,
                    origin_purity=purity,
                    life_status=c.life_status,
                    summary=(
                        f"{status_tag} ({c.species_id.title()}): {c.quests_completed} quest(s) completed, "
                        f"{c.monsters_defeated} monster(s) defeated, {c.dungeons_explored} Labyrinth delve(s)."
                    ),
                    details={
                        "adventurer_rank": c.adventurer_rank,
                        "reputation": round(c.adventurer_reputation, 1),
                        "quests_completed": c.quests_completed,
                        "monsters_defeated": c.monsters_defeated,
                        "dungeons_explored": c.dungeons_explored,
                        "retired": c.adventurer_retired,
                        "family_id": c.family_id,
                    },
                )
            )

        # 5. Archmages & Scholars (awakened mages with spells/casts or tech pioneers)
        mage_candidates: List[tuple[float, CitizenData]] = []
        for c in all_citizens:
            if (
                c.magical_awakened
                or len(c.known_spells) >= 1
                or c.spells_cast_count >= 1
                or c.tech_breakthroughs_count >= 1
            ):
                score = (
                    (20.0 if c.magical_awakened else 0.0)
                    + len(c.known_spells) * 22.0
                    + min(120.0, c.spells_cast_count * 1.5)
                    + c.tech_breakthroughs_count * 45.0
                    + c.healing_acts_count * 4.0
                    + c.level * 4.0
                )
                mage_candidates.append((score, c))
        mage_candidates.sort(key=lambda x: (-x[0], x[1].id))
        for score, c in mage_candidates[:max_per_category]:
            purity = "observer_influenced" if c.observer_influenced else "organic"
            disc = (c.primary_discipline or "Scholar").title()
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-mage-{c.id}",
                    world_id=world_id,
                    category="archmages_and_scholars",
                    entity_type="citizen",
                    entity_id=c.id,
                    name=c.name,
                    subtitle=f"{disc} • Lv.{c.level} {c.class_designation}",
                    score=round(score, 2),
                    achieved_tick=c.awakening_tick or (c.death_tick or current_tick),
                    origin_purity=purity,
                    life_status=c.life_status,
                    summary=(
                        f"{len(c.known_spells)} spell(s) mastered, {c.spells_cast_count} casting(s), "
                        f"{c.tech_breakthroughs_count} technological breakthrough(s)."
                    ),
                    details={
                        "primary_discipline": c.primary_discipline,
                        "known_spells_count": len(c.known_spells),
                        "spells_cast_count": c.spells_cast_count,
                        "tech_breakthroughs_count": c.tech_breakthroughs_count,
                        "family_id": c.family_id,
                    },
                )
            )

        # 6. Historic Artifacts (preserves full ownership & historical provenance!)
        art_candidates: List[tuple[float, ItemInstance]] = []
        for it in items.values():
            r_score = _RARITY_SCORE.get(it.rarity, 0.0)
            sig_bonus = (
                40.0
                if it.cultural_significance == "historic_relic"
                else (20.0 if it.cultural_significance == "cherished_heirloom" else 0.0)
            )
            if (
                it.rarity in ("rare", "epic", "legendary", "mythic", "divine")
                or it.cultural_significance in ("cherished_heirloom", "historic_relic")
                or it.enchantment_id is not None
            ):
                score = (
                    r_score
                    + sig_bonus
                    + (18.0 if it.enchantment_id else 0.0)
                    + len(it.provenance) * 3.0
                )
                art_candidates.append((score, it))
        art_candidates.sort(key=lambda x: (-x[0], x[1].id))
        for score, it in art_candidates[:max_per_category]:
            owner_name = "Unclaimed"
            owner_inf = False
            if it.owner_type == "citizen" and it.owner_id and it.owner_id in citizen_by_id:
                oc = citizen_by_id[it.owner_id]
                owner_name = f"{oc.name} ({oc.life_status})"
                owner_inf = oc.observer_influenced
            elif it.owner_type == "settlement" and it.owner_id and it.owner_id in settlements:
                owner_name = settlements[it.owner_id].name
            elif it.owner_type == "family" and it.owner_id and it.owner_id in families:
                owner_name = f"House {families[it.owner_id].surname}"
            crafter_inf = (
                citizen_by_id[it.creator_id].observer_influenced
                if (it.creator_id and it.creator_id in citizen_by_id)
                else False
            )
            purity = "observer_influenced" if (owner_inf or crafter_inf) else "organic"
            prov_tail = [f"T{p.tick}: {p.event}" for p in it.provenance[-6:]]
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-art-{it.id}",
                    world_id=world_id,
                    category="historic_artifacts",
                    entity_type="item",
                    entity_id=it.id,
                    name=it.name,
                    subtitle=f"{it.rarity.title()} {it.category.title()} • {it.cultural_significance.replace('_', ' ').title()}",
                    score=round(score, 2),
                    achieved_tick=it.created_tick,
                    origin_purity=purity,
                    life_status="preserved",
                    summary=(
                        f"Crafted by {it.creator_name or 'Unknown'} at tick {it.created_tick}; "
                        f"current holder: {owner_name}."
                        + (f" Enchantment: {it.enchantment_name}." if it.enchantment_name else "")
                    ),
                    details={
                        "rarity": it.rarity,
                        "category": it.category,
                        "owner_type": it.owner_type,
                        "owner_id": it.owner_id,
                        "owner_name": owner_name,
                        "creator_id": it.creator_id,
                        "creator_name": it.creator_name,
                        "enchantment_name": it.enchantment_name,
                        "provenance": prov_tail,
                    },
                )
            )

        # 7. Labyrinth Conquerors (strictly earned discoveries, floor clears, and permanent Guardian defeats)
        if dungeon is not None and dungeon.discovered:
            disc_c = citizen_by_id.get(dungeon.discovered_by_id or "")
            disc_purity = (
                "observer_influenced" if (disc_c and disc_c.observer_influenced) else "organic"
            )
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-lab-discovery-{dungeon.id}",
                    world_id=world_id,
                    category="labyrinth_conquerors",
                    entity_type="citizen" if disc_c else "dungeon",
                    entity_id=disc_c.id if disc_c else dungeon.id,
                    name=dungeon.discovered_by_name or dungeon.name,
                    subtitle=f"Discoverer of {dungeon.name}",
                    score=120.0 + dungeon.deepest_floor_reached * 25.0,
                    achieved_tick=dungeon.discovered_tick or 0,
                    origin_purity=disc_purity,
                    life_status=disc_c.life_status if disc_c else "discovered",
                    summary=(
                        f"Uncovered the entrance to {dungeon.name} at ({dungeon.x},{dungeon.y}); "
                        f"deepest floor reached: {dungeon.deepest_floor_reached}, total expeditions: {dungeon.total_expeditions}."
                    ),
                    details={
                        "dungeon_id": dungeon.id,
                        "deepest_floor_reached": dungeon.deepest_floor_reached,
                        "deepest_floor_cleared": dungeon.deepest_floor_cleared,
                    },
                )
            )
            for fl in dungeon.floors:
                if fl.guardian_defeated:
                    victors_names = ", ".join(fl.guardian_victors[:5]) or "Unknown Party"
                    any_v_inf = any(
                        c.observer_influenced
                        for c in all_citizens
                        if c.name in fl.guardian_victors
                    )
                    entries.append(
                        HallOfLegendsEntryData(
                            id=f"hol-lab-f{fl.floor_number}-{dungeon.id}",
                            world_id=world_id,
                            category="labyrinth_conquerors",
                            entity_type="dungeon_floor",
                            entity_id=f"{dungeon.id}:f{fl.floor_number}",
                            name=f"Floor {fl.floor_number} Conqueror — {fl.guardian_name}",
                            subtitle=f"{fl.name} (Rank {fl.guardian_rank} Guardian Permanently Defeated)",
                            score=200.0 + fl.floor_number * 90.0,
                            achieved_tick=fl.guardian_defeated_tick or current_tick,
                            origin_purity="observer_influenced" if any_v_inf else "organic",
                            life_status="conquered",
                            summary=f"Guardian {fl.guardian_name} felled permanently by {victors_names}.",
                            details={
                                "floor_number": fl.floor_number,
                                "floor_name": fl.name,
                                "guardian_name": fl.guardian_name,
                                "victors": list(fl.guardian_victors),
                            },
                        )
                    )

        # 8. Fallen Heroes & Otherworlders
        fho_candidates: List[tuple[float, CitizenData, str]] = []
        for c in all_citizens:
            is_ow = c.origin_kind != "native"
            is_fallen_hero = (
                c.life_status == "deceased"
                and (
                    c.level >= 3
                    or c.quests_completed >= 1
                    or c.monsters_defeated >= 1
                    or len(c.progression.titles) >= 2
                    or len(c.unique_skills_earned) >= 1
                )
            )
            if is_ow or is_fallen_hero:
                score = (
                    (70.0 if is_ow else 0.0)
                    + (30.0 if is_fallen_hero else 0.0)
                    + c.level * 10.0
                    + len(c.progression.titles) * 12.0
                    + c.quests_completed * 18.0
                    + c.monsters_defeated * 10.0
                )
                tag = (
                    f"{c.origin_kind.title()} Otherworlder"
                    if is_ow
                    else "Honored Fallen Hero"
                )
                fho_candidates.append((score, c, tag))
        fho_candidates.sort(key=lambda x: (-x[0], x[1].id))
        for score, c, tag in fho_candidates[:max_per_category]:
            purity = "observer_influenced" if c.observer_influenced else "organic"
            bg = self.otherworld_registry.get_background(c.otherworld_background_id) if c.otherworld_background_id else None
            bg_note = f" Former {bg['name']}." if bg else ""
            death_note = (
                f" Fallen at tick {c.death_tick} ({c.cause_of_death or 'natural causes'})."
                if c.life_status == "deceased"
                else " Currently living."
            )
            entries.append(
                HallOfLegendsEntryData(
                    id=f"hol-fho-{c.id}",
                    world_id=world_id,
                    category="fallen_heroes_and_otherworlders",
                    entity_type="citizen",
                    entity_id=c.id,
                    name=c.name,
                    subtitle=f"{tag} • {c.species_id.title()} Lv.{c.level} {c.class_designation}",
                    score=round(score, 2),
                    achieved_tick=c.otherworld_arrival_tick if c.origin_kind != "native" and c.otherworld_arrival_tick is not None else (c.death_tick or current_tick),
                    origin_purity=purity,
                    life_status=c.life_status,
                    summary=f"{bg_note}{death_note} {len(c.progression.titles)} title(s), {c.quests_completed} quest(s).".strip(),
                    details={
                        "origin_kind": c.origin_kind,
                        "background_id": c.otherworld_background_id,
                        "trait_id": c.otherworld_trait_id,
                        "cause_of_death": c.cause_of_death,
                        "family_id": c.family_id,
                    },
                )
            )

        return entries

    def build_bloodline_lineage_summary(
        self,
        family_id: str,
        families: Dict[str, FamilyState],
        all_citizens: List[CitizenData],
        items: Dict[str, ItemInstance],
    ) -> Optional[BloodlineLineageSummary]:
        fam = families.get(family_id)
        if fam is None:
            return None
        members = [c for c in all_citizens if c.family_id == family_id]
        members.sort(
            key=lambda c: (
                0 if c.life_status == "alive" else 1,
                -c.progression.generation,
                -c.level,
                c.id,
            )
        )
        living = [c for c in members if c.life_status == "alive"]
        deceased_cnt = len(members) - len(living)
        max_gen = max((c.progression.generation for c in members), default=1)
        recommended_id = living[0].id if living else None

        member_ids = {c.id for c in members}
        heirlooms = [
            f"{it.name} ({it.rarity})"
            for it in items.values()
            if (it.owner_id == family_id or it.owner_id in member_ids)
            and (
                it.cultural_significance in ("cherished_heirloom", "historic_relic")
                or it.rarity in ("rare", "epic", "legendary", "mythic", "divine")
            )
        ][:12]

        lineage_members = [
            BloodlineLineageMember(
                citizen_id=c.id,
                name=c.name,
                species_id=c.species_id,
                generation=c.progression.generation,
                life_status=c.life_status,
                age_years=round(c.age_days / DAYS_PER_YEAR, 1),
                level=c.level,
                class_designation=c.class_designation,
                origin_kind=c.origin_kind,
                observer_influenced=c.observer_influenced,
                x=c.x,
                y=c.y,
                titles_count=len(c.progression.titles),
            )
            for c in members
        ]
        return BloodlineLineageSummary(
            family_id=fam.id,
            surname=fam.surname,
            founded_tick=fam.founded_tick,
            max_generation=max_gen,
            living_count=len(living),
            deceased_count=deceased_cnt,
            recommended_follow_citizen_id=recommended_id,
            heirlooms=heirlooms,
            members=lineage_members,
        )
