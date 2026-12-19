"""Parallelized isolated v0.9 Otherworld verification & apples-to-apples stability benchmarks.

Runs strictly against temporary isolated copies of the v0.8.0 release backup and fresh
temporary SQLite databases. NEVER touches live c:/Projects/Prometheus/data/prometheus.db.
"""

from __future__ import annotations

import concurrent.futures
import json
import shutil
import tempfile
import time
from pathlib import Path

from app.core.config import DAYS_PER_YEAR
from app.models.schemas import GenerateChronicleRequest
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository

REBORN_WORLD_ID = "d86190d8-0bdb-4832-b36f-0b30582f3b71"
BACKUP_PATH = Path(r"c:\Projects\Prometheus\data\backups\prometheus_v0.8.0_release_20261217T142323Z.db")


def _run_ticks(eng: SimulationEngine, n_ticks: int) -> float:
    t0 = time.perf_counter()
    for _ in range(n_ticks):
        eng._advance_single_tick(in_chronicle=True)
    return time.perf_counter() - t0


def _snapshot(eng: SimulationEngine, start_births: int, start_deaths: int, elapsed: float, ticks: int) -> dict:
    assert eng._active_world is not None
    assert eng._settlement_system is not None and eng._wealth_system is not None
    eng._ensure_sim_hash()
    pop = eng._population_summary
    leg = eng._compute_legends_summary()
    ow = eng._compute_otherworld_summary()
    arc = eng._compute_arcana_summary()
    econ = eng._compute_economy_summary()
    hall = eng.refresh_hall_of_legends(persist=False)
    ledger = eng._settlement_system.ledger
    expected_curr = ledger.currency_minted - ledger.currency_retired
    actual_curr = econ.total_currency_copper
    actual_escrow = sum(q.escrow_copper for q in eng._quests.values() if q.status in ("open", "accepted"))
    expected_escrow = ledger.quest_escrow_deposited - ledger.quest_escrow_paid - ledger.quest_escrow_refunded
    chron = eng.generate_chronicle(
        eng._active_world.id,
        GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=False),
    )
    return {
        "world_name": eng._active_world.name,
        "seed": eng._active_world.seed,
        "world_theme": eng._active_world.world_theme,
        "ecosystems_initialized": eng._active_world.ecosystems_initialized,
        "otherworld_enabled": eng._active_world.otherworld_enabled,
        "observer_mode": eng._active_world.observer_mode,
        "end_tick": eng._clock.tick,
        "end_year": eng._clock.snapshot().year,
        "living": pop.living,
        "deceased_cumulative": pop.deceased,
        "period_births": pop.total_births - start_births,
        "period_deaths": pop.deceased - start_deaths,
        "deaths_by_cause_cumulative": dict(pop.deaths_by_cause),
        "families": pop.active_families,
        "max_generation": pop.max_generation,
        "settlements_active": eng._civic_summary.active_settlements,
        "awakened_mages_living": arc.awakened_living,
        "quests_completed": leg.completed_quests,
        "monsters_defeated": leg.monsters_defeated_total,
        "labyrinth_discovered": leg.labyrinth_discovered,
        "labyrinth_deepest_cleared": leg.labyrinth_deepest_cleared,
        "guardians_defeated": leg.guardians_defeated,
        "otherworlders_living": ow.otherworlders_living,
        "otherworlders_total": ow.otherworlders_total,
        "summoned_total": ow.summoned_total,
        "reincarnated_total": ow.reincarnated_total,
        "transmigrated_total": ow.transmigrated_total,
        "expedition_estates_recovered": ow.expedition_estates_recovered,
        "unclaimed_expedition_estates": ow.unclaimed_expedition_estates,
        "hall_of_legends_entries": len(hall),
        "offline_chronicle_hash": chron.source_fact_hash,
        "observer_interventions": eng._active_world.intervention_count,
        "observer_resources_granted": ledger.observer_resources_granted,
        "total_currency_copper": econ.total_currency_copper,
        "currency_diff": actual_curr - expected_curr,
        "quest_escrow_diff": actual_escrow - expected_escrow,
        "simulation_hash": eng._active_world.simulation_hash,
        "elapsed_s": round(elapsed, 2),
        "avg_ms_per_tick": round((elapsed / max(1, ticks)) * 1000.0, 2),
        "tps": round(ticks / max(0.001, elapsed), 1),
    }


