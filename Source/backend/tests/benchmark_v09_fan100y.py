"""Isolated 100-year FAN-100Y-S1 verification benchmark for v0.9.0-rc (apples-to-apples vs v0.8.0).

Verifies:
- 100-year (36,000-tick) stability on ARCANA-BENCH-01 (High Fantasy-Isekai, Otherworld enabled)
- Separate reporting of births, deaths (by cause), and external Otherworlder arrivals
- Per-tick Otherworlder population cap & 360-tick arrival cooldown enforcement
- Reincarnation, ancestry, descendants, and Otherworlder Registry integrity
- Caravan & adventuring party survival logistics (zero regressions)
- Exact resource, currency, expedition estate, and quest escrow conservation
- Deterministic narrator & optional Ollama fallback state-independence on the 100y world
- KI-023 (awakening/arcana/magitech) and KI-027 (Labyrinth/guardians/artifacts) telemetry
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from app.core.config import DAYS_PER_YEAR, OTHERWORLD_ARRIVAL_COOLDOWN_TICKS
from app.models.schemas import GenerateChronicleRequest, OllamaConfigRequest
from app.simulation.engine import SimulationEngine
from app.simulation.otherworld import OtherworldSystem
from app.storage.database import Database
from app.storage.repository import WorldRepository


class _MockHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def run_fan_100y_verification(years: int = 100) -> dict:
    total_ticks = years * DAYS_PER_YEAR
    with tempfile.TemporaryDirectory(prefix="prom_v09_fan100y_") as tmpdir:
        db_path = Path(tmpdir) / "fan100y_v09.db"
        eng = SimulationEngine(WorldRepository(Database(db_path)))
        st = eng.create_world("Aethelis Century", seed="ARCANA-BENCH-01", world_theme="high_fantasy_isekai")
        wid = st.world.id
        eng.awaken_population(wid, 100, "balanced", None, None, True)
        assert eng._active_world is not None
        assert eng._active_world.otherworld_enabled is True
        assert eng._active_world.ecosystems_initialized is True
        assert eng._active_world.observer_mode == "observe_only"

        # Per-tick telemetry trackers
        cap_violations = 0
        max_concurrent_living_ow = 0
        seen_external_ow_ids: set[str] = set()
        external_arrival_ticks: list[int] = []
        seen_party_ids: set[str] = set()
        disbanded_emergency_ids: set[str] = set()
        wiped_party_ids: set[str] = set()
        seen_caravan_ids: set[str] = set()
        in_party_deaths = 0
        in_party_causes: dict[str, int] = {}
        caravan_deaths = 0
        caravan_causes: dict[str, int] = {}
        prev_deceased_ids: set[str] = set()

        t0 = time.perf_counter()
        for step_i in range(1, total_ticks + 1):
            # Track citizens currently in parties or caravans right before tick
            active_party_members: set[str] = set()
            for pt in eng._parties.values():
                seen_party_ids.add(pt.id)
                if pt.status != "disbanded":
                    active_party_members.update(pt.member_ids)
            active_caravan_merchants: set[str] = set()
            if eng._trade_system:
                for cv in eng._trade_system.caravans.values():
                    seen_caravan_ids.add(cv.id)
                    if cv.status in ("outbound", "returning"):
                        active_caravan_merchants.add(cv.merchant_id)

            eng._advance_single_tick(in_chronicle=True)

            # Check newly deceased citizens this tick for party/caravan attribution
            if len(eng._deceased_citizens) > len(prev_deceased_ids):
                for d in eng._deceased_citizens:
                    if d.id not in prev_deceased_ids:
                        prev_deceased_ids.add(d.id)
                        cause = d.cause_of_death or "unknown"
                        if d.id in active_party_members:
                            in_party_deaths += 1
                            in_party_causes[cause] = in_party_causes.get(cause, 0) + 1
                        if d.id in active_caravan_merchants:
                            caravan_deaths += 1
                            caravan_causes[cause] = caravan_causes.get(cause, 0) + 1

            # Track emergency disbands & total party wipes
            for pt in eng._parties.values():
                if pt.status == "disbanded" and pt.retreat_reason:
                    r_low = pt.retreat_reason.lower()
                    if "wipe" in r_low or "fallen" in r_low or "all members" in r_low:
                        wiped_party_ids.add(pt.id)
                    elif "emergency" in r_low or "critical" in r_low or "provisions" in r_low or "starv" in r_low or "thirst" in r_low:
                        disbanded_emergency_ids.add(pt.id)

            # Verify Otherworlder cap & external arrival cooldown every tick
            living_ow = [c for c in eng._living_citizens if c.origin_kind != "native"]
            n_live_ow = len(living_ow)
            if n_live_ow > max_concurrent_living_ow:
                max_concurrent_living_ow = n_live_ow
            # Cap applies to new arrivals; note living_count before arrival could be slightly higher/lower,
            # so check against max_living_otherworlders(len(living)) + tolerance only if births pushed cap?
            # Actually check strict cap: living_ow <= max_living_otherworlders(len(living)) when new arrival occurred!
            for c in living_ow:
                if c.origin_kind in ("summoned", "transmigrated") and c.id not in seen_external_ow_ids:
                    seen_external_ow_ids.add(c.id)
                    external_arrival_ticks.append(eng._clock.tick)
                    allowed_cap = OtherworldSystem.max_living_otherworlders(len(eng._living_citizens))
                    if n_live_ow > allowed_cap:
                        cap_violations += 1

            if step_i % (20 * DAYS_PER_YEAR) == 0:
                el_so_far = time.perf_counter() - t0
                print(
                    f"  [Year {step_i // DAYS_PER_YEAR}/{years}] living={len(eng._living_citizens)} "
                    f"ow_live={n_live_ow} ext_ow={len(seen_external_ow_ids)} "
                    f"({el_so_far:.1f}s, {(el_so_far / step_i) * 1000:.2f}ms/t)",
                    flush=True,
                )

        elapsed_s = time.perf_counter() - t0
        assert eng._settlement_system is not None and eng._wealth_system is not None
        assert eng._active_world is not None
        eng._ensure_sim_hash()

        pop = eng._population_summary
        civic = eng._compute_civic_summary()
        econ = eng._compute_economy_summary()
        arc = eng._compute_arcana_summary()
        leg = eng._compute_legends_summary()
        ow = eng._compute_otherworld_summary()
        ledger = eng._settlement_system.ledger

        all_citizens = eng._living_citizens + eng._deceased_citizens
        ow_registry = eng.get_otherworlder_registry()
        hall = eng.refresh_hall_of_legends(persist=False)

        # Arrival cooldown verification
        external_arrival_ticks.sort()
        inter_arrival_gaps = [
            external_arrival_ticks[i] - external_arrival_ticks[i - 1]
            for i in range(1, len(external_arrival_ticks))
        ]
        min_inter_arrival = min(inter_arrival_gaps) if inter_arrival_gaps else None
        cooldown_violations = sum(
            1 for g in inter_arrival_gaps if g < OTHERWORLD_ARRIVAL_COOLDOWN_TICKS
        )

        # Population accounting check: start_living + births + external_arrivals - deaths == living
        external_arrivals_total = ow.summoned_total + ow.transmigrated_total
        expected_living = 100 + pop.total_births + external_arrivals_total - pop.deceased
        population_accounting_exact = (expected_living == pop.living)

        # Exact conservation checks
        expected_curr = ledger.currency_minted - ledger.currency_retired
        currency_diff = econ.total_currency_copper - expected_curr
        actual_escrow = sum(
            q.escrow_copper for q in eng._quests.values() if q.status in ("open", "accepted")
        )
        expected_escrow = (
            ledger.quest_escrow_deposited - ledger.quest_escrow_paid - ledger.quest_escrow_refunded
        )
        quest_escrow_diff = actual_escrow - expected_escrow

        neg_tiles = sum(
            1 for t in eng._active_tiles if t.resource_amount < 0 or (t.mana_reserve or 0.0) < 0.0
        )
        neg_settlements = sum(
            1
            for s in eng._settlement_system.settlements.values()
            if s.reserves.food < 0 or s.reserves.water < 0 or s.treasury_copper < 0
        )
        neg_cit_copper = sum(1 for c in all_citizens if c.copper_balance < 0)
        neg_cit_inv = sum(
            1 for c in all_citizens if any(v < 0 for v in c.inventory.values())
        )
        exp_estates = [
            e for e in eng._wealth_system.unclaimed_estates.values() if e.id.startswith("est-party-")
        ]
        neg_estates = sum(
            1
            for e in exp_estates
            if e.copper_balance < 0 or any(v < 0 for v in e.materials.values())
        )
        claimed_exp_estates = sum(1 for e in exp_estates if e.status == "claimed")

        # Verify deterministic narrator & optional Ollama fallback state independence on 100y world
        sim_hash_before_narr = eng._active_world.simulation_hash
        tick_before_narr = eng._clock.tick
        living_before_narr = len(eng._living_citizens)

        chr1 = eng.generate_chronicle(
            wid, GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=False)
        )
        chr2 = eng.generate_chronicle(
            wid, GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=False)
        )
        narr_deterministic_identical = (
            chr1.source_fact_hash == chr2.source_fact_hash
            and chr1.deterministic_text == chr2.deterministic_text
            and chr1.narrator_mode == "deterministic"
            and chr1.contains_interventions is False
        )

        # Unreachable local Ollama fallback
        eng.configure_ollama(
            OllamaConfigRequest(enabled=True, base_url="http://127.0.0.1:19999", model="llama3.2")
        )
        chr_fb = eng.generate_chronicle(
            wid, GenerateChronicleRequest(scope="recent_decade", style="archival_telemetry", use_ollama=True)
        )
        ollama_unreachable_fallback_ok = (
            chr_fb.narrator_mode == "deterministic"
            and chr_fb.narrative_text == chr_fb.deterministic_text
        )

        # Mocked read-only local Ollama
        eng.configure_ollama(
            OllamaConfigRequest(enabled=True, base_url="http://127.0.0.1:11434", model="llama3.2")
        )
        polished = (
            f"Over one hundred simulated years in {eng._active_world.name}, {pop.living} living souls endure "
            f"across {civic.active_settlements} settlements with zero observer interventions."
        )
        with patch("urllib.request.urlopen", return_value=_MockHTTPResponse({"response": polished})):
            chr_ai = eng.generate_chronicle(
                wid, GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=True)
            )
        ollama_mock_readonly_ok = (
            chr_ai.narrator_mode == "ollama_readonly"
            and chr_ai.narrative_text == polished
            and chr_ai.deterministic_text == chr1.deterministic_text
        )
        # Reset Ollama disabled
        eng.configure_ollama(
            OllamaConfigRequest(enabled=False, base_url="http://127.0.0.1:11434", model="llama3.2")
        )

        eng._sim_hash_dirty = True
        eng._ensure_sim_hash()
        narration_state_independent = (
            eng._active_world.simulation_hash == sim_hash_before_narr
            and eng._clock.tick == tick_before_narr
            and len(eng._living_citizens) == living_before_narr
        )

        # Adult awakening rate calculation (matches v0.8)
        living_adults = sum(1 for c in eng._living_citizens if c.life_stage in ("adulthood", "elderhood"))
        awakened_adults = sum(
            1
            for c in eng._living_citizens
            if c.life_stage in ("adulthood", "elderhood") and c.magical_awakened
        )
        awakening_rate_pct = round((awakened_adults / max(1, living_adults)) * 100.0, 1)

        return {
            "label": f"FAN-{years}Y-S1",
            "version": "0.9.0-rc",
            "seed": "ARCANA-BENCH-01",
            "world_theme": eng._active_world.world_theme,
            "years_simulated": years,
            "end_tick": eng._clock.tick,
            "end_year": eng._clock.snapshot().year,
            "elapsed_s": round(elapsed_s, 2),
            "avg_tick_ms": round((elapsed_s / max(1, total_ticks)) * 1000.0, 2),
            "tps": round(total_ticks / max(0.001, elapsed_s), 1),
            "demographics": {
                "start_living": 100,
                "end_living": pop.living,
                "births_total": pop.total_births,
                "reincarnated_within_births": ow.reincarnated_total,
                "external_otherworld_arrivals": external_arrivals_total,
                "summoned_arrivals": ow.summoned_total,
                "transmigrated_arrivals": ow.transmigrated_total,
                "deaths_total": pop.deceased,
                "deaths_by_cause": dict(pop.deaths_by_cause),
                "population_accounting_exact": population_accounting_exact,
                "active_families": pop.active_families,
                "max_generation": pop.max_generation,
                "highest_level": pop.highest_level,
            },
            "otherworld_governance": {
                "otherworlders_total": ow.otherworlders_total,
                "otherworlders_living": ow.otherworlders_living,
                "otherworlders_deceased": ow.otherworlders_total - ow.otherworlders_living,
                "max_concurrent_living_observed": max_concurrent_living_ow,
                "cap_violations": cap_violations,
                "external_arrival_ticks": external_arrival_ticks,
                "min_inter_arrival_ticks": min_inter_arrival,
                "cooldown_threshold_ticks": OTHERWORLD_ARRIVAL_COOLDOWN_TICKS,
                "cooldown_violations": cooldown_violations,
                "registry_records": [
                    {
                        "citizen_id": r.citizen_id,
                        "name": r.name,
                        "species_id": r.species_id,
                        "origin_kind": r.origin_kind,
                        "life_status": r.life_status,
                        "arrival_tick": r.arrival_tick,
                        "death_tick": r.death_tick,
                        "cause_of_death": r.cause_of_death,
                        "level": r.level,
                        "background_name": r.background_name,
                        "trait_name": r.trait_name,
                        "family_surname": r.family_surname,
                        "parent_names": r.parent_names,
                        "partner_name": r.partner_name,
                        "children_count": r.children_count,
                        "descendants_count": r.descendants_count,
                        "quests_completed": r.quests_completed,
                        "monsters_defeated": r.monsters_defeated,
                        "titles_count": len(r.titles),
                    }
                    for r in ow_registry
                ],
            },
            "logistics_survival": {
                "unique_parties_formed": len(seen_party_ids),
                "in_party_deaths": in_party_deaths,
                "in_party_causes": in_party_causes,
                "emergency_disbands": len(disbanded_emergency_ids),
                "parties_wiped": len(wiped_party_ids),
                "unique_caravans_launched": len(seen_caravan_ids),
                "caravan_deaths": caravan_deaths,
                "caravan_causes": caravan_causes,
                "expedition_estates_created": len(exp_estates),
                "expedition_estates_claimed": claimed_exp_estates,
                "expedition_estates_recovered_ledger": ledger.expedition_estates_recovered,
            },
            "conservation": {
                "total_currency_copper": econ.total_currency_copper,
                "expected_currency_copper": expected_curr,
                "currency_diff": currency_diff,
                "quest_escrow_deposited": ledger.quest_escrow_deposited,
                "quest_escrow_paid": ledger.quest_escrow_paid,
                "quest_escrow_refunded": ledger.quest_escrow_refunded,
                "quest_escrow_active": actual_escrow,
                "quest_escrow_diff": quest_escrow_diff,
                "neg_tiles": neg_tiles,
                "neg_settlements": neg_settlements,
                "neg_cit_copper": neg_cit_copper,
                "neg_cit_inv": neg_cit_inv,
                "neg_estates": neg_estates,
                "observer_interventions": eng._active_world.intervention_count,
                "observer_resources_granted": ledger.observer_resources_granted,
            },
            "civilization_ki023_ki027": {
                "active_settlements": civic.active_settlements,
                "abandoned_settlements": civic.abandoned_settlements,
                "active_buildings": civic.total_buildings,
                "total_farms": civic.total_farms,
                "polities": civic.total_polities,
                "guilds": civic.active_guilds,
                "total_items": econ.total_items,
                "rarity_counts": dict(econ.rarity_counts),
                "awakened_living": arc.awakened_living,
                "awakening_rate_pct": awakening_rate_pct,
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
                "labyrinth_discovered": leg.labyrinth_discovered,
                "labyrinth_deepest_cleared": leg.labyrinth_deepest_cleared,
                "labyrinth_expeditions": leg.labyrinth_expeditions,
                "guardians_defeated": leg.guardians_defeated,
                "combat_encounters": leg.combat_encounters_total,
                "combat_casualties": leg.combat_casualties_total,
                "legendary_artifacts": leg.legendary_artifacts_count,
                "mythic_artifacts": leg.mythic_artifacts_count,
                "divine_artifacts": leg.divine_artifacts_count,
                "diplomatic_alliances": leg.diplomatic_alliances,
                "disasters_recorded": len(eng._disasters),
                "hall_of_legends_entries": len(hall),
            },
            "narration_independence": {
                "narr_deterministic_identical": narr_deterministic_identical,
                "ollama_unreachable_fallback_ok": ollama_unreachable_fallback_ok,
                "ollama_mock_readonly_ok": ollama_mock_readonly_ok,
                "narration_state_independent": narration_state_independent,
                "era_fact_hash": chr1.source_fact_hash,
                "simulation_hash": eng._active_world.simulation_hash,
            },
        }


def main() -> None:
    if "--smoke" in sys.argv:
        res = run_fan_100y_verification(years=1)
        print(
            "SMOKE 1Y OK:",
            "pop_exact=", res["demographics"]["population_accounting_exact"],
            "curr_diff=", res["conservation"]["currency_diff"],
            "esc_diff=", res["conservation"]["quest_escrow_diff"],
            "narr_indep=", res["narration_independence"]["narration_state_independent"],
            flush=True,
        )
        return

    print("Starting isolated 100-year FAN-100Y-S1 (ARCANA-BENCH-01) v0.9.0-rc verification...", flush=True)
    res = run_fan_100y_verification(years=100)
    out_path = Path(r"c:\Projects\Prometheus\backend\tests\v09_fan100y_results.json")
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"Saved 100-year results to {out_path}", flush=True)
    print(json.dumps(res, indent=2), flush=True)


if __name__ == "__main__":
    main()
