"""Post-lifespan-fix re-verification of affected v0.9.0-rc benchmarks (FAN-50Y-S2 & Aethelgard Reborn 25y Opt-In).

Updates c:/Projects/Prometheus/backend/tests/v09_benchmark_results.json in place with
post-fix numbers and detailed per-Otherworlder records (species, lifespan, arrival/death tick,
cause of death, ancestry) so we can verify whether the earlier FAN-50Y-S2 deaths were
affected by the lifespan bug. Runs strictly on isolated temp directories.
"""

from __future__ import annotations

import concurrent.futures
import json
import shutil
import tempfile
import time
from pathlib import Path

from app.core.config import DAYS_PER_YEAR, OTHERWORLD_ARRIVAL_COOLDOWN_TICKS
from app.models.schemas import GenerateChronicleRequest
from app.simulation.engine import SimulationEngine
from app.simulation.otherworld import OtherworldSystem
from app.storage.database import Database
from app.storage.repository import WorldRepository

REBORN_WORLD_ID = "d86190d8-0bdb-4832-b36f-0b30582f3b71"
BACKUP_PATH = Path(r"c:\Projects\Prometheus\data\backups\prometheus_v0.8.0_release_20261217T142323Z.db")
OUT_JSON = Path(r"c:\Projects\Prometheus\backend\tests\v09_benchmark_results.json")


