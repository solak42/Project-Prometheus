"""Multi-seed 1-year survival benchmark & 100/250/500 citizen performance benchmark for v0.3."""

from __future__ import annotations

import tempfile
import time
import tracemalloc
from pathlib import Path

from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def run_survival_benchmark() -> None:
    print("=== MULTI-SEED 1-YEAR (360-TICK) SURVIVAL BENCHMARK (100 BALANCED FOUNDERS) ===")
    seeds = ("PROMETHEUS-001", "GENESIS-VERIFY-01", "MULTI-SEED-001")
    with tempfile.TemporaryDirectory() as tmp:
        for seed in seeds:
            db = Database(db_path=Path(tmp) / f"{seed}.db")
            eng = SimulationEngine(WorldRepository(db))
            w = eng.create_world(name=f"Surv-{seed}", seed=seed, world_theme="high_fantasy_isekai")
            eng.awaken_population(w.world.id, population_size=100, allocation_mode="balanced", confirmed=True)
            t0 = time.perf_counter()
            for _ in range(360):
                eng.control("step")
            dt = time.perf_counter() - t0
            state = eng.get_active_state()
            assert state is not None
            pop = state.population
            print(
                f"  Seed={seed:<18} | Living={pop.living:3d}/100 ({pop.living}%) | "
                f"Deceased={pop.deceased:2d} | Causes={pop.deaths_by_cause} | "
                f"AvgTick={(dt / 360.0) * 1000:.2f}ms"
            )
            print(f"    Species Living: {pop.species_living}")


def run_performance_benchmark() -> None:
    print("\n=== PERFORMANCE BENCHMARK (90 TICKS UNINSTRUMENTED + SQLITE SAVE + MEMORY) ===")
    with tempfile.TemporaryDirectory() as tmp:
        for pop_size in (100, 250, 500):
            db = Database(db_path=Path(tmp) / f"perf_{pop_size}.db")
            eng = SimulationEngine(WorldRepository(db))
            w = eng.create_world(name=f"Perf-{pop_size}", seed="PERF-BENCH-01", world_theme="high_fantasy_isekai")
            eng.awaken_population(w.world.id, population_size=pop_size, allocation_mode="balanced", confirmed=True)

            # Uninstrumented timing for true runtime tick speed
            t0 = time.perf_counter()
            for _ in range(90):
                eng.control("step")
            tick_elapsed = time.perf_counter() - t0

            tsave = time.perf_counter()
            eng.save_world(w.world.id)
            save_ms = (time.perf_counter() - tsave) * 1000.0

            # Measure memory separately over 5 ticks so tracemalloc does not skew tick timing
            tracemalloc.start()
            for _ in range(5):
                eng.control("step")
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            avg_ms = (tick_elapsed / 90.0) * 1000.0
            max_tps = 1000.0 / avg_ms if avg_ms > 0 else 0.0
            print(
                f"  Citizens={pop_size:3d} | AvgTick={avg_ms:6.2f}ms ({max_tps:5.1f} ticks/s) | "
                f"SQLiteSave={save_ms:6.2f}ms | PeakStepAlloc={peak_bytes / (1024 * 1024):5.2f} MB"
            )


if __name__ == "__main__":
    run_survival_benchmark()
    run_performance_benchmark()
