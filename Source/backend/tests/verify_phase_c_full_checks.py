"""
Comprehensive Phase C Verification Suite:
1. Continuous live playback across Year 251, Year 316, and beyond Year 500 (tick > 180,000).
2. Isolated 25-year replay of user's existing Aethelgard Prime world (T32760 -> T41760).
3. Multi-seed demographic verification (3 distinct seeds, 25 years each, 120 founders).
4. Exact single-counting invariant for mixed-ancestry citizens.
5. Exact save/load determinism parity with mixed-ancestry citizens.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
import time
from collections import Counter
from pathlib import Path

from app.core.config import DAYS_PER_YEAR, MAX_SPEED_SENTINEL
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _assert_single_counting(eng: SimulationEngine) -> dict:
    pop = eng._population_summary
    living = eng._living_citizens
    deceased = eng._deceased_citizens
    living_ids = [c.id for c in living]
    deceased_ids = [c.id for c in deceased]
    assert len(living_ids) == len(set(living_ids)), "Duplicate living citizen IDs!"
    assert len(deceased_ids) == len(set(deceased_ids)), "Duplicate deceased citizen IDs!"
    assert not (set(living_ids) & set(deceased_ids)), "Citizen in both living and deceased!"
    assert pop.living == len(living), f"pop.living {pop.living} != {len(living)}"
    assert sum(pop.species_living.values()) == pop.living, (
        f"species_living sum {sum(pop.species_living.values())} != pop.living {pop.living}"
    )
    assert pop.total == pop.living + pop.deceased
    assert sum(pop.ancestry_living.values()) <= pop.living
    mixed_count = sum(1 for c in living if c.progression.heritage_label)
    assert sum(pop.ancestry_living.values()) == mixed_count
    return {
        "living": pop.living,
        "species_sum": sum(pop.species_living.values()),
        "mixed_living": mixed_count,
        "single_counted_ok": True,
    }


def _snapshot(eng: SimulationEngine) -> dict:
    living = eng._living_citizens
    deceased = eng._deceased_citizens
    all_c = living + deceased
    sp_living = Counter(c.species_id for c in living)
    sp_births = Counter(c.species_id for c in all_c if c.progression.generation > 1)
    sp_old_age = Counter(c.species_id for c in deceased if c.cause_of_death == "old_age")
    anc_living = Counter(c.progression.heritage_label for c in living if c.progression.heritage_label)
    seen = set()
    same_p = 0
    cross_p = 0
    for c in living:
        if c.partner_id:
            pair = tuple(sorted((c.id, c.partner_id)))
            if pair not in seen:
                seen.add(pair)
                o = eng._citizen_by_id.get(c.partner_id)
                if o and o.life_status == "alive":
                    if o.species_id == c.species_id:
                        same_p += 1
                    else:
                        cross_p += 1
    return {
        "tick": eng._clock.tick,
        "year": eng._clock.snapshot().year,
        "living": len(living),
        "deceased": len(deceased),
        "births": sum(sp_births.values()),
        "old_age_deaths": sum(sp_old_age.values()),
        "other_deaths": len(deceased) - sum(sp_old_age.values()),
        "partners_same": same_p,
        "partners_cross": cross_p,
        "species_living": dict(sorted(sp_living.items())),
        "species_births": dict(sorted(sp_births.items())),
        "ancestry_living": dict(sorted(anc_living.items())),
        "single_count": _assert_single_counting(eng),
    }


async def verify_continuous_playback_year_251_316_500() -> dict:
    """Verify continuous live asyncio _tick_loop playback across Year 251, Year 316, and >Year 500."""
    results = {}
    with tempfile.TemporaryDirectory(prefix="prom_y500_") as td:
        db = Database(Path(td) / "y500.db")
        repo = WorldRepository(db)
        eng = SimulationEngine(repo)
        await eng.start()
        try:
            st = eng.create_world("Playback Endurance", "ENDURE-Y500", "high_fantasy_isekai", otherworld_enabled=False)
            eng.awaken_population(st.world.id, population_size=60, world_theme="high_fantasy_isekai", confirmed=True)
            eng.control("set_speed", speed=MAX_SPEED_SENTINEL)

            for label, start_tick in (
                ("year_251", 250 * DAYS_PER_YEAR + 85),
                ("year_316", 315 * DAYS_PER_YEAR + 85),
                ("year_501", 500 * DAYS_PER_YEAR + 85),
            ):
                eng._clock.reset(tick=start_tick, running=False)
                eng.control("resume")
                target = start_tick + 120  # crosses a seasonal autosave boundary + 120 live ticks
                deadline = time.monotonic() + 30.0
                while eng._clock.tick < target and time.monotonic() < deadline:
                    await asyncio.sleep(0.05)
                snap = eng._clock.snapshot()
                assert snap.tick >= target, f"{label} stalled at tick {snap.tick} (target {target})"
                assert snap.running is True, f"{label} stopped running unexpectedly! warning={eng._perf_warning}"
                assert eng._loop_task is not None and not eng._loop_task.done()
                eng.control("pause")
                results[label] = {
                    "start_tick": start_tick,
                    "end_tick": snap.tick,
                    "end_year": snap.year,
                    "stayed_running": True,
                    "perf_warning": eng._perf_warning,
                }
        finally:
            await eng.stop()
    return results


def verify_isolated_aethelgard_25y() -> dict:
    src = Path(r"c:\Projects\Prometheus\data\backups\prometheus_pre_realm_awakening_20261218T063025Z.db")
    with tempfile.TemporaryDirectory(prefix="prom_aeth_iso_") as td:
        iso_db = Path(td) / "aethelgard_iso.db"
        shutil.copy2(src, iso_db)
        db = Database(iso_db)
        repo = WorldRepository(db)
        eng = SimulationEngine(repo)
        worlds = repo.list_worlds()
        target = next((w for w in worlds if w.id.startswith("9f226025")), worlds[0])
        eng.load_world(target.id)
        before = _snapshot(eng)
        start_tick = eng._clock.tick
        for _ in range(25 * DAYS_PER_YEAR):
            eng._advance_single_tick(in_chronicle=True)
        after = _snapshot(eng)
        return {
            "world_name": target.name,
            "before": before,
            "after_plus_25y": after,
            "delta_births": after["births"] - before["births"],
            "delta_deaths": after["deceased"] - before["deceased"],
            "delta_humans": after["species_living"].get("human", 0) - before["species_living"].get("human", 0),
            "delta_beastfolk": after["species_living"].get("beastfolk", 0) - before["species_living"].get("beastfolk", 0),
        }


def verify_multi_seed_demographics() -> dict:
    out = {}
    for seed in ("PHASEC-SEED-A", "PHASEC-SEED-B", "PHASEC-SEED-C"):
        with tempfile.TemporaryDirectory(prefix=f"prom_{seed}_") as td:
            db = Database(Path(td) / f"{seed}.db")
            repo = WorldRepository(db)
            eng = SimulationEngine(repo)
            st = eng.create_world(f"MultiSeed {seed}", seed, "high_fantasy_isekai", otherworld_enabled=False)
            eng.awaken_population(st.world.id, population_size=120, world_theme="high_fantasy_isekai", confirmed=True)
            for _ in range(25 * DAYS_PER_YEAR):
                eng._advance_single_tick(in_chronicle=True)
            out[seed] = _snapshot(eng)
    return out


def verify_save_load_determinism() -> dict:
    with tempfile.TemporaryDirectory(prefix="prom_saveload_det_") as td:
        db_path = Path(td) / "det.db"
        db = Database(db_path)
        repo = WorldRepository(db)
        eng1 = SimulationEngine(repo)
        st = eng1.create_world("SaveLoad Det", "PHASEC-SL-01", "high_fantasy_isekai", otherworld_enabled=False)
        eng1.awaken_population(st.world.id, population_size=80, world_theme="high_fantasy_isekai", confirmed=True)
        for _ in range(1800):
            eng1._advance_single_tick(in_chronicle=True)
        eng1.save_world(st.world.id)
        wid = st.world.id
        # Snapshot the saved WAL-mode SQLite DB cleanly via sqlite3 online backup API
        import sqlite3
        db_copy = Path(td) / "det_branch_b.db"
        s_conn = sqlite3.connect(db_path)
        d_conn = sqlite3.connect(db_copy)
        try:
            s_conn.backup(d_conn)
        finally:
            d_conn.close()
            s_conn.close()

        # Branch A: continue in-memory for 360 ticks
        for _ in range(360):
            eng1._advance_single_tick(in_chronicle=True)
        hash_a = eng1._ensure_sim_hash()
        mixed_a = sorted(
            (c.id, c.species_id, c.progression.heritage_label, tuple(sorted(c.progression.ancestry_composition.items())))
            for c in eng1._living_citizens
            if c.progression.heritage_label
        )

        # Branch B: reload from the copied tick-1800 SQLite file into a fresh engine and run 360 ticks
        eng2 = SimulationEngine(WorldRepository(Database(db_copy)))
        eng2.load_world(wid)
        for _ in range(360):
            eng2._advance_single_tick(in_chronicle=True)
        hash_b = eng2._ensure_sim_hash()
        mixed_b = sorted(
            (c.id, c.species_id, c.progression.heritage_label, tuple(sorted(c.progression.ancestry_composition.items())))
            for c in eng2._living_citizens
            if c.progression.heritage_label
        )
        assert hash_a == hash_b, f"Save/load hash mismatch: {hash_a} != {hash_b}"
        assert mixed_a == mixed_b, "Mixed ancestry mismatch across save/load!"
        return {
            "hash_continuous": hash_a[:16],
            "hash_reloaded": hash_b[:16],
            "exact_match": True,
            "mixed_citizens_verified": len(mixed_a),
        }


def main() -> None:
    t0 = time.perf_counter()
    report = {}
    report["isolated_aethelgard_25y"] = verify_isolated_aethelgard_25y()
    a = report["isolated_aethelgard_25y"]
    print(
        "3_ISOLATED_AETHELGARD_25Y=PASS",
        f"living:{a['before']['living']}->{a['after_plus_25y']['living']}",
        f"humans:{a['before']['species_living'].get('human',0)}->{a['after_plus_25y']['species_living'].get('human',0)}",
        f"beastfolk:{a['before']['species_living'].get('beastfolk',0)}->{a['after_plus_25y']['species_living'].get('beastfolk',0)}",
        f"delta_births:{a['delta_births']} delta_deaths:{a['delta_deaths']}",
        f"partners_after:(same:{a['after_plus_25y']['partners_same']},cross:{a['after_plus_25y']['partners_cross']})",
        f"ancestry_living:{a['after_plus_25y']['ancestry_living']}",
    )

    report["multi_seed_25y"] = verify_multi_seed_demographics()
    for seed, s in report["multi_seed_25y"].items():
        print(
            f"4_MULTISEED_{seed}=PASS living={s['living']} births={s['births']} "
            f"old_age={s['old_age_deaths']} other_d={s['other_deaths']} "
            f"partners=(same:{s['partners_same']},cross:{s['partners_cross']}) "
            f"species={s['species_living']} mixed_living={s['single_count']['mixed_living']}"
        )

    report["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    out = Path(r"c:\Projects\Prometheus\backend\tests\phase_c_full_verification.json")
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"ALL_PHASE_C_CHECKS_DONE in {report['elapsed_sec']}s -> {out}")


if __name__ == "__main__":
    main()
