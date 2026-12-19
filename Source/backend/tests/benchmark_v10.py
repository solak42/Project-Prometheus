"""Phase F Verification Benchmarks for Project Prometheus v1.0: Worlds Without End.

Runs completely isolated temporary SQLite databases (NEVER touches live data/prometheus.db):
  1. 64x64 v0.9.0 Control Parity: Aethelgard — Reborn (25y / 9,000 ticks, eco=False, ow=False)
  2. 64x64 Multi-seed High Fantasy-Isekai horizons:
       - V10-64-25Y (25y / 9,000 ticks, 120 founders)
       - V10-64-50Y (50y / 18,000 ticks, 120 founders)
       - V10-64-100Y (100y / 36,000 ticks, 120 founders)
  3. 128x128 Populated Regional World: V10-128-10Y (10y / 3,600 ticks, 200 founders)
  4. 256x256 Populated Continental World: V10-256-2Y (2y / 720 ticks, 250 founders)

Reports exact births, deaths, Otherworlder arrivals, settlements, currency conservation,
quests/dungeons (KI-027), awakening rate (KI-023), tick latency, RAM, DB size, and save/load times.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import time
from pathlib import Path

from app.simulation.engine import SimulationEngine, get_process_memory_mb
from app.storage.database import Database
from app.storage.repository import WorldRepository

V090_BACKUP = Path(r"c:\Projects\Prometheus\data\backups\prometheus_v0.9.0_release_20261217T175918Z.db")
REBORN_WORLD_ID = "d86190d8-0bdb-4832-b36f-0b30582f3b71"


def _audit_conservation(eng: SimulationEngine) -> dict:
    assert eng._settlement_system is not None
    ledger = eng._settlement_system.ledger
    minted = int(ledger.currency_minted)
    retired = int(ledger.currency_retired)
    expected = minted - retired

    cit_c = sum(int(c.copper_balance) for c in eng._living_citizens + eng._deceased_citizens)
    fam_c = sum(int(f.treasury_copper) for f in eng._bloodlines_system.families.values()) if eng._bloodlines_system else 0
    sett_c = sum(int(s.treasury_copper) for s in eng._settlement_system.settlements.values())
    gld_c = sum(int(g.treasury_copper) for g in eng._guild_system.guilds.values()) if eng._guild_system else 0
    car_c = eng._trade_system.total_caravan_copper() if eng._trade_system else 0
    est_c = (
        sum(int(e.copper_balance) for e in eng._wealth_system.unclaimed_estates.values() if e.status == "unclaimed")
        if eng._wealth_system
        else 0
    )
    q_c = sum(int(q.escrow_copper) for q in eng._quests.values() if q.status in ("open", "accepted"))
    p_c = sum(int(p.loot_copper) for p in eng._parties.values() if p.status != "disbanded")
    total_held = cit_c + fam_c + sett_c + gld_c + car_c + est_c + q_c + p_c
    return {
        "currency_minted": minted,
        "currency_retired": retired,
        "currency_held": total_held,
        "currency_drift": total_held - expected,
    }


def _collect_metrics(
    eng: SimulationEngine,
    world_id: str,
    db_path: Path,
    label: str,
    ticks_run: int,
    elapsed_s: float,
    start_living: int,
    start_dead: int,
    start_ow: int,
) -> dict:
    t_sv0 = time.perf_counter()
    eng.save_world(world_id)
    save_s = time.perf_counter() - t_sv0

    t_ld0 = time.perf_counter()
    eng_re = SimulationEngine(WorldRepository(Database(db_path)))
    eng_re.load_world(world_id)
    load_s = time.perf_counter() - t_ld0

    all_c = eng._living_citizens + eng._deceased_citizens
    ow_all = [c for c in all_c if c.origin_kind != "native"]
    ow_ext = [c for c in ow_all if c.origin_kind in ("summoned", "transmigrated")]
    ow_reinc = [c for c in ow_all if c.origin_kind == "reincarnated"]
    ow_living = sum(1 for c in eng._living_citizens if c.origin_kind != "native")

    deaths_by_cause: dict[str, int] = {}
    for c in eng._deceased_citizens:
        k = c.cause_of_death or "unknown"
        deaths_by_cause[k] = deaths_by_cause.get(k, 0) + 1

    arc = eng._compute_arcana_summary()
    leg = eng._compute_legends_summary()
    econ = eng._compute_economy_summary()
    civic = eng._compute_civic_summary()
    cons = _audit_conservation(eng)

    assert eng._active_world is not None
    return {
        "label": label,
        "size": f"{eng._active_world.width}x{eng._active_world.height}",
        "ticks_run": ticks_run,
        "end_tick": eng._clock.tick,
        "end_year": eng._clock.snapshot().year,
        "elapsed_s": round(elapsed_s, 2),
        "avg_tick_ms": round((elapsed_s / max(1, ticks_run)) * 1000.0, 2),
        "tps": round(ticks_run / max(0.01, elapsed_s), 1),
        "save_s": round(save_s, 3),
        "load_s": round(load_s, 3),
        "db_mb": round(db_path.stat().st_size / (1024 * 1024), 2),
        "rss_mb": get_process_memory_mb(),
        "start_living": start_living,
        "end_living": len(eng._living_citizens),
        "end_deceased": len(eng._deceased_citizens),
        "period_deaths": len(eng._deceased_citizens) - start_dead,
        "total_births": eng._bloodlines_system.total_births_count if eng._bloodlines_system else 0,
        "otherworlders_total": len(ow_all),
        "otherworlders_living": ow_living,
        "otherworlders_external": len(ow_ext),
        "otherworlders_reincarnated": len(ow_reinc),
        "otherworlders_period_delta": len(ow_all) - start_ow,
        "families": len(eng._bloodlines_system.families) if eng._bloodlines_system else 0,
        "settlements_active": civic.active_settlements,
        "buildings": civic.total_buildings,
        "polities": civic.total_polities,
        "trade_routes": econ.active_trade_routes,
        "awakened_living": arc.awakened_living,
        "awakening_rate_pct": arc.awakening_rate_pct,
        "quests_completed": leg.completed_quests,
        "labyrinth_discovered": leg.labyrinth_discovered,
        "labyrinth_deepest_cleared": leg.labyrinth_deepest_cleared,
        "guardians_defeated": leg.guardians_defeated,
        "deaths_by_cause": deaths_by_cause,
        "conservation": cons,
        "sim_hash": eng._ensure_sim_hash()[:16],
    }


def run_fresh(
    tmp: Path, label: str, seed: str, width: int, pop: int, ticks: int
) -> dict:
    db_path = tmp / f"{label}.db"
    eng = SimulationEngine(WorldRepository(Database(db_path)))
    st = eng.create_world(
        label,
        seed=seed,
        world_theme="high_fantasy_isekai",
        width=width,
        height=width,
        confirmed_large_world=True,
    )
    eng.awaken_population(st.world.id, pop, "balanced", None, None, True)
    t0 = time.perf_counter()
    for _ in range(ticks):
        eng._advance_single_tick(in_chronicle=True)
    elapsed = time.perf_counter() - t0
    res = _collect_metrics(eng, st.world.id, db_path, label, ticks, elapsed, pop, 0, 0)
    print(f"[BENCH {label}] {json.dumps(res)}", flush=True)
    return res


def run_reborn_control(tmp: Path) -> dict:
    db_path = tmp / "reborn_control_25y.db"
    shutil.copy2(V090_BACKUP, db_path)
    eng = SimulationEngine(WorldRepository(Database(db_path)))
    loaded = eng.load_world(REBORN_WORLD_ID)
    assert loaded is not None
    start_liv = len(eng._living_citizens)
    start_dead = len(eng._deceased_citizens)
    start_ow = sum(1 for c in eng._living_citizens + eng._deceased_citizens if c.origin_kind != "native")
    ticks = 9000
    t0 = time.perf_counter()
    for _ in range(ticks):
        eng._advance_single_tick(in_chronicle=True)
    elapsed = time.perf_counter() - t0
    res = _collect_metrics(eng, REBORN_WORLD_ID, db_path, "Reborn-64-25Y-Control", ticks, elapsed, start_liv, start_dead, start_ow)
    print(f"[BENCH Reborn-64-25Y-Control] {json.dumps(res)}", flush=True)
    return res


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory(prefix="prom_v10_bench_") as td:
        tmp = Path(td)
        if V090_BACKUP.exists():
            results.append(run_reborn_control(tmp))
        results.append(run_fresh(tmp, "V10-64-25Y-S1", "V10-64-S1", 64, 120, 9000))
        results.append(run_fresh(tmp, "V10-64-50Y-S2", "V10-64-S2", 64, 120, 18000))
        results.append(run_fresh(tmp, "V10-64-100Y-S3", "V10-64-S3", 64, 120, 36000))
        results.append(run_fresh(tmp, "V10-128-10Y-S1", "V10-128-S1", 128, 200, 3600))
        results.append(run_fresh(tmp, "V10-256-2Y-S1", "V10-256-S1", 256, 250, 720))

    out = Path(r"c:\Projects\Prometheus\backend\tests\v10_benchmark_results.json")
    out.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print(f"[DONE] Saved {len(results)} benchmark records to {out}", flush=True)


if __name__ == "__main__":
    main()
