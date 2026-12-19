"""
Version 0.7 — Arcana Scaling & Long-Horizon (10y / 25y / 50y / 100y) Benchmark Harness.
Runs strictly on temporary SQLite databases — never touches data/prometheus.db or saved worlds.
"""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def run_scaling_benchmarks() -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for pop in (100, 500, 1000, 2500):
        ticks = 60 if pop <= 1000 else 30
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / f"scale_{pop}.db")
            eng = SimulationEngine(WorldRepository(db))
            w = eng.create_world(f"Scale-{pop}", f"SCALE-V07-{pop}", "high_fantasy_isekai")
            eng.awaken_population(w.world.id, pop, "balanced", None, None, True)
            # Warmup 5 ticks
            for _ in range(5):
                eng._advance_single_tick(in_chronicle=True)
            t0 = time.perf_counter()
            for _ in range(ticks):
                eng._advance_single_tick(in_chronicle=True)
            dt = time.perf_counter() - t0
            ms_per_tick = (dt * 1000.0) / ticks
            tps = ticks / max(1e-6, dt)
            row = {
                "population": pop,
                "ticks": ticks,
                "avg_ms_per_tick": round(ms_per_tick, 2),
                "max_tps": round(tps, 1),
                "living_end": len(eng._living_citizens),
            }
            print(f"[SCALING] pop={pop:4d} | {row['avg_ms_per_tick']:6.2f} ms/tick | {row['max_tps']:6.1f} TPS", flush=True)
            results.append(row)
    return results


def run_horizon(
    label: str,
    seed: str,
    theme: str,
    founders: int,
    years: int,
    checkpoints: List[int],
) -> Dict[str, Any]:
    total_ticks = years * 360
    cp_set = {y * 360: y for y in checkpoints}
    snaps: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / f"bench_{label}.db")
        eng = SimulationEngine(WorldRepository(db))
        w = eng.create_world(label, seed, theme)  # type: ignore[arg-type]
        eng.awaken_population(w.world.id, founders, "balanced", None, None, True)

        t0 = time.perf_counter()
        for tick in range(1, total_ticks + 1):
            eng._advance_single_tick(in_chronicle=True)
            if tick in cp_set or tick == total_ticks:
                yr = cp_set.get(tick, years)
                elapsed = time.perf_counter() - t0
                arc = eng.get_arcana_summary()
                eco = eng.get_economy_summary()
                civ = eng.get_civic_summary()
                pop = eng.get_population_summary()
                ledger = eng._settlement_system.ledger if eng._settlement_system else None

                # Verify strict non-negativity invariants
                neg_mana = sum(1 for t in eng._active_tiles if (t.mana_reserve or 0.0) < -1e-6)
                neg_cit_mp = sum(1 for c in eng._living_citizens if c.mana < -1e-6)
                divine_cnt = sum(1 for it in (eng._crafting_system.items.values() if eng._crafting_system else ()) if it.rarity == "divine")
                snap = {
                    "year": yr,
                    "tick": tick,
                    "elapsed_s": round(elapsed, 2),
                    "avg_ms_tick": round((elapsed * 1000.0) / tick, 2),
                    "living": pop.living,
                    "deceased": pop.deceased,
                    "births": pop.total_births,
                    "max_gen": pop.max_generation,
                    "highest_level": pop.highest_level,
                    "highest_skill_rank": pop.highest_skill_rank,
                    "active_settlements": civ.active_settlements,
                    "abandoned_settlements": civ.abandoned_settlements,
                    "buildings": civ.total_buildings,
                    "polities": civ.total_polities,
                    "guilds": civ.active_guilds,
                    "awakened_living": arc.awakened_living,
                    "awakening_rate_pct": arc.awakening_rate_pct,
                    "disciplines_active": len(arc.discipline_counts),
                    "discipline_counts": arc.discipline_counts,
                    "spells_discovered": arc.spells_discovered_count,
                    "spells_known_total": arc.total_spells_known,
                    "spells_cast": arc.total_spells_cast,
                    "unique_skills": arc.unique_skills_count,
                    "enchanted_items": arc.enchanted_items_count,
                    "legendary_items": arc.legendary_items_count,
                    "mythic_items": arc.mythic_items_count,
                    "divine_items": divine_cnt,
                    "heirlooms": arc.heirloom_items_count,
                    "sci_techs": arc.scientific_techs_discovered,
                    "arcane_techs": arc.arcane_techs_discovered,
                    "academies": arc.arcane_academies_count,
                    "arcane_guilds": arc.arcane_guilds_count,
                    "magitech_active": arc.magitech_devices_active,
                    "magitech_dormant": arc.magitech_devices_dormant,
                    "crystal_charge": arc.total_mana_crystal_charge,
                    "tile_mana_ratio": arc.mean_tile_mana_reserve_ratio,
                    "lost_discoveries": arc.lost_discoveries_count,
                    "total_currency": eco.total_currency_copper,
                    "currency_minted": eco.currency_minted_total,
                    "items_total": eco.total_items,
                    "trade_routes": eco.active_trade_routes,
                    "trade_tx": eco.total_trade_transactions,
                    "neg_mana_tiles": neg_mana,
                    "neg_citizen_mp": neg_cit_mp,
                    "mana_drawn_tiles": round(ledger.mana_drawn_from_tiles, 1) if ledger else 0.0,
                    "mana_spent_cast": round(ledger.mana_spent_casting, 1) if ledger else 0.0,
                    "mana_spent_ench": round(ledger.mana_spent_enchanting, 1) if ledger else 0.0,
                    "mana_spent_mgt": round(ledger.mana_spent_magitech, 1) if ledger else 0.0,
                }
                print(
                    f"[{label} Y{yr:3d}] living={pop.living:4d} dead={pop.deceased:4d} gen={pop.max_generation} "
                    f"setts={civ.active_settlements:2d} awk={arc.awakened_living:3d}({arc.awakening_rate_pct:4.1f}%) "
                    f"disc={len(arc.discipline_counts)} spDisc={arc.spells_discovered_count:2d} spCast={arc.total_spells_cast:5d} "
                    f"uniq={arc.unique_skills_count} ench={arc.enchanted_items_count} leg={arc.legendary_items_count} "
                    f"sciT={arc.scientific_techs_discovered:2d} arcT={arc.arcane_techs_discovered} mgt={arc.magitech_devices_active}/{arc.magitech_devices_dormant} "
                    f"coin={eco.total_currency_copper}c items={eco.total_items} {snap['avg_ms_tick']:.2f}ms/t",
                    flush=True,
                )
                snaps.append(snap)
    return {"label": label, "seed": seed, "theme": theme, "founders": founders, "years": years, "snapshots": snaps}


def main() -> None:
    report: Dict[str, Any] = {}
    report["scaling"] = run_scaling_benchmarks()
    report["natural_25y"] = run_horizon("NAT-25Y", "NATURAL-BENCH-01", "natural_civilization", 100, 25, [1, 10, 25])
    report["fantasy_50y_seed2"] = run_horizon("FAN-50Y-S2", "ARCANA-BENCH-02", "high_fantasy_isekai", 100, 50, [1, 10, 25, 50])
    report["fantasy_100y_seed1"] = run_horizon("FAN-100Y-S1", "ARCANA-BENCH-01", "high_fantasy_isekai", 100, 100, [1, 10, 25, 50, 100])

    out_path = Path(__file__).resolve().parent / "v07_benchmark_results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved benchmark report to {out_path}", flush=True)


if __name__ == "__main__":
    main()