def _run_job(job_name: str) -> tuple[str, dict]:
    with tempfile.TemporaryDirectory(prefix=f"prom_v09_refix_{job_name}_") as tmpdir:
        tmp = Path(tmpdir)
        if job_name == "fan_50y_s2":
            eng = SimulationEngine(WorldRepository(Database(tmp / "fan50.db")))
            st = eng.create_world("Aethelis Frontier", seed="ARCANA-BENCH-02", world_theme="high_fantasy_isekai")
            eng.awaken_population(st.world.id, 100, "balanced", None, None, True)
            start_living = 100
            start_births = 0
            start_deaths = 0
            ticks = 50 * DAYS_PER_YEAR
        elif job_name == "reborn_25y_legends_otherworld":
            db_p = tmp / "reborn_optin.db"
            shutil.copy2(BACKUP_PATH, db_p)
            eng = SimulationEngine(WorldRepository(Database(db_p)))
            eng.load_world(REBORN_WORLD_ID)
            eng.initialize_legends_ecosystems(REBORN_WORLD_ID, confirmed=True)
            eng.set_otherworld_enabled(REBORN_WORLD_ID, enabled=True, confirmed=True)
            start_living = eng._population_summary.living
            start_births = eng._population_summary.total_births
            start_deaths = eng._population_summary.deceased
            ticks = 25 * DAYS_PER_YEAR
        else:
            raise ValueError(job_name)

        cap_violations = 0
        max_concurrent_living_ow = 0
        seen_ext_ids: set[str] = set()
        ext_arrival_ticks: list[int] = []

        t0 = time.perf_counter()
        for _ in range(ticks):
            eng._advance_single_tick(in_chronicle=True)
            living_ow = [c for c in eng._living_citizens if c.origin_kind != "native"]
            n_live = len(living_ow)
            if n_live > max_concurrent_living_ow:
                max_concurrent_living_ow = n_live
            for c in living_ow:
                if c.origin_kind in ("summoned", "transmigrated") and c.id not in seen_ext_ids:
                    seen_ext_ids.add(c.id)
                    ext_arrival_ticks.append(eng._clock.tick)
                    cap = OtherworldSystem.max_living_otherworlders(len(eng._living_citizens))
                    if n_live > cap:
                        cap_violations += 1
        elapsed = time.perf_counter() - t0

        assert eng._active_world is not None and eng._settlement_system is not None
        eng._ensure_sim_hash()
        pop = eng._population_summary
        leg = eng._compute_legends_summary()
        ow = eng._compute_otherworld_summary()
        arc = eng._compute_arcana_summary()
        econ = eng._compute_economy_summary()
        hall = eng.refresh_hall_of_legends(persist=False)
        ow_reg = eng.get_otherworlder_registry()
        ledger = eng._settlement_system.ledger

        expected_curr = ledger.currency_minted - ledger.currency_retired
        actual_escrow = sum(q.escrow_copper for q in eng._quests.values() if q.status in ("open", "accepted"))
        expected_escrow = ledger.quest_escrow_deposited - ledger.quest_escrow_paid - ledger.quest_escrow_refunded

        ext_arrival_ticks.sort()
        gaps = [ext_arrival_ticks[i] - ext_arrival_ticks[i - 1] for i in range(1, len(ext_arrival_ticks))]
        min_gap = min(gaps) if gaps else None
        cooldown_violations = sum(1 for g in gaps if g < OTHERWORLD_ARRIVAL_COOLDOWN_TICKS)

        period_births = pop.total_births - start_births
        period_deaths = pop.deceased - start_deaths
        ext_total = ow.summoned_total + ow.transmigrated_total
        pop_exact = (start_living + period_births + ext_total - period_deaths == pop.living)

        chron = eng.generate_chronicle(
            eng._active_world.id,
            GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=False),
        )
        return job_name, {
            "world_name": eng._active_world.name,
            "seed": eng._active_world.seed,
            "world_theme": eng._active_world.world_theme,
            "ecosystems_initialized": eng._active_world.ecosystems_initialized,
            "otherworld_enabled": eng._active_world.otherworld_enabled,
            "observer_mode": eng._active_world.observer_mode,
            "end_tick": eng._clock.tick,
            "end_year": eng._clock.snapshot().year,
            "start_living": start_living,
            "living": pop.living,
            "deceased_cumulative": pop.deceased,
            "period_births": period_births,
            "period_deaths": period_deaths,
            "external_otherworld_arrivals": ext_total,
            "population_accounting_exact": pop_exact,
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
            "max_concurrent_living_ow": max_concurrent_living_ow,
            "cap_violations": cap_violations,
            "external_arrival_ticks": ext_arrival_ticks,
            "min_inter_arrival_ticks": min_gap,
            "cooldown_violations": cooldown_violations,
            "otherworlder_records": [
                {
                    "citizen_id": r.citizen_id,
                    "name": r.name,
                    "species_id": r.species_id,
                    "origin_kind": r.origin_kind,
                    "life_status": r.life_status,
                    "arrival_tick": r.arrival_tick,
                    "death_tick": r.death_tick,
                    "cause_of_death": r.cause_of_death,
                    "natural_lifespan_years": eng._citizen_by_id[r.citizen_id].progression.natural_lifespan_years,
                    "level": r.level,
                    "background_name": r.background_name,
                    "parent_names": r.parent_names,
                    "partner_name": r.partner_name,
                    "children_count": r.children_count,
                    "descendants_count": r.descendants_count,
                }
                for r in ow_reg
            ],
            "expedition_estates_recovered": ow.expedition_estates_recovered,
            "unclaimed_expedition_estates": ow.unclaimed_expedition_estates,
            "hall_of_legends_entries": len(hall),
            "offline_chronicle_hash": chron.source_fact_hash,
            "observer_interventions": eng._active_world.intervention_count,
            "observer_resources_granted": ledger.observer_resources_granted,
            "total_currency_copper": econ.total_currency_copper,
            "currency_diff": econ.total_currency_copper - expected_curr,
            "quest_escrow_diff": actual_escrow - expected_escrow,
            "simulation_hash": eng._active_world.simulation_hash,
            "elapsed_s": round(elapsed, 2),
            "avg_ms_per_tick": round((elapsed / max(1, ticks)) * 1000.0, 2),
            "tps": round(ticks / max(0.001, elapsed), 1),
        }


def main() -> None:
    existing = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    jobs = ["fan_50y_s2", "reborn_25y_legends_otherworld"]
    print(f"Re-running {jobs} post-lifespan-fix in parallel...", flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
        futs = [pool.submit(_run_job, j) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            name, data = fut.result()
            existing[name] = data
            print(
                f"[DONE {name}] living={data['living']} +{data['period_births']}b "
                f"+{data['external_otherworld_arrivals']}ext -{data['period_deaths']}d "
                f"exact={data['population_accounting_exact']} ow={data['otherworlders_total']}({data['otherworlders_living']} live) "
                f"cap_v={data['cap_violations']} cd_v={data['cooldown_violations']} "
                f"curr_diff={data['currency_diff']} esc_diff={data['quest_escrow_diff']} ({data['elapsed_s']}s)",
                flush=True,
            )
            for rec in data["otherworlder_records"]:
                print("   OW:", rec, flush=True)
    OUT_JSON.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    print(f"Updated {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
