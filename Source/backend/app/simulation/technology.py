"""Organic Scientific & Arcane Technology Research, Local Diffusion, Knowledge Loss & 5 Early Magitech Systems (v0.7)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    MANA_CRYSTAL_CHARGE_UNIT,
    TECHNOLOGIES_REGISTRY_PATH,
)
from app.models.schemas import (
    BuildingData,
    CitizenData,
    CitizenPersonalEvent,
    HistoricalDiscoveryRecord,
    MagitechDeviceData,
    MagitechDeviceDefinition,
    NotificationCategoryType,
    ResearchProjectData,
    SettlementData,
    SettlementHistoryEntry,
    SettlementTechRecord,
    TechnologyDefinition,
    TileData,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.enchanting import get_unique_skill_bonus
from app.simulation.magic import get_active_buff_magnitude
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG


def _add_sett_history(settlement: SettlementData, tick: int, category: str, message: str) -> None:
    settlement.recent_history.insert(0, SettlementHistoryEntry(tick=tick, category=category, message=message))
    if len(settlement.recent_history) > 25:
        del settlement.recent_history[25:]


class TechnologyRegistry:
    """Data-driven loader for the 10 Scientific + 6 Arcane/Magitech technologies and 4 civic Magitech devices."""

    def __init__(self, path: Path = TECHNOLOGIES_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.technologies: Dict[str, TechnologyDefinition] = {
            t["id"]: TechnologyDefinition(**t) for t in raw["technologies"]
        }
        self.magitech_devices: Dict[str, MagitechDeviceDefinition] = {
            m["id"]: MagitechDeviceDefinition(**m) for m in raw["magitech_devices"]
        }


class TechnologySystem:
    """
    Drives organic settlement research (never purely time-gated!), strict theme separation
    (Scientific works in BOTH themes; Arcane/Magitech strictly High Fantasy only),
    local trade/migration knowledge diffusion, knowledge loss with permanent discovery logs,
    and all 5 Early Magitech systems (Mana Crystal + 4 powered civic devices with zero self-recharge).
    """

    def __init__(self, registry: Optional[TechnologyRegistry] = None) -> None:
        self.registry = registry or TechnologyRegistry()

    def active_magitech_map(self, devices: Dict[str, MagitechDeviceData]) -> Dict[str, Set[str]]:
        out: Dict[str, Set[str]] = {}
        for d in devices.values():
            if d.status == "active":
                out.setdefault(d.settlement_id, set()).add(d.device_type)
        return out

    def step_research_and_magitech(
        self,
        world_id: str,
        world_theme: str,
        world_seed: str,
        tick: int,
        settlements: Dict[str, SettlementData],
        buildings_by_settlement: Dict[str, List[BuildingData]],
        residents_by_settlement: Dict[str, List[CitizenData]],
        tiles: List[TileData],
        width: int,
        research_projects: Dict[str, ResearchProjectData],
        settlement_tech_records: Dict[str, List[SettlementTechRecord]],
        magitech_devices: Dict[str, MagitechDeviceData],
        historical_discoveries: List[HistoricalDiscoveryRecord],
        mana_system: ManaSystem,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_settlements: Set[str],
        dirty_citizens: Set[str],
        dirty_projects: Set[str],
        dirty_magitech: Set[str],
        dirty_tiles: Set[int],
        ledger: Optional[ResourceLedger] = None,
    ) -> Tuple[int, int]:
        """
        Run every 15 ticks:
        1) Start & advance organic settlement research projects.
        2) In High Fantasy worlds only: craft/charge Mana Crystals, install eligible Magitech devices,
           and enforce real stored-mana upkeep (devices become dormant when charge runs dry).
        Returns (new_techs_completed, new_magitech_built).
        """
        techs_completed = 0
        magitech_built = 0

        active_proj_by_sett: Dict[str, ResearchProjectData] = {
            p.settlement_id: p for p in research_projects.values() if p.status == "active"
        }
        devices_by_sett: Dict[str, List[MagitechDeviceData]] = {}
        for d in magitech_devices.values():
            devices_by_sett.setdefault(d.settlement_id, []).append(d)

        for sett in settlements.values():
            if sett.status == "abandoned":
                # Mark abandoned settlement's active research project abandoned
                ap = active_proj_by_sett.get(sett.id)
                if ap is not None:
                    ap.status = "abandoned"
                    dirty_projects.add(ap.id)
                for dev in devices_by_sett.get(sett.id, ()):
                    if dev.status != "dormant":
                        dev.status = "dormant"
                        dirty_magitech.add(dev.id)
                continue

            residents = residents_by_settlement.get(sett.id, [])
            if len(residents) < 2:
                continue
            blds = buildings_by_settlement.get(sett.id, [])
            complete_blds = {b.building_type for b in blds if b.status == "complete"}
            sett_devs = devices_by_sett.get(sett.id, [])
            active_dev_types = {d.device_type for d in sett_devs if d.status == "active"}

            # 1. Research project selection & advancement
            proj = active_proj_by_sett.get(sett.id)
            if proj is None:
                cand = self._select_eligible_tech(
                    world_theme=world_theme,
                    world_seed=world_seed,
                    tick=tick,
                    settlement=sett,
                    complete_buildings=complete_blds,
                    residents=residents,
                )
                if cand is not None:
                    lead = self._pick_research_lead(residents, cand)
                    pid = f"proj_{sett.id}_{cand.id}_{tick}"
                    proj = ResearchProjectData(
                        id=pid,
                        world_id=world_id,
                        settlement_id=sett.id,
                        settlement_name=sett.name,
                        target_kind="technology",
                        target_id=cand.id,
                        target_name=cand.name,
                        track=cand.track,
                        progress=0.0,
                        required_progress=cand.research_cost,
                        lead_citizen_id=lead.id if lead else None,
                        lead_citizen_name=lead.name if lead else None,
                        contributors_count=min(6, len(residents)),
                        started_tick=tick,
                        status="active",
                    )
                    research_projects[pid] = proj
                    active_proj_by_sett[sett.id] = proj
                    dirty_projects.add(pid)
            else:
                tdef = self.registry.technologies.get(proj.target_id)
                if tdef is None or (world_theme != "high_fantasy_isekai" and tdef.track != "scientific"):
                    proj.status = "abandoned"
                    dirty_projects.add(proj.id)
                else:
                    gain, lead = self._compute_research_progress(
                        settlement=sett,
                        tdef=tdef,
                        complete_buildings=complete_blds,
                        active_dev_types=active_dev_types,
                        residents=residents,
                        tick=tick,
                    )
                    if gain > 0.0:
                        proj.progress = round(min(proj.required_progress, proj.progress + gain), 2)
                        if lead is not None:
                            proj.lead_citizen_id = lead.id
                            proj.lead_citizen_name = lead.name
                        proj.contributors_count = min(8, sum(1 for r in residents if r.life_stage not in ("infancy", "childhood")))
                        dirty_projects.add(proj.id)

                        if proj.progress >= proj.required_progress:
                            self._complete_technology(
                                world_id=world_id,
                                tick=tick,
                                settlement=sett,
                                proj=proj,
                                tdef=tdef,
                                lead=lead,
                                settlement_tech_records=settlement_tech_records,
                                historical_discoveries=historical_discoveries,
                                progression=progression,
                                notifications=notifications,
                                dirty_settlements=dirty_settlements,
                                dirty_citizens=dirty_citizens,
                            )
                            techs_completed += 1

            # 2. Early Magitech operations (strictly High Fantasy–Isekai ONLY!)
            if world_theme == "high_fantasy_isekai":
                # 2a. Mana Crystal crafting/charging (consumes real minerals + personal mana + tile mana; never self-recharges)
                if (
                    "mana_crystallization" in sett.discovered_tech_ids
                    and ("basic_workshop" in complete_blds or "arcane_academy" in complete_blds)
                    and sett.mana_crystal_charge <= sett.mana_crystal_capacity - MANA_CRYSTAL_CHARGE_UNIT
                    and sett.reserves.minerals >= 1
                ):
                    self._try_charge_mana_crystal(
                        tick=tick,
                        settlement=sett,
                        residents=residents,
                        tiles=tiles,
                        width=width,
                        mana_system=mana_system,
                        progression=progression,
                        notifications=notifications,
                        dirty_settlements=dirty_settlements,
                        dirty_citizens=dirty_citizens,
                        dirty_tiles=dirty_tiles,
                        ledger=ledger,
                    )

                # 2b. Install eligible civic Magitech device (consumes real materials)
                if self._try_install_magitech_device(
                    world_id=world_id,
                    tick=tick,
                    settlement=sett,
                    complete_buildings=complete_blds,
                    residents=residents,
                    existing_devices=sett_devs,
                    magitech_devices=magitech_devices,
                    historical_discoveries=historical_discoveries,
                    progression=progression,
                    notifications=notifications,
                    dirty_settlements=dirty_settlements,
                    dirty_citizens=dirty_citizens,
                    dirty_magitech=dirty_magitech,
                    ledger=ledger,
                ):
                    magitech_built += 1

                # 2c. Upkeep drain & dormancy enforcement (15 ticks = 1/6 of a 90-tick season)
                has_architect = any(
                    get_unique_skill_bonus(r, "magitech_efficiency_mult") > 0.0 for r in residents
                )
                upkeep_mult = 0.80 if has_architect else 1.0
                for dev in devices_by_sett.get(sett.id, ()):
                    slice_cost = round((dev.mana_upkeep_season / 6.0) * upkeep_mult, 3)
                    if sett.mana_crystal_charge >= slice_cost:
                        sett.mana_crystal_charge = round(max(0.0, sett.mana_crystal_charge - slice_cost), 3)
                        dev.status = "active"
                        dev.cycles_operated += 1
                        dev.last_powered_tick = tick
                        if ledger is not None:
                            ledger.mana_spent_magitech = round(ledger.mana_spent_magitech + slice_cost, 3)
                            ledger.magitech_cycles += 1
                        dirty_settlements.add(sett.id)
                        dirty_magitech.add(dev.id)
                    else:
                        if dev.status != "dormant":
                            dev.status = "dormant"
                            _add_sett_history(sett, tick, "MAGITECH", f"{dev.name} entered dormant state (insufficient Mana Crystal charge).")
                            dirty_settlements.add(sett.id)
                            dirty_magitech.add(dev.id)

        return techs_completed, magitech_built

    def _select_eligible_tech(
        self,
        world_theme: str,
        world_seed: str,
        tick: int,
        settlement: SettlementData,
        complete_buildings: Set[str],
        residents: List[CitizenData],
    ) -> Optional[TechnologyDefinition]:
        """Select an eligible undiscovered technology grounded in real buildings, materials, and skills."""
        discovered = set(settlement.discovered_tech_ids)
        resident_skills: Set[str] = {
            s.skill_id for r in residents for s in r.skills
        }
        has_awakened = any(r.magical_awakened for r in residents)
        candidates: List[TechnologyDefinition] = []

        for tdef in self.registry.technologies.values():
            if tdef.id in discovered:
                continue
            # Strict theme separation
            if world_theme != "high_fantasy_isekai" and tdef.track != "scientific":
                continue
            if tdef.track in ("arcane", "magitech") and not has_awakened:
                continue
            if any(pr not in discovered for pr in tdef.prerequisites):
                continue
            if any(rb not in complete_buildings for rb in tdef.required_buildings):
                continue
            # Require actual supporting material availability in settlement reserves or residents
            mats_ok = True
            for res_k in tdef.required_resources:
                s_amt = int(getattr(settlement.reserves, res_k, 0))
                r_amt = sum(int(r.inventory.get(res_k, 0)) for r in residents[:15])
                if s_amt + r_amt <= 0:
                    mats_ok = False
                    break
            if not mats_ok:
                continue
            # Require at least one resident with one of the relevant practical skills
            if tdef.required_skills and not any(sk in resident_skills for sk in tdef.required_skills):
                continue
            candidates.append(tdef)

        if not candidates:
            return None
        # Deterministic organic specialization: prefer lower tiers, weighted by local settlement seed
        candidates.sort(key=lambda t: (t.tier, t.id))
        min_tier = candidates[0].tier
        tier_pool = [t for t in candidates if t.tier == min_tier]
        rng = FastRNG.from_stream(world_seed, f"tech_pick_v07:{tick}:{settlement.id}")
        return tier_pool[rng.randint(0, len(tier_pool) - 1)]

    @staticmethod
    def _pick_research_lead(residents: List[CitizenData], tdef: TechnologyDefinition) -> Optional[CitizenData]:
        adults = [r for r in residents if r.life_stage not in ("infancy", "childhood")]
        if not adults:
            return None
        def score(r: CitizenData) -> float:
            s = r.aptitudes.learning * 1.2 + (r.attributes.INT / 25.0)
            if tdef.track in ("arcane", "magitech"):
                s += (0.8 if r.magical_awakened else 0.0) + r.aptitudes.magical
            if any(sk.skill_id in tdef.required_skills for sk in r.skills):
                s += 0.6
            return s
        adults.sort(key=lambda r: (-score(r), r.id))
        return adults[0]

    @staticmethod
    def _compute_research_progress(
        settlement: SettlementData,
        tdef: TechnologyDefinition,
        complete_buildings: Set[str],
        active_dev_types: Set[str],
        residents: List[CitizenData],
        tick: int,
    ) -> Tuple[float, Optional[CitizenData]]:
        lead = TechnologySystem._pick_research_lead(residents, tdef)
        if lead is None:
            return 0.0, None
        # Progress over 15 ticks: ~2.8-9.5 points depending on scholars, halls, academies, buffs, tech
        scholars = [
            r for r in residents
            if r.life_stage not in ("infancy", "childhood")
            and (r.aptitudes.learning >= 0.45 or r.magical_awakened or any(sk.skill_id in tdef.required_skills for sk in r.skills))
        ]
        base = 1.6 + min(4.2, len(scholars) * 0.45) + lead.aptitudes.learning * 1.4
        mult = 1.0
        if "learning_hall" in complete_buildings:
            mult += 0.30
        if "arcane_academy" in complete_buildings and tdef.track in ("arcane", "magitech"):
            mult += 0.45
        if "natural_philosophy" in settlement.discovered_tech_ids:
            mult += 0.25
        if "mana_lamps" in active_dev_types:
            mult += 0.12
        mult += get_active_buff_magnitude(lead, "research_boost", tick)
        if tdef.track in ("arcane", "magitech"):
            mult += get_active_buff_magnitude(lead, "discovery_boost", tick)
        mult += get_unique_skill_bonus(lead, "research_speed_mult")
        if tdef.track == "magitech":
            mult += get_unique_skill_bonus(lead, "magitech_efficiency_mult")
        return round(base * mult, 2), lead

    @staticmethod
    def _complete_technology(
        world_id: str,
        tick: int,
        settlement: SettlementData,
        proj: ResearchProjectData,
        tdef: TechnologyDefinition,
        lead: Optional[CitizenData],
        settlement_tech_records: Dict[str, List[SettlementTechRecord]],
        historical_discoveries: List[HistoricalDiscoveryRecord],
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_settlements: Set[str],
        dirty_citizens: Set[str],
    ) -> None:
        proj.status = "completed"
        proj.completed_tick = tick
        if tdef.id not in settlement.discovered_tech_ids:
            settlement.discovered_tech_ids.append(tdef.id)
        settlement_tech_records.setdefault(settlement.id, []).append(
            SettlementTechRecord(
                tech_id=tdef.id,
                name=tdef.name,
                track=tdef.track,
                discovered_tick=tick,
                discovered_by_id=lead.id if lead else None,
                discovered_by_name=lead.name if lead else "",
                source="research",
            )
        )
        _add_sett_history(settlement, tick, "TECHNOLOGY", f"Discovered {tdef.name} ({tdef.track.title()}): {tdef.effect_summary}.")
        dirty_settlements.add(settlement.id)

        first_in_world = not any(d.kind == "technology" and d.ref_id == tdef.id for d in historical_discoveries)
        if first_in_world:
            historical_discoveries.append(
                HistoricalDiscoveryRecord(
                    id=f"disc_tech_{tdef.id}_{tick}",
                    world_id=world_id,
                    kind="technology",
                    ref_id=tdef.id,
                    name=tdef.name,
                    discoverer_id=lead.id if lead else None,
                    discoverer_name=lead.name if lead else settlement.name,
                    settlement_id=settlement.id,
                    settlement_name=settlement.name,
                    tick=tick,
                    currently_preserved=True,
                    details=f"{tdef.track.title()} Tier {tdef.tier}: {tdef.effect_summary}",
                )
            )
        if lead is not None:
            lead.tech_breakthroughs_count += 1
            progression.award_skill_xp(lead, "learning", 10.0, tick, notifications)
            if tdef.track == "magitech":
                progression.award_skill_xp(lead, "magitech_engineering", 12.0, tick, notifications)
            elif tdef.track == "arcane":
                progression.award_skill_xp(lead, "magic_arcane", 8.0, tick, notifications)
            progression.award_experience(lead, 15.0, tick, f"Discovered {tdef.name}", notifications)
            if first_in_world:
                progression.grant_title(
                    lead, "tech_pioneer", tick, f"Pioneered {tdef.name} in {settlement.name}", notifications
                )
            lead.recent_events.insert(
                0, CitizenPersonalEvent(tick=tick, message=f"Led discovery of {tdef.name} at {settlement.name}.")
            )
            if len(lead.recent_events) > 20:
                del lead.recent_events[20:]
            dirty_citizens.add(lead.id)

        notifications.append(
            (
                "TECHNOLOGY_DISCOVERED",
                f"TECHNOLOGY — {tdef.name}",
                f"{settlement.name} discovered [{tdef.name}] ({tdef.track.title()}): {tdef.effect_summary}.",
                lead.id if lead else None,
            )
        )

    @staticmethod
    def _try_charge_mana_crystal(
        tick: int,
        settlement: SettlementData,
        residents: List[CitizenData],
        tiles: List[TileData],
        width: int,
        mana_system: ManaSystem,
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_settlements: Set[str],
        dirty_citizens: Set[str],
        dirty_tiles: Set[int],
        ledger: Optional[ResourceLedger],
    ) -> bool:
        """
        Craft/charge a Mana Crystal unit from 1 real mineral + 18 personal MP + 12 real tile mana
        (= 30 total real mana) -> +25.0 settlement mana_crystal_charge (strict 5.0 thermal loss!).
        """
        tile_idx = settlement.y * width + settlement.x
        tile = tiles[tile_idx]
        if (tile.mana_reserve or 0.0) < 12.0 or settlement.reserves.minerals < 1:
            return False
        charger = next(
            (r for r in residents if r.magical_awakened and r.mana >= 18.0 and r.mana_fatigue < 0.70),
            None,
        )
        if charger is None:
            return False

        settlement.reserves.minerals -= 1
        charger.mana = round(max(0.0, charger.mana - 18.0), 2)
        charger.mana_fatigue = round(min(1.0, charger.mana_fatigue + 0.08), 4)
        drawn = mana_system.draw_tile_mana(tile, 12.0, tile_idx=tile_idx, ledger=ledger)
        if drawn < 11.5:
            # Refund safely if tile couldn't supply full charge
            settlement.reserves.minerals += 1
            charger.mana = round(min(charger.max_mana, charger.mana + 18.0), 2)
            return False

        space = max(0.0, settlement.mana_crystal_capacity - settlement.mana_crystal_charge)
        added = round(min(space, MANA_CRYSTAL_CHARGE_UNIT), 2)
        settlement.mana_crystal_charge = round(settlement.mana_crystal_charge + added, 2)
        if ledger is not None:
            ledger.crafted_inputs_consumed += 1
            ledger.mana_charged_crystals = round(ledger.mana_charged_crystals + added, 3)

        progression.award_skill_xp(charger, "magitech_engineering", 4.0, tick, notifications)
        progression.award_skill_xp(charger, "mana_control", 2.5, tick, notifications)
        dirty_settlements.add(settlement.id)
        dirty_citizens.add(charger.id)
        dirty_tiles.add(tile_idx)
        return True

    def _try_install_magitech_device(
        self,
        world_id: str,
        tick: int,
        settlement: SettlementData,
        complete_buildings: Set[str],
        residents: List[CitizenData],
        existing_devices: List[MagitechDeviceData],
        magitech_devices: Dict[str, MagitechDeviceData],
        historical_discoveries: List[HistoricalDiscoveryRecord],
        progression: ProgressionSystem,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        dirty_settlements: Set[str],
        dirty_citizens: Set[str],
        dirty_magitech: Set[str],
        ledger: Optional[ResourceLedger],
    ) -> bool:
        existing_types = {d.device_type for d in existing_devices}
        builder = next(
            (r for r in residents if r.magical_awakened and r.life_stage not in ("infancy", "childhood")),
            None,
        )
        if builder is None:
            return False

        for mdef in self.registry.magitech_devices.values():
            if mdef.id in existing_types:
                continue
            if mdef.required_tech not in settlement.discovered_tech_ids:
                continue
            if mdef.required_building not in complete_buildings:
                continue
            # Require actual materials in settlement reserves
            if any(int(getattr(settlement.reserves, k, 0)) < v for k, v in mdef.material_costs.items()):
                continue
            # Require at least one season's initial crystal charge so it doesn't build completely unpowered
            if settlement.mana_crystal_charge < mdef.mana_upkeep_season:
                continue

            for k, v in mdef.material_costs.items():
                setattr(settlement.reserves, k, max(0, int(getattr(settlement.reserves, k, 0)) - v))
                if ledger is not None:
                    ledger.spent_on_construction += v

            did = f"mgt_{settlement.id}_{mdef.id}"
            dev = MagitechDeviceData(
                id=did,
                world_id=world_id,
                settlement_id=settlement.id,
                settlement_name=settlement.name,
                device_type=mdef.id,
                name=mdef.name,
                status="active",
                mana_upkeep_season=mdef.mana_upkeep_season,
                installed_tick=tick,
                cycles_operated=0,
                last_powered_tick=tick,
            )
            magitech_devices[did] = dev
            existing_devices.append(dev)

            _add_sett_history(settlement, tick, "MAGITECH", f"Installed {mdef.name}: {mdef.effect_summary}.")
            progression.award_skill_xp(builder, "magitech_engineering", 12.0, tick, notifications)
            progression.grant_title(
                builder, "magitech_artificer", tick, f"Installed {mdef.name} in {settlement.name}", notifications
            )
            if not any(d.kind == "magitech" and d.ref_id == mdef.id for d in historical_discoveries):
                historical_discoveries.append(
                    HistoricalDiscoveryRecord(
                        id=f"disc_mgt_{mdef.id}_{tick}",
                        world_id=world_id,
                        kind="magitech",
                        ref_id=mdef.id,
                        name=mdef.name,
                        discoverer_id=builder.id,
                        discoverer_name=builder.name,
                        settlement_id=settlement.id,
                        settlement_name=settlement.name,
                        tick=tick,
                        currently_preserved=True,
                        details=mdef.effect_summary,
                    )
                )
            notifications.append(
                (
                    "MAGITECH_DEVELOPED",
                    f"MAGITECH — {mdef.name}",
                    f"{settlement.name} constructed [{mdef.name}] ({mdef.effect_summary}).",
                    builder.id,
                )
            )
            dirty_settlements.add(settlement.id)
            dirty_citizens.add(builder.id)
            dirty_magitech.add(did)
            return True
        return False

    def diffuse_knowledge_via_trade(
        self,
        world_theme: str,
        world_seed: str,
        tick: int,
        origin: SettlementData,
        dest: SettlementData,
        dest_buildings: List[BuildingData],
        settlement_tech_records: Dict[str, List[SettlementTechRecord]],
        dirty_settlements: Set[str],
    ) -> Optional[str]:
        """
        Local knowledge diffusion strictly along physical trade caravans (zero global unlocks).
        May copy ONE eligible technology or archived spell from origin -> dest if prerequisites are met.
        """
        rng = FastRNG.from_stream(world_seed, f"trade_diffuse_v07:{tick}:{origin.id}:{dest.id}")
        dest_techs = set(dest.discovered_tech_ids)

        # 1. Try technology diffusion (requires destination to satisfy prerequisites)
        transferable_techs = [
            tid for tid in origin.discovered_tech_ids
            if tid not in dest_techs
            and tid in self.registry.technologies
            and (world_theme == "high_fantasy_isekai" or self.registry.technologies[tid].track == "scientific")
            and all(p in dest_techs for p in self.registry.technologies[tid].prerequisites)
        ]
        if transferable_techs and rng.random() < 0.22:
            tid = transferable_techs[0]
            tdef = self.registry.technologies[tid]
            dest.discovered_tech_ids.append(tid)
            settlement_tech_records.setdefault(dest.id, []).append(
                SettlementTechRecord(
                    tech_id=tid,
                    name=tdef.name,
                    track=tdef.track,
                    discovered_tick=tick,
                    discovered_by_name=f"Caravan from {origin.name}",
                    source=f"trade:{origin.name}",
                )
            )
            _add_sett_history(dest, tick, "TECHNOLOGY", f"Adopted {tdef.name} via trade contact with {origin.name}.")
            dirty_settlements.add(dest.id)
            return f"Diffused technology {tdef.name} from {origin.name} to {dest.name}."

        # 2. Try spell archive diffusion in High Fantasy worlds if destination has a Learning Hall or Arcane Academy
        if world_theme == "high_fantasy_isekai" and origin.spell_archive:
            has_hall = any(
                b.building_type in ("learning_hall", "arcane_academy") and b.status == "complete"
                for b in dest_buildings
            )
            if has_hall:
                new_spells = [sp for sp in origin.spell_archive if sp not in dest.spell_archive]
                if new_spells and rng.random() < 0.16:
                    sp_id = new_spells[0]
                    dest.spell_archive.append(sp_id)
                    _add_sett_history(dest, tick, "ARCANA", f"Copied spell record [{sp_id}] from {origin.name} trade envoy.")
                    dirty_settlements.add(dest.id)
                    return f"Copied spell record {sp_id} from {origin.name} to {dest.name}."
        return None

    @staticmethod
    def handle_settlement_collapse(settlement: SettlementData) -> None:
        """
        When a settlement collapses/is abandoned, practical knowledge can be lost
        (Written Archives preserves up to half of practical techs; unarchived records are lost
        while HistoricalDiscoveryRecords stay permanently preserved in world history!).
        """
        if "written_archives" in settlement.discovered_tech_ids:
            # Even with written archives, collapsed settlements stop holding active practical knowledge
            settlement.spell_archive = settlement.spell_archive[:1]
        else:
            settlement.spell_archive.clear()
        settlement.mana_crystal_charge = 0.0

    @staticmethod
    def refresh_knowledge_preservation(
        settlements: Dict[str, SettlementData],
        living_citizens: List[CitizenData],
        historical_discoveries: List[HistoricalDiscoveryRecord],
    ) -> None:
        """Update currently_preserved flags on permanent historical discovery records."""
        if not historical_discoveries:
            return
        active_spells: Set[str] = set()
        active_techs: Set[str] = set()
        for sett in settlements.values():
            if sett.status != "abandoned":
                active_spells.update(sett.spell_archive)
                active_techs.update(sett.discovered_tech_ids)
        for c in living_citizens:
            if c.life_status == "alive":
                for sp in c.known_spells:
                    active_spells.add(sp.spell_id)
        for rec in historical_discoveries:
            if rec.kind == "spell":
                rec.currently_preserved = rec.ref_id in active_spells
            elif rec.kind == "technology":
                rec.currently_preserved = rec.ref_id in active_techs
