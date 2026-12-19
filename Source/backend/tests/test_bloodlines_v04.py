"""Automated tests for v0.4 Bloodlines: life stages, 7D relationships, families, reproduction & inheritance."""

from __future__ import annotations

from pathlib import Path

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import SkillEntry, TileData
from app.simulation.bloodlines import (
    BloodlinesSystem,
    are_close_relatives,
    compute_life_stage,
)
from app.simulation.citizens import CitizenSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_species_specific_five_life_stages() -> None:
    registry = get_default_species_registry()
    expected_adulthood = {
        "human": 18,
        "beastfolk": 18,
        "dwarf": 38,
        "dragonkin": 50,
        "elf": 65,
        "demon": 75,
    }
    for sid, adult_y in expected_adulthood.items():
        sp = registry.get(sid)
        assert sp.adolescence_end_years == adult_y
        assert compute_life_stage(0, sp) == "infancy"
        assert compute_life_stage(sp.infancy_end_years * DAYS_PER_YEAR, sp) == "childhood"
        assert compute_life_stage(sp.childhood_end_years * DAYS_PER_YEAR, sp) == "adolescence"
        assert compute_life_stage((adult_y - 1) * DAYS_PER_YEAR, sp) == "adolescence"
        assert compute_life_stage(adult_y * DAYS_PER_YEAR, sp) == "adulthood"
        assert compute_life_stage(sp.adulthood_end_years * DAYS_PER_YEAR, sp) == "elderhood"


def test_close_relative_reproduction_blocking_and_compatibility() -> None:
    registry = get_default_species_registry()
    prog = ProgressionSystem()
    bl = BloodlinesSystem("BLOOD-REL-01", registry, prog)
    cs = CitizenSystem("BLOOD-REL-01", 64, 64, registry, prog, bl)
    gen = generate_world(seed="BLOOD-REL-01")
    founders = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 12, "custom", {"human": 10, "elf": 2})

    # Construct 3-generation family graph explicitly to test every forbidden kinship link
    gp_m = founders[0]
    gp_f = founders[1]
    gp_m.biological_sex = "male"
    gp_f.biological_sex = "female"

    parent_a = founders[2]
    parent_a.mother_id = gp_f.id
    parent_a.father_id = gp_m.id

    aunt_b = founders[3]
    aunt_b.mother_id = gp_f.id
    aunt_b.father_id = gp_m.id

    half_sib = founders[4]
    half_sib.mother_id = gp_f.id
    half_sib.father_id = None

    unrelated_1 = founders[5]
    unrelated_2 = founders[6]

    cousin_1 = founders[7]
    cousin_1.mother_id = parent_a.id
    cousin_1.father_id = unrelated_1.id

    cousin_2 = founders[8]
    cousin_2.mother_id = aunt_b.id
    cousin_2.father_id = unrelated_2.id

    by_id = {c.id: c for c in founders}

    # Blocked kinship pairs
    assert are_close_relatives(gp_f, parent_a, by_id) is True  # Parent-Child
    assert are_close_relatives(parent_a, aunt_b, by_id) is True  # Full Siblings
    assert are_close_relatives(parent_a, half_sib, by_id) is True  # Half-Siblings
    assert are_close_relatives(gp_f, cousin_1, by_id) is True  # Grandparent-Grandchild
    assert are_close_relatives(aunt_b, cousin_1, by_id) is True  # Aunt-Nephew/Niece
    assert are_close_relatives(cousin_1, cousin_2, by_id) is True  # First Cousins

    # Allowed unrelated pair
    assert are_close_relatives(unrelated_1, unrelated_2, by_id) is False
    assert are_close_relatives(gp_m, gp_f, by_id) is False


