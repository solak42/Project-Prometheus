"""Bounded, confirmed, strictly audited Observer Intervention System for v0.9: Otherworld."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import (
    BLESSING_DEFAULT_DURATION_TICKS,
    SANCTUARY_DEFAULT_DURATION_TICKS,
    SANCTUARY_DEFAULT_RADIUS,
)
from app.models.schemas import (
    ActiveSpellBuff,
    CitizenData,
    CitizenPersonalEvent,
    ExecuteInterventionRequest,
    NotificationCategoryType,
    ObserverInterventionData,
    SanctuaryWardData,
    SettlementData,
    TileData,
    WorldMetadata,
)
from app.simulation.agriculture import ResourceLedger, settlement_material_used
from app.simulation.otherworld import OtherworldSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.species import SpeciesRegistry
from app.storage.database import utc_now_iso

_ALLOWED_GRANT_RESOURCES = ("food", "water", "timber", "stone")


class ObserverInterventionSystem:
    """
    Executes strictly bounded, explicitly authorized observer interventions ONLY when
    world.observer_mode == 'intervention_enabled' and req.confirmed == True.
    Every action is immutably logged with exact tick, parameters, ledger delta, and
    [INTERVENTION] stamp, and never grants immortality, undocumented resources, or forced victories.
    """

    def __init__(self, otherworld_system: OtherworldSystem) -> None:
        self.otherworld = otherworld_system

    def execute_intervention(
        self,
        req: ExecuteInterventionRequest,
        world: WorldMetadata,
        tick: int,
        tiles: List[TileData],
        living_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        settlements: Dict[str, SettlementData],
        sanctuary_wards: Dict[str, SanctuaryWardData],
        species_registry: SpeciesRegistry,
        progression: ProgressionSystem,
        ledger: ResourceLedger,
        dirty_tiles: Set[int],
        dirty_citizens: Set[str],
        dirty_settlements: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
    ) -> Tuple[ObserverInterventionData, Optional[CitizenData], bool]:
        """
        Validate and execute a single audited observer intervention.
        Returns (ObserverInterventionData, optional_newly_summoned_citizen, sanctuaries_changed).
        """
        if world.observer_mode != "intervention_enabled":
            raise PermissionError(
                "World is in Observe Only mode. Explicitly enable Intervention Mode before issuing interventions."
            )
        if not req.confirmed:
            raise ValueError("Every observer intervention requires explicit confirmation (confirmed=true).")

        itype = req.intervention_type
        is_fantasy = world.world_theme == "high_fantasy_isekai"
        if itype in ("summon_otherworlder", "sanctuary_ward", "mana_disturbance") and not is_fantasy:
            raise ValueError(
                f"Intervention '{itype}' is supernatural and forbidden in Natural Civilization worlds."
            )

        iid = f"intv-{tick}-{world.intervention_count + 1:04d}"
        now_iso = utc_now_iso()
        new_citizen: Optional[CitizenData] = None
        sanctuaries_changed = False
        target_type = "world"
        target_id: Optional[str] = None
        tx: Optional[int] = req.x
        ty: Optional[int] = req.y
        params: Dict[str, Any] = {}
        ledger_delta: Dict[str, Any] = {}
        summary = ""

        if itype == "summon_otherworlder":
            living_ow = sum(
                1 for c in living_citizens if c.origin_kind != "native" and c.life_status == "alive"
            )
            cap = self.otherworld.max_living_otherworlders(len(living_citizens))
            if living_ow >= cap:
                raise ValueError(
                    f"Concurrent living Otherworlder cap reached ({living_ow}/{cap} for "
                    f"{len(living_citizens)} living souls). Existing souls are never culled; "
                    f"wait for population growth or natural turnover before summoning another."
                )
            # Resolve valid passable land tile
            if tx is None or ty is None:
                # Default to a passable tile near the first active settlement or center land tile
                first_s = next((s for s in settlements.values() if s.status != "abandoned"), None)
                if first_s is not None:
                    tx, ty = first_s.x, first_s.y
                else:
                    lt = next((t for t in tiles if t.biome != "water"), tiles[0])
                    tx, ty = lt.x, lt.y
            if not (0 <= tx < world.width and 0 <= ty < world.height):
                raise ValueError(f"Coordinates ({tx},{ty}) are out of bounds.")
            if tiles[ty * world.width + tx].biome == "water":
                raise ValueError(f"Cannot summon an Otherworlder onto impassable water tile ({tx},{ty}).")

            new_citizen = self.otherworld.create_adult_otherworlder(
                world_id=world.id,
                seed=world.seed,
                tick=tick,
                origin_kind="summoned",
                x=tx,
                y=ty,
                existing_count=len(citizen_by_id),
                species_registry=species_registry,
                progression=progression,
                notifications=notifications,
                species_id=req.species_id,
                background_id=req.background_id,
                observer_influenced=True,
                stream_tag=f"observer_{world.intervention_count + 1}",
            )
            dirty_citizens.add(new_citizen.id)
            target_type = "citizen"
            target_id = new_citizen.id
            params = {
                "species_id": new_citizen.species_id,
                "background_id": new_citizen.otherworld_background_id,
                "trait_id": new_citizen.otherworld_trait_id,
            }
            bg = self.otherworld.registry.get_background(new_citizen.otherworld_background_id) or {}
            summary = (
                f"[INTERVENTION] Authorized Summoning brought {new_citizen.name} ({new_citizen.species_id}, "
                f"former {bg.get('name', 'Traveler')}, Lv.1) across the Veil at ({tx},{ty})."
            )

        elif itype == "grant_blessing":
            duration = max(15, min(60, int(req.duration_ticks or BLESSING_DEFAULT_DURATION_TICKS)))
            label = "Observer's Arcane Blessing" if is_fantasy else "Civic Morale Rally"
            affected: List[CitizenData] = []
            if req.target_citizen_id:
                c = citizen_by_id.get(req.target_citizen_id)
                if c is None or c.life_status != "alive":
                    raise ValueError("Target citizen not found or not alive.")
                affected = [c]
                target_type = "citizen"
                target_id = c.id
                tx, ty = c.x, c.y
            elif req.target_settlement_id:
                s = settlements.get(req.target_settlement_id)
                if s is None or s.status == "abandoned":
                    raise ValueError("Target settlement not found or abandoned.")
                affected = [
                    c for c in living_citizens if c.home_settlement_id == s.id and c.life_status == "alive"
                ][:20]
                target_type = "settlement"
                target_id = s.id
                tx, ty = s.x, s.y
            else:
                raise ValueError("grant_blessing requires either target_citizen_id or target_settlement_id.")

            for c in affected:
                # Replace any existing observer_blessing cleanly (no unbounded stacking!)
                c.active_buffs = [b for b in c.active_buffs if b.effect_type != "observer_blessing"]
                c.active_buffs.append(
                    ActiveSpellBuff(
                        spell_id="observer_blessing",
                        name=label,
                        effect_type="observer_blessing",
                        magnitude=0.12,
                        expires_tick=tick + duration,
                    )
                )
                c.stamina = min(c.max_stamina, round(c.stamina + 12.0, 1))
                c.needs.fatigue = min(1.0, round(c.needs.fatigue + 0.12, 4))
                c.observer_influenced = True
                c.milestones.insert(
                    0,
                    CitizenPersonalEvent(
                        tick=tick,
                        message=f"[INTERVENTION] Received {label} (+12% learning & recovery for {duration} ticks).",
                    ),
                )
                dirty_citizens.add(c.id)

            params = {"duration_ticks": duration, "affected_count": len(affected), "label": label}
            summary = (
                f"[INTERVENTION] {label} applied to {len(affected)} soul(s) "
                f"(+12% learning & fatigue relief for {duration} ticks; expires tick {tick + duration})."
            )

        elif itype == "sanctuary_ward":
            duration = max(20, min(90, int(req.duration_ticks or SANCTUARY_DEFAULT_DURATION_TICKS)))
            radius = SANCTUARY_DEFAULT_RADIUS
            ward_label = "Observer Sanctuary Ward"
            if req.target_settlement_id and req.target_settlement_id in settlements:
                s = settlements[req.target_settlement_id]
                tx, ty = s.x, s.y
                target_type = "settlement"
                target_id = s.id
                ward_label = f"Sanctuary of {s.name}"
            else:
                if tx is None or ty is None:
                    raise ValueError("sanctuary_ward requires target_settlement_id or (x, y) coordinates.")
                if not (0 <= tx < world.width and 0 <= ty < world.height):
                    raise ValueError(f"Coordinates ({tx},{ty}) are out of bounds.")
                target_type = "tile"
                target_id = f"{tx},{ty}"

            wid = f"ward-{tick}-{world.intervention_count + 1:04d}"
            sanctuary_wards[wid] = SanctuaryWardData(
                id=wid,
                world_id=world.id,
                x=tx,
                y=ty,
                radius=radius,
                started_tick=tick,
                expires_tick=tick + duration,
                label=ward_label,
            )
            sanctuaries_changed = True
            params = {"radius": radius, "duration_ticks": duration, "ward_id": wid}
            summary = (
                f"[INTERVENTION] {ward_label} raised at ({tx},{ty}) (radius {radius}, "
                f"{duration} ticks until tick {tick + duration}; deters wild monsters without deleting them)."
            )

        elif itype == "mana_disturbance":
            if req.target_settlement_id and req.target_settlement_id in settlements:
                s = settlements[req.target_settlement_id]
                tx, ty = s.x, s.y
                target_type = "settlement"
                target_id = s.id
            else:
                if tx is None or ty is None:
                    raise ValueError("mana_disturbance requires target_settlement_id or (x, y) coordinates.")
                if not (0 <= tx < world.width and 0 <= ty < world.height):
                    raise ValueError(f"Coordinates ({tx},{ty}) are out of bounds.")
                target_type = "tile"
                target_id = f"{tx},{ty}"

            delta = max(-35.0, min(35.0, float(req.mana_delta if req.mana_delta is not None else 20.0)))
            if abs(delta) < 0.5:
                raise ValueError("mana_delta must have magnitude >= 0.5.")
            net_injected = 0.0
            net_drained = 0.0
            tiles_touched = 0
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    if abs(dx) + abs(dy) > 3:
                        continue
                    nx, ny = tx + dx, ty + dy
                    if not (0 <= nx < world.width and 0 <= ny < world.height):
                        continue
                    idx = ny * world.width + nx
                    t = tiles[idx]
                    max_r = float(t.max_mana_reserve or round(20.0 + t.mana_concentration * 80.0, 1))
                    cur_r = float(t.mana_reserve if t.mana_reserve is not None else max_r)
                    new_r = round(max(0.0, min(max_r, cur_r + delta)), 2)
                    actual = round(new_r - cur_r, 3)
                    if abs(actual) > 0.0:
                        t.mana_reserve = new_r
                        dirty_tiles.add(idx)
                        tiles_touched += 1
                        if actual > 0.0:
                            net_injected = round(net_injected + actual, 3)
                        else:
                            net_drained = round(net_drained + abs(actual), 3)

            ledger.observer_mana_injected = round(ledger.observer_mana_injected + net_injected, 3)
            ledger.observer_mana_drained = round(ledger.observer_mana_drained + net_drained, 3)
            params = {"requested_delta": delta, "radius": 3, "tiles_touched": tiles_touched}
            ledger_delta = {
                "observer_mana_injected": net_injected,
                "observer_mana_drained": net_drained,
            }
            summary = (
                f"[INTERVENTION] Mana disturbance centered at ({tx},{ty}) across {tiles_touched} tiles "
                f"(+{net_injected:.1f} injected / -{net_drained:.1f} drained; audited in ResourceLedger)."
            )

        elif itype == "resource_grant":
            res_key = (req.resource_type or "food").lower()
            if res_key not in _ALLOWED_GRANT_RESOURCES:
                raise ValueError(f"resource_type must be one of {_ALLOWED_GRANT_RESOURCES}.")
            req_amt = max(5, min(40, int(req.amount if req.amount is not None else 20)))
            actual_granted = 0

            if req.target_settlement_id:
                s = settlements.get(req.target_settlement_id)
                if s is None or s.status == "abandoned":
                    raise ValueError("Target settlement not found or abandoned.")
                target_type = "settlement"
                target_id = s.id
                tx, ty = s.x, s.y
                if res_key == "food":
                    room = max(0, s.reserves.food_capacity - (s.reserves.food + s.reserves.preserved_food))
                    actual_granted = min(req_amt, room)
                    s.reserves.food += actual_granted
                elif res_key == "water":
                    room = max(0, s.reserves.water_capacity - s.reserves.water)
                    actual_granted = min(req_amt, room)
                    s.reserves.water += actual_granted
                else:
                    room = max(0, s.reserves.material_capacity - settlement_material_used(s))
                    actual_granted = min(req_amt, room)
                    setattr(s.reserves, res_key, int(getattr(s.reserves, res_key, 0)) + actual_granted)
                if actual_granted > 0:
                    dirty_settlements.add(s.id)
                target_label = s.name
            else:
                if tx is None or ty is None:
                    raise ValueError("resource_grant requires target_settlement_id or (x, y) coordinates.")
                if not (0 <= tx < world.width and 0 <= ty < world.height):
                    raise ValueError(f"Coordinates ({tx},{ty}) are out of bounds.")
                idx = ty * world.width + tx
                t = tiles[idx]
                if t.biome == "water":
                    raise ValueError("Cannot grant land resources onto an ocean/water tile.")
                target_type = "tile"
                target_id = f"{tx},{ty}"
                if res_key == "water":
                    cap = max(t.max_freshwater_amount, 30)
                    t.max_freshwater_amount = cap
                    room = max(0, cap - t.freshwater_amount)
                    actual_granted = min(req_amt, room)
                    t.freshwater_amount += actual_granted
                    if t.water_kind == "land" and actual_granted > 0:
                        t.water_kind = "spring"
                else:
                    mapped = "forage" if res_key == "food" else res_key
                    if t.resource_type in ("none", mapped):
                        t.resource_type = mapped  # type: ignore[assignment]
                        cap = max(int(t.max_resource_amount or 0), 40)
                        t.max_resource_amount = cap
                        room = max(0, cap - t.resource_amount)
                        actual_granted = min(req_amt, room)
                        t.resource_amount += actual_granted
                if actual_granted > 0:
                    dirty_tiles.add(idx)
                target_label = f"tile ({tx},{ty})"

            ledger.observer_resources_granted += actual_granted
            params = {"resource_type": res_key, "requested": req_amt, "granted": actual_granted}
            ledger_delta = {"observer_resources_granted": actual_granted, "resource": res_key}
            summary = (
                f"[INTERVENTION] Audited supply grant of +{actual_granted} {res_key} to {target_label} "
                f"(capacity-clamped; recorded in ResourceLedger.observer_resources_granted)."
            )
        else:
            raise ValueError(f"Unsupported intervention_type '{itype}'.")

        record = ObserverInterventionData(
            id=iid,
            world_id=world.id,
            tick=tick,
            intervention_type=itype,
            target_type=target_type,
            target_id=target_id,
            x=tx,
            y=ty,
            parameters=params,
            effect_summary=summary,
            ledger_delta=ledger_delta,
            created_at=now_iso,
        )
        notifications.append(
            ("OBSERVER_INTERVENTION", f"OBSERVER INTERVENTION — {itype.replace('_', ' ').title()}", summary, target_id if target_type == "citizen" else None)
        )
        return record, new_citizen, sanctuaries_changed