def _worker_horizon(job_name: str) -> tuple[str, dict]:
    with tempfile.TemporaryDirectory(prefix=f"prom_v09_{job_name}_") as tmpdir:
        tmp = Path(tmpdir)
        if job_name == "reborn_25y_control":
            db_p = tmp / "reborn_ctrl.db"
            shutil.copy2(BACKUP_PATH, db_p)
            eng = SimulationEngine(WorldRepository(Database(db_p)))
            eng.load_world(REBORN_WORLD_ID)
            sb, sd = eng._population_summary.total_births, eng._population_summary.deceased
            ticks = 25 * DAYS_PER_YEAR
            el = _run_ticks(eng, ticks)
            res = _snapshot(eng, sb, sd, el, ticks)
        elif job_name == "reborn_25y_legends_otherworld":
            db_p = tmp / "reborn_optin.db"
            shutil.copy2(BACKUP_PATH, db_p)
            eng = SimulationEngine(WorldRepository(Database(db_p)))
            eng.load_world(REBORN_WORLD_ID)
            eng.initialize_legends_ecosystems(REBORN_WORLD_ID, confirmed=True)
            eng.set_otherworld_enabled(REBORN_WORLD_ID, enabled=True, confirmed=True)
            sb, sd = eng._population_summary.total_births, eng._population_summary.deceased
            ticks = 25 * DAYS_PER_YEAR
            el = _run_ticks(eng, ticks)
            res = _snapshot(eng, sb, sd, el, ticks)
        elif job_name == "nat_50y":
            eng = SimulationEngine(WorldRepository(Database(tmp / "nat50.db")))
            st = eng.create_world("Terra Naturalis", seed="NATURAL-BENCH-01", world_theme="natural_civilization")
            eng.awaken_population(st.world.id, 100, "balanced", None, None, True)
            ticks = 50 * DAYS_PER_YEAR
            el = _run_ticks(eng, ticks)
            res = _snapshot(eng, 0, 0, el, ticks)
        elif job_name == "fan_50y_s2":
            eng = SimulationEngine(WorldRepository(Database(tmp / "fan50.db")))
            st = eng.create_world("Aethelis Frontier", seed="ARCANA-BENCH-02", world_theme="high_fantasy_isekai")
            eng.awaken_population(st.world.id, 100, "balanced", None, None, True)
            ticks = 50 * DAYS_PER_YEAR
            el = _run_ticks(eng, ticks)
            res = _snapshot(eng, 0, 0, el, ticks)
        else:
            raise ValueError(job_name)
    return job_name, res


def _run_scaling() -> list[dict]:
    out: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="prom_v09_scale_") as tmpdir:
        tmp = Path(tmpdir)
        for pop in (100, 500, 1000, 2500):
            eng = SimulationEngine(WorldRepository(Database(tmp / f"scale_{pop}.db")))
            st = eng.create_world(f"Scale {pop}", seed=f"SCALE-V08-{pop}", world_theme="high_fantasy_isekai")
            eng.awaken_population(st.world.id, pop, "balanced", None, None, True)
            for _ in range(5):
                eng._advance_single_tick(in_chronicle=True)
            n_ticks = 30 if pop <= 1000 else 15
            el = _run_ticks(eng, n_ticks)
            avg_ms = round((el / n_ticks) * 1000.0, 2)
            tps = round(1000.0 / max(0.01, avg_ms), 1)
            row = {"citizens": pop, "ticks_measured": n_ticks, "avg_tick_ms": avg_ms, "tps": tps}
            print(f"[SCALE {pop}] {avg_ms} ms/tick ({tps} tps)", flush=True)
            out.append(row)
    return out


def main() -> None:
    import sys

    if "--smoke" in sys.argv:
        with tempfile.TemporaryDirectory(prefix="prom_v09_smoke_") as tmpdir:
            eng = SimulationEngine(WorldRepository(Database(Path(tmpdir) / "smoke.db")))
            st = eng.create_world("Smoke", seed="SMOKE-V09", world_theme="high_fantasy_isekai")
            eng.awaken_population(st.world.id, 20, "balanced", None, None, True)
            el = _run_ticks(eng, 10)
            snap = _snapshot(eng, 0, 0, el, 10)
            print("SMOKE OK:", snap["simulation_hash"], "curr_diff:", snap["currency_diff"], "hall:", snap["hall_of_legends_entries"])
        return

    print("Running apples-to-apples scaling benchmarks (100..2500 souls)...", flush=True)
    results: dict = {"version": "0.9.0-rc"}
    results["scaling_v090rc"] = _run_scaling()

    jobs = [
        "reborn_25y_control",
        "reborn_25y_legends_otherworld",
        "nat_50y",
        "fan_50y_s2",
    ]
    print(f"Launching {len(jobs)} isolated long-horizon benchmarks in parallel...", flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_worker_horizon, j) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            name, data = fut.result()
            results[name] = data
            print(
                f"[DONE {name}] living={data['living']} +{data['period_births']}b/-{data['period_deaths']}d "
                f"ow={data['otherworlders_total']}({data['otherworlders_living']} live) "
                f"hall={data['hall_of_legends_entries']} curr_diff={data['currency_diff']} "
                f"esc_diff={data['quest_escrow_diff']} hash={data['simulation_hash'][:12]} "
                f"({data['elapsed_s']}s, {data['avg_ms_per_tick']}ms/t)",
                flush=True,
            )

    out_path = Path(r"c:\Projects\Prometheus\backend\tests\v09_benchmark_results.json")
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved v0.9 benchmark results to {out_path}", flush=True)


if __name__ == "__main__":
    main()
