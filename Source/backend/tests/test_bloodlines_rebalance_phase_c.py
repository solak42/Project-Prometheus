"""Phase C — Population & Bloodline Rebalancing + Cross-Species Ancestry regression tests."""

from __future__ import annotations

from pathlib import Path
import tempfile

from app.core.config import DAYS_PER_YEAR, SPECIES_REGISTRY_PATH
from app.models.schemas import (
    AwakenPopulationRequest,
    CitizenAptitudes,
    CitizenAttributes,
    CitizenData,
    CitizenNeeds,
    CitizenPersonalEvent,
    CitizenProgression,
    CitizenTraits,
    TileData,
)
from app.simulation.bloodlines import (
    BloodlinesSystem,
    are_close_relatives,
    blend_ancestry,
    compute_heritage_label,
)
from app.simulation.engine import SimulationEngine
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG
from app.simulation.species import SpeciesRegistry
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _make_adult(
    cid: str,
    name: str,
    species_id: str,
    sex: str,
    age_years: int = 25,
    lifespan: int = 80,
    x: int = 10,
    y: int = 10,
    mother_id: str | None = None,
    father_id: str | None = None,
    ancestry: dict | None = None,
) -> CitizenData:
    return CitizenData(
        id=cid,
        world_id="w-test",
        name=name,
        species_id=species_id,
        biological_sex=sex,
        age_days=age_years * DAYS_PER_YEAR,
        life_stage="adulthood",
        x=x,
        y=y,
        health=100.0,
        max_health=100.0,
        mana=40.0,
        max_mana=40.0,
        stamina=100.0,
        max_stamina=100.0,
        level=1,
        experience=0,
        experience_to_next=100,
        class_designation="Unawakened",
        occupation="Forager",
        life_status="alive",
        current_action="socialize",
        decision_reason="Test",
        mother_id=mother_id,
        father_id=father_id,
        attributes=CitizenAttributes(STR=10, DEX=10, VIT=10, INT=10, AGI=10, WIS=10, CHA=12, LUK=10),
        aptitudes=CitizenAptitudes(physical=0.5, magical=0.5, crafting=0.5, learning=0.5, social=0.6, survival=0.6),
        traits=CitizenTraits(curiosity=0.5, sociability=0.75, diligence=0.6, caution=0.5, ambition=0.4),
        needs=CitizenNeeds(hunger=0.85, thirst=0.85, fatigue=0.85, safety=0.9),
        progression=CitizenProgression(
            natural_lifespan_years=lifespan,
            generation=1,
            ancestry_composition=ancestry or {},
        ),
    )


def _make_tile(x: int = 10, y: int = 10) -> TileData:
    return TileData(
        x=x,
        y=y,
        biome="plains",
        elevation=0.45,
        moisture=0.55,
        temperature=0.55,
        aridity=0.25,
        fertility=0.75,
        mana_concentration=0.4,
        mana_reserve=10.0,
        max_mana_reserve=10.0,
        water_kind="land",
        freshwater_amount=5.0,
        max_freshwater_amount=5.0,
        resource_type="grain",
        resource_amount=20,
        max_resource_amount=20,
        seasonal_condition="temperate",
    )


def test_cross_species_heritage_labels_and_toggle() -> None:
    reg = SpeciesRegistry(SPECIES_REGISTRY_PATH)
    prog = ProgressionSystem()
    bl = BloodlinesSystem("SEED-C", reg, prog, allow_cross_species=True)

    assert bl.are_species_compatible("human", "elf") is True
    assert bl.are_species_compatible("human", "beastfolk") is True
    assert bl.are_species_compatible("elf", "beastfolk") is True
    assert bl.are_species_compatible("human", "dwarf") is True
    assert bl.are_species_compatible("human", "dragonkin") is True
    assert bl.are_species_compatible("human", "demon") is True
    assert bl.are_species_compatible("dwarf", "demon") is False

    # Optional disable toggle cleanly restores same-species-only behavior
    bl_strict = BloodlinesSystem("SEED-C", reg, prog, allow_cross_species=False)
    assert bl_strict.are_species_compatible("human", "elf") is False
    assert bl_strict.are_species_compatible("human", "human") is True

    h = _make_adult("c1", "Alen", "human", "female", 24, 80)
    e = _make_adult("c2", "Aelira", "elf", "male", 120, 800)
    b = _make_adult("c3", "Kaelen", "beastfolk", "male", 26, 120)

    anc_he = blend_ancestry(h, e)
    assert anc_he == {"elf": 0.5, "human": 0.5}
    assert compute_heritage_label(anc_he) == "Half-Elf"

    anc_hb = blend_ancestry(h, b)
    assert compute_heritage_label(anc_hb) == "Half-Beastfolk"

    anc_eb = blend_ancestry(e, b)
    assert compute_heritage_label(anc_eb) == "Sylvan-Beastfolk"

    # Blended offspring inherits intermediate lifespan & recognizable Half-Elf label
    c_map = {h.id: h, e.id: e}
    notifs = []
    evts = []
    dirty = set()
    child = bl.create_offspring("w-test", h, e, "c-child-1", 500, 2, FastRNG(42), c_map, notifs, evts, dirty)
    assert child.progression.heritage_label == "Half-Elf"
    assert child.progression.ancestry_composition == {"elf": 0.5, "human": 0.5}
    assert 350 <= child.progression.natural_lifespan_years <= 500
    assert child.species_id in ("human", "elf")

    # Family tree includes heritage_label
    c_map[child.id] = child
    tree = bl.build_family_tree(child.id, c_map)
    assert tree is not None
    child_node = next(n for n in tree.nodes if n.id == child.id)
    assert child_node.heritage_label == "Half-Elf"


