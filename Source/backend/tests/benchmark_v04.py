"""Performance scaling & multi-year generational benchmark suite for Project Prometheus v0.4."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import tracemalloc

from app.core.config import DAYS_PER_YEAR
from app.simulation.bloodlines import compute_life_stage
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def run_scaling_benchmarks() -> None:
    print("=" * 78)
    print("1. POPULATION SCALING BENCHMARKS (v0.4 Phase A Optimizations)")
    print("=" * 78)
    sizes = [500, 1000, 2500, 5000]
    with tempfile.TemporaryDirectory() as tmp:
        last_ms = 0.0
        for pop in sizes:
            db_path = Path(tmp) / f"scale_{pop}.db"
            db = Database(db_path=db_path)
            eng = SimulationEngine(WorldRepository(db))
            world = eng.create_world(f"Scale {pop}", seed=f"SCALE-{pop}", world_theme="high_fantasy_isekai")

            t_aw = time.perf_counter()
            eng.awaken_population(world.world.id, pop, "balanced", confirmed=True)
            aw_ms = (time.perf_counter() - t_aw) * 1000.0

            # Warmup 3 ticks
            for _ in range(3):
                eng._advance_single_tick(in_chronicle=True)

            # Measure uninstrumented speed cleanly (NO tracemalloc active!)
            n_ticks = 25 if pop <= 2500 else 15
            t0 = time.perf_counter()
            for _ in range(n_ticks):
                eng._advance_single_tick(in_chronicle=True)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            avg_ms = elapsed_ms / n_ticks
            max_tps = 1000.0 / avg_ms if avg_ms > 0 else 0.0
            last_ms = avg_ms

            t_save = time.perf_counter()
            eng._flush_persistence(log_event=False, force_full=False)
            dirty_save_ms = (time.perf_counter() - t_save) * 1000.0

            # Separate brief peak memory probe
            tracemalloc.start()
            eng._advance_single_tick(in_chronicle=True)
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            db_kb = os.path.getsize(db_path) / 1024.0
            print(
                f"Pop={pop:5d} | avg={avg_ms:6.2f} ms/tick | max={max_tps:6.1f} tps | "
                f"dirty_save={dirty_save_ms:5.1f} ms | awaken={aw_ms:6.1f} ms | "
                f"peak_mem={peak_bytes / (1024*1024):5.1f} MB | db={db_kb:6.0f} KB"
            )

        # Optional safe 10,000 citizen probe only if 5,000 ran comfortably below 250 ms/tick
        if last_ms < 250.0:
            pop = 10000
            db_path = Path(tmp) / f"scale_{pop}.db"
            db = Database(db_path=db_path)
            eng = SimulationEngine(WorldRepository(db))
            world = eng.create_world("Scale 10000", seed="SCALE-10000", world_theme="high_fantasy_isekai")
            # Awaken via engine helper (temporarily invoke citizen_system directly above UI cap of 5000)
            t_aw = time.perf_counter()
            assert eng._citizen_system is not None and eng._bloodlines_system is not None
            founders = eng._citizen_system.awaken_founders(
                world.world.id, eng._active_tiles, 0, "high_fantasy_isekai", pop, "balanced"
            )
            eng._partition_citizens(founders)
            eng._bloodlines_system.reset_stores([], [], [], founders)
            eng._citizen_system.sync_next_soul_seq(founders)
            eng._citizen_system.spatial.rebuild((c.id, c.x, c.y) for c in eng._living_citizens)
            aw_ms = (time.perf_counter() - t_aw) * 1000.0

            for _ in range(2):
                eng._advance_single_tick(in_chronicle=True)
            t0 = time.perf_counter()
            for _ in range(10):
                eng._advance_single_tick(in_chronicle=True)
            avg_ms = ((time.perf_counter() - t0) * 1000.0) / 10.0
            max_tps = 1000.0 / avg_ms if avg_ms > 0 else 0.0
            tracemalloc.start()
            eng._advance_single_tick(in_chronicle=True)
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            print(
                f"Pop={pop:5d} | avg={avg_ms:6.2f} ms/tick | max={max_tps:6.1f} tps | "
                f"awaken={aw_ms:6.1f} ms | peak_mem={peak_bytes / (1024*1024):5.1f} MB [OPTIONAL PROBE]"
            )


def run_generational_experiment(seed: str, founders_count: int, years: int, label: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / f"gen_{seed}_{years}y.db"
        db = Database(db_path=db_path)
        eng = SimulationEngine(WorldRepository(db))
        world = eng.create_world(label, seed=seed, world_theme="high_fantasy_isekai")
        eng.awaken_population(world.world.id, founders_count, "balanced", confirmed=True)
        start_db_kb = os.path.getsize(db_path) / 1024.0

        total_ticks = years * DAYS_PER_YEAR
        t0 = time.perf_counter()
        for _ in range(total_ticks):
            eng._advance_single_tick(in_chronicle=True)
        elapsed = time.perf_counter() - t0
        eng._flush_persistence(log_event=False, force_full=False)
        end_db_kb = os.path.getsize(db_path) / 1024.0

        st = eng.get_active_state()
        assert st is not None
        p = st.population
        cl = st.climate
        tps = total_ticks / max(0.001, elapsed)
        print(
            f"[{label}] seed={seed} | {years}y ({total_ticks}t) in {elapsed:.2f}s ({tps:.0f} tps) | "
            f"living={p.living}, dead={p.deceased}, births={p.total_births}, families={p.active_families}, "
            f"maxGen={p.max_generation}, avgLv={p.average_level}, maxLv={p.highest_level}, "
            f"topRank={p.highest_skill_rank} | food={cl.renewable_ratio*100:.1f}%, fw={cl.freshwater_total} | "
            f"DB: {start_db_kb:.0f}->{end_db_kb:.0f} KB"
        )
        print(f"   species_living={p.species_living} | classes={p.class_counts} | deaths={p.deaths_by_cause}")


def run_controlled_long_lived_fixture() -> None:
    """Explicitly labeled controlled fixture testing Elf/Dwarf/Dragonkin/Demon maturation & Gen 2+ emergence."""
    print("=" * 78)
    print("3. CONTROLLED LONG-LIVED SPECIES FIXTURE (Accelerated Fertility/Proximity Test)")
    print("=" * 78)
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "long_lived.db"
        db = Database(db_path=db_path)
        eng = SimulationEngine(WorldRepository(db))
        world = eng.create_world("LongLived Fixture", seed="LONGLIVED-FIX-01", world_theme="high_fantasy_isekai")
        eng.awaken_population(
            world.world.id,
            40,
            "custom",
            species_weights={"elf": 10, "dwarf": 10, "dragonkin": 10, "demon": 10},
            confirmed=True,
        )
        # Cluster each species into fertile prime-adulthood pairs on a lush tile to test multi-gen flow
        lush = next(
            t for t in eng._active_tiles if t.biome in ("plains", "forest") and t.freshwater_amount > 0
        )
        by_sp: dict[str, list] = {}
        for c in eng._living_citizens:
            by_sp.setdefault(c.species_id, []).append(c)
        for sid, members in by_sp.items():
            cfg = eng.species_registry.get(sid)
            for idx, c in enumerate(members):
                c.biological_sex = "female" if idx % 2 == 0 else "male"
                c.age_days = (cfg.adolescence_end_years + 5) * DAYS_PER_YEAR
                c.life_stage = compute_life_stage(c.age_days, cfg)
                c.x, c.y = lush.x, lush.y
                c.inventory = {"food": 5, "water": 5}

        t0 = time.perf_counter()
        for _ in range(10 * DAYS_PER_YEAR):
            eng._advance_single_tick(in_chronicle=True)
        elapsed = time.perf_counter() - t0
        st = eng.get_active_state()
        assert st is not None
        p = st.population
        print(
            f"[CONTROLLED FIXTURE 10y] in {elapsed:.2f}s | living={p.living}, births={p.total_births}, "
            f"families={p.active_families}, maxGen={p.max_generation}, life_stages={p.life_stage_counts}"
        )
        print(f"   species_living={p.species_living} | classes={p.class_counts} | topRank={p.highest_skill_rank}")


if __name__ == "__main__":
    run_scaling_benchmarks()
    print("=" * 78)
    print("2. MULTI-SEED GENERATIONAL SIMULATIONS (Normal Unmodified Simulation Rules)")
    print("=" * 78)
    run_generational_experiment("AWAKENING-002", 100, 1, "1-Year Normal (Aethelgard Seed)")
    run_generational_experiment("BLOODLINES-A", 100, 1, "1-Year Normal (Seed A)")
    run_generational_experiment("BLOODLINES-B", 100, 1, "1-Year Normal (Seed B)")
    run_generational_experiment("AWAKENING-002", 100, 10, "10-Year Normal (Aethelgard Seed)")
    run_generational_experiment("BLOODLINES-A", 100, 10, "10-Year Normal (Seed A)")
    run_generational_experiment("BLOODLINES-A", 60, 50, "50-Year Multi-Gen Normal (Seed A)")
    run_controlled_long_lived_fixture()
