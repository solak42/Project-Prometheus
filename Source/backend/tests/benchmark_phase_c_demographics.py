"""Isolated 25-, 50-, and 100-year demographic & cross-species ancestry benchmark for Phase C."""

from __future__ import annotations

import json
import tempfile
import time
from collections import Counter
from pathlib import Path

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import AwakenPopulationRequest
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def snapshot_metrics(eng: SimulationEngine, label: str) -> dict:
    living = list(eng._living_citizens)
    deceased = list(eng._deceased_citizens)
    all_c = living + deceased

    sp_living = Counter(c.species_id for c in living)
    sp_deceased = Counter(c.species_id for c in deceased)
    sp_births = Counter(c.species_id for c in all_c if c.progression.generation > 1)
    sp_old_age = Counter(c.species_id for c in deceased if c.cause_of_death == "old_age")
    sp_other_death = Counter(c.species_id for c in deceased if c.cause_of_death != "old_age")
    ancestry_living = Counter(c.progression.heritage_label for c in living if c.progression.heritage_label)
    ancestry_total = Counter(c.progression.heritage_label for c in all_c if c.progression.heritage_label)

    # Partnerships & cross-species unions
    seen_pairs = set()
    active_same = 0
    active_cross = 0
    for c in living:
        if c.partner_id:
            pair = tuple(sorted((c.id, c.partner_id)))
            if pair not in seen_pairs:
                seen_pairs.add(pair)
                other = eng._citizen_by_id.get(c.partner_id)
                if other and other.life_status == "alive":
                    if other.species_id == c.species_id:
                        active_same += 1
                    else:
                        active_cross += 1

    # Fertile adult counts & widows
    fertile_adults = Counter()
    widowed_repartnered = 0
    for c in living:
        if c.life_stage == "adulthood":
            sp_cfg = eng._species_registry.get(c.species_id)
            if (c.age_days / float(DAYS_PER_YEAR)) <= sp_cfg.fertility_max_years:
                fertile_adults[c.species_id] += 1
        was_widowed = any(m.message.startswith("Widowed upon") for m in c.milestones)
        if was_widowed and c.partner_id is not None:
            widowed_repartnered += 1

    return {
        "checkpoint": label,
        "tick": eng._clock.tick,
        "year": eng._clock.snapshot().year,
        "living_total": len(living),
        "deceased_total": len(deceased),
        "births_total": sum(sp_births.values()),
        "old_age_deaths_total": sum(sp_old_age.values()),
        "other_deaths_total": sum(sp_other_death.values()),
        "active_partnerships_same_species": active_same,
        "active_partnerships_cross_species": active_cross,
        "widowed_repartnered_living": widowed_repartnered,
        "max_generation": max((c.progression.generation for c in all_c), default=1),
        "species_living": dict(sorted(sp_living.items())),
        "species_births": dict(sorted(sp_births.items())),
        "species_old_age_deaths": dict(sorted(sp_old_age.items())),
        "species_other_deaths": dict(sorted(sp_other_death.items())),
        "fertile_adults_living": dict(sorted(fertile_adults.items())),
        "ancestry_living": dict(sorted(ancestry_living.items())),
        "ancestry_total_born": dict(sorted(ancestry_total.items())),
    }


def main() -> None:
    t0 = time.perf_counter()
    results = {}
    with tempfile.TemporaryDirectory(prefix="prom_phase_c_bench_") as td:
        db = Database(Path(td) / "phase_c_bench.db")
        repo = WorldRepository(db)
        eng = SimulationEngine(repo)
        state = eng.create_world(
            "Phase C Demographic Horizon",
            "PHASEC-100Y-S1",
            "high_fantasy_isekai",
            otherworld_enabled=False,
        )
        eng.awaken_population(
            state.world.id,
            population_size=120,
            world_theme="high_fantasy_isekai",
            confirmed=True,
        )
        results["year_0"] = snapshot_metrics(eng, "Year 0 (Founders)")

        checkpoints = [(25 * DAYS_PER_YEAR, "year_25"), (50 * DAYS_PER_YEAR, "year_50"), (100 * DAYS_PER_YEAR, "year_100")]
        for target_tick, key in checkpoints:
            while eng._clock.tick < target_tick:
                eng._advance_single_tick(in_chronicle=True)
            results[key] = snapshot_metrics(eng, key)
            r = results[key]
            print(
                f"[{key}] T{r['tick']} living={r['living_total']} births={r['births_total']} "
                f"old_age={r['old_age_deaths_total']} other_d={r['other_deaths_total']} "
                f"partners=(same:{r['active_partnerships_same_species']}, cross:{r['active_partnerships_cross_species']}) "
                f"max_gen={r['max_generation']}"
            )
            print(f"   species_living : {r['species_living']}")
            print(f"   species_births : {r['species_births']}")
            print(f"   species_old_age: {r['species_old_age_deaths']}")
            print(f"   ancestry_living: {r['ancestry_living']}")

    elapsed = round(time.perf_counter() - t0, 2)
    results["elapsed_sec"] = elapsed
    out_path = Path(r"c:\Projects\Prometheus\backend\tests\phase_c_benchmark_results.json")
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"BENCHMARK_DONE in {elapsed}s -> {out_path}")


if __name__ == "__main__":
    main()
