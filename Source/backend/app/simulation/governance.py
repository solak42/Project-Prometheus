"""Emergent governance, mortal leadership succession, non-combat polities & territorial layers (v0.5)."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    GovernanceType,
    LeadershipHistoryEntry,
    NotificationCategoryType,
    PolityData,
    PolityType,
    SettlementData,
    TerritoryCell,
    TileData,
)
from app.simulation.bloodlines import BloodlinesSystem, canonical_pair
from app.simulation.climate import clamp01
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG, derive_int_seed
from app.simulation.settlements import SettlementSystem

_POLITY_COLORS = (
    "#22D3EE",
    "#A78BFA",
    "#34D399",
    "#FBBF24",
    "#F472B6",
    "#38BDF8",
    "#FB923C",
    "#C084FC",
)

_POLITY_TITLES: Dict[PolityType, Tuple[str, ...]] = {
    "independent_settlement": ("Freehold", "Settlement"),
    "clan_territory": ("Clanlands", "Kinship Domain", "Hearthlands"),
    "confederation": ("Confederation", "League", "Compact"),
    "city_state": ("City-State", "Free City", "Dominion"),
    "kingdom": ("Kingdom", "Realm", "Crownlands"),
}


class GovernanceSystem:
    """Drives organic community leadership, succession, non-combat polities, and territorial layers."""

    def __init__(
        self,
        seed: str,
        width: int,
        height: int,
        settlements: SettlementSystem,
        bloodlines: BloodlinesSystem,
        progression: ProgressionSystem,
    ) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        self.settlements = settlements
        self.bloodlines = bloodlines
        self.progression = progression
        self._base_seed_int = derive_int_seed(seed, "governance_v05_base")

        self.polities: Dict[str, PolityData] = {}
        self.dirty_polities: Set[str] = set()
        self.territory_cells: List[TerritoryCell] = []
        self._next_polity_seq = 1

    def reset_stores(self, polities: List[PolityData]) -> None:
        self.polities = {p.id: p for p in polities}
        self.dirty_polities.clear()
        self.territory_cells = []
        mx = 0
        for pid in self.polities:
            if pid.startswith("pol-"):
                try:
                    mx = max(mx, int(pid[4:]))
                except ValueError:
                    pass
        self._next_polity_seq = mx + 1

    def _leadership_score(self, candidate: CitizenData, residents: List[CitizenData]) -> float:
        """Compute earned leadership mandate from real relationships, competence & experience (never species)."""
        respect_sum = 0.0
        trust_sum = 0.0
        bonds = 0
        for r in residents:
            if r.id == candidate.id:
                continue
            rel = self.bloodlines.relationships.get(canonical_pair(candidate.id, r.id))
            if rel is not None:
                respect_sum += rel.respect
                trust_sum += rel.trust
                bonds += 1
        avg_respect = respect_sum / max(1, bonds)
        avg_trust = trust_sum / max(1, bonds)

        admin_rank = 0
        social_rank = 0
        for s in candidate.skills:
            if s.skill_id == "administration":
                admin_rank = RANK_INDEX.get(s.rank, 0)
            elif s.skill_id == "social_interaction":
                social_rank = RANK_INDEX.get(s.rank, 0)

        elder_bonus = 0.25 if candidate.life_stage == "elderhood" else 0.0
        return (
            avg_respect * 2.2
            + avg_trust * 1.8
            + min(1.0, bonds / 8.0) * 1.1
            + (candidate.attributes.CHA + candidate.attributes.WIS) * 0.06
            + candidate.level * 0.14
            + admin_rank * 0.35
            + social_rank * 0.20
            + elder_bonus
        )

    def _determine_governance_type(
        self,
        sett: SettlementData,
        residents: List[CitizenData],
        current_leader: Optional[CitizenData],
    ) -> GovernanceType:
        adults = [r for r in residents if r.life_stage in ("adulthood", "elderhood")]
        elders = [r for r in residents if r.life_stage == "elderhood"]
        if len(adults) < 6:
            return "informal_leadership"

        # Check family/clan concentration
        fam_counts: Dict[str, int] = {}
        for r in residents:
            if r.family_id:
                fam_counts[r.family_id] = fam_counts.get(r.family_id, 0) + 1
        top_two_fam = sum(sorted(fam_counts.values(), reverse=True)[:2])
        clan_share = top_two_fam / max(1, len(residents))

        has_comm = self.settlements.has_completed_building(sett.id, "communal_hall")
        has_admin = self.settlements.has_completed_building(sett.id, "administrative_hall")

        if has_admin and len(adults) >= 18 and clan_share < 0.45:
            return "elected_leadership"
        if clan_share >= 0.45 and len(adults) >= 8:
            if current_leader is not None and sett.governance_type == "hereditary_leadership":
                return "hereditary_leadership"
            return "clan_council"
        if len(elders) >= 3 and (has_comm or len(adults) >= 10):
            return "elders_council"
        if has_comm and len(adults) >= 12:
            return "elected_leadership"
        return "informal_leadership"

    def step_governance(
        self,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """Every 30 ticks: update legitimacy, governance structure, mortal leader succession & leadership history."""
        for sett in self.settlements.settlements.values():
            if sett.status == "abandoned":
                continue
            residents = self.settlements.residents_by_settlement.get(sett.id, [])
            adults = [r for r in residents if r.life_stage in ("adulthood", "elderhood")]
            if not adults:
                continue

            # Update community legitimacy based on real living conditions
            food_ok = 0.12 if sett.reserves.food >= max(4, sett.resident_count // 2) else -0.10
            water_ok = 0.08 if sett.reserves.water >= max(3, sett.resident_count // 3) else -0.09
            housing_ok = 0.08 if sett.housing_capacity >= sett.resident_count else -0.07
            civic_bonus = (
                (0.06 if self.settlements.has_completed_building(sett.id, "communal_hall") else 0.0)
                + (0.08 if self.settlements.has_completed_building(sett.id, "administrative_hall") else 0.0)
            )
            target_legit = clamp01(0.58 + food_ok + water_ok + housing_ok + civic_bonus)
            sett.legitimacy = round(clamp01(sett.legitimacy * 0.80 + target_legit * 0.20), 3)

            cur_leader = citizen_by_id.get(sett.leader_id) if sett.leader_id else None
            leader_valid = (
                cur_leader is not None
                and cur_leader.life_status == "alive"
                and cur_leader.home_settlement_id == sett.id
            )

            desired_gov = self._determine_governance_type(sett, residents, cur_leader if leader_valid else None)
            needs_new_leader = False
            change_reason = ""

            if not leader_valid:
                needs_new_leader = True
                if cur_leader is not None and cur_leader.life_status == "deceased":
                    change_reason = f"Succession after the passing of {cur_leader.name}."
                elif cur_leader is not None:
                    change_reason = f"Succession after {cur_leader.name} departed {sett.name}."
                else:
                    change_reason = f"Initial community leadership selected for {sett.name}."
            elif sett.legitimacy < 0.28:
                needs_new_leader = True
                change_reason = f"Community reorganized leadership amid low legitimacy ({int(sett.legitimacy * 100)}%)."
            elif desired_gov != sett.governance_type:
                sett.governance_type = desired_gov
                self.settlements.add_history(
                    sett, tick, "GOVERNANCE", f"Governance evolved to {desired_gov.replace('_', ' ')}."
                )

            if needs_new_leader:
                chosen: Optional[CitizenData] = None
                # Check genuine hereditary succession only when justified by clan structure + respected adult heir
                if (
                    cur_leader is not None
                    and sett.governance_type in ("clan_council", "hereditary_leadership")
                    and cur_leader.life_status == "deceased"
                ):
                    heirs = [
                        a
                        for a in adults
                        if (a.mother_id == cur_leader.id or a.father_id == cur_leader.id)
                    ]
                    if heirs:
                        heirs.sort(key=lambda h: (-self._leadership_score(h, residents), h.id))
                        if self._leadership_score(heirs[0], residents) >= 2.2:
                            chosen = heirs[0]
                            desired_gov = "hereditary_leadership"
                            change_reason = f"Hereditary succession: {chosen.name} succeeded parent {cur_leader.name}."

                if chosen is None:
                    scored = sorted(adults, key=lambda a: (-self._leadership_score(a, residents), a.id))
                    # Avoid re-selecting the exact deposed leader during low-legitimacy recall if another exists
                    if sett.legitimacy < 0.28 and len(scored) > 1 and cur_leader and scored[0].id == cur_leader.id:
                        chosen = scored[1]
                    else:
                        chosen = scored[0]

                sett.governance_type = desired_gov
                sett.leader_id = chosen.id
                sett.leader_name = chosen.name
                # Populate council members (top 3 respected adults besides leader)
                others = sorted(
                    [a for a in adults if a.id != chosen.id],
                    key=lambda a: (-self._leadership_score(a, residents), a.id),
                )
                sett.council_ids = [o.id for o in others[:3]]
                sett.legitimacy = round(max(sett.legitimacy, 0.56), 3)

                sett.leadership_history.insert(
                    0,
                    LeadershipHistoryEntry(
                        tick=tick,
                        leader_id=chosen.id,
                        leader_name=chosen.name,
                        governance_type=desired_gov,
                        reason=change_reason,
                    ),
                )
                if len(sett.leadership_history) > 20:
                    del sett.leadership_history[20:]

                self.progression.grant_title(
                    chosen,
                    "civic_leader",
                    tick,
                    f"Chosen to lead {sett.name} ({desired_gov.replace('_', ' ')})",
                    notifications,
                )
                chosen.milestones.insert(
                    0,
                    CitizenPersonalEvent(
                        tick=tick,
                        message=f"Became leader of {sett.name} ({desired_gov.replace('_', ' ')}).",
                    ),
                )
                dirty_citizens.add(chosen.id)

                msg = f"{chosen.name} assumed {desired_gov.replace('_', ' ')} of {sett.name}: {change_reason}"
                self.settlements.add_history(sett, tick, "LEADERSHIP", msg)
                global_events.append(("LEADERSHIP", msg))
                notifications.append(("LEADERSHIP_CHANGE", f"LEADERSHIP — {sett.name}", msg, chosen.id))
                if chronicle_stats is not None:
                    chronicle_stats["leadership_changes"] += 1

            self.settlements.dirty_settlements.add(sett.id)

    def _inter_settlement_affinity(self, a: SettlementData, b: SettlementData) -> Tuple[float, bool]:
        """Compute genuine relationship trust & shared family kinship between two settlements."""
        res_a = self.settlements.residents_by_settlement.get(a.id, [])
        res_b = self.settlements.residents_by_settlement.get(b.id, [])
        if not res_a or not res_b:
            return 0.0, False

        fams_a = {r.family_id for r in res_a if r.family_id}
        fams_b = {r.family_id for r in res_b if r.family_id}
        shared_kinship = bool(fams_a & fams_b)

        trust_sum = 0.0
        links = 0
        # Bounded check across up to 12 residents per settlement to stay fast O(1)
        for ra in res_a[:12]:
            for rb in res_b[:12]:
                rel = self.bloodlines.relationships.get(canonical_pair(ra.id, rb.id))
                if rel is not None:
                    trust_sum += rel.trust + rel.friendship * 0.5
                    links += 1
        avg_trust = (trust_sum / links) if links > 0 else 0.0
        return avg_trust + (0.25 if shared_kinship else 0.0), shared_kinship

    def step_polities_and_territory(
        self,
        world_id: str,
        tiles: List[TileData],
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]] = None,
    ) -> None:
        """
        Every 30 ticks: evaluate peaceful non-combat polity formation, capital designation,
        peaceful dissolution, and distinct territorial influence layers.
        """
        active_setts = [s for s in self.settlements.settlements.values() if s.status != "abandoned"]

        # 1. Refresh existing polities & dissolve any whose settlements collapsed or lost cohesion
        for pol in self.polities.values():
            if pol.status != "active":
                continue
            valid_members = [
                sid
                for sid in pol.member_settlement_ids
                if sid in self.settlements.settlements and self.settlements.settlements[sid].status != "abandoned"
            ]
            pol.member_settlement_ids = valid_members
            if not valid_members:
                pol.status = "dissolved"
                self.dirty_polities.add(pol.id)
                continue

            # Dissolve multi-settlement polity peacefully if average legitimacy crashes
            avg_legit = sum(self.settlements.settlements[sid].legitimacy for sid in valid_members) / len(valid_members)
            if len(valid_members) >= 2 and avg_legit < 0.26:
                pol.status = "dissolved"
                for sid in valid_members:
                    ms = self.settlements.settlements[sid]
                    ms.polity_id = None
                    ms.polity_name = None
                    ms.is_capital = False
                    self.settlements.add_history(ms, tick, "POLITY", f"{pol.name} peacefully dissolved amid declining legitimacy.")
                    self.settlements.dirty_settlements.add(sid)
                global_events.append(("POLITY", f"{pol.name} dissolved peacefully as member communities separated."))
                self.dirty_polities.add(pol.id)
                continue

            # Ensure valid political capital designation (political seat, NOT a forced size tier)
            if pol.capital_settlement_id not in valid_members:
                cap = max(
                    (self.settlements.settlements[sid] for sid in valid_members),
                    key=lambda s: (self.settlements.has_completed_building(s.id, "administrative_hall"), s.resident_count),
                )
                pol.capital_settlement_id = cap.id

            cap_sett = self.settlements.settlements[pol.capital_settlement_id]
            pol.leader_id = cap_sett.leader_id
            pol.leader_name = cap_sett.leader_name
            pol.total_population = sum(self.settlements.settlements[sid].resident_count for sid in valid_members)

            for sid in valid_members:
                ms = self.settlements.settlements[sid]
                ms.polity_id = pol.id
                ms.polity_name = pol.name
                ms.is_capital = sid == pol.capital_settlement_id
                self.settlements.dirty_settlements.add(sid)

            # Upgrade confederation/clan_territory -> kingdom ONLY when 3+ settlements unite with an Administrative Hall
            if (
                pol.polity_type in ("clan_territory", "confederation", "city_state")
                and len(valid_members) >= 3
                and self.settlements.has_completed_building(cap_sett.id, "administrative_hall")
                and avg_legit >= 0.55
            ):
                pol.polity_type = "kingdom"
                pol.name = f"Kingdom of {cap_sett.name}"
                for sid in valid_members:
                    self.settlements.settlements[sid].polity_name = pol.name
                msg = f"{pol.name} proclaimed across {len(valid_members)} united settlements (Capital: {cap_sett.name})."
                global_events.append(("POLITY", msg))
                notifications.append(("POLITY_FORMED", f"KINGDOM PROCLAIMED — {pol.name}", msg, pol.leader_id))
            self.dirty_polities.add(pol.id)

        # 2. Form new polities from unaffiliated active settlements (never auto-turning a single city into a Kingdom!)
        unaffiliated = [s for s in active_setts if not s.polity_id]
        for s in sorted(unaffiliated, key=lambda item: (-item.resident_count, item.id)):
            if s.polity_id:
                continue

            # Check if a prosperous standalone Town/City with Administrative Hall establishes a City-State
            if (
                s.tier in ("town", "city")
                and self.settlements.has_completed_building(s.id, "administrative_hall")
                and s.legitimacy >= 0.55
            ):
                self._create_polity(
                    world_id, "city_state", f"Free City of {s.name}", s, [s], tick, notifications, global_events, chronicle_stats
                )
                continue

            # Check for neighboring settlements willing to unite peacefully (within 18 Manhattan tiles)
            partners: List[SettlementData] = []
            shared_kin_any = False
            for other in active_setts:
                if other.id == s.id or other.polity_id:
                    continue
                if abs(other.x - s.x) + abs(other.y - s.y) > 18:
                    continue
                aff, shared_kin = self._inter_settlement_affinity(s, other)
                if aff >= 0.32 and s.legitimacy >= 0.45 and other.legitimacy >= 0.45:
                    partners.append(other)
                    if shared_kin:
                        shared_kin_any = True

            if partners:
                members = [s] + partners[:3]
                cap = max(
                    members,
                    key=lambda m: (self.settlements.has_completed_building(m.id, "administrative_hall"), m.resident_count),
                )
                has_admin = self.settlements.has_completed_building(cap.id, "administrative_hall")
                if len(members) >= 3 and has_admin:
                    ptype: PolityType = "kingdom"
                    pname = f"Kingdom of {cap.name}"
                elif shared_kin_any:
                    ptype = "clan_territory"
                    pname = f"{cap.name} Clanlands"
                else:
                    ptype = "confederation"
                    pname = f"Confederation of {cap.name}"
                self._create_polity(
                    world_id, ptype, pname, cap, members, tick, notifications, global_events, chronicle_stats
                )

        # 3. Recompute bounded territorial influence layers (resource_use / community / political / overlap; rest is neutral)
        self._rebuild_territory_cells(active_setts, tiles)

    def _create_polity(
        self,
        world_id: str,
        polity_type: PolityType,
        name: str,
        capital: SettlementData,
        members: List[SettlementData],
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        chronicle_stats: Optional[Dict[str, int]],
    ) -> PolityData:
        pid = f"pol-{self._next_polity_seq:04d}"
        self._next_polity_seq += 1
        color = _POLITY_COLORS[(self._next_polity_seq - 2) % len(_POLITY_COLORS)]
        pol = PolityData(
            id=pid,
            world_id=world_id,
            name=name,
            polity_type=polity_type,
            capital_settlement_id=capital.id,
            leader_id=capital.leader_id,
            leader_name=capital.leader_name,
            founded_tick=tick,
            status="active",
            color=color,
            member_settlement_ids=[m.id for m in members],
            total_population=sum(m.resident_count for m in members),
        )
        self.polities[pid] = pol
        self.dirty_polities.add(pid)
        for m in members:
            m.polity_id = pid
            m.polity_name = name
            m.is_capital = m.id == capital.id
            self.settlements.add_history(m, tick, "POLITY", f"Joined {name} ({polity_type.replace('_', ' ')}).")
            self.settlements.dirty_settlements.add(m.id)

        msg = f"{name} ({polity_type.replace('_', ' ')}) formed across {len(members)} settlement(s), capital at {capital.name}."
        global_events.append(("POLITY", msg))
        notifications.append(("POLITY_FORMED", f"POLITY FORMED — {name}", msg, capital.leader_id))
        if chronicle_stats is not None:
            chronicle_stats["polities_formed"] += 1
        return pol

    def _rebuild_territory_cells(self, active_setts: List[SettlementData], tiles: List[TileData]) -> None:
        """
        Compute distinct territorial layers without claiming unexplored distant tiles:
          - resource_use: inner work & building ring (radius 1-2)
          - community: local cultural/community reach (radius 2-4)
          - political: formal political reach for polities (radius 3-6)
          - overlap: tiles under influence of 2+ settlements
          - neutral frontier: omitted (unclaimed)
        """
        if not active_setts:
            self.territory_cells = []
            return

        w, h = self.width, self.height
        tier_radius = {"encampment": 2, "hamlet": 3, "village": 4, "town": 5, "city": 6}
        claims: Dict[Tuple[int, int], List[Tuple[str, Optional[str], str, str]]] = {}

        for s in active_setts:
            max_r = tier_radius.get(s.tier, 2)
            pol = self.polities.get(s.polity_id) if s.polity_id else None
            color = pol.color if pol is not None else "#34D399"
            if pol is None:
                max_r = min(max_r, 4)

            for dy in range(-max_r, max_r + 1):
                for dx in range(-max_r, max_r + 1):
                    dist = abs(dx) + abs(dy)
                    if dist > max_r:
                        continue
                    tx, ty = s.x + dx, s.y + dy
                    if not (0 <= tx < w and 0 <= ty < h):
                        continue
                    t = tiles[ty * w + tx]
                    if t.biome == "water" or t.elevation >= 0.88:
                        continue
                    if dist <= 1 or (tx, ty) in self.settlements.occupied_building_tiles:
                        layer = "resource_use"
                    elif pol is not None and dist >= max_r - 1:
                        layer = "political"
                    else:
                        layer = "community"
                    claims.setdefault((tx, ty), []).append((s.id, s.polity_id, layer, color))

        cells: List[TerritoryCell] = []
        for (tx, ty), clist in claims.items():
            distinct_owners = {c[1] or c[0] for c in clist}
            first_sid, first_pid, first_layer, first_color = clist[0]
            if len(distinct_owners) > 1:
                cells.append(
                    TerritoryCell(
                        x=tx, y=ty, layer="overlap", settlement_id=first_sid, polity_id=first_pid, color="#FBBF24"
                    )
                )
            else:
                cells.append(
                    TerritoryCell(
                        x=tx, y=ty, layer=first_layer, settlement_id=first_sid, polity_id=first_pid, color=first_color  # type: ignore[arg-type]
                    )
                )
        self.territory_cells = cells
