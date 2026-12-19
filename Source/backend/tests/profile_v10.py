"""Phase A Baseline & Post-Optimization Profiler for v1.0: Worlds Without End.

Measures real uninstrumented CPU tick latency, process RSS memory, generation time,
SQLite save/load time, DB size, and packed-tile payload size across 64x64, 128x128,
and 256x256 worlds on completely isolated temporary SQLite databases.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

from app.simulation.engine import SimulationEngine, get_process_memory_mb
from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def profile_size(width: int, pop: int, n_ticks: int, tmp: Path) -> dict:
    rss_before = get_process_memory_mb()
    t_gen0 = time.perf_counter()
    gen = generate_world(seed=f"PROF-V10-{width}", width=width, height=width)
    gen_s = time.perf_counter() - t_gen0

    db_path = tmp / f"prof_{width}.db"
    db = Database(db_path)
    repo = WorldRepository(db)
    eng = SimulationEngine(repo)

    t_save0 = time.perf_counter()
    st = eng.create_world(
        f"Prof {width}x{width}",
        seed=f"PROF-V10-{width}",
        world_theme="high_fantasy_isekai",
        width=width,
        height=width,
        confirmed_large_world=True,
    )
    create_s = time.perf_counter() - t_save0

    eng.awaken_population(st.world.id, pop, "balanced", None, None, True)

    # Warmup 5 ticks
    for _ in range(5):
        eng._advance_single_tick(in_chronicle=True)

    # Measure n_ticks completely uninstrumented
    t_tick0 = time.perf_counter()
    for _ in range(n_ticks):
        eng._advance_single_tick(in_chronicle=True)
    tick_total_s = time.perf_counter() - t_tick0
    avg_tick_ms = (tick_total_s / max(1, n_ticks)) * 1000.0

    # Measure full save & reload
    t_sv0 = time.perf_counter()
    eng.save_world(st.world.id)
    save_s = time.perf_counter() - t_sv0

    eng2 = SimulationEngine(WorldRepository(Database(db_path)))
    t_ld0 = time.perf_counter()
    eng2.load_world(st.world.id)
    load_s = time.perf_counter() - t_ld0

    # Compare raw vs packed tiles payload size
    packed = eng2.get_packed_tiles()
    packed_kb = round(len(packed.model_dump_json().encode("utf-8")) / 1024.0, 1) if packed else 0.0
    raw_snap = eng2.get_active_tiles_snapshot()
    raw_kb = round(len(raw_snap.model_dump_json().encode("utf-8")) / 1024.0, 1) if raw_snap else 0.0

    perf = eng2._get_performance_telemetry()
    rss_after = get_process_memory_mb()
    db_mb = db_path.stat().st_size / (1024 * 1024)

    return {
        "size": f"{width}x{width}",
        "tiles": width * width,
        "citizens": pop,
        "gen_s": round(gen_s, 3),
        "create_db_s": round(create_s, 3),
        "avg_tick_ms": round(avg_tick_ms, 2),
        "tps": round(1000.0 / max(0.01, avg_tick_ms), 1),
        "save_s": round(save_s, 3),
        "load_s": round(load_s, 3),
        "db_mb": round(db_mb, 2),
        "raw_tiles_kb": raw_kb,
        "packed_tiles_kb": packed_kb,
        "rss_before_mb": rss_before,
        "rss_after_mb": rss_after,
        "recommended_max_speed": perf.recommended_max_speed,
        "hardware_tier": perf.hardware_tier,
        "world_hash": gen.world_hash[:16],
    }


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "optimized"
    rows = []
    with tempfile.TemporaryDirectory(prefix="prom_v10_prof_") as td:
        tmp = Path(td)
        for w, pop, nt in ((64, 200, 45), (128, 300, 30), (256, 400, 15)):
            r = profile_size(w, pop, nt, tmp)
            print(f"[{label.upper()} {w}x{w}] {json.dumps(r)}", flush=True)
            rows.append(r)
    out = Path(rf"c:\Projects\Prometheus\backend\tests\v10_profile_{label}.json")
    out.write_text(json.dumps({"label": label, "results": rows}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
