"""
Project Prometheus v0.6 Prosperity — Performance Scaling & Long-Term Economic Benchmarks.

Measures:
  1. Hardware scaling across 100, 500, 1,000, and 2,500 living citizens (ms/tick, max TPS, dirty save ms).
  2. Multi-seed 1-year, 10-year, 25-year, and 50-year autonomous economic simulations reporting:
     - Exact integer copper conservation (total_currency == minted - retired)
     - Currency issuance vs. trade-based acceptance
     - Barter vs. monetary trade volume & market price stability (checking saturation)
     - Crafting production chains, rarity distribution (zero random Legendary+), durability/repair
     - Physical trade routes, formal trade agreements, caravan completions
     - Wealth distribution (top-10% share & Gini) & unclaimed estates
     - Survival, demographic stability, settlement development & SQLite DB size growth
"""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time

from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _gini(values: list[int]) -> float:
    nonneg = sorted(max(0, v) for v in values)
    n = len(nonneg)
    if n == 0:
        return 0.0
    total = sum(nonneg)
    if total == 0:
        return 0.0
    cum = 0.0
    for idx, val in enumerate(nonneg, start=1):
        cum += (2 * idx - n - 1) * val
    return cum / (n * total)


def run_scaling_benchmarks() -> None:
    print("=== V0.6 PERFORMANCE SCALING BENCHMARKS (60 ticks after 30-tick warmup) ===")
    for pop in (100, 500, 1000, 2500):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / f"scale_{pop}.db"
            db = Database(db_path=db_path)
            eng = SimulationEngine(WorldRepository(db))
            w = eng.create_world(f"Scale {pop}", f"SCALE-V06-{pop}", "high_fantasy_isekai")
            eng.awaken_population(w.world.id, pop, "balanced", None, None, True)

            # Warmup 30 ticks so settlements/markets/crafting/spatial indexes are active
            for _ in range(30):
                eng._advance_single_tick(in_chronicle=True)

            t0 = time.perf_counter()
            for _ in range(60):
                eng._advance_single_tick(in_chronicle=True)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            avg_ms = elapsed_ms / 60.0
            max_tps = 1000.0 / max(0.001, avg_ms)

            ts0 = time.perf_counter()
            eng._flush_persistence(log_event=False, force_full=False)
            save_ms = (time.perf_counter() - ts0) * 1000.0

            econ = eng.get_economy_summary()
            civic = eng.get_civic_summary()
            ledger = eng.settlements.ledger  # type: ignore[union-attr]
            conserved = econ.total_currency_copper == (ledger.currency_minted - ledger.currency_retired)
            print(
                f"Pop {pop:4d} | avg={avg_ms:6.2f} ms/tick | max={max_tps:6.1f} tps | "
                f"dirty_save={save_ms:6.1f} ms | setts={civic.active_settlements:2d} | "
                f"items={econ.total_items:3d} | copper={econ.total_currency_copper:5d} | conserved={conserved}"
            )


def run_long_term_economic_benchmarks() -> None:
    print("\n=== V0.6 MULTI-SEED LONG-TERM ECONOMIC SIMULATIONS (100 balanced founders) ===")
    runs = [
        ("PROSP-BENCH-01", [360, 3600, 9000]),  # 1y, 10y, 25y
        ("PROSP-BENCH-02", [360, 3600]),        # 1y, 10y
        ("AWAKENING-002", [360, 3600]),         # 1y, 10y
    ]
    for seed, checkpoints in runs:
        print(f"\n--- Seed: {seed} ---")
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / f"long_{seed}.db"
            db = Database(db_path=db_path)
            eng = SimulationEngine(WorldRepository(db))
            w = eng.create_world(f"Bench {seed}", seed, "high_fantasy_isekai")
            eng.awaken_population(w.world.id, 100, "balanced", None, None, True)

            cur_tick = 0
            t_start = time.perf_counter()
            for target_tick in checkpoints:
                while cur_tick < target_tick:
                    eng._advance_single_tick(in_chronicle=True)
                    cur_tick += 1
                eng._flush_persistence(log_event=False, force_full=False)

                elapsed_s = time.perf_counter() - t_start
                pop = eng.get_population_summary()
                civic = eng.get_civic_summary()
                econ = eng.get_economy_summary()
                ledger = eng.settlements.ledger  # type: ignore[union-attr]
                conserved = econ.total_currency_copper == (ledger.currency_minted - ledger.currency_retired)

                # Wealth distribution across living citizens
                living_bals = sorted([c.copper_balance for c in eng._living_citizens], reverse=True)
                total_cit_c = sum(living_bals)
                top10_n = max(1, len(living_bals) // 10)
                top10_share = (sum(living_bals[:top10_n]) / total_cit_c * 100.0) if total_cit_c > 0 else 0.0
                gini = _gini(living_bals)

                # Price saturation check across active settlements
                sat_lo = 0
                sat_hi = 0
                total_p = 0
                for s in eng.settlements.settlements.values():  # type: ignore[union-attr]
                    if s.status == "abandoned":
                        continue
                    for cid, p in s.market_prices.items():
                        cdef = eng.crafting.registry.commodities.get(cid)  # type: ignore[union-attr]
                        if not cdef:
                            continue
                        total_p += 1
                        ratio = p / max(1, cdef.base_price)
                        if ratio <= 0.37:
                            sat_lo += 1
                        elif ratio >= 3.15:
                            sat_hi += 1

                # Barter vs coin tx mix
                txs = eng.economy.transactions  # type: ignore[union-attr]
                barter_n = sum(1 for tx in txs if tx.kind == "barter")
                coin_n = sum(1 for tx in txs if tx.kind in ("buy", "sell", "caravan"))

                # Verify zero random Legendary/Mythic/Divine items
                for forbidden in ("legendary", "mythic", "divine"):
                    assert econ.rarity_counts.get(forbidden, 0) == 0, f"Forbidden rarity {forbidden} rolled!"
                assert conserved, (
                    f"CURRENCY CONSERVATION MISMATCH: world={econ.total_currency_copper} "
                    f"!= minted({ledger.currency_minted}) - retired({ledger.currency_retired})"
                )

                db_kb = os.path.getsize(db_path) / 1024.0
                years = target_tick // 360
                print(
                    f"  Y{years:2d} (t={target_tick:5d}, {elapsed_s:5.1f}s) | "
                    f"Pop={pop.living:3d} liv/{pop.deceased:3d} dec (G{pop.max_generation}) | "
                    f"Setts={civic.active_settlements:2d} (Mkt={econ.active_markets}, WS={econ.active_workshops}, "
                    f"Smlt={econ.active_smelteries}, Smth={econ.active_smithies}) | "
                    f"Iss/Acc={econ.issuing_settlements}/{econ.currency_accepting_settlements} | "
                    f"Copper={econ.total_currency_copper:6d} (conserved=OK) | "
                    f"Items={econ.total_items:3d} {econ.rarity_counts} | "
                    f"Goods={econ.total_goods_crafted:4d} | "
                    f"Routes={econ.active_trade_routes:2d} (Agr={econ.trade_agreements}) | "
                    f"Tx(coin/barter)={coin_n}/{barter_n} | "
                    f"Gini={gini:.2f} Top10%={top10_share:.0f}% | "
                    f"Unclaimed={econ.unclaimed_estates_count} ({econ.unclaimed_copper}c) | "
                    f"PriceSat(lo/hi)={sat_lo}/{sat_hi}/{total_p} | DB={db_kb:.0f}KB"
                )


if __name__ == "__main__":
    run_scaling_benchmarks()
    run_long_term_economic_benchmarks()
