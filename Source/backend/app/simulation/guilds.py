"""Non-combat Guild foundations, community associations & Settlement Knowledge Archives (v0.5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import GUILDS_REGISTRY_PATH
from app.models.schemas import (
    CitizenData,
    CitizenPersonalEvent,
    GuildData,
    GuildMemberView,
    GuildTypeDefinition,
    NotificationCategoryType,
    SettlementHistoryEntry,
    SettlementKnowledgeEntry,
)
from app.simulation.bloodlines import BloodlinesSystem, canonical_pair
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG, derive_int_seed
from app.simulation.settlements import SettlementSystem


class GuildRegistry:
    """Data-driven registry of original non-combat associations & guild foundations."""

    def __init__(self, path: Path = GUILDS_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.definitions: Dict[str, GuildTypeDefinition] = {
            g["id"]: GuildTypeDefinition(**g) for g in raw["guild_types"]
        }

    def get(self, guild_type: str) -> GuildTypeDefinition:
        return self.definitions[guild_type]

    def list_all(self) -> List[GuildTypeDefinition]:
        return list(self.definitions.values())


class GuildSystem:
    """Manages autonomous non-combat guild founding, membership, activities & settlement knowledge archives."""

    def __init__(
        self,
        seed: str,
        settlements: SettlementSystem,
        bloodlines: BloodlinesSystem,
        progression: ProgressionSystem,
        registry: Optional[GuildRegistry] = None,
    ) -> None:
        self.seed = seed
        self.settlements = settlements
        self.bloodlines = bloodlines
        self.progression = progression
        self.registry = registry or GuildRegistry()
        self._base_seed_int = derive_int_seed(seed, "guilds_v05_base")

        self.guilds: Dict[str, GuildData] = {}
        self.dirty_guilds: Set[str] = set()
        self._next_guild_seq = 1

    def reset_stores(self, guilds: List[GuildData]) -> None:
        self.guilds = {g.id: g for g in guilds}
        self.dirty_guilds.clear()
        mx = 0
        for gid in self.guilds:
            if gid.startswith("gld-"):
                try:
                    mx = max(mx, int(gid[4:]))
                except ValueError:
                    pass
        self._next_guild_seq = mx + 1

    def _citizen_affinity_for_guild(self, citizen: CitizenData, gdef: GuildTypeDefinition) -> float:
        score = 0.0
        for s in citizen.skills:
            if s.skill_id in gdef.focus_skills:
                score += 0.35 + 0.30 * RANK_INDEX.get(s.rank, 0) + min(0.5, s.xp / 200.0)
        return score

    def step_guilds_and_knowledge(
        self,
        world_id: str,
        citizen_by_id: Dict[str, CitizenData],
        tick: int,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
        chronicle_stats: Optional[Dict[str, int]] = None,
        world_theme: str = "high_fantasy_isekai",
    ) -> None:
        """
        Every 30 ticks:
        - Refresh guild rosters & leadership succession if a guildmaster passes away.
        - Allow compatible settled adults to join or organically found non-combat guilds.
        - Update Settlement Knowledge Archives from practiced & taught skills inside settlements.
        """
        # 1. Refresh existing guilds (preserve deceased historical members while tracking living count)
        for g in self.guilds.values():
            living_members: List[CitizenData] = []
            updated_views: List[GuildMemberView] = []
            for mv in g.members:
                c = citizen_by_id.get(mv.citizen_id)
                if c is None:
                    updated_views.append(mv)
                    continue
                mv.level = c.level
                mv.life_status = c.life_status
                if c.life_status == "alive":
                    living_members.append(c)
                updated_views.append(mv)
            g.members = updated_views
            g.member_count = len(living_members)

            if living_members and (
                not g.leader_id
                or g.leader_id not in citizen_by_id
                or citizen_by_id[g.leader_id].life_status != "alive"
            ):
                new_leader = max(living_members, key=lambda m: (m.level, m.attributes.CHA, m.id))
                g.leader_id = new_leader.id
                g.leader_name = new_leader.name
                for mv in g.members:
                    mv.role = "leader" if mv.citizen_id == new_leader.id else "member"
                g.activity_log.insert(
                    0,
                    SettlementHistoryEntry(
                        tick=tick,
                        category="LEADERSHIP",
                        message=f"{new_leader.name} became Guildmaster of {g.name}.",
                    ),
                )
                del g.activity_log[20:]
                self.dirty_guilds.add(g.id)

        # 2. Guild recruitment & autonomous founding per active settlement
        rng = FastRNG.mix(self._base_seed_int, tick, len(self.guilds) + 1)
        for sett in self.settlements.settlements.values():
            if sett.status == "abandoned":
                continue
            residents = self.settlements.residents_by_settlement.get(sett.id, [])
            eligible = [
                r
                for r in residents
                if r.life_stage in ("adolescence", "adulthood", "elderhood") and r.guild_id is None
            ]
            local_guilds = [g for g in self.guilds.values() if g.home_settlement_id == sett.id]

            # Voluntary joining of an existing local guild matching a citizen's skills
            for c in eligible:
                best_g: Optional[GuildData] = None
                best_score = 0.0
                for g in local_guilds:
                    if g.member_count >= 25:
                        continue
                    gdef = self.registry.get(g.guild_type)
                    sc = self._citizen_affinity_for_guild(c, gdef) + c.traits.sociability * 0.25
                    if sc > best_score:
                        best_score = sc
                        best_g = g
                if best_g is not None and best_score >= 0.75:
                    c.guild_id = best_g.id
                    best_g.members.append(
                        GuildMemberView(
                            citizen_id=c.id,
                            name=c.name,
                            species_id=c.species_id,
                            level=c.level,
                            role="member",
                            life_status=c.life_status,
                            joined_tick=tick,
                        )
                    )
                    best_g.member_count += 1
                    dirty_citizens.add(c.id)
                    self.dirty_guilds.add(best_g.id)

            # Autonomous founding of a new guild when >=3 unaffiliated adults share matching skills & trust
            max_local_guilds = 2 + (2 if self.settlements.has_completed_building(sett.id, "guild_hall") else 0)
            if len(local_guilds) < max_local_guilds and len(eligible) >= 3:
                unaffiliated = [r for r in eligible if r.guild_id is None and r.life_stage != "adolescence"]
                existing_types = {g.guild_type for g in local_guilds}
                for gdef in self.registry.list_all():
                    if gdef.id in existing_types:
                        continue
                    if gdef.id == "arcane_guild" and world_theme != "high_fantasy_isekai":
                        continue
                    skilled = [
                        r for r in unaffiliated if self._citizen_affinity_for_guild(r, gdef) >= 0.65
                    ]
                    if len(skilled) < 3:
                        continue
                    # Check genuine social trust among founders
                    founders = skilled[:4]
                    trust_links = 0
                    for i in range(len(founders)):
                        for j in range(i + 1, len(founders)):
                            rel = self.bloodlines.relationships.get(
                                canonical_pair(founders[i].id, founders[j].id)
                            )
                            if rel is not None and rel.trust >= 0.20:
                                trust_links += 1
                    if trust_links < 1 and not self.settlements.has_completed_building(sett.id, "guild_hall"):
                        continue

                    gid = f"gld-{self._next_guild_seq:04d}"
                    self._next_guild_seq += 1
                    pref = rng.choice(gdef.name_prefixes)
                    suffs = [
                        sf for sf in gdef.name_suffixes if sf.lower().rstrip("s") != pref.lower().rstrip("s")
                    ] or gdef.name_suffixes
                    gname = f"{pref} {rng.choice(suffs)}"
                    leader = max(founders, key=lambda f: (self._citizen_affinity_for_guild(f, gdef), f.level))
                    members = [
                        GuildMemberView(
                            citizen_id=f.id,
                            name=f.name,
                            species_id=f.species_id,
                            level=f.level,
                            role="leader" if f.id == leader.id else "member",
                            life_status=f.life_status,
                            joined_tick=tick,
                        )
                        for f in founders
                    ]
                    guild = GuildData(
                        id=gid,
                        world_id=world_id,
                        name=gname,
                        guild_type=gdef.id,
                        guild_type_name=gdef.name,
                        purpose=gdef.purpose,
                        home_settlement_id=sett.id,
                        home_settlement_name=sett.name,
                        leader_id=leader.id,
                        leader_name=leader.name,
                        founded_tick=tick,
                        guild_rank="F",
                        reputation=0.15,
                        member_count=len(founders),
                        members=members,
                        activity_log=[
                            SettlementHistoryEntry(
                                tick=tick,
                                category="FOUNDED",
                                message=f"{gname} ({gdef.name}) chartered in {sett.name} by {leader.name} and {len(founders) - 1} peers.",
                            )
                        ],
                    )
                    self.guilds[gid] = guild
                    self.dirty_guilds.add(gid)
                    for f in founders:
                        f.guild_id = gid
                        dirty_citizens.add(f.id)
                    self.progression.grant_title(
                        leader, "guild_founder", tick, f"Founded {gname} in {sett.name}", notifications
                    )
                    leader.milestones.insert(
                        0, CitizenPersonalEvent(tick=tick, message=f"Founded {gname} ({gdef.name}) in {sett.name}.")
                    )
                    msg = f"{gname} ({gdef.name}) founded in {sett.name} by {leader.name}."
                    self.settlements.add_history(sett, tick, "GUILD", msg)
                    global_events.append(("GUILD", msg))
                    notifications.append(("GUILD_FOUNDED", f"GUILD FOUNDED — {gname}", msg, leader.id))
                    if chronicle_stats is not None:
                        chronicle_stats["guilds_founded"] += 1
                    break

            # 3. Update Settlement Knowledge Archive from genuine practiced/mastered skills of residents
            self._update_settlement_knowledge(sett, residents, tick)

    def record_guild_activity(self, guild_id: str, citizen: CitizenData, tick: int, activity: str) -> None:
        guild = self.guilds.get(guild_id)
        if guild is None:
            return
        guild.reputation = round(min(10.0, guild.reputation + 0.04), 3)
        if guild.reputation >= 5.0:
            guild.guild_rank = "B"
        elif guild.reputation >= 2.5:
            guild.guild_rank = "C"
        elif guild.reputation >= 1.2:
            guild.guild_rank = "D"
        elif guild.reputation >= 0.45:
            guild.guild_rank = "E"
        if not guild.activity_log or (tick - guild.activity_log[0].tick >= 15):
            guild.activity_log.insert(
                0,
                SettlementHistoryEntry(tick=tick, category="ACTIVITY", message=f"{citizen.name}: {activity}"),
            )
            if len(guild.activity_log) > 20:
                del guild.activity_log[20:]
        self.dirty_guilds.add(guild_id)

    def _update_settlement_knowledge(
        self, sett, residents: List[CitizenData], tick: int
    ) -> None:
        """Preserve highest practiced skill mastery inside a settlement across generations (never inventing unlearned skills)."""
        has_hall = self.settlements.has_completed_building(sett.id, "learning_hall")
        min_rank_idx = RANK_INDEX["D"] if has_hall else RANK_INDEX["C"]
        archive_map: Dict[str, SettlementKnowledgeEntry] = {
            k.skill_id: k for k in sett.knowledge_archive
        }
        changed = False
        for r in residents:
            for s in r.skills:
                ridx = RANK_INDEX.get(s.rank, 0)
                if ridx < min_rank_idx:
                    continue
                cur = archive_map.get(s.skill_id)
                if cur is None or ridx > RANK_INDEX.get(cur.highest_rank, 0):
                    archive_map[s.skill_id] = SettlementKnowledgeEntry(
                        skill_id=s.skill_id,
                        skill_name=s.name,
                        highest_rank=s.rank,
                        master_citizen_id=r.id,
                        master_name=r.name,
                        recorded_tick=tick,
                    )
                    changed = True
        if changed:
            sett.knowledge_archive = sorted(
                archive_map.values(),
                key=lambda k: (-RANK_INDEX.get(k.highest_rank, 0), k.skill_name),
            )
            self.settlements.dirty_settlements.add(sett.id)
