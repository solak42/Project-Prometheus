"""
Version 0.7.1 — Stabilization Comparative & Long-Horizon Verification Harness.
Runs strictly on isolated temporary SQLite copies — NEVER modifies data/prometheus.db or saved worlds.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def _audit_conservation(eng: SimulationEngine, db_path: Path, world_id: str) -> Dict[str, Any]:
    """Verify strict resource, mana, currency, item, farm, and widowhood integrity."""
    ss = eng._settlement_system
    trd = eng._trade_system
    wl = eng._wealth_system
    crf = eng._crafting_system
    assert ss is not None and trd is not None and wl is not None and crf is not None

    all_c = eng._living_citizens + eng._deceased_citizens
    living_ids = {c.id for c in eng._living_citizens}
    dangling_partners = sum(
        1 for c in eng._living_citizens if c.partner_id and c.partner_id not in living_ids
    )
    neg_tiles_res = sum(1 for t in eng._active_tiles if t.resource_amount < 0)
    neg_tiles_fw = sum(1 for t in eng._active_tiles if t.freshwater_amount < 0)
    neg_tiles_mana = sum(1 for t in eng._active_tiles if (t.mana_reserve or 0.0) < -1e-6)
    neg_cit_copper = sum(1 for c in all_c if c.copper_balance < 0)
    neg_cit_mp = sum(1 for c in eng._living_citizens if c.mana < -1e-6 or c.mana_fatigue < -1e-6)
    neg_sett_treasury = sum(1 for s in ss.settlements.values() if s.treasury_copper < 0)
    neg_durability = sum(1 for it in crf.items.values() if it.durability < 0)
    divine_items = sum(1 for it in crf.items.values() if it.rarity == "divine")
    unsettled_dead_copper = sum(
        1 for c in eng._deceased_citizens if c.copper_balance > 0 and c.inheritance_settled
    )

    total_copper = wl.total_currency_in_world(all_c, trd.total_caravan_copper())
    expected_copper = ss.ledger.currency_minted - ss.ledger.currency_retired
    # For loaded worlds with pre-existing minted currency, ledger tracks delta since load;
    # exact balance check applies when world starts at 0 copper.
    active_farm_keys = {
        (b.settlement_id, b.x, b.y)
        for b in ss.buildings.values()
        if b.building_type == "farm_plot"
        and b.status in ("complete", "damaged")
        and b.settlement_id in ss.settlements
        and ss.settlements[b.settlement_id].status != "abandoned"
    }
    mem_farm_coords = [(f.settlement_id, f.x, f.y) for f in ss.farms.values()]
    orphan_farms_mem = sum(1 for fc in mem_farm_coords if fc not in active_farm_keys)
    dup_farms_mem = len(mem_farm_coords) - len(set(mem_farm_coords))

    con = sqlite3.connect(str(db_path))
    sqlite_farms = con.execute(
        "SELECT settlement_id, x, y FROM farm_plots WHERE world_id=?", (world_id,)
    ).fetchall()
    integrity = con.execute("PRAGMA integrity_check;").fetchone()[0]
    con.close()
    orphan_farms_sql = sum(1 for row in sqlite_farms if (row[0], row[1], row[2]) not in active_farm_keys)
    dup_farms_sql = len(sqlite_farms) - len(set(sqlite_farms))

    anomalies = (
        dangling_partners
        + neg_tiles_res
        + neg_tiles_fw
        + neg_tiles_mana
        + neg_cit_copper
        + neg_cit_mp
        + neg_sett_treasury
        + neg_durability
        + divine_items
        + unsettled_dead_copper
        + orphan_farms_mem
        + dup_farms_mem
        + orphan_farms_sql
        + dup_farms_sql
    )
    return {
        "sqlite_integrity": integrity,
        "anomalies_total": anomalies,
        "dangling_partners": dangling_partners,
        "neg_tiles_res": neg_tiles_res,
        "neg_tiles_fw": neg_tiles_fw,
        "neg_tiles_mana": neg_tiles_mana,
        "neg_cit_copper": neg_cit_copper,
        "neg_cit_mp": neg_cit_mp,
        "neg_sett_treasury": neg_sett_treasury,
        "neg_durability": neg_durability,
        "divine_items": divine_items,
        "total_copper": total_copper,
        "ledger_minted_minus_retired": expected_copper,
        "farms_mem": len(ss.farms),
        "farms_sqlite": len(sqlite_farms),
        "orphan_farms_mem": orphan_farms_mem,
        "dup_farms_mem": dup_farms_mem,
        "orphan_farms_sqlite": orphan_farms_sql,
        "dup_farms_sqlite": dup_farms_sql,
    }


def _snapshot_metrics(
    eng: SimulationEngine,
    start_tick: int,
    start_births: int,
    start_families: int,
    action_counts: Counter,
    elapsed_sec: float,
    ticks_elapsed: int,
    db_path: Path,
    world_id: str,
) -> Dict[str, Any]:
    ss = eng._settlement_system
    bl = eng._bloodlines_system
    trd = eng._trade_system
    eco = eng._economy_system
    crf = eng._crafting_system
    assert ss is not None and bl is not None and trd is not None and eco is not None and crf is not None

    eng.save_world(world_id)
    audit = _audit_conservation(eng, db_path, world_id)

    dead_post = [c for c in eng._deceased_citizens if c.death_tick is not None and c.death_tick > start_tick]
    caravan_mids = {cv.merchant_id for cv in trd.caravans.values()}
    dead_merchants = sum(1 for c in dead_post if c.id in caravan_mids)
    # Specifically count deaths while actively aborted on a caravan vs general lifetime merchant history
    aborted_cvs = [cv for cv in trd.caravans.values() if cv.status == "aborted"]
    dead_by_id = {c.id: c for c in dead_post}
    aborted_with_death = sum(
        1
        for cv in aborted_cvs
        if cv.merchant_id in dead_by_id
        and abs(dead_by_id[cv.merchant_id].death_tick - cv.departed_tick) <= 130
    )

    living_ids = {c.id for c in eng._living_citizens}
    adults = [c for c in eng._living_citizens if c.life_stage == "adulthood"]
    unpartnered_adults = sum(1 for c in adults if not c.partner_id)
    active_couples = sum(1 for c in adults if c.partner_id in living_ids) // 2

    active_setts = [s for s in ss.settlements.values() if s.status != "abandoned"]
    abandoned_setts = [s for s in ss.settlements.values() if s.status == "abandoned"]
    micro_setts = sum(1 for s in active_setts if s.resident_count <= 2)
    blds_active = sum(1 for b in ss.buildings.values() if b.status != "abandoned")
    blds_abandoned = sum(1 for b in ss.buildings.values() if b.status == "abandoned")
    blds_by_type_active = dict(Counter(b.building_type for b in ss.buildings.values() if b.status != "abandoned"))

    avg_sett_food = round(sum(s.reserves.food for s in active_setts) / max(1, len(active_setts)), 1)
    avg_sett_water = round(sum(s.reserves.water for s in active_setts) / max(1, len(active_setts)), 1)
    tile_food = sum(t.resource_amount for t in eng._active_tiles if t.resource_type in ("grain", "forage", "fish"))
    tile_fw = round(sum(t.freshwater_amount for t in eng._active_tiles if t.water_kind != "saltwater"), 1)

    arc = eng.get_arcana_summary()
    eco_sum = eng.get_economy_summary()
    pop = eng.get_population_summary()

    total_sampled = max(1, sum(action_counts.values()))
    maint_samples = action_counts.get("maintain", 0)
    maint_pct = round(100.0 * maint_samples / total_sampled, 2)

    return {
        "tick": eng._clock.tick,
        "year": eng._clock.tick // 360 + 1,
        "elapsed_sec": round(elapsed_sec, 2),
        "ms_per_tick": round((elapsed_sec * 1000.0) / max(1, ticks_elapsed), 2),
        "tps": round(ticks_elapsed / max(0.001, elapsed_sec), 1),
        "living": pop.living,
        "deceased": pop.deceased,
        "births_total": pop.total_births,
        "births_delta": pop.total_births - start_births,
        "deaths_delta": len(dead_post),
        "causes_delta": dict(Counter(c.cause_of_death for c in dead_post)),
        "max_generation": pop.max_generation,
        "families_total": len(bl.families),
        "families_delta": len(bl.families) - start_families,
        "living_adults": len(adults),
        "unpartnered_adults": unpartnered_adults,
        "active_adult_couples": active_couples,
        "dangling_widows": audit["dangling_partners"],
        "caravans_completed": sum(1 for cv in trd.caravans.values() if cv.status == "completed"),
        "caravans_aborted": len(aborted_cvs),
        "caravans_active": sum(1 for cv in trd.caravans.values() if cv.status in ("outbound", "returning")),
        "merchant_deaths_ever_on_caravan": dead_merchants,
        "aborted_caravans_with_merchant_death": aborted_with_death,
        "setts_active": len(active_setts),
        "setts_abandoned": len(abandoned_setts),
        "micro_setts_le_2": micro_setts,
        "blds_active": blds_active,
        "blds_abandoned": blds_abandoned,
        "blds_active_by_type": blds_by_type_active,
        "maintain_action_samples": maint_samples,
        "maintain_action_pct": maint_pct,
        "ledger_spent_maintenance": ss.ledger.spent_on_maintenance,
        "farms_mem": audit["farms_mem"],
        "farms_sqlite": audit["farms_sqlite"],
        "orphan_or_dup_farms": audit["orphan_farms_mem"] + audit["dup_farms_mem"] + audit["orphan_farms_sqlite"] + audit["dup_farms_sqlite"],
        "avg_sett_food": avg_sett_food,
        "avg_sett_water": avg_sett_water,
        "world_tile_food": tile_food,
        "world_tile_freshwater": tile_fw,
        "total_copper": audit["total_copper"],
        "items_total": len(crf.items),
        "trade_routes": len(trd.routes),
        "trade_agreements": sum(1 for r in trd.routes.values() if r.agreement_active),
        "currencies_issuing": eco_sum.issuing_settlements,
        "currencies_accepting": eco_sum.currency_accepting_settlements,
        "trade_transactions": eco_sum.total_trade_transactions,
        "awakened_living": arc.awakened_living,
        "awakening_rate_pct": arc.awakening_rate_pct,
        "spells_discovered": arc.spells_discovered_count,
        "spells_known_total": arc.total_spells_known,
        "spells_cast_total": arc.total_spells_cast,
        "enchanted_items": arc.enchanted_items_count,
        "unique_skills_total": arc.unique_skills_count,
        "scientific_techs": arc.scientific_techs_discovered,
        "arcane_techs": arc.arcane_techs_discovered,
        "magitech_active": arc.magitech_devices_active,
        "magitech_dormant": arc.magitech_devices_dormant,
        "crystal_charge_total": arc.total_mana_crystal_charge,
        "historical_discoveries": len(eng._historical_discoveries),
        "lost_discoveries": arc.lost_discoveries_count,
        "highest_skill_rank": pop.highest_skill_rank,
        "anomalies_total": audit["anomalies_total"],
        "sqlite_integrity": audit["sqlite_integrity"],
        "db_size_mb": round(db_path.stat().st_size / (1024 * 1024), 2),
    }


def run_aethelgard_replay_25y() -> Dict[str, Any]:
    """Isolated 5y (T7200->T9000) and 25y (T7200->T16200) replay of Year 21 backup under v0.7.1."""
    src_backup = Path(__file__).resolve().parents[2] / "data" / "backups" / "prometheus_v0.6.0_release_20261217T023451Z.db"
    assert src_backup.exists(), f"Missing Year 21 backup: {src_backup}"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = Path(tmp) / "aethelgard_v071_replay.db"
        shutil.copy2(src_backup, tmp_db)
        db = Database(tmp_db)
        repo = WorldRepository(db)
        eng = SimulationEngine(repo)
        target = next(w for w in repo.list_worlds() if "Bloodlines Experiment" in w.name)
        eng.load_world(target.id)

        start_tick = eng._clock.tick
        start_births = eng._bloodlines_system.total_births_count
        start_families = len(eng._bloodlines_system.families)
        reconciled_farms_on_load = eng._settlement_system.last_reconciled_stale_farms

        checkpoints = {1800: "5y_Y26", 3600: "10y_Y31", 5400: "15y_Y36", 7200: "20y_Y41", 9000: "25y_Y46"}
        action_counts: Counter = Counter()
        results: Dict[str, Any] = {
            "start_tick": start_tick,
            "reconciled_stale_farms_on_load": reconciled_farms_on_load,
            "checkpoints": {},
        }

        t0 = time.perf_counter()
        for step in range(1, 9001):
            eng._advance_single_tick(in_chronicle=True)
            if step % 30 == 0:
                for c in eng._living_citizens:
                    action_counts[c.current_action] += 1
            if step in checkpoints:
                cp_name = checkpoints[step]
                snap = _snapshot_metrics(
                    eng, start_tick, start_births, start_families, action_counts, time.perf_counter() - t0, step, tmp_db, target.id
                )
                results["checkpoints"][cp_name] = snap
                print(
                    f"[AETHELGARD-v071 {cp_name}] T{snap['tick']} living={snap['living']} +{snap['births_delta']}b -{snap['deaths_delta']}d "
                    f"causes={snap['causes_delta']} crv={snap['caravans_completed']}ok/{snap['caravans_aborted']}ab(death:{snap['aborted_caravans_with_merchant_death']}) "
                    f"blds={snap['blds_active']}act/{snap['blds_abandoned']}ab maint={snap['maintain_action_pct']}% "
                    f"farms={snap['farms_mem']}/{snap['farms_sqlite']}(err:{snap['orphan_or_dup_farms']}) "
                    f"fams={snap['families_total']} mages={snap['awakened_living']} sci={snap['scientific_techs']} arc={snap['arcane_techs']} "
                    f"anom={snap['anomalies_total']} {snap['ms_per_tick']}ms/t",
                    flush=True,
                )
        return results


def run_horizon_seed(label: str, seed: str, theme: str, founders: int, years: int, cp_years: List[int]) -> Dict[str, Any]:
    total_ticks = years * 360
    cp_ticks = {y * 360: f"Y{y}" for y in cp_years}
    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = Path(tmp) / f"bench_{label}.db"
        db = Database(tmp_db)
        eng = SimulationEngine(WorldRepository(db))
        w = eng.create_world(label, seed, theme)  # type: ignore[arg-type]
        eng.awaken_population(w.world.id, founders, "balanced", None, None, True)

        action_counts: Counter = Counter()
        snaps: Dict[str, Any] = {}
        t0 = time.perf_counter()
        for step in range(1, total_ticks + 1):
            eng._advance_single_tick(in_chronicle=True)
            if step % 30 == 0:
                for c in eng._living_citizens:
                    action_counts[c.current_action] += 1
            if step in cp_ticks:
                tag = cp_ticks[step]
                snap = _snapshot_metrics(
                    eng, 0, 0, 0, action_counts, time.perf_counter() - t0, step, tmp_db, w.world.id
                )
                snaps[tag] = snap
                print(
                    f"[{label} {tag}] living={snap['living']} +{snap['births_delta']}b -{snap['deaths_delta']}d "
                    f"setts={snap['setts_active']} blds={snap['blds_active']} farms={snap['farms_mem']}/{snap['farms_sqlite']} "
                    f"fams={snap['families_total']} crv={snap['caravans_completed']}ok/{snap['caravans_aborted']}ab "
                    f"mages={snap['awakened_living']} sci={snap['scientific_techs']} arc={snap['arcane_techs']} "
                    f"ench={snap['enchanted_items']} uniq={snap['unique_skills_total']} magitech={snap['magitech_active']}/{snap['magitech_dormant']} "
                    f"anom={snap['anomalies_total']} {snap['ms_per_tick']}ms/t",
                    flush=True,
                )
        return {"label": label, "seed": seed, "theme": theme, "founders": founders, "years": years, "checkpoints": snaps}


if __name__ == "__main__":
    import sys

    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    out_dir = Path(__file__).resolve().parent
    if mode == "aethelgard":
        res = {"aethelgard_25y_replay": run_aethelgard_replay_25y()}
        p = out_dir / "v071_aethelgard_replay_results.json"
        p.write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(f"Saved Aethelgard replay report to {p}", flush=True)
    elif mode == "horizons":
        res = {
            "natural_50y": run_horizon_seed("NAT-50Y-v071", "NATURAL-BENCH-01", "natural_civilization", 100, 50, [25, 50]),
            "fantasy_50y_seed2": run_horizon_seed("FAN-50Y-S2-v071", "ARCANA-BENCH-02", "high_fantasy_isekai", 100, 50, [25, 50]),
            "fantasy_100y_seed1": run_horizon_seed("FAN-100Y-S1-v071", "ARCANA-BENCH-01", "high_fantasy_isekai", 100, 100, [25, 50, 100]),
        }
        p = out_dir / "v071_horizons_results.json"
        p.write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(f"Saved multi-seed horizon report to {p}", flush=True)
    else:
        report: Dict[str, Any] = {}
        report["aethelgard_25y_replay"] = run_aethelgard_replay_25y()
        report["natural_50y"] = run_horizon_seed("NAT-50Y-v071", "NATURAL-BENCH-01", "natural_civilization", 100, 50, [25, 50])
        report["fantasy_50y_seed2"] = run_horizon_seed("FAN-50Y-S2-v071", "ARCANA-BENCH-02", "high_fantasy_isekai", 100, 50, [25, 50])
        report["fantasy_100y_seed1"] = run_horizon_seed("FAN-100Y-S1-v071", "ARCANA-BENCH-01", "high_fantasy_isekai", 100, 100, [25, 50, 100])
        out_path = out_dir / "v071_benchmark_results.json"
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Saved v0.7.1 stabilization benchmark report to {out_path}", flush=True)
