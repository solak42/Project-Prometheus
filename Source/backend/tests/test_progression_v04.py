"""Automated tests for v0.4 RPG Progression: XP, Leveling, F-SSS Skills, Classes, Mentorship & Titles."""

from __future__ import annotations

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import SkillEntry
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.citizens import CitizenSystem
from app.simulation.progression import (
    MAX_CITIZEN_LEVEL,
    MAX_LEVELED_ATTRIBUTE,
    ProgressionSystem,
    RANK_INDEX,
    xp_threshold_for_level,
)
from app.simulation.rng import FastRNG
from app.simulation.species import get_default_species_registry
from app.simulation.world_gen import generate_world


def test_registries_load_and_rank_curve_escalates() -> None:
    prog = ProgressionSystem()
    assert len(prog.skills) == 44
    assert len(prog.classes) == 37
    assert len(prog.titles) >= 34

    ranks = [entry["rank"] for entry in prog.ranks]
    assert ranks == ["F", "E", "D", "C", "B", "A", "S", "SS", "SSS"]
    # Escalating XP thresholds for levels
    assert xp_threshold_for_level(1) == 100
    assert xp_threshold_for_level(5) > xp_threshold_for_level(2) * 3
    assert xp_threshold_for_level(20) > xp_threshold_for_level(10) * 2.5


def test_bounded_leveling_skills_and_class_awakening() -> None:
    registry = get_default_species_registry()
    prog = ProgressionSystem()
    cs = CitizenSystem("PROG-TEST-01", 64, 64, registry, prog)
    gen = generate_world(seed="PROG-TEST-01")
    soul = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 1, "custom", {"elf": 1})[0]
    notifs = []

    assert soul.level == 1
    assert soul.class_designation == "Unawakened"

    # Train Foraging and Survival meaningfully -> should reach Rank C/B and awaken Forager class
    for tick in range(1, 90):
        prog.award_skill_xp(soul, "foraging", 10.0, tick, notifs)
        prog.award_skill_xp(soul, "survival", 4.0, tick, notifs)
        prog.award_experience(soul, 12.0, tick, "foraging wild grain", notifs)

    assert soul.level >= 3
    foraging = next(s for s in soul.skills if s.skill_id == "foraging")
    assert RANK_INDEX[foraging.rank] >= RANK_INDEX["C"]

    awakened = prog.evaluate_class_awakening(soul, 95, 0, notifs)
    assert awakened == "Forager"
    assert soul.class_designation == "Forager"
    assert len(soul.class_history) == 1
    assert any(n[0] == "CLASS_AWAKENING" for n in notifs)

    # Verify diminishing returns & strict attribute cap (no unbounded long-lived power inflation)
    for tick in range(100, 1500):
        prog.award_experience(soul, 40.0, tick, "sustained mastery", notifs)
    assert soul.level <= MAX_CITIZEN_LEVEL
    for attr_val in soul.attributes.model_dump().values():
        assert attr_val <= MAX_LEVELED_ATTRIBUTE


def test_mentorship_transfers_knowledge_capped_below_mentor() -> None:
    registry = get_default_species_registry()
    prog = ProgressionSystem()
    bl = BloodlinesSystem("MENTOR-01", registry, prog)
    cs = CitizenSystem("MENTOR-01", 64, 64, registry, prog, bl)
    gen = generate_world(seed="MENTOR-01")
    souls = cs.awaken_founders("w1", gen.tiles, 0, "high_fantasy_isekai", 2, "custom", {"human": 2})

    mentor, student = souls[0], souls[1]
    mentor.skills = [SkillEntry(skill_id="foraging", name="Foraging", xp=360.0, rank="C", rank_label="Competent")]
    student.age_days = 15 * DAYS_PER_YEAR
    student.life_stage = "adolescence"
    student.skills = []

    notifs = []
    dirty = set()
    rel = bl.get_or_create_rel(mentor.id, student.id, 1)
    rel.familiarity = 0.5
    rel.trust = 0.6
    tile = gen.tiles[mentor.y * 64 + mentor.x]

    for t in range(1, 20):
        taught = bl.conduct_mentorship(mentor, student, rel, tile, t, notifs, dirty)
        assert taught == "foraging"

    stu_skill = next(s for s in student.skills if s.skill_id == "foraging")
    men_skill = next(s for s in mentor.skills if s.skill_id == "foraging")
    assert stu_skill.xp > 0.0
    # Student knowledge transfer must NEVER exceed mentor's skill XP
    assert stu_skill.xp < men_skill.xp
    assert any(s.skill_id == "teaching" for s in mentor.skills)
    assert any(s.skill_id == "learning" for s in student.skills)
    assert bl.mentor_session_count(mentor.id) == 1
