"""High-performance autonomous citizen AI, life stages, bloodlines, progression, economy & arcana (v0.7)."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import DAYS_PER_YEAR, HERBAL_SALVE_COOLDOWN_TICKS, MANA_FATIGUE_HARD_LIMIT
from app.models.schemas import (
    APTITUDE_KEYS,
    ATTRIBUTE_KEYS,
    AllocationModeType,
    CitizenActionType,
    CitizenAptitudes,
    CitizenAttributes,
    CitizenData,
    CitizenMemoryEntry,
    CitizenNeeds,
    CitizenPersonalEvent,
    CitizenProgression,
    CitizenTraits,
    ELEMENTAL_AFFINITY_KEYS,
    FOOD_RESOURCE_TYPES,
    MATERIAL_STORAGE_KEYS,
    NotificationCategoryType,
    PopulationSummary,
    SpeciesConfig,
    TileData,
    TitleRecord,
    WorldThemeType,
)
from app.simulation.agriculture import (
    ResourceLedger,
    deposit_resource,
    perform_farm_work,
    settlement_material_used,
    withdraw_resource,
)
from app.simulation.bloodlines import BloodlinesSystem, compute_life_stage
from app.simulation.city_management import assign_jobs
from app.simulation.climate import clamp01
from app.simulation.combat import CombatSystem
from app.simulation.crafting import CraftingSystem
from app.simulation.ecology import consume_tile_resource
from app.simulation.ecology_fauna import FaunaEcologySystem
from app.simulation.economy import EconomySystem
from app.simulation.enchanting import EnchantmentSystem, get_unique_skill_bonus
from app.simulation.freshwater import consume_tile_freshwater
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildSystem
from app.simulation.magic import MagicSystem, get_active_buff_magnitude, prune_expired_buffs
from app.simulation.mana import ManaSystem
from app.simulation.progression import ProgressionSystem, RANK_INDEX, RANK_ORDER
from app.simulation.rng import FastRNG, SeededRNG, derive_int_seed
from app.simulation.settlements import SettlementSystem
from app.simulation.technology import TechnologySystem
from app.simulation.trade import TradeSystem
from app.simulation.wealth import WealthSystem
from app.simulation.spatial import SpatialIndex
from app.simulation.species import SpeciesRegistry

MAX_PERSONAL_EVENTS = 20
_CARDINAL_DIRS: Tuple[Tuple[int, int], ...] = ((0, -1), (1, 0), (0, 1), (-1, 0))


def _clamp_int(val: int, low: int, high: int) -> int:
    return low if val < low else (high if val > high else val)


def _append_personal_event(citizen: CitizenData, tick: int, message: str) -> None:
    citizen.recent_events.insert(0, CitizenPersonalEvent(tick=tick, message=message))
    if len(citizen.recent_events) > MAX_PERSONAL_EVENTS:
        del citizen.recent_events[MAX_PERSONAL_EVENTS:]


def _citizen_int_id(citizen_id: str) -> int:
    if citizen_id.startswith("soul-"):
        try:
            return int(citizen_id[5:])
        except ValueError:
            pass
    return sum(ord(ch) * (i + 1) for i, ch in enumerate(citizen_id))


def compute_population_summary(
    living_citizens: List[CitizenData],
    deceased_citizens: List[CitizenData],
    awakened: bool,
    active_families: int = 0,
    total_births: int = 0,
) -> PopulationSummary:
    living = len(living_citizens)
    deceased = len(deceased_citizens)
    total = living + deceased
    if total == 0:
        return PopulationSummary(awakened=awakened, active_families=active_families, total_births=total_births)

    species_living: Dict[str, int] = {}
    species_deceased: Dict[str, int] = {}
    ancestry_living: Dict[str, int] = {}
    life_stage_counts: Dict[str, int] = {}
    generation_counts: Dict[str, int] = {}
    class_counts: Dict[str, int] = {}
    skill_counts: Dict[str, int] = {}
    deaths_by_cause: Dict[str, int] = {}

    hp_sum = 0.0
    mp_sum = 0.0
    hunger_sum = 0.0
    thirst_sum = 0.0
    level_sum = 0
    highest_level = 1
    highest_rank_idx = 0
    max_gen = 1

    for c in living_citizens:
        species_living[c.species_id] = species_living.get(c.species_id, 0) + 1
        if c.progression.heritage_label:
            hl = c.progression.heritage_label
            ancestry_living[hl] = ancestry_living.get(hl, 0) + 1
        life_stage_counts[c.life_stage] = life_stage_counts.get(c.life_stage, 0) + 1
        gk = f"Gen {c.progression.generation}"
        generation_counts[gk] = generation_counts.get(gk, 0) + 1
        if c.progression.generation > max_gen:
            max_gen = c.progression.generation
        class_counts[c.class_designation] = class_counts.get(c.class_designation, 0) + 1
        for s in c.skills:
            skill_counts[s.name] = skill_counts.get(s.name, 0) + 1
            ridx = RANK_INDEX.get(s.rank, 0)
            if ridx > highest_rank_idx:
                highest_rank_idx = ridx

        hp_sum += (c.health / c.max_health) if c.max_health > 0 else 0.0
        mp_sum += (c.mana / c.max_mana) if c.max_mana > 0 else 0.0
        hunger_sum += c.needs.hunger
        thirst_sum += c.needs.thirst
        level_sum += c.level
        if c.level > highest_level:
            highest_level = c.level

    for c in deceased_citizens:
        species_deceased[c.species_id] = species_deceased.get(c.species_id, 0) + 1
        cause = c.cause_of_death or "unknown"
        deaths_by_cause[cause] = deaths_by_cause.get(cause, 0) + 1
        if c.progression.generation > max_gen:
            max_gen = c.progression.generation
        if c.level > highest_level:
            highest_level = c.level

    return PopulationSummary(
        total=total,
        living=living,
        deceased=deceased,
        awakened=awakened,
        total_births=total_births,
        active_families=active_families,
        max_generation=max_gen,
        average_level=round(level_sum / living, 2) if living > 0 else 1.0,
        highest_level=highest_level,
        highest_skill_rank=RANK_ORDER[highest_rank_idx],
        species_living=species_living,
        species_deceased=species_deceased,
        ancestry_living=ancestry_living,
        life_stage_counts=life_stage_counts,
        generation_counts=generation_counts,
        class_counts=class_counts,
        skill_counts=skill_counts,
        deaths_by_cause=deaths_by_cause,
        mean_health_ratio=round(hp_sum / living, 4) if living > 0 else 0.0,
        mean_mana_ratio=round(mp_sum / living, 4) if living > 0 else 0.0,
        mean_hunger=round(hunger_sum / living, 4) if living > 0 else 0.0,
        mean_thirst=round(thirst_sum / living, 4) if living > 0 else 0.0,
    )


def compute_simulation_hash(
    width: int,
    height: int,
    tiles: List[TileData],
    citizens: List[CitizenData],
    settlements: Optional[List] = None,
    buildings: Optional[List] = None,
    farms: Optional[List] = None,
    polities: Optional[List] = None,
    guilds: Optional[List] = None,
    items: Optional[List] = None,
    trade_routes: Optional[List] = None,
    caravans: Optional[List] = None,
    unclaimed_estates: Optional[List] = None,
    research_projects: Optional[List] = None,
    magitech_devices: Optional[List] = None,
    wildlife: Optional[List] = None,
    monsters: Optional[List] = None,
    parties: Optional[List] = None,
    quests: Optional[List] = None,
    dungeon=None,
    diplomacy: Optional[List] = None,
    disasters: Optional[List] = None,
    armies: Optional[List] = None,
    rivalry=None,
) -> str:
    """Versioned SHA-256 fingerprint over v0.8 simulation state (computed on-demand / save)."""
    hasher = hashlib.sha256()
    hasher.update(f"prometheus-v0.8-sim|{width}x{height}|".encode("utf-8"))
    for t in tiles:
        m_res = t.mana_reserve if t.mana_reserve is not None else 0.0
        hasher.update(
            f"{t.x},{t.y},{t.mana_concentration:.4f},{m_res:.2f},{t.water_kind},{t.freshwater_amount},{t.resource_amount};".encode(
                "utf-8"
            )
        )
    for c in sorted(citizens, key=lambda item: item.id):
        skills_sig = ",".join(f"{s.skill_id}:{s.xp:.1f}" for s in sorted(c.skills, key=lambda x: x.skill_id))
        spells_sig = ",".join(f"{sp.spell_id}:{sp.times_cast}" for sp in sorted(c.known_spells, key=lambda x: x.spell_id))
        uniq_sig = ",".join(sorted(u.skill_id for u in c.unique_skills_earned))
        hasher.update(
            (
                f"{c.id},{c.species_id},{c.x},{c.y},{c.life_status},{c.life_stage},{c.age_days},"
                f"{c.level},{c.experience},{c.class_designation},{c.partner_id},{c.pregnancy_ticks_remaining},"
                f"{c.home_settlement_id},{c.guild_id},{c.copper_balance},{int(c.inheritance_settled)},"
                f"{int(c.magical_awakened)},{c.primary_discipline},{c.mana_fatigue:.3f},{c.spells_cast_count},"
                f"{c.health:.2f},{c.mana:.2f},{c.stamina:.2f},"
                f"{c.needs.hunger:.4f},{c.needs.thirst:.4f},{c.needs.fatigue:.4f},"
                f"{c.current_action},{c.inventory.get('food', 0)},{c.inventory.get('water', 0)},"
                f"{c.inventory.get('timber', 0)},{c.inventory.get('stone', 0)},{c.inventory.get('clay', 0)},"
                f"{skills_sig}|{spells_sig}|{uniq_sig};"
            ).encode("utf-8")
        )
    if settlements:
        for s in sorted(settlements, key=lambda item: item.id):
            t_sig = ",".join(sorted(s.discovered_tech_ids))
            hasher.update(
                f"S:{s.id},{s.tier},{s.status},{s.polity_id},{s.leader_id},{s.legitimacy:.3f},"
                f"{s.reserves.food},{s.reserves.water},{s.reserves.timber},{s.reserves.stone},{s.reserves.clay},"
                f"{s.mana_crystal_charge:.2f},{len(s.spell_archive)},{t_sig};".encode("utf-8")
            )
    if buildings:
        for b in sorted(buildings, key=lambda item: item.id):
            hasher.update(f"B:{b.id},{b.status},{b.work_progress:.2f},{b.condition:.3f};".encode("utf-8"))
    if farms:
        for f in sorted(farms, key=lambda item: item.id):
            hasher.update(f"F:{f.id},{f.crop_state},{f.growth_progress:.3f},{f.total_harvested};".encode("utf-8"))
    if polities:
        for p in sorted(polities, key=lambda item: item.id):
            hasher.update(f"P:{p.id},{p.polity_type},{p.status},{p.capital_settlement_id},{len(p.member_settlement_ids)};".encode("utf-8"))
    if guilds:
        for g in sorted(guilds, key=lambda item: item.id):
            hasher.update(
                f"G:{g.id},{g.guild_type},{g.leader_id},{g.member_count},{g.reputation:.3f},{g.treasury_copper};".encode("utf-8")
            )
    if items:
        for it in sorted(items, key=lambda item: item.id):
            hasher.update(
                f"I:{it.id},{it.template_id},{it.quality},{it.rarity},{it.durability},{it.owner_type},{it.owner_id},"
                f"{it.enchantment_id},{it.cultural_significance};".encode("utf-8")
            )
    if trade_routes:
        for r in sorted(trade_routes, key=lambda item: item.id):
            hasher.update(
                f"R:{r.id},{r.trips_completed},{r.total_goods_moved},{r.total_copper_volume},{int(r.agreement_active)};".encode("utf-8")
            )
    if caravans:
        for cv in sorted(caravans, key=lambda item: item.id):
            hasher.update(
                f"C:{cv.id},{cv.status},{cv.x},{cv.y},{cv.purse_copper};".encode("utf-8")
            )
    if unclaimed_estates:
        for ue in sorted(unclaimed_estates, key=lambda item: item.id):
            hasher.update(
                f"U:{ue.id},{ue.copper_balance},{ue.status};".encode("utf-8")
            )
    if research_projects:
        for rp in sorted(research_projects, key=lambda item: item.id):
            hasher.update(f"RP:{rp.id},{rp.status},{rp.progress:.2f};".encode("utf-8"))
    if magitech_devices:
        for md in sorted(magitech_devices, key=lambda item: item.id):
            hasher.update(f"MD:{md.id},{md.status},{md.cycles_operated};".encode("utf-8"))
    if wildlife:
        for wl in sorted(wildlife, key=lambda item: item.id):
            hasher.update(
                f"WL:{wl.id},{wl.species_id},{wl.x},{wl.y},{wl.group_size},{wl.health:.1f},{wl.status};".encode("utf-8")
            )
    if monsters:
        for mon in sorted(monsters, key=lambda item: item.id):
            hasher.update(
                f"MN:{mon.id},{mon.species_id},{mon.x},{mon.y},{mon.health:.1f},{mon.mana:.1f},{mon.status},{mon.kills_count};".encode("utf-8")
            )
    if parties:
        for pt in sorted(parties, key=lambda item: item.id):
            hasher.update(
                f"PT:{pt.id},{pt.status},{pt.x},{pt.y},{pt.provisions_food},{pt.provisions_water},{pt.loot_copper},{len(pt.member_ids)};".encode("utf-8")
            )
    if quests:
        for q in sorted(quests, key=lambda item: item.id):
            hasher.update(
                f"Q:{q.id},{q.status},{q.escrow_copper},{q.assigned_party_id},{q.completed_tick};".encode("utf-8")
            )
    if dungeon is not None:
        fl_sig = ",".join(
            f"{fl.floor_number}:{fl.explored_rooms}:{int(fl.guardian_defeated)}:{fl.minor_creatures_remaining}"
            for fl in sorted(dungeon.floors, key=lambda x: x.floor_number)
        )
        hasher.update(
            f"DG:{dungeon.id},{int(dungeon.discovered)},{dungeon.deepest_floor_cleared},{dungeon.total_expeditions},{fl_sig};".encode("utf-8")
        )
    if diplomacy:
        for dr in sorted(diplomacy, key=lambda item: item.id):
            hasher.update(
                f"DP:{dr.id},{dr.state},{dr.trust:.3f},{dr.border_friction:.3f};".encode("utf-8")
            )
    if armies:
        for a in sorted(armies, key=lambda item: item.id):
            hasher.update(
                f"AR:{a.id},{a.side},{a.x},{a.y},{a.order},{a.status},{a.count},{a.hit_points:.1f},{a.food},{a.water},{a.siege:.3f};".encode("utf-8")
            )
    if rivalry is not None:
        hasher.update(f"RK:{rivalry.level},{rivalry.polity_id},{rivalry.since_tick},{rivalry.league_target_id},{rivalry.league_tick};".encode("utf-8"))
    if disasters:
        for ds in sorted(disasters, key=lambda item: item.id):
            hasher.update(
                f"DS:{ds.id},{ds.disaster_type},{ds.status},{ds.x},{ds.y},{ds.ends_tick};".encode("utf-8")
            )
    return hasher.hexdigest()


class CitizenSystem:
    """High-performance autonomous citizen coordinator using SpatialIndex, FastRNG, Bloodlines, Progression & Civic engines."""

    def __init__(
        self,
        seed: str,
        width: int,
        height: int,
        registry: SpeciesRegistry,
        progression: Optional[ProgressionSystem] = None,
        bloodlines: Optional[BloodlinesSystem] = None,
        settlements: Optional[SettlementSystem] = None,
        governance: Optional[GovernanceSystem] = None,
        guilds: Optional[GuildSystem] = None,
        crafting: Optional[CraftingSystem] = None,
        wealth: Optional[WealthSystem] = None,
        economy: Optional[EconomySystem] = None,
        trade: Optional[TradeSystem] = None,
        mana_system: Optional[ManaSystem] = None,
        magic: Optional[MagicSystem] = None,
        enchanting: Optional[EnchantmentSystem] = None,
        technology: Optional[TechnologySystem] = None,
        fauna: Optional[FaunaEcologySystem] = None,
        combat: Optional[CombatSystem] = None,
    ) -> None:
        self.seed = seed
        self.width = width
        self.height = height
        self.registry = registry
        self.progression = progression or ProgressionSystem()
        self.bloodlines = bloodlines or BloodlinesSystem(seed, registry, self.progression)
        self.settlements = settlements
        self.governance = governance
        self.guilds = guilds
        self.crafting = crafting
        self.wealth = wealth
        self.economy = economy
        self.trade = trade
        self.mana_system = mana_system
        self.magic = magic
        self.enchanting = enchanting
        self.technology = technology
        self.fauna = fauna
        self.combat = combat
        self.spatial = SpatialIndex(width, height)
        self._base_seed_int = derive_int_seed(seed, "citizen_v04_base")
        self._next_soul_seq = 1

    def sync_next_soul_seq(self, citizens: List[CitizenData]) -> None:
        max_seq = 0
        for c in citizens:
            if c.id.startswith("soul-"):
                try:
                    max_seq = max(max_seq, int(c.id[5:]))
                except ValueError:
                    pass
        self._next_soul_seq = max_seq + 1

    def _next_citizen_id(self) -> str:
        cid = f"soul-{self._next_soul_seq:04d}"
        self._next_soul_seq += 1
        return cid

    def _tile_at(self, tiles: List[TileData], x: int, y: int) -> TileData:
        return tiles[y * self.width + x]

    def _neighbors(self, x: int, y: int) -> List[Tuple[int, int]]:
        out: List[Tuple[int, int]] = []
        w, h = self.width, self.height
        for dx, dy in _CARDINAL_DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                out.append((nx, ny))
        return out

    def _find_adjacent_lake(self, tiles: List[TileData], x: int, y: int) -> Optional[TileData]:
        w, h = self.width, self.height
        for dx, dy in _CARDINAL_DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                nt = tiles[ny * w + nx]
                if nt.water_kind == "lake" and nt.freshwater_amount > 0:
                    return nt
        return None

    def _find_adjacent_fish(self, tiles: List[TileData], x: int, y: int) -> Optional[TileData]:
        w, h = self.width, self.height
        for dx, dy in _CARDINAL_DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                nt = tiles[ny * w + nx]
                if nt.biome == "water" and nt.resource_type == "fish" and nt.resource_amount > 0:
                    return nt
        return None

    def _has_freshwater_access(self, tiles: List[TileData], x: int, y: int) -> bool:
        t = self._tile_at(tiles, x, y)
        if t.freshwater_amount > 0 and t.water_kind != "saltwater":
            return True
        return self._find_adjacent_lake(tiles, x, y) is not None

    def _has_food_access(self, tiles: List[TileData], x: int, y: int) -> bool:
        t = self._tile_at(tiles, x, y)
        if t.resource_type in ("grain", "forage") and t.resource_amount > 0:
            return True
        return self._find_adjacent_fish(tiles, x, y) is not None

    def _has_nearby_kind(self, tiles: List[TileData], cx: int, cy: int, radius: int, kind: str) -> bool:
        x0 = max(0, cx - radius)
        x1 = min(self.width - 1, cx + radius)
        y0 = max(0, cy - radius)
        y1 = min(self.height - 1, cy + radius)
        w = self.width
        for y in range(y0, y1 + 1):
            row_off = y * w
            for x in range(x0, x1 + 1):
                t = tiles[row_off + x]
                if kind == "food":
                    if t.resource_type in FOOD_RESOURCE_TYPES and t.resource_amount > 0:
                        return True
                elif kind == "water":
                    if t.water_kind != "saltwater" and t.freshwater_amount > 0:
                        return True
        return False

    def _allocate_species(
        self,
        population_size: int,
        world_theme: WorldThemeType,
        allocation_mode: AllocationModeType,
        species_weights: Optional[Dict[str, int]],
        rng: SeededRNG,
    ) -> List[str]:
        has_aquatic_weight = bool(
            allocation_mode == "custom"
            and species_weights
            and any(k in ("mermaid", "siren") and v > 0 for k, v in species_weights.items())
        )
        available = self.registry.ids(theme=world_theme, include_aquatic=has_aquatic_weight)
        if not available:
            raise ValueError("No species available for selected world theme.")

        if allocation_mode == "custom" and species_weights:
            valid_weights = {
                sid: max(0, int(w)) for sid, w in species_weights.items() if sid in available
            }
            total_w = sum(valid_weights.values())
            if total_w > 0:
                assigned: List[str] = []
                remainders: List[Tuple[float, str]] = []
                for sid in available:
                    exact = (valid_weights.get(sid, 0) / total_w) * population_size
                    count = int(exact)
                    assigned.extend([sid] * count)
                    remainders.append((exact - count, sid))
                remainders.sort(key=lambda pair: (-pair[0], pair[1]))
                idx = 0
                while len(assigned) < population_size:
                    assigned.append(remainders[idx % len(remainders)][1])
                    idx += 1
                rng.shuffle(assigned)
                return assigned

        if allocation_mode == "randomized":
            return [rng.choice(available) for _ in range(population_size)]

        base = population_size // len(available)
        rem = population_size % len(available)
        order = list(available)
        rng.shuffle(order)
        result: List[str] = []
        for idx, sid in enumerate(order):
            count = base + (1 if idx < rem else 0)
            result.extend([sid] * count)
        rng.shuffle(result)
        return result

    def _viable_spawn_candidates(self, tiles: List[TileData]) -> Dict[str, List[TileData]]:
        viable: List[TileData] = []
        fallback_land: List[TileData] = []
        for t in tiles:
            if t.biome == "water":
                continue
            fallback_land.append(t)
            if self._has_nearby_kind(tiles, t.x, t.y, 3, "food") and self._has_nearby_kind(
                tiles, t.x, t.y, 4, "water"
            ):
                viable.append(t)

        pool = viable if viable else fallback_land
        by_species: Dict[str, List[TileData]] = {}
        for cfg in self.registry.list_all(include_aquatic=True):
            ideal = [
                t
                for t in pool
                if t.biome in cfg.preferred_biomes
                and (cfg.comfort_temp_min - 0.06) <= t.temperature <= (cfg.comfort_temp_max + 0.06)
            ]
            if len(ideal) >= 8:
                by_species[cfg.id] = ideal
            else:
                biome_only = [t for t in pool if t.biome in cfg.preferred_biomes]
                by_species[cfg.id] = biome_only if len(biome_only) >= 5 else pool
        return by_species

    def awaken_founders(
        self,
        world_id: str,
        tiles: List[TileData],
        current_tick: int,
        world_theme: WorldThemeType,
        population_size: int,
        allocation_mode: AllocationModeType = "balanced",
        species_weights: Optional[Dict[str, int]] = None,
    ) -> List[CitizenData]:
        """Deterministically generate First Generation founders with First Generation title."""
        alloc_rng = SeededRNG(
            self.seed,
            stream_name=f"awakening_v03_{current_tick}_{world_theme}_{population_size}_{allocation_mode}",
        )
        species_list = self._allocate_species(
            population_size=population_size,
            world_theme=world_theme,
            allocation_mode=allocation_mode,
            species_weights=species_weights,
            rng=alloc_rng,
        )
        spawn_pools = self._viable_spawn_candidates(tiles)
        used_names: Dict[str, int] = {}
        founders: List[CitizenData] = []
        self._next_soul_seq = 1

        for idx, species_id in enumerate(species_list, start=1):
            cfg = self.registry.get(species_id)
            rng = SeededRNG(self.seed, stream_name=f"founder_v03_{current_tick}_{idx}")
            citizen_id = self._next_citizen_id()

            raw_name = self.registry.generate_name(species_id, rng)
            seen = used_names.get(raw_name, 0)
            used_names[raw_name] = seen + 1
            final_name = raw_name if seen == 0 else f"{raw_name} {self._roman(seen + 1)}"

            sex = rng.choice(cfg.biological_sexes) if cfg.biological_sexes else "neutral"

            var = cfg.lifespan_variance_ratio
            natural_lifespan = max(
                20,
                int(round(cfg.average_lifespan_years * rng.uniform(1.0 - var, 1.0 + var))),
            )
            min_age_days = max(
                cfg.adolescence_end_years * DAYS_PER_YEAR,
                int(natural_lifespan * cfg.adult_min_age_ratio * DAYS_PER_YEAR),
            )
            max_age_days = max(
                min_age_days + DAYS_PER_YEAR,
                int(natural_lifespan * cfg.adult_max_age_ratio * DAYS_PER_YEAR),
            )
            age_days = rng.randint(min_age_days, max_age_days)
            life_stage = compute_life_stage(age_days, cfg)

            attr_dict = {
                key: _clamp_int(10 + cfg.attribute_modifiers.get(key, 0) + rng.randint(-3, 4), 4, 20)
                for key in ATTRIBUTE_KEYS
            }
            attributes = CitizenAttributes(**attr_dict)

            apt_dict = {
                key: round(clamp01(0.15 + 0.83 * ((rng.random() + rng.random()) * 0.5)), 4)
                for key in APTITUDE_KEYS
            }
            aptitudes = CitizenAptitudes(**apt_dict)

            affinities: Dict[str, float] = {}
            for elem in ELEMENTAL_AFFINITY_KEYS:
                base_val = 0.08 + 0.72 * (rng.random() ** 1.35)
                if elem in cfg.natural_affinities:
                    base_val += 0.16 * rng.random() + 0.06
                affinities[elem] = round(clamp01(base_val), 3)

            traits = CitizenTraits(
                curiosity=round(rng.uniform(0.12, 0.94), 3),
                sociability=round(rng.uniform(0.12, 0.94), 3),
                diligence=round(rng.uniform(0.12, 0.94), 3),
                caution=round(rng.uniform(0.12, 0.94), 3),
                ambition=round(rng.uniform(0.12, 0.94), 3),
            )

            pool = spawn_pools.get(species_id) or [t for t in tiles if t.biome != "water"]
            spawn_tile = rng.choice(pool)

            max_health = round(78.0 + attributes.VIT * 3.5 + aptitudes.physical * 12.0, 1)
            max_stamina = round(68.0 + attributes.VIT * 2.5 + attributes.AGI * 1.6 + aptitudes.physical * 10.0, 1)
            max_mana = ManaSystem.calculate_max_mana(
                cfg, attributes.INT, attributes.WIS, aptitudes.magical
            )

            founder_title = TitleRecord(
                title_id="first_generation",
                name="First Generation",
                reason="Awakened among the founding generation of souls.",
                earned_tick=current_tick,
            )

            citizen = CitizenData(
                id=citizen_id,
                world_id=world_id,
                name=final_name,
                species_id=species_id,
                biological_sex=sex,
                age_days=age_days,
                life_stage=life_stage,
                x=spawn_tile.x,
                y=spawn_tile.y,
                health=max_health,
                max_health=max_health,
                mana=max_mana,
                max_mana=max_mana,
                stamina=max_stamina,
                max_stamina=max_stamina,
                level=1,
                experience=0,
                experience_to_next=100,
                class_designation="Unawakened",
                occupation="Wanderer",
                life_status="alive",
                current_action="idle",
                decision_reason=f"Awakened as a First Generation {cfg.name} in {spawn_tile.biome} terrain.",
                nomadic_preference=round(
                    clamp01(0.55 * traits.curiosity + 0.30 * (1.0 - traits.caution) + 0.15 * traits.ambition),
                    3,
                ),
                attributes=attributes,
                aptitudes=aptitudes,
                traits=traits,
                needs=CitizenNeeds(
                    hunger=round(rng.uniform(0.76, 0.96), 3),
                    thirst=round(rng.uniform(0.76, 0.96), 3),
                    fatigue=round(rng.uniform(0.80, 0.98), 3),
                    safety=1.0,
                ),
                inventory={"food": 2, "water": 2, "timber": 0, "stone": 0, "clay": 0},
                memory=[],
                recent_positions=[[spawn_tile.x, spawn_tile.y]],
                stuck_ticks=0,
                progression=CitizenProgression(
                    titles=["First Generation"],
                    unique_skills=[],
                    equipment={"weapon": None, "armor": None, "accessory": None},
                    elemental_affinities=affinities,
                    natural_lifespan_years=natural_lifespan,
                    generation=1,
                    origin_tag="First Generation (Founder)",
                ),
                titles_earned=[founder_title],
                milestones=[
                    CitizenPersonalEvent(
                        tick=current_tick,
                        message=f"Awakened as a First Generation {cfg.name} at ({spawn_tile.x}, {spawn_tile.y}).",
                    )
                ],
                recent_events=[
                    CitizenPersonalEvent(
                        tick=current_tick,
                        message=f"Awakened at sector ({spawn_tile.x}, {spawn_tile.y}) [{spawn_tile.biome}].",
                    )
                ],
            )
            self._update_local_memory(citizen, cfg, tiles, current_tick)
            founders.append(citizen)

        return founders

    @staticmethod
    def _roman(num: int) -> str:
        vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
        out = []
        rem = num
        for v, sym in vals:
            while rem >= v:
                out.append(sym)
                rem -= v
        return "".join(out)

    def _carry_capacity(self, citizen: CitizenData) -> int:
        base = 6 + (citizen.attributes.STR // 3)
        if self.crafting is not None:
            bonuses = self.crafting.get_citizen_bonuses(citizen)
            base += int(bonuses.get("carry_capacity_bonus", 0.0))
        if citizen.life_stage == "infancy":
            return 1
        if citizen.life_stage == "childhood":
            return max(2, base // 2)
        return base

    def _comfort_score(self, tile: TileData, species: SpeciesConfig) -> float:
        t = tile.temperature
        if species.comfort_temp_min <= t <= species.comfort_temp_max:
            aridity_pen = 0.12 if tile.seasonal_condition == "arid_heat" else 0.0
            return clamp01(1.0 - aridity_pen)
        dist = (
            species.comfort_temp_min - t
            if t < species.comfort_temp_min
            else t - species.comfort_temp_max
        )
        return clamp01(1.0 - dist * 3.2)

    def _precompute_access_grids(self, tiles: List[TileData]) -> Tuple[List[bool], List[bool]]:
        total = self.width * self.height
        food_ok = [False] * total
        water_ok = [False] * total
        w = self.width
        h = self.height

        for idx, t in enumerate(tiles):
            if t.biome == "water":
                continue
            if (t.resource_type == "grain" or t.resource_type == "forage") and t.resource_amount > 0:
                food_ok[idx] = True
            if t.freshwater_amount > 0 and t.water_kind != "saltwater":
                water_ok[idx] = True

            if not food_ok[idx] or not water_ok[idx]:
                x = t.x
                y = t.y
                for dx, dy in _CARDINAL_DIRS:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h:
                        nt = tiles[ny * w + nx]
                        if not food_ok[idx] and nt.biome == "water" and nt.resource_type == "fish" and nt.resource_amount > 0:
                            food_ok[idx] = True
                        if not water_ok[idx] and nt.water_kind == "lake" and nt.freshwater_amount > 0:
                            water_ok[idx] = True
        return food_ok, water_ok

    def _update_local_memory(
        self,
        citizen: CitizenData,
        species: SpeciesConfig,
        tiles: List[TileData],
        tick: int,
        food_grid: Optional[List[bool]] = None,
        water_grid: Optional[List[bool]] = None,
    ) -> Tuple[Optional[Tuple[int, int]], Optional[Tuple[int, int]]]:
        cur_tile = tiles[citizen.y * self.width + citizen.x]
        radius = 4 + species.perception_bonus + (1 if cur_tile.elevation >= 0.72 else 0)
        radius = _clamp_int(radius, 4, 6)

        w = self.width
        cx, cy = citizen.x, citizen.y
        x0 = 0 if cx - radius < 0 else cx - radius
        x1 = w - 1 if cx + radius >= w else cx + radius
        y0 = 0 if cy - radius < 0 else cy - radius
        y1 = self.height - 1 if cy + radius >= self.height else cy + radius

        mem_map: Dict[Tuple[int, int, str], CitizenMemoryEntry] = {
            (m.x, m.y, m.kind): m for m in citizen.memory
        }

        best_food: Optional[Tuple[int, int]] = None
        best_food_dist = 999
        best_water: Optional[Tuple[int, int]] = None
        best_water_dist = 999

        for y in range(y0, y1 + 1):
            row_off = y * w
            dy = abs(y - cy)
            for x in range(x0, x1 + 1):
                dist = abs(x - cx) + dy
                if dist > radius:
                    continue
                idx = row_off + x
                if tiles[idx].biome == "water":
                    continue

                has_food = food_grid[idx] if food_grid is not None else self._has_food_access(tiles, x, y)
                has_water = water_grid[idx] if water_grid is not None else self._has_freshwater_access(tiles, x, y)

                if has_food:
                    mem_map[(x, y, "food")] = CitizenMemoryEntry(x=x, y=y, kind="food", last_seen_tick=tick)
                    if dist < best_food_dist:
                        best_food_dist = dist
                        best_food = (x, y)
                else:
                    mem_map.pop((x, y, "food"), None)

                if has_water:
                    mem_map[(x, y, "water")] = CitizenMemoryEntry(x=x, y=y, kind="water", last_seen_tick=tick)
                    if dist < best_water_dist:
                        best_water_dist = dist
                        best_water = (x, y)
                else:
                    mem_map.pop((x, y, "water"), None)

        nav_bonus = 0
        for s in citizen.skills:
            if s.skill_id == "navigation":
                nav_bonus = min(4, RANK_INDEX.get(s.rank, 0))
                break
        max_mem = min(22, 8 + citizen.attributes.INT // 2 + nav_bonus)
        sorted_mem = sorted(mem_map.values(), key=lambda m: (-m.last_seen_tick, m.x, m.y))
        citizen.memory = sorted_mem[:max_mem]
        return best_food, best_water

    def _nearest_remembered(self, citizen: CitizenData, kind: str) -> Optional[Tuple[int, int]]:
        best: Optional[Tuple[int, int]] = None
        best_dist = 9999
        cx, cy = citizen.x, citizen.y
        for entry in citizen.memory:
            if entry.kind != kind:
                continue
            d = abs(entry.x - cx) + abs(entry.y - cy)
            if d < best_dist:
                best_dist = d
                best = (entry.x, entry.y)
        return best

    def _forget_coord(self, citizen: CitizenData, x: int, y: int, kind: str) -> None:
        citizen.memory = [m for m in citizen.memory if not (m.x == x and m.y == y and m.kind == kind)]

    def _apply_job(
        self,
        job: str,
        scores: Dict[CitizenActionType, float],
        citizen: CitizenData,
        home_sett,
        tiles: List[TileData],
        mat_space: int,
        here_food: bool,
        target_food: Optional[Tuple[int, int]],
        carry_cap: int,
        active_site,
    ) -> None:
        """Raise the utility of the player's assigned work above leisure. Bags are emptied at home when full."""
        order = 1.5
        inv = citizen.inventory
        if job == "build":
            if active_site is not None:
                scores["build"] = order
        elif job == "food":
            res = home_sett.reserves
            if res.food + res.preserved_food >= res.food_capacity:
                return
            if "farm_work" in scores:
                scores["farm_work"] = order
            elif inv.get("food", 0) >= max(5, carry_cap - 1):
                scores["deposit_reserves"] = order
            elif here_food:
                scores["gather_food"] = order
            elif target_food is not None:
                scores["move"] = order
        elif mat_space > 0:
            if inv.get(job, 0) >= 5:
                scores["deposit_reserves"] = order
            elif (
                self._find_local_material(tiles, citizen.x, citizen.y, job) is not None
                or self.settlements.get_known_deposit(home_sett, tiles, job) is not None
            ):
                scores["gather_" + job] = order  # type: ignore[index]
            elif inv.get(job, 0) > 0:
                scores["deposit_reserves"] = order

    def _find_local_material(
        self, tiles: List[TileData], x: int, y: int, mat_name: str
    ) -> Optional[TileData]:
        """Find a real deposit of mat_name on current tile or orthogonally adjacent ridge/foothill."""
        w = self.width
        h = self.height
        here = tiles[y * w + x]
        if here.resource_type == mat_name and here.resource_amount > 0:
            return here
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                t = tiles[ny * w + nx]
                if t.resource_type == mat_name and t.resource_amount > 0:
                    return t
        return None

    def _step_toward(
        self,
        citizen: CitizenData,
        species: SpeciesConfig,
        tiles: List[TileData],
        target: Tuple[int, int],
        rng: FastRNG,
    ) -> bool:
        tx, ty = target
        recent = {(pos[0], pos[1]) for pos in citizen.recent_positions[-3:]}
        best_score = 1e9
        best_nx, best_ny = -1, -1
        w, h = self.width, self.height
        cx, cy = citizen.x, citizen.y

        for dx, dy in _CARDINAL_DIRS:
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            nt = tiles[ny * w + nx]
            if nt.biome == "water" and not species.aquatic_capable:
                continue
            dist = abs(tx - nx) + abs(ty - ny)
            loop_pen = 2.5 if (nx, ny) in recent else 0.0
            terrain_pen = 0.6 if nt.biome == "mountain" else (0.2 if nt.biome == "forest" else 0.0)
            score = dist + loop_pen + terrain_pen + rng.random() * 0.15
            if score < best_score:
                best_score = score
                best_nx, best_ny = nx, ny

        if best_nx < 0:
            citizen.stuck_ticks += 1
            return False
        return self._apply_move(citizen, species, tiles, best_nx, best_ny)

    def _step_explore(
        self,
        citizen: CitizenData,
        species: SpeciesConfig,
        tiles: List[TileData],
        rng: FastRNG,
        prefer_safer: bool = False,
    ) -> bool:
        recent = {(pos[0], pos[1]) for pos in citizen.recent_positions[-4:]}
        best_score = -1e9
        best_nx, best_ny = -1, -1
        w, h = self.width, self.height
        cx, cy = citizen.x, citizen.y

        for dx, dy in _CARDINAL_DIRS:
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            nt = tiles[ny * w + nx]
            if nt.biome == "water" and not species.aquatic_capable:
                continue
            comfort = self._comfort_score(nt, species)
            fresh_bonus = 0.6 if (nx, ny) not in recent else -1.8
            if prefer_safer:
                score = comfort * 3.0 + fresh_bonus * 0.4 + rng.random() * 0.2
            else:
                score = comfort * 0.8 + nt.moisture * 0.5 + fresh_bonus + rng.random() * 0.9
            if score > best_score:
                best_score = score
                best_nx, best_ny = nx, ny

        if best_nx < 0:
            citizen.stuck_ticks += 1
            return False
        return self._apply_move(citizen, species, tiles, best_nx, best_ny)

    def _apply_move(
        self,
        citizen: CitizenData,
        species: SpeciesConfig,
        tiles: List[TileData],
        nx: int,
        ny: int,
    ) -> bool:
        dest = tiles[ny * self.width + nx]
        if dest.biome == "water" and not species.aquatic_capable:
            citizen.stuck_ticks += 1
            return False

        terrain_cost = 1.55 if dest.biome == "mountain" else (1.18 if dest.biome == "forest" else 1.0)
        agi_factor = max(0.65, 1.15 - citizen.attributes.AGI * 0.025)
        elder_pen = 1.15 if citizen.life_stage == "elderhood" else 1.0
        stamina_cost = 5.5 * terrain_cost * agi_factor * elder_pen / max(0.7, species.movement_efficiency)

        is_novel_move = [nx, ny] not in citizen.recent_positions
        citizen.x = nx
        citizen.y = ny
        if is_novel_move:
            citizen.visited_sectors_count += 1
        citizen.stamina = round(max(0.0, citizen.stamina - stamina_cost), 2)
        citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - 0.055 * terrain_cost), 4)
        citizen.recent_positions.append([nx, ny])
        if len(citizen.recent_positions) > 5:
            del citizen.recent_positions[:-5]
        citizen.stuck_ticks = 0
        self.spatial.move(citizen.id, nx, ny)
        return True

    def step_citizens(
        self,
        living_citizens: List[CitizenData],
        citizen_by_id: Dict[str, CitizenData],
        tiles: List[TileData],
        tick: int,
        world_id: str,
        year: int,
        dirty_tiles: Optional[Set[int]] = None,
        dirty_citizens: Optional[Set[str]] = None,
        chronicle_stats: Optional[Dict[str, int]] = None,
        world_theme: WorldThemeType = "high_fantasy_isekai",
        historical_discoveries: Optional[List] = None,
        active_research_settlement_ids: Optional[Set[str]] = None,
        wildlife_by_id: Optional[Dict[str, Any]] = None,
        deleted_wildlife: Optional[Set[str]] = None,
        dirty_wildlife: Optional[Set[str]] = None,
        combat_records_out: Optional[List] = None,
    ) -> Tuple[
        List[Tuple[str, str]],
        List[Tuple[NotificationCategoryType, str, str, str]],
        List[CitizenData],
        List[CitizenData],
    ]:
        """
        Advance ONLY active living citizens deterministically in ascending ID order.
        Returns (global_events, notifications, newly_born_citizens, newly_deceased_citizens).
        """
        global_events: List[Tuple[str, str]] = []
        notifications: List[Tuple[NotificationCategoryType, str, str, str]] = []
        newborns: List[CitizenData] = []
        newly_deceased: List[CitizenData] = []
        d_cit = dirty_citizens if dirty_citizens is not None else set()

        if not living_citizens:
            return global_events, notifications, newborns, newly_deceased

        food_grid, water_grid = self._precompute_access_grids(tiles)
        ordered_living = sorted(living_citizens, key=lambda item: item.id)
        self.spatial.rebuild((c.id, c.x, c.y) for c in ordered_living)

        # Precompute dependent children per parent (O(N))
        dependents_by_parent: Dict[str, List[CitizenData]] = {}
        for c in living_citizens:
            if c.life_stage in ("infancy", "childhood"):
                if c.mother_id:
                    dependents_by_parent.setdefault(c.mother_id, []).append(c)
                if c.father_id:
                    dependents_by_parent.setdefault(c.father_id, []).append(c)

        # Work the player has assigned (empty unless a city is player-directed)
        jobs = assign_jobs(self.settlements) if self.settlements is not None else {}

        living_before = len(living_citizens)
        emergency_count = 0
        w = self.width
        base_seed_int = self._base_seed_int

        for citizen in ordered_living:
            if citizen.life_status != "alive":
                continue

            cfg = self.registry.get(citizen.species_id)
            cid_int = _citizen_int_id(citizen.id)
            rng = FastRNG.mix(base_seed_int, tick, cid_int)
            tile_idx = citizen.y * w + citizen.x
            tile = tiles[tile_idx]
            prev_x, prev_y = citizen.x, citizen.y

            # 1. Age progression & Life Stage transitions
            citizen.age_days += 1
            old_stage = citizen.life_stage
            new_stage = compute_life_stage(citizen.age_days, cfg)
            if new_stage != old_stage:
                citizen.life_stage = new_stage
                if new_stage == "adolescence" and citizen.occupation == "Infant":
                    citizen.occupation = "Youth"
                elif new_stage == "adulthood" and citizen.occupation in ("Infant", "Youth"):
                    citizen.occupation = "Wanderer"
                citizen.milestones.insert(
                    0,
                    CitizenPersonalEvent(
                        tick=tick,
                        message=f"Entered {new_stage} at age {citizen.age_days // DAYS_PER_YEAR}y.",
                    ),
                )
            if citizen.reproduction_cooldown > 0:
                citizen.reproduction_cooldown -= 1

            # 2. Pregnancy gestation & birth
            if citizen.pregnancy_ticks_remaining > 0:
                citizen.pregnancy_ticks_remaining -= 1
                if citizen.pregnancy_ticks_remaining == 0:
                    father = (
                        citizen_by_id.get(citizen.pregnancy_partner_id)
                        if citizen.pregnancy_partner_id
                        else None
                    )
                    birth_rng = FastRNG.mix(base_seed_int ^ 0xA5A5A5A5, tick, cid_int)
                    child = self.bloodlines.create_offspring(
                        world_id=world_id,
                        mother=citizen,
                        father=father,
                        child_id=self._next_citizen_id(),
                        tick=tick,
                        year=year,
                        rng=birth_rng,
                        citizen_by_id=citizen_by_id,
                        notifications=notifications,
                        global_events=global_events,
                        dirty_citizens=d_cit,
                    )
                    newborns.append(child)
                    citizen_by_id[child.id] = child
                    self.spatial.add(child.id, child.x, child.y)
                    d_cit.add(child.id)

            # 3. Daily metabolism, climate safety & mana recovery
            prune_expired_buffs(citizen, tick)
            surv_skill_rank = 0
            for s in citizen.skills:
                if s.skill_id == "survival":
                    surv_skill_rank = RANK_INDEX.get(s.rank, 0)
                    break
            surv_mitigation = max(0.70, 1.0 - citizen.aptitudes.survival * 0.14 - surv_skill_rank * 0.02)
            stage_metab = 0.55 if citizen.life_stage == "infancy" else (0.75 if citizen.life_stage == "childhood" else 1.0)

            hunger_decay = 0.095 * cfg.food_metabolism * surv_mitigation * stage_metab
            heat_mult = (
                1.38
                if tile.seasonal_condition == "arid_heat"
                else (1.16 if tile.seasonal_condition == "arid" else 1.0)
            )
            thirst_ward = get_active_buff_magnitude(citizen, "thirst_conservation", tick)
            thirst_decay = 0.130 * cfg.water_metabolism * heat_mult * surv_mitigation * stage_metab * max(0.55, 1.0 - thirst_ward)
            harmony_ward = get_active_buff_magnitude(citizen, "harmony_aura", tick)
            ow_fatigue_res = 0.08 if (citizen.origin_kind != "native" and citizen.otherworld_trait_id == "steadfast_will") else 0.0
            fatigue_decay = 0.032 * max(0.70, 1.0 - harmony_ward - ow_fatigue_res)

            citizen.needs.hunger = round(clamp01(citizen.needs.hunger - hunger_decay), 4)
            citizen.needs.thirst = round(clamp01(citizen.needs.thirst - thirst_decay), 4)
            citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - fatigue_decay), 4)
            citizen.needs.safety = round(self._comfort_score(tile, cfg), 4)

            eq_b = self.crafting.get_citizen_bonuses(citizen) if self.crafting is not None else {}
            # Sync max_mana when Aether Reservoir accessory enchantment is equipped/unequipped
            item_mp_bonus = float(eq_b.get("max_mana_bonus", 0.0))
            expected_max_mp = ManaSystem.calculate_max_mana(
                cfg, citizen.attributes.INT, citizen.attributes.WIS, citizen.aptitudes.magical, item_mana_bonus=item_mp_bonus
            )
            if abs(citizen.max_mana - expected_max_mp) > 0.2:
                citizen.max_mana = expected_max_mp
                citizen.mana = min(citizen.mana, citizen.max_mana)

            ow_mana_bonus = 0.10 if (citizen.origin_kind != "native" and citizen.otherworld_trait_id == "aether_resonance") else 0.0
            rec_bonus = float(eq_b.get("mana_recovery_bonus", 0.0)) + get_unique_skill_bonus(citizen, "mana_recovery_mult") + ow_mana_bonus
            if self.mana_system is not None:
                self.mana_system.recover_citizen_mana(
                    citizen,
                    cfg,
                    tile,
                    tile_idx=tile_idx,
                    ledger=self.settlements.ledger if self.settlements else None,
                    recovery_bonus_mult=rec_bonus,
                )
            else:
                ManaSystem.decay_mana_fatigue(citizen)

            # 3b. Active physical trade caravan transit (never teleports; never bypasses survival AI on emergency!)
            if self.trade is not None and citizen.id in self.trade.active_caravan_by_merchant:
                handled = self.trade.step_caravan_for_merchant(
                    world_id,
                    citizen,
                    tiles,
                    tick,
                    rng,
                    d_cit,
                    notifications,
                    global_events,
                    chronicle_stats,
                    dirty_tiles=dirty_tiles,
                )
                if handled:
                    self.spatial.move(citizen.id, citizen.x, citizen.y)
                    in_emergency = self._apply_health_and_mortality(
                        citizen, cfg, tiles, tick, rng, global_events, newly_deceased
                    )
                    if citizen.life_status == "deceased":
                        self.bloodlines.handle_partner_death(citizen, citizen_by_id, tick, d_cit)
                        self.trade.handle_merchant_death(citizen, tick, d_cit)
                        if self.wealth is not None:
                            self.wealth.settle_inheritance(
                                world_id, citizen, citizen_by_id, tick, notifications, global_events, d_cit
                            )
                    if in_emergency:
                        emergency_count += 1
                    continue

            # 3c. Active physical adventuring party transit (movement & logistics managed by AdventurerSystem; survival/mortality still evaluated!)
            if citizen.party_id is not None:
                self.spatial.move(citizen.id, citizen.x, citizen.y)
                in_emergency = self._apply_health_and_mortality(
                    citizen, cfg, tiles, tick, rng, global_events, newly_deceased
                )
                if citizen.life_status == "deceased":
                    self.bloodlines.handle_partner_death(citizen, citizen_by_id, tick, d_cit)
                    if self.wealth is not None:
                        self.wealth.settle_inheritance(
                            world_id, citizen, citizen_by_id, tick, notifications, global_events, d_cit
                        )
                if in_emergency:
                    emergency_count += 1
                continue

            # 4. Dependent Infancy handling (stays with caregiver; receives food/water from parent)
            if citizen.life_stage == "infancy":
                caregiver = (
                    citizen_by_id.get(citizen.mother_id)
                    if citizen.mother_id and citizen.mother_id in citizen_by_id and citizen_by_id[citizen.mother_id].life_status == "alive"
                    else (
                        citizen_by_id.get(citizen.father_id)
                        if citizen.father_id and citizen.father_id in citizen_by_id and citizen_by_id[citizen.father_id].life_status == "alive"
                        else None
                    )
                )
                if caregiver is not None:
                    if (citizen.x, citizen.y) != (caregiver.x, caregiver.y):
                        citizen.x, citizen.y = caregiver.x, caregiver.y
                        self.spatial.move(citizen.id, citizen.x, citizen.y)
                    if citizen.needs.hunger < 0.72 and caregiver.inventory.get("food", 0) > 0:
                        caregiver.inventory["food"] -= 1
                        citizen.needs.hunger = round(clamp01(citizen.needs.hunger + 0.55), 4)
                        d_cit.add(caregiver.id)
                    if citizen.needs.thirst < 0.72 and caregiver.inventory.get("water", 0) > 0:
                        caregiver.inventory["water"] -= 1
                        citizen.needs.thirst = round(clamp01(citizen.needs.thirst + 0.60), 4)
                        d_cit.add(caregiver.id)
                    citizen.current_action = "rest"
                    citizen.decision_reason = f"Infant cared for by {caregiver.name}."
                else:
                    citizen.current_action = "rest"
                    citizen.decision_reason = "Orphaned infant struggling without a caregiver."
                d_cit.add(citizen.id)
                self._apply_health_and_mortality(
                    citizen, cfg, tiles, tick, rng, global_events, newly_deceased
                )
                continue

            # 5. Smart local perception cadence (scan on movement, low memory, or every 3 ticks)
            moved_recently = len(citizen.recent_positions) >= 2 and (
                citizen.recent_positions[-1] != citizen.recent_positions[-2]
            )
            if moved_recently or not citizen.memory or ((tick + cid_int) % 3 == 0):
                vis_food, vis_water = self._update_local_memory(
                    citizen, cfg, tiles, tick, food_grid=food_grid, water_grid=water_grid
                )
            else:
                vis_food = self._nearest_remembered(citizen, "food")
                vis_water = self._nearest_remembered(citizen, "water")

            # 6. Utility-Based Autonomous Decision (v0.5: survival, social, settlements, construction, farming, guilds, governance)
            carry_cap = self._carry_capacity(citizen)
            home_sett = (
                self.settlements.settlements.get(citizen.home_settlement_id)
                if (self.settlements is not None and citizen.home_settlement_id)
                else None
            )
            if home_sett is not None and home_sett.status == "abandoned":
                home_sett = None
            dist_home = (
                abs(citizen.x - home_sett.x) + abs(citizen.y - home_sett.y)
                if home_sett is not None
                else 999
            )

            # Communal reserve withdrawal fallback when near home and hungry/thirsty with empty bag
            if home_sett is not None and dist_home <= 4:
                if citizen.inventory.get("food", 0) == 0 and citizen.needs.hunger < 0.58:
                    if withdraw_resource(
                        citizen, home_sett, "food", 1, True, self.settlements.ledger if self.settlements else None
                    ) > 0:
                        self.settlements.dirty_settlements.add(home_sett.id)  # type: ignore[union-attr]
                if citizen.inventory.get("water", 0) == 0 and citizen.needs.thirst < 0.58:
                    if withdraw_resource(
                        citizen, home_sett, "water", 1, True, self.settlements.ledger if self.settlements else None
                    ) > 0:
                        self.settlements.dirty_settlements.add(home_sett.id)  # type: ignore[union-attr]

            inv_food = citizen.inventory.get("food", 0)
            inv_pfood = citizen.inventory.get("preserved_food", 0)
            inv_water = citizen.inventory.get("water", 0)
            inv_timber = citizen.inventory.get("timber", 0)
            inv_stone = citizen.inventory.get("stone", 0)
            inv_clay = citizen.inventory.get("clay", 0)
            inv_ore = citizen.inventory.get("ore", 0)
            inv_minerals = citizen.inventory.get("minerals", 0)
            inv_salve = citizen.inventory.get("herbal_salve", 0)
            here_food = food_grid[tile_idx]
            here_water = water_grid[tile_idx]
            target_food = vis_food or self._nearest_remembered(citizen, "food")
            target_water = vis_water or self._nearest_remembered(citizen, "water")

            u_hunger = (1.0 - citizen.needs.hunger) ** 2
            u_thirst = (1.0 - citizen.needs.thirst) ** 2
            u_fatigue = (1.0 - citizen.needs.fatigue) ** 2
            u_unsafe = (1.0 - citizen.needs.safety) ** 2
            stamina_ratio = citizen.stamina / max(1.0, citizen.max_stamina)

            my_dependents = dependents_by_parent.get(citizen.id, [])
            hungry_dep = next(
                (d for d in my_dependents if d.needs.hunger < 0.60 or d.needs.thirst < 0.60),
                None,
            )

            # Nearby souls via O(1) spatial grid (3x3 neighborhood)
            nearby_ids = self.spatial.nearby(citizen.x, citizen.y, radius=1, exclude_id=citizen.id)

            scores: Dict[CitizenActionType, float] = {}

            if inv_water > 0 and citizen.needs.thirst < 0.78:
                scores["drink"] = u_thirst * 3.8 + (0.9 if citizen.needs.thirst < 0.35 else 0.0)
            elif here_water and citizen.needs.thirst < 0.80:
                scores["drink"] = u_thirst * 3.7 + (0.85 if citizen.needs.thirst < 0.35 else 0.0)
            elif here_water and inv_water < max(2, carry_cap // 3) and citizen.needs.thirst < 0.90:
                scores["drink"] = 0.48 + citizen.traits.caution * 0.25

            if (inv_food > 0 or inv_pfood > 0) and citizen.needs.hunger < 0.78:
                scores["eat"] = u_hunger * 3.4 + (0.8 if citizen.needs.hunger < 0.35 else 0.0)

            if (
                inv_salve > 0
                and citizen.health < citizen.max_health * 0.72
                and (tick - citizen.last_salve_tick) >= HERBAL_SALVE_COOLDOWN_TICKS
            ):
                scores["use_salve"] = 2.6 + (0.8 if citizen.health < citizen.max_health * 0.45 else 0.0)

            if hungry_dep is not None and (inv_food > 0 or inv_water > 0):
                scores["care_for_child"] = 2.4 + (0.8 if hungry_dep.needs.hunger < 0.35 or hungry_dep.needs.thirst < 0.35 else 0.0)

            if not here_water and inv_water == 0 and citizen.needs.thirst < 0.75:
                scores["find_water"] = u_thirst * 3.5 + (0.75 if citizen.needs.thirst < 0.38 else 0.0)

            if here_food and (inv_food < carry_cap) and (
                citizen.needs.hunger < 0.80 or inv_food < max(2, carry_cap // 2) or len(my_dependents) > 0
            ):
                proactive = (0.35 + 0.35 * citizen.traits.diligence + 0.22 * citizen.traits.caution) * (
                    1.0 - inv_food / float(carry_cap)
                )
                scores["gather_food"] = u_hunger * 2.9 + proactive

            if not here_food and target_food is not None and (
                inv_food <= 1 or (citizen.needs.hunger < 0.72 and inv_food < 3)
            ):
                scores["move"] = u_hunger * 2.75 + (0.45 if inv_food == 0 else 0.15)

            if citizen.needs.safety < 0.62:
                scores["seek_safer_terrain"] = (
                    u_unsafe * 2.4 + citizen.traits.caution * 0.35 + citizen.aptitudes.survival * 0.2
                )

            if citizen.needs.fatigue < 0.62 or stamina_ratio < 0.38 or citizen.health < citizen.max_health * 0.65:
                scores["rest"] = u_fatigue * 2.3 + (1.0 - stamina_ratio) * 1.15

            if citizen.injury_severity >= 0.14 or citizen.injury_ticks > 0:
                scores["recover_injury"] = 2.0 + citizen.injury_severity * 1.8

            nearby_prey = None
            if (
                self.fauna is not None
                and self.combat is not None
                and wildlife_by_id
                and citizen.life_stage in ("adolescence", "adulthood")
                and citizen.party_id is None
                and citizen.injury_severity < 0.15
                and citizen.needs.hunger > 0.38
                and citizen.needs.thirst > 0.38
                and stamina_ratio > 0.48
                and (tick + cid_int) % 4 == 0
            ):
                for wid_h in sorted(wildlife_by_id.keys()):
                    wl_h = wildlife_by_id[wid_h]
                    if wl_h.status == "alive" and wl_h.group_size >= 2 and wl_h.diet in ("herbivore", "omnivore"):
                        if abs(wl_h.x - citizen.x) + abs(wl_h.y - citizen.y) <= 2:
                            nearby_prey = wl_h
                            break
                if nearby_prey is not None:
                    scores["hunt"] = 0.85 + citizen.aptitudes.survival * 0.45 + (0.45 if inv_food <= 1 else 0.0)

            # v0.5 Settlement, Construction, Farming, Material Gathering, Guild & Governance Actions
            active_site = None
            worn_building = None
            active_farm = None
            if (
                self.settlements is not None
                and home_sett is not None
                and citizen.life_stage in ("adolescence", "adulthood", "elderhood")
                and citizen.needs.hunger > 0.42
                and citizen.needs.thirst > 0.42
            ):
                active_site = self.settlements.next_construction_site(home_sett)
                worn_building = self.settlements.select_best_maintenance_target(home_sett, condition_threshold=0.72)
                sett_farms = self.settlements.farms_by_settlement.get(home_sett.id, ())
                active_farm = next((f for f in sett_farms if f.crop_state == "ready"), None)
                if active_farm is None:
                    active_farm = next(
                        (
                            f
                            for f in sett_farms
                            if f.crop_state in ("fallow", "withered")
                            and home_sett.reserves.food >= 4
                        ),
                        None,
                    )
                if active_farm is None and (tick + cid_int) % 4 == 0:
                    active_farm = next(
                        (
                            f
                            for f in sett_farms
                            if f.crop_state in ("planted", "growing") and f.tended_ticks < 6
                        ),
                        None,
                    )

                # Deposit surplus materials or food/water into settlement communal reserves
                has_surplus = (
                    inv_timber > 0
                    or inv_stone > 0
                    or inv_clay > 0
                    or inv_ore > 0
                    or inv_minerals > 0
                    or inv_food > 4
                    or inv_water > 4
                )
                if has_surplus and (
                    home_sett.reserves.food < home_sett.reserves.food_capacity
                    or settlement_material_used(home_sett) < home_sett.reserves.material_capacity
                ):
                    scores["deposit_reserves"] = 0.62 + citizen.traits.diligence * 0.24 + (0.18 if dist_home <= 2 else 0.0)

                if active_site is not None and stamina_ratio > 0.25:
                    scores["build"] = 0.64 + citizen.aptitudes.crafting * 0.30 + citizen.traits.diligence * 0.22

                if worn_building is not None and stamina_ratio > 0.25:
                    wear_urgency = (1.0 - worn_building.condition) * 0.55
                    scores["maintain"] = (
                        0.62
                        + wear_urgency
                        + (0.28 if worn_building.status == "damaged" else 0.0)
                        + citizen.aptitudes.crafting * 0.22
                    )

                if active_farm is not None and stamina_ratio > 0.22:
                    if active_farm.crop_state == "ready":
                        farm_base = 0.74
                    elif active_farm.crop_state in ("fallow", "withered"):
                        farm_base = 0.54
                    else:
                        farm_base = 0.44
                    scores["farm_work"] = farm_base + citizen.aptitudes.survival * 0.22 + citizen.traits.diligence * 0.16

                # Harvest construction & industry materials from current tile, adjacent vein, or known regional quarry/mine
                mat_space = home_sett.reserves.material_capacity - settlement_material_used(home_sett)
                if mat_space >= 4 and stamina_ratio > 0.28:
                    if inv_ore < 5 and home_sett.reserves.ore < 36 and self._find_local_material(tiles, citizen.x, citizen.y, "ore") is not None:
                        scores["gather_ore"] = 0.68 + citizen.aptitudes.physical * 0.24 + citizen.traits.diligence * 0.18
                    elif inv_minerals < 5 and home_sett.reserves.minerals < 28 and self._find_local_material(tiles, citizen.x, citizen.y, "minerals") is not None:
                        scores["gather_minerals"] = 0.62 + citizen.aptitudes.crafting * 0.20 + citizen.traits.diligence * 0.16
                    elif inv_stone < 5 and home_sett.reserves.stone < 45 and self._find_local_material(tiles, citizen.x, citizen.y, "stone") is not None:
                        scores["gather_stone"] = 0.60 + citizen.aptitudes.physical * 0.22 + citizen.traits.diligence * 0.16
                    elif inv_clay < 5 and home_sett.reserves.clay < 32 and self._find_local_material(tiles, citizen.x, citizen.y, "clay") is not None:
                        scores["gather_clay"] = 0.58 + citizen.aptitudes.crafting * 0.20 + citizen.traits.diligence * 0.16
                    elif tile.resource_type == "timber" and tile.resource_amount > 0 and inv_timber < 5 and home_sett.reserves.timber < 55:
                        scores["gather_timber"] = 0.56 + citizen.aptitudes.physical * 0.22 + citizen.traits.diligence * 0.18
                    elif (
                        stamina_ratio > 0.48
                        and citizen.needs.hunger > 0.56
                        and citizen.needs.thirst > 0.56
                        and (inv_stone + inv_ore + inv_clay + inv_minerals) == 0
                        and (cid_int % 3 == 0)
                    ):
                        # Dedicated regional prospecting/mining shift toward real veins within 14 tiles of settlement
                        if home_sett.reserves.stone < 26 and self.settlements.get_known_deposit(home_sett, tiles, "stone") is not None:
                            scores["gather_stone"] = 0.58 + citizen.aptitudes.physical * 0.22
                        elif home_sett.reserves.ore < 12 and self.settlements.get_known_deposit(home_sett, tiles, "ore") is not None:
                            scores["gather_ore"] = 0.60 + citizen.aptitudes.physical * 0.22
                        elif home_sett.reserves.clay < 14 and self.settlements.get_known_deposit(home_sett, tiles, "clay") is not None:
                            scores["gather_clay"] = 0.55 + citizen.aptitudes.crafting * 0.20
                        elif home_sett.reserves.minerals < 8 and self.settlements.get_known_deposit(home_sett, tiles, "minerals") is not None:
                            scores["gather_minerals"] = 0.55 + citizen.aptitudes.crafting * 0.20

                # v0.6 Crafting, Item Repair & Autonomous Market Trade (balanced periodic shifts)
                if (
                    self.crafting is not None
                    and dist_home <= 4
                    and stamina_ratio > 0.28
                    and (tick + cid_int) % 3 == 0
                ):
                    has_ws = (
                        self.settlements.has_completed_building(home_sett.id, "basic_workshop")
                        or self.settlements.has_completed_building(home_sett.id, "smithy")
                        or self.settlements.has_completed_building(home_sett.id, "smeltery")
                    )
                    if has_ws:
                        worn_it = next(
                            (
                                it
                                for it in self.crafting.get_owned_items("citizen", citizen.id)
                                if it.durability < int(it.max_durability * 0.40)
                            ),
                            None,
                        )
                        if worn_it is not None:
                            scores["repair_item"] = 0.72 + citizen.aptitudes.crafting * 0.22
                        else:
                            scores["craft"] = 0.58 + citizen.aptitudes.crafting * 0.30 + citizen.traits.diligence * 0.18

                if (
                    self.economy is not None
                    and dist_home <= 4
                    and (tick + cid_int) % 4 == 0
                    and (
                        self.settlements.has_completed_building(home_sett.id, "marketplace")
                        or home_sett.buildings_complete >= 2
                    )
                ):
                    has_tradable = (
                        citizen.copper_balance >= 20
                        or inv_ore > 0
                        or inv_minerals > 0
                        or inv_timber >= 2
                        or inv_stone >= 2
                        or inv_clay >= 2
                        or citizen.inventory.get("planks", 0) > 0
                        or citizen.inventory.get("metal_ingot", 0) > 0
                    )
                    if has_tradable:
                        scores["trade"] = 0.52 + citizen.aptitudes.social * 0.22 + citizen.traits.ambition * 0.20

                # v0.7 Arcana & Research Actions (balanced periodic shifts; strict theme isolation)
                if (
                    world_theme == "high_fantasy_isekai"
                    and citizen.magical_awakened
                    and self.magic is not None
                    and citizen.needs.hunger > 0.45
                    and citizen.needs.thirst > 0.45
                ):
                    if citizen.known_spells and citizen.mana_fatigue < MANA_FATIGUE_HARD_LIMIT and (tick + cid_int) % 4 == 0:
                        scores["cast_spell"] = 0.66 + citizen.aptitudes.magical * 0.25
                    if (
                        (citizen.mana < citizen.max_mana * 0.45 or citizen.mana_fatigue >= 0.50)
                        and (tick + cid_int) % 4 == 1
                        and (tile.mana_reserve or 0.0) >= 6.0
                    ):
                        scores["meditate_mana"] = 0.62 + citizen.aptitudes.magical * 0.22
                    if (tick + cid_int) % 6 == 2 and stamina_ratio > 0.30:
                        scores["study_magic"] = 0.56 + citizen.aptitudes.learning * 0.24 + citizen.traits.curiosity * 0.16
                    if (
                        self.enchanting is not None
                        and "runic_enchanting" in home_sett.discovered_tech_ids
                        and dist_home <= 4
                        and (tick + cid_int) % 8 == 3
                        and citizen.mana >= 24.0
                        and citizen.mana_fatigue < 0.70
                    ):
                        scores["enchant_item"] = 0.64 + citizen.aptitudes.crafting * 0.22

                if (
                    active_research_settlement_ids is not None
                    and home_sett.id in active_research_settlement_ids
                    and dist_home <= 4
                    and (tick + cid_int) % 7 == 4
                    and stamina_ratio > 0.30
                ):
                    scores["research_tech"] = 0.54 + citizen.aptitudes.learning * 0.26 + citizen.traits.curiosity * 0.14

                # Civic governance coordination for leaders / councilors (periodic rather than nonstop)
                if (
                    (home_sett.leader_id == citizen.id or citizen.id in home_sett.council_ids)
                    and dist_home <= 3
                    and (tick + cid_int) % 3 == 0
                ):
                    scores["govern"] = 0.46 + citizen.traits.ambition * 0.22 + citizen.aptitudes.social * 0.18

                # Cooperative non-combat guild activity for guild members (periodic shifts)
                if (
                    citizen.guild_id
                    and self.guilds is not None
                    and citizen.guild_id in self.guilds.guilds
                    and (tick + cid_int) % 3 == 0
                ):
                    scores["guild_work"] = 0.44 + citizen.traits.sociability * 0.20 + citizen.traits.diligence * 0.16

                # Player orders outrank personal habits, but never hunger, thirst, exhaustion or injury.
                job = jobs.get(citizen.id)
                if active_site is not None and active_site.player_ordered and not home_sett.management.workers:
                    if "build" in scores:
                        scores["build"] += 0.25
                if job is not None and citizen.needs.hunger > 0.5 and citizen.needs.thirst > 0.5 and stamina_ratio > 0.3:
                    self._apply_job(
                        job, scores, citizen, home_sett, tiles, mat_space, here_food, target_food, carry_cap, active_site
                    )

            # Even unsettled citizens near timber can collect small timber if carrying none (helps organic encampment founding!)
            elif (
                self.settlements is not None
                and home_sett is None
                and citizen.nomadic_preference < 0.72
                and citizen.life_stage in ("adulthood", "elderhood")
                and tile.resource_type == "timber"
                and tile.resource_amount > 0
                and inv_timber < 3
                and citizen.needs.hunger > 0.58
                and citizen.needs.thirst > 0.58
            ):
                scores["gather_timber"] = 0.44 + citizen.traits.diligence * 0.20

            # Socialize / Mentorship when survival needs are comfortable and neighbors are present
            if nearby_ids and citizen.needs.hunger > 0.50 and citizen.needs.thirst > 0.50:
                hearth_bonus = 0.0
                if self.settlements is not None and home_sett is not None and dist_home <= 3:
                    if self.settlements.has_completed_building(home_sett.id, "communal_hall"):
                        hearth_bonus += 0.20
                    elif self.settlements.has_completed_building(home_sett.id, "family_home"):
                        hearth_bonus += 0.14
                    else:
                        hearth_bonus += 0.08
                # Natural partnership & family-hearth motivation for healthy fertile adults
                # (never overrides survival, food, water, rest, or injury recovery)
                family_bond_bonus = 0.0
                if (
                    citizen.life_stage == "adulthood"
                    and citizen.health >= citizen.max_health * 0.65
                    and citizen.needs.hunger > 0.54
                    and citizen.needs.thirst > 0.54
                ):
                    age_y = citizen.age_days / float(DAYS_PER_YEAR)
                    if citizen.partner_id is None and age_y <= cfg.fertility_max_years:
                        family_bond_bonus = 0.12 + 0.08 * citizen.traits.sociability
                    elif (
                        citizen.partner_id is not None
                        and citizen.pregnancy_ticks_remaining == 0
                        and citizen.reproduction_cooldown == 0
                        and age_y <= cfg.fertility_max_years
                    ):
                        family_bond_bonus = 0.08 + 0.06 * citizen.traits.sociability
                scores["socialize"] = 0.42 + hearth_bonus + family_bond_bonus + citizen.traits.sociability * 0.52
                has_rank_d = any(RANK_INDEX.get(s.rank, 0) >= RANK_INDEX["D"] for s in citizen.skills)
                if has_rank_d and citizen.life_stage in ("adulthood", "elderhood"):
                    hall_boost = (
                        0.20
                        if (self.settlements and home_sett and self.settlements.has_completed_building(home_sett.id, "learning_hall"))
                        else 0.0
                    )
                    scores["teach"] = 0.38 + hall_boost + (0.22 if citizen.life_stage == "elderhood" else 0.0) + citizen.traits.sociability * 0.28

            # Children stay close to parents instead of wandering far alone
            if citizen.life_stage == "childhood":
                scores["explore"] = 0.16 + citizen.traits.curiosity * 0.22
            else:
                home_tether = -0.18 if (home_sett is not None and dist_home > 6) else 0.0
                scores["explore"] = max(
                    0.05,
                    0.22 + home_tether + citizen.traits.curiosity * 0.45 + (
                        0.55 if (inv_food == 0 and target_food is None) or (inv_water == 0 and target_water is None) else 0.0
                    ),
                )
            scores["idle"] = 0.14 + (1.0 - citizen.traits.curiosity) * 0.18

            if citizen.stuck_ticks >= 3:
                scores["explore"] = max(scores.values()) + 0.5

            if citizen.current_action in scores and citizen.current_action not in ("eat", "drink", "care_for_child"):
                scores[citizen.current_action] += 0.05

            best_action = max(
                scores.items(),
                key=lambda item: (item[1] + rng.random() * 0.015, item[0]),
            )[0]

            # 7. Execute chosen action + meaningful XP / Skill awards
            citizen.current_action = best_action
            if best_action == "eat":
                if inv_food > 0:
                    citizen.inventory["food"] = max(0, inv_food - 1)
                    eaten_label = "food"
                    gain_h = 0.48
                else:
                    citizen.inventory["preserved_food"] = max(0, inv_pfood - 1)
                    eaten_label = "preserved rations"
                    gain_h = 0.52
                citizen.needs.hunger = round(clamp01(citizen.needs.hunger + gain_h), 4)
                citizen.stamina = round(min(citizen.max_stamina, citizen.stamina + 6.0), 2)
                if citizen.needs.thirst > 0.25:
                    citizen.health = round(min(citizen.max_health, citizen.health + 2.5), 2)
                citizen.decision_reason = (
                    f"Hunger at {round(citizen.needs.hunger * 100)}% — consumed carried {eaten_label}."
                )
            elif best_action == "use_salve":
                citizen.inventory["herbal_salve"] = max(0, inv_salve - 1)
                citizen.last_salve_tick = tick
                salve_heal = 18.0
                if home_sett is not None and "herbal_pharmacopoeia" in home_sett.discovered_tech_ids:
                    salve_heal *= 1.20
                salve_heal *= 1.0 + get_unique_skill_bonus(citizen, "healing_efficiency_mult")
                citizen.health = round(min(citizen.max_health, citizen.health + salve_heal), 2)
                citizen.healing_acts_count += 1
                if self.settlements is not None:
                    self.settlements.ledger.herbal_salves_used += 1
                citizen.decision_reason = f"Applied Herbal Salve to recover health ({citizen.health:.0f}/{citizen.max_health:.0f} HP)."
            elif best_action == "drink":
                if here_water:
                    source_tile = (
                        tile
                        if (tile.freshwater_amount > 0 and tile.water_kind != "saltwater")
                        else self._find_adjacent_lake(tiles, citizen.x, citizen.y)
                    )
                    if source_tile is not None:
                        taken = consume_tile_freshwater(source_tile, 3)
                        if taken > 0:
                            if dirty_tiles is not None:
                                dirty_tiles.add(source_tile.y * w + source_tile.x)
                            citizen.needs.thirst = round(clamp01(citizen.needs.thirst + 0.58), 4)
                            refill = min(max(0, carry_cap - inv_water), 2 if taken >= 2 else 1)
                            citizen.inventory["water"] = inv_water + refill
                            citizen.decision_reason = (
                                f"Drank from local {source_tile.water_kind} at ({source_tile.x}, {source_tile.y}) (+{refill} water)."
                            )
                            if (tick + cid_int) % 3 == 0:
                                self.progression.award_skill_xp(citizen, "resource_gathering", 2.5, tick, notifications)
                        else:
                            self._forget_coord(citizen, citizen.x, citizen.y, "water")
                            citizen.decision_reason = f"Freshwater at ({citizen.x}, {citizen.y}) was depleted."
                    elif inv_water > 0:
                        citizen.inventory["water"] = inv_water - 1
                        citizen.needs.thirst = round(clamp01(citizen.needs.thirst + 0.52), 4)
                        citizen.decision_reason = f"Drank carried water ({citizen.inventory['water']} left)."
                elif inv_water > 0:
                    citizen.inventory["water"] = inv_water - 1
                    citizen.needs.thirst = round(clamp01(citizen.needs.thirst + 0.52), 4)
                    citizen.decision_reason = f"Drank carried water ({citizen.inventory['water']} left)."
            elif best_action == "care_for_child" and hungry_dep is not None:
                fed = False
                if hungry_dep.needs.hunger < 0.65 and inv_food > 0:
                    citizen.inventory["food"] = inv_food - 1
                    hungry_dep.needs.hunger = round(clamp01(hungry_dep.needs.hunger + 0.52), 4)
                    fed = True
                if hungry_dep.needs.thirst < 0.65 and citizen.inventory.get("water", 0) > 0:
                    citizen.inventory["water"] -= 1
                    hungry_dep.needs.thirst = round(clamp01(hungry_dep.needs.thirst + 0.55), 4)
                    fed = True
                if fed:
                    self.progression.award_experience(citizen, 3.0, tick, f"cared for {hungry_dep.name}", notifications)
                    self.progression.award_skill_xp(citizen, "social_interaction", 3.5, tick, notifications)
                    d_cit.add(hungry_dep.id)
                citizen.decision_reason = f"Caring for dependent child {hungry_dep.name}."
            elif best_action == "gather_food":
                source_tile = (
                    tile
                    if ((tile.resource_type == "grain" or tile.resource_type == "forage") and tile.resource_amount > 0)
                    else self._find_adjacent_fish(tiles, citizen.x, citizen.y)
                )
                if source_tile is not None:
                    stage_mult = 0.5 if citizen.life_stage == "childhood" else (0.8 if citizen.life_stage == "adolescence" else 1.0)
                    forage_bonus = 1 if any(s.skill_id == "foraging" and RANK_INDEX.get(s.rank, 0) >= 2 for s in citizen.skills) else 0
                    yield_req = _clamp_int(
                        int(round((3 + (citizen.attributes.STR + citizen.attributes.DEX) // 10 + int(citizen.aptitudes.physical * 2) + forage_bonus) * stage_mult)),
                        1,
                        max(1, carry_cap - inv_food),
                    )
                    harvested = consume_tile_resource(source_tile, yield_req)
                    if harvested > 0:
                        if dirty_tiles is not None:
                            dirty_tiles.add(source_tile.y * w + source_tile.x)
                        citizen.inventory["food"] = min(carry_cap, inv_food + harvested)
                        citizen.stamina = round(max(0.0, citizen.stamina - 6.0), 2)
                        citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - 0.05), 4)
                        citizen.decision_reason = (
                            f"Gathered +{harvested} {source_tile.resource_type} from ({source_tile.x}, {source_tile.y})."
                        )
                        # Anti-exploit throttle: award gathering XP deterministically on 1-in-3 tick cadence
                        if (tick + cid_int) % 3 == 0:
                            sk = "resource_gathering" if source_tile.resource_type == "fish" else "foraging"
                            self.progression.award_skill_xp(citizen, sk, 4.5, tick, notifications)
                            self.progression.award_experience(citizen, 4.0, tick, f"gathered {source_tile.resource_type}", notifications)
                    else:
                        self._forget_coord(citizen, citizen.x, citizen.y, "food")
                        self._step_explore(citizen, cfg, tiles, rng)
                        citizen.decision_reason = f"Food at ({source_tile.x}, {source_tile.y}) exhausted; searching."
                else:
                    self._forget_coord(citizen, citizen.x, citizen.y, "food")
                    self._step_explore(citizen, cfg, tiles, rng)
                    citizen.decision_reason = "No food on current tile; exploring nearby land."
            elif best_action == "find_water":
                if target_water is not None and target_water != (citizen.x, citizen.y):
                    moved = self._step_toward(citizen, cfg, tiles, target_water, rng)
                    if moved:
                        self.progression.award_skill_xp(citizen, "navigation", 2.0, tick, notifications)
                    citizen.decision_reason = f"Seeking known freshwater at ({target_water[0]}, {target_water[1]})."
                else:
                    self._step_explore(citizen, cfg, tiles, rng)
                    citizen.decision_reason = "Thirsty — exploring for freshwater."
            elif best_action == "move":
                if target_food is not None and target_food != (citizen.x, citizen.y):
                    moved = self._step_toward(citizen, cfg, tiles, target_food, rng)
                    if moved:
                        self.progression.award_skill_xp(citizen, "navigation", 2.0, tick, notifications)
                    citizen.decision_reason = f"Moving toward remembered food at ({target_food[0]}, {target_food[1]})."
                else:
                    self._step_explore(citizen, cfg, tiles, rng)
                    citizen.decision_reason = "Seeking food-bearing terrain."
            elif best_action == "seek_safer_terrain":
                moved = self._step_explore(citizen, cfg, tiles, rng, prefer_safer=True)
                if moved:
                    self.progression.award_skill_xp(citizen, "survival", 4.5, tick, notifications)
                    self.progression.award_skill_xp(citizen, "environmental_awareness", 3.5, tick, notifications)
                    self.progression.award_experience(citizen, 5.0, tick, "navigated climate hazard", notifications)
                citizen.decision_reason = f"Relocating from {tile.seasonal_condition} stress toward milder terrain."
            elif best_action == "deposit_reserves" and self.settlements is not None and home_sett is not None:
                if dist_home > 2:
                    self._step_toward(citizen, cfg, tiles, (home_sett.x, home_sett.y), rng)
                    citizen.decision_reason = f"Returning to {home_sett.name} to deposit supplies."
                else:
                    total_dep = 0
                    for mat in MATERIAL_STORAGE_KEYS:
                        qty = citizen.inventory.get(mat, 0)
                        if qty > 0 and mat != "herbal_salve":
                            total_dep += deposit_resource(citizen, home_sett, mat, qty, self.settlements.ledger)
                    if inv_food > 3:
                        total_dep += deposit_resource(citizen, home_sett, "food", inv_food - 3, self.settlements.ledger)
                    if inv_water > 3:
                        total_dep += deposit_resource(citizen, home_sett, "water", inv_water - 3, self.settlements.ledger)
                    if total_dep > 0:
                        self.settlements.dirty_settlements.add(home_sett.id)
                        if (tick + cid_int) % 3 == 0:
                            self.progression.award_skill_xp(citizen, "social_interaction", 2.5, tick, notifications)
                        citizen.decision_reason = f"Deposited {total_dep} unit(s) into {home_sett.name} communal reserves."
                    else:
                        citizen.decision_reason = f"Checked {home_sett.name} storage (reserves at capacity)."
            elif best_action == "build" and self.settlements is not None and home_sett is not None and active_site is not None:
                if abs(citizen.x - active_site.x) + abs(citizen.y - active_site.y) > 2:
                    self._step_toward(citizen, cfg, tiles, (active_site.x, active_site.y), rng)
                    citizen.decision_reason = f"Heading to {active_site.name} construction site in {home_sett.name}."
                else:
                    completed = self.settlements.apply_construction_work(
                        citizen, home_sett, active_site, tick, notifications, global_events, chronicle_stats
                    )
                    citizen.stamina = round(max(0.0, citizen.stamina - 7.0), 2)
                    citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - 0.06), 4)
                    if (tick + cid_int) % 2 == 0 or completed:
                        self.progression.award_skill_xp(citizen, "construction", 5.5 if completed else 4.0, tick, notifications)
                        if active_site.building_type in ("well", "storehouse", "communal_hall", "administrative_hall"):
                            self.progression.award_skill_xp(citizen, "masonry", 3.0, tick, notifications)
                        self.progression.award_experience(
                            citizen, 7.0 if completed else 4.0, tick, f"built {active_site.name}", notifications
                        )
                    citizen.decision_reason = (
                        f"Completed {active_site.name} in {home_sett.name}!"
                        if completed
                        else f"Constructing {active_site.name} in {home_sett.name} ({active_site.work_progress:.0f}/{active_site.work_required:.0f})."
                    )
            elif best_action == "maintain" and self.settlements is not None and home_sett is not None and worn_building is not None:
                if abs(citizen.x - worn_building.x) + abs(citizen.y - worn_building.y) > 2:
                    self._step_toward(citizen, cfg, tiles, (worn_building.x, worn_building.y), rng)
                    citizen.decision_reason = f"Heading to repair {worn_building.name} in {home_sett.name}."
                else:
                    repaired = self.settlements.apply_maintenance_work(citizen, home_sett, worn_building, tick)
                    citizen.stamina = round(max(0.0, citizen.stamina - 5.0), 2)
                    if repaired:
                        self.progression.award_skill_xp(citizen, "construction", 3.5, tick, notifications)
                        self.progression.award_experience(citizen, 3.5, tick, f"maintained {worn_building.name}", notifications)
                        citizen.decision_reason = f"Repaired {worn_building.name} in {home_sett.name} (condition {int(worn_building.condition * 100)}%)."
                    else:
                        citizen.decision_reason = f"Awaiting materials to repair {worn_building.name} in {home_sett.name}."
            elif best_action == "farm_work" and self.settlements is not None and home_sett is not None and active_farm is not None:
                if abs(citizen.x - active_farm.x) + abs(citizen.y - active_farm.y) > 1:
                    self._step_toward(citizen, cfg, tiles, (active_farm.x, active_farm.y), rng)
                    citizen.decision_reason = f"Heading to farm plot in {home_sett.name}."
                else:
                    ftile = tiles[active_farm.y * w + active_farm.x]
                    farm_msg, harvested_qty = perform_farm_work(
                        citizen,
                        active_farm,
                        home_sett,
                        ftile,
                        self.height,
                        tick,
                        self.settlements.dirty_farms,
                        self.settlements.dirty_settlements,
                        self.settlements.ledger,
                    )
                    citizen.stamina = round(max(0.0, citizen.stamina - 5.5), 2)
                    citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - 0.05), 4)
                    if harvested_qty > 0 and chronicle_stats is not None:
                        chronicle_stats["agricultural_harvest_total"] += harvested_qty
                    if (tick + cid_int) % 2 == 0 or harvested_qty > 0:
                        self.progression.award_skill_xp(citizen, "farming", 6.0 if harvested_qty > 0 else 3.8, tick, notifications)
                        self.progression.award_experience(citizen, 6.0 if harvested_qty > 0 else 3.5, tick, "tended settlement crops", notifications)
                    citizen.decision_reason = farm_msg
            elif best_action in ("gather_timber", "gather_stone", "gather_clay", "gather_ore", "gather_minerals"):
                mat_name = best_action.replace("gather_", "")
                src_tile = self._find_local_material(tiles, citizen.x, citizen.y, mat_name)
                if src_tile is not None:
                    tool_mult = 1.0
                    if self.crafting is not None:
                        eq_b = self.crafting.get_citizen_bonuses(citizen)
                        if mat_name == "timber":
                            tool_mult += eq_b.get("timber_yield_bonus", 0.0)
                        else:
                            tool_mult += eq_b.get("mining_yield_bonus", 0.0)
                    req = _clamp_int(int(round((2 + citizen.attributes.STR // 7) * tool_mult)), 1, 7)
                    taken = consume_tile_resource(src_tile, req)
                    if taken > 0:
                        if dirty_tiles is not None:
                            dirty_tiles.add(src_tile.y * w + src_tile.x)
                        if self.settlements is not None:
                            self.settlements.ledger.harvested_from_tiles += taken
                        citizen.inventory[mat_name] = citizen.inventory.get(mat_name, 0) + taken
                        citizen.stamina = round(max(0.0, citizen.stamina - 6.5), 2)
                        citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - 0.055), 4)
                        if self.crafting is not None and (tick + cid_int) % 6 == 0:
                            self.crafting.apply_equipment_wear(
                                citizen, "tool", 1, tick, self.settlements.ledger if self.settlements else None
                            )
                        if (tick + cid_int) % 3 == 0:
                            sk = (
                                "woodcutting"
                                if mat_name == "timber"
                                else (
                                    "mining"
                                    if mat_name in ("ore", "minerals")
                                    else ("masonry" if mat_name == "stone" else "resource_gathering")
                                )
                            )
                            self.progression.award_skill_xp(citizen, sk, 4.5, tick, notifications)
                            self.progression.award_experience(citizen, 4.0, tick, f"harvested {mat_name}", notifications)
                        citizen.decision_reason = f"Harvested +{taken} {mat_name} at ({src_tile.x}, {src_tile.y})."
                    else:
                        self._step_explore(citizen, cfg, tiles, rng)
                        citizen.decision_reason = f"Local {mat_name} exhausted; searching nearby."
                else:
                    target_vein = (
                        self.settlements.get_known_deposit(home_sett, tiles, mat_name)
                        if (self.settlements is not None and home_sett is not None)
                        else None
                    )
                    if target_vein is not None:
                        self._step_toward(citizen, cfg, tiles, target_vein, rng)
                        citizen.decision_reason = f"Trekking to {mat_name} deposit at ({target_vein[0]}, {target_vein[1]})."
                    else:
                        self._step_explore(citizen, cfg, tiles, rng)
                        citizen.decision_reason = f"Searching for {mat_name} deposits."
            elif best_action == "craft" and self.crafting is not None and home_sett is not None:
                recipe = self.crafting.pick_best_recipe(citizen, home_sett, rng)
                if recipe is not None:
                    ok, _crafted_it, c_msg = self.crafting.execute_craft(
                        world_id,
                        citizen,
                        home_sett,
                        recipe,
                        tick,
                        rng,
                        notifications,
                        global_events,
                        ledger=self.settlements.ledger if self.settlements else None,
                        chronicle_stats=chronicle_stats,
                    )
                    if ok:
                        citizen.stamina = round(max(0.0, citizen.stamina - 6.0), 2)
                        citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue - 0.05), 4)
                        if self.wealth is not None and home_sett.currency_accepted and home_sett.treasury_copper >= 25:
                            self.wealth.transfer_settlement_to_citizen(
                                home_sett, citizen, 4, tick, "wage", f"Crafted {recipe.name}", d_cit
                            )
                    citizen.decision_reason = c_msg
                else:
                    citizen.decision_reason = f"Checked workshop benches in {home_sett.name} (awaiting inputs)."
            elif best_action == "repair_item" and self.crafting is not None and home_sett is not None:
                worn_it = next(
                    (
                        it
                        for it in self.crafting.get_owned_items("citizen", citizen.id)
                        if it.durability < int(it.max_durability * 0.45)
                    ),
                    None,
                )
                if worn_it is not None and self.crafting.repair_owned_item(
                    citizen, home_sett, worn_it, tick, self.settlements.ledger if self.settlements else None
                ):
                    citizen.decision_reason = f"Repaired {worn_it.name} at {home_sett.name} workshop."
                else:
                    citizen.decision_reason = f"Inspected worn equipment at {home_sett.name}."
            elif best_action == "trade" and self.economy is not None and home_sett is not None:
                _ok, t_msg = self.economy.perform_market_trade(
                    world_id,
                    citizen,
                    home_sett,
                    tick,
                    d_cit,
                    notifications,
                    ledger=self.settlements.ledger if self.settlements else None,
                    chronicle_stats=chronicle_stats,
                )
                citizen.decision_reason = t_msg
            elif best_action == "cast_spell" and self.magic is not None and self.mana_system is not None:
                nearby_list = [citizen_by_id[oid] for oid in nearby_ids if oid in citizen_by_id]
                sett_blds_list = list(self.settlements.buildings_by_settlement.get(home_sett.id, ())) if (self.settlements and home_sett) else []
                sett_farms_list = list(self.settlements.farms_by_settlement.get(home_sett.id, ())) if (self.settlements and home_sett) else []
                c_msg, c_ok = self.magic.choose_and_cast_spell(
                    world_theme=world_theme,
                    world_seed=self.seed,
                    tick=tick,
                    citizen=citizen,
                    tile=tile,
                    tile_idx=tile_idx,
                    settlement=home_sett,
                    buildings_in_settlement=sett_blds_list,
                    farms_in_settlement=sett_farms_list,
                    nearby_citizens=nearby_list,
                    mana_system=self.mana_system,
                    progression=self.progression,
                    notifications=notifications,
                    dirty_citizens=d_cit,
                    dirty_settlements=self.settlements.dirty_settlements if self.settlements else set(),
                    dirty_buildings=self.settlements.dirty_buildings if self.settlements else set(),
                    dirty_farms=self.settlements.dirty_farms if self.settlements else set(),
                    dirty_tiles=dirty_tiles if dirty_tiles is not None else set(),
                    ledger=self.settlements.ledger if self.settlements else None,
                )
                if c_ok and chronicle_stats is not None:
                    chronicle_stats["spells_cast"] = chronicle_stats.get("spells_cast", 0) + 1
                citizen.decision_reason = c_msg or f"Assessed ambient mana currents at ({citizen.x}, {citizen.y})."
            elif best_action == "meditate_mana" and self.mana_system is not None:
                drawn_m, gained_m = self.mana_system.meditate_mana(
                    citizen=citizen,
                    species=cfg,
                    tile=tile,
                    tile_idx=tile_idx,
                    ledger=self.settlements.ledger if self.settlements else None,
                    recovery_bonus_mult=get_unique_skill_bonus(citizen, "mana_recovery_mult"),
                )
                if drawn_m > 0.0 and dirty_tiles is not None:
                    dirty_tiles.add(tile_idx)
                if gained_m > 1.0:
                    self.progression.award_skill_xp(citizen, "mana_control", 2.0, tick, notifications)
                citizen.decision_reason = (
                    f"Meditated to draw +{gained_m:.1f} MP from local ambient mana ({drawn_m:.1f} drawn)."
                    if gained_m > 0.0
                    else "Meditated calmly to ease magical fatigue."
                )
            elif best_action == "study_magic" and self.magic is not None:
                nearby_list = [citizen_by_id[oid] for oid in nearby_ids if oid in citizen_by_id]
                sett_blds_list = list(self.settlements.buildings_by_settlement.get(home_sett.id, ())) if (self.settlements and home_sett) else []
                s_msg, s_new = self.magic.attempt_spell_discovery_or_study(
                    world_id=world_id,
                    world_theme=world_theme,
                    world_seed=self.seed,
                    tick=tick,
                    citizen=citizen,
                    tile=tile,
                    settlement=home_sett,
                    buildings_in_settlement=sett_blds_list,
                    nearby_citizens=nearby_list,
                    historical_discoveries=historical_discoveries if historical_discoveries is not None else [],
                    progression=self.progression,
                    notifications=notifications,
                    dirty_citizens=d_cit,
                    dirty_settlements=self.settlements.dirty_settlements if self.settlements else set(),
                )
                if s_new and chronicle_stats is not None:
                    chronicle_stats["spells_discovered"] = chronicle_stats.get("spells_discovered", 0) + 1
                citizen.decision_reason = s_msg or "Studied arcane geometry and mana flow."
            elif best_action == "enchant_item" and self.enchanting is not None and self.mana_system is not None and self.crafting is not None:
                sett_blds_list = list(self.settlements.buildings_by_settlement.get(home_sett.id, ())) if (self.settlements and home_sett) else []
                e_msg, e_item = self.enchanting.try_enchant_item(
                    world_theme=world_theme,
                    tick=tick,
                    enchanter=citizen,
                    settlement=home_sett,
                    buildings_in_settlement=sett_blds_list,
                    tile=tile,
                    tile_idx=tile_idx,
                    items=self.crafting.items,
                    mana_system=self.mana_system,
                    progression=self.progression,
                    notifications=notifications,
                    dirty_citizens=d_cit,
                    dirty_settlements=self.settlements.dirty_settlements if self.settlements else set(),
                    dirty_items=self.crafting.dirty_items,
                    dirty_tiles=dirty_tiles if dirty_tiles is not None else set(),
                    ledger=self.settlements.ledger if self.settlements else None,
                )
                if e_item is not None and chronicle_stats is not None:
                    chronicle_stats["enchantments_completed"] = chronicle_stats.get("enchantments_completed", 0) + 1
                citizen.decision_reason = e_msg or "Prepared runic inscribing tools for enchanting."
            elif best_action == "research_tech" and home_sett is not None:
                self.progression.award_skill_xp(citizen, "learning", 3.5, tick, notifications)
                self.progression.award_experience(citizen, 4.0, tick, f"contributed to research in {home_sett.name}", notifications)
                citizen.decision_reason = f"Conducting systematic research and archival study in {home_sett.name}."
            elif best_action == "govern" and self.settlements is not None and home_sett is not None:
                if (tick + cid_int) % 3 == 0:
                    self.progression.award_skill_xp(citizen, "administration", 4.5, tick, notifications)
                    self.progression.award_skill_xp(citizen, "social_interaction", 2.5, tick, notifications)
                    self.progression.award_experience(citizen, 4.0, tick, f"coordinated governance in {home_sett.name}", notifications)
                citizen.decision_reason = f"Coordinating communal affairs and governance in {home_sett.name}."
            elif best_action == "guild_work" and self.guilds is not None and citizen.guild_id and citizen.guild_id in self.guilds.guilds:
                guild = self.guilds.guilds[citizen.guild_id]
                gdef = self.guilds.registry.get(guild.guild_type)
                focus_sk = gdef.focus_skills[0] if gdef.focus_skills else "social_interaction"
                if (tick + cid_int) % 3 == 0:
                    self.progression.award_skill_xp(citizen, focus_sk, 4.0, tick, notifications)
                    self.progression.award_experience(citizen, 4.0, tick, f"guild activity with {guild.name}", notifications)
                self.guilds.record_guild_activity(guild.id, citizen, tick, f"coordinated {gdef.name} duties")
                citizen.decision_reason = f"Participating in {guild.name} cooperative work."
            elif best_action == "teach" and nearby_ids:
                # Learning Hall allows group mentorship (up to 3 students/session); otherwise 1 student
                has_hall = bool(
                    self.settlements is not None
                    and home_sett is not None
                    and self.settlements.has_completed_building(home_sett.id, "learning_hall")
                    and dist_home <= 3
                )
                max_students = 3 if has_hall else 1
                taught_count = 0
                for other_id in nearby_ids[:4]:
                    if taught_count >= max_students:
                        break
                    student = citizen_by_id.get(other_id)
                    if student is None or student.life_status != "alive" or student.life_stage == "infancy":
                        continue
                    rel = self.bloodlines.get_or_create_rel(citizen.id, student.id, tick)
                    if rel.familiarity >= 0.15 or has_hall:
                        taught_skill = self.bloodlines.conduct_mentorship(
                            citizen, student, rel, tile, tick, notifications, d_cit
                        )
                        if taught_skill:
                            taught_count += 1
                if taught_count == 0:
                    citizen.current_action = "socialize"
                    self._do_social_interaction(
                        citizen, nearby_ids, citizen_by_id, tile, dependents_by_parent, tick, rng, notifications, global_events, d_cit
                    )
            elif best_action == "socialize" and nearby_ids:
                self._do_social_interaction(
                    citizen, nearby_ids, citizen_by_id, tile, dependents_by_parent, tick, rng, notifications, global_events, d_cit
                )
            elif best_action == "recover_injury":
                home_bonus = 1.25 if (self.settlements and home_sett and dist_home <= 3) else 1.0
                CombatSystem.step_injury_recovery(citizen, resting=True)
                citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue + 0.35 * home_bonus), 4)
                citizen.stamina = round(min(citizen.max_stamina, citizen.stamina + 20.0 * home_bonus), 2)
                if citizen.needs.hunger > 0.35 and citizen.needs.thirst > 0.35:
                    citizen.health = round(min(citizen.max_health, citizen.health + 6.5 * home_bonus), 2)
                citizen.decision_reason = (
                    f"Recovering from combat injury ({int(citizen.injury_severity * 100)}% severity, {citizen.injury_ticks}t left)."
                )
            elif best_action == "hunt" and nearby_prey is not None and self.fauna is not None and self.combat is not None and wildlife_by_id is not None:
                res = self.combat.resolve_wildlife_hunt(
                    citizen=citizen,
                    wildlife=nearby_prey,
                    tick=tick,
                    world_id=world_id,
                    world_theme=world_theme,
                    rng=rng,
                    fauna=self.fauna,
                    crafting=self.crafting,
                    ledger=self.settlements.ledger if self.settlements else ResourceLedger(),
                    deleted_wildlife=deleted_wildlife if deleted_wildlife is not None else set(),
                    wildlife_by_id=wildlife_by_id,
                    dirty_citizens=d_cit,
                    notifications=notifications,
                )
                if dirty_wildlife is not None and nearby_prey.id in wildlife_by_id:
                    dirty_wildlife.add(nearby_prey.id)
                if combat_records_out is not None and res.victory:
                    combat_records_out.append(res.record)
                if chronicle_stats is not None:
                    chronicle_stats["combat_encounters"] = chronicle_stats.get("combat_encounters", 0) + 1
                citizen.decision_reason = res.record.summary
            elif best_action == "rest":
                CombatSystem.step_injury_recovery(citizen, resting=True)
                home_bonus = 1.25 if (self.settlements and home_sett and dist_home <= 3 and self.settlements.has_completed_building(home_sett.id, "family_home")) else 1.0
                draft_bonus = 1.0 + get_active_buff_magnitude(citizen, "stamina_recovery_boost", tick)
                citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue + 0.42 * home_bonus), 4)
                citizen.stamina = round(min(citizen.max_stamina, citizen.stamina + 26.0 * home_bonus * draft_bonus), 2)
                if citizen.needs.hunger > 0.35 and citizen.needs.thirst > 0.35 and citizen.needs.safety > 0.55:
                    citizen.health = round(min(citizen.max_health, citizen.health + 4.5 * home_bonus), 2)
                citizen.decision_reason = (
                    f"Resting safely at home in {home_sett.name}."
                    if home_bonus > 1.0
                    else f"Resting at ({citizen.x}, {citizen.y}) to recover stamina."
                )
            elif best_action == "explore":
                prev_visited = citizen.visited_sectors_count
                if home_sett is not None and dist_home > 10 and rng.random() < 0.55:
                    moved = self._step_toward(citizen, cfg, tiles, (home_sett.x, home_sett.y), rng)
                    citizen.decision_reason = f"Returning toward {home_sett.name} after frontier scouting."
                else:
                    moved = self._step_explore(citizen, cfg, tiles, rng)
                    if moved and citizen.visited_sectors_count > prev_visited:
                        self.progression.award_skill_xp(citizen, "exploration", 4.0, tick, notifications)
                        self.progression.award_skill_xp(citizen, "environmental_awareness", 2.0, tick, notifications)
                        self.progression.award_experience(citizen, 5.0, tick, "explored new sector", notifications)
                    citizen.decision_reason = f"Exploring toward ({citizen.x}, {citizen.y})."
            else:
                citizen.stamina = round(min(citizen.max_stamina, citizen.stamina + 8.0), 2)
                citizen.needs.fatigue = round(clamp01(citizen.needs.fatigue + 0.08), 4)
                citizen.decision_reason = f"Observing surroundings at ({citizen.x}, {citizen.y})."

            # Periodic organic Class Awakening & emergent non-species Occupation refresh
            if citizen.level >= 2 and ((tick + cid_int) % 5 == 0):
                m_cnt = self.bloodlines.mentor_session_count(citizen.id)
                self.progression.evaluate_class_awakening(citizen, tick, m_cnt, notifications)
            if (tick + cid_int) % 30 == 0:
                self._update_emergent_occupation(citizen, home_sett)

            # 8. Health deterioration & natural mortality
            if citizen.injury_ticks > 0 or citizen.injury_severity > 0.0:
                CombatSystem.step_injury_recovery(citizen, resting=False)
            if citizen.x != prev_x or citizen.y != prev_y or best_action != "idle":
                d_cit.add(citizen.id)
            else:
                d_cit.add(citizen.id)

            in_emergency = self._apply_health_and_mortality(
                citizen, cfg, tiles, tick, rng, global_events, newly_deceased
            )
            if citizen.life_status == "deceased":
                self.bloodlines.handle_partner_death(citizen, citizen_by_id, tick, d_cit)
                if self.trade is not None:
                    self.trade.handle_merchant_death(citizen, tick, d_cit)
                if self.wealth is not None:
                    self.wealth.settle_inheritance(
                        world_id, citizen, citizen_by_id, tick, notifications, global_events, d_cit
                    )
            if in_emergency:
                emergency_count += 1

        living_after = living_before - len(newly_deceased) + len(newborns)
        if living_before > 0 and living_after == 0:
            global_events.append(
                ("EXTINCTION", f"Population extinction recorded at tick {tick}: all awakened souls have perished.")
            )
        elif living_after > 0 and emergency_count >= max(3, int(living_after * 0.25)) and (tick % 30 == 0):
            global_events.append(
                ("EMERGENCY", f"Survival crisis at tick {tick}: {emergency_count} of {living_after} living souls in critical condition.")
            )

        return global_events, notifications, newborns, newly_deceased

    def _do_social_interaction(
        self,
        citizen: CitizenData,
        nearby_ids: List[str],
        citizen_by_id: Dict[str, CitizenData],
        tile: TileData,
        dependents_by_parent: Dict[str, List[CitizenData]],
        tick: int,
        rng: FastRNG,
        notifications: List[Tuple[NotificationCategoryType, str, str, str]],
        global_events: List[Tuple[str, str]],
        dirty_citizens: Set[str],
    ) -> None:
        # Evaluate up to 2 nearby souls (prioritizing partner, or an eligible courtship prospect if single)
        targets: List[str] = []
        if citizen.partner_id:
            partner = citizen_by_id.get(citizen.partner_id)
            if partner is not None and partner.life_status == "alive":
                p_dist = abs(citizen.x - partner.x) + abs(citizen.y - partner.y)
                same_home = bool(
                    citizen.home_settlement_id and citizen.home_settlement_id == partner.home_settlement_id
                )
                if p_dist <= (6 if same_home else 3):
                    targets.append(partner.id)
        elif citizen.life_stage == "adulthood" and nearby_ids:
            # Preferentially interact with a compatible unpartnered adult (favoring existing affection/familiarity)
            best_prospect_id: Optional[str] = None
            best_prospect_score = -1.0
            for nid in nearby_ids:
                other = citizen_by_id.get(nid)
                if (
                    other is None
                    or other.life_status != "alive"
                    or other.life_stage != "adulthood"
                    or other.partner_id is not None
                    or other.biological_sex == citizen.biological_sex
                ):
                    continue
                if not self.bloodlines.are_species_compatible(citizen.species_id, other.species_id):
                    continue
                pair = (citizen.id, other.id) if citizen.id < other.id else (other.id, citizen.id)
                rel = self.bloodlines.relationships.get(pair)
                aff = rel.affection if rel is not None else 0.0
                fam = rel.familiarity if rel is not None else 0.0
                same_sp_nudge = 0.08 if other.species_id == citizen.species_id else 0.0
                sc = aff * 2.0 + fam * 0.6 + same_sp_nudge
                if sc > best_prospect_score:
                    best_prospect_score = sc
                    best_prospect_id = other.id
            if best_prospect_id is not None:
                targets.append(best_prospect_id)

        if nearby_ids:
            n_len = len(nearby_ids)
            try:
                cid_num = int(citizen.id.rsplit("-", 1)[-1])
            except ValueError:
                cid_num = 0
            start = (tick + cid_num) % n_len
            for offset in range(min(3, n_len)):
                cand = nearby_ids[(start + offset) % n_len]
                if cand not in targets:
                    targets.append(cand)
                if len(targets) >= 2:
                    break

        has_housing = False
        if self.settlements is not None and citizen.home_settlement_id:
            has_housing = self.settlements.has_completed_building(
                citizen.home_settlement_id, "family_home"
            ) or self.settlements.has_completed_building(
                citizen.home_settlement_id, "temporary_shelter"
            )

        interacted_with: Optional[CitizenData] = None
        for other_id in targets:
            other = citizen_by_id.get(other_id)
            if other is None or other.life_status != "alive":
                continue
            self.bloodlines.interact(
                citizen, other, citizen_by_id, tick, rng, notifications, global_events, dirty_citizens
            )
            interacted_with = other
            # Check organic conception if partnered adults (either partner may initiate)
            if citizen.partner_id == other.id:
                carrier_id = citizen.id if citizen.biological_sex == "female" else other.id
                dep_cnt = len(dependents_by_parent.get(carrier_id, []))
                self.bloodlines.try_conception(
                    citizen,
                    other,
                    tile,
                    citizen_by_id,
                    dep_cnt,
                    tick,
                    rng,
                    dirty_citizens,
                    has_housing=has_housing,
                )
        if interacted_with is not None:
            self.progression.award_skill_xp(citizen, "social_interaction", 3.5, tick, notifications)
            self.progression.award_experience(citizen, 3.0, tick, f"cooperated with {interacted_with.name}", notifications)
            citizen.decision_reason = f"Socializing and cooperating with {interacted_with.name}."
        else:
            citizen.decision_reason = f"Resting briefly at ({citizen.x}, {citizen.y})."

    def _apply_health_and_mortality(
        self,
        citizen: CitizenData,
        cfg: SpeciesConfig,
        tiles: List[TileData],
        tick: int,
        rng: FastRNG,
        global_events: List[Tuple[str, str]],
        newly_deceased: List[CitizenData],
    ) -> bool:
        post_tile = tiles[citizen.y * self.width + citizen.x]
        post_safety = self._comfort_score(post_tile, cfg)
        citizen.needs.safety = round(post_safety, 4)

        starv_dmg = 11.0 if citizen.needs.hunger <= 0.0 else 0.0
        dehyd_dmg = 15.0 if citizen.needs.thirst <= 0.0 else 0.0
        exp_dmg = 0.0
        if post_safety < 0.60:
            vit_resist = max(0.55, 1.15 - citizen.attributes.VIT * 0.025 - citizen.aptitudes.survival * 0.15)
            shelter_mit = self.settlements.get_shelter_mitigation(citizen) if self.settlements is not None else 0.0
            gear_bonuses = self.crafting.get_citizen_bonuses(citizen) if self.crafting is not None else {}
            gear_mit = gear_bonuses.get("exposure_mitigation", 0.0)
            spell_mit = 0.0
            if post_tile.seasonal_condition in ("freezing", "frost") or post_tile.temperature < 0.30:
                spell_mit += get_active_buff_magnitude(citizen, "cold_ward", tick) + gear_bonuses.get("cold_mitigation_bonus", 0.0)
            elif post_tile.seasonal_condition in ("arid_heat", "arid") or post_tile.temperature > 0.75:
                spell_mit += get_active_buff_magnitude(citizen, "heat_ward", tick) + gear_bonuses.get("heat_mitigation_bonus", 0.0)
            spell_mit += get_active_buff_magnitude(citizen, "frontier_poise", tick) * 0.5
            total_mit = min(0.88, shelter_mit + gear_mit + spell_mit)
            exp_dmg = (0.60 - post_safety) * 19.0 * vit_resist * (1.0 - total_mit)
            if gear_mit > 0.0 and self.crafting is not None and tick % 15 == 0:
                self.crafting.apply_equipment_wear(
                    citizen, "clothing", 1, tick, self.settlements.ledger if self.settlements else None
                )

        total_dmg = starv_dmg + dehyd_dmg + exp_dmg
        in_emergency = False
        if total_dmg > 0.0:
            citizen.health = round(max(0.0, citizen.health - total_dmg), 2)
            if citizen.health < citizen.max_health * 0.35:
                in_emergency = True

        cause: Optional[str] = None
        if citizen.health <= 0.0:
            if dehyd_dmg >= starv_dmg and dehyd_dmg >= exp_dmg and dehyd_dmg > 0:
                cause = "dehydration"
            elif starv_dmg >= exp_dmg and starv_dmg > 0:
                cause = "starvation"
            else:
                cause = "exposure"
        else:
            lifespan_days = max(1, citizen.progression.natural_lifespan_years * DAYS_PER_YEAR)
            if citizen.age_days >= int(lifespan_days * 0.92):
                over_ratio = (citizen.age_days - lifespan_days * 0.92) / max(1.0, lifespan_days * 0.25)
                frailty_chance = clamp01(0.0008 + 0.015 * (over_ratio ** 2))
                if rng.random() < frailty_chance:
                    citizen.health = 0.0
                    cause = "old_age"

        if cause is not None:
            citizen.life_status = "deceased"
            citizen.current_action = "deceased"
            citizen.cause_of_death = cause
            citizen.death_tick = tick
            citizen.decision_reason = f"Perished due to {cause.replace('_', ' ')} at age {citizen.age_days // DAYS_PER_YEAR}y."
            _append_personal_event(
                citizen, tick, f"Died of {cause.replace('_', ' ')} at sector ({citizen.x}, {citizen.y})."
            )
            citizen.milestones.insert(
                0,
                CitizenPersonalEvent(
                    tick=tick,
                    message=f"Passed away ({cause.replace('_', ' ')}) at age {citizen.age_days // DAYS_PER_YEAR}y (Lv.{citizen.level}).",
                ),
            )
            self.spatial.remove(citizen.id)
            newly_deceased.append(citizen)
            global_events.append(
                (
                    "DEATH",
                    f"{citizen.name} ({cfg.name}, Gen {citizen.progression.generation}, age {citizen.age_days // DAYS_PER_YEAR}y) perished from {cause.replace('_', ' ')} at ({citizen.x}, {citizen.y}).",
                )
            )
        return in_emergency

    @staticmethod
    def _update_emergent_occupation(citizen: CitizenData, home_sett) -> None:
        """Assign a descriptive occupation strictly from practiced skills, roles & activities (never species)."""
        if citizen.life_stage == "infancy":
            citizen.occupation = "Infant"
            return
        if citizen.life_stage == "childhood":
            citizen.occupation = "Youth"
            return
        if citizen.adventurer_rank and not citizen.adventurer_retired:
            citizen.occupation = f"Adventurer ({citizen.adventurer_rank})"
            return
        if home_sett is not None and home_sett.leader_id == citizen.id:
            citizen.occupation = "Settlement Administrator"
            return
        if not citizen.skills:
            citizen.occupation = "Wanderer"
            return
        top = max(citizen.skills, key=lambda s: s.xp)
        role_map = {
            "trading": "Merchant",
            "smithing": "Blacksmith",
            "carpentry": "Carpenter",
            "mining": "Miner",
            "pottery": "Potter",
            "tailoring": "Tailor",
            "herbalism": "Herbalist",
            "farming": "Farmer",
            "construction": "Builder",
            "woodcutting": "Woodworker",
            "masonry": "Mason",
            "teaching": "Educator",
            "administration": "Resource Coordinator",
            "exploration": "Scout",
            "navigation": "Scout",
            "social_interaction": "Caregiver" if citizen.family_id else "Mediator",
            "foraging": "Forager",
            "resource_gathering": "Resource Gatherer",
            "enchanting": "Enchanter",
            "magitech_engineering": "Magitech Engineer",
            "magic_arcane": "Arcane Scholar",
            "magic_light": "Healer",
            "magic_nature": "Druid",
            "magic_fire": "Mage",
            "magic_water": "Mage",
            "magic_earth": "Mage",
            "magic_wind": "Mage",
            "magic_lightning": "Mage",
            "magic_ice": "Mage",
            "magic_shadow": "Mage",
            "mana_control": "Apprentice Mage",
            "hunting": "Hunter",
            "leatherworking": "Leatherworker",
            "swordsmanship": "Swordsman",
            "spearmanship": "Spearman",
            "archery": "Ranger",
            "shieldcraft": "Shieldbearer",
            "tactical_command": "Squad Leader",
            "monster_lore": "Monster Scholar",
            "dungeon_navigation": "Delver",
        }
        citizen.occupation = role_map.get(top.skill_id, citizen.class_designation or "Wanderer")
