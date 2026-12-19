"""Rare Otherworlder arrivals (Summoned, Reincarnated, Transmigrated) & Registry for v0.9: Otherworld."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import (
    DAYS_PER_YEAR,
    OTHERWORLD_ARRIVAL_CADENCE_TICKS,
    OTHERWORLD_ARRIVAL_COOLDOWN_TICKS,
    OTHERWORLD_CONVERGENCE_CHANCE,
    OTHERWORLD_MAX_CONCURRENT_CAP,
    OTHERWORLD_REGISTRY_PATH,
    OTHERWORLD_REINCARNATION_CHANCE,
)
from app.models.schemas import (
    CitizenAptitudes,
    CitizenAttributes,
    CitizenData,
    CitizenNeeds,
    CitizenPersonalEvent,
    CitizenProgression,
    CitizenTraits,
    NotificationCategoryType,
    OtherworlderRecordData,
    SettlementData,
    SoulOriginKindType,
    TileData,
    WorldThemeType,
)
from app.simulation.bloodlines import BloodlinesSystem, compute_life_stage
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.species import SpeciesConfig, SpeciesRegistry


class OtherworldRegistry:
    """Data-driven registry of original former-world backgrounds and bounded Otherworlder traits."""

    def __init__(self, path: Path = OTHERWORLD_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.backgrounds: Dict[str, dict] = {b["id"]: b for b in raw.get("backgrounds", [])}
        self.background_order: List[str] = [b["id"] for b in raw.get("backgrounds", [])]
        self.traits: Dict[str, dict] = {t["id"]: t for t in raw.get("traits", [])}
        self.trait_order: List[str] = [t["id"] for t in raw.get("traits", [])]

    def get_background(self, background_id: Optional[str]) -> Optional[dict]:
        return self.backgrounds.get(background_id or "")

    def get_trait(self, trait_id: Optional[str]) -> Optional[dict]:
        return self.traits.get(trait_id or "")

    def all_backgrounds(self) -> List[dict]:
        return [self.backgrounds[k] for k in self.background_order]

    def all_traits(self) -> List[dict]:
        return [self.traits[k] for k in self.trait_order]


class OtherworldSystem:
    """
    Governs rare summoned, reincarnated, and transmigrated souls strictly in High Fantasy-Isekai
    worlds when otherworld_enabled=True. Never guarantees survival, heroic status, or victories.
    """

    def __init__(self, registry: Optional[OtherworldRegistry] = None) -> None:
        self.registry = registry or OtherworldRegistry()

    def get_trait_bonus(self, citizen: CitizenData, effect_type: str) -> float:
        """Return bounded passive trait bonus for a citizen's Otherworlder trait (0.0 for native souls)."""
        if citizen.origin_kind == "native" or not citizen.otherworld_trait_id:
            return 0.0
        tdef = self.registry.get_trait(citizen.otherworld_trait_id)
        if tdef is None or tdef.get("effect_type") != effect_type:
            return 0.0
        return float(tdef.get("magnitude", 0.0))

    @staticmethod
    def max_living_otherworlders(living_count: int) -> int:
        return min(OTHERWORLD_MAX_CONCURRENT_CAP, max(2, living_count // 120))

    def _apply_background_and_trait(
        self,
        citizen: CitizenData,
        origin_kind: SoulOriginKindType,
        tick: int,
        rng: FastRNG,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        background_id: Optional[str] = None,
        observer_influenced: bool = False,
        apply_aptitudes_now: bool = True,
    ) -> Tuple[dict, dict]:
        """Attach deterministic former-world background, fragmented memories, trait, and title."""
        bg_id = background_id if (background_id and background_id in self.registry.backgrounds) else (
            self.registry.background_order[rng.randint(0, len(self.registry.background_order) - 1)]
        )
        bg = self.registry.backgrounds[bg_id]
        tr_id = self.registry.trait_order[rng.randint(0, len(self.registry.trait_order) - 1)]
        tr = self.registry.traits[tr_id]

        citizen.origin_kind = origin_kind
        citizen.otherworld_background_id = bg_id
        citizen.otherworld_arrival_tick = tick
        citizen.otherworld_memories = list(bg.get("memories", []))
        citizen.otherworld_trait_id = tr_id
        if observer_influenced:
            citizen.observer_influenced = True

        if apply_aptitudes_now:
            for apt_key, delta in bg.get("aptitude_nudges", {}).items():
                cur = float(getattr(citizen.aptitudes, apt_key, 0.5))
                setattr(citizen.aptitudes, apt_key, round(min(0.98, max(0.10, cur + float(delta))), 3))

        progression.grant_title(
            citizen,
            "beyond_the_veil",
            tick,
            f"Arrived beyond the Veil as a {origin_kind} soul ({bg['name']}).",
            notifications,
        )
        return bg, tr

    def maybe_mark_reincarnated_birth(
        self,
        child: CitizenData,
        tick: int,
        seed: str,
        world_theme: WorldThemeType,
        otherworld_enabled: bool,
        living_citizens: List[CitizenData],
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
    ) -> bool:
        """
        Hook invoked strictly on natural organic births: rare deterministic chance for a newborn
        in an enabled High Fantasy-Isekai world to carry reincarnated fragmented memories.
        Never forces births or grants instant adult power.
        """
        if world_theme != "high_fantasy_isekai" or not otherworld_enabled:
            return False
        living_ow = sum(1 for c in living_citizens if c.origin_kind != "native" and c.life_status == "alive")
        if living_ow >= self.max_living_otherworlders(len(living_citizens)):
            return False

        rng = FastRNG.from_stream(seed, f"otherworld_reinc:{tick}:{child.id}")
        if rng.random() >= OTHERWORLD_REINCARNATION_CHANCE:
            return False

        bg, tr = self._apply_background_and_trait(
            citizen=child,
            origin_kind="reincarnated",
            tick=tick,
            rng=rng,
            progression=progression,
            notifications=notifications,
            observer_influenced=False,
            apply_aptitudes_now=True,
        )
        msg = (
            f"Reincarnated soul detected: newborn {child.name} carries faint cross-Veil echoes "
            f"of a former {bg['name']} ({tr['name']})."
        )
        child.milestones.insert(0, CitizenPersonalEvent(tick=tick, message=msg))
        notifications.append(("OTHERWORLDER_ARRIVAL", f"REINCARNATED SOUL — {child.name}", msg, child.id))
        global_events.append(("OTHERWORLD", msg))
        return True

    def create_adult_otherworlder(
        self,
        world_id: str,
        seed: str,
        tick: int,
        origin_kind: SoulOriginKindType,
        x: int,
        y: int,
        existing_count: int,
        species_registry: SpeciesRegistry,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        species_id: Optional[str] = None,
        background_id: Optional[str] = None,
        observer_influenced: bool = False,
        stream_tag: str = "organic",
    ) -> CitizenData:
        """
        Deterministically construct a Level-1 adult Summoned or Transmigrated Otherworlder.
        Subject to normal survival needs, mortality, aging, and progression (zero plot armor).
        """
        rng = FastRNG.from_stream(seed, f"otherworld_create:{stream_tag}:{tick}:{existing_count}")
        sp_all = species_registry.list_all("high_fantasy_isekai")
        if species_id and species_id in {s.id for s in sp_all}:
            cfg = species_registry.get(species_id)
        else:
            cfg = sp_all[rng.randint(0, len(sp_all) - 1)]

        cid = f"soul-ow-{tick}-{existing_count + 1:04d}"
        name = species_registry.generate_name(cfg.id, rng)  # type: ignore[arg-type]
        sex = "female" if rng.random() < 0.5 else "male"
        age_years = rng.randint(19, 30) if origin_kind == "transmigrated" else rng.randint(18, 25)
        age_days = max(cfg.adolescence_end_years * DAYS_PER_YEAR, age_years * DAYS_PER_YEAR)
        life_stage = compute_life_stage(age_days, cfg)

        def _roll_attr(key: str) -> int:
            base = 10 + int(cfg.attribute_modifiers.get(key, 0))
            return max(4, min(22, base + rng.randint(-2, 3)))

        attrs = CitizenAttributes(
            STR=_roll_attr("STR"),
            DEX=_roll_attr("DEX"),
            VIT=_roll_attr("VIT"),
            INT=_roll_attr("INT"),
            AGI=_roll_attr("AGI"),
            WIS=_roll_attr("WIS"),
            CHA=_roll_attr("CHA"),
            LUK=_roll_attr("LUK"),
        )
        apts = CitizenAptitudes(
            physical=round(0.32 + rng.random() * 0.48, 3),
            magical=round(0.30 + rng.random() * 0.50, 3),
            crafting=round(0.32 + rng.random() * 0.48, 3),
            learning=round(0.40 + rng.random() * 0.45, 3),
            social=round(0.30 + rng.random() * 0.48, 3),
            survival=round(0.32 + rng.random() * 0.48, 3),
        )
        traits = CitizenTraits(
            curiosity=round(0.40 + rng.random() * 0.55, 3),
            sociability=round(0.25 + rng.random() * 0.65, 3),
            diligence=round(0.35 + rng.random() * 0.55, 3),
            caution=round(0.30 + rng.random() * 0.55, 3),
            ambition=round(0.35 + rng.random() * 0.55, 3),
        )
        elems = ("fire", "water", "earth", "wind", "lightning", "ice", "nature", "light", "shadow", "arcane")
        affinities = {el: round(0.10 + rng.random() * 0.65, 3) for el in elems}
        primary_el = elems[rng.randint(0, len(elems) - 1)]
        affinities[primary_el] = round(min(0.95, affinities[primary_el] + 0.18), 3)

        max_hp = round(75.0 + attrs.VIT * 4.5, 1)
        max_mp = ManaSystem.calculate_max_mana(cfg, attrs.INT, attrs.WIS, apts.magical)
        max_sp = round(80.0 + (attrs.VIT + attrs.AGI) * 1.5, 1)
        lifespan_yr = max(35, int(round(cfg.average_lifespan_years * (0.88 + rng.random() * 0.24))))

        citizen = CitizenData(
            id=cid,
            world_id=world_id,
            name=name,
            species_id=cfg.id,
            biological_sex=sex,
            age_days=age_days,
            life_stage=life_stage,
            x=x,
            y=y,
            health=max_hp,
            max_health=max_hp,
            mana=round(max_mp * 0.65, 1),
            max_mana=max_mp,
            stamina=max_sp,
            max_stamina=max_sp,
            level=1,
            experience=0,
            experience_to_next=100,
            class_designation="Unawakened",
            occupation="Wanderer",
            life_status="alive",
            current_action="explore",
            decision_reason=f"Recently arrived beyond the Veil ({origin_kind}); orienting to survive.",
            origin_kind=origin_kind,
            observer_influenced=observer_influenced,
            attributes=attrs,
            aptitudes=apts,
            traits=traits,
            needs=CitizenNeeds(hunger=0.82, thirst=0.82, fatigue=0.84, safety=0.75),
            inventory={"food": 2, "water": 2, "timber": 0, "stone": 0, "clay": 0},
            progression=CitizenProgression(
                elemental_affinities=affinities,
                natural_lifespan_years=lifespan_yr,
                generation=1,
                origin_tag=f"Otherworlder ({origin_kind.title()})",
            ),
        )
        bg, tr = self._apply_background_and_trait(
            citizen=citizen,
            origin_kind=origin_kind,
            tick=tick,
            rng=rng,
            progression=progression,
            notifications=notifications,
            background_id=background_id,
            observer_influenced=observer_influenced,
            apply_aptitudes_now=True,
        )
        prefix = "[INTERVENTION] " if observer_influenced else ""
        citizen.milestones.insert(
            0,
            CitizenPersonalEvent(
                tick=tick,
                message=(
                    f"{prefix}Crossed the Veil as a {origin_kind} {cfg.name} at ({x},{y}) — "
                    f"former {bg['name']} ({tr['name']})."
                ),
            ),
        )
        return citizen

    def step_otherworld_arrivals(
        self,
        tick: int,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        otherworld_enabled: bool,
        tiles: List[TileData],
        width: int,
        height: int,
        living_citizens: List[CitizenData],
        deceased_citizens: List[CitizenData],
        settlements: Dict[str, SettlementData],
        species_registry: SpeciesRegistry,
        progression: ProgressionSystem,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
    ) -> Optional[CitizenData]:
        """
        Periodically evaluate rare organic Summoned / Transmigrated arrivals and grant
        veteran Otherworlder milestones (Witness of Two Worlds after 20+ survived years).
        """
        # Grant milestone title to surviving Otherworlders who endured 20+ years organically
        if tick > 0 and tick % 90 == 0:
            for c in living_citizens:
                if (
                    c.origin_kind != "native"
                    and c.otherworld_arrival_tick is not None
                    and (tick - c.otherworld_arrival_tick) >= 20 * DAYS_PER_YEAR
                    and (c.level >= 5 or c.quests_completed >= 2 or c.tech_breakthroughs_count >= 1 or c.magical_awakened)
                ):
                    if not any(t.title_id == "veil_chronicler" for t in c.titles_earned):
                        progression.grant_title(
                            c,
                            "veil_chronicler",
                            tick,
                            f"Endured 20+ years beyond the Veil as a {c.origin_kind} soul.",
                            notifications,
                        )
                        dirty_citizens.add(c.id)

        if world_theme != "high_fantasy_isekai" or not otherworld_enabled:
            return None
        if tick <= 0 or (tick % OTHERWORLD_ARRIVAL_CADENCE_TICKS != 0):
            return None
        if len(living_citizens) < 12:
            return None

        living_ow = [c for c in living_citizens if c.origin_kind != "native" and c.life_status == "alive"]
        if len(living_ow) >= self.max_living_otherworlders(len(living_citizens)):
            return None

        # Enforce minimum cooldown since last organic summoned/transmigrated arrival
        all_ow = [
            c for c in (living_citizens + deceased_citizens)
            if c.origin_kind in ("summoned", "transmigrated") and not c.observer_influenced
        ]
        if all_ow:
            last_arr = max(int(c.otherworld_arrival_tick or 0) for c in all_ow)
            if (tick - last_arr) < OTHERWORLD_ARRIVAL_COOLDOWN_TICKS:
                return None

        rng = FastRNG.from_stream(seed, f"otherworld_v09:{tick}")
        if rng.random() >= OTHERWORLD_CONVERGENCE_CHANCE:
            return None

        active_setts = sorted(
            [s for s in settlements.values() if s.status != "abandoned"],
            key=lambda s: s.id,
        )
        # Summoned requires at least 1 active settlement with mana resonance; otherwise Transmigrated
        origin_kind: SoulOriginKindType = (
            "summoned" if (active_setts and rng.random() < 0.45) else "transmigrated"
        )

        # Pick a viable passable land tile near food/freshwater (never guaranteed survival, never inside water)
        candidates: List[Tuple[float, TileData]] = []
        for t in tiles:
            if t.biome == "water" or t.x <= 1 or t.x >= width - 2 or t.y <= 1 or t.y >= height - 2:
                continue
            score = t.mana_concentration * 2.0 + (1.0 if t.freshwater_amount > 0 else 0.0) + (
                0.8 if t.resource_type in ("grain", "forage", "fish") and t.resource_amount > 0 else 0.0
            )
            if origin_kind == "summoned" and active_setts:
                min_d = min(abs(t.x - s.x) + abs(t.y - s.y) for s in active_setts)
                if 3 <= min_d <= 12:
                    score += 1.5
            elif active_setts:
                min_d = min(abs(t.x - s.x) + abs(t.y - s.y) for s in active_setts)
                if 5 <= min_d <= 18:
                    score += 1.0
            candidates.append((score, t))

        if not candidates:
            return None
        candidates.sort(key=lambda item: (-round(item[0], 4), item[1].y, item[1].x))
        top_slice = candidates[: min(16, len(candidates))]
        chosen_tile = top_slice[rng.randint(0, len(top_slice) - 1)][1]

        new_ow = self.create_adult_otherworlder(
            world_id=world_id,
            seed=seed,
            tick=tick,
            origin_kind=origin_kind,
            x=chosen_tile.x,
            y=chosen_tile.y,
            existing_count=len(living_citizens) + len(deceased_citizens),
            species_registry=species_registry,
            progression=progression,
            notifications=notifications,
            observer_influenced=False,
            stream_tag="organic_arrival",
        )
        bg = self.registry.get_background(new_ow.otherworld_background_id) or {}
        tr = self.registry.get_trait(new_ow.otherworld_trait_id) or {}
        msg = (
            f"Beyond the Veil: {new_ow.name} arrived as a {origin_kind} soul at ({new_ow.x},{new_ow.y}) "
            f"(former {bg.get('name', 'Traveler')}, trait: {tr.get('name', 'Unknown')})."
        )
        notifications.append(("OTHERWORLDER_ARRIVAL", f"OTHERWORLDER — {new_ow.name}", msg, new_ow.id))
        global_events.append(("OTHERWORLD", msg))
        dirty_citizens.add(new_ow.id)
        return new_ow

    def build_otherworlder_registry(
        self,
        all_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        settlements: Dict[str, SettlementData],
        bloodlines: Optional[BloodlinesSystem],
    ) -> List[OtherworlderRecordData]:
        """
        Build the complete inspectable Otherworlder Registry (living + deceased) with ancestry,
        descendant counts, achievements, titles, fragmented memories, and lifetime milestones.
        """
        # Build parent -> children map once (O(N)) for exact descendant counts
        children_of: Dict[str, List[str]] = {}
        for c in all_citizens:
            if c.mother_id:
                children_of.setdefault(c.mother_id, []).append(c.id)
            if c.father_id and c.father_id != c.mother_id:
                children_of.setdefault(c.father_id, []).append(c.id)

        def _count_descendants(root_id: str) -> int:
            seen: Set[str] = set()
            stack = list(children_of.get(root_id, []))
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                stack.extend(children_of.get(cur, []))
            return len(seen)

        records: List[OtherworlderRecordData] = []
        for c in all_citizens:
            if c.origin_kind == "native":
                continue
            bg = self.registry.get_background(c.otherworld_background_id) or {}
            tr = self.registry.get_trait(c.otherworld_trait_id) or {}
            parents: List[str] = []
            if c.mother_id and c.mother_id in citizen_by_id:
                parents.append(citizen_by_id[c.mother_id].name)
            if c.father_id and c.father_id in citizen_by_id:
                parents.append(citizen_by_id[c.father_id].name)
            partner_name = (
                citizen_by_id[c.partner_id].name
                if (c.partner_id and c.partner_id in citizen_by_id)
                else None
            )
            home_s = settlements.get(c.home_settlement_id or "")
            fam = (
                bloodlines.families.get(c.family_id)
                if (bloodlines is not None and c.family_id)
                else None
            )
            direct_children = len(children_of.get(c.id, []))
            total_desc = _count_descendants(c.id)

            records.append(
                OtherworlderRecordData(
                    citizen_id=c.id,
                    name=c.name,
                    species_id=c.species_id,
                    origin_kind=c.origin_kind,
                    life_status=c.life_status,
                    age_years=round(c.age_days / float(DAYS_PER_YEAR), 1),
                    level=c.level,
                    class_designation=c.class_designation,
                    occupation=c.occupation,
                    arrival_tick=int(c.otherworld_arrival_tick if c.otherworld_arrival_tick is not None else 0),
                    death_tick=c.death_tick,
                    cause_of_death=c.cause_of_death,
                    x=c.x,
                    y=c.y,
                    background_id=c.otherworld_background_id,
                    background_name=bg.get("name", "Unknown Origin"),
                    former_realm_label=bg.get("former_realm_label", "Beyond the Veil"),
                    trait_id=c.otherworld_trait_id,
                    trait_name=tr.get("name", ""),
                    trait_description=tr.get("description", ""),
                    memories=list(c.otherworld_memories),
                    observer_influenced=c.observer_influenced,
                    home_settlement_id=c.home_settlement_id,
                    home_settlement_name=home_s.name if home_s else None,
                    family_id=c.family_id,
                    family_surname=fam.surname if fam else None,
                    parent_names=parents,
                    partner_name=partner_name,
                    children_count=direct_children,
                    descendants_count=total_desc,
                    titles=[t.name for t in c.titles_earned],
                    unique_skills=[u.name for u in c.unique_skills_earned],
                    quests_completed=c.quests_completed,
                    monsters_defeated=c.monsters_defeated,
                    milestones=list(c.milestones[:20]),
                )
            )

        records.sort(key=lambda r: (0 if r.life_status == "alive" else 1, -r.arrival_tick, r.citizen_id))
        return records
