"""Version 0.5 scaling (100/500/1000/2500) and multi-seed long-term (1y/10y/25y/50y/100y) benchmarks.

Run unbuffered from backend/:
    .\\.venv\\Scripts\\python.exe -u tests\\benchmark_v05.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
import tracemalloc
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.simulation.engine import SimulationEngine
from app.simulation.progression import RANK_INDEX
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _highest_rank(citizens) -> tuple[str, int]:
    best = "None"
    best_idx = -1
    sss_count = 0
    for c in citizens:
        for s in c.skills:
            idx = RANK_INDEX.get(s.rank, -1)
            if idx > best_idx:
                best_idx = idx
                best = s.rank
            if s.rank == "SSS":
                sss_count += 1
    return best, sss_count


def run_scaling_benchmarks() -> list[dict]:
    print("=== V0.5 SCALING BENCHMARKS (UNINSTRUMENTED TIMING) ===", flush=True)
    results = []
    for pop in (100, 500, 1000, 2500):
        with tempfile.TemporaryDirectory() as td:
            db = Database(db_path=Path(td) / f"scale_{pop}.db")
            eng = SimulationEngine(WorldRepository(db))
            w = eng.create_world(f"Scale-{pop}", f"SCALE-V05-{pop}", "high_fantasy_isekai")
            eng.awaken_population(w.world.id, pop, "balanced", None, None, True)

            # Warmup 60 ticks so social links, settlements & construction emerge realistically
            for _ in range(60):
                eng._advance_single_tick(in_chronicle=True)

            # Uninstrumented timing of 30 ticks
            t0 = time.perf_counter()
            for _ in range(30):
                eng._advance_single_tick(in_chronicle=True)
            elapsed = time.perf_counter() - t0
            avg_ms = (elapsed / 30.0) * 1000.0
            max_tps = 1000.0 / max(0.001, avg_ms)

            # Dirty save latency
            ts0 = time.perf_counter()
            eng.save_world(w.world.id)
            save_ms = (time.perf_counter() - ts0) * 1000.0

            # Brief 1-tick tracemalloc snapshot ONLY AFTER uninstrumented timing
            tracemalloc.start()
            eng._advance_single_tick(in_chronicle=True)
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            st = eng.get_active_state()
            rel_count = len(eng.bloodlines.relationships) if eng.bloodlines else 0
            rec = {
                "population": pop,
                "living": st.population.living,
                "avg_ms_per_tick": round(avg_ms, 2),
                "max_tps": round(max_tps, 1),
                "dirty_save_ms": round(save_ms, 2),
                "active_settlements": st.civic.active_settlements,
                "buildings": st.civic.total_buildings,
                "under_construction": st.civic.under_construction,
                "relationships": rel_count,
                "step_peak_kb": round(peak_bytes / 1024.0, 1),
            }
            results.append(rec)
            print(
                f"  pop={pop:>4} | {rec['avg_ms_per_tick']:>6.2f} ms/tick ({rec['max_tps']:>5.1f} tps) | "
                f"save={rec['dirty_save_ms']:>6.1f} ms | setts={rec['active_settlements']} "
                f"blds={rec['buildings']} rels={rec['relationships']} peak={rec['step_peak_kb']} KB",
                flush=True,
            )
    return results


def run_long_term_experiment(
    label: str, seed: str, founders: int, years: int
) -> dict:
    ticks = years * 360
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / f"exp_{seed}_{years}y.db"
        db = Database(db_path=db_path)
        eng = SimulationEngine(WorldRepository(db))
        w = eng.create_world(label, seed, "high_fantasy_isekai")
        eng.awaken_population(w.world.id, founders, "balanced", None, None, True)

        t0 = time.perf_counter()
        chron_stats = {
            "births": 0,
            "deaths": 0,
            "new_families": 0,
            "class_awakenings": 0,
            "titles_earned": 0,
            "settlements_founded": 0,
            "settlements_abandoned": 0,
            "buildings_constructed": 0,
            "agricultural_harvest_total": 0,
            "shortage_events": 0,
            "leadership_changes": 0,
            "polities_formed": 0,
            "guilds_founded": 0,
            "migrations": 0,
            "highlights": [],
        }
        for step in range(1, ticks + 1):
            eng._advance_single_tick(in_chronicle=True, chronicle_stats=chron_stats)
            if step % 3600 == 0:
                print(
                    f"    [{label}] Year {step // 360}/{years} "
                    f"(living={len(eng._living_citizens)}, setts={eng._civic_summary.active_settlements}, "
                    f"blds={eng._civic_summary.total_buildings}, farms={eng._civic_summary.total_farms}, "
                    f"elapsed={time.perf_counter() - t0:.1f}s)",
                    flush=True,
                )
        eng.save_world(w.world.id)
        elapsed = time.perf_counter() - t0
        db_kb = round(db_path.stat().st_size / 1024.0, 1)

        st = eng.get_active_state()
        all_c = eng._living_citizens + eng._deceased_citizens
        causes = Counter(c.cause_of_death or "unknown" for c in eng._deceased_citizens)
        top_rank, sss_count = _highest_rank(all_c)
        tiers = dict(st.civic.tier_counts)
        govs = dict(st.civic.governance_counts)
        pol_types = dict(st.civic.polity_type_counts)
        ledger = eng.settlements.ledger if eng.settlements else None
        nomad_pct = round(
            (st.civic.nomadic_population / max(1, st.population.living)) * 100.0, 1
        )
        rec = {
            "label": label,
            "seed": seed,
            "founders": founders,
            "years": years,
            "ticks": ticks,
            "elapsed_sec": round(elapsed, 2),
            "avg_tps": round(ticks / max(0.001, elapsed), 1),
            "living": st.population.living,
            "deceased": st.population.deceased,
            "births": st.population.total_births,
            "families": st.population.active_families,
            "max_gen": st.population.max_generation,
            "avg_level": round(st.population.average_level, 2),
            "max_level": st.population.highest_level,
            "top_rank": top_rank,
            "sss_skills": sss_count,
            "settled": st.civic.settled_population,
            "nomadic": st.civic.nomadic_population,
            "nomadic_pct": nomad_pct,
            "active_settlements": st.civic.active_settlements,
            "abandoned_settlements": st.civic.abandoned_settlements,
            "settlements_founded": chron_stats["settlements_founded"],
            "buildings_complete": st.civic.total_buildings,
            "buildings_constructed": chron_stats["buildings_constructed"],
            "farms": st.civic.total_farms,
            "harvest_total": st.civic.total_harvested,
            "shortage_events": chron_stats["shortage_events"],
            "leadership_changes": chron_stats["leadership_changes"],
            "active_polities": st.civic.total_polities,
            "polities_formed": chron_stats["polities_formed"],
            "active_guilds": st.civic.active_guilds,
            "migrations": chron_stats["migrations"],
            "tiers": tiers,
            "governances": govs,
            "polity_types": pol_types,
            "death_causes": dict(causes),
            "db_size_kb": db_kb,
            "ledger_deposited": ledger.deposited_to_reserves if ledger else 0,
            "ledger_withdrawn": ledger.withdrawn_from_reserves if ledger else 0,
            "ledger_spent_const": ledger.spent_on_construction if ledger else 0,
            "ledger_spoiled": ledger.spoiled_food if ledger else 0,
        }
        print(
            f"  DONE {label} ({years}y, {seed}): living={rec['living']} dead={rec['deceased']} "
            f"births=+{rec['births']} fams={rec['families']} maxGen={rec['max_gen']} "
            f"avgLv={rec['avg_level']} maxLv={rec['max_level']} topRank={rec['top_rank']}(SSS:{rec['sss_skills']}) | "
            f"setts={rec['active_settlements']}(ab:{rec['abandoned_settlements']}) settled={rec['settled']} "
            f"nomad={rec['nomadic_pct']}% blds={rec['buildings_complete']} farms={rec['farms']} "
            f"harvest={rec['harvest_total']} pols={rec['active_polities']} guilds={rec['active_guilds']} "
            f"leadChg={rec['leadership_changes']} migs={rec['migrations']} | "
            f"{rec['avg_tps']} tps ({rec['elapsed_sec']}s) db={rec['db_size_kb']} KB",
            flush=True,
        )
        return rec


def main() -> None:
    scaling = run_scaling_benchmarks()
    print("\n=== V0.5 MULTI-SEED LONG-TERM EXPERIMENTS ===", flush=True)
    experiments = [
        run_long_term_experiment("1y Aethelgard Baseline", "AWAKENING-002", 100, 1),
        run_long_term_experiment("1y Kingdoms Frontier", "KINGDOMS-A", 100, 1),
        run_long_term_experiment("10y Aethelgard vs v0.4", "AWAKENING-002", 100, 10),
        run_long_term_experiment("25y Kingdoms Frontier", "KINGDOMS-A", 80, 25),
        run_long_term_experiment("50y Bloodlines vs v0.4", "BLOODLINES-A", 60, 50),
        run_long_term_experiment("100y Century Chronicle", "KINGDOMS-CENTURY", 60, 100),
    ]
    out_path = Path(__file__).resolve().parent / "benchmark_v05_results.json"
    out_path.write_text(
        json.dumps({"scaling": scaling, "experiments": experiments}, indent=2),
        encoding="utf-8",
    )
    print(f"\nSaved full benchmark results to {out_path}", flush=True)


if __name__ == "__main__":
    main()
