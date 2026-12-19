"""Deterministic wildlife & fantasy monster ecology engine for Project Prometheus v0.8: Legends."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.core.config import (
    FAUNA_REPRO_CADENCE_TICKS,
    FAUNA_STEP_CADENCE_TICKS,
    MONSTER_INITIAL_OVERWORLD,
    MONSTER_MAX_OVERWORLD,
    MONSTER_SETTLEMENT_BUFFER,
    MONSTERS_REGISTRY_PATH,
    WILDLIFE_INITIAL_GROUPS,
    WILDLIFE_MAX_GROUPS_WORLD,
    WILDLIFE_REGISTRY_PATH,
)
from app.models.schemas import (
    CitizenData,
    MonsterEntityData,
    SanctuaryWardData,
    SettlementData,
    TileData,
    WildlifeEntityData,
    WorldDisasterData,
    WorldThemeType,
)
from app.simulation.agriculture import ResourceLedger
from app.simulation.mana import ManaSystem
from app.simulation.rng import FastRNG, SeededRNG

THREAT_RANK_WEIGHT: Dict[str, int] = {
    "F": 8,
    "E": 18,
    "D": 32,
    "C": 48,
    "B": 65,
    "A": 82,
    "S": 96,
    "SS": 100,
    "SSS": 100,
}

_CARDINAL_DIRS: Tuple[Tuple[int, int], ...] = (
    (0, 0),
    (1, 0),
    (-1, 0),
    (0, 1),
    (0, -1),
)


class WildlifeRegistry:
    """Data-driven registry of natural wildlife species."""

    def __init__(self, path: Path = WILDLIFE_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self._items: Dict[str, dict] = {item["id"]: item for item in raw.get("wildlife", [])}
        self._order: List[str] = [item["id"] for item in raw.get("wildlife", [])]

    def all(self) -> List[dict]:
        return [self._items[k] for k in self._order]

    def get(self, species_id: str) -> Optional[dict]:
        return self._items.get(species_id)

    def ids(self) -> List[str]:
        return list(self._order)


class MonsterRegistry:
    """Data-driven registry of original High Fantasy monsters."""

    def __init__(self, path: Path = MONSTERS_REGISTRY_PATH) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self._items: Dict[str, dict] = {item["id"]: item for item in raw.get("monsters", [])}
        self._order: List[str] = [item["id"] for item in raw.get("monsters", [])]

    def all(self) -> List[dict]:
        return [self._items[k] for k in self._order]

    def get(self, species_id: str) -> Optional[dict]:
        return self._items.get(species_id)

    def ids(self) -> List[str]:
        return list(self._order)


@dataclass(slots=True)
class FaunaStepReport:
    wildlife_born: int = 0
    wildlife_died: int = 0
    monsters_emerged: int = 0
    monsters_died: int = 0
    mana_drawn: float = 0.0


class FaunaEcologySystem:
    """Resource-conserving, deterministic wildlife & fantasy monster ecosystem."""

    def __init__(
        self,
        wildlife_registry: Optional[WildlifeRegistry] = None,
        monster_registry: Optional[MonsterRegistry] = None,
    ) -> None:
        self.wildlife_registry = wildlife_registry or WildlifeRegistry()
        self.monster_registry = monster_registry or MonsterRegistry()

    @staticmethod
    def _min_settlement_dist(
        x: int,
        y: int,
        settlements: Dict[str, SettlementData],
    ) -> int:
        best = 999
        for sett in settlements.values():
            if sett.status != "active":
                continue
            d = abs(sett.x - x) + abs(sett.y - y)
            if d < best:
                best = d
        return best

    def initialize_ecosystems(
        self,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        tiles: List[TileData],
        width: int,
        height: int,
        settlements: Dict[str, SettlementData],
        tick: int,
    ) -> Tuple[List[WildlifeEntityData], List[MonsterEntityData]]:
        """
        Deterministically populate natural wildlife (both themes) and overworld fantasy
        monsters (High Fantasy-Isekai ONLY). Never modifies terrain or citizen RNG streams.
        """
        rng = SeededRNG(seed, f"fauna_genesis_v08:{world_theme}:{tick}")
        wildlife_out: List[WildlifeEntityData] = []
        monsters_out: List[MonsterEntityData] = []

        # Partition candidate tiles by biome once
        by_biome: Dict[str, List[TileData]] = {
            "plains": [],
            "forest": [],
            "desert": [],
            "mountain": [],
            "water": [],
        }
        for t in tiles:
            if t.biome in by_biome:
                if t.biome == "water" and t.water_kind not in ("lake", "saltwater"):
                    continue
                by_biome[t.biome].append(t)

        # 1. Natural Wildlife (both themes) — scale smoothly with world area (exact 1.0x on 64x64)
        area_scale = 1.0 if (width * height) <= 4096 else min(2.5, math.sqrt((width * height) / 4096.0))
        wildlife_init_cap = int(round(WILDLIFE_INITIAL_GROUPS * area_scale))
        wildlife_world_cap = int(round(WILDLIFE_MAX_GROUPS_WORLD * area_scale))
        monster_init_cap = int(round(MONSTER_INITIAL_OVERWORLD * area_scale))
        species_list = self.wildlife_registry.all()
        if species_list:
            used_coords: Set[Tuple[int, int]] = set()
            target_groups = min(wildlife_init_cap, wildlife_world_cap)
            for idx in range(target_groups):
                sp = species_list[idx % len(species_list)]
                preferred = sp.get("preferred_biomes") or sp.get("habitats") or ["plains"]
                pool: List[TileData] = []
                for b in preferred:
                    pool.extend(by_biome.get(b, []))
                if not pool:
                    for b in sp.get("habitats", ["plains"]):
                        pool.extend(by_biome.get(b, []))
                if not pool:
                    continue

                chosen: Optional[TileData] = None
                for _attempt in range(18):
                    cand = pool[rng.randint(0, len(pool) - 1)]
                    if (cand.x, cand.y) in used_coords:
                        continue
                    # Predators keep at least 4 tiles from active settlements on genesis
                    if sp["diet"] == "predator" and self._min_settlement_dist(cand.x, cand.y, settlements) < 4:
                        continue
                    chosen = cand
                    break
                if chosen is None:
                    chosen = pool[rng.randint(0, len(pool) - 1)]
                used_coords.add((chosen.x, chosen.y))

                base_sz = int(sp["base_group_size"])
                jitter = rng.randint(-1, 1)
                group_size = max(int(sp["min_group_size"]), min(int(sp["max_group_size"]), base_sz + jitter))
                wid = f"wl-{idx + 1:04d}-{rng.randint(1000, 9999)}"
                wildlife_out.append(
                    WildlifeEntityData(
                        id=wid,
                        world_id=world_id,
                        species_id=sp["id"],
                        name=sp["name"],
                        diet=sp["diet"],
                        x=chosen.x,
                        y=chosen.y,
                        home_x=chosen.x,
                        home_y=chosen.y,
                        group_size=group_size,
                        max_group_size=int(sp["max_group_size"]),
                        health=float(sp["health"]),
                        max_health=float(sp["health"]),
                        level=int(sp["level"]),
                        threat_rank=sp["threat_rank"],
                        hunger=0.88,
                        age_days=rng.randint(60, 420),
                        status="alive",
                        last_repro_tick=tick,
                        color=sp.get("color", "#a3e635"),
                    )
                )

        # 2. Original Fantasy Monsters (STRICTLY High Fantasy-Isekai ONLY)
        if world_theme == "high_fantasy_isekai":
            monster_specs = self.monster_registry.all()
            counts_by_species: Dict[str, int] = {}
            used_m_coords: Set[Tuple[int, int]] = set()
            idx_counter = 0

            # Seed deterministic distribution across roster respecting max_overworld_count & mana/buffer
            for sp in monster_specs:
                if len(monsters_out) >= monster_init_cap:
                    break
                sp_id = sp["id"]
                sp_cap = int(sp.get("max_overworld_count", 2))
                if area_scale > 1.0 and not sp.get("is_unique_guardian"):
                    sp_cap = max(sp_cap, int(round(sp_cap * area_scale)))
                desired = 1 if sp.get("is_unique_guardian") else min(sp_cap, int(round((2 if sp["threat_rank"] in ("E", "D", "C") else 1) * area_scale)))

                # Candidate tiles matching habitat, min_mana, and >= MONSTER_SETTLEMENT_BUFFER
                cands: List[TileData] = []
                min_mana = float(sp.get("min_mana", 0.2))
                for b in sp.get("habitats", ["forest"]):
                    for t in by_biome.get(b, []):
                        if t.mana_concentration < min_mana:
                            continue
                        if self._min_settlement_dist(t.x, t.y, settlements) < MONSTER_SETTLEMENT_BUFFER:
                            continue
                        cands.append(t)

                # Fallback relaxing min_mana slightly on low-mana seeds while still honoring settlement buffer
                if not cands:
                    for b in sp.get("habitats", ["forest"]):
                        for t in by_biome.get(b, []):
                            if self._min_settlement_dist(t.x, t.y, settlements) >= MONSTER_SETTLEMENT_BUFFER:
                                cands.append(t)
                if not cands:
                    continue

                for _ in range(desired):
                    if len(monsters_out) >= monster_init_cap:
                        break
                    if counts_by_species.get(sp_id, 0) >= sp_cap:
                        break
                    chosen = None
                    for _try in range(20):
                        t = cands[rng.randint(0, len(cands) - 1)]
                        if (t.x, t.y) not in used_m_coords:
                            chosen = t
                            break
                    if chosen is None:
                        continue
                    used_m_coords.add((chosen.x, chosen.y))
                    idx_counter += 1
                    counts_by_species[sp_id] = counts_by_species.get(sp_id, 0) + 1
                    mid = f"mon-{idx_counter:04d}-{rng.randint(1000, 9999)}"
                    monsters_out.append(self._make_monster_from_spec(mid, world_id, sp, chosen.x, chosen.y, rng))

        return wildlife_out, monsters_out

    @staticmethod
    def _make_monster_from_spec(
        monster_id: str,
        world_id: str,
        sp: dict,
        x: int,
        y: int,
        rng: SeededRNG,
        dungeon_id: Optional[str] = None,
        floor_number: Optional[int] = None,
    ) -> MonsterEntityData:
        lvl_var = 0 if sp.get("is_unique_guardian") else rng.randint(0, 1)
        level = int(sp["base_level"]) + lvl_var
        scale = 1.0 + lvl_var * 0.08
        hp = round(float(sp["health"]) * scale, 1)
        mp = round(float(sp["mana"]) * scale, 1)
        return MonsterEntityData(
            id=monster_id,
            world_id=world_id,
            species_id=sp["id"],
            name=sp["name"],
            category=sp["category"],
            threat_rank=sp["threat_rank"],
            level=level,
            x=x,
            y=y,
            home_x=x,
            home_y=y,
            health=hp,
            max_health=hp,
            mana=mp,
            max_mana=mp,
            attack=round(float(sp["attack"]) * scale, 1),
            defense=round(float(sp["defense"]) * scale, 1),
            magic_power=round(float(sp["magic_power"]) * scale, 1),
            agility=round(float(sp["agility"]) * scale, 1),
            elemental_affinity=sp.get("elemental_affinity", "nature"),
            abilities=list(sp.get("abilities", [])),
            territory_radius=int(sp.get("territory_radius", 5)),
            aggression=float(sp.get("aggression", 0.45)),
            status="alive",
            is_unique_guardian=bool(sp.get("is_unique_guardian", False)),
            dungeon_id=dungeon_id,
            floor_number=floor_number,
            age_days=rng.randint(90, 900) if dungeon_id is None else 0,
            color=sp.get("color", "#f43f5e"),
        )

    def step_fauna(
        self,
        tick: int,
        world_id: str,
        seed: str,
        world_theme: WorldThemeType,
        tiles: List[TileData],
        width: int,
        height: int,
        settlements: Dict[str, SettlementData],
        wildlife_by_id: Dict[str, WildlifeEntityData],
        monsters_by_id: Dict[str, MonsterEntityData],
        deleted_wildlife: Set[str],
        deleted_monsters: Set[str],
        dirty_tiles: Set[int],
        dirty_wildlife: Set[str],
        dirty_monsters: Set[str],
        ledger: ResourceLedger,
        mana_system: Optional[ManaSystem] = None,
        active_disasters: Optional[List[WorldDisasterData]] = None,
        sanctuary_wards: Optional[List[SanctuaryWardData]] = None,
    ) -> FaunaStepReport:
        """
        Advance wildlife and fantasy monsters on staggered 5-tick / 30-tick cadences.
        Conserves tile food and tile mana_reserve strictly without artificial spawning.
        """
        report = FaunaStepReport()
        if tick <= 0 or (tick % FAUNA_STEP_CADENCE_TICKS != 0):
            return report

        rng = FastRNG.from_stream(seed, f"fauna_step_v08:{tick}")
        elapsed = FAUNA_STEP_CADENCE_TICKS
        is_repro_tick = (tick % FAUNA_REPRO_CADENCE_TICKS == 0)

        # Build deterministic spatial index of alive herbivores for predator feeding
        prey_buckets: Dict[Tuple[int, int], List[WildlifeEntityData]] = {}
        for wid_p in sorted(wildlife_by_id.keys()):
            wl = wildlife_by_id[wid_p]
            if wl.status != "alive" or wl.group_size <= 0:
                continue
            if wl.diet in ("herbivore", "omnivore"):
                prey_buckets.setdefault((wl.x // 4, wl.y // 4), []).append(wl)

        # 1. Step Natural Wildlife (deterministic sorted order)
        alive_wildlife_count = 0
        for wid in sorted(list(wildlife_by_id.keys())):
            wl = wildlife_by_id.get(wid)
            if wl is None or wl.status != "alive":
                continue
            sp = self.wildlife_registry.get(wl.species_id)
            if sp is None:
                continue

            wl.age_days += elapsed
            wl.hunger = max(0.0, round(wl.hunger - 0.014 * elapsed, 3))

            tile_idx = wl.y * width + wl.x
            tile = tiles[tile_idx]

            # Feeding (conserved against real tile resources or prey wildlife)
            if wl.diet == "aquatic":
                if tile.biome == "water" and tile.resource_amount > 8:
                    wl.hunger = min(1.0, round(wl.hunger + 0.14, 3))
            elif wl.diet in ("herbivore", "omnivore"):
                # Graze gently only when tile has healthy forage/grain surplus (>12)
                if tile.resource_type in ("forage", "grain") and tile.resource_amount > 12:
                    take = min(int(sp.get("forage_consumption", 1)), tile.resource_amount - 10)
                    if take > 0:
                        tile.resource_amount -= take
                        dirty_tiles.add(tile_idx)
                        wl.hunger = min(1.0, round(wl.hunger + 0.16, 3))
                elif tile.biome in ("plains", "forest") and tile.fertility >= 0.35:
                    wl.hunger = min(1.0, round(wl.hunger + 0.10, 3))
                elif tile.biome == "desert" and wl.species_id == "dune_gazelle":
                    wl.hunger = min(1.0, round(wl.hunger + 0.09, 3))
            elif wl.diet == "predator":
                if wl.hunger < 0.72:
                    bx, by = wl.x // 4, wl.y // 4
                    prey_found: Optional[WildlifeEntityData] = None
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            for cand in prey_buckets.get((bx + dx, by + dy), ()):
                                if cand.status == "alive" and cand.group_size > 1:
                                    if abs(cand.x - wl.x) + abs(cand.y - wl.y) <= 4:
                                        prey_found = cand
                                        break
                            if prey_found is not None:
                                break
                        if prey_found is not None:
                            break
                    if prey_found is not None:
                        prey_found.group_size -= 1
                        dirty_wildlife.add(prey_found.id)
                        wl.hunger = min(1.0, round(wl.hunger + 0.32, 3))
                    else:
                        # Small incidental prey keeps predators from instant extinction on sparse seeds
                        if tile.biome in ("forest", "mountain", "plains") and rng.random() < 0.25:
                            wl.hunger = min(1.0, round(wl.hunger + 0.14, 3))

            # Health recovery or starvation attrition
            if wl.hunger < 0.15:
                wl.health = max(0.0, round(wl.health - 3.5, 1))
                if wl.health <= 0.0:
                    wl.group_size -= 1
                    wl.health = wl.max_health * 0.65 if wl.group_size > 0 else 0.0
            elif wl.health < wl.max_health and wl.hunger > 0.45:
                wl.health = min(wl.max_health, round(wl.health + 2.5, 1))

            # Natural aging mortality
            lifespan = int(sp.get("lifespan_days", 3600))
            if wl.age_days > lifespan and rng.random() < 0.08:
                wl.group_size -= 1
                wl.age_days = int(lifespan * 0.45)

            if wl.group_size <= 0:
                wl.status = "deceased"
                wl.group_size = 0
                wl.health = 0.0
                deleted_wildlife.add(wl.id)
                wildlife_by_id.pop(wl.id, None)
                report.wildlife_died += 1
                continue

            # Movement within territory / suitable habitat
            habitats = set(sp.get("habitats", ["plains"]))
            terr_r = int(sp.get("territory_radius", 5))
            if rng.random() < 0.55:
                best_moves: List[Tuple[int, int]] = []
                for dx, dy in _CARDINAL_DIRS[1:]:
                    nx, ny = wl.x + dx, wl.y + dy
                    if not (0 <= nx < width and 0 <= ny < height):
                        continue
                    nt = tiles[ny * width + nx]
                    if nt.biome not in habitats:
                        continue
                    if wl.diet == "predator" and self._min_settlement_dist(nx, ny, settlements) < 3:
                        continue
                    if abs(nx - wl.home_x) + abs(ny - wl.home_y) > terr_r + 2:
                        continue
                    best_moves.append((nx, ny))
                if best_moves:
                    nx, ny = best_moves[rng.randint(0, len(best_moves) - 1)]
                    wl.x, wl.y = nx, ny

            # Bounded carrying-capacity reproduction
            if is_repro_tick and wl.hunger >= 0.62 and (tick - wl.last_repro_tick) >= 60:
                repro_chance = float(sp.get("reproduction_rate", 0.12))
                if wl.group_size < wl.max_group_size and rng.random() < repro_chance:
                    wl.group_size += 1
                    wl.last_repro_tick = tick
                    report.wildlife_born += 1
                elif (
                    wl.group_size >= wl.max_group_size - 1
                    and len(wildlife_by_id) < (WILDLIFE_MAX_GROUPS_WORLD if (width * height) <= 4096 else int(round(WILDLIFE_MAX_GROUPS_WORLD * min(2.5, math.sqrt((width * height) / 4096.0)))))
                    and rng.random() < repro_chance * 0.45
                ):
                    # Split a healthy herd into a neighboring habitat tile
                    split_sz = max(2, wl.group_size // 2)
                    wl.group_size -= split_sz
                    wl.last_repro_tick = tick
                    new_id = f"wl-{tick}-{rng.randint(1000, 9999)}"
                    while new_id in wildlife_by_id:
                        new_id = f"wl-{tick}-{rng.randint(1000, 9999)}"
                    nx, ny = wl.x, wl.y
                    for dx, dy in _CARDINAL_DIRS[1:]:
                        tx, ty = wl.x + dx, wl.y + dy
                        if 0 <= tx < width and 0 <= ty < height and tiles[ty * width + tx].biome in habitats:
                            nx, ny = tx, ty
                            break
                    child = WildlifeEntityData(
                        id=new_id,
                        world_id=world_id,
                        species_id=wl.species_id,
                        name=wl.name,
                        diet=wl.diet,
                        x=nx,
                        y=ny,
                        home_x=nx,
                        home_y=ny,
                        group_size=split_sz,
                        max_group_size=wl.max_group_size,
                        health=wl.max_health,
                        max_health=wl.max_health,
                        level=wl.level,
                        threat_rank=wl.threat_rank,
                        hunger=0.80,
                        age_days=30,
                        status="alive",
                        last_repro_tick=tick,
                        color=wl.color,
                    )
                    wildlife_by_id[new_id] = child
                    dirty_wildlife.add(new_id)
                    report.wildlife_born += 1

            dirty_wildlife.add(wl.id)
            alive_wildlife_count += 1

        # 2. Step Overworld Fantasy Monsters (STRICTLY High Fantasy-Isekai ONLY)
        if world_theme == "high_fantasy_isekai":
            active_mana_surges = [
                d for d in (active_disasters or [])
                if d.status == "active" and d.disaster_type == "leyline_mana_surge"
            ]
            overworld_alive_by_species: Dict[str, int] = {}
            total_overworld_alive = 0
            defeated_unique_species: Set[str] = set()

            for mon in monsters_by_id.values():
                if mon.dungeon_id is not None:
                    continue
                if mon.status == "alive":
                    total_overworld_alive += 1
                    overworld_alive_by_species[mon.species_id] = overworld_alive_by_species.get(mon.species_id, 0) + 1
                elif mon.is_unique_guardian:
                    defeated_unique_species.add(mon.species_id)

            for mid in sorted(list(monsters_by_id.keys())):
                mon = monsters_by_id.get(mid)
                if mon is None or mon.status != "alive" or mon.dungeon_id is not None:
                    continue
                sp = self.monster_registry.get(mon.species_id)
                if sp is None:
                    continue

                mon.age_days += elapsed
                t_idx = mon.y * width + mon.x
                tile = tiles[t_idx]

                # Real planetary mana upkeep (never conjures free mana; syncs ManaSystem.depleted_tiles)
                upkeep = float(sp.get("mana_upkeep_per_step", 0.5))
                tile_mana = float(tile.mana_reserve if tile.mana_reserve is not None else 0.0)
                req_draw = min(upkeep, max(0.0, tile_mana - 2.0))
                if req_draw > 0.0:
                    if mana_system is not None:
                        drawn = mana_system.draw_tile_mana(tile, req_draw, tile_idx=t_idx, ledger=ledger)
                    else:
                        drawn = req_draw
                        tile.mana_reserve = round(max(0.0, tile_mana - drawn), 2)
                        ledger.mana_drawn_from_tiles = round(ledger.mana_drawn_from_tiles + drawn, 3)
                    dirty_tiles.add(t_idx)
                    report.mana_drawn += drawn
                    mon.mana = min(mon.max_mana, round(mon.mana + drawn * 2.0, 1))
                    if mon.health < mon.max_health:
                        mon.health = min(mon.max_health, round(mon.health + mon.max_health * 0.03, 1))
                else:
                    # Insufficient local mana causes mild attrition & motivates migration
                    mon.mana = max(0.0, round(mon.mana - upkeep, 1))
                    if mon.mana <= 0.0:
                        mon.health = max(1.0, round(mon.health - 2.0, 1))

                # Movement: respect settlement buffer unless drawn by an active Leyline Mana Surge
                habitats = set(sp.get("habitats", ["forest", "mountain"]))
                terr_r = int(mon.territory_radius)
                near_surge = any(abs(mon.x - d.x) + abs(mon.y - d.y) <= d.radius + 4 for d in active_mana_surges)
                min_buffer = 2 if near_surge else MONSTER_SETTLEMENT_BUFFER

                if rng.random() < 0.45:
                    candidates: List[Tuple[float, int, int]] = []
                    for dx, dy in _CARDINAL_DIRS[1:]:
                        nx, ny = mon.x + dx, mon.y + dy
                        if not (0 <= nx < width and 0 <= ny < height):
                            continue
                        nt = tiles[ny * width + nx]
                        if nt.biome not in habitats:
                            continue
                        if self._min_settlement_dist(nx, ny, settlements) < min_buffer:
                            continue
                        if sanctuary_wards and any(
                            abs(nx - w.x) + abs(ny - w.y) <= w.radius for w in sanctuary_wards
                        ):
                            continue
                        if abs(nx - mon.home_x) + abs(ny - mon.home_y) > terr_r + 2:
                            continue
                        score = float(nt.mana_reserve or 0.0) + rng.random() * 4.0
                        candidates.append((score, nx, ny))
                    if candidates:
                        candidates.sort(key=lambda item: item[0], reverse=True)
                        _, nx, ny = candidates[0]
                        mon.x, mon.y = nx, ny

                # Natural aging mortality for non-unique monsters
                lifespan = int(sp.get("lifespan_days", 14400))
                if not mon.is_unique_guardian and mon.age_days > lifespan and rng.random() < 0.04:
                    mon.status = "defeated"
                    mon.defeated_tick = tick
                    mon.defeated_by_names = ["Natural Aging"]
                    dirty_monsters.add(mon.id)
                    report.monsters_died += 1
                    continue

                dirty_monsters.add(mon.id)

            # Bounded ecological replenishment of non-unique overworld monsters ONLY when mana is rich
            area_scale = 1.0 if (width * height) <= 4096 else min(2.5, math.sqrt((width * height) / 4096.0))
            monster_world_cap = MONSTER_MAX_OVERWORLD if area_scale == 1.0 else int(round(MONSTER_MAX_OVERWORLD * area_scale))
            if is_repro_tick and total_overworld_alive < monster_world_cap:
                for sp in self.monster_registry.all():
                    if total_overworld_alive >= monster_world_cap:
                        break
                    if sp.get("is_unique_guardian"):
                        continue
                    sp_id = sp["id"]
                    repro = float(sp.get("reproduction_rate", 0.0))
                    if repro <= 0.0:
                        continue
                    cur_cnt = overworld_alive_by_species.get(sp_id, 0)
                    sp_cap = int(sp.get("max_overworld_count", 2))
                    if area_scale > 1.0:
                        sp_cap = max(sp_cap, int(round(sp_cap * area_scale)))
                    if cur_cnt >= sp_cap or cur_cnt == 0:
                        continue
                    if rng.random() >= repro:
                        continue
                    # Pick an existing alive parent of this species on a mana-rich frontier tile (sorted for determinism)
                    parents = sorted(
                        [
                            m for m in monsters_by_id.values()
                            if m.status == "alive" and m.dungeon_id is None and m.species_id == sp_id
                        ],
                        key=lambda item: item.id,
                    )
                    if not parents:
                        continue
                    parent = parents[rng.randint(0, len(parents) - 1)]
                    p_idx = parent.y * width + parent.x
                    p_tile = tiles[p_idx]
                    if float(p_tile.mana_reserve or 0.0) < 18.0:
                        continue
                    if self._min_settlement_dist(parent.x, parent.y, settlements) < MONSTER_SETTLEMENT_BUFFER:
                        continue
                    # Consume real ambient tile mana to form offspring
                    if mana_system is not None:
                        drawn_birth = mana_system.draw_tile_mana(p_tile, 8.0, tile_idx=p_idx, ledger=ledger)
                    else:
                        drawn_birth = 8.0
                        p_tile.mana_reserve = round(max(0.0, float(p_tile.mana_reserve or 0.0) - 8.0), 2)
                        ledger.mana_drawn_from_tiles = round(ledger.mana_drawn_from_tiles + 8.0, 3)
                    dirty_tiles.add(p_idx)
                    report.mana_drawn += drawn_birth
                    new_mid = f"mon-{tick}-{rng.randint(1000, 9999)}"
                    while new_mid in monsters_by_id:
                        new_mid = f"mon-{tick}-{rng.randint(1000, 9999)}"
                    offspring = self._make_monster_from_spec(new_mid, world_id, sp, parent.x, parent.y, rng)
                    monsters_by_id[new_mid] = offspring
                    dirty_monsters.add(new_mid)
                    overworld_alive_by_species[sp_id] = cur_cnt + 1
                    total_overworld_alive += 1
                    report.monsters_emerged += 1

        return report

    def harvest_wildlife(
        self,
        wildlife: WildlifeEntityData,
        recipient_inventory: Dict[str, int],
        ledger: ResourceLedger,
        deleted_wildlife: Set[str],
        wildlife_by_id: Dict[str, WildlifeEntityData],
    ) -> Dict[str, int]:
        """Harvest 1 animal from a wildlife group with exact ResourceLedger conservation."""
        sp = self.wildlife_registry.get(wildlife.species_id)
        if sp is None or wildlife.status != "alive" or wildlife.group_size <= 0:
            return {}
        wildlife.group_size -= 1
        if wildlife.group_size <= 0:
            wildlife.status = "deceased"
            wildlife.health = 0.0
            deleted_wildlife.add(wildlife.id)
            wildlife_by_id.pop(wildlife.id, None)
        food_yield = int(sp.get("food_yield_per_hunt", 2))
        hide_yield = int(sp.get("hide_yield_per_hunt", 1))
        gained: Dict[str, int] = {}
        if food_yield > 0:
            recipient_inventory["food"] = int(recipient_inventory.get("food", 0)) + food_yield
            gained["food"] = food_yield
            ledger.harvested_from_wildlife += food_yield
        if hide_yield > 0:
            recipient_inventory["raw_hide"] = int(recipient_inventory.get("raw_hide", 0)) + hide_yield
            gained["raw_hide"] = hide_yield
            ledger.harvested_from_wildlife += hide_yield
        return gained

    def harvest_monster(
        self,
        monster: MonsterEntityData,
        recipient_inventory: Dict[str, int],
        ledger: ResourceLedger,
    ) -> Dict[str, int]:
        """Harvest conserved drops from a defeated monster."""
        sp = self.monster_registry.get(monster.species_id)
        drops = dict(sp.get("drops", {})) if sp else {"mana_core": 1, "aether_shard": 1}
        gained: Dict[str, int] = {}
        for res_key, qty in drops.items():
            q = int(qty)
            if q > 0:
                recipient_inventory[res_key] = int(recipient_inventory.get(res_key, 0)) + q
                gained[res_key] = q
                ledger.harvested_from_monsters += q
        return gained

    @staticmethod
    def compute_threat_grid(
        width: int,
        height: int,
        wildlife_by_id: Dict[str, WildlifeEntityData],
        monsters_by_id: Dict[str, MonsterEntityData],
        disasters: Optional[List[WorldDisasterData]] = None,
    ) -> List[int]:
        """Compute a compact 0-100 spatial danger map from active predators, monsters & disasters."""
        grid = [0] * (width * height)

        for wl in wildlife_by_id.values():
            if wl.status != "alive" or wl.diet != "predator":
                continue
            w = THREAT_RANK_WEIGHT.get(wl.threat_rank, 15)
            rad = 3
            for dy in range(-rad, rad + 1):
                ny = wl.y + dy
                if ny < 0 or ny >= height:
                    continue
                for dx in range(-rad, rad + 1):
                    nx = wl.x + dx
                    if nx < 0 or nx >= width:
                        continue
                    d = abs(dx) + abs(dy)
                    if d <= rad:
                        val = int(w * (1.0 - d / (rad + 1)))
                        idx = ny * width + nx
                        if val > grid[idx]:
                            grid[idx] = val

        for mon in monsters_by_id.values():
            if mon.status != "alive" or mon.dungeon_id is not None:
                continue
            w = THREAT_RANK_WEIGHT.get(mon.threat_rank, 35)
            rad = min(5, max(3, mon.territory_radius - 1))
            for dy in range(-rad, rad + 1):
                ny = mon.y + dy
                if ny < 0 or ny >= height:
                    continue
                for dx in range(-rad, rad + 1):
                    nx = mon.x + dx
                    if nx < 0 or nx >= width:
                        continue
                    d = abs(dx) + abs(dy)
                    if d <= rad:
                        val = int(w * (1.0 - d / (rad + 1.5)))
                        idx = ny * width + nx
                        if val > grid[idx]:
                            grid[idx] = min(100, val)

        for dis in disasters or []:
            if dis.status != "active":
                continue
            rad = max(2, min(6, dis.radius))
            base = int(55 + dis.severity * 40)
            for dy in range(-rad, rad + 1):
                ny = dis.y + dy
                if ny < 0 or ny >= height:
                    continue
                for dx in range(-rad, rad + 1):
                    nx = dis.x + dx
                    if nx < 0 or nx >= width:
                        continue
                    d = abs(dx) + abs(dy)
                    if d <= rad:
                        val = int(base * (1.0 - d / (rad + 1.2)))
                        idx = ny * width + nx
                        if val > grid[idx]:
                            grid[idx] = min(100, val)

        return grid
