"""Foundational inter-polity diplomacy, limited defensive skirmishes & traceable world disasters (v0.8)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import (
    DIPLOMACY_CADENCE_TICKS,
    DISASTERS_REGISTRY_PATH,
    DISASTER_EVAL_CADENCE_TICKS,
    DISASTER_MAX_CONCURRENT,
)
from app.models.schemas import (
    BuildingData,
    DiplomaticRelationData,
    NotificationCategoryType,
    PolityData,
    SettlementData,
    TileData,
    TradeRouteData,
    WorldDisasterData,
    WorldThemeType,
)
from app.simulation.rng import FastRNG


class DisasterRegistry:
    """Data-driven registry of traceable natural & magical world disasters."""

    def __init__(self, path: Path = DISASTERS_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self._items: Dict[str, dict] = {d["id"]: d for d in raw.get("disasters", [])}
        self._order: List[str] = [d["id"] for d in raw.get("disasters", [])]

    def all(self) -> List[dict]:
        return [self._items[k] for k in self._order]

    def get(self, dtype: str) -> Optional[dict]:
        return self._items.get(dtype)


class DiplomacyAndDisastersSystem:
    """
    Manages pairwise inter-polity diplomacy (neutral, trade_pact, non_aggression, alliance,
    dispute, defensive_skirmish — explicitly deferring full-scale warfare & conquest) and
    traceable environmental / mana-surge world disasters.
    """

    def __init__(self, disaster_registry: Optional[DisasterRegistry] = None) -> None:
        self.disaster_registry = disaster_registry or DisasterRegistry()

    def step_diplomacy(
        self,
        tick: int,
        world_id: str,
        seed: str,
        polities: Dict[str, PolityData],
        settlements: Dict[str, SettlementData],
        trade_routes: Dict[str, TradeRouteData],
        diplomacy_by_id: Dict[str, DiplomaticRelationData],
        dirty_diplomacy: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Update pairwise diplomatic relations from real trade volume and border proximity."""
        if tick <= 0 or (tick % DIPLOMACY_CADENCE_TICKS != 0):
            return
        active_pols = sorted(
            [p for p in polities.values() if p.status == "active"],
            key=lambda p: p.id,
        )
        if len(active_pols) < 2:
            return

        # Precompute settlement -> polity map and cross-polity trade counts
        sett_to_pol: Dict[str, str] = {}
        for p in active_pols:
            for sid in p.member_settlement_ids:
                sett_to_pol[sid] = p.id

        pair_trade: Dict[Tuple[str, str], int] = {}
        for r in trade_routes.values():
            pa = sett_to_pol.get(r.settlement_a_id)
            pb = sett_to_pol.get(r.settlement_b_id)
            if pa and pb and pa != pb:
                key = (pa, pb) if pa < pb else (pb, pa)
                pair_trade[key] = pair_trade.get(key, 0) + r.trips_completed

        for i in range(len(active_pols)):
            pa = active_pols[i]
            for j in range(i + 1, len(active_pols)):
                pb = active_pols[j]
                rel_id = f"dip-{pa.id}-{pb.id}"
                rel = diplomacy_by_id.get(rel_id)
                if rel is None:
                    rel = DiplomaticRelationData(
                        id=rel_id,
                        world_id=world_id,
                        polity_a_id=pa.id,
                        polity_a_name=pa.name,
                        polity_b_id=pb.id,
                        polity_b_name=pb.name,
                        state="neutral",
                        trust=0.50,
                        border_friction=0.0,
                        trade_volume=0,
                        last_change_tick=tick,
                    )
                    diplomacy_by_id[rel_id] = rel

                # Compute real border proximity between member settlements
                min_dist = 999
                for sa_id in pa.member_settlement_ids:
                    sa = settlements.get(sa_id)
                    if sa is None or sa.status == "abandoned":
                        continue
                    for sb_id in pb.member_settlement_ids:
                        sb = settlements.get(sb_id)
                        if sb is None or sb.status == "abandoned":
                            continue
                        min_dist = min(min_dist, abs(sa.x - sb.x) + abs(sa.y - sb.y))

                trades = pair_trade.get((pa.id, pb.id), 0)
                rel.trade_volume = trades
                friction = max(0.0, round((10 - min_dist) * 0.08, 3)) if min_dist < 10 else 0.0
                rel.border_friction = min(1.0, friction)

                # Trust evolves deterministically from trade cooperation vs. crowding friction
                delta = 0.04 if trades >= 3 else (0.02 if trades >= 1 else 0.0)
                delta -= friction * 0.05
                rel.trust = round(max(0.05, min(1.0, rel.trust + delta)), 3)

                old_state = rel.state
                if rel.trust >= 0.80 and trades >= 4:
                    rel.state = "alliance"
                    rel.notes = f"Formal alliance forged through {trades} shared trade expeditions."
                elif rel.trust >= 0.64 and trades >= 2:
                    rel.state = "trade_pact"
                    rel.notes = f"Mutual trade pact protecting caravans ({trades} trips)."
                elif rel.trust >= 0.56 and friction < 0.25:
                    rel.state = "non_aggression"
                    rel.notes = "Peaceful border accord."
                elif rel.trust <= 0.22 and friction >= 0.40:
                    rel.state = "defensive_skirmish"
                    rel.notes = "Localized border patrol skirmish over overlapping frontier resources."
                elif rel.trust <= 0.34 and friction >= 0.25:
                    rel.state = "dispute"
                    rel.notes = "Territorial resource dispute between neighboring polities."
                else:
                    rel.state = "neutral"

                if rel.state != old_state:
                    rel.last_change_tick = tick
                    if rel.state in ("trade_pact", "alliance", "non_aggression"):
                        if chronicle_stats is not None:
                            chronicle_stats["diplomatic_treaties"] = chronicle_stats.get("diplomatic_treaties", 0) + 1
                        notifications.append(
                            (
                                "DIPLOMATIC_TREATY",
                                f"DIPLOMACY — {rel.state.replace('_', ' ').title()}",
                                f"{pa.name} and {pb.name} entered a {rel.state.replace('_', ' ')}.",
                                None,
                            )
                        )
                        global_events.append(
                            ("DIPLOMACY", f"{pa.name} and {pb.name} formalized a {rel.state.replace('_', ' ')}.")
                        )
                    elif rel.state == "defensive_skirmish":
                        global_events.append(
                            ("DIPLOMACY", f"Border patrol skirmish erupted between {pa.name} and {pb.name} (limited defensive clash).")
                        )
                dirty_diplomacy.add(rel_id)

    def step_disasters(
        self,
        tick: int,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        tiles: List[TileData],
        width: int,
        height: int,
        settlements: Dict[str, SettlementData],
        buildings: Dict[str, BuildingData],
        disasters_by_id: Dict[str, WorldDisasterData],
        dirty_disasters: Set[str],
        deleted_disasters: Set[str],
        dirty_tiles: Set[int],
        dirty_buildings: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Resolve expiring disasters and trigger bounded, traceable climate/mana hazards."""
        # 1. Resolve finished active disasters every 5 ticks
        if tick > 0 and tick % 5 == 0:
            for did in sorted(list(disasters_by_id.keys())):
                d = disasters_by_id[did]
                if d.status == "active" and tick >= d.ends_tick:
                    d.status = "resolved"
                    dirty_disasters.add(did)

        if tick <= 0 or (tick % DISASTER_EVAL_CADENCE_TICKS != 0):
            return

        # Keep disaster history bounded to 40 entries
        resolved = sorted(
            [d for d in disasters_by_id.values() if d.status == "resolved"],
            key=lambda x: x.started_tick,
        )
        while len(resolved) > 40:
            old_d = resolved.pop(0)
            disasters_by_id.pop(old_d.id, None)
            deleted_disasters.add(old_d.id)

        active_cnt = sum(1 for d in disasters_by_id.values() if d.status == "active")
        if active_cnt >= DISASTER_MAX_CONCURRENT:
            return

        # ~1 regional disaster every 3-5 simulated years (~0.065 chance per 90-tick season -> ~0.26/yr)
        rng = FastRNG.from_stream(seed, f"disasters_v08:{tick}")
        if rng.random() >= 0.068:
            return

        # Sample traceable extreme tiles cleanly
        arid_forest = [t for t in tiles if t.biome == "forest" and t.aridity >= 0.45 and t.resource_amount >= 10]
        arid_land = [t for t in tiles if t.biome != "water" and t.aridity >= 0.58]
        frozen_land = [t for t in tiles if t.biome != "water" and t.temperature <= 0.24]
        mountain_land = [t for t in tiles if t.biome == "mountain"]
        mana_peaks = [t for t in tiles if t.biome != "water" and t.mana_concentration >= 0.65] if world_theme == "high_fantasy_isekai" else []

        options: List[Tuple[str, TileData, str]] = []
        if arid_forest:
            t = arid_forest[rng.randint(0, len(arid_forest) - 1)]
            options.append(("brush_wildfire", t, f"Arid forest stress (aridity {t.aridity:.2f}) at ({t.x},{t.y})."))
        if arid_land:
            t = arid_land[rng.randint(0, len(arid_land) - 1)]
            options.append(("regional_drought", t, f"Sustained seasonal aridity ({t.aridity:.2f}) at ({t.x},{t.y})."))
        if frozen_land:
            t = frozen_land[rng.randint(0, len(frozen_land) - 1)]
            options.append(("deep_winter_freeze", t, f"Severe cold front (temp {t.temperature:.2f}) at ({t.x},{t.y})."))
        if mountain_land:
            t = mountain_land[rng.randint(0, len(mountain_land) - 1)]
            options.append(("mountain_rockslide", t, f"High-elevation instability at ({t.x},{t.y})."))
        if mana_peaks:
            t = mana_peaks[rng.randint(0, len(mana_peaks) - 1)]
            options.append(("leyline_mana_surge", t, f"Ambient ley concentration spike ({t.mana_concentration:.2f}) at ({t.x},{t.y})."))

        if not options:
            return

        dtype, center, reason = options[rng.randint(0, len(options) - 1)]
        spec = self.disaster_registry.get(dtype)
        if spec is None:
            return

        rad = int(spec["radius"])
        dur = int(spec["duration_ticks"])
        impact_tiles = 0
        damaged_blds = 0

        for dy in range(-rad, rad + 1):
            ny = center.y + dy
            if ny < 0 or ny >= height:
                continue
            for dx in range(-rad, rad + 1):
                nx = center.x + dx
                if nx < 0 or nx >= width or (abs(dx) + abs(dy) > rad):
                    continue
                idx = ny * width + nx
                t = tiles[idx]
                if dtype == "brush_wildfire" and t.resource_type == "timber" and t.resource_amount > 4:
                    t.resource_amount = max(4, t.resource_amount - 4)
                    dirty_tiles.add(idx)
                    impact_tiles += 1
                elif dtype == "regional_drought" and t.freshwater_amount > 2:
                    t.freshwater_amount = max(2, t.freshwater_amount - 3)
                    dirty_tiles.add(idx)
                    impact_tiles += 1
                elif dtype == "leyline_mana_surge" and t.max_mana_reserve is not None:
                    t.mana_reserve = min(t.max_mana_reserve, round((t.mana_reserve or 0.0) + 12.0, 1))
                    dirty_tiles.add(idx)
                    impact_tiles += 1

        if dtype in ("mountain_rockslide", "brush_wildfire", "deep_winter_freeze"):
            for b in buildings.values():
                if b.status in ("complete", "damaged") and abs(b.x - center.x) + abs(b.y - center.y) <= rad:
                    b.condition = round(max(0.25, b.condition - 0.12), 3)
                    if b.condition < 0.55:
                        b.status = "damaged"
                    dirty_buildings.add(b.id)
                    damaged_blds += 1

        did = f"dis-{tick}-{rng.randint(1000, 9999)}"
        impact_msg = f"Affected {impact_tiles} sector(s)" + (f", wore {damaged_blds} structure(s)." if damaged_blds else ".")
        dis = WorldDisasterData(
            id=did,
            world_id=world_id,
            disaster_type=dtype,
            name=spec["name"],
            x=center.x,
            y=center.y,
            radius=rad,
            severity=float(spec["severity"]),
            started_tick=tick,
            duration_ticks=dur,
            ends_tick=tick + dur,
            status="active",
            trigger_reason=reason,
            impact_summary=impact_msg,
        )
        disasters_by_id[did] = dis
        dirty_disasters.add(did)
        if chronicle_stats is not None:
            chronicle_stats["disasters_occurred"] = chronicle_stats.get("disasters_occurred", 0) + 1
        notifications.append(
            (
                "DISASTER_EVENT",
                f"WORLD EVENT — {spec['name']}",
                f"{spec['name']} struck sector ({center.x}, {center.y}): {reason} {impact_msg}",
                None,
            )
        )
        global_events.append(
            ("DISASTER", f"{spec['name']} at ({center.x}, {center.y}): {reason} {impact_msg}")
        )
