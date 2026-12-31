"""
Phase E (v1.1): Abstract, Simulation-Driven Civilization Conflict System.

Polities can enter conflicts organically over territory, settlements, scarce resources,
political disputes, or trade rivalries. Supports formal alliances, bounded mortal
casualties (with full inheritance & item conservation), citizen displacement, border
settlement transfers, and peace treaties — recorded permanently in World History.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple

from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    ConflictCauseType,
    DiplomaticRelationData,
    FactionConflictData,
    NotificationCategoryType,
    PolityData,
    SettlementData,
    TileData,
    TradeRouteData,
)
from app.simulation.rng import FastRNG

CONFLICT_CADENCE_TICKS = 60
MAX_CONCURRENT_CONFLICTS = 3


class CivilizationConflictSystem:
    """Deterministic abstract inter-polity conflict and peace-treaty engine."""

    def __init__(self) -> None:
        self.conflicts: Dict[str, FactionConflictData] = {}
        self.dirty_conflicts: Set[str] = set()
        self._next_conflict_seq: int = 1

    def load_state(self, conflicts: List[FactionConflictData]) -> None:
        self.conflicts = {c.id: c for c in sorted(conflicts, key=lambda x: x.id)}
        self.dirty_conflicts.clear()
        mx = 0
        for cid in self.conflicts:
            if cid.startswith("war-"):
                try:
                    mx = max(mx, int(cid.split("-", 1)[1]))
                except ValueError:
                    pass
        self._next_conflict_seq = mx + 1

    def declare(self, world_id: str, tick: int, pa: PolityData, pb: PolityData, detail: str) -> FactionConflictData:
        """Record a war started by an army on the march, or return the one already being fought."""
        for cf in self.conflicts.values():
            if cf.status == "active" and {cf.polity_a_id, cf.polity_b_id} == {pa.id, pb.id}:
                return cf
        cf = FactionConflictData(
            id=f"war-{self._next_conflict_seq:04d}", world_id=world_id, polity_a_id=pa.id, polity_a_name=pa.name,
            polity_b_id=pb.id, polity_b_name=pb.name, cause="settlement", cause_detail=detail, started_tick=tick, intensity=0.2,
        )
        self._next_conflict_seq += 1
        self.conflicts[cf.id] = cf
        self.dirty_conflicts.add(cf.id)
        return cf

    def wars_of(self, polity_id: str) -> List[FactionConflictData]:
        return [c for c in self.conflicts.values() if c.status == "active" and polity_id in (c.polity_a_id, c.polity_b_id)]

    def between(self, a: str, b: str) -> Optional[FactionConflictData]:
        return next((c for c in self.wars_of(a) if b in (c.polity_a_id, c.polity_b_id)), None)

    def last_peace(self, polity_id: str, other: Optional[str] = None) -> int:
        """When this polity last ended a war (with that other one), or long ago."""
        return max(
            (
                c.ended_tick or 0 for c in self.conflicts.values()
                if c.status != "active" and polity_id in (c.polity_a_id, c.polity_b_id) and (other is None or other in (c.polity_a_id, c.polity_b_id))
            ),
            default=-(10**9),
        )

    def end(self, cf: FactionConflictData, tick: int, summary: str) -> None:
        cf.status = "truce"
        cf.ended_tick = tick
        cf.outcome_summary = summary
        self.dirty_conflicts.add(cf.id)

    def conclude(self, tick: int, winner_id: str, loser_id: str, change: str, summary: str) -> None:
        """End the war between two polities after a city was taken by force."""
        for cf in self.conflicts.values():
            if cf.status == "active" and {cf.polity_a_id, cf.polity_b_id} == {winner_id, loser_id}:
                cf.status = "peace_treaty"
                cf.ended_tick = tick
                cf.settlements_changed.append(change)
                cf.outcome_summary = summary
                self.dirty_conflicts.add(cf.id)

    def active_polity_ids(self) -> Set[str]:
        out: Set[str] = set()
        for c in self.conflicts.values():
            if c.status == "active":
                out.add(c.polity_a_id)
                out.add(c.polity_b_id)
                out.update(c.ally_a_ids)
                out.update(c.ally_b_ids)
        return out

    def _polity_strength(
        self,
        polity_ids: List[str],
        polities: Dict[str, PolityData],
        settlements: Dict[str, SettlementData],
    ) -> float:
        score = 0.0
        for pid in polity_ids:
            pol = polities.get(pid)
            if pol is None or pol.status != "active":
                continue
            for sid in pol.member_settlement_ids:
                s = settlements.get(sid)
                if s is None or s.status == "abandoned":
                    continue
                score += s.resident_count * 1.2 + s.buildings_complete * 0.8 + 2.0
        return max(1.0, score)

    def _infer_conflict_cause(
        self,
        rel: DiplomaticRelationData,
        pa: PolityData,
        pb: PolityData,
        settlements: Dict[str, SettlementData],
    ) -> Tuple[ConflictCauseType, str]:
        if rel.border_friction >= 0.45:
            return (
                "territory",
                f"Escalating frontier crowding (friction {rel.border_friction:.2f}) between {pa.name} and {pb.name}.",
            )
        # Check resource scarcity in either polity
        a_food = sum(
            settlements[sid].reserves.food
            for sid in pa.member_settlement_ids
            if sid in settlements and settlements[sid].status != "abandoned"
        )
        b_food = sum(
            settlements[sid].reserves.food
            for sid in pb.member_settlement_ids
            if sid in settlements and settlements[sid].status != "abandoned"
        )
        if min(a_food, b_food) < 25:
            return (
                "resources",
                f"Competition over scarce food and watershed reserves along the {pa.name}–{pb.name} border.",
            )
        if rel.trade_volume > 0:
            return (
                "trade_rivalry",
                f"Breakdown of commercial terms across contested trade corridors ({rel.trade_volume} historic trips).",
            )
        if len(pa.member_settlement_ids) > 1 or len(pb.member_settlement_ids) > 1:
            return (
                "settlement",
                f"Rival sovereignty claims over frontier settlements between {pa.name} and {pb.name}.",
            )
        return (
            "political_dispute",
            f"Irreconcilable diplomatic rivalry and eroded trust ({rel.trust:.2f}) between {pa.name} and {pb.name}.",
        )

    def step(
        self,
        tick: int,
        world_id: str,
        seed: str,
        polities: Dict[str, PolityData],
        settlements: Dict[str, SettlementData],
        residents_by_settlement: Dict[str, List[CitizenData]],
        diplomacy_by_id: Dict[str, DiplomaticRelationData],
        dirty_diplomacy: Set[str],
        dirty_settlements: Set[str],
        dirty_polities: Set[str],
        dirty_citizens: Set[str],
        on_citizen_casualty: Callable[[CitizenData, str], None],
        rebuild_territory_cb: Callable[[], None],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        battles: Optional[Set[FrozenSet[str]]] = None,
    ) -> None:
        """
        `battles` is given when kingdoms fight with real armies: the pairs whose armies are in the field right now.
        Wars then cost lives and change borders only on the battlefield, and are not started here.
        """
        if tick <= 0 or (tick % CONFLICT_CADENCE_TICKS != 0):
            return

        rng = FastRNG.from_stream(seed, f"conflicts_v11:{tick}")
        territory_changed = False

        # 1. Resolve ongoing active conflicts
        for cid in sorted(self.conflicts.keys()):
            cf = self.conflicts[cid]
            if cf.status != "active":
                continue

            pa = polities.get(cf.polity_a_id)
            pb = polities.get(cf.polity_b_id)
            if pa is None or pb is None or pa.status != "active" or pb.status != "active":
                cf.status = "peace_treaty"
                cf.ended_tick = tick
                cf.outcome_summary = (
                    f"Conflict concluded at tick {tick} following the dissolution of a belligerent polity."
                )
                self.dirty_conflicts.add(cid)
                global_events.append(("CONFLICT", f"{cf.polity_a_name} vs {cf.polity_b_name}: {cf.outcome_summary}"))
                continue

            side_a_ids = [cf.polity_a_id] + [x for x in cf.ally_a_ids if x in polities]
            side_b_ids = [cf.polity_b_id] + [x for x in cf.ally_b_ids if x in polities]
            str_a = self._polity_strength(side_a_ids, polities, settlements)
            str_b = self._polity_strength(side_b_ids, polities, settlements)
            duration = tick - cf.started_tick

            # Bounded mortal casualties (max 1 adult per side per 60-tick campaign phase, only if polity pop >= 8)
            for side_tag, pol, opp_name, disadvantage in (
                ("a", pa, pb.name, str_b / max(1.0, str_a)),
                ("b", pb, pa.name, str_a / max(1.0, str_b)),
            ):
                adults: List[CitizenData] = []
                for sid in sorted(pol.member_settlement_ids):
                    for c in residents_by_settlement.get(sid, ()):
                        if c.life_status == "alive" and c.life_stage == "adulthood" and not c.party_id:
                            adults.append(c)
                if battles is None and len(adults) >= 8 and rng.random() < min(0.42, 0.16 * cf.intensity * disadvantage):
                    adults.sort(key=lambda x: x.id)
                    victim = adults[rng.randint(0, len(adults) - 1)]
                    on_citizen_casualty(victim, f"conflict:{cf.id}")
                    if side_tag == "a":
                        cf.casualties_a += 1
                    else:
                        cf.casualties_b += 1

            # Bounded displacement from frontier settlements to safer settlements
            for pol in (pa, pb):
                active_mems = [
                    settlements[sid]
                    for sid in sorted(pol.member_settlement_ids)
                    if sid in settlements and settlements[sid].status != "abandoned"
                ]
                if battles is None and len(active_mems) >= 2 and rng.random() < 0.25 * cf.intensity:
                    src = active_mems[-1]
                    dst = active_mems[0]
                    movers = [
                        c
                        for c in residents_by_settlement.get(src.id, ())
                        if c.life_status == "alive" and not c.party_id
                    ]
                    if len(movers) >= 4:
                        movers.sort(key=lambda x: x.id)
                        disp = movers[0]
                        residents_by_settlement[src.id] = [
                            r for r in residents_by_settlement.get(src.id, []) if r.id != disp.id
                        ]
                        residents_by_settlement.setdefault(dst.id, []).append(disp)
                        disp.home_settlement_id = dst.id
                        disp.home_x = dst.x
                        disp.home_y = dst.y
                        disp.milestones.insert(
                            0,
                            CitizenPersonalEvent(
                                tick=tick,
                                message=f"Displaced from {src.name} to {dst.name} during the {cf.polity_a_name}–{cf.polity_b_name} conflict.",
                            ),
                        )
                        src.resident_count = len(residents_by_settlement.get(src.id, []))
                        dst.resident_count = len(residents_by_settlement.get(dst.id, []))
                        dirty_settlements.add(src.id)
                        dirty_settlements.add(dst.id)
                        dirty_citizens.add(disp.id)
                        cf.displaced_count += 1

            # Territorial transfer of a non-capital frontier settlement if one side dominates
            if battles is None and duration >= 120 and not cf.settlements_changed:
                winner, loser = (pa, pb) if str_a >= str_b * 1.45 else ((pb, pa) if str_b >= str_a * 1.45 else (None, None))
                if winner is not None and loser is not None:
                    non_cap = [
                        settlements[sid]
                        for sid in sorted(loser.member_settlement_ids)
                        if sid in settlements
                        and settlements[sid].status != "abandoned"
                        and not settlements[sid].is_capital
                    ]
                    if non_cap:
                        transferred = non_cap[0]
                        loser.member_settlement_ids = [s for s in loser.member_settlement_ids if s != transferred.id]
                        if transferred.id not in winner.member_settlement_ids:
                            winner.member_settlement_ids.append(transferred.id)
                        transferred.polity_id = winner.id
                        transferred.polity_name = winner.name
                        dirty_settlements.add(transferred.id)
                        dirty_polities.add(winner.id)
                        dirty_polities.add(loser.id)
                        cf.settlements_changed.append(f"{transferred.name} ({loser.name} -> {winner.name})")
                        territory_changed = True
                        global_events.append(
                            (
                                "CONFLICT",
                                f"{transferred.name} shifted allegiance from {loser.name} to {winner.name} during {cf.id}.",
                            )
                        )

            # Peace treaty / truce resolution after 180-360 ticks or decisive territorial shift
            peace_prob = 0.0
            if cf.settlements_changed and duration >= 120:
                peace_prob = 0.65
            elif duration >= 360:
                peace_prob = 1.0
            elif duration >= 180:
                peace_prob = 0.35

            if battles is not None and frozenset((cf.polity_a_id, cf.polity_b_id)) in battles:
                peace_prob = 0.0
            if peace_prob > 0.0 and rng.random() < peace_prob:
                cf.status = "peace_treaty" if cf.settlements_changed or duration >= 240 else "truce"
                cf.ended_tick = tick
                total_cas = cf.casualties_a + cf.casualties_b
                shift_note = f" Territorial changes: {', '.join(cf.settlements_changed)}." if cf.settlements_changed else " Borders remained unchanged."
                cf.outcome_summary = (
                    f"{cf.status.replace('_', ' ').title()} signed between {pa.name} and {pb.name} after {duration} ticks "
                    f"({total_cas} casualties, {cf.displaced_count} displaced).{shift_note}"
                )
                rel_key = f"dip-{pa.id}-{pb.id}" if pa.id < pb.id else f"dip-{pb.id}-{pa.id}"
                rel = diplomacy_by_id.get(rel_key)
                if rel is not None:
                    rel.state = "non_aggression"
                    rel.trust = round(max(0.42, rel.trust + 0.22), 3)
                    rel.last_change_tick = tick
                    rel.notes = cf.outcome_summary
                    dirty_diplomacy.add(rel_key)
                global_events.append(("CONFLICT", cf.outcome_summary))
                notifications.append(
                    ("DIPLOMATIC_TREATY", f"PEACE — {pa.name} & {pb.name}", cf.outcome_summary, None)
                )

            self.dirty_conflicts.add(cid)

        # 2. Check for new emergent conflicts from deteriorating diplomatic relations
        active_count = sum(1 for c in self.conflicts.values() if c.status == "active")
        if battles is None and active_count < MAX_CONCURRENT_CONFLICTS:
            busy_pols = self.active_polity_ids()
            for rel_id in sorted(diplomacy_by_id.keys()):
                if active_count >= MAX_CONCURRENT_CONFLICTS:
                    break
                rel = diplomacy_by_id[rel_id]
                if rel.state not in ("dispute", "defensive_skirmish"):
                    continue
                if rel.polity_a_id in busy_pols or rel.polity_b_id in busy_pols:
                    continue
                pa = polities.get(rel.polity_a_id)
                pb = polities.get(rel.polity_b_id)
                if pa is None or pb is None or pa.status != "active" or pb.status != "active":
                    continue
                erupt_prob = 0.30 if rel.state == "defensive_skirmish" else 0.12
                if rng.random() >= erupt_prob:
                    continue

                # Gather formal allies for each side
                allies_a: List[str] = []
                allies_b: List[str] = []
                for other_rel in diplomacy_by_id.values():
                    if other_rel.state != "alliance":
                        continue
                    if other_rel.polity_a_id == pa.id and other_rel.polity_b_id != pb.id:
                        allies_a.append(other_rel.polity_b_id)
                    elif other_rel.polity_b_id == pa.id and other_rel.polity_a_id != pb.id:
                        allies_a.append(other_rel.polity_a_id)
                    elif other_rel.polity_a_id == pb.id and other_rel.polity_b_id != pa.id:
                        allies_b.append(other_rel.polity_b_id)
                    elif other_rel.polity_b_id == pb.id and other_rel.polity_a_id != pa.id:
                        allies_b.append(other_rel.polity_a_id)
                allies_a = sorted(set(allies_a) - set(allies_b))
                allies_b = sorted(set(allies_b) - set(allies_a))

                cause, detail = self._infer_conflict_cause(rel, pa, pb, settlements)
                cid = f"war-{self._next_conflict_seq:04d}"
                self._next_conflict_seq += 1
                cf = FactionConflictData(
                    id=cid,
                    world_id=world_id,
                    polity_a_id=pa.id,
                    polity_a_name=pa.name,
                    polity_b_id=pb.id,
                    polity_b_name=pb.name,
                    ally_a_ids=allies_a,
                    ally_b_ids=allies_b,
                    cause=cause,
                    cause_detail=detail,
                    status="active",
                    started_tick=tick,
                    intensity=0.55 if rel.state == "defensive_skirmish" else 0.38,
                )
                self.conflicts[cid] = cf
                self.dirty_conflicts.add(cid)
                busy_pols.add(pa.id)
                busy_pols.add(pb.id)
                active_count += 1
                ally_note = ""
                if allies_a or allies_b:
                    ally_note = f" (Allies drawn in: {len(allies_a) + len(allies_b)})"
                msg = f"Conflict declared between {pa.name} and {pb.name} over {cause.replace('_', ' ')}: {detail}{ally_note}"
                global_events.append(("CONFLICT", msg))
                notifications.append(("FACTION_CONFLICT", f"CONFLICT — {pa.name} vs {pb.name}", msg, None))

        if territory_changed:
            rebuild_territory_cb()
