"""Adventurer Guilds, autonomous physical parties, v0.7.1-grade logistics & escrowed quests (v0.8: Legends)."""

from __future__ import annotations

from collections import OrderedDict, deque
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from app.core.config import (
    CARAVAN_ABORT_HEALTH_RATIO,
    CARAVAN_ABORT_HUNGER,
    CARAVAN_ABORT_THIRST,
    CARAVAN_REST_FATIGUE,
    CARAVAN_REST_STAMINA_RATIO,
    MAX_ACTIVE_PARTIES_WORLD,
    MAX_ACTIVE_QUESTS_WORLD,
    PARTY_MAX_MEMBERS,
    PARTY_MIN_MEMBERS,
    QUESTS_REGISTRY_PATH,
    QUEST_GENERATION_CADENCE_TICKS,
)
from app.models.schemas import (
    AdventurerPartyData,
    CaravanData,
    CitizenData,
    CitizenPersonalEvent,
    CombatRecordData,
    DungeonData,
    GuildData,
    MarketTransactionData,
    MonsterEntityData,
    NotificationCategoryType,
    QuestData,
    ResearchProjectData,
    SettlementData,
    ThreatRankType,
    TileData,
    UnclaimedEstateData,
    WildlifeEntityData,
    WorldThemeType,
)
from app.simulation.agriculture import ResourceLedger, deposit_resource
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.combat import CombatSystem
from app.simulation.crafting import CraftingSystem
from app.simulation.ecology import consume_tile_resource
from app.simulation.ecology_fauna import FaunaEcologySystem
from app.simulation.freshwater import consume_tile_freshwater
from app.simulation.guilds import GuildSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX
from app.simulation.rng import FastRNG
from app.simulation.settlements import SettlementSystem
from app.simulation.wealth import WealthSystem, format_copper, record_citizen_tx

ADVENTURER_RANKS: Tuple[ThreatRankType, ...] = ("F", "E", "D", "C", "B", "A", "S", "SS", "SSS")
ADVENTURER_RANK_THRESHOLDS: Tuple[Tuple[ThreatRankType, int, float], ...] = (
    ("SSS", 25, 95.0),
    ("SS", 18, 68.0),
    ("S", 13, 46.0),
    ("A", 9, 30.0),
    ("B", 6, 19.0),
    ("C", 4, 11.0),
    ("D", 2, 5.5),
    ("E", 1, 2.0),
    ("F", 0, 0.0),
)

_PARTY_PREFIXES = (
    "Dawn", "Iron", "Aether", "Silver", "Starlight", "Vanguard", "Horizon", "Amber",
    "Frost", "Verdant", "Cinder", "Storm", "Cobalt", "Gilded", "Shadow", "Oakhaven",
)
_PARTY_NOUNS = (
    "Companions", "Watch", "Blades", "Striders", "Wardens", "Seekers",
    "Lances", "Shields", "Pathfinders", "Expedition", "Covenant", "Rangers",
)

_PARTY_BIOME_TRAVEL_COST: Dict[str, float] = {
    "plains": 1.0,
    "forest": 1.2,
    "desert": 1.45,
    "mountain": 1.9,
    "water": 6.0,
}
_FOOD_RESOURCE_TYPES = ("grain", "forage", "fish")
_PARTY_MAX_EXPEDITION_TICKS = 180
_PARTY_MAX_ROUTE_COST = 48.0


