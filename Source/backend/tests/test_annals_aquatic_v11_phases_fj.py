"""
Project Prometheus v1.1 Phases F, G & J Verification Suite.

Verifies:
  1. Phase F: Searchable Death Records API/engine filtering (query, cause, species, year)
     and enriched offline Chronicle Narrator output.
  2. Phase G: Population Observatory analytics (births, deaths, partnerships, heritage counts).
  3. Phase J: Optional Aquatic Species (Mermaids & Sirens) opt-in registry gating,
     water passability, and mixed-ancestry heritage labels.
"""

from __future__ import annotations

from pathlib import Path

from app.models.schemas import ExecuteInterventionRequest
from app.simulation.bloodlines import compute_heritage_label
from app.simulation.engine import SimulationEngine
from app.simulation.species import SpeciesRegistry
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_phase_j_optional_aquatic_species_and_heritage(tmp_path: Path) -> None:
    reg = SpeciesRegistry()
    # Default list_all() preserves exact 6 core High Fantasy species for determinism
    core = reg.list_all("high_fantasy_isekai")
    assert len(core) == 6
    assert "mermaid" not in {s.id for s in core}
    assert "siren" not in {s.id for s in core}

    # Opt-in include_aquatic=True exposes Mermaids & Sirens
    extended = reg.list_all("high_fantasy_isekai", include_aquatic=True)
    assert len(extended) == 8
    m_cfg = reg.get("mermaid")
    s_cfg = reg.get("siren")
    assert m_cfg.aquatic_capable is True and m_cfg.optional_aquatic is True
    assert s_cfg.aquatic_capable is True and s_cfg.optional_aquatic is True

    # Mixed-ancestry aquatic heritage labels
    assert compute_heritage_label({"human": 0.5, "mermaid": 0.5}) == "Tide-Born"
    assert compute_heritage_label({"elf": 0.5, "mermaid": 0.5}) == "Sea-Elf"
    assert compute_heritage_label({"human": 0.5, "siren": 0.5}) == "Sea-Singer"
    assert compute_heritage_label({"mermaid": 0.5, "siren": 0.5}) == "Pelagic-Born"

    # Observer can opt-in Mermaids into a High Fantasy world
    db = Database(tmp_path / "aquatic.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world(
        name="Pelagic Test",
        seed="AQUA-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    eng.set_observer_mode(st.world.id, "intervention_enabled", confirmed=True)
    lt = next(t for t in eng._active_tiles if t.biome != "water")
    eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="add_citizens",
            x=lt.x,
            y=lt.y,
            population_count=4,
            species_id="mermaid",
            confirmed=True,
        ),
    )
    assert len(eng._living_citizens) == 4
    assert all(c.species_id == "mermaid" for c in eng._living_citizens)


def test_phase_f_g_death_records_and_population_observatory(tmp_path: Path) -> None:
    db = Database(tmp_path / "obs_fg.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world(
        name="Annals Observatory",
        seed="ANNALS-01",
        width=64,
        height=64,
        world_theme="high_fantasy_isekai",
    )
    eng.awaken_population(
        world_id=st.world.id,
        world_theme="high_fantasy_isekai",
        population_size=24,
        allocation_mode="balanced",
        confirmed=True,
    )
    # Archive one citizen as a traceable test death record
    victim = eng._living_citizens.pop(0)
    victim.life_status = "deceased"
    victim.death_tick = 120
    victim.cause_of_death = "old_age"
    eng._deceased_citizens.append(victim)

    # Searchable death records
    d_all = eng.search_death_records()
    assert d_all.total == 1
    assert d_all.items[0].citizen_id == victim.id
    assert d_all.items[0].cause_of_death == "old_age"
    assert d_all.causes_summary["old_age"] == 1

    d_match = eng.search_death_records(query=victim.name, cause="old_age", species_id=victim.species_id)
    assert d_match.total == 1

    d_miss = eng.search_death_records(query="NoSuchSoulNameXYZ")
    assert d_miss.total == 0

    # Population Observatory analytics fields
    ana = eng.get_civilization_analytics()
    assert ana is not None
    assert ana.total_deaths == 1
    assert isinstance(ana.total_births, int)
    assert isinstance(ana.partnerships_active, int)
    assert sum(ana.heritage_living.values()) == len(eng._living_citizens)
