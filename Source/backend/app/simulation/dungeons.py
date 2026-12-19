"""The Celestial Labyrinth: 5-floor procedural fantasy dungeon with persistent state & permanent Guardians (v0.8)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import DUNGEONS_REGISTRY_PATH, LABYRINTH_REPLENISH_DORMANCY_TICKS
from app.models.schemas import (
    AdventurerPartyData,
    CitizenData,
    CombatRecordData,
    DungeonData,
    DungeonFloorData,
    DungeonRoomData,
    ExpeditionRecordData,
    MonsterEntityData,
    NotificationCategoryType,
    QuestData,
    SettlementData,
    TileData,
    WorldThemeType,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.bloodlines import BloodlinesSystem
from app.simulation.combat import CombatSystem
from app.simulation.crafting import CraftingSystem
from app.simulation.ecology_fauna import FaunaEcologySystem
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.rng import FastRNG, SeededRNG
from app.simulation.wealth import WealthSystem


class DungeonRegistry:
    """Data-driven registry for The Celestial Labyrinth's 5 original floors."""

    def __init__(self, path: Path = DUNGEONS_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.name: str = raw.get("name", "The Celestial Labyrinth")
        self.floors: List[dict] = list(raw.get("floors", []))


class DungeonSystem:
    """Manages deterministic Labyrinth placement, physical discovery, persistent delves, and permanent Guardians."""

    def __init__(self, registry: Optional[DungeonRegistry] = None) -> None:
        self.registry = registry or DungeonRegistry()

    def generate_labyrinth(
        self,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        tiles: List[TileData],
        width: int,
        height: int,
        settlements: Dict[str, SettlementData],
    ) -> Tuple[Optional[DungeonData], List[MonsterEntityData]]:
        """
        Deterministically place The Celestial Labyrinth in a high-mana frontier land sector.
        Strictly High Fantasy-Isekai ONLY (returns None for Natural Civilization).
        """
        if world_theme != "high_fantasy_isekai":
            return None, []

        rng = SeededRNG(seed, "celestial_labyrinth_v08")
        candidates: List[Tuple[float, TileData]] = []
        for t in tiles:
            if t.biome == "water":
                continue
            if t.x < 4 or t.x >= width - 4 or t.y < 4 or t.y >= height - 4:
                continue
            min_s = 999
            for s in settlements.values():
                if s.status != "abandoned":
                    min_s = min(min_s, abs(s.x - t.x) + abs(s.y - t.y))
            if min_s < 6:
                continue
            score = t.mana_concentration * 2.0 + (0.35 if t.biome in ("mountain", "forest") else 0.0)
            candidates.append((score, t))

        if not candidates:
            land = [t for t in tiles if t.biome != "water"]
            if not land:
                return None, []
            chosen = land[rng.randint(0, len(land) - 1)]
        else:
            candidates.sort(key=lambda pair: (-pair[0], pair[1].y, pair[1].x))
            top_slice = candidates[: max(1, min(18, len(candidates)))]
            chosen = top_slice[rng.randint(0, len(top_slice) - 1)][1]

        dungeon_id = f"labyrinth-{rng.randint(1000, 9999)}"
        floors: List[DungeonFloorData] = []
        guardians: List[MonsterEntityData] = []

        for fdef in self.registry.floors:
            fnum = int(fdef["floor_number"])
            gdef = fdef["guardian"]
            gid = f"{dungeon_id}-f{fnum}-{gdef['id']}"
            cache_res = dict(fdef.get("cache_resources", {}))

            rooms = [
                DungeonRoomData(room_id=f"f{fnum}-r1", name="Entry Waypoint", kind="entry", explored=True, cleared=True),
                DungeonRoomData(room_id=f"f{fnum}-r2", name="Outer Gallery", kind="chamber"),
                DungeonRoomData(room_id=f"f{fnum}-r3", name="Crystal Vein Cache", kind="resource", resource_cache=cache_res),
                DungeonRoomData(room_id=f"f{fnum}-r4", name="Elemental Hazard Hall", kind="hazard", hazard_note=fdef["environmental_effect"]),
                DungeonRoomData(room_id=f"f{fnum}-r5", name="Labyrinth Lair", kind="lair"),
                DungeonRoomData(room_id=f"f{fnum}-r6", name="Wayfarer Retreat Alcove", kind="alcove"),
                DungeonRoomData(room_id=f"f{fnum}-r7", name=f"{gdef['name']}'s Sanctum", kind="guardian_sanctum"),
            ]
            floors.append(
                DungeonFloorData(
                    dungeon_id=dungeon_id,
                    floor_number=fnum,
                    name=fdef["name"],
                    theme_elements=list(fdef.get("theme_elements", [])),
                    threat_rank=fdef["threat_rank"],
                    environmental_effect=fdef["environmental_effect"],
                    rooms=rooms,
                    explored_rooms=1,
                    total_rooms=len(rooms),
                    exploration_pct=round(100.0 / len(rooms), 1),
                    guardian_id=gid,
                    guardian_name=gdef["name"],
                    guardian_rank=gdef["threat_rank"],
                    guardian_defeated=False,
                    minor_creatures_remaining=int(fdef.get("minor_count", 3)),
                    unlocked=(fnum == 1),
                )
            )
            guardians.append(
                MonsterEntityData(
                    id=gid,
                    world_id=world_id,
                    species_id=gdef["id"],
                    name=gdef["name"],
                    category="dungeon_guardian",
                    threat_rank=gdef["threat_rank"],
                    level=int(gdef["level"]),
                    x=chosen.x,
                    y=chosen.y,
                    home_x=chosen.x,
                    home_y=chosen.y,
                    health=float(gdef["health"]),
                    max_health=float(gdef["health"]),
                    mana=float(gdef["mana"]),
                    max_mana=float(gdef["mana"]),
                    attack=float(gdef["attack"]),
                    defense=float(gdef["defense"]),
                    magic_power=float(gdef["magic_power"]),
                    agility=float(gdef["agility"]),
                    elemental_affinity=gdef.get("elemental_affinity", "arcane"),
                    abilities=list(gdef.get("abilities", [])),
                    territory_radius=0,
                    aggression=0.65,
                    status="alive",
                    is_unique_guardian=True,
                    dungeon_id=dungeon_id,
                    floor_number=fnum,
                    color="#f59e0b",
                )
            )

        dungeon = DungeonData(
            id=dungeon_id,
            world_id=world_id,
            name=self.registry.name,
            x=chosen.x,
            y=chosen.y,
            discovered=False,
            floors=floors,
        )
        return dungeon, guardians

    def check_discovery(
        self,
        tick: int,
        dungeon: Optional[DungeonData],
        living_citizens: List[CitizenData],
        progression: ProgressionSystem,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
    ) -> bool:
        """Discover The Celestial Labyrinth organically when any living citizen passes within 3 tiles."""
        if dungeon is None or dungeon.discovered or tick % 5 != 0:
            return False
        for c in living_citizens:
            if abs(c.x - dungeon.x) + abs(c.y - dungeon.y) <= 3:
                dungeon.discovered = True
                dungeon.discovered_tick = tick
                dungeon.discovered_by_id = c.id
                dungeon.discovered_by_name = c.name
                progression.grant_title(
                    c,
                    "labyrinth_discoverer",
                    tick,
                    f"Discovered {dungeon.name} at ({dungeon.x}, {dungeon.y}).",
                    notifications,
                )
                progression.award_skill_xp(c, "dungeon_navigation", 12.0, tick, notifications)
                progression.award_experience(c, 35.0, tick, f"discovered {dungeon.name}", notifications)
                dirty_citizens.add(c.id)
                notifications.append(
                    (
                        "DUNGEON_DISCOVERED",
                        f"LABYRINTH DISCOVERED — {dungeon.name}",
                        f"{c.name} discovered the ancient entrance to {dungeon.name} at sector ({dungeon.x}, {dungeon.y})!",
                        c.id,
                    )
                )
                global_events.append(
                    (
                        "DUNGEON",
                        f"LANDMARK DISCOVERY: {c.name} uncovered the entrance to {dungeon.name} at ({dungeon.x}, {dungeon.y}).",
                    )
                )
                return True
        return False

    def step_dormancy_replenishment(
        self,
        tick: int,
        dungeon: Optional[DungeonData],
        tiles: List[TileData],
        width: int,
        mana_system: Optional[ManaSystem],
        ledger: ResourceLedger,
        dirty_tiles: Set[int],
    ) -> bool:
        """
        Slowly replenish minor floor creatures ONLY after >= 180 ticks of dormancy using real tile mana.
        Defeated Floor Guardians NEVER respawn.
        """
        if dungeon is None or not dungeon.discovered or tick <= 0 or (tick % 90 != 0):
            return False
        changed = False
        t_idx = dungeon.y * width + dungeon.x
        tile = tiles[t_idx]
        for fl in dungeon.floors:
            if not fl.unlocked or fl.guardian_defeated:
                continue
            if (tick - fl.last_visited_tick) >= LABYRINTH_REPLENISH_DORMANCY_TICKS and fl.minor_creatures_remaining < 2:
                if float(tile.mana_reserve or 0.0) >= 12.0:
                    if mana_system is not None:
                        mana_system.draw_tile_mana(tile, 6.0, tile_idx=t_idx, ledger=ledger)
                    else:
                        tile.mana_reserve = round(max(0.0, float(tile.mana_reserve or 0.0) - 6.0), 2)
                        ledger.mana_drawn_from_tiles = round(ledger.mana_drawn_from_tiles + 6.0, 3)
                    dirty_tiles.add(t_idx)
                    fl.minor_creatures_remaining += 1
                    fl.last_visited_tick = tick
                    changed = True
        return changed

    def run_party_delve(
        self,
        party: AdventurerPartyData,
        members: List[CitizenData],
        quest: QuestData,
        tick: int,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        dungeon: Optional[DungeonData],
        monsters_by_id: Dict[str, MonsterEntityData],
        dirty_monsters: Set[str],
        bloodlines: BloodlinesSystem,
        crafting: Optional[CraftingSystem],
        wealth: Optional[WealthSystem],
        progression: ProgressionSystem,
        fauna: FaunaEcologySystem,
        combat: CombatSystem,
        ledger: ResourceLedger,
        dirty_citizens: Set[str],
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        global_events: List[Tuple[str, str]],
        combat_records_out: List[CombatRecordData],
        expeditions_out: List[ExpeditionRecordData],
        dirty_expeditions: Set[str],
        chronicle_stats: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, List[CitizenData]]:
        """
        Execute a persistent dungeon delve on the requested floor.
        Maps rooms, harvests finite resource caches, fights minor creatures or the non-respawning
        Floor Guardian, handles safe retreats and casualties, and logs an ExpeditionRecordData.
        """
        if dungeon is None or not dungeon.discovered or world_theme != "high_fantasy_isekai":
            return False, []

        target_num = quest.target_floor or max(1, dungeon.deepest_floor_cleared + 1)
        floor = next((fl for fl in dungeon.floors if fl.floor_number == target_num and fl.unlocked), None)
        if floor is None:
            floor = next((fl for fl in dungeon.floors if fl.unlocked and not fl.guardian_defeated), dungeon.floors[0])

        rng = FastRNG.from_stream(seed, f"delve_v08:{tick}:{party.id}:f{floor.floor_number}")
        floor.last_visited_tick = tick
        dungeon.deepest_floor_reached = max(dungeon.deepest_floor_reached, floor.floor_number)
        dungeon.total_expeditions += 1
        if chronicle_stats is not None:
            chronicle_stats["expeditions_launched"] = chronicle_stats.get("expeditions_launched", 0) + 1

        rooms_mapped = 0
        loot_collected: Dict[str, int] = {}
        casualties_list: List[CitizenData] = []
        outcome: str = "explored"
        notes_parts: List[str] = []

        # Map up to 2 unexplored non-guardian rooms per delve
        for rm in floor.rooms:
            if rooms_mapped >= 2:
                break
            if rm.explored or rm.kind == "guardian_sanctum":
                continue
            rm.explored = True
            rooms_mapped += 1
            if rm.kind == "resource" and rm.resource_cache:
                for rk, rq in list(rm.resource_cache.items()):
                    if rq > 0:
                        party.loot_materials[rk] = int(party.loot_materials.get(rk, 0)) + rq
                        loot_collected[rk] = loot_collected.get(rk, 0) + rq
                        ledger.harvested_from_dungeons += rq
                rm.resource_cache.clear()
                rm.cleared = True
                notes_parts.append(f"Harvested finite cache in {rm.name}")
            elif rm.kind == "hazard":
                for m in members:
                    m.stamina = round(max(0.0, m.stamina - 8.0), 2)
                    if floor.floor_number >= 4:
                        m.mana_fatigue = round(min(0.85, m.mana_fatigue + 0.08), 4)
                rm.cleared = True
                notes_parts.append(f"Navigated {rm.name}")
            else:
                rm.cleared = True

        # Minor creature skirmish if floor lair still holds minor creatures
        if floor.minor_creatures_remaining > 0:
            fdef = self.registry.floors[floor.floor_number - 1]
            m_sp_id = fdef["minor_species"][rng.randint(0, len(fdef["minor_species"]) - 1)]
            m_spec = fauna.monster_registry.get(m_sp_id)
            if m_spec is not None:
                minor_mon = fauna._make_monster_from_spec(
                    f"dgn-minor-{tick}-{rng.randint(100,999)}",
                    world_id,
                    m_spec,
                    dungeon.x,
                    dungeon.y,
                    rng,
                    dungeon_id=dungeon.id,
                    floor_number=floor.floor_number,
                )
                res_m = combat.resolve_monster_encounter(
                    fighters=members,
                    monster=minor_mon,
                    tick=tick,
                    world_id=world_id,
                    world_theme=world_theme,
                    location_label=f"{dungeon.name} F{floor.floor_number}: {floor.name}",
                    encounter_kind="dungeon",
                    rng=rng,
                    fauna=fauna,
                    crafting=crafting,
                    ledger=ledger,
                    dirty_citizens=dirty_citizens,
                    notifications=notifications,
                    global_events=global_events,
                    loot_target_inventory=party.loot_materials,
                )
                combat_records_out.append(res_m.record)
                if chronicle_stats is not None:
                    chronicle_stats["combat_encounters"] = chronicle_stats.get("combat_encounters", 0) + 1
                    if res_m.victory:
                        chronicle_stats["monsters_defeated"] = chronicle_stats.get("monsters_defeated", 0) + 1
                    if res_m.casualties:
                        chronicle_stats["citizens_fallen_combat"] = chronicle_stats.get("citizens_fallen_combat", 0) + len(res_m.casualties)
                for dead in res_m.casualties:
                    casualties_list.append(dead)
                    dungeon.total_casualties += 1
                    bloodlines.handle_partner_death(dead, {c.id: c for c in members}, tick, dirty_citizens)
                    if wealth is not None:
                        wealth.settle_inheritance(world_id, dead, {c.id: c for c in members}, tick, notifications, global_events, dirty_citizens)
                if res_m.victory:
                    floor.minor_creatures_remaining = max(0, floor.minor_creatures_remaining - 1)
                    for k, v in res_m.loot_gained.items():
                        loot_collected[k] = loot_collected.get(k, 0) + v
                elif res_m.retreated:
                    outcome = "retreated"
                    notes_parts.append(f"Retreated safely to Entry Waypoint after {minor_mon.name} clash")

        # Update floor exploration stats
        floor.explored_rooms = sum(1 for rm in floor.rooms if rm.explored)
        floor.exploration_pct = round((floor.explored_rooms / max(1, floor.total_rooms)) * 100.0, 1)

        # Challenge the permanent Floor Guardian if floor is mostly mapped, party didn't retreat, and Guardian is still alive!
        survivors = [m for m in members if m.life_status == "alive"]
        guardian = monsters_by_id.get(floor.guardian_id or "") if floor.guardian_id else None
        if (
            outcome != "retreated"
            and survivors
            and not floor.guardian_defeated
            and guardian is not None
            and guardian.status == "alive"
            and floor.explored_rooms >= max(4, floor.total_rooms - 2)
        ):
            sanctum = next((rm for rm in floor.rooms if rm.kind == "guardian_sanctum"), None)
            if sanctum is not None:
                sanctum.explored = True
            res_g = combat.resolve_monster_encounter(
                fighters=survivors,
                monster=guardian,
                tick=tick,
                world_id=world_id,
                world_theme=world_theme,
                location_label=f"{dungeon.name} F{floor.floor_number}: {floor.name}",
                encounter_kind="guardian",
                rng=rng,
                fauna=fauna,
                crafting=crafting,
                ledger=ledger,
                dirty_citizens=dirty_citizens,
                notifications=notifications,
                global_events=global_events,
                loot_target_inventory=party.loot_materials,
                is_floor5_sovereign=(floor.floor_number == 5),
                is_floor3_plus_guardian=(floor.floor_number >= 3),
            )
            dirty_monsters.add(guardian.id)
            combat_records_out.append(res_g.record)
            if chronicle_stats is not None:
                chronicle_stats["combat_encounters"] = chronicle_stats.get("combat_encounters", 0) + 1
                if res_g.casualties:
                    chronicle_stats["citizens_fallen_combat"] = chronicle_stats.get("citizens_fallen_combat", 0) + len(res_g.casualties)
                if res_g.ascended_items:
                    chronicle_stats["artifacts_ascended"] = chronicle_stats.get("artifacts_ascended", 0) + len(res_g.ascended_items)
            for dead in res_g.casualties:
                casualties_list.append(dead)
                dungeon.total_casualties += 1
                bloodlines.handle_partner_death(dead, {c.id: c for c in members}, tick, dirty_citizens)
                if wealth is not None:
                    wealth.settle_inheritance(world_id, dead, {c.id: c for c in members}, tick, notifications, global_events, dirty_citizens)

            if res_g.victory:
                # PERMANENT Guardian Defeat (never respawns!)
                floor.guardian_defeated = True
                floor.guardian_defeated_tick = tick
                floor.guardian_victors = [c.name for c in survivors if c.life_status == "alive"]
                if sanctum is not None:
                    sanctum.cleared = True
                floor.explored_rooms = sum(1 for rm in floor.rooms if rm.explored)
                floor.exploration_pct = round((floor.explored_rooms / max(1, floor.total_rooms)) * 100.0, 1)
                dungeon.deepest_floor_cleared = max(dungeon.deepest_floor_cleared, floor.floor_number)
                # Unlock next floor
                next_fl = next((f for f in dungeon.floors if f.floor_number == floor.floor_number + 1), None)
                if next_fl is not None:
                    next_fl.unlocked = True
                outcome = "guardian_defeated"
                notes_parts.append(f"PERMANENT VICTORY over {guardian.name}!")
                if chronicle_stats is not None:
                    chronicle_stats["dungeon_floors_cleared"] = chronicle_stats.get("dungeon_floors_cleared", 0) + 1
                    chronicle_stats["guardians_defeated"] = chronicle_stats.get("guardians_defeated", 0) + 1
                for v in survivors:
                    if v.life_status == "alive":
                        progression.grant_title(
                            v, "floor_conqueror", tick, f"Vanquished {guardian.name} on Floor {floor.floor_number}.", notifications
                        )
                notifications.append(
                    (
                        "GUARDIAN_DEFEATED",
                        f"GUARDIAN DEFEATED — {guardian.name}",
                        f"{party.name} permanently vanquished {guardian.name} ({guardian.threat_rank}) on Floor {floor.floor_number}: {floor.name}!",
                        survivors[0].id if survivors else None,
                    )
                )
                notifications.append(
                    (
                        "FLOOR_CLEARED",
                        f"FLOOR {floor.floor_number} CLEARED — {floor.name}",
                        f"Floor {floor.floor_number} of {dungeon.name} has been conquered by {party.name}.",
                        survivors[0].id if survivors else None,
                    )
                )
                global_events.append(
                    (
                        "DUNGEON",
                        f"HISTORIC TRIUMPH: {party.name} defeated {guardian.name} and cleared Floor {floor.floor_number} ({floor.name}) of {dungeon.name}!",
                    )
                )
            elif res_g.retreated:
                outcome = "retreated"
                notes_parts.append(f"Tactical retreat from {guardian.name}")
            elif casualties_list:
                outcome = "casualties"

        for m in members:
            if m.life_status == "alive":
                m.dungeons_explored += 1
                progression.award_skill_xp(m, "dungeon_navigation", 7.0, tick, notifications)
                dirty_citizens.add(m.id)

        exp_id = f"exp-{tick}-{rng.randint(1000, 9999)}"
        loot_str = ", ".join(f"+{v} {k}" for k, v in sorted(loot_collected.items())) if loot_collected else "none"
        exp_rec = ExpeditionRecordData(
            id=exp_id,
            world_id=world_id,
            dungeon_id=dungeon.id,
            dungeon_name=dungeon.name,
            party_id=party.id,
            party_name=party.name,
            leader_name=party.leader_name,
            member_names=list(party.member_names),
            floor_number=floor.floor_number,
            floor_name=floor.name,
            started_tick=party.formed_tick,
            ended_tick=tick,
            outcome=outcome,  # type: ignore[arg-type]
            rooms_mapped=rooms_mapped,
            casualties=len(casualties_list),
            loot_summary=loot_str,
            notes="; ".join(notes_parts) if notes_parts else f"Mapped {rooms_mapped} chamber(s) on Floor {floor.floor_number}.",
        )
        expeditions_out.insert(0, exp_rec)
        if len(expeditions_out) > 120:
            del expeditions_out[120:]
        dirty_expeditions.add(exp_id)
        return (outcome in ("explored", "floor_cleared", "guardian_defeated")), casualties_list
