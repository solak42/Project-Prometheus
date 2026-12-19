"""Phase A Baseline & Post-Optimization Profiler for Project Prometheus v1.0.1 — System Awakening.

Runs 100% on isolated temporary SQLite databases (NEVER touches live data/prometheus.db).
Measures:
  - Uninstrumented tick latency (64x64, 128x128, 256x256)
  - 5-year (1,800 ticks) Chronicle Mode duration & TPS on 64x64
  - Steady-state /map-frame JSON payload size (bytes) vs full /map-frame & /tiles-packed
  - WebSocket clock_update payload size (bytes)
  - Full save, dirty incremental save, load, and SQLite events/search latency
  - Live Windows process RSS memory (MB)
  - 64x64 simulation_hash for exact v1.0.0 vs v1.0.1 determinism parity verification
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

from app.simulation.engine import SimulationEngine, get_process_memory_mb
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _bench_world(tmp: Path, width: int, pop: int, n_ticks: int, run_chronicle_years: int = 0) -> dict:
    db_path = tmp / f"prof101_{width}.db"
    db = Database(db_path)
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world(
        f"Prof101 {width}x{width}",
        seed=f"V101-PROF-{width}",
        world_theme="high_fantasy_isekai",
        width=width,
        height=width,
        confirmed_large_world=True,
    )
    wid = st.world.id
    eng.awaken_population(wid, pop, "balanced", None, None, True)

    # Warmup 5 ticks
    for _ in range(5):
        eng._advance_single_tick(in_chronicle=False)

    # Measure n_ticks uninstrumented (live mode)
    t0 = time.perf_counter()
    for _ in range(n_ticks):
        eng._advance_single_tick(in_chronicle=False)
    live_s = time.perf_counter() - t0
    avg_tick_ms = (live_s / max(1, n_ticks)) * 1000.0
    sim_hash_after_live = eng._ensure_sim_hash()

    # Measure /map-frame payload (full vs delta if supported)
    t_mf0 = time.perf_counter()
    full_frame = eng.get_compact_map_frame(include_tiles=False)
    full_frame_ms = (time.perf_counter() - t_mf0) * 1000.0
    full_frame_kb = round(len(full_frame.model_dump_json().encode("utf-8")) / 1024.0, 2) if full_frame else 0.0

    # Try revision-gated delta frame (v1.0.1+) if supported, else same as full_frame
    delta_frame_kb = full_frame_kb
    delta_frame_ms = full_frame_ms
    if hasattr(eng, "get_compact_map_frame_delta") and full_frame is not None:
        rev_civic = getattr(eng, "_rev_civic", 0)
        rev_econ = getattr(eng, "_rev_economy", 0)
        rev_hist = getattr(eng, "_rev_history", 0)
        rev_events = getattr(eng, "_rev_events", 0)
        rev_threat = getattr(eng, "_rev_threat", 0)
        t_df0 = time.perf_counter()
        delta_dict = eng.get_compact_map_frame_delta(
            since_civic_rev=rev_civic,
            since_economy_rev=rev_econ,
            since_history_rev=rev_hist,
            since_events_rev=rev_events,
            since_threat_rev=rev_threat,
        )
        delta_frame_ms = (time.perf_counter() - t_df0) * 1000.0
        delta_frame_kb = round(len(json.dumps(delta_dict).encode("utf-8")) / 1024.0, 2)

    # Measure packed tiles payload
    packed = eng.get_packed_tiles()
    packed_kb = round(len(packed.model_dump_json().encode("utf-8")) / 1024.0, 2) if packed else 0.0

    # Measure WS clock_update payload
    ws_payload = {
        "type": "clock_update",
        "world_id": eng.active_world_id,
        "clock": eng.get_clock_state().model_dump(),
        "climate": eng.get_climate_telemetry().model_dump(),
        "population": eng.get_population_summary().model_dump(),
        "civic": eng.get_civic_summary().model_dump(),
        "economy": eng.get_economy_summary().model_dump(),
        "arcana": eng.get_arcana_summary().model_dump(),
        "legends": eng.get_legends_summary().model_dump(),
        "autosave": eng.get_autosave_status().model_dump(),
        "performance": eng.get_performance_telemetry().model_dump(),
        "chronicle": eng.get_chronicle_status().model_dump(),
        "season_changed": False,
        "new_notifications": [],
    }
    ws_kb = round(len(json.dumps(ws_payload).encode("utf-8")) / 1024.0, 2)

    # Measure dirty incremental save vs full save vs reload
    t_ds0 = time.perf_counter()
    eng._flush_persistence(log_event=False, force_full=False)
    dirty_save_ms = (time.perf_counter() - t_ds0) * 1000.0

    t_fs0 = time.perf_counter()
    eng.save_world(wid)
    full_save_ms = (time.perf_counter() - t_fs0) * 1000.0

    eng2 = SimulationEngine(WorldRepository(Database(db_path)))
    t_ld0 = time.perf_counter()
    eng2.load_world(wid)
    load_ms = (time.perf_counter() - t_ld0) * 1000.0

    # Measure event search latency
    t_es0 = time.perf_counter()
    ev_res = eng2.search_events(query="awakened", limit=50)
    event_search_ms = (time.perf_counter() - t_es0) * 1000.0

    # Optional Chronicle Mode benchmark (pure in_chronicle=True)
    chronicle_s = None
    chronicle_tps = None
    chronicle_hash = None
    if run_chronicle_years > 0:
        c_ticks = run_chronicle_years * 360
        t_c0 = time.perf_counter()
        for _ in range(c_ticks):
            eng._advance_single_tick(in_chronicle=True)
        chronicle_s = round(time.perf_counter() - t_c0, 2)
        chronicle_tps = round(c_ticks / max(0.01, chronicle_s), 1)
        chronicle_hash = eng._ensure_sim_hash()[:16]

    return {
        "size": f"{width}x{width}",
        "citizens": pop,
        "live_ticks": n_ticks,
        "avg_tick_ms": round(avg_tick_ms, 2),
        "tps": round(1000.0 / max(0.01, avg_tick_ms), 1),
        "sim_hash_live": sim_hash_after_live[:16],
        "map_frame_full_kb": full_frame_kb,
        "map_frame_full_ms": round(full_frame_ms, 2),
        "map_frame_delta_kb": delta_frame_kb,
        "map_frame_delta_ms": round(delta_frame_ms, 2),
        "tiles_packed_kb": packed_kb,
        "ws_clock_kb": ws_kb,
        "dirty_save_ms": round(dirty_save_ms, 1),
        "full_save_ms": round(full_save_ms, 1),
        "load_ms": round(load_ms, 1),
        "event_search_ms": round(event_search_ms, 2),
        "event_search_hits": ev_res.total,
        "rss_mb": get_process_memory_mb(),
        "db_mb": round(db_path.stat().st_size / (1024 * 1024), 2),
        "chronicle_years": run_chronicle_years,
        "chronicle_s": chronicle_s,
        "chronicle_tps": chronicle_tps,
        "chronicle_hash": chronicle_hash,
    }


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    rows = []
    with tempfile.TemporaryDirectory(prefix=f"prom_v101_{label}_") as td:
        tmp = Path(td)
        for w, pop, nt, cy in ((64, 200, 60, 5), (128, 300, 30, 0), (256, 400, 15, 0)):
            r = _bench_world(tmp, w, pop, nt, run_chronicle_years=cy)
            print(f"[{label.upper()} {w}x{w}] {json.dumps(r)}", flush=True)
            rows.append(r)
    out = Path(rf"c:\Projects\Prometheus\backend\tests\v101_profile_{label}.json")
    out.write_text(json.dumps({"label": label, "results": rows}, indent=2), encoding="utf-8")
    print(f"[SAVED] {out}", flush=True)


if __name__ == "__main__":
    main()
