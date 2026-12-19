"""Version 0.8 Legends scaling benchmarks, multi-seed 50y/100y stability comparisons & isolated Aethelgard Reborn test."""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path

from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository

REBORN_BACKUP = Path(r"c:\Projects\Prometheus\data\backups\prometheus_v0.7.1_with_reborn_20261217T062830Z.db")
REBORN_WORLD_ID = "d86190d8-0bdb-4832-b36f-0b30582f3b71"
OUT_JSON = Path(__file__).resolve().parent / "v08_benchmark_results.json"


def run_scaling_benchmarks(tmp_dir: Path) -> list[dict]:
    results = []
    for pop in (100, 500, 1000, 2500):
        db = Database(tmp_dir / f"scale_{pop}.db")
        eng = SimulationEngine(WorldRepository(db))
        st = eng.create_world(f"Scale {pop}", seed=f"SCALE-V08-{pop}", world_theme="high_fantasy_isekai")
        eng.awaken_population(st.world.id, pop, "balanced", None, None, True)
        # Warmup 5 ticks
        for _ in range(5):
            eng._advance_single_tick(in_chronicle=True)
        n_ticks = 30 if pop <= 1000 else 15
        t0 = time.perf_counter()
        for _ in range(n_ticks):
            eng._advance_single_tick(in_chronicle=True)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        avg_ms = round(elapsed_ms / n_ticks, 2)
        tps = round(1000.0 / max(0.01, avg_ms), 1)
        row = {
            "citizens": pop,
            "ticks_measured": n_ticks,
            "avg_tick_ms": avg_ms,
            "tps": tps,
        }
        print(f"[SCALE {pop}] {avg_ms} ms/tick ({tps} tps)", flush=True)
        results.append(row)
    return results


def _collect_horizon_metrics(eng: SimulationEngine, label: str, years: int, elapsed_s: float, ticks_run: int) -> dict:
    st = eng.get_active_state()
    assert st is not None
    assert eng._settlement_system is not None and eng._wealth_system is not None
    ledger = eng._settlement_system.ledger
    econ = eng._compute_economy_summary()
    arc = eng._compute_arcana_summary()
    leg = eng._compute_legends_summary()

    # Verify exact integer currency conservation
    expected_curr = ledger.currency_minted - ledger.currency_retired
    neg_tiles = sum(1 for t in st.tiles if t.resource_amount < 0 or (t.mana_reserve or 0.0) < 0.0)
    neg_res = sum(
        1
        for s in st.settlements
        if s.reserves.food < 0 or s.reserves.water < 0 or s.treasury_copper < 0
    )
    row = {
        "label": label,
        "theme": st.world.world_theme,
        "seed": st.world.seed,
        "years_simulated": years,
        "end_tick": st.clock.tick,
        "end_year": st.clock.year,
        "avg_tick_ms": round((elapsed_s * 1000.0) / max(1, ticks_run), 2),
        "elapsed_s": round(elapsed_s, 1),
        "living": st.population.living,
        "deceased": st.population.deceased,
        "births": st.population.total_births,
        "max_generation": st.population.max_generation,
        "highest_level": st.population.highest_level,
        "deaths_by_cause": dict(st.population.deaths_by_cause),
        "active_settlements": st.civic.active_settlements,
        "abandoned_settlements": st.civic.abandoned_settlements,
        "active_buildings": st.civic.total_buildings,
        "total_farms": st.civic.total_farms,
        "polities": st.civic.total_polities,
        "guilds": st.civic.active_guilds,
        "total_items": econ.total_items,
        "rarity_counts": dict(econ.rarity_counts),
        "total_currency_copper": econ.total_currency_copper,
        "currency_conservation_exact": (econ.total_currency_copper == expected_curr) if ledger.currency_minted > 0 else True,
        "awakened_living": arc.awakened_living,
        "awakening_rate_pct": arc.awakening_rate_pct,
        "sci_techs": arc.scientific_techs_discovered,
        "arc_techs": arc.arcane_techs_discovered,
        "enchanted_items": arc.enchanted_items_count,
        "magitech_active": arc.magitech_devices_active,
        "magitech_dormant": arc.magitech_devices_dormant,
        "unique_skills": arc.unique_skills_count,
        "wildlife_groups": leg.wildlife_groups_alive,
        "monsters_alive": leg.monsters_alive,
        "monsters_defeated": leg.monsters_defeated_total,
        "registered_adventurers": leg.registered_adventurers,
        "retired_adventurers": leg.retired_adventurers,
        "completed_quests": leg.completed_quests,
        "open_or_active_quests": leg.open_quests + leg.active_quests,
        "escrow_copper": leg.total_escrow_copper,
        "labyrinth_discovered": leg.labyrinth_discovered,
        "labyrinth_deepest_cleared": leg.labyrinth_deepest_cleared,
        "labyrinth_expeditions": leg.labyrinth_expeditions,
        "guardians_defeated": leg.guardians_defeated,
        "combat_encounters": ledger.combat_encounters,
        "combat_casualties": ledger.citizens_fallen_combat,
        "divine_artifacts": leg.divine_artifacts_count,
        "mythic_artifacts": leg.mythic_artifacts_count,
        "legendary_artifacts": leg.legendary_artifacts_count,
        "diplomatic_alliances": leg.diplomatic_alliances,
        "diplomatic_trade_pacts": leg.diplomatic_trade_pacts,
        "diplomatic_disputes": leg.diplomatic_disputes,
        "disasters_recorded": len(st.disasters),
        "neg_tiles": neg_tiles,
        "neg_settlements": neg_res,
    }
    print(
        f"[{label}] living={row['living']} (+{row['births']}b/-{row['deceased']}d, G{row['max_generation']}), "
        f"setts={row['active_settlements']}, blds={row['active_buildings']}, "
        f"mages={row['awakened_living']} ({row['awakening_rate_pct']}%), "
        f"adv={row['registered_adventurers']} (+{row['retired_adventurers']}ret), "
        f"quests={row['completed_quests']}, combat={row['combat_encounters']} ({row['combat_casualties']}†), "
        f"lab={'F' + str(row['labyrinth_deepest_cleared']) + '/5' if row['labyrinth_discovered'] else 'hidden'} "
        f"({row['labyrinth_expeditions']} delves), {row['avg_tick_ms']} ms/t",
        flush=True,
    )
    return row