def test_adult_only_romance_and_same_species_conception_and_genetic_inheritance() -> None:
    registry = get_default_species_registry()
    prog = ProgressionSystem()
    bl = BloodlinesSystem("BLOOD-GEN-01", registry, prog, allow_cross_species=False)
    cs = CitizenSystem("BLOOD-GEN-01", 64, 64, registry, prog, bl)
    gen = generate_world(seed="BLOOD-GEN-01")
    founders = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 6, "custom", {"human": 4, "elf": 2})

    humans = [c for c in founders if c.species_id == "human"]
    mother = humans[0]
    father = humans[1]
    youth = humans[2]
    elf_adult = [c for c in founders if c.species_id == "elf"][0]

    mother.biological_sex = "female"
    father.biological_sex = "male"
    mother.life_stage = "adulthood"
    father.life_stage = "adulthood"
    mother.age_days = 24 * DAYS_PER_YEAR
    father.age_days = 25 * DAYS_PER_YEAR
    father.x, father.y = mother.x, mother.y

    youth.biological_sex = "male"
    youth.age_days = 14 * DAYS_PER_YEAR
    youth.life_stage = "adolescence"

    elf_adult.biological_sex = "male"
    elf_adult.life_stage = "adulthood"

    by_id = {c.id: c for c in founders}
    notifs = []
    events = []
    dirty = set()
    rng = FastRNG(424242)

    # Train parents heavily so we verify learned skills/XP/classes are NEVER inherited
    mother.level = 8
    mother.experience = 450
    mother.class_designation = "Forager"
    mother.skills = [SkillEntry(skill_id="foraging", name="Foraging", xp=800.0, rank="B", rank_label="Expert")]
    father.level = 6
    father.class_designation = "Pathfinder"

    # Youth cannot form romantic affection or partner with an adult
    for t in range(1, 35):
        bl.interact(mother, youth, by_id, t, rng, notifs, events, dirty)
    assert mother.partner_id is None
    assert youth.partner_id is None

    # Cross-species adults remain friends/allies but do not form romantic reproduction partnership in v0.4
    for t in range(36, 70):
        bl.interact(mother, elf_adult, by_id, t, rng, notifs, events, dirty)
    assert mother.partner_id is None

    # Compatible unrelated same-species adults form a partnership & family organically
    for t in range(71, 140):
        bl.interact(mother, father, by_id, t, rng, notifs, events, dirty)
        if mother.partner_id == father.id:
            break
    assert mother.partner_id == father.id
    assert father.partner_id == mother.id
    assert mother.family_id is not None and mother.family_id == father.family_id
    assert mother.family_id in bl.families

    # Ensure healthy conditions for conception
    mother.needs.hunger = 0.95
    mother.needs.thirst = 0.95
    father.needs.hunger = 0.95
    father.needs.thirst = 0.95
    safe_tile = TileData(
        x=10, y=10, biome="plains", elevation=0.5, moisture=0.6, temperature=0.55,
        resource_type="grain", resource_amount=50, freshwater_amount=50, max_freshwater_amount=50,
    )
    conceived = False
    for t in range(150, 500):
        if bl.try_conception(mother, father, safe_tile, by_id, 0, t, rng, dirty):
            conceived = True
            break
    assert conceived is True
    assert mother.pregnancy_ticks_remaining == registry.get("human").gestation_ticks

    # Deliver offspring and validate deterministic genetic inheritance & zero learned-knowledge inheritance
    child = bl.create_offspring(
        world_id="w1",
        mother=mother,
        father=father,
        child_id="soul-0099",
        tick=600,
        year=2,
        rng=FastRNG(99999),
        citizen_by_id=by_id,
        notifications=notifs,
        global_events=events,
        dirty_citizens=dirty,
    )
    by_id[child.id] = child
    assert child.species_id == "human"
    assert child.age_days == 0
    assert child.life_stage == "infancy"
    assert child.mother_id == mother.id
    assert child.father_id == father.id
    assert child.family_id == mother.family_id
    assert child.progression.generation == 2

    # Never inherit learned XP, level, skills, or class!
    assert child.level == 1
    assert child.experience == 0
    assert child.skills == []
    assert child.class_designation == "Unawakened"
    assert any(tr.title_id == "firstborn" for tr in child.titles_earned)
    assert any(tr.title_id == "family_founder" for tr in mother.titles_earned)

    # Inherited attributes & aptitudes are bounded near parental blend (not exact copy)
    assert child.attributes != mother.attributes or child.aptitudes != mother.aptitudes

    # Verify Family Tree builds accurate multi-generation relationships & preserves deceased relatives
    father.life_status = "deceased"
    tree = bl.build_family_tree(child.id, by_id)
    assert tree is not None
    relations = {n.id: n.relation_to_root for n in tree.nodes}
    assert relations[child.id] == "Self"
    assert relations[mother.id] == "Mother"
    assert relations[father.id] == "Father"
    father_node = next(n for n in tree.nodes if n.id == father.id)
    assert father_node.life_status == "deceased"
