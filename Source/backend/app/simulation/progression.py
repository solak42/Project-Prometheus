"""Data-driven RPG progression: XP, Leveling, Skills (F-SSS), Class Awakening, Titles & Notifications (v0.4)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.core.config import (
    CLASSES_REGISTRY_PATH,
    SKILLS_REGISTRY_PATH,
    TITLES_REGISTRY_PATH,
)
from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    ClassDefinition,
    ClassHistoryEntry,
    LifeStageType,
    NotificationCategoryType,
    SkillDefinition,
    SkillEntry,
    SkillRankType,
    TitleDefinition,
    TitleRecord,
)

RANK_ORDER: Tuple[SkillRankType, ...] = ("F", "E", "D", "C", "B", "A", "S", "SS", "SSS")
RANK_INDEX: Dict[str, int] = {r: i for i, r in enumerate(RANK_ORDER)}
LIFE_STAGE_ORDER: Dict[LifeStageType, int] = {
    "infancy": 0,
    "childhood": 1,
    "adolescence": 2,
    "adulthood": 3,
    "elderhood": 4,
}
MAX_LEVELED_ATTRIBUTE = 30
MAX_CITIZEN_LEVEL = 50


def xp_threshold_for_level(level: int) -> int:
    """Escalating XP threshold per level so higher levels require substantially more achievement."""
    return int(round(100.0 * (float(max(1, level)) ** 1.65)))


class ProgressionSystem:
    """Loads skill/class/title registries and drives anti-exploit deterministic citizen progression."""

    def __init__(
        self,
        skills_path: Path = SKILLS_REGISTRY_PATH,
        classes_path: Path = CLASSES_REGISTRY_PATH,
        titles_path: Path = TITLES_REGISTRY_PATH,
    ) -> None:
        raw_skills = json.loads(Path(skills_path).read_text(encoding="utf-8"))
        self.ranks: List[Dict[str, object]] = raw_skills["ranks"]
        self.skills: Dict[str, SkillDefinition] = {
            s["id"]: SkillDefinition(**s) for s in raw_skills["skills"]
        }

        raw_classes = json.loads(Path(classes_path).read_text(encoding="utf-8"))
        self.classes: List[ClassDefinition] = [
            ClassDefinition(**c) for c in raw_classes["classes"]
        ]

        raw_titles = json.loads(Path(titles_path).read_text(encoding="utf-8"))
        self.titles: Dict[str, TitleDefinition] = {
            t["id"]: TitleDefinition(**t) for t in raw_titles["titles"]
        }

    def rank_for_xp(self, xp: float) -> Tuple[SkillRankType, str, Optional[int]]:
        current_rank: SkillRankType = "F"
        current_label = "Novice"
        next_threshold: Optional[int] = None
        for idx, entry in enumerate(self.ranks):
            min_xp = int(entry["min_xp"])  # type: ignore[arg-type]
            if xp >= min_xp:
                current_rank = entry["rank"]  # type: ignore[assignment]
                current_label = str(entry["label"])
                if idx + 1 < len(self.ranks):
                    next_threshold = int(self.ranks[idx + 1]["min_xp"])  # type: ignore[arg-type]
                else:
                    next_threshold = None
            else:
                break
        return current_rank, current_label, next_threshold

    @staticmethod
    def _add_milestone(citizen: CitizenData, tick: int, message: str) -> None:
        citizen.milestones.insert(0, CitizenPersonalEvent(tick=tick, message=message))
        if len(citizen.milestones) > 25:
            del citizen.milestones[25:]

    def grant_title(
        self,
        citizen: CitizenData,
        title_id: str,
        tick: int,
        reason: str,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
    ) -> bool:
        if title_id not in self.titles:
            return False
        if any(t.title_id == title_id for t in citizen.titles_earned):
            return False
        tdef = self.titles[title_id]
        citizen.titles_earned.append(
            TitleRecord(title_id=tdef.id, name=tdef.name, reason=reason, earned_tick=tick)
        )
        citizen.titles_earned.sort(key=lambda t: (t.earned_tick, t.title_id))
        if tdef.name not in citizen.progression.titles:
            citizen.progression.titles.append(tdef.name)
        self._add_milestone(citizen, tick, f"Earned title [{tdef.name}]: {reason}")
        notifications.append(
            (
                "TITLE_ACQUIRED",
                f"TITLE ACQUIRED — {tdef.name}",
                f"{citizen.name} earned the title '{tdef.name}' ({reason}).",
                citizen.id,
            )
        )
        return True

    def award_experience(
        self,
        citizen: CitizenData,
        base_xp: float,
        tick: int,
        reason: str,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
    ) -> bool:
        """
        Award bounded character XP with diminishing returns at higher levels so long-lived
        species cannot gain unlimited power merely from age.
        """
        if base_xp <= 0.0 or citizen.life_status != "alive" or citizen.level >= MAX_CITIZEN_LEVEL:
            return False
        # Soft diminishing factor with level + modest learning aptitude influence
        level_damp = 1.0 / (1.0 + 0.08 * max(0, citizen.level - 1))
        apt_mult = 0.85 + 0.35 * citizen.aptitudes.learning
        ow_mult = 1.10 if (citizen.origin_kind != "native" and citizen.otherworld_trait_id == "veil_insight") else 1.0
        bless_mult = 1.0
        if citizen.active_buffs:
            for b in citizen.active_buffs:
                if b.effect_type == "observer_blessing" and b.expires_tick >= tick:
                    bless_mult += min(0.15, float(b.magnitude))
                    break
        gain = max(1, int(round(base_xp * level_damp * apt_mult * ow_mult * bless_mult)))

        citizen.experience += gain
        leveled = False
        while citizen.experience >= citizen.experience_to_next and citizen.level < MAX_CITIZEN_LEVEL:
            citizen.experience -= citizen.experience_to_next
            citizen.level += 1
            citizen.experience_to_next = xp_threshold_for_level(citizen.level)
            leveled = True

            # Bounded attribute growth: +1 to top practiced skill's primary attribute every 2 levels
            if citizen.level % 2 == 0:
                attr_key = self._dominant_attribute_for_citizen(citizen)
                cur_val = getattr(citizen.attributes, attr_key)
                if cur_val < MAX_LEVELED_ATTRIBUTE:
                    setattr(citizen.attributes, attr_key, cur_val + 1)
                    if attr_key == "VIT":
                        citizen.max_health = round(citizen.max_health + 3.5, 1)
                        citizen.max_stamina = round(citizen.max_stamina + 2.5, 1)
                    elif attr_key == "INT":
                        citizen.max_mana = round(citizen.max_mana + 2.5, 1)
                    elif attr_key == "WIS":
                        citizen.max_mana = round(citizen.max_mana + 1.5, 1)

            self._add_milestone(citizen, tick, f"Reached Level {citizen.level} ({reason}).")
            notifications.append(
                (
                    "LEVEL_UP",
                    f"LEVEL UP — Lv.{citizen.level}",
                    f"{citizen.name} advanced to Level {citizen.level} ({reason}).",
                    citizen.id,
                )
            )
        return leveled

    def _dominant_attribute_for_citizen(self, citizen: CitizenData) -> str:
        if citizen.skills:
            top_skill = max(citizen.skills, key=lambda s: s.xp)
            sdef = self.skills.get(top_skill.skill_id)
            if sdef is not None:
                return sdef.primary_attribute
        return "VIT"

    def award_skill_xp(
        self,
        citizen: CitizenData,
        skill_id: str,
        base_xp: float,
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        max_xp_cap: Optional[float] = None,
    ) -> Optional[SkillEntry]:
        """Award skill proficiency XP (F->SSS) with steep diminishing returns at higher ranks."""
        if base_xp <= 0.0 or citizen.life_status != "alive":
            return None
        sdef = self.skills.get(skill_id)
        if sdef is None:
            return None

        entry = next((s for s in citizen.skills if s.skill_id == skill_id), None)
        newly_acquired = entry is None

        apt_val = getattr(citizen.aptitudes, sdef.aptitude, 0.5)
        learn_bonus = 0.82 + 0.36 * ((apt_val + citizen.aptitudes.learning) * 0.5)

        if entry is None:
            init_xp = round(base_xp * learn_bonus, 2)
            if max_xp_cap is not None:
                init_xp = min(init_xp, max_xp_cap)
            rank, rank_label, next_xp = self.rank_for_xp(init_xp)
            entry = SkillEntry(
                skill_id=sdef.id,
                name=sdef.name,
                xp=init_xp,
                rank=rank,
                historical_highest_rank=rank,
                rank_label=rank_label,
                next_rank_xp=next_xp,
                acquired_tick=tick,
            )
            citizen.skills.append(entry)
            citizen.skills.sort(key=lambda s: s.skill_id)
            self._add_milestone(citizen, tick, f"Acquired skill [{sdef.name}] (Rank {rank}).")
            notifications.append(
                (
                    "SKILL_ACQUIRED",
                    f"SKILL ACQUIRED — {sdef.name}",
                    f"{citizen.name} acquired {sdef.name} (Rank {rank} — {rank_label}).",
                    citizen.id,
                )
            )
        else:
            rank_idx = RANK_INDEX.get(entry.rank, 0)
            # Progressive high-rank resistance + steeper dampening above Rank A (v0.5)
            # keeps S (4,000), SS (11,000), and SSS (30,000) genuinely rare across centuries
            rank_damp = 1.0 / (1.0 + 0.28 * rank_idx)
            if rank_idx >= RANK_INDEX["A"]:
                above_a = rank_idx - RANK_INDEX["A"] + 1
                rank_damp *= 1.0 / (1.0 + 0.65 * (above_a ** 1.45))
            gain = round(base_xp * learn_bonus * rank_damp, 2)
            if gain <= 0.0:
                return entry
            new_xp = round(entry.xp + gain, 2)
            if max_xp_cap is not None:
                new_xp = min(new_xp, max_xp_cap)
            if new_xp <= entry.xp:
                return entry

            old_rank = entry.rank
            prev_hist = entry.historical_highest_rank or old_rank
            entry.xp = new_xp
            new_rank, new_label, next_xp = self.rank_for_xp(entry.xp)
            entry.rank = new_rank
            # Preserve historical highest rank (never silently erase v0.4 achievements)
            if RANK_INDEX.get(new_rank, 0) >= RANK_INDEX.get(prev_hist, 0):
                entry.historical_highest_rank = new_rank
            else:
                entry.historical_highest_rank = prev_hist
            entry.rank_label = new_label
            entry.next_rank_xp = next_xp

            if RANK_INDEX.get(new_rank, 0) > RANK_INDEX.get(old_rank, 0):
                self._add_milestone(
                    citizen, tick, f"{sdef.name} advanced from Rank {old_rank} to Rank {new_rank} ({new_label})."
                )
                notif_cat: NotificationCategoryType = (
                    "MAGICAL_RANK_INCREASED" if sdef.category == "magic" else "SKILL_RANK_INCREASED"
                )
                notifications.append(
                    (
                        notif_cat,
                        f"SKILL RANK UP — {sdef.name} ({new_rank})",
                        f"{citizen.name}'s {sdef.name} reached Rank {new_rank} ({new_label}).",
                        citizen.id,
                    )
                )

        # Achievement titles tied to genuine Rank C/B/A mastery
        if not newly_acquired and RANK_INDEX.get(entry.rank, 0) >= RANK_INDEX["C"]:
            if skill_id == "foraging":
                self.grant_title(
                    citizen, "veteran_forager", tick, "Achieved Rank C in Foraging", notifications
                )
            elif skill_id == "exploration":
                self.grant_title(
                    citizen, "seasoned_explorer", tick, "Achieved Rank C in Exploration", notifications
                )
            elif skill_id == "survival":
                self.grant_title(
                    citizen, "survivor", tick, "Achieved Rank C in Survival", notifications
                )
            elif skill_id == "construction":
                self.grant_title(
                    citizen, "master_builder", tick, "Achieved Rank C in Construction", notifications
                )
            elif skill_id == "farming":
                self.grant_title(
                    citizen, "harvest_keeper", tick, "Achieved Rank C in Farming", notifications
                )
            elif skill_id == "smithing":
                self.grant_title(
                    citizen, "forgemaster", tick, "Achieved Rank C in Smithing", notifications
                )
            elif skill_id == "trading":
                self.grant_title(
                    citizen, "prosperous_merchant", tick, "Achieved Rank C in Trading", notifications
                )
            elif skill_id == "enchanting" and RANK_INDEX.get(entry.rank, 0) >= RANK_INDEX["B"]:
                self.grant_title(
                    citizen, "master_enchanter", tick, "Achieved Rank B in Enchanting", notifications
                )
            elif skill_id.startswith("magic_") and RANK_INDEX.get(entry.rank, 0) >= RANK_INDEX["A"]:
                self.grant_title(
                    citizen, "archmage", tick, f"Achieved Rank A mastery in {sdef.name}", notifications
                )

        return entry

    def evaluate_class_awakening(
        self,
        citizen: CitizenData,
        tick: int,
        mentorship_count: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
    ) -> Optional[str]:
        """
        Evaluate organic Class Awakening from demonstrated skills, level, life stage, and mentorship.
        Never assigns classes based on species or elemental affinity alone.
        """
        if citizen.life_status != "alive":
            return None
        stage_num = LIFE_STAGE_ORDER.get(citizen.life_stage, 0)
        skill_ranks = {s.skill_id: RANK_INDEX.get(s.rank, 0) for s in citizen.skills}
        already_earned = {h.class_id for h in citizen.class_history}

        for cdef in self.classes:
            if cdef.id in already_earned:
                continue
            if citizen.level < cdef.min_level:
                continue
            if stage_num < LIFE_STAGE_ORDER.get(cdef.min_life_stage, 2):
                continue
            if mentorship_count < cdef.min_mentorships:
                continue
            if all(
                skill_ranks.get(req_skill, -1) >= RANK_INDEX[req_rank]
                for req_skill, req_rank in cdef.required_skills.items()
            ):
                # Prefer upgrading from Unawakened or Wanderer into specialized classes
                if citizen.class_designation not in ("Unawakened", "Wanderer") and cdef.id == "wanderer":
                    continue
                req_text = ", ".join(f"{k} {v}+" for k, v in cdef.required_skills.items())
                reason = f"Reached Lv.{citizen.level} with demonstrated mastery ({req_text})."
                citizen.class_designation = cdef.name
                citizen.occupation = cdef.name
                citizen.class_history.append(
                    ClassHistoryEntry(
                        class_id=cdef.id,
                        class_name=cdef.name,
                        earned_tick=tick,
                        reason=reason,
                    )
                )
                self._add_milestone(citizen, tick, f"Awakened class [{cdef.name}]: {reason}")
                notifications.append(
                    (
                        "CLASS_AWAKENING",
                        f"CLASS AWAKENING — {cdef.name}",
                        f"{citizen.name} awakened the {cdef.name} class ({reason}).",
                        citizen.id,
                    )
                )
                return cdef.name
        return None