def run_horizons(tmp_dir: Path) -> list[dict]:
    runs = [
        ("NAT-50Y", "NATURAL-BENCH-01", "natural_civilization", 100, 50),
        ("FAN-50Y-S2", "ARCANA-BENCH-02", "high_fantasy_isekai", 100, 50),
        ("FAN-100Y-S1", "ARCANA-BENCH-01", "high_fantasy_isekai", 100, 100),
    ]
    out = []
    for label, seed, theme, pop, years in runs:
        db = Database(tmp_dir / f"{label}.db")
        eng = SimulationEngine(WorldRepository(db))
        st = eng.create_world(label, seed=seed, world_theme=theme)
        eng.awaken_population(st.world.id, pop, "balanced", None, None, True)
        total_ticks = years * 360
        t0 = time.perf_counter()
        for _ in range(total_ticks):
            eng._advance_single_tick(in_chronicle=True)
        elapsed = time.perf_counter() - t0
        out.append(_collect_horizon_metrics(eng, label, years, elapsed, total_ticks))
    return out


def run_isolated_aethelgard_reborn_optin(tmp_dir: Path) -> dict:
    """Copy verified v0.7.1 backup to temp dir, migrate to v8, opt-in Legends, run 25y (T7200->T16200)."""
    assert REBORN_BACKUP.exists(), f"Missing backup: {REBORN_BACKUP}"
    tmp_db_path = tmp_dir / "aethelgard_reborn_v08_test.db"
    shutil.copy2(REBORN_BACKUP, tmp_db_path)

    db = Database(tmp_db_path)
    eng = SimulationEngine(WorldRepository(db))
    loaded = eng.load_world(REBORN_WORLD_ID)
    assert loaded is not None
    assert loaded.world.ecosystems_initialized is False
    assert loaded.clock.tick == 7200
    assert loaded.population.living == 445

    eng.initialize_legends_ecosystems(REBORN_WORLD_ID, confirmed=True)
    ticks_25y = 25 * 360
    t0 = time.perf_counter()
    for _ in range(ticks_25y):
        eng._advance_single_tick(in_chronicle=True)
    elapsed = time.perf_counter() - t0
    return _collect_horizon_metrics(eng, "AETHELGARD-REBORN-25Y-OPTIN", 25, elapsed, ticks_25y)


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        data = {
            "scaling": run_scaling_benchmarks(td_path),
            "horizons": run_horizons(td_path),
            "aethelgard_reborn_optin_25y": run_isolated_aethelgard_reborn_optin(td_path),
        }
        OUT_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"Saved v0.8 benchmark results to {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