def test_close_relatives_blocked_and_widow_repartnering() -> None:
    reg = SpeciesRegistry(SPECIES_REGISTRY_PATH)
    prog = ProgressionSystem()
    bl = BloodlinesSystem("SEED-W", reg, prog, allow_cross_species=True)

    # Close relatives (cross-species half-siblings sharing mother) must remain blocked
    mom = _make_adult("c-mom", "Lina", "human", "female", 40, 80)
    sib_a = _make_adult("c-sa", "Mira", "human", "female", 22, 80, mother_id=mom.id)
    sib_b = _make_adult("c-sb", "Thal", "elf", "male", 70, 440, mother_id=mom.id)
    cmap = {mom.id: mom, sib_a.id: sib_a, sib_b.id: sib_b}
    assert are_close_relatives(sib_a, sib_b, cmap) is True

    # Widow bereavement pause (90 ticks) then natural re-partnering eligibility
    widow = _make_adult("c-w1", "Serra", "human", "female", 28, 80)
    suitor = _make_adult("c-s1", "Kael", "beastfolk", "male", 28, 120)
    widow.milestones.insert(0, CitizenPersonalEvent(tick=100, message="Widowed upon the passing of Corin."))
    cmap2 = {widow.id: widow, suitor.id: suitor}
    rng = FastRNG(77)
    notifs, evts, dirty = [], [], set()

    # During 90-tick bereavement (tick 140), affection does not grow
    for t in range(110, 145):
        bl.interact(widow, suitor, cmap2, t, rng, notifs, evts, dirty)
    rel = bl.get_or_create_rel(widow.id, suitor.id, 145)
    assert rel.affection == 0.0
    assert widow.partner_id is None

    # After 90-tick bereavement (tick >= 195), widowed adult can naturally form a new partnership
    for t in range(195, 225):
        bl.interact(widow, suitor, cmap2, t, rng, notifs, evts, dirty)
        if widow.partner_id is not None:
            break
    assert widow.partner_id == suitor.id
    assert suitor.partner_id == widow.id

    # Male-initiated try_conception works cleanly (normalizes female carrier)
    tile = _make_tile()
    conceived = False
    for t in range(230, 600):
        if bl.try_conception(suitor, widow, tile, cmap2, 0, t, FastRNG(t), dirty, has_housing=True):
            conceived = True
            break
    assert conceived is True
    assert widow.pregnancy_ticks_remaining > 0
    assert widow.pregnancy_partner_id == suitor.id


def test_determinism_preserved_after_phase_c_rebalance() -> None:
    """Identical seed + identical steps produce identical simulation hashes."""
    hashes = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "det.db")
            repo = WorldRepository(db)
            eng = SimulationEngine(repo)
            state = eng.create_world("PhaseC Det", "PHASEC-DET-1", "high_fantasy_isekai", otherworld_enabled=False)
            eng.awaken_population(
                state.world.id,
                population_size=60,
                world_theme="high_fantasy_isekai",
                confirmed=True,
            )
            for _t in range(120):
                eng._advance_single_tick(in_chronicle=True)
            hashes.append(eng.get_active_state().world.simulation_hash)
    assert hashes[0] == hashes[1]