class QuestRegistry:
    """Data-driven registry of the 10 condition-driven quest templates."""

    def __init__(self, path: Path = QUESTS_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self._items: Dict[str, dict] = {q["id"]: q for q in raw.get("quests", [])}
        self._order: List[str] = [q["id"] for q in raw.get("quests", [])]

    def all(self) -> List[dict]:
        return [self._items[k] for k in self._order]

    def get(self, quest_type: str) -> Optional[dict]:
        return self._items.get(quest_type)


class AdventurerSystem:
    """
    Manages voluntary adventurer registration & retirement, F-SSS Guild/Adventurer ranks,
    strictly escrowed condition-driven quests, and physical adventuring parties enforcing
    v0.7.1 caravan-grade survival logistics and exact conservation.
    """

    def __init__(self, quest_registry: Optional[QuestRegistry] = None) -> None:
        self.quest_registry = quest_registry or QuestRegistry()

    @staticmethod
    def compute_adventurer_rank(citizen: CitizenData) -> ThreatRankType:
        for rank, min_q, min_rep in ADVENTURER_RANK_THRESHOLDS:
            if citizen.quests_completed >= min_q and citizen.adventurer_reputation >= min_rep:
                return rank
        return "F"

    @staticmethod
    def compute_party_rank(members: List[CitizenData]) -> ThreatRankType:
        if not members:
            return "F"
        avg_idx = sum(RANK_INDEX.get(m.adventurer_rank or "F", 0) for m in members) / len(members)
        best_idx = max(RANK_INDEX.get(m.adventurer_rank or "F", 0) for m in members)
        idx = min(len(ADVENTURER_RANKS) - 1, int(round(avg_idx * 0.65 + best_idx * 0.35)))
        return ADVENTURER_RANKS[idx]

    @staticmethod
    def _guild_rank_for_rep(rep: float) -> ThreatRankType:
        if rep >= 80.0:
            return "S"
        if rep >= 45.0:
            return "A"
        if rep >= 25.0:
            return "B"
        if rep >= 14.0:
            return "C"
        if rep >= 6.0:
            return "D"
        if rep >= 2.0:
            return "E"
        return "F"

    def evaluate_registrations_and_retirements(
        self,
        tick: int,
        world_theme: WorldThemeType,
        living_citizens: List[CitizenData],
        settlements: SettlementSystem,
        guilds: GuildSystem,
        crafting: Optional[CraftingSystem],
        progression: ProgressionSystem,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
    ) -> None:
        """
        Voluntary adventurer career registration and organic elderhood/injury retirement.
        Never forces quotas; preserves families, homes, and citizen autonomy.
        """
        if tick <= 0 or (tick % 30 != 0):
            return

        adv_guilds = [g for g in guilds.guilds.values() if g.guild_type == "adventurer_foundation"]
        for c in living_citizens:
            # Organic retirement for elders, heavily injured, or seasoned veterans who choose mentorship
            if c.adventurer_rank and not c.adventurer_retired:
                should_retire = (
                    c.life_stage == "elderhood"
                    or (c.injury_severity >= 0.55 and c.traits.caution >= 0.55)
                    or (c.quests_completed >= 8 and c.traits.caution >= 0.68 and c.party_id is None)
                )
                if should_retire and c.party_id is None:
                    c.adventurer_retired = True
                    progression.grant_title(
                        c,
                        "veteran_mentor",
                        tick,
                        f"Retired from active adventuring at Rank {c.adventurer_rank} after {c.quests_completed} contracts.",
                        notifications,
                    )
                    c.milestones.insert(
                        0,
                        CitizenPersonalEvent(
                            tick=tick,
                            message=f"Retired from active adventuring (Rank {c.adventurer_rank}, {c.quests_completed} quests) to mentor younger souls.",
                        ),
                    )
                    dirty_citizens.add(c.id)
                    continue

                # Check organic rank promotion from verified deeds
                new_rank = self.compute_adventurer_rank(c)
                if RANK_INDEX[new_rank] > RANK_INDEX[c.adventurer_rank]:
                    old_r = c.adventurer_rank
                    c.adventurer_rank = new_rank
                    c.milestones.insert(
                        0,
                        CitizenPersonalEvent(
                            tick=tick,
                            message=f"Promoted to Rank {new_rank} Adventurer (from {old_r}; {c.quests_completed} quests, {c.monsters_defeated} monsters).",
                        ),
                    )
                    dirty_citizens.add(c.id)
                continue

            # Voluntary registration for eligible healthy adults (never forced, targets natural ~10-25% emergence)
            if (
                c.adventurer_rank is None
                and c.life_stage == "adulthood"
                and c.pregnancy_ticks_remaining == 0
                and c.injury_severity < 0.10
                and c.health >= c.max_health * 0.78
                and c.level >= 2
            ):
                has_weapon = bool(c.equipped_items.get("weapon"))
                has_combat_skill = any(
                    s.skill_id in ("swordsmanship", "spearmanship", "archery", "shieldcraft", "hunting", "monster_lore", "magic_fire", "magic_arcane")
                    for s in c.skills
                )
                drive = c.traits.ambition + c.traits.curiosity - c.traits.caution * 0.45
                if (has_weapon or has_combat_skill or c.magical_awakened) and drive >= 0.88:
                    # Only register if a settlement exists nearby or an Adventurer Guild is present
                    if c.home_settlement_id and c.home_settlement_id in settlements.settlements:
                        c.adventurer_rank = "F"
                        c.adventurer_reputation = 0.5
                        if adv_guilds and c.guild_id is None:
                            home_g = next((g for g in adv_guilds if g.home_settlement_id == c.home_settlement_id), None)
                            if home_g is not None:
                                guilds.add_member(home_g.id, c, tick)
                        progression.grant_title(
                            c,
                            "registered_adventurer",
                            tick,
                            "Registered voluntarily as a Rank F Adventurer.",
                            notifications,
                        )
                        dirty_citizens.add(c.id)

        # Update Adventurer Guild ranks from reputation
        for g in adv_guilds:
            new_gr = self._guild_rank_for_rep(g.reputation)
            if new_gr != g.guild_rank:
                g.guild_rank = new_gr
                guilds.dirty_guilds.add(g.id)

    def _refund_quest_escrow(
        self,
        quest: QuestData,
        settlements: SettlementSystem,
        guilds: GuildSystem,
        ledger: ResourceLedger,
        transactions_out: List[MarketTransactionData],
        tick: int,
        reason: str,
    ) -> None:
        """Atomically refund 100% of quest.escrow_copper back to the original issuer."""
        amt = int(quest.escrow_copper)
        if amt <= 0:
            return
        if quest.issuer_type == "settlement" and quest.issuer_id in settlements.settlements:
            sett = settlements.settlements[quest.issuer_id]
            sett.treasury_copper += amt
            settlements.dirty_settlements.add(sett.id)
        elif quest.issuer_type == "guild" and quest.issuer_id in guilds.guilds:
            g = guilds.guilds[quest.issuer_id]
            g.treasury_copper += amt
            guilds.dirty_guilds.add(g.id)
        else:
            # Fallback to first active settlement so copper is NEVER destroyed silently
            fallback = next((s for s in settlements.settlements.values() if s.status != "abandoned"), None)
            if fallback is not None:
                fallback.treasury_copper += amt
                settlements.dirty_settlements.add(fallback.id)
        quest.escrow_copper = 0
        ledger.quest_escrow_refunded += amt
        transactions_out.append(
            MarketTransactionData(
                world_id=quest.world_id,
                tick=tick,
                settlement_id=quest.issuer_id,
                settlement_name=quest.issuer_name,
                kind="quest_refund",
                commodity_or_item=quest.title,
                quantity=1,
                copper_amount=amt,
                summary=f"Refunded {format_copper(amt)} escrow for {reason} quest '{quest.title}'.",
            )
        )

    def _payout_quest_escrow(
        self,
        quest: QuestData,
        party: AdventurerPartyData,
        members: List[CitizenData],
        guilds: GuildSystem,
        ledger: ResourceLedger,
        transactions_out: List[MarketTransactionData],
        dirty_citizens: Set[str],
        tick: int,
    ) -> int:
        """Atomically distribute 100% of quest.escrow_copper to party members (+10% guild charter fee if applicable)."""
        amt = int(quest.escrow_copper)
        if amt <= 0 or not members:
            return 0
        guild_cut = 0
        if party.guild_id and party.guild_id in guilds.guilds and amt >= 10:
            guild_cut = amt // 10
            g = guilds.guilds[party.guild_id]
            g.treasury_copper += guild_cut
            g.reputation = round(g.reputation + 1.4, 2)
            guilds.dirty_guilds.add(g.id)

        distributable = amt - guild_cut
        share = distributable // len(members)
        rem = distributable - share * len(members)
        for idx, m in enumerate(members):
            pay = share + (rem if idx == 0 else 0)
            if pay > 0:
                m.copper_balance += pay
                m.lifetime_earnings += pay
                record_citizen_tx(m, tick, "quest_reward", f"Completed quest '{quest.title}'", pay)
                dirty_citizens.add(m.id)

        quest.escrow_copper = 0
        ledger.quest_escrow_paid += amt
        transactions_out.append(
            MarketTransactionData(
                world_id=quest.world_id,
                tick=tick,
                settlement_id=quest.issuer_id,
                settlement_name=quest.issuer_name,
                kind="quest_reward",
                actor_id=party.leader_id,
                actor_name=party.name,
                commodity_or_item=quest.title,
                quantity=1,
                copper_amount=amt,
                summary=f"Paid {format_copper(amt)} escrowed reward to {party.name} for '{quest.title}'.",
            )
        )
        return amt

    def generate_and_expire_quests(
        self,
        tick: int,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        settlements: SettlementSystem,
        guilds: GuildSystem,
        wildlife_by_id: Dict[str, WildlifeEntityData],
        monsters_by_id: Dict[str, MonsterEntityData],
        caravans_by_id: Dict[str, CaravanData],
        research_projects: Dict[str, ResearchProjectData],
        dungeon: Optional[DungeonData],
        quests_by_id: Dict[str, QuestData],
        dirty_quests: Set[str],
        deleted_quests: Set[str],
        ledger: ResourceLedger,
        transactions_out: List[MarketTransactionData],
        unclaimed_estates: Optional[Dict[str, UnclaimedEstateData]] = None,
    ) -> None:
        """Expire stale open quests (refunding 100% escrow) and post genuine condition-driven contracts."""
        if tick <= 0 or (tick % QUEST_GENERATION_CADENCE_TICKS != 0):
            return

        rng = FastRNG.from_stream(seed, f"quests_v08:{tick}")

        # 1. Expire old open quests cleanly with exact escrow refund
        active_count = 0
        for qid in sorted(list(quests_by_id.keys())):
            q = quests_by_id[qid]
            if q.status == "open" and tick >= q.expires_tick:
                q.status = "expired"
                q.outcome_summary = f"Expired unclaimed at tick {tick}; escrow refunded."
                self._refund_quest_escrow(q, settlements, guilds, ledger, transactions_out, tick, "expired")
                dirty_quests.add(qid)
            elif q.status in ("open", "accepted"):
                active_count += 1

        # Trim very old finished quests beyond 60 stored records
        finished = sorted(
            [q for q in quests_by_id.values() if q.status in ("completed", "failed", "expired") and q.escrow_copper == 0],
            key=lambda x: (x.created_tick, x.id),
        )
        while len(finished) > 60:
            old_q = finished.pop(0)
            quests_by_id.pop(old_q.id, None)
            deleted_quests.add(old_q.id)

        if active_count >= MAX_ACTIVE_QUESTS_WORLD:
            return

        active_setts = sorted(
            [s for s in settlements.settlements.values() if s.status != "abandoned"],
            key=lambda s: s.id,
        )
        if not active_setts:
            return

        existing_targets = {
            (q.quest_type, q.target_entity_id, q.issuer_id)
            for q in quests_by_id.values()
            if q.status in ("open", "accepted")
        }

        def _post_quest(
            sett: SettlementData,
            qtype: str,
            title: str,
            desc: str,
            rank: ThreatRankType,
            tx: int,
            ty: int,
            target_entity_id: Optional[str] = None,
            target_resource: Optional[str] = None,
            target_amount: int = 0,
            target_floor: Optional[int] = None,
        ) -> bool:
            nonlocal active_count
            if active_count >= MAX_ACTIVE_QUESTS_WORLD:
                return False
            key = (qtype, target_entity_id, sett.id)
            if key in existing_targets:
                return False
            tmpl = self.quest_registry.get(qtype)
            if tmpl is None:
                return False
            if tmpl.get("fantasy_only") and world_theme != "high_fantasy_isekai":
                return False
            desired_reward = int(tmpl.get("base_reward_copper", 40))
            # Escrow strictly from genuine available settlement treasury (up to 35% of treasury; 0 copper barter/civic honor allowed if pre-currency)
            escrow = min(desired_reward, max(0, sett.treasury_copper // 3)) if sett.treasury_copper >= 10 else 0
            if escrow > 0:
                sett.treasury_copper -= escrow
                settlements.dirty_settlements.add(sett.id)
                ledger.quest_escrow_deposited += escrow
                transactions_out.append(
                    MarketTransactionData(
                        world_id=world_id,
                        tick=tick,
                        settlement_id=sett.id,
                        settlement_name=sett.name,
                        kind="quest_escrow",
                        commodity_or_item=title,
                        quantity=1,
                        copper_amount=escrow,
                        summary=f"Escrowed {format_copper(escrow)} from {sett.name} treasury for '{title}'.",
                    )
                )
            adv_g = next(
                (g for g in guilds.guilds.values() if g.guild_type == "adventurer_foundation" and g.home_settlement_id == sett.id),
                None,
            )
            qid = f"qst-{tick}-{rng.randint(1000, 9999)}"
            while qid in quests_by_id:
                qid = f"qst-{tick}-{rng.randint(1000, 9999)}"
            quest = QuestData(
                id=qid,
                world_id=world_id,
                quest_type=qtype,
                title=title,
                description=desc,
                rank=rank,
                issuer_type="settlement",
                issuer_id=sett.id,
                issuer_name=sett.name,
                guild_id=adv_g.id if adv_g else None,
                target_x=tx,
                target_y=ty,
                target_entity_id=target_entity_id,
                target_resource=target_resource,
                target_amount=target_amount,
                target_floor=target_floor,
                escrow_copper=escrow,
                status="open",
                created_tick=tick,
                expires_tick=tick + int(tmpl.get("duration_ticks", 140)),
            )
            quests_by_id[qid] = quest
            dirty_quests.add(qid)
            existing_targets.add(key)
            active_count += 1
            return True

        # Check genuine world conditions across settlements
        for sett in active_setts:
            if active_count >= MAX_ACTIVE_QUESTS_WORLD:
                break

            # Condition A: Fantasy Monster threatening perimeter or nearby territory
            if world_theme == "high_fantasy_isekai":
                nearby_mons = sorted(
                    [
                        m for m in monsters_by_id.values()
                        if m.status == "alive" and m.dungeon_id is None and abs(m.x - sett.x) + abs(m.y - sett.y) <= 16
                    ],
                    key=lambda m: (abs(m.x - sett.x) + abs(m.y - sett.y), m.id),
                )
                if nearby_mons:
                    mon = nearby_mons[0]
                    dist = abs(mon.x - sett.x) + abs(mon.y - sett.y)
                    qtype = "settlement_defense" if dist <= 7 else "monster_hunt"
                    _post_quest(
                        sett,
                        qtype,
                        f"{'Defend against' if qtype == 'settlement_defense' else 'Subjugate'} {mon.name} ({mon.threat_rank})",
                        f"{mon.name} has been sighted {dist} tiles from {sett.name}.",
                        mon.threat_rank,
                        mon.x,
                        mon.y,
                        target_entity_id=mon.id,
                    )

                # Condition B: Discovered Celestial Labyrinth floor delve
                if dungeon is not None and dungeon.discovered and abs(dungeon.x - sett.x) + abs(dungeon.y - sett.y) <= 28:
                    next_floor = next(
                        (fl for fl in dungeon.floors if fl.unlocked and (not fl.guardian_defeated or fl.exploration_pct < 100.0)),
                        None,
                    )
                    if next_floor is not None:
                        _post_quest(
                            sett,
                            "dungeon_delve",
                            f"Delve Floor {next_floor.floor_number}: {next_floor.name}",
                            f"Map chambers and confront {next_floor.guardian_name} ({next_floor.guardian_rank}).",
                            next_floor.threat_rank,
                            dungeon.x,
                            dungeon.y,
                            target_entity_id=f"{dungeon.id}:f{next_floor.floor_number}",
                            target_floor=next_floor.floor_number,
                        )

            # Condition C: Nearby predator pack
            near_pred = next(
                (
                    w for w in wildlife_by_id.values()
                    if w.status == "alive" and w.diet == "predator" and abs(w.x - sett.x) + abs(w.y - sett.y) <= 12
                ),
                None,
            )
            if near_pred is not None:
                _post_quest(
                    sett,
                    "wildlife_cull",
                    f"Deter {near_pred.name} Pack near {sett.name}",
                    f"Predatory {near_pred.name} pack roaming near settlement borders.",
                    near_pred.threat_rank,
                    near_pred.x,
                    near_pred.y,
                    target_entity_id=near_pred.id,
                )

            # Condition D: Real settlement material shortage
            if sett.reserves.timber < 8 or sett.reserves.stone < 6 or sett.reserves.ore < 4:
                needed_res = "timber" if sett.reserves.timber < 8 else ("stone" if sett.reserves.stone < 6 else "ore")
                _post_quest(
                    sett,
                    "resource_gathering",
                    f"Supply {needed_res.title()} for {sett.name}",
                    f"{sett.name} requires harvested {needed_res} for civic upkeep.",
                    "F",
                    max(1, min(62, sett.x + rng.randint(-5, 5))),
                    max(1, min(62, sett.y + rng.randint(-5, 5))),
                    target_resource=needed_res,
                    target_amount=4,
                )

            # Condition E: Active Research Project specimen request
            rp = next((p for p in research_projects.values() if p.settlement_id == sett.id and p.status == "active"), None)
            if rp is not None:
                _post_quest(
                    sett,
                    "research_aid",
                    f"Survey Specimens for {rp.target_name}",
                    f"Gather frontier mineral samples supporting {sett.name}'s research into {rp.target_name}.",
                    "D",
                    max(1, min(62, sett.x + rng.randint(-7, 7))),
                    max(1, min(62, sett.y + rng.randint(-7, 7))),
                    target_entity_id=rp.id,
                )

            # Condition F (KI-029): Unclaimed fallen-expedition estate within 16 tiles
            if unclaimed_estates:
                near_est = next(
                    (
                        est
                        for est in sorted(unclaimed_estates.values(), key=lambda e: (e.death_tick, e.id))
                        if est.status == "unclaimed"
                        and est.id.startswith("est-party-")
                        and (est.copper_balance > 0 or bool(est.materials))
                        and (abs(est.x - sett.x) + abs(est.y - sett.y)) <= 16
                    ),
                    None,
                )
                if near_est is not None:
                    _post_quest(
                        sett,
                        "expedition_recovery",
                        f"Recover {near_est.deceased_name}",
                        f"Physically recover preserved expedition assets at ({near_est.x},{near_est.y}).",
                        "D",
                        near_est.x,
                        near_est.y,
                        target_entity_id=near_est.id,
                    )

    @staticmethod
    def _estimate_route_cost(
        sx: int,
        sy: int,
        tx: int,
        ty: int,
        tiles: List[TileData],
        width: int,
        height: int,
    ) -> float:
        """Sample terrain travel cost along (sx, sy) -> (tx, ty) mirroring v0.7.1 caravan physics."""
        dist = abs(tx - sx) + abs(ty - sy)
        if dist <= 0:
            return 0.0
        samples = max(4, min(28, dist))
        cost_sum = 0.0
        for i in range(1, samples + 1):
            frac = i / samples
            qx = max(0, min(width - 1, int(round(sx + (tx - sx) * frac))))
            qy = max(0, min(height - 1, int(round(sy + (ty - sy) * frac))))
            t = tiles[qy * width + qx]
            cost_sum += _PARTY_BIOME_TRAVEL_COST.get(t.biome, 1.2)
        return (cost_sum / samples) * dist

    @staticmethod
    def _find_accessible_freshwater(
        tiles: List[TileData],
        width: int,
        height: int,
        x: int,
        y: int,
    ) -> Optional[Tuple[int, TileData]]:
        """Return (tile_idx, tile) for drinkable freshwater at (x, y) or orthogonally adjacent."""
        idx0 = y * width + x
        t0 = tiles[idx0]
        if t0.freshwater_amount > 0 and t0.water_kind != "saltwater":
            return idx0, t0
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                nidx = ny * width + nx
                nt = tiles[nidx]
                if nt.freshwater_amount > 0 and nt.water_kind != "saltwater":
                    return nidx, nt
        return None

    @staticmethod
    def _find_accessible_food_tile(
        tiles: List[TileData],
        width: int,
        height: int,
        x: int,
        y: int,
    ) -> Optional[Tuple[int, TileData]]:
        """Return (tile_idx, tile) for food-bearing tile at (x, y) or orthogonally adjacent."""
        best: Optional[Tuple[int, int, int, int, TileData]] = None
        for dx, dy in ((0, 0), (0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                nidx = ny * width + nx
                nt = tiles[nidx]
                if nt.resource_type in _FOOD_RESOURCE_TYPES and nt.resource_amount > 0:
                    cand = (-nt.resource_amount, ny, nx, nidx, nt)
                    if best is None or cand < best:
                        best = cand
        return (best[3], best[4]) if best is not None else None

    _path_step_cache: "OrderedDict[Tuple[int, int, int, int, int, int, int, int], Optional[Tuple[int, int]]]" = OrderedDict()
    _PATH_CACHE_MAX = 4096

    @classmethod
    def _next_land_step(
        cls,
        tiles: List[TileData],
        width: int,
        height: int,
        sx: int,
        sy: int,
        tx: int,
        ty: int,
        max_nodes: int = 420,
    ) -> Optional[Tuple[int, int]]:
        """
        Stateless deterministic 1-tile land step toward (tx, ty) with bounded LRU memoization.
        Fast O(1) greedy step when clear of nearby water; true bounded shortest-path BFS
        whenever adjacent to water or blocked by a coastline/U-bay. Returns None if no land
        corridor makes progress (mathematically prevents coastline oscillation and water traps).
        """
        start_dist = abs(tx - sx) + abs(ty - sy)
        if start_dist == 0:
            return (sx, sy)

        cache_key = (id(tiles), width, height, sx, sy, tx, ty, max_nodes)
        cached = cls._path_step_cache.get(cache_key)
        if cached is not None or cache_key in cls._path_step_cache:
            cls._path_step_cache.move_to_end(cache_key)
            return cached

        result = cls._compute_next_land_step(tiles, width, height, sx, sy, tx, ty, max_nodes)
        cls._path_step_cache[cache_key] = result
        if len(cls._path_step_cache) > cls._PATH_CACHE_MAX:
            cls._path_step_cache.popitem(last=False)
        return result

    @staticmethod
    def _compute_next_land_step(
        tiles: List[TileData],
        width: int,
        height: int,
        sx: int,
        sy: int,
        tx: int,
        ty: int,
        max_nodes: int = 420,
    ) -> Optional[Tuple[int, int]]:
        start_dist = abs(tx - sx) + abs(ty - sy)
        if start_dist == 0:
            return (sx, sy)

        # Check if any tile in immediate 1-tile neighborhood or 2-step lookahead is water
        near_water = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx, ny = sx + dx, sy + dy
                if 0 <= nx < width and 0 <= ny < height and tiles[ny * width + nx].biome == "water":
                    near_water = True
                    break
            if near_water:
                break

        dx_rem = tx - sx
        dy_rem = ty - sy
        step_dx = 1 if dx_rem > 0 else (-1 if dx_rem < 0 else 0)
        step_dy = 1 if dy_rem > 0 else (-1 if dy_rem < 0 else 0)

        if not near_water:
            direct: List[Tuple[int, int]] = []
            if abs(dx_rem) >= abs(dy_rem):
                if step_dx != 0:
                    direct.append((sx + step_dx, sy))
                if step_dy != 0:
                    direct.append((sx, sy + step_dy))
            else:
                if step_dy != 0:
                    direct.append((sx, sy + step_dy))
                if step_dx != 0:
                    direct.append((sx + step_dx, sy))
            for nx, ny in direct:
                if 0 <= nx < width and 0 <= ny < height and tiles[ny * width + nx].biome != "water":
                    # Also verify 1 tile ahead is not a water wall (avoids stepping into dead-end coves)
                    ax = nx + (1 if tx > nx else (-1 if tx < nx else 0))
                    ay = ny + (1 if ty > ny else (-1 if ty < ny else 0))
                    ahead_water = (
                        (0 <= ax < width and tiles[ny * width + ax].biome == "water")
                        or (0 <= ay < height and tiles[ay * width + nx].biome == "water")
                    )
                    if not ahead_water:
                        return (nx, ny)

        # Bounded deterministic shortest-path BFS around coastal obstacles (stateless -> 100% save/load reproducible)
        visited: Set[Tuple[int, int]] = {(sx, sy)}
        queue: deque[Tuple[int, int, Tuple[int, int]]] = deque()
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = sx + dx, sy + dy
            if 0 <= nx < width and 0 <= ny < height and tiles[ny * width + nx].biome != "water":
                visited.add((nx, ny))
                queue.append((nx, ny, (nx, ny)))

        best_step: Optional[Tuple[int, int]] = None
        best_key: Optional[Tuple[int, int, int]] = None
        expanded = 0
        while queue and expanded < max_nodes:
            cx, cy, first_step = queue.popleft()
            expanded += 1
            d_now = abs(tx - cx) + abs(ty - cy)
            if d_now <= 1:
                return first_step
            if d_now < start_dist:
                key = (d_now, first_step[1], first_step[0])
                if best_key is None or key < best_key:
                    best_key = key
                    best_step = first_step
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                nx, ny = cx + dx, cy + dy
                if (nx, ny) in visited:
                    continue
                if 0 <= nx < width and 0 <= ny < height and tiles[ny * width + nx].biome != "water":
                    visited.add((nx, ny))
                    queue.append((nx, ny, first_step))

        # If the entire connected landmass was exhausted without reaching the target,
        # the target is separated by impassable water -> return None immediately!
        if not queue and expanded < max_nodes:
            return None
        return best_step

    @staticmethod
    def _party_carry_capacity(
        members: List[CitizenData],
        crafting: Optional[CraftingSystem],
    ) -> int:
        """True deterministic carrying capacity of the party (STR + equipped travel packs)."""
        total = 0
        for m in members:
            bonus = 0
            if crafting is not None:
                bonus = int(crafting.get_citizen_bonuses(m).get("carry_capacity_bonus", 0.0))
            total += 14 + (m.attributes.STR // 2) + bonus
        return total

    def _estimate_party_provisions(
        self,
        sx: int,
        sy: int,
        tx: int,
        ty: int,
        member_count: int,
        route_cost: float,
        tiles: List[TileData],
        width: int,
        height: int,
    ) -> Tuple[int, int]:
        """
        Genuine round-trip food & water requirements accounting for outbound + return travel,
        terrain difficulty, routine rest stops (~1 per 6 travel ticks), and target encounter time.
        Units match citizens.py (hunger ~0.095/tick -> ~5 ticks/food; thirst ~0.13/tick -> ~4 ticks/water).
        """
        route_dist = max(2, abs(tx - sx) + abs(ty - sy))
        round_trip_ticks = max(route_dist * 2, int(round(route_cost * 1.95)))
        rest_ticks = max(4, round_trip_ticks // 6)
        est_total_ticks = round_trip_ticks + rest_ticks + 3

        food_per_member = max(2, (est_total_ticks + 4) // 5 + 1)
        has_route_water = (
            self._find_accessible_freshwater(tiles, width, height, tx, ty) is not None
            or self._find_accessible_freshwater(tiles, width, height, (sx + tx) // 2, (sy + ty) // 2) is not None
        )
        water_per_member = (
            max(2, (est_total_ticks + 4) // 5 + 1)
            if has_route_water
            else max(2, (est_total_ticks + 3) // 4 + 1)
        )
        return food_per_member * member_count, water_per_member * member_count

    def _disband_party_safely(
        self,
        party: AdventurerPartyData,
        alive_members: List[CitizenData],
        settlements: SettlementSystem,
        guilds: GuildSystem,
        quests_by_id: Dict[str, QuestData],
        parties_by_id: Dict[str, AdventurerPartyData],
        dirty_quests: Set[str],
        dirty_citizens: Set[str],
        deleted_parties: Set[str],
        ledger: ResourceLedger,
        transactions_out: List[MarketTransactionData],
        tick: int,
        reason: str,
        emergency: bool = False,
    ) -> None:
        """
        Atomically disband a party with living members:
        - Refunds uncompleted quest escrow ONCE (never touches already-completed quests).
        - Conserves 100% of remaining provisions, loot materials, and integer loot copper.
        - Clears m.party_id immediately so normal citizen survival AI resumes on the next tick.
        """
        if party.status == "disbanded":
            return

        home_s = settlements.settlements.get(party.home_settlement_id or "")
        at_home = (
            home_s is not None
            and home_s.status != "abandoned"
            and (abs(party.x - home_s.x) + abs(party.y - home_s.y)) <= 2
        )
        quest = quests_by_id.get(party.active_quest_id) if party.active_quest_id else None
        if quest is not None and quest.status == "accepted" and (emergency or party.retreat_reason):
            quest.status = "failed"
            quest.outcome_summary = (
                f"{party.name} {'emergency-disbanded' if emergency else 'retreated safely'} "
                f"({reason}); escrow refunded."
            )
            self._refund_quest_escrow(
                quest,
                settlements,
                guilds,
                ledger,
                transactions_out,
                tick,
                "emergency-disbanded" if emergency else "retreated",
            )
            dirty_quests.add(quest.id)

        # Distribute remaining provisions to most-deprived members first (exact conservation)
        if alive_members:
            if party.provisions_food > 0:
                by_hunger = sorted(alive_members, key=lambda c: (c.needs.hunger, c.id))
                rem_f = int(party.provisions_food)
                idx = 0
                while rem_f > 0:
                    m = by_hunger[idx % len(by_hunger)]
                    m.inventory["food"] = int(m.inventory.get("food", 0)) + 1
                    rem_f -= 1
                    idx += 1
                party.provisions_food = 0
            if party.provisions_water > 0:
                by_thirst = sorted(alive_members, key=lambda c: (c.needs.thirst, c.id))
                rem_w = int(party.provisions_water)
                idx = 0
                while rem_w > 0:
                    m = by_thirst[idx % len(by_thirst)]
                    m.inventory["water"] = int(m.inventory.get("water", 0)) + 1
                    rem_w -= 1
                    idx += 1
                party.provisions_water = 0
            if party.provisions_salve > 0:
                by_hp = sorted(alive_members, key=lambda c: (c.health / max(1.0, c.max_health), c.id))
                rem_s = int(party.provisions_salve)
                idx = 0
                while rem_s > 0:
                    m = by_hp[idx % len(by_hp)]
                    m.inventory["herbal_salve"] = int(m.inventory.get("herbal_salve", 0)) + 1
                    rem_s -= 1
                    idx += 1
                party.provisions_salve = 0

            leader = alive_members[0]
            for mat_k, mat_q in list(party.loot_materials.items()):
                qty = int(mat_q)
                if qty > 0:
                    leader.inventory[mat_k] = int(leader.inventory.get(mat_k, 0)) + qty
                    if at_home and home_s is not None:
                        deposit_resource(leader, home_s, mat_k, qty, ledger)
            party.loot_materials.clear()

            if party.loot_copper > 0:
                total_c = int(party.loot_copper)
                share = total_c // len(alive_members)
                rem = total_c - share * len(alive_members)
                for idx, m in enumerate(alive_members):
                    pay = share + (rem if idx == 0 else 0)
                    if pay > 0:
                        m.copper_balance += pay
                        m.lifetime_earnings += pay
                        record_citizen_tx(m, tick, "expedition_share", f"Expedition share from {party.name}", pay)
                party.loot_copper = 0

            if at_home and home_s is not None:
                settlements.dirty_settlements.add(home_s.id)

            for m in alive_members:
                m.party_id = None
                m.current_action = "rest"
                m.decision_reason = (
                    f"Emergency-disbanded from {party.name} ({reason}) to seek survival supplies."
                    if emergency
                    else f"Returned safely from {party.name} expedition."
                )
                dirty_citizens.add(m.id)

        party.status = "disbanded"
        parties_by_id.pop(party.id, None)
        deleted_parties.add(party.id)

    def _handle_total_party_wipe(
        self,
        party: AdventurerPartyData,
        world_id: str,
        tick: int,
        citizen_by_id: Dict[str, CitizenData],
        settlements: SettlementSystem,
        guilds: GuildSystem,
        wealth: Optional[WealthSystem],
        quests_by_id: Dict[str, QuestData],
        parties_by_id: Dict[str, AdventurerPartyData],
        dirty_quests: Set[str],
        dirty_citizens: Set[str],
        deleted_parties: Set[str],
        ledger: ResourceLedger,
        transactions_out: List[MarketTransactionData],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
    ) -> None:
        """
        Atomically handle total expedition loss (0 surviving members) with exact conservation:
        - Ensures each fallen member's personal inheritance/equipment is settled ONCE (never doubled).
        - Refunds any unspent quest escrow ONCE (preventing double refunds or stranded escrow).
        - Preserves 100% of remaining party loot_copper, loot_materials, and unused provisions inside an
          auditable UnclaimedEstateData at the exact (party.x, party.y) death coordinates (persisted in SQLite).
        - Logs a permanent historical record of the expedition fall site.
        """
        if party.status == "disbanded":
            return

        # 1. Ensure no fallen member's personal estate/equipment was missed (strictly idempotent via inheritance_settled)
        if wealth is not None:
            for mid in party.member_ids:
                dead_m = citizen_by_id.get(mid)
                if dead_m is not None and dead_m.life_status == "deceased" and not dead_m.inheritance_settled:
                    wealth.settle_inheritance(
                        world_id, dead_m, citizen_by_id, tick, notifications, global_events, dirty_citizens
                    )

        # 2. Refund any remaining unspent quest escrow ONCE
        q = quests_by_id.get(party.active_quest_id) if party.active_quest_id else None
        if q is not None:
            if q.status == "accepted":
                q.status = "failed"
                q.outcome_summary = f"{party.name} lost all members at ({party.x},{party.y}); escrow refunded."
                dirty_quests.add(q.id)
            if q.escrow_copper > 0:
                self._refund_quest_escrow(q, settlements, guilds, ledger, transactions_out, tick, "failed")
                dirty_quests.add(q.id)

        # 3. Preserve 100% of party-level copper, materials, and remaining provisions in an auditable estate
        preserved_copper = max(0, int(party.loot_copper))
        preserved_materials: Dict[str, int] = {}
        for mat_k, mat_q in party.loot_materials.items():
            qty = int(mat_q)
            if qty > 0:
                preserved_materials[mat_k] = preserved_materials.get(mat_k, 0) + qty
        if party.provisions_food > 0:
            preserved_materials["food"] = preserved_materials.get("food", 0) + int(party.provisions_food)
        if party.provisions_water > 0:
            preserved_materials["water"] = preserved_materials.get("water", 0) + int(party.provisions_water)
        if party.provisions_salve > 0:
            preserved_materials["herbal_salve"] = (
                preserved_materials.get("herbal_salve", 0) + int(party.provisions_salve)
            )

        eid = f"est-party-{party.id}"
        estate_note = "no remaining expedition stores"
        if preserved_copper > 0 or preserved_materials:
            mat_summary = ", ".join(f"{v} {k}" for k, v in sorted(preserved_materials.items()))
            if wealth is not None:
                if eid not in wealth.unclaimed_estates:
                    wealth.unclaimed_estates[eid] = UnclaimedEstateData(
                        id=eid,
                        world_id=world_id,
                        deceased_citizen_id=party.leader_id,
                        deceased_name=f"{party.name} Expedition Estate ({party.leader_name})",
                        death_tick=tick,
                        copper_balance=preserved_copper,
                        item_ids=[],
                        materials=preserved_materials,
                        x=party.x,
                        y=party.y,
                        status="unclaimed",
                    )
                    wealth.dirty_estates.add(eid)
                estate_note = (
                    f"preserved estate {eid} at ({party.x},{party.y}): "
                    f"{format_copper(preserved_copper)}"
                    + (f", materials [{mat_summary}]" if mat_summary else "")
                )
            else:
                # Fallback if no wealth store exists: preserve copper in home/fallback settlement
                if preserved_copper > 0:
                    target_s = settlements.settlements.get(party.home_settlement_id or "") or next(
                        (s for s in settlements.settlements.values() if s.status != "abandoned"), None
                    )
                    if target_s is not None:
                        target_s.treasury_copper += preserved_copper
                        settlements.dirty_settlements.add(target_s.id)
                estate_note = f"returned {format_copper(preserved_copper)} to settlement reserves"

        party.loot_copper = 0
        party.provisions_food = 0
        party.provisions_water = 0
        party.provisions_salve = 0
        party.loot_materials.clear()

        fallen_names = ", ".join(party.member_names) if party.member_names else party.leader_name
        summary = (
            f"Expedition {party.name} ({fallen_names}) perished at ({party.x},{party.y}); {estate_note}."
        )
        global_events.append(("EXPEDITION", summary))
        if preserved_copper > 0 or preserved_materials:
            notifications.append(
                (
                    "INHERITANCE_TRANSFERRED",
                    f"EXPEDITION ESTATE — {party.name}",
                    summary,
                    party.leader_id,
                )
            )

        party.status = "disbanded"
        parties_by_id.pop(party.id, None)
        deleted_parties.add(party.id)

    def form_and_step_parties(
        self,
        tick: int,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        tiles: List[TileData],
        width: int,
        height: int,
        living_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        settlements: SettlementSystem,
        bloodlines: BloodlinesSystem,
        guilds: GuildSystem,
        crafting: Optional[CraftingSystem],
        wealth: Optional[WealthSystem],
        progression: ProgressionSystem,
        fauna: FaunaEcologySystem,
        combat: CombatSystem,
        wildlife_by_id: Dict[str, WildlifeEntityData],
        deleted_wildlife: Set[str],
        dirty_wildlife: Set[str],
        monsters_by_id: Dict[str, MonsterEntityData],
        dirty_monsters: Set[str],
        parties_by_id: Dict[str, AdventurerPartyData],
        dirty_parties: Set[str],
        deleted_parties: Set[str],
        quests_by_id: Dict[str, QuestData],
        dirty_quests: Set[str],
        dirty_citizens: Set[str],
        dirty_tiles: Set[int],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        combat_records_out: List[CombatRecordData],
        transactions_out: List[MarketTransactionData],
        ledger: ResourceLedger,
        chronicle_stats: Optional[Dict[str, Any]] = None,
        on_dungeon_delve: Optional[Callable[[AdventurerPartyData, List[CitizenData], QuestData, int], bool]] = None,
    ) -> List[CitizenData]:
        """
        Form voluntary adventuring parties with v0.7.1-grade route provisioning,
        advance active parties tile-by-tile with en-route water/food/rest/retreat safeguards,
        resolve quest targets, and return any newly fallen combat casualties.
        """
        rng = FastRNG.from_stream(seed, f"parties_v08:{tick}")
        newly_fallen: List[CitizenData] = []

        # 1. Periodically form new parties to accept open quests
        if tick > 0 and tick % 15 == 0:
            active_party_cnt = sum(1 for p in parties_by_id.values() if p.status != "disbanded")
            open_quests = sorted(
                [q for q in quests_by_id.values() if q.status == "open"],
                key=lambda q: (-q.escrow_copper, q.created_tick, q.id),
            )
            for quest in open_quests:
                if active_party_cnt >= MAX_ACTIVE_PARTIES_WORLD:
                    break
                sett = settlements.settlements.get(quest.issuer_id)
                if sett is None or sett.status == "abandoned":
                    continue
                # Eligible registered adventurers near the issuing settlement
                eligible = sorted(
                    [
                        c for c in living_citizens
                        if c.adventurer_rank is not None
                        and not c.adventurer_retired
                        and c.party_id is None
                        and c.life_stage == "adulthood"
                        and c.pregnancy_ticks_remaining == 0
                        and c.injury_severity < 0.12
                        and c.health >= c.max_health * 0.78
                        and c.needs.hunger >= 0.55
                        and c.needs.thirst >= 0.55
                        and abs(c.x - sett.x) + abs(c.y - sett.y) <= 10
                    ],
                    key=lambda c: (-RANK_INDEX.get(c.adventurer_rank or "F", 0), -c.level, c.id),
                )
                if len(eligible) < PARTY_MIN_MEMBERS:
                    continue

                # Rank readiness gate: never send Rank F rookies into Rank A/S dungeons or dragons
                q_rank_idx = RANK_INDEX.get(quest.rank, 0)
                chosen_members: List[CitizenData] = []
                for cand in eligible:
                    if len(chosen_members) >= min(PARTY_MAX_MEMBERS, 4):
                        break
                    c_idx = RANK_INDEX.get(cand.adventurer_rank or "F", 0)
                    if c_idx + 2 < q_rank_idx:
                        continue
                    chosen_members.append(cand)
                if len(chosen_members) < PARTY_MIN_MEMBERS:
                    continue

                # Fix 1 (v0.8 stabilization): genuine terrain- and distance-aware round-trip provisioning.
                # NEVER silently clamp below required round-trip provisions; refuse unsafe expeditions cleanly.
                route_dist = abs(quest.target_x - sett.x) + abs(quest.target_y - sett.y)
                route_cost = self._estimate_route_cost(
                    sett.x, sett.y, quest.target_x, quest.target_y, tiles, width, height
                )
                if route_cost > _PARTY_MAX_ROUTE_COST:
                    continue  # Impassable water or extreme mountain barrier
                if route_dist > 1 and self._next_land_step(
                    tiles, width, height, sett.x, sett.y, quest.target_x, quest.target_y
                ) is None:
                    continue  # No reachable land corridor from settlement to target

                req_food, req_water = self._estimate_party_provisions(
                    sett.x,
                    sett.y,
                    quest.target_x,
                    quest.target_y,
                    len(chosen_members),
                    route_cost,
                    tiles,
                    width,
                    height,
                )
                max_carry = self._party_carry_capacity(chosen_members, crafting)
                if (req_food + req_water) > max_carry:
                    # Strictly refuse expeditions whose genuine round-trip provisions exceed carrying capacity
                    continue

                emerg_food_floor = max(10, sett.resident_count)
                emerg_water_floor = max(10, sett.resident_count)

                # Gather conserved supplies from members' own bags + settlement surplus strictly above emergency floor
                have_food = sum(int(m.inventory.get("food", 0)) + int(m.inventory.get("preserved_food", 0)) for m in chosen_members)
                have_water = sum(int(m.inventory.get("water", 0)) for m in chosen_members)
                surplus_food = max(0, (sett.reserves.food + sett.reserves.preserved_food) - emerg_food_floor)
                surplus_water = max(0, sett.reserves.water - emerg_water_floor)

                if (have_food + surplus_food) < req_food or (have_water + surplus_water) < req_water:
                    # Refuse unsafe under-provisioned dispatch (protecting emergency communal reserves!)
                    continue

                # Physically transfer conserved provisions into party pool
                prov_food = 0
                prov_water = 0
                prov_salve = 0
                for m in chosen_members:
                    for fk in ("preserved_food", "food"):
                        take = min(int(m.inventory.get(fk, 0)), max(0, req_food - prov_food))
                        if take > 0:
                            m.inventory[fk] = int(m.inventory.get(fk, 0)) - take
                            prov_food += take
                    take_w = min(int(m.inventory.get("water", 0)), max(0, req_water - prov_water))
                    if take_w > 0:
                        m.inventory["water"] = int(m.inventory.get("water", 0)) - take_w
                        prov_water += take_w
                    take_s = min(int(m.inventory.get("herbal_salve", 0)), 1)
                    if take_s > 0:
                        m.inventory["herbal_salve"] = int(m.inventory.get("herbal_salve", 0)) - take_s
                        prov_salve += take_s

                if prov_food < req_food:
                    need = req_food - prov_food
                    take_pf = min(sett.reserves.preserved_food, need)
                    if take_pf > 0:
                        sett.reserves.preserved_food -= take_pf
                        prov_food += take_pf
                        need -= take_pf
                    take_f = min(max(0, sett.reserves.food - emerg_food_floor), need)
                    if take_f > 0:
                        sett.reserves.food -= take_f
                        prov_food += take_f
                        ledger.withdrawn_from_reserves += take_f + take_pf
                if prov_water < req_water:
                    take_w = min(max(0, sett.reserves.water - emerg_water_floor), req_water - prov_water)
                    if take_w > 0:
                        sett.reserves.water -= take_w
                        prov_water += take_w
                        ledger.withdrawn_from_reserves += take_w
                if prov_salve < 2 and sett.reserves.herbal_salve > 1:
                    take_s = min(sett.reserves.herbal_salve - 1, 2 - prov_salve)
                    sett.reserves.herbal_salve -= take_s
                    prov_salve += take_s
                settlements.dirty_settlements.add(sett.id)

                leader = chosen_members[0]
                pid = f"pty-{tick}-{rng.randint(1000, 9999)}"
                while pid in parties_by_id:
                    pid = f"pty-{tick}-{rng.randint(1000, 9999)}"
                p_name = f"{_PARTY_PREFIXES[rng.randint(0, len(_PARTY_PREFIXES) - 1)]} {_PARTY_NOUNS[rng.randint(0, len(_PARTY_NOUNS) - 1)]}"
                guild = guilds.guilds.get(quest.guild_id) if quest.guild_id else None
                party = AdventurerPartyData(
                    id=pid,
                    world_id=world_id,
                    name=p_name,
                    guild_id=guild.id if guild else None,
                    guild_name=guild.name if guild else None,
                    leader_id=leader.id,
                    leader_name=leader.name,
                    member_ids=[m.id for m in chosen_members],
                    member_names=[m.name for m in chosen_members],
                    x=sett.x,
                    y=sett.y,
                    home_settlement_id=sett.id,
                    target_x=quest.target_x,
                    target_y=quest.target_y,
                    active_quest_id=quest.id,
                    current_floor=quest.target_floor,
                    status="traveling",
                    provisions_food=prov_food,
                    provisions_water=prov_water,
                    provisions_salve=prov_salve,
                    party_rank=self.compute_party_rank(chosen_members),
                    formed_tick=tick,
                )
                for m in chosen_members:
                    m.party_id = pid
                    m.x, m.y = sett.x, sett.y
                    m.current_action = "quest_travel"
                    m.decision_reason = f"Departed with {p_name} on '{quest.title}' ({prov_food}f/{prov_water}w)."
                    dirty_citizens.add(m.id)

                quest.status = "accepted"
                quest.assigned_party_id = pid
                quest.assigned_citizen_ids = list(party.member_ids)
                parties_by_id[pid] = party
                dirty_parties.add(pid)
                dirty_quests.add(quest.id)
                active_party_cnt += 1
                if chronicle_stats is not None:
                    chronicle_stats["parties_formed"] = chronicle_stats.get("parties_formed", 0) + 1
                notifications.append(
                    (
                        "PARTY_FORMED",
                        f"PARTY FORMED — {p_name}",
                        f"{p_name} ({len(chosen_members)} adventurers, Rank {party.party_rank}) accepted '{quest.title}'.",
                        leader.id,
                    )
                )

        # 2. Advance every active party tile-by-tile with strict survival safeguards
        for pid in sorted(list(parties_by_id.keys())):
            party = parties_by_id.get(pid)
            if party is None or party.status == "disbanded":
                continue

            alive_members = [
                citizen_by_id[mid]
                for mid in party.member_ids
                if mid in citizen_by_id and citizen_by_id[mid].life_status == "alive"
            ]
            if not alive_members:
                # Fix 2 (v0.8 stabilization): total party wipe with exact copper/material/provision estate conservation
                self._handle_total_party_wipe(
                    party=party,
                    world_id=world_id,
                    tick=tick,
                    citizen_by_id=citizen_by_id,
                    settlements=settlements,
                    guilds=guilds,
                    wealth=wealth,
                    quests_by_id=quests_by_id,
                    parties_by_id=parties_by_id,
                    dirty_quests=dirty_quests,
                    dirty_citizens=dirty_citizens,
                    deleted_parties=deleted_parties,
                    ledger=ledger,
                    transactions_out=transactions_out,
                    notifications=notifications,
                    global_events=global_events,
                )
                continue

            party.member_ids = [m.id for m in alive_members]
            party.member_names = [m.name for m in alive_members]
            party.leader_id = alive_members[0].id
            party.leader_name = alive_members[0].name

            # En-route conserved freshwater refilling & food foraging (current or adjacent land/water tiles)
            fw = self._find_accessible_freshwater(tiles, width, height, party.x, party.y)
            if fw is not None and party.provisions_water < len(alive_members) * 3:
                fw_idx, fw_tile = fw
                want_w = min(fw_tile.freshwater_amount, max(1, len(alive_members) * 2))
                refill_w = consume_tile_freshwater(fw_tile, want_w)
                if refill_w > 0:
                    party.provisions_water += refill_w
                    dirty_tiles.add(fw_idx)

            if party.provisions_food < len(alive_members) * 2:
                ft = self._find_accessible_food_tile(tiles, width, height, party.x, party.y)
                if ft is not None:
                    ft_idx, ft_tile = ft
                    want_f = min(ft_tile.resource_amount, max(1, len(alive_members)))
                    foraged_f = consume_tile_resource(ft_tile, want_f)
                    if foraged_f > 0:
                        party.provisions_food += foraged_f
                        ledger.harvested_from_tiles += foraged_f
                        dirty_tiles.add(ft_idx)

            needs_rest = False
            needs_abort = False
            abort_reason = ""
            critical_deprivation = False
            critical_reason = ""
            any_low_needs = False

            for m in alive_members:
                # Drink from party pool first, then personal inventory fallback
                if m.needs.thirst < 0.62:
                    if party.provisions_water > 0:
                        party.provisions_water -= 1
                        m.needs.thirst = min(1.0, round(m.needs.thirst + 0.52, 4))
                        dirty_citizens.add(m.id)
                    elif int(m.inventory.get("water", 0)) > 0:
                        m.inventory["water"] = int(m.inventory.get("water", 0)) - 1
                        m.needs.thirst = min(1.0, round(m.needs.thirst + 0.52, 4))
                        dirty_citizens.add(m.id)

                # Eat from party pool first, then personal preserved_food / food fallback
                if m.needs.hunger < 0.60:
                    if party.provisions_food > 0:
                        party.provisions_food -= 1
                        m.needs.hunger = min(1.0, round(m.needs.hunger + 0.50, 4))
                        dirty_citizens.add(m.id)
                    elif int(m.inventory.get("preserved_food", 0)) > 0:
                        m.inventory["preserved_food"] = int(m.inventory.get("preserved_food", 0)) - 1
                        m.needs.hunger = min(1.0, round(m.needs.hunger + 0.50, 4))
                        dirty_citizens.add(m.id)
                    elif int(m.inventory.get("food", 0)) > 0:
                        m.inventory["food"] = int(m.inventory.get("food", 0)) - 1
                        m.needs.hunger = min(1.0, round(m.needs.hunger + 0.50, 4))
                        dirty_citizens.add(m.id)

                # Use herbal salve from party pool or personal bag when wounded
                if m.health < m.max_health * 0.65:
                    if party.provisions_salve > 0:
                        party.provisions_salve -= 1
                        m.health = min(m.max_health, round(m.health + 18.0, 2))
                        ledger.herbal_salves_used += 1
                        dirty_citizens.add(m.id)
                    elif int(m.inventory.get("herbal_salve", 0)) > 0:
                        m.inventory["herbal_salve"] = int(m.inventory.get("herbal_salve", 0)) - 1
                        m.health = min(m.max_health, round(m.health + 18.0, 2))
                        ledger.herbal_salves_used += 1
                        dirty_citizens.add(m.id)

                if m.needs.fatigue < CARAVAN_REST_FATIGUE or (m.stamina / max(1.0, m.max_stamina)) < CARAVAN_REST_STAMINA_RATIO:
                    needs_rest = True

                has_personal_food = (
                    int(m.inventory.get("food", 0)) + int(m.inventory.get("preserved_food", 0)) > 0
                )
                has_personal_water = int(m.inventory.get("water", 0)) > 0
                if m.needs.hunger < 0.45 or m.needs.thirst < 0.45:
                    any_low_needs = True

                if (
                    m.needs.thirst < CARAVAN_ABORT_THIRST
                    or m.needs.hunger < CARAVAN_ABORT_HUNGER
                    or (m.health / max(1.0, m.max_health)) < CARAVAN_ABORT_HEALTH_RATIO
                ):
                    needs_abort = True
                    abort_reason = f"{m.name} reached survival safety threshold"

                if m.needs.hunger < CARAVAN_ABORT_HUNGER and party.provisions_food == 0 and not has_personal_food:
                    critical_deprivation = True
                    critical_reason = f"{m.name} critically hungry with depleted rations"
                elif m.needs.thirst < CARAVAN_ABORT_THIRST and party.provisions_water == 0 and not has_personal_water:
                    critical_deprivation = True
                    critical_reason = f"{m.name} critically thirsty with depleted water"
                elif (
                    party.status == "returning"
                    and (m.health / max(1.0, m.max_health)) < CARAVAN_ABORT_HEALTH_RATIO
                    and party.provisions_salve == 0
                ):
                    critical_deprivation = True
                    critical_reason = f"{m.name} critically injured during return"

            max_duration_exceeded = (tick - party.formed_tick) >= _PARTY_MAX_EXPEDITION_TICKS

            # Emergency disband in ANY expedition phase (including returning) so normal survival AI resumes immediately!
            if critical_deprivation or (party.status == "returning" and max_duration_exceeded):
                self._disband_party_safely(
                    party=party,
                    alive_members=alive_members,
                    settlements=settlements,
                    guilds=guilds,
                    quests_by_id=quests_by_id,
                    parties_by_id=parties_by_id,
                    dirty_quests=dirty_quests,
                    dirty_citizens=dirty_citizens,
                    deleted_parties=deleted_parties,
                    ledger=ledger,
                    transactions_out=transactions_out,
                    tick=tick,
                    reason=critical_reason or "Expedition exceeded maximum safe duration",
                    emergency=True,
                )
                continue

            if party.status in ("traveling", "delving") and (
                needs_abort
                or max_duration_exceeded
                or (party.provisions_food == 0 and party.provisions_water == 0)
            ):
                party.status = "returning"
                party.retreat_reason = abort_reason or (
                    "Expedition exceeded safe duration" if max_duration_exceeded else "Low expedition supplies"
                )
                home_s = settlements.settlements.get(party.home_settlement_id or "")
                if home_s is not None:
                    party.target_x, party.target_y = home_s.x, home_s.y
                for m in alive_members:
                    m.current_action = "retreat"
                    m.decision_reason = f"{party.name} retreating safely ({party.retreat_reason})."
                    dirty_citizens.add(m.id)
                dirty_parties.add(pid)
                continue

            # Critical survival overrides routine fatigue rests: never camp in place while low on food/water during return!
            allow_rest = needs_rest and not (
                party.status == "returning"
                and (party.provisions_food == 0 or party.provisions_water == 0 or any_low_needs)
            )
            if allow_rest:
                for m in alive_members:
                    m.needs.fatigue = min(1.0, round(m.needs.fatigue + 0.35, 4))
                    m.stamina = min(m.max_stamina, round(m.stamina + 22.0, 2))
                    m.current_action = "rest"
                    m.decision_reason = f"{party.name} camping to recover stamina."
                    dirty_citizens.add(m.id)
                dirty_parties.add(pid)
                continue

            # Determine destination & step 1 tile along a verified land corridor (no coastline oscillation!)
            tx = party.target_x if party.target_x is not None else party.x
            ty = party.target_y if party.target_y is not None else party.y
            dist_to_target = abs(tx - party.x) + abs(ty - party.y)

            if dist_to_target > 1:
                moved_xy = self._next_land_step(tiles, width, height, party.x, party.y, tx, ty)
                if moved_xy is None:
                    # Target unreachable by land -> retreat or emergency-disband so party is never trapped
                    if party.status == "returning":
                        self._disband_party_safely(
                            party=party,
                            alive_members=alive_members,
                            settlements=settlements,
                            guilds=guilds,
                            quests_by_id=quests_by_id,
                            parties_by_id=parties_by_id,
                            dirty_quests=dirty_quests,
                            dirty_citizens=dirty_citizens,
                            deleted_parties=deleted_parties,
                            ledger=ledger,
                            transactions_out=transactions_out,
                            tick=tick,
                            reason="Return route blocked by impassable water",
                            emergency=True,
                        )
                        continue
                    home_s = settlements.settlements.get(party.home_settlement_id or "")
                    can_retreat_home = (
                        home_s is not None
                        and (
                            abs(home_s.x - party.x) + abs(home_s.y - party.y) <= 1
                            or self._next_land_step(tiles, width, height, party.x, party.y, home_s.x, home_s.y)
                            is not None
                        )
                    )
                    if can_retreat_home and home_s is not None:
                        party.status = "returning"
                        party.retreat_reason = "Route blocked by impassable water"
                        party.target_x, party.target_y = home_s.x, home_s.y
                        for m in alive_members:
                            m.current_action = "retreat"
                            m.decision_reason = f"{party.name} turning back from impassable water."
                            dirty_citizens.add(m.id)
                        dirty_parties.add(pid)
                    else:
                        self._disband_party_safely(
                            party=party,
                            alive_members=alive_members,
                            settlements=settlements,
                            guilds=guilds,
                            quests_by_id=quests_by_id,
                            parties_by_id=parties_by_id,
                            dirty_quests=dirty_quests,
                            dirty_citizens=dirty_citizens,
                            deleted_parties=deleted_parties,
                            ledger=ledger,
                            transactions_out=transactions_out,
                            tick=tick,
                            reason="Path blocked by impassable terrain",
                            emergency=True,
                        )
                    continue

                party.x, party.y = moved_xy
                for m in alive_members:
                    m.x, m.y = party.x, party.y
                    m.stamina = round(max(0.0, m.stamina - 3.5), 2)
                    m.needs.fatigue = round(max(0.0, m.needs.fatigue - 0.03), 4)
                    m.current_action = "retreat" if party.status == "returning" else "quest_travel"
                    dirty_citizens.add(m.id)
                dirty_parties.add(pid)
                continue

            # Arrived at destination!
            if party.status == "returning":
                self._disband_party_safely(
                    party=party,
                    alive_members=alive_members,
                    settlements=settlements,
                    guilds=guilds,
                    quests_by_id=quests_by_id,
                    parties_by_id=parties_by_id,
                    dirty_quests=dirty_quests,
                    dirty_citizens=dirty_citizens,
                    deleted_parties=deleted_parties,
                    ledger=ledger,
                    transactions_out=transactions_out,
                    tick=tick,
                    reason=party.retreat_reason or "Expedition complete",
                    emergency=False,
                )
                continue

            # Arrived at Quest Target!
            quest = quests_by_id.get(party.active_quest_id) if party.active_quest_id else None
            if quest is None or quest.status != "accepted":
                party.status = "returning"
                home_s = settlements.settlements.get(party.home_settlement_id or "")
                if home_s:
                    party.target_x, party.target_y = home_s.x, home_s.y
                dirty_parties.add(pid)
                continue

            quest_done = False
            if quest.quest_type == "dungeon_delve" and on_dungeon_delve is not None:
                quest_done = on_dungeon_delve(party, alive_members, quest, tick)
            elif quest.quest_type in ("monster_hunt", "settlement_defense"):
                mon = monsters_by_id.get(quest.target_entity_id or "")
                if mon is None or mon.status != "alive":
                    quest_done = True
                else:
                    res = combat.resolve_monster_encounter(
                        fighters=alive_members,
                        monster=mon,
                        tick=tick,
                        world_id=world_id,
                        world_theme=world_theme,
                        location_label=f"Frontier ({mon.x},{mon.y})",
                        encounter_kind="monster",
                        rng=rng,
                        fauna=fauna,
                        crafting=crafting,
                        ledger=ledger,
                        dirty_citizens=dirty_citizens,
                        notifications=notifications,
                        global_events=global_events,
                        loot_target_inventory=party.loot_materials,
                    )
                    dirty_monsters.add(mon.id)
                    combat_records_out.append(res.record)
                    if chronicle_stats is not None:
                        chronicle_stats["combat_encounters"] = chronicle_stats.get("combat_encounters", 0) + 1
                        if res.victory:
                            chronicle_stats["monsters_defeated"] = chronicle_stats.get("monsters_defeated", 0) + 1
                        if res.casualties:
                            chronicle_stats["citizens_fallen_combat"] = chronicle_stats.get("citizens_fallen_combat", 0) + len(res.casualties)
                        if res.ascended_items:
                            chronicle_stats["artifacts_ascended"] = chronicle_stats.get("artifacts_ascended", 0) + len(res.ascended_items)
                    for dead in res.casualties:
                        newly_fallen.append(dead)
                        bloodlines.handle_partner_death(dead, citizen_by_id, tick, dirty_citizens)
                        if wealth is not None:
                            wealth.settle_inheritance(
                                world_id, dead, citizen_by_id, tick, notifications, global_events, dirty_citizens
                            )
                    if res.victory:
                        quest_done = True
                    else:
                        party.retreat_reason = f"Tactical retreat from {mon.name}"
                        party.status = "returning"
            elif quest.quest_type == "wildlife_cull":
                wl = wildlife_by_id.get(quest.target_entity_id or "")
                if wl is None or wl.status != "alive":
                    quest_done = True
                else:
                    res = combat.resolve_wildlife_hunt(
                        citizen=alive_members[0],
                        wildlife=wl,
                        tick=tick,
                        world_id=world_id,
                        world_theme=world_theme,
                        rng=rng,
                        fauna=fauna,
                        crafting=crafting,
                        ledger=ledger,
                        deleted_wildlife=deleted_wildlife,
                        wildlife_by_id=wildlife_by_id,
                        dirty_citizens=dirty_citizens,
                        notifications=notifications,
                    )
                    if wl.id in wildlife_by_id:
                        dirty_wildlife.add(wl.id)
                    combat_records_out.append(res.record)
                    quest_done = res.victory
                    if not quest_done:
                        party.retreat_reason = f"Pack {wl.name} evaded party"
            elif quest.quest_type == "expedition_recovery":
                # KI-029: Exact conserved physical recovery of an unclaimed fallen-expedition estate
                est = (
                    wealth.unclaimed_estates.get(quest.target_entity_id or "")
                    if wealth is not None
                    else None
                )
                if est is not None and est.status == "unclaimed":
                    est.status = "claimed"
                    rec_c = max(0, int(est.copper_balance))
                    if rec_c > 0:
                        party.loot_copper += rec_c
                        est.copper_balance = 0
                    rec_mats: Dict[str, int] = {}
                    for mk, mv in list(est.materials.items()):
                        qty = int(mv)
                        if qty > 0:
                            party.loot_materials[mk] = int(party.loot_materials.get(mk, 0)) + qty
                            rec_mats[mk] = qty
                    est.materials.clear()
                    if wealth is not None:
                        wealth.dirty_estates.add(est.id)
                    ledger.expedition_estates_recovered += 1
                    mat_txt = ", ".join(f"{v} {k}" for k, v in sorted(rec_mats.items()))
                    global_events.append(
                        (
                            "EXPEDITION",
                            f"{party.name} recovered fallen estate {est.id} ({est.deceased_name}) at ({est.x},{est.y}): "
                            f"{format_copper(rec_c)}" + (f", [{mat_txt}]" if mat_txt else "") + ".",
                        )
                    )
                    for m in alive_members:
                        progression.award_skill_xp(m, "exploration", 5.0, tick, notifications)
                        progression.award_experience(m, 16.0, tick, f"recovered {est.deceased_name}", notifications)
                        dirty_citizens.add(m.id)
                    quest_done = True
                else:
                    # Estate already claimed earlier -> mark quest resolved cleanly without duplicating anything
                    quest_done = True
            else:
                # Resource gathering, survey, research aid, escort, recovery
                quest_done = True
                for m in alive_members:
                    progression.award_skill_xp(m, "exploration", 4.5, tick, notifications)
                    progression.award_experience(m, 14.0, tick, f"completed {quest.title}", notifications)
                    dirty_citizens.add(m.id)

            if quest_done:
                survivors = [m for m in alive_members if m.life_status == "alive"]
                quest.status = "completed"
                quest.completed_tick = tick
                paid = self._payout_quest_escrow(
                    quest, party, survivors, guilds, ledger, transactions_out, dirty_citizens, tick
                )
                quest.outcome_summary = f"Completed by {party.name} at tick {tick} (reward: {format_copper(paid)})."
                for m in survivors:
                    m.quests_completed += 1
                    m.adventurer_reputation = round(m.adventurer_reputation + 2.2, 2)
                    dirty_citizens.add(m.id)
                party.expeditions_completed += 1
                if chronicle_stats is not None:
                    chronicle_stats["quests_completed"] = chronicle_stats.get("quests_completed", 0) + 1
                notifications.append(
                    (
                        "QUEST_COMPLETED",
                        f"QUEST COMPLETED — {quest.title}",
                        f"{party.name} completed '{quest.title}' for {quest.issuer_name} ({format_copper(paid)}).",
                        survivors[0].id if survivors else None,
                    )
                )
                dirty_quests.add(quest.id)

            survivors_after = [m for m in alive_members if m.life_status == "alive"]
            if not survivors_after:
                # Immediate total-wipe conservation if every member fell in this encounter!
                self._handle_total_party_wipe(
                    party=party,
                    world_id=world_id,
                    tick=tick,
                    citizen_by_id=citizen_by_id,
                    settlements=settlements,
                    guilds=guilds,
                    wealth=wealth,
                    quests_by_id=quests_by_id,
                    parties_by_id=parties_by_id,
                    dirty_quests=dirty_quests,
                    dirty_citizens=dirty_citizens,
                    deleted_parties=deleted_parties,
                    ledger=ledger,
                    transactions_out=transactions_out,
                    notifications=notifications,
                    global_events=global_events,
                )
                continue

            # Head safely back to home settlement
            party.status = "returning"
            home_s = settlements.settlements.get(party.home_settlement_id or "")
            if home_s is not None:
                party.target_x, party.target_y = home_s.x, home_s.y
            dirty_parties.add(pid)

        return newly_fallen
