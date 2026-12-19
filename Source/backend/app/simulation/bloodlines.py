"""Life stages, 7-dimensional relationships, families, reproduction, genetic inheritance & mentorship (v0.4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import (
    APTITUDE_KEYS,
    ATTRIBUTE_KEYS,
    CitizenAptitudes,
    CitizenAttributes,
    CitizenData,
    CitizenNeeds,
    CitizenPersonalEvent,
    CitizenProgression,
    CitizenTraits,
    ELEMENTAL_AFFINITY_KEYS,
    FamilyMemberRef,
    FamilyTreeNode,
    FamilyTreeResponse,
    LifeStageType,
    MentorshipView,
    NotificationCategoryType,
    RelationshipView,
    SpeciesConfig,
    TileData,
)
from app.simulation.climate import clamp01
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG
from app.simulation.species import SpeciesRegistry


@dataclass(slots=True)
class RelationshipState:
    citizen_a_id: str
    citizen_b_id: str
    familiarity: float = 0.0
    trust: float = 0.0
    friendship: float = 0.0
    respect: float = 0.0
    affection: float = 0.0
    rivalry: float = 0.0
    family_bond: str = "none"
    last_interaction_tick: int = 0


@dataclass(slots=True)
class FamilyState:
    id: str
    surname: str
    species_id: str
    founded_tick: int
    founder_a_id: str
    founder_b_id: Optional[str] = None
    treasury_copper: int = 0
    household_reserves: Dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class MentorshipState:
    mentor_id: str
    student_id: str
    skill_id: str
    sessions_count: int = 1
    started_tick: int = 0
    last_session_tick: int = 0


def canonical_pair(a_id: str, b_id: str) -> Tuple[str, str]:
    return (a_id, b_id) if a_id < b_id else (b_id, a_id)


_PAIR_HERITAGE_LABELS: Dict[Tuple[str, str], str] = {
    ("elf", "human"): "Half-Elf",
    ("beastfolk", "human"): "Half-Beastfolk",
    ("dwarf", "human"): "Half-Dwarf",
    ("dragonkin", "human"): "Half-Dragonkin",
    ("demon", "human"): "Half-Demon",
    ("beastfolk", "elf"): "Sylvan-Beastfolk",
    ("demon", "dragonkin"): "Draconic-Demon",
    ("human", "mermaid"): "Tide-Born",
    ("elf", "mermaid"): "Sea-Elf",
    ("human", "siren"): "Sea-Singer",
    ("elf", "siren"): "Sylvan-Siren",
    ("mermaid", "siren"): "Pelagic-Born",
}


def get_ancestry_map(citizen: CitizenData) -> Dict[str, float]:
    """Return normalized ancestry map for a citizen (backward-compatible with legacy citizens)."""
    comp = citizen.progression.ancestry_composition
    if comp:
        return dict(comp)
    return {citizen.species_id: 1.0}


def blend_ancestry(mother: CitizenData, father: Optional[CitizenData]) -> Dict[str, float]:
    """Compute Mendelian midpoint ancestry map, pruning traces < 5% and normalizing to 1.0."""
    m_anc = get_ancestry_map(mother)
    if father is None:
        return dict(m_anc)
    f_anc = get_ancestry_map(father)
    keys = sorted(set(m_anc.keys()) | set(f_anc.keys()))
    raw: Dict[str, float] = {}
    for k in keys:
        val = 0.5 * m_anc.get(k, 0.0) + 0.5 * f_anc.get(k, 0.0)
        if val >= 0.05:
            raw[k] = val
    total = sum(raw.values()) or 1.0
    return {k: round(v / total, 4) for k, v in sorted(raw.items(), key=lambda kv: (-kv[1], kv[0]))}


def compute_heritage_label(ancestry: Dict[str, float]) -> Optional[str]:
    """Derive a recognizable half-race or mixed-heritage label when 2+ species contribute >= 15%."""
    significant = [(k, v) for k, v in sorted(ancestry.items(), key=lambda kv: (-kv[1], kv[0])) if v >= 0.15]
    if len(significant) <= 1:
        return None
    if len(significant) == 2:
        pair = tuple(sorted((significant[0][0], significant[1][0])))
        if pair in _PAIR_HERITAGE_LABELS:
            return _PAIR_HERITAGE_LABELS[pair]
        return f"{significant[0][0].capitalize()}-{significant[1][0].capitalize()}"
    top_pair = tuple(sorted((significant[0][0], significant[1][0])))
    base = _PAIR_HERITAGE_LABELS.get(top_pair, f"{significant[0][0].capitalize()}-{significant[1][0].capitalize()}")
    return f"Mixed ({base})"


def compute_life_stage(age_days: int, species: SpeciesConfig) -> LifeStageType:
    years = age_days / float(DAYS_PER_YEAR)
    if years < species.infancy_end_years:
        return "infancy"
    if years < species.childhood_end_years:
        return "childhood"
    if years < species.adolescence_end_years:
        return "adolescence"
    if years < species.adulthood_end_years:
        return "adulthood"
    return "elderhood"


def ancestors_within_two_generations(
    citizen: CitizenData, citizen_by_id: Dict[str, CitizenData]
) -> Set[str]:
    """
    Return citizen's own ID plus parents and grandparents.
    Any non-empty intersection between two souls blocks parents, children, siblings,
    half-siblings, grandparents, aunts/uncles, nieces/nephews, and first cousins.
    """
    ids: Set[str] = {citizen.id}
    for pid in (citizen.mother_id, citizen.father_id):
        if pid:
            ids.add(pid)
            parent = citizen_by_id.get(pid)
            if parent is not None:
                if parent.mother_id:
                    ids.add(parent.mother_id)
                if parent.father_id:
                    ids.add(parent.father_id)
    return ids


def are_close_relatives(
    a: CitizenData, b: CitizenData, citizen_by_id: Dict[str, CitizenData]
) -> bool:
    return bool(
        ancestors_within_two_generations(a, citizen_by_id)
        & ancestors_within_two_generations(b, citizen_by_id)
    )


def personality_compatibility(a: CitizenData, b: CitizenData) -> float:
    """Deterministic compatibility in [0.0, 1.0] from independent individual personality traits."""
    ta, tb = a.traits, b.traits
    diff = (
        abs(ta.curiosity - tb.curiosity)
        + abs(ta.sociability - tb.sociability)
        + abs(ta.diligence - tb.diligence)
        + abs(ta.caution - tb.caution)
    ) * 0.25
    ambition_clash = 0.25 if (ta.ambition > 0.72 and tb.ambition > 0.72) else 0.0
    social_boost = (ta.sociability + tb.sociability) * 0.14
    return clamp01(0.76 - diff * 0.65 - ambition_clash + social_boost)


class BloodlinesSystem:
    """Coordinates relationships, families, reproduction, genetic inheritance, mentorship, and genealogy."""

    def __init__(
        self,
        seed: str,
        registry: SpeciesRegistry,
        progression: ProgressionSystem,
        allow_cross_species: bool = True,
    ) -> None:
        self.seed = seed
        self.registry = registry
        self.progression = progression
        self.allow_cross_species = allow_cross_species
        self.relationships: Dict[Tuple[str, str], RelationshipState] = {}
        self.families: Dict[str, FamilyState] = {}
        self.mentorships: Dict[Tuple[str, str, str], MentorshipState] = {}
        self.dirty_relationships: Set[Tuple[str, str]] = set()
        self.dirty_families: Set[str] = set()
        self.dirty_mentorships: Set[Tuple[str, str, str]] = set()
        self.highest_generation_announced: int = 1
        self.total_births_count: int = 0
        self._next_family_seq: int = 1

    def are_species_compatible(self, sp_a_id: str, sp_b_id: str) -> bool:
        if sp_a_id == sp_b_id:
            return True
        if not self.allow_cross_species:
            return False
        sp_a = self.registry.get(sp_a_id)
        sp_b = self.registry.get(sp_b_id)
        return (sp_b_id in sp_a.compatible_species) and (sp_a_id in sp_b.compatible_species)

    def _is_in_bereavement(self, citizen: CitizenData, tick: int) -> bool:
        """Allow widowed adults a natural 1-season (90-tick) bereavement pause before re-partnering."""
        for m in citizen.milestones[:4]:
            if m.message.startswith("Widowed upon") and (tick - m.tick) < 90:
                return True
        return False

    def reset_stores(
        self,
        relationships: List[RelationshipState],
        families: List[FamilyState],
        mentorships: List[MentorshipState],
        citizens: List[CitizenData],
    ) -> None:
        self.relationships = {(r.citizen_a_id, r.citizen_b_id): r for r in relationships}
        self.families = {f.id: f for f in families}
        self.mentorships = {(m.mentor_id, m.student_id, m.skill_id): m for m in mentorships}
        self.dirty_relationships.clear()
        self.dirty_families.clear()
        self.dirty_mentorships.clear()

        max_gen = 1
        births = 0
        for c in citizens:
            if c.progression.generation > max_gen:
                max_gen = c.progression.generation
            if c.progression.generation > 1:
                births += 1
        self.highest_generation_announced = max_gen
        self.total_births_count = births

        max_fam = 0
        for fid in self.families:
            if fid.startswith("fam-"):
                try:
                    max_fam = max(max_fam, int(fid.split("-")[1]))
                except ValueError:
                    pass
        self._next_family_seq = max_fam + 1

    def get_or_create_rel(self, a_id: str, b_id: str, tick: int) -> RelationshipState:
        pair = canonical_pair(a_id, b_id)
        rel = self.relationships.get(pair)
        if rel is None:
            rel = RelationshipState(
                citizen_a_id=pair[0],
                citizen_b_id=pair[1],
                last_interaction_tick=tick,
            )
            self.relationships[pair] = rel
        return rel

    def interact(
        self,
        a: CitizenData,
        b: CitizenData,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        rng: FastRNG,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
    ) -> RelationshipState:
        """Process one deterministic proximity social interaction updating 7 relationship dimensions."""
        pair = canonical_pair(a.id, b.id)
        rel = self.get_or_create_rel(a.id, b.id, tick)
        compat = personality_compatibility(a, b)
        cha_bonus = ((a.attributes.CHA + b.attributes.CHA) - 20) * 0.004

        rel.familiarity = round(clamp01(rel.familiarity + 0.045 + 0.02 * compat), 4)
        if compat >= 0.42:
            rel.friendship = round(clamp01(rel.friendship + (0.03 + 0.04 * compat + cha_bonus)), 4)
            rel.trust = round(clamp01(rel.trust + (0.025 + 0.03 * compat)), 4)
            rel.rivalry = round(clamp01(rel.rivalry - 0.015), 4)
        else:
            rel.rivalry = round(clamp01(rel.rivalry + 0.035 * (1.0 - compat)), 4)
            rel.trust = round(clamp01(rel.trust - 0.01), 4)

        # Respect grows when observing higher-skilled or elder individuals
        if abs(a.level - b.level) >= 1 or a.life_stage == "elderhood" or b.life_stage == "elderhood":
            rel.respect = round(clamp01(rel.respect + 0.025), 4)
        elif compat >= 0.50:
            rel.respect = round(clamp01(rel.respect + 0.012), 4)

        rel.last_interaction_tick = tick
        self.dirty_relationships.add(pair)

        # Adult-only romantic affection & partnership formation (strictly unrelated, species-compatible)
        if (
            a.life_stage == "adulthood"
            and b.life_stage == "adulthood"
            and a.biological_sex != b.biological_sex
            and a.partner_id is None
            and b.partner_id is None
            and rel.familiarity >= 0.20
            and rel.friendship >= 0.20
            and rel.trust >= 0.18
            and not self._is_in_bereavement(a, tick)
            and not self._is_in_bereavement(b, tick)
        ):
            if self.are_species_compatible(a.species_id, b.species_id) and not are_close_relatives(
                a, b, citizen_by_id
            ):
                # Mild cultural familiarity factor: same-species bonds slightly faster while cross-species unions emerge naturally
                cross_factor = 1.0 if a.species_id == b.species_id else 0.82
                rel.affection = round(
                    clamp01(rel.affection + (0.068 * compat + 0.020 * rng.random()) * cross_factor), 4
                )
                if rel.affection >= 0.52 and rel.trust >= 0.38:
                    self._form_partnership(a, b, rel, tick, rng, notifications, global_events, dirty_citizens)

        return rel

    def _form_partnership(
        self,
        a: CitizenData,
        b: CitizenData,
        rel: RelationshipState,
        tick: int,
        rng: FastRNG,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
    ) -> None:
        a.partner_id = b.id
        b.partner_id = a.id
        rel.family_bond = "partner"
        rel.trust = round(clamp01(rel.trust + 0.12), 4)

        # v0.7.1: Establish a distinct household branch for every newly formed partnership
        # while preserving both partners' ancestral mother_id/father_id genealogy links.
        fam_id = f"fam-{self._next_family_seq:04d}"
        self._next_family_seq += 1
        base_name = a.name.split()[0]
        surname = f"House {base_name}"
        self.families[fam_id] = FamilyState(
            id=fam_id,
            surname=surname,
            species_id=a.species_id,
            founded_tick=tick,
            founder_a_id=a.id,
            founder_b_id=b.id,
        )
        self.dirty_families.add(fam_id)

        a.family_id = fam_id
        b.family_id = fam_id
        surname = self.families[fam_id].surname

        msg = f"{a.name} and {b.name} formed a partnership ({surname})."
        a.milestones.insert(0, CitizenPersonalEvent(tick=tick, message=msg))
        b.milestones.insert(0, CitizenPersonalEvent(tick=tick, message=msg))
        dirty_citizens.add(a.id)
        dirty_citizens.add(b.id)

        notifications.append(
            ("FAMILY_FORMATION", f"FAMILY FORMED — {surname}", msg, a.id)
        )
        global_events.append(("FAMILY", msg))

    def handle_partner_death(
        self,
        deceased: CitizenData,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        dirty_citizens: Set[str],
    ) -> bool:
        """
        Clear an invalid active partner reference on the surviving spouse when a partner passes away,
        while preserving the historical relationship, marriage bond ('widowed'), family, and ancestry.
        """
        if not deceased.partner_id:
            return False
        spouse = citizen_by_id.get(deceased.partner_id)
        if spouse is None or spouse.life_status != "alive":
            return False
        changed = False
        if spouse.partner_id == deceased.id:
            spouse.partner_id = None
            spouse.milestones.insert(
                0,
                CitizenPersonalEvent(
                    tick=tick,
                    message=f"Widowed upon the passing of {deceased.name}.",
                ),
            )
            dirty_citizens.add(spouse.id)
            changed = True
        pair = canonical_pair(deceased.id, spouse.id)
        rel = self.relationships.get(pair)
        if rel is not None and rel.family_bond == "partner":
            rel.family_bond = "widowed"
            self.dirty_relationships.add(pair)
            changed = True
        return changed

    def reconcile_dangling_partners(
        self,
        living_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        dirty_citizens: Set[str],
    ) -> int:
        """
        Non-destructive load-time repair: clear active partner_id references on living citizens
        pointing to already-deceased (or missing) partners while preserving historical relationships
        as 'widowed' and keeping all family/genealogy/death records intact.
        """
        repaired = 0
        for c in living_citizens:
            if not c.partner_id:
                continue
            partner = citizen_by_id.get(c.partner_id)
            if partner is None or partner.life_status != "alive":
                old_pid = c.partner_id
                c.partner_id = None
                dirty_citizens.add(c.id)
                pair = canonical_pair(c.id, old_pid)
                rel = self.relationships.get(pair)
                if rel is not None and rel.family_bond == "partner":
                    rel.family_bond = "widowed"
                    self.dirty_relationships.add(pair)
                repaired += 1
        return repaired

    def try_conception(
        self,
        carrier: CitizenData,
        partner: CitizenData,
        tile: TileData,
        citizen_by_id: Dict[str, CitizenData],
        dependent_count: int,
        tick: int,
        rng: FastRNG,
        dirty_citizens: Set[str],
        has_housing: bool = False,
    ) -> bool:
        """
        Evaluate organic reproductive eligibility based on species maturity, fertility window,
        health, food/water readiness, climate safety, relationship strength, housing, and dependents.
        Supports either partner initiating the social interaction (normalizes female as carrier).
        """
        if carrier.biological_sex == "male" and partner.biological_sex == "female":
            carrier, partner = partner, carrier
        if carrier.biological_sex != "female" or partner.biological_sex != "male":
            return False
        if carrier.life_stage != "adulthood" or partner.life_stage != "adulthood":
            return False
        if carrier.pregnancy_ticks_remaining > 0 or carrier.reproduction_cooldown > 0:
            return False

        sp = self.registry.get(carrier.species_id)
        max_dependents = 4 if sp.average_lifespan_years <= 150 else 3
        if dependent_count >= max_dependents:
            return False

        if not self.are_species_compatible(carrier.species_id, partner.species_id):
            return False
        if are_close_relatives(carrier, partner, citizen_by_id):
            return False

        sp_partner = self.registry.get(partner.species_id)
        carrier_age_y = carrier.age_days / float(DAYS_PER_YEAR)
        partner_age_y = partner.age_days / float(DAYS_PER_YEAR)
        if carrier_age_y > sp.fertility_max_years or partner_age_y > sp_partner.adulthood_end_years:
            return False

        # Health, survival & environmental readiness (never forces births during famine/drought/crisis)
        if (
            carrier.health < carrier.max_health * 0.62
            or partner.health < partner.max_health * 0.60
            or carrier.needs.hunger < 0.48
            or carrier.needs.thirst < 0.48
            or carrier.needs.safety < 0.48
        ):
            return False

        # Proximity within 3 tiles (or within 6 tiles when living together in the same settlement)
        max_dist = (
            6
            if (carrier.home_settlement_id and carrier.home_settlement_id == partner.home_settlement_id)
            else 3
        )
        if abs(carrier.x - partner.x) + abs(carrier.y - partner.y) > max_dist:
            return False

        rel = self.relationships.get(canonical_pair(carrier.id, partner.id))
        if rel is None or rel.affection < 0.52 or rel.trust < 0.38:
            return False

        # Natural local carrying capacity, housing stability & existing dependent dampening
        dep_factor = 1.0 / (1.0 + 0.50 * dependent_count)
        env_factor = 0.72 + 0.55 * tile.fertility
        housing_factor = 1.25 if has_housing else 1.0
        chance = sp.base_conception_chance * dep_factor * env_factor * housing_factor

        if rng.random() < chance:
            carrier.pregnancy_ticks_remaining = sp.gestation_ticks
            carrier.pregnancy_partner_id = partner.id
            dirty_citizens.add(carrier.id)
            return True
        return False

    def create_offspring(
        self,
        world_id: str,
        mother: CitizenData,
        father: Optional[CitizenData],
        child_id: str,
        tick: int,
        year: int,
        rng: FastRNG,
        citizen_by_id: Dict[str, CitizenData],
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
    ) -> CitizenData:
        """
        Deterministically create a newborn citizen inheriting biological potential only.
        Never inherits XP, level, learned skills, class, titles, or morality.
        """
        p2 = father if father is not None else mother
        ancestry = blend_ancestry(mother, father)
        heritage_label = compute_heritage_label(ancestry)

        # Primary species_id: dominant ancestry share, or deterministic 50/50 choice between parents
        top_shares = sorted(ancestry.items(), key=lambda kv: (-kv[1], kv[0]))
        if len(top_shares) >= 2 and abs(top_shares[0][1] - top_shares[1][1]) < 0.01:
            child_species_id = mother.species_id if rng.random() < 0.5 else p2.species_id
        else:
            child_species_id = top_shares[0][0] if top_shares else mother.species_id

        cfg = self.registry.get(child_species_id)
        cfg_m = self.registry.get(mother.species_id)
        cfg_f = self.registry.get(p2.species_id)

        # Procedural original name (blends parental species syllables for mixed heritage)
        prefix_pool = list(cfg_m.name_prefixes) + (list(cfg_f.name_prefixes) if cfg_f.id != cfg_m.id else [])
        suffix_pool = list(cfg_m.name_suffixes) + (list(cfg_f.name_suffixes) if cfg_f.id != cfg_m.id else [])
        middle_pool = list(cfg_m.name_middles) + (list(cfg_f.name_middles) if cfg_f.id != cfg_m.id else [])
        prefix = rng.choice(prefix_pool)
        suffix = rng.choice(suffix_pool)
        if rng.random() < 0.35 and middle_pool:
            raw_name = f"{prefix}{rng.choice(middle_pool)}{suffix}"
        else:
            raw_name = f"{prefix}{suffix}"
        child_name = raw_name[0].upper() + raw_name[1:]

        sex = rng.choice(cfg.biological_sexes) if cfg.biological_sexes else "neutral"

        # Genetic inheritance of 8 Base RPG Attributes (parental midpoint + blended species anchor + bounded mutation)
        attr_dict: Dict[str, int] = {}
        for key in ATTRIBUTE_KEYS:
            m_val = getattr(mother.attributes, key)
            f_val = getattr(p2.attributes, key)
            sp_base = 10 + 0.5 * (cfg_m.attribute_modifiers.get(key, 0) + cfg_f.attribute_modifiers.get(key, 0))
            blended = 0.45 * m_val + 0.45 * f_val + 0.10 * sp_base
            mutation = rng.randint(-2, 2)
            attr_dict[key] = max(4, min(20, int(round(blended)) + mutation))
        attributes = CitizenAttributes(**attr_dict)

        # Genetic inheritance of 6 Aptitudes (parental midpoint + bounded mutation + 3% rare talent spark)
        apt_dict: Dict[str, float] = {}
        for key in APTITUDE_KEYS:
            m_a = getattr(mother.aptitudes, key)
            f_a = getattr(p2.aptitudes, key)
            val = (m_a + f_a) * 0.5 + rng.uniform(-0.14, 0.14)
            if rng.random() < 0.03:
                val += 0.18
            apt_dict[key] = round(clamp01(max(0.10, min(0.99, val))), 4)
        aptitudes = CitizenAptitudes(**apt_dict)

        # Genetic inheritance of 10 Latent Elemental Affinities
        affinities: Dict[str, float] = {}
        for elem in ELEMENTAL_AFFINITY_KEYS:
            m_e = mother.progression.elemental_affinities.get(elem, 0.35)
            f_e = p2.progression.elemental_affinities.get(elem, 0.35)
            val = (m_e + f_e) * 0.5 + rng.uniform(-0.15, 0.15)
            affinities[elem] = round(clamp01(val), 3)

        # Lifespan tendency inherited with ±10% individual variation
        avg_parent_life = (
            mother.progression.natural_lifespan_years + p2.progression.natural_lifespan_years
        ) * 0.5
        natural_lifespan = max(20, int(round(avg_parent_life * rng.uniform(0.90, 1.10))))

        # Personality traits: 80% independent individual roll + 20% mild nurture/temperament echo
        def _roll_trait(mt: float, ft: float) -> float:
            return round(clamp01(0.80 * rng.uniform(0.12, 0.94) + 0.10 * mt + 0.10 * ft), 3)

        traits = CitizenTraits(
            curiosity=_roll_trait(mother.traits.curiosity, p2.traits.curiosity),
            sociability=_roll_trait(mother.traits.sociability, p2.traits.sociability),
            diligence=_roll_trait(mother.traits.diligence, p2.traits.diligence),
            caution=_roll_trait(mother.traits.caution, p2.traits.caution),
            ambition=_roll_trait(mother.traits.ambition, p2.traits.ambition),
        )

        # Vitals scaled gently for infancy; max caps match adult potential
        max_health = round(78.0 + attributes.VIT * 3.5 + aptitudes.physical * 12.0, 1)
        max_stamina = round(68.0 + attributes.VIT * 2.5 + attributes.AGI * 1.6 + aptitudes.physical * 10.0, 1)
        max_mana = ManaSystem.calculate_max_mana(cfg, attributes.INT, attributes.WIS, aptitudes.magical)

        generation = max(mother.progression.generation, p2.progression.generation) + 1
        fam_id = mother.family_id or (father.family_id if father else None)
        if fam_id is None:
            fam_id = f"fam-{self._next_family_seq:04d}"
            self._next_family_seq += 1
            self.families[fam_id] = FamilyState(
                id=fam_id,
                surname=f"House {mother.name.split()[0]}",
                species_id=mother.species_id,
                founded_tick=tick,
                founder_a_id=mother.id,
                founder_b_id=father.id if father else None,
            )
            self.dirty_families.add(fam_id)
            mother.family_id = fam_id
            if father:
                father.family_id = fam_id

        child_label = f"{heritage_label} ({cfg.name})" if heritage_label else cfg.name
        child = CitizenData(
            id=child_id,
            world_id=world_id,
            name=child_name,
            species_id=child_species_id,
            biological_sex=sex,
            age_days=0,
            life_stage="infancy",
            x=mother.x,
            y=mother.y,
            health=max_health,
            max_health=max_health,
            mana=round(max_mana * 0.25, 1),
            max_mana=max_mana,
            stamina=max_stamina,
            max_stamina=max_stamina,
            level=1,
            experience=0,
            experience_to_next=100,
            class_designation="Unawakened",
            occupation="Infant",
            life_status="alive",
            current_action="rest",
            decision_reason=f"Newborn {child_label} cared for by {mother.name}.",
            family_id=fam_id,
            mother_id=mother.id,
            father_id=father.id if father else None,
            partner_id=None,
            home_settlement_id=mother.home_settlement_id,
            home_x=mother.home_x,
            home_y=mother.home_y,
            nomadic_preference=round(
                clamp01(0.55 * traits.curiosity + 0.30 * (1.0 - traits.caution) + 0.15 * traits.ambition),
                3,
            ),
            attributes=attributes,
            aptitudes=aptitudes,
            traits=traits,
            needs=CitizenNeeds(hunger=0.95, thirst=0.95, fatigue=0.95, safety=1.0),
            inventory={"food": 0, "water": 0, "timber": 0, "stone": 0, "clay": 0},
            memory=[],
            recent_positions=[[mother.x, mother.y]],
            progression=CitizenProgression(
                titles=[],
                unique_skills=[],
                equipment={"weapon": None, "armor": None, "accessory": None},
                elemental_affinities=affinities,
                natural_lifespan_years=natural_lifespan,
                generation=generation,
                origin_tag=f"Generation {generation} (Born Year {year})",
                ancestry_composition=ancestry,
                heritage_label=heritage_label,
            ),
            milestones=[
                CitizenPersonalEvent(
                    tick=tick,
                    message=f"Born ({child_label}) to {mother.name}"
                    + (f" and {father.name}" if father else "")
                    + f" at ({mother.x}, {mother.y}).",
                )
            ],
            recent_events=[
                CitizenPersonalEvent(
                    tick=tick,
                    message=f"Born in Year {year} as Generation {generation} {child_label}.",
                )
            ],
        )

        # Establish parent-child & sibling bonds
        for parent in (mother, father):
            if parent is not None:
                rel = self.get_or_create_rel(parent.id, child.id, tick)
                rel.family_bond = "parent_child"
                rel.familiarity = 0.85
                rel.trust = 0.88
                rel.friendship = 0.72
                rel.last_interaction_tick = tick
                self.dirty_relationships.add((rel.citizen_a_id, rel.citizen_b_id))
                parent.milestones.insert(
                    0, CitizenPersonalEvent(tick=tick, message=f"Welcomed newborn child {child.name}.")
                )
                self.progression.grant_title(
                    parent, "family_founder", tick, f"Founded lineage with birth of {child.name}", notifications
                )
                dirty_citizens.add(parent.id)

        # Sibling links with existing children of either parent
        for existing in citizen_by_id.values():
            if existing.id == child.id:
                continue
            if (existing.mother_id and existing.mother_id == mother.id) or (
                father is not None and existing.father_id and existing.father_id == father.id
            ):
                srel = self.get_or_create_rel(existing.id, child.id, tick)
                srel.family_bond = "sibling"
                srel.familiarity = max(srel.familiarity, 0.55)
                srel.trust = max(srel.trust, 0.60)
                srel.last_interaction_tick = tick
                self.dirty_relationships.add((srel.citizen_a_id, srel.citizen_b_id))

        # Apply post-birth cooldown scaled to species lifespan
        mother.pregnancy_ticks_remaining = 0
        mother.pregnancy_partner_id = None
        mother.reproduction_cooldown = cfg.reproduction_cooldown_years * DAYS_PER_YEAR
        dirty_citizens.add(mother.id)

        self.total_births_count += 1
        birth_msg = (
            f"New life: {child.name} ({cfg.name}, Gen {generation}) born to {mother.name}"
            + (f" & {father.name}" if father else "")
            + f" at ({child.x}, {child.y})."
        )
        notifications.append(("NEW_LIFE", f"NEW LIFE — {child.name}", birth_msg, child.id))
        global_events.append(("BIRTH", birth_msg))

        if self.total_births_count == 1:
            self.progression.grant_title(
                child, "firstborn", tick, "First child born in the world", notifications
            )

        if generation > self.highest_generation_announced:
            self.highest_generation_announced = generation
            gen_msg = f"Generational milestone: Generation {generation} begins with the birth of {child.name} ({cfg.name})."
            notifications.append(
                ("GENERATIONAL_MILESTONE", f"GENERATION {generation} DAWN", gen_msg, child.id)
            )
            global_events.append(("GENERATION", gen_msg))

        return child

    def conduct_mentorship(
        self,
        mentor: CitizenData,
        student: CitizenData,
        rel: RelationshipState,
        tile: TileData,
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_citizens: Set[str],
    ) -> Optional[str]:
        """
        Transfer practical skill knowledge organically from an experienced mentor to a willing student.
        Never copies identical mastery; strictly bounded below mentor's current skill XP.
        """
        if not mentor.skills:
            return None
        # Find highest skill where mentor is at least Rank D and meaningfully ahead of student
        student_xp_map = {s.skill_id: s.xp for s in student.skills}
        teachable = [
            s
            for s in mentor.skills
            if RANK_INDEX.get(s.rank, 0) >= RANK_INDEX["D"]
            and s.xp > student_xp_map.get(s.skill_id, 0.0) + 25.0
        ]
        if not teachable:
            return None
        teachable.sort(key=lambda s: -s.xp)
        chosen = teachable[0]

        teacher_rank_mult = 1.0 + 0.18 * RANK_INDEX.get(chosen.rank, 0)
        elder_bonus = 1.20 if mentor.life_stage == "elderhood" else 1.0
        env_factor = 0.75 + 0.25 * student.needs.safety
        raw_gain = (
            7.5
            * teacher_rank_mult
            * elder_bonus
            * (0.55 + 0.65 * student.aptitudes.learning)
            * (0.60 + 0.40 * rel.trust)
            * env_factor
        )
        # Never exceed 85% of the mentor's XP through passive mentorship alone
        cap_xp = chosen.xp * 0.85

        self.progression.award_skill_xp(student, chosen.skill_id, raw_gain, tick, notifications, max_xp_cap=cap_xp)
        self.progression.award_skill_xp(student, "learning", 5.0, tick, notifications)
        self.progression.award_experience(student, 6.0, tick, f"studied {chosen.name} under {mentor.name}", notifications)

        self.progression.award_skill_xp(mentor, "teaching", 6.5, tick, notifications)
        self.progression.award_experience(mentor, 5.0, tick, f"mentored {student.name} in {chosen.name}", notifications)

        key = (mentor.id, student.id, chosen.skill_id)
        mstate = self.mentorships.get(key)
        if mstate is None:
            mstate = MentorshipState(
                mentor_id=mentor.id,
                student_id=student.id,
                skill_id=chosen.skill_id,
                sessions_count=1,
                started_tick=tick,
                last_session_tick=tick,
            )
            self.mentorships[key] = mstate
        else:
            mstate.sessions_count += 1
            mstate.last_session_tick = tick
        self.dirty_mentorships.add(key)

        rel.trust = round(clamp01(rel.trust + 0.03), 4)
        rel.respect = round(clamp01(rel.respect + 0.045), 4)
        self.dirty_relationships.add((rel.citizen_a_id, rel.citizen_b_id))

        total_mentor_sessions = sum(
            m.sessions_count for m in self.mentorships.values() if m.mentor_id == mentor.id
        )
        if total_mentor_sessions >= 10:
            self.progression.grant_title(
                mentor,
                "dedicated_mentor",
                tick,
                f"Completed {total_mentor_sessions} mentorship sessions",
                notifications,
            )

        mentor.current_action = "teach"
        mentor.decision_reason = f"Teaching {chosen.name} ({chosen.rank}) to {student.name}."
        student.current_action = "learn"
        student.decision_reason = f"Learning {chosen.name} from mentor {mentor.name}."
        dirty_citizens.add(mentor.id)
        dirty_citizens.add(student.id)
        return chosen.skill_id

    def mentor_session_count(self, citizen_id: str) -> int:
        return sum(1 for m in self.mentorships.values() if m.mentor_id == citizen_id)

    def get_relationships_for(
        self, citizen_id: str, citizen_by_id: Dict[str, CitizenData]
    ) -> List[RelationshipView]:
        views: List[RelationshipView] = []
        for rel in self.relationships.values():
            if rel.citizen_a_id == citizen_id:
                other_id = rel.citizen_b_id
            elif rel.citizen_b_id == citizen_id:
                other_id = rel.citizen_a_id
            else:
                continue
            other = citizen_by_id.get(other_id)
            if other is None:
                continue
            views.append(
                RelationshipView(
                    other_id=other.id,
                    other_name=other.name,
                    other_species_id=other.species_id,
                    other_life_status=other.life_status,
                    familiarity=rel.familiarity,
                    trust=rel.trust,
                    friendship=rel.friendship,
                    respect=rel.respect,
                    affection=rel.affection,
                    rivalry=rel.rivalry,
                    family_bond=rel.family_bond,
                )
            )
        views.sort(key=lambda v: (v.family_bond == "none", -(v.familiarity + v.trust + v.affection)))
        return views[:24]

    def get_family_members_for(
        self, citizen: CitizenData, citizen_by_id: Dict[str, CitizenData]
    ) -> List[FamilyMemberRef]:
        refs: List[FamilyMemberRef] = []
        seen: Set[str] = {citizen.id}

        def _add(cid: Optional[str], relation: str) -> None:
            if not cid or cid in seen:
                return
            other = citizen_by_id.get(cid)
            if other is None:
                return
            seen.add(cid)
            refs.append(
                FamilyMemberRef(
                    id=other.id,
                    name=other.name,
                    species_id=other.species_id,
                    life_stage=other.life_stage,
                    life_status=other.life_status,
                    generation=other.progression.generation,
                    relation=relation,
                )
            )

        _add(citizen.mother_id, "Mother")
        _add(citizen.father_id, "Father")
        _add(citizen.partner_id, "Partner")

        for other in citizen_by_id.values():
            if other.id in seen:
                continue
            if other.mother_id == citizen.id or other.father_id == citizen.id:
                _add(other.id, "Child")
            elif (citizen.mother_id and other.mother_id == citizen.mother_id) or (
                citizen.father_id and other.father_id == citizen.father_id
            ):
                _add(other.id, "Sibling")
        return refs

    def get_mentorships_for(
        self, citizen_id: str, citizen_by_id: Dict[str, CitizenData]
    ) -> List[MentorshipView]:
        out: List[MentorshipView] = []
        for m in self.mentorships.values():
            if m.mentor_id == citizen_id:
                other = citizen_by_id.get(m.student_id)
                if other:
                    sdef = self.progression.skills.get(m.skill_id)
                    out.append(
                        MentorshipView(
                            role="mentor",
                            other_id=other.id,
                            other_name=other.name,
                            skill_id=m.skill_id,
                            skill_name=sdef.name if sdef else m.skill_id,
                            sessions_count=m.sessions_count,
                            started_tick=m.started_tick,
                        )
                    )
            elif m.student_id == citizen_id:
                other = citizen_by_id.get(m.mentor_id)
                if other:
                    sdef = self.progression.skills.get(m.skill_id)
                    out.append(
                        MentorshipView(
                            role="student",
                            other_id=other.id,
                            other_name=other.name,
                            skill_id=m.skill_id,
                            skill_name=sdef.name if sdef else m.skill_id,
                            sessions_count=m.sessions_count,
                            started_tick=m.started_tick,
                        )
                    )
        return out

    def build_family_tree(
        self, root_id: str, citizen_by_id: Dict[str, CitizenData]
    ) -> Optional[FamilyTreeResponse]:
        root = citizen_by_id.get(root_id)
        if root is None:
            return None

        nodes_map: Dict[str, FamilyTreeNode] = {}

        def _add_node(c: Optional[CitizenData], relation: str) -> None:
            if c is None or c.id in nodes_map:
                return
            nodes_map[c.id] = FamilyTreeNode(
                id=c.id,
                name=c.name,
                species_id=c.species_id,
                life_stage=c.life_stage,
                life_status=c.life_status,
                generation=c.progression.generation,
                level=c.level,
                class_designation=c.class_designation,
                mother_id=c.mother_id,
                father_id=c.father_id,
                partner_id=c.partner_id,
                relation_to_root=relation,
                heritage_label=c.progression.heritage_label,
            )

        _add_node(root, "Self")
        if root.partner_id:
            _add_node(citizen_by_id.get(root.partner_id), "Partner")

        # Parents & Grandparents
        for p_label, pid in (("Mother", root.mother_id), ("Father", root.father_id)):
            parent = citizen_by_id.get(pid) if pid else None
            _add_node(parent, p_label)
            if parent:
                if parent.mother_id:
                    _add_node(citizen_by_id.get(parent.mother_id), "Grandmother")
                if parent.father_id:
                    _add_node(citizen_by_id.get(parent.father_id), "Grandfather")

        # Siblings, Children & Grandchildren
        children_ids: Set[str] = set()
        for other in citizen_by_id.values():
            if other.id == root.id:
                continue
            if other.mother_id == root.id or other.father_id == root.id:
                _add_node(other, "Child")
                children_ids.add(other.id)
                if other.partner_id:
                    _add_node(citizen_by_id.get(other.partner_id), "Child's Partner")
            elif (root.mother_id and other.mother_id == root.mother_id) or (
                root.father_id and other.father_id == root.father_id
            ):
                _add_node(other, "Sibling")

        for other in citizen_by_id.values():
            if other.mother_id in children_ids or other.father_id in children_ids:
                _add_node(other, "Grandchild")

        surname = (
            self.families[root.family_id].surname
            if root.family_id and root.family_id in self.families
            else None
        )
        ordered = sorted(nodes_map.values(), key=lambda n: (n.generation, n.relation_to_root, n.id))
        return FamilyTreeResponse(root_id=root.id, family_surname=surname, nodes=ordered)
