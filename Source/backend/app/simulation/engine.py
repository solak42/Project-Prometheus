"""
Prometheus System Core (v0.7: Arcana — The Awakening of Magic).

Coordinates modular simulation engines:
  - World Engine (procedural substrate & preserved genesis terrain fingerprints)
  - Climate Engine (precomputed seasonal curves, opposite hemispheres, equatorial stability)
  - Ecology Engine (pre-indexed renewable regeneration & resource consumption)
  - Freshwater / Resource Engine (saltwater vs lake, pre-indexed springs & oases)
  - Mana Engine (regional mana field, consumable tile reserves O(D), meditation & fatigue)
  - Magic Engine (10 elemental disciplines, organic awakening, 20 non-combat spells, local transmission)
  - Enchanting & Unique Skills Engine (7 non-combat enchantments max 1/item, Legendary/Mythic artifacts, cultural significance, 8 Unique Skills)
  - Technology & Early Magitech Engine (10 Scientific + 6 Arcane techs, research projects, local diffusion, 5 powered Magitech systems)
  - Citizen Engine (FastRNG, SpatialIndex, active living vs archived deceased separation)
  - Bloodlines Engine (5 life stages, 7D relationships, families, reproduction, genetic inheritance, mentorship)
  - Progression Engine (anti-exploit XP, leveling, rebalanced F-SSS skills, Class Awakening, titles, notifications)
  - Settlement & Agriculture Engine (organic founding, 15 buildings, hemisphere farms, wells, communal reserves, migration)
  - Governance & Territory Engine (5 governance structures, mortal leadership succession, non-combat polities & territory layers)
  - Guild & Education Engine (9 non-combat associations, Learning Halls, Arcane Academies, Knowledge Archives & guild treasuries)
  - Crafting & Item Engine (23 recipes, 17 persistent item templates, Common–Mythic rarity, provenance & durability)
  - Wealth & Inheritance Engine (integer copper conservation, atomic inheritance & persistent unclaimed estates)
  - Economy & Market Engine (bounded scarcity pricing, distinct currency issuance vs acceptance, emergency ration floors)
  - Physical Trade Engine (strictly physical tile-by-tile merchants & caravans, persistent routes & trade agreements)
  - Chronicle Engine (deterministic historical fast-forward with progress, cancel & expanded summary)
  - Persistence Layer (SQLite WAL, integrity-checked backups, dirty-only incremental Schema v7 autosave)
"""

from __future__ import annotations

import asyncio
from collections import deque
import ctypes
import secrets
import sys
import time
from typing import Any, Callable, Deque, Dict, FrozenSet, List, Optional, Set, Tuple

from app.core.config import (
    ALLOWED_AUTOSAVE_INTERVALS,
    ALLOWED_WORLD_SIZES,
    DAYS_PER_SEASON,
    DAYS_PER_YEAR,
    DEFAULT_AUTOSAVE_INTERVAL,
    DEFAULT_NEW_WORLD_THEME,
    MAX_SPEED_SENTINEL,
    PERF_SAFE_PAUSE_TICK_MS,
    PERF_WARN_TICK_MS,
    SEASONAL_AUTOSAVE_TICKS,
)
from app.models.schemas import (
    ActiveTilesSnapshot,
    AdventurerPartyData,
    AllocationModeType,
    ArcanaSummary,
    AutosaveStatus,
    BackupInfoData,
    BloodlineLineageSummary,
    BuildingData,
    CaravanData,
    ChronicleEntryData,
    ChronicleStatus,
    ChronicleSummary,
    CitizenData,
    CitizenDetailResponse,
    CityBuildOptions,
    GoalChoice,
    CitizenPersonalEvent,
    CivicSummary,
    CivilizationAnalyticsResponse,
    ClimateHistoryPoint,
    ClimateTelemetry,
    ClockState,
    CombatRecordData,
    CompactMapFrame,
    ControlActionType,
    DeathRecordItem,
    DeathRecordsResponse,
    DiplomaticRelationData,
    DungeonData,
    EconomySummary,
    EventSearchResponse,
    ExecuteInterventionRequest,
    ExpeditionRecordData,
    FactionConflictData,
    FamilyTreeResponse,
    GenerateChronicleRequest,
    GuildData,
    HallOfLegendsEntryData,
    HistoricalDiscoveryRecord,
    ImportArchiveResponse,
    ItemInstance,
    LegendsSummary,
    MagitechDeviceData,
    MarketTransactionData,
    MonsterEntityData,
    NotificationCategoryType,
    ObserverInterventionData,
    ObserverModeType,
    OllamaConfigRequest,
    OllamaStatusResponse,
    OtherworldSummary,
    OtherworlderRecordData,
    PackedTilesResponse,
    PaginatedCitizensResponse,
    PerformanceTelemetry,
    PolityData,
    PolityType,
    PopulationHistoryPoint,
    PopulationSummary,
    QuestData,
    ResearchProjectData,
    RoadSegmentData,
    SanctuaryWardData,
    SettlementData,
    SettlementDetailResponse,
    SettlementReserves,
    SettlementTechRecord,
    SettlementTierType,
    SpeciesConfig,
    SystemNotification,
    TerritoryCell,
    TileData,
    TimelineComparisonResponse,
    TradeRouteData,
    UnclaimedEstateData,
    WildlifeEntityData,
    WorldArchiveManifest,
    WorldCheckpointData,
    WorldDisasterData,
    WorldEvent,
    WorldFullState,
    WorldMetadata,
    WorldThemeType,
)
from app.simulation.adventurers import AdventurerSystem, QuestRegistry
from app.simulation.agriculture import step_farms, step_wells_and_spoilage
from app.simulation.bloodlines import BloodlinesSystem, compute_life_stage
from app.simulation.citizens import (
    CitizenSystem,
    compute_population_summary,
    compute_simulation_hash,
)
from app.simulation.climate import ClimateSystem, compute_climate_telemetry
from app.simulation.clock import SimulationClock
from app.simulation.combat import CombatSystem
from app.simulation.conflicts import CivilizationConflictSystem
from app.simulation.crafting import CraftingSystem, RecipeRegistry
from app.simulation.diplomacy import DiplomacyAndDisastersSystem, DisasterRegistry
from app.simulation.dungeons import DungeonRegistry, DungeonSystem
from app.simulation.ecology import EcologySystem, consume_tile_resource
from app.simulation.ecology_fauna import FaunaEcologySystem, MonsterRegistry, WildlifeRegistry
from app.simulation.economy import EconomySystem
from app.simulation.enchanting import EnchantmentRegistry, EnchantmentSystem
from app.simulation.freshwater import FreshwaterSystem
from app.simulation.governance import GovernanceSystem
from app.simulation.guilds import GuildRegistry, GuildSystem
from app.simulation.hall_of_legends import HallOfLegendsSystem
from app.simulation.interventions import ObserverInterventionSystem
from app.simulation.magic import MagicRegistry, MagicSystem
from app.simulation.military import MilitarySystem, WarContext
from app.simulation.mana import ManaSystem
from app.simulation.narration import ChronicleNarrator
from app.simulation.ollama_client import LocalOllamaClient
from app.simulation.otherworld import OtherworldRegistry, OtherworldSystem
from app.simulation.progression import ProgressionSystem
from app.simulation.roads import RoadSystem
from app.simulation import city_management
from app.simulation.goals import GoalsSystem
from app.simulation.kingdoms import KingdomsSystem
from app.simulation.settlements import BuildingRegistry, SettlementSystem
from app.simulation.species import SpeciesRegistry, get_default_species_registry
from app.simulation.technology import TechnologyRegistry, TechnologySystem
from app.simulation.trade import TradeSystem
from app.simulation.wealth import WealthSystem
from app.simulation.world_gen import build_world_summary, generate_world
from app.simulation.world_management import WorldManagementService
from app.storage.database import utc_now_iso
from app.storage.repository import WorldRepository

TickExtensionHook = Callable[[int, List[TileData], List[CitizenData]], None]


def get_process_memory_mb() -> float:
    """Return current process resident set size (RSS) in MB without third-party dependencies."""
    if sys.platform == "win32":
        try:
            class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_int
            handle = kernel32.GetCurrentProcess()
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return round(counters.WorkingSetSize / (1024.0 * 1024.0), 1)
        except Exception:
            return 0.0
    return 0.0


def recommend_speed_and_tier(
    width: int, height: int, avg_tick_ms: float, living_count: int
) -> Tuple[int, str]:
    """Return conservative, measured hardware speed recommendation and tier label."""
    tiles_n = max(1, width * height)
    if tiles_n >= 65536:
        tier = "continental_256"
    elif tiles_n >= 16384:
        tier = "regional_128"
    else:
        tier = "standard_64"

    if avg_tick_ms > 0.0:
        sustainable = 1000.0 / avg_tick_ms
        if sustainable >= 80.0:
            rec = 50
        elif sustainable >= 35.0:
            rec = 25
        elif sustainable >= 14.0:
            rec = 10
        elif sustainable >= 6.0:
            rec = 5
        else:
            rec = 2
    else:
        # Pre-measurement default by world scale & population
        if tiles_n >= 65536:
            rec = 10 if living_count <= 500 else 5
        elif tiles_n >= 16384:
            rec = 25 if living_count <= 500 else 10
        else:
            rec = 50 if living_count <= 500 else 25
    return rec, tier


# Player-directed city building: saved incrementally and refreshed without reloading the client.
_CITY_ACTIONS = frozenset(
    {
        "place_building",
        "demolish_building",
        "repair_building",
        "prioritize_building",
        "assign_workers",
        "recruit_settlers",
        "rename_settlement",
        "set_auto_build",
        "place_walls",
        "train_soldiers",
        "command_army",
        "disband_army",
        "set_raids",
        "set_rivals",
        "offer_peace",
        "set_goal",
    }
)


class SimulationEngine:
    """Prometheus System Core coordinating active simulation state, Chronicle Mode, and persistence."""

    def __init__(
        self,
        repository: WorldRepository,
        species_registry: Optional[SpeciesRegistry] = None,
        progression_system: Optional[ProgressionSystem] = None,
        building_registry: Optional[BuildingRegistry] = None,
        guild_registry: Optional[GuildRegistry] = None,
        recipe_registry: Optional[RecipeRegistry] = None,
    ) -> None:
        self._repo = repository
        self._species_registry = species_registry or get_default_species_registry()
        self._progression = progression_system or ProgressionSystem()
        self._building_registry = building_registry or BuildingRegistry()
        self._guild_registry = guild_registry or GuildRegistry()
        self._recipe_registry = recipe_registry or RecipeRegistry()
        self._magic_registry = MagicRegistry()
        self._enchantment_registry = EnchantmentRegistry()
        self._technology_registry = TechnologyRegistry()
        self._magic_system = MagicSystem(self._magic_registry)
        self._enchantment_system = EnchantmentSystem(self._enchantment_registry)
        self._technology_system = TechnologySystem(self._technology_registry)
        self._wildlife_registry = WildlifeRegistry()
        self._monster_registry = MonsterRegistry()
        self._quest_registry = QuestRegistry()
        self._dungeon_registry = DungeonRegistry()
        self._disaster_registry = DisasterRegistry()
        self._fauna_system = FaunaEcologySystem(self._wildlife_registry, self._monster_registry)
        self._combat_system = CombatSystem(self._progression, self._magic_registry)
        self._adventurer_system = AdventurerSystem(self._quest_registry)
        self._dungeon_system = DungeonSystem(self._dungeon_registry)
        self._diplomacy_system = DiplomacyAndDisastersSystem(self._disaster_registry)
        self._conflict_system = CivilizationConflictSystem()
        self._military = MilitarySystem()
        self._kingdoms = KingdomsSystem(self._military)
        self._goals = GoalsSystem(self._kingdoms)
        self._road_system: Optional[RoadSystem] = None
        self._otherworld_registry = OtherworldRegistry()
        self._otherworld_system = OtherworldSystem(self._otherworld_registry)
        self._intervention_system = ObserverInterventionSystem(self._otherworld_system)
        self._hall_system = HallOfLegendsSystem(self._otherworld_registry)
        self._chronicle_narrator = ChronicleNarrator()
        self._ollama_client = LocalOllamaClient()
        self._world_mgmt = WorldManagementService(self._repo.db, self._repo)
        self._clock = SimulationClock(tick=0, running=False, speed=1)

        self._active_world: Optional[WorldMetadata] = None
        self._active_tiles: List[TileData] = []
        self._living_citizens: List[CitizenData] = []
        self._deceased_citizens: List[CitizenData] = []
        self._citizen_by_id: Dict[str, CitizenData] = {}
        self._active_events: List[WorldEvent] = []
        self._climate_history: List[ClimateHistoryPoint] = []
        self._population_history: List[PopulationHistoryPoint] = []
        self._notifications: List[SystemNotification] = []

        # v0.7 Arcana, Research & Magitech stores
        self._settlement_tech_records: Dict[str, List[SettlementTechRecord]] = {}
        self._research_projects: Dict[str, ResearchProjectData] = {}
        self._magitech_devices: Dict[str, MagitechDeviceData] = {}
        self._historical_discoveries: List[HistoricalDiscoveryRecord] = []
        self._dirty_projects: Set[str] = set()
        self._dirty_magitech: Set[str] = set()
        self._discoveries_dirty: bool = False

        # v0.8 Legends stores & dirty/deleted tracking
        self._wildlife: Dict[str, WildlifeEntityData] = {}
        self._monsters: Dict[str, MonsterEntityData] = {}
        self._parties: Dict[str, AdventurerPartyData] = {}
        self._quests: Dict[str, QuestData] = {}
        self._dungeon: Optional[DungeonData] = None
        self._expeditions: List[ExpeditionRecordData] = []
        self._combat_records: List[CombatRecordData] = []
        self._diplomacy: Dict[str, DiplomaticRelationData] = {}
        self._disasters: Dict[str, WorldDisasterData] = {}
        self._dirty_wildlife: Set[str] = set()
        self._deleted_wildlife: Set[str] = set()
        self._dirty_monsters: Set[str] = set()
        self._deleted_monsters: Set[str] = set()
        self._dirty_parties: Set[str] = set()
        self._deleted_parties: Set[str] = set()
        self._dirty_quests: Set[str] = set()
        self._deleted_quests: Set[str] = set()
        self._dungeon_dirty: bool = False
        self._dirty_expeditions: Set[str] = set()
        self._pending_combat_records: List[CombatRecordData] = []
        self._dirty_diplomacy: Set[str] = set()
        self._dirty_disasters: Set[str] = set()
        self._deleted_disasters: Set[str] = set()
        self._cached_threat_grid: List[int] = []
        self._legends_summary: LegendsSummary = LegendsSummary()

        # v0.9 Otherworld, Observer Interventions, Chronicles, Hall of Legends & Sanctuary Wards
        self._interventions: List[ObserverInterventionData] = []
        self._chronicles: List[ChronicleEntryData] = []
        self._hall_entries: List[HallOfLegendsEntryData] = []
        self._sanctuary_wards: Dict[str, SanctuaryWardData] = {}
        self._sanctuaries_dirty: bool = False
        self._otherworld_summary: OtherworldSummary = OtherworldSummary()

        # Dirty tracking for fast incremental SQLite autosaves
        self._dirty_tiles: Set[int] = set()
        self._dirty_citizens: Set[str] = set()
        self._pending_events: List[Tuple[int, str, str]] = []
        self._pending_notifications: List[Tuple[int, NotificationCategoryType, str, str, Optional[str]]] = []
        self._sim_hash_dirty: bool = False

        # Modular sub-engines
        self._climate_system: Optional[ClimateSystem] = None
        self._ecology_system: Optional[EcologySystem] = None
        self._freshwater_system: Optional[FreshwaterSystem] = None
        self._mana_system: Optional[ManaSystem] = None
        self._bloodlines_system: Optional[BloodlinesSystem] = None
        self._settlement_system: Optional[SettlementSystem] = None
        self._governance_system: Optional[GovernanceSystem] = None
        self._guild_system: Optional[GuildSystem] = None
        self._crafting_system: Optional[CraftingSystem] = None
        self._wealth_system: Optional[WealthSystem] = None
        self._economy_system: Optional[EconomySystem] = None
        self._trade_system: Optional[TradeSystem] = None
        self._citizen_system: Optional[CitizenSystem] = None

        self._tick_hooks: Dict[str, TickExtensionHook] = {}

        self._climate_telemetry: ClimateTelemetry = compute_climate_telemetry([], 64)
        self._population_summary: PopulationSummary = compute_population_summary([], [], False)
        self._civic_summary: CivicSummary = CivicSummary()
        self._economy_summary: EconomySummary = EconomySummary()
        self._arcana_summary: ArcanaSummary = ArcanaSummary()
        self._autosave = AutosaveStatus(
            interval_ticks=DEFAULT_AUTOSAVE_INTERVAL,
            seasonal_interval_ticks=SEASONAL_AUTOSAVE_TICKS,
            last_saved_tick=0,
            last_save_reason="GENESIS",
            dirty=False,
        )

        # Performance telemetry & hardware protection
        self._tick_ms_samples: Deque[float] = deque(maxlen=30)
        self._perf_warning: Optional[str] = None
        self._last_ws_broadcast: float = 0.0

        # v1.0.1 Monotonic revision counters for delta /map-frame-delta payloads
        self._rev_civic: int = 1
        self._rev_economy: int = 1
        self._rev_history: int = 1
        self._rev_events: int = 1
        self._rev_threat: int = 1

        # Chronicle Mode state
        self._chronicle_status = ChronicleStatus()
        self._chronicle_task: Optional[asyncio.Task[None]] = None
        self._chronicle_cancel: bool = False
        self._last_chronicle_summary: Optional[ChronicleSummary] = None

        self._subscribers: Set[asyncio.Queue[Dict[str, Any]]] = set()
        self._loop_task: Optional[asyncio.Task[None]] = None
        self._stop_event = asyncio.Event()
        self._state_event = asyncio.Event()

    @property
    def active_world_id(self) -> Optional[str]:
        return self._active_world.id if self._active_world else None

    @property
    def species_registry(self) -> SpeciesRegistry:
        return self._species_registry

    @property
    def progression(self) -> ProgressionSystem:
        return self._progression

    @property
    def bloodlines(self) -> Optional[BloodlinesSystem]:
        return self._bloodlines_system

    @property
    def settlements(self) -> Optional[SettlementSystem]:
        return self._settlement_system

    @property
    def governance(self) -> Optional[GovernanceSystem]:
        return self._governance_system

    @property
    def guilds(self) -> Optional[GuildSystem]:
        return self._guild_system

    @property
    def crafting(self) -> Optional[CraftingSystem]:
        return self._crafting_system

    @property
    def wealth(self) -> Optional[WealthSystem]:
        return self._wealth_system

    @property
    def economy(self) -> Optional[EconomySystem]:
        return self._economy_system

    @property
    def trade(self) -> Optional[TradeSystem]:
        return self._trade_system

    @property
    def magic(self) -> MagicSystem:
        return self._magic_system

    @property
    def enchanting(self) -> EnchantmentSystem:
        return self._enchantment_system

    @property
    def technology(self) -> TechnologySystem:
        return self._technology_system

    @property
    def mana(self) -> Optional[ManaSystem]:
        return self._mana_system

    @property
    def _active_citizens(self) -> List[CitizenData]:
        return self._living_citizens + self._deceased_citizens

    def register_tick_hook(self, name: str, hook: TickExtensionHook) -> None:
        self._tick_hooks[name] = hook

    def list_species(self, theme: Optional[WorldThemeType] = None) -> List[SpeciesConfig]:
        return self._species_registry.list_all(theme=theme)

    def get_registries(self) -> Dict[str, Any]:
        return {
            "ranks": self._progression.ranks,
            "skills": [s.model_dump() for s in self._progression.skills.values()],
            "classes": [c.model_dump() for c in self._progression.classes],
            "titles": [t.model_dump() for t in self._progression.titles.values()],
            "buildings": [b.model_dump() for b in self._building_registry.list_all()],
            "guild_types": [g.model_dump() for g in self._guild_registry.list_all()],
            "commodities": [c.model_dump() for c in self._recipe_registry.list_commodities()],
            "recipes": [r.model_dump() for r in self._recipe_registry.list_recipes()],
            "item_templates": [t.model_dump() for t in self._recipe_registry.list_item_templates()],
            "disciplines": [d.model_dump() for d in self._magic_registry.disciplines.values()],
            "spell_complexity_tiers": [t.model_dump() for t in self._magic_registry.complexity_tiers],
            "spells": [s.model_dump() for s in self._magic_registry.spells.values()],
            "unique_skills": [u.model_dump() for u in self._enchantment_registry.unique_skills.values()],
            "enchantments": [e.model_dump() for e in self._enchantment_registry.enchantments.values()],
            "technologies": [t.model_dump() for t in self._technology_registry.technologies.values()],
            "magitech_devices": [m.model_dump() for m in self._technology_registry.magitech_devices.values()],
            "wildlife": self._wildlife_registry.all(),
            "monsters": self._monster_registry.all(),
            "quests": self._quest_registry.all(),
            "labyrinth_floors": self._dungeon_registry.floors,
            "disasters": self._disaster_registry.all(),
            "otherworld_backgrounds": list(self._otherworld_registry.backgrounds.values()),
            "otherworld_traits": list(self._otherworld_registry.traits.values()),
        }

    def _compute_civic_summary(self) -> CivicSummary:
        if self._settlement_system is None or self._governance_system is None or self._guild_system is None:
            return CivicSummary()
        active_s = 0
        abandoned_s = 0
        tier_counts: Dict[str, int] = {}
        gov_counts: Dict[str, int] = {}
        food_res = 0
        water_res = 0
        harvested = 0
        for s in self._settlement_system.settlements.values():
            harvested += s.total_harvested
            if s.status == "abandoned":
                abandoned_s += 1
                continue
            active_s += 1
            tier_counts[s.tier] = tier_counts.get(s.tier, 0) + 1
            gov_counts[s.governance_type] = gov_counts.get(s.governance_type, 0) + 1
            food_res += s.reserves.food
            water_res += s.reserves.water

        settled_pop = sum(1 for c in self._living_citizens if c.home_settlement_id is not None)
        nomadic_pop = len(self._living_citizens) - settled_pop

        complete_b = sum(1 for b in self._settlement_system.buildings.values() if b.status in ("complete", "damaged"))
        under_b = sum(1 for b in self._settlement_system.buildings.values() if b.status == "under_construction")

        pol_counts: Dict[str, int] = {}
        active_pol = 0
        for p in self._governance_system.polities.values():
            if p.status == "active":
                active_pol += 1
                pol_counts[p.polity_type] = pol_counts.get(p.polity_type, 0) + 1

        active_g = sum(1 for g in self._guild_system.guilds.values() if g.member_count > 0)
        return CivicSummary(
            active_settlements=active_s,
            abandoned_settlements=abandoned_s,
            settled_population=settled_pop,
            nomadic_population=nomadic_pop,
            total_buildings=complete_b,
            under_construction=under_b,
            total_farms=len(self._settlement_system.farms),
            total_polities=active_pol,
            active_guilds=active_g,
            total_food_reserves=food_res,
            total_water_reserves=water_res,
            total_harvested=harvested,
            tier_counts=tier_counts,
            governance_counts=gov_counts,
            polity_type_counts=pol_counts,
        )

    def _compute_economy_summary(self) -> EconomySummary:
        if (
            self._settlement_system is None
            or self._crafting_system is None
            or self._wealth_system is None
            or self._economy_system is None
            or self._trade_system is None
        ):
            return EconomySummary()

        all_citizens = self._living_citizens + self._deceased_citizens
        caravan_copper = self._trade_system.total_caravan_copper()
        escrow_copper = sum(
            q.escrow_copper for q in self._quests.values() if q.status in ("open", "accepted")
        )
        party_copper = sum(
            p.loot_copper for p in self._parties.values() if p.status != "disbanded"
        )
        total_currency = self._wealth_system.total_currency_in_world(
            all_citizens,
            caravans_copper=caravan_copper,
            escrow_copper=escrow_copper,
            party_copper=party_copper,
        )
        ledger = self._settlement_system.ledger
        minted_total = max(ledger.currency_minted, total_currency + ledger.currency_retired)

        issuing = 0
        accepting = 0
        total_goods_crafted = 0
        for s in self._settlement_system.settlements.values():
            total_goods_crafted += sum(int(v) for v in s.production_counts.values())
            if s.status == "abandoned":
                continue
            if s.currency_issuing:
                issuing += 1
            if s.currency_accepted:
                accepting += 1

        active_markets = 0
        active_workshops = 0
        active_smelteries = 0
        active_smithies = 0
        for b in self._settlement_system.buildings.values():
            if b.status not in ("complete", "damaged"):
                continue
            if b.building_type == "marketplace":
                active_markets += 1
            elif b.building_type == "basic_workshop":
                active_workshops += 1
            elif b.building_type == "smeltery":
                active_smelteries += 1
            elif b.building_type == "smithy":
                active_smithies += 1

        rarity_counts: Dict[str, int] = {}
        for it in self._crafting_system.items.values():
            rarity_counts[it.rarity] = rarity_counts.get(it.rarity, 0) + 1

        active_routes = len(self._trade_system.routes)
        agreements = sum(1 for r in self._trade_system.routes.values() if r.agreement_active)
        active_caravans = sum(
            1 for cv in self._trade_system.caravans.values() if cv.status in ("outbound", "returning")
        )
        route_vol = sum(r.total_copper_volume for r in self._trade_system.routes.values())
        tx_vol = sum(
            tx.copper_amount
            for tx in self._economy_system.transactions
            if tx.kind in ("buy", "sell", "caravan")
        )

        unclaimed = [
            ue for ue in self._wealth_system.unclaimed_estates.values() if ue.status == "unclaimed"
        ]
        return EconomySummary(
            total_currency_copper=total_currency,
            currency_minted_total=minted_total,
            currency_retired_total=ledger.currency_retired,
            issuing_settlements=issuing,
            currency_accepting_settlements=accepting,
            active_markets=active_markets,
            active_workshops=active_workshops,
            active_smelteries=active_smelteries,
            active_smithies=active_smithies,
            active_trade_routes=active_routes,
            trade_agreements=agreements,
            active_caravans=active_caravans,
            total_items=len(self._crafting_system.items),
            rarity_counts=rarity_counts,
            total_trade_transactions=len(self._economy_system.transactions),
            total_trade_volume_copper=max(route_vol, tx_vol),
            total_goods_crafted=total_goods_crafted,
            unclaimed_estates_count=len(unclaimed),
            unclaimed_copper=sum(ue.copper_balance for ue in unclaimed),
        )

    def _compute_arcana_summary(self) -> ArcanaSummary:
        theme = self._active_world.world_theme if self._active_world else "high_fantasy_isekai"
        awakened_living = 0
        awakened_adults = 0
        living_adults = 0
        disc_counts: Dict[str, int] = {}
        total_spells_known = 0
        total_spells_cast = 0
        unique_count = 0

        for c in self._living_citizens:
            is_adult = c.life_stage in ("adulthood", "elderhood")
            if is_adult:
                living_adults += 1
            if c.magical_awakened:
                awakened_living += 1
                if is_adult:
                    awakened_adults += 1
                if c.primary_discipline:
                    disc_counts[c.primary_discipline] = disc_counts.get(c.primary_discipline, 0) + 1
            total_spells_known += len(c.known_spells)
            total_spells_cast += c.spells_cast_count
            unique_count += len(c.unique_skills_earned)
        for c in self._deceased_citizens:
            total_spells_cast += c.spells_cast_count

        enchanted_cnt = 0
        legendary_cnt = 0
        mythic_cnt = 0
        divine_cnt = 0
        heirloom_cnt = 0
        if self._crafting_system:
            for it in self._crafting_system.items.values():
                if it.enchantment_id:
                    enchanted_cnt += 1
                if it.rarity == "legendary":
                    legendary_cnt += 1
                elif it.rarity == "mythic":
                    mythic_cnt += 1
                elif it.rarity == "divine":
                    divine_cnt += 1
                if it.cultural_significance in ("cherished_heirloom", "historic_relic"):
                    heirloom_cnt += 1

        sci_techs: Set[str] = set()
        arc_techs: Set[str] = set()
        crystal_charge = 0.0
        if self._settlement_system:
            for s in self._settlement_system.settlements.values():
                if s.status != "abandoned":
                    crystal_charge += s.mana_crystal_charge
                    for tid in s.discovered_tech_ids:
                        tdef = self._technology_registry.technologies.get(tid)
                        if tdef:
                            if tdef.track == "scientific":
                                sci_techs.add(tid)
                            else:
                                arc_techs.add(tid)

        academies = (
            sum(
                1
                for b in self._settlement_system.buildings.values()
                if b.building_type == "arcane_academy" and b.status in ("complete", "damaged")
            )
            if self._settlement_system
            else 0
        )
        arcane_guilds = (
            sum(
                1
                for g in self._guild_system.guilds.values()
                if g.guild_type == "arcane_guild" and g.member_count > 0
            )
            if self._guild_system
            else 0
        )
        m_active = sum(1 for d in self._magitech_devices.values() if d.status == "active")
        m_dormant = sum(1 for d in self._magitech_devices.values() if d.status == "dormant")
        active_rp = sum(1 for p in self._research_projects.values() if p.status == "active")
        spells_disc = len({d.ref_id for d in self._historical_discoveries if d.kind == "spell"})
        lost_disc = sum(1 for d in self._historical_discoveries if not d.currently_preserved)

        if self._active_tiles:
            tot_cur = sum(t.mana_reserve if t.mana_reserve is not None else 0.0 for t in self._active_tiles)
            tot_max = sum(t.max_mana_reserve if t.max_mana_reserve is not None else 1.0 for t in self._active_tiles)
            mean_ratio = round(tot_cur / max(1.0, tot_max), 4)
        else:
            mean_ratio = 1.0

        return ArcanaSummary(
            world_theme=theme,
            awakened_living=awakened_living,
            awakened_adults=awakened_adults,
            living_adults=living_adults,
            awakening_rate_pct=round((awakened_adults / max(1, living_adults)) * 100.0, 1),
            discipline_counts=disc_counts,
            spells_discovered_count=spells_disc,
            total_spells_known=total_spells_known,
            total_spells_cast=total_spells_cast,
            unique_skills_count=unique_count,
            enchanted_items_count=enchanted_cnt,
            legendary_items_count=legendary_cnt,
            mythic_items_count=mythic_cnt,
            divine_items_count=divine_cnt,
            heirloom_items_count=heirloom_cnt,
            scientific_techs_discovered=len(sci_techs),
            arcane_techs_discovered=len(arc_techs),
            active_research_projects=active_rp,
            arcane_academies_count=academies,
            arcane_guilds_count=arcane_guilds,
            magitech_devices_active=m_active,
            magitech_devices_dormant=m_dormant,
            total_mana_crystal_charge=round(crystal_charge, 1),
            mean_tile_mana_reserve_ratio=mean_ratio,
            lost_discoveries_count=lost_disc,
        )

    def _compute_legends_summary(self) -> LegendsSummary:
        eco_init = bool(self._active_world.ecosystems_initialized) if self._active_world else False
        wl_alive = [w for w in self._wildlife.values() if w.status == "alive" and w.group_size > 0]
        mon_alive = [m for m in self._monsters.values() if m.status == "alive" and m.dungeon_id is None]
        mon_defeated = sum(1 for m in self._monsters.values() if m.status == "defeated")
        reg_adv = 0
        ret_adv = 0
        rank_counts: Dict[str, int] = {}
        for c in self._living_citizens:
            if c.adventurer_rank:
                if c.adventurer_retired:
                    ret_adv += 1
                else:
                    reg_adv += 1
                rank_counts[c.adventurer_rank] = rank_counts.get(c.adventurer_rank, 0) + 1
        active_parties = sum(1 for p in self._parties.values() if p.status != "disbanded")
        open_q = sum(1 for q in self._quests.values() if q.status == "open")
        active_q = sum(1 for q in self._quests.values() if q.status == "accepted")
        comp_q = sum(1 for q in self._quests.values() if q.status == "completed")
        escrow_copper = sum(q.escrow_copper for q in self._quests.values() if q.status in ("open", "accepted"))
        lab_disc = bool(self._dungeon and self._dungeon.discovered)
        lab_cleared = self._dungeon.deepest_floor_cleared if self._dungeon else 0
        lab_exps = self._dungeon.total_expeditions if self._dungeon else 0
        guards_def = (
            sum(1 for fl in self._dungeon.floors if fl.guardian_defeated) if self._dungeon else 0
        ) + sum(
            1 for m in self._monsters.values() if m.is_unique_guardian and m.dungeon_id is None and m.status == "defeated"
        )
        combat_cas = sum(len(cr.casualties) for cr in self._combat_records)
        divine_cnt = 0
        mythic_cnt = 0
        legendary_cnt = 0
        if self._crafting_system:
            for it in self._crafting_system.items.values():
                if it.rarity == "divine":
                    divine_cnt += 1
                elif it.rarity == "mythic":
                    mythic_cnt += 1
                elif it.rarity == "legendary":
                    legendary_cnt += 1
        active_dis = sum(1 for d in self._disasters.values() if d.status == "active")
        alliances = sum(1 for r in self._diplomacy.values() if r.state == "alliance")
        trade_pacts = sum(1 for r in self._diplomacy.values() if r.state == "trade_pact")
        disputes = sum(1 for r in self._diplomacy.values() if r.state in ("dispute", "defensive_skirmish"))
        return LegendsSummary(
            ecosystems_initialized=eco_init,
            wildlife_groups_alive=len(wl_alive),
            wildlife_individuals_total=sum(w.group_size for w in wl_alive),
            monsters_alive=len(mon_alive),
            monsters_defeated_total=mon_defeated,
            registered_adventurers=reg_adv,
            retired_adventurers=ret_adv,
            active_parties=active_parties,
            open_quests=open_q,
            active_quests=active_q,
            completed_quests=comp_q,
            total_escrow_copper=escrow_copper,
            labyrinth_discovered=lab_disc,
            labyrinth_deepest_cleared=lab_cleared,
            labyrinth_expeditions=lab_exps,
            guardians_defeated=guards_def,
            combat_encounters_total=len(self._combat_records),
            combat_casualties_total=combat_cas,
            divine_artifacts_count=divine_cnt,
            mythic_artifacts_count=mythic_cnt,
            legendary_artifacts_count=legendary_cnt,
            active_disasters=active_dis,
            diplomatic_alliances=alliances,
            diplomatic_trade_pacts=trade_pacts,
            diplomatic_disputes=disputes,
            adventurer_rank_counts=rank_counts,
        )

    def _partition_citizens(self, citizens: List[CitizenData]) -> None:
        living: List[CitizenData] = []
        deceased: List[CitizenData] = []
        by_id: Dict[str, CitizenData] = {}
        for c in citizens:
            cfg = self._species_registry.get(c.species_id)
            c.life_stage = compute_life_stage(c.age_days, cfg)
            by_id[c.id] = c
            if c.life_status == "alive":
                living.append(c)
            else:
                deceased.append(c)
        self._living_citizens = living
        self._deceased_citizens = deceased
        self._citizen_by_id = by_id

    def _ensure_sim_hash(self) -> str:
        if self._active_world is None:
            return ""
        if self._sim_hash_dirty or not self._active_world.simulation_hash:
            all_cit = self._living_citizens + self._deceased_citizens
            sim_hash = compute_simulation_hash(
                self._active_world.width,
                self._active_world.height,
                self._active_tiles,
                all_cit,
                settlements=list(self._settlement_system.settlements.values()) if self._settlement_system else None,
                buildings=list(self._settlement_system.buildings.values()) if self._settlement_system else None,
                farms=list(self._settlement_system.farms.values()) if self._settlement_system else None,
                polities=list(self._governance_system.polities.values()) if self._governance_system else None,
                guilds=list(self._guild_system.guilds.values()) if self._guild_system else None,
                items=list(self._crafting_system.items.values()) if self._crafting_system else None,
                trade_routes=list(self._trade_system.routes.values()) if self._trade_system else None,
                caravans=list(self._trade_system.caravans.values()) if self._trade_system else None,
                unclaimed_estates=list(self._wealth_system.unclaimed_estates.values()) if self._wealth_system else None,
                research_projects=list(self._research_projects.values()),
                magitech_devices=list(self._magitech_devices.values()),
                wildlife=list(self._wildlife.values()) if self._wildlife else None,
                monsters=list(self._monsters.values()) if self._monsters else None,
                parties=list(self._parties.values()) if self._parties else None,
                quests=list(self._quests.values()) if self._quests else None,
                dungeon=self._dungeon,
                diplomacy=list(self._diplomacy.values()) if self._diplomacy else None,
                disasters=list(self._disasters.values()) if self._disasters else None,
                armies=list(self._military.armies.values()) or None,
                rivalry=self._kingdoms.state if self._kingdoms.active else None,
            )
            self._active_world = self._active_world.model_copy(
                update={"simulation_hash": sim_hash}
            )
            self._sim_hash_dirty = False
        return self._active_world.simulation_hash

    def _get_performance_telemetry(self) -> PerformanceTelemetry:
        avg_ms = (
            sum(self._tick_ms_samples) / len(self._tick_ms_samples)
            if self._tick_ms_samples
            else 0.0
        )
        if avg_ms > 0.0:
            raw_max_tps = 1000.0 / avg_ms
            if self._chronicle_status.active:
                actual_tps = self._chronicle_status.actual_tps
            elif not self._clock.running:
                actual_tps = 0.0
            elif self._clock.speed >= MAX_SPEED_SENTINEL:
                actual_tps = raw_max_tps
            else:
                actual_tps = min(float(self._clock.speed), raw_max_tps)
        else:
            actual_tps = 0.0
        w = self._active_world.width if self._active_world else 64
        h = self._active_world.height if self._active_world else 64
        rec_speed, hw_tier = recommend_speed_and_tier(w, h, avg_ms, len(self._living_citizens))
        return PerformanceTelemetry(
            avg_tick_ms=round(avg_ms, 2),
            actual_tps=round(actual_tps, 1),
            target_speed=self._clock.speed,
            warning=self._perf_warning,
            living_count=len(self._living_citizens),
            archived_count=len(self._deceased_citizens),
            memory_mb=get_process_memory_mb(),
            world_width=w,
            world_height=h,
            recommended_max_speed=rec_speed,
            hardware_tier=hw_tier,
        )

    def _activate_systems(
        self,
        metadata: WorldMetadata,
        tiles: List[TileData],
        citizens: List[CitizenData],
        tick: int,
    ) -> None:
        self._climate_system = ClimateSystem(
            seed=metadata.seed, width=metadata.width, height=metadata.height
        )
        self._ecology_system = EcologySystem(seed=metadata.seed, height=metadata.height)
        self._freshwater_system = FreshwaterSystem(
            seed=metadata.seed, width=metadata.width, height=metadata.height
        )
        self._mana_system = ManaSystem(
            seed=metadata.seed, width=metadata.width, height=metadata.height
        )
        self._bloodlines_system = BloodlinesSystem(
            seed=metadata.seed,
            registry=self._species_registry,
            progression=self._progression,
        )
        self._settlement_system = SettlementSystem(
            seed=metadata.seed,
            width=metadata.width,
            height=metadata.height,
            species_registry=self._species_registry,
            progression=self._progression,
            bloodlines=self._bloodlines_system,
            building_registry=self._building_registry,
        )
        self._governance_system = GovernanceSystem(
            seed=metadata.seed,
            width=metadata.width,
            height=metadata.height,
            settlements=self._settlement_system,
            bloodlines=self._bloodlines_system,
            progression=self._progression,
        )
        self._guild_system = GuildSystem(
            seed=metadata.seed,
            settlements=self._settlement_system,
            bloodlines=self._bloodlines_system,
            progression=self._progression,
            registry=self._guild_registry,
        )
        self._crafting_system = CraftingSystem(
            seed=metadata.seed,
            settlements=self._settlement_system,
            progression=self._progression,
            registry=self._recipe_registry,
        )
        self._wealth_system = WealthSystem(
            settlements=self._settlement_system,
            bloodlines=self._bloodlines_system,
            guilds=self._guild_system,
            crafting=self._crafting_system,
        )
        self._economy_system = EconomySystem(
            seed=metadata.seed,
            height=metadata.height,
            settlements=self._settlement_system,
            governance=self._governance_system,
            guilds=self._guild_system,
            crafting=self._crafting_system,
            wealth=self._wealth_system,
            progression=self._progression,
        )
        self._trade_system = TradeSystem(
            seed=metadata.seed,
            width=metadata.width,
            height=metadata.height,
            species_registry=self._species_registry,
            settlements=self._settlement_system,
            economy=self._economy_system,
            wealth=self._wealth_system,
            crafting=self._crafting_system,
            progression=self._progression,
        )
        self._road_system = RoadSystem(metadata.width, metadata.height)
        self._trade_system.road_system = self._road_system
        self._citizen_system = CitizenSystem(
            seed=metadata.seed,
            width=metadata.width,
            height=metadata.height,
            registry=self._species_registry,
            progression=self._progression,
            bloodlines=self._bloodlines_system,
            settlements=self._settlement_system,
            governance=self._governance_system,
            guilds=self._guild_system,
            crafting=self._crafting_system,
            wealth=self._wealth_system,
            economy=self._economy_system,
            trade=self._trade_system,
            mana_system=self._mana_system,
            magic=self._magic_system,
            enchanting=self._enchantment_system,
            technology=self._technology_system,
            fauna=self._fauna_system,
            combat=self._combat_system,
        )

        # Hook physical caravan arrivals to local knowledge diffusion (zero global unlock)
        def _on_caravan_arrival(origin_s: SettlementData, dest_s: SettlementData, t_tick: int) -> None:
            if self._active_world is None or self._settlement_system is None:
                return
            dest_blds = self._settlement_system.buildings_by_settlement.get(dest_s.id, [])
            self._technology_system.diffuse_knowledge_via_trade(
                world_theme=self._active_world.world_theme,
                world_seed=self._active_world.seed,
                tick=t_tick,
                origin=origin_s,
                dest=dest_s,
                dest_buildings=dest_blds,
                settlement_tech_records=self._settlement_tech_records,
                dirty_settlements=self._settlement_system.dirty_settlements,
            )

        self._trade_system.on_trade_arrival = _on_caravan_arrival

        needs_v3_backfill = any(
            t.biome == "water" and t.water_kind == "land" for t in tiles
        ) or all(t.mana_concentration == 0.0 for t in tiles)
        if needs_v3_backfill:
            self._mana_system.populate_mana_field(tiles)
            self._freshwater_system.populate_freshwater(tiles)
        else:
            self._mana_system.sync_depleted_tiles(tiles)

        self._climate_system.apply_climate(tiles, tick)
        self._ecology_system.update_fertility_only(tiles)

        self._partition_citizens(citizens)
        rels, fams, mens = self._repo.get_bloodlines_state(metadata.id)
        self._bloodlines_system.reset_stores(rels, fams, mens, citizens)

        setts, blds, frms, pols, glds = self._repo.get_civic_state(metadata.id)
        reconciled_farms = self._settlement_system.reset_stores(setts, blds, frms, self._living_citizens)
        self._governance_system.reset_stores(pols)
        self._guild_system.reset_stores(glds)
        active_setts = [s for s in self._settlement_system.settlements.values() if s.status != "abandoned"]
        self._governance_system._rebuild_territory_cells(active_setts, tiles)

        items, routes, caravans, txs, estates = self._repo.get_economy_state(metadata.id)
        self._crafting_system.reset_stores(items)
        self._wealth_system.reset_stores(estates)
        self._economy_system.reset_stores(txs)
        self._trade_system.reset_stores(routes, caravans)

        techs_by_sid, r_projs, m_devs, h_discs = self._repo.get_arcana_state(metadata.id)
        self._settlement_tech_records = techs_by_sid
        self._research_projects = {p.id: p for p in r_projs}
        self._magitech_devices = {d.id: d for d in m_devs}
        self._historical_discoveries = h_discs
        self._dirty_projects.clear()
        self._dirty_magitech.clear()
        self._discoveries_dirty = False
        self._crafting_system._active_magitech_by_settlement = self._technology_system.active_magitech_map(self._magitech_devices)

        wl_l, mon_l, pt_l, q_l, dgn, exp_l, cr_l, dip_l, dis_l = self._repo.get_legends_state(metadata.id)
        self._wildlife = {w.id: w for w in wl_l}
        self._monsters = {m.id: m for m in mon_l}
        self._parties = {p.id: p for p in pt_l}
        self._quests = {q.id: q for q in q_l}
        self._dungeon = dgn
        self._expeditions = exp_l
        self._combat_records = cr_l
        self._diplomacy = {dr.id: dr for dr in dip_l}
        self._disasters = {ds.id: ds for ds in dis_l}
        if self._road_system is not None:
            self._road_system.load_state(self._repo.load_roads(metadata.id))
        self._conflict_system.load_state(self._repo.load_conflicts(metadata.id))
        self._military.load_state(self._repo.load_armies(metadata.id))
        self._kingdoms.load_state(self._repo.load_rivalry(metadata.id))
        self._goals.load_state(self._repo.load_goal(metadata.id))
        self._dirty_wildlife.clear()
        self._deleted_wildlife.clear()
        self._dirty_monsters.clear()
        self._deleted_monsters.clear()
        self._dirty_parties.clear()
        self._deleted_parties.clear()
        self._dirty_quests.clear()
        self._deleted_quests.clear()
        self._dungeon_dirty = False
        self._dirty_expeditions.clear()
        self._pending_combat_records.clear()
        self._dirty_diplomacy.clear()
        self._dirty_disasters.clear()
        self._deleted_disasters.clear()
        self._cached_threat_grid = self._fauna_system.compute_threat_grid(
            metadata.width,
            metadata.height,
            self._wildlife,
            self._monsters,
            list(self._disasters.values()),
        )
        self._rev_civic += 1
        self._rev_economy += 1
        self._rev_history += 1
        self._rev_events += 1
        self._rev_threat += 1

        # v0.9 Otherworld records (interventions, chronicles, Hall of Legends, sanctuary wards)
        iv_l, ch_l, hl_l, sw_d = self._repo.load_otherworld_records(metadata.id)
        self._interventions = iv_l
        self._chronicles = ch_l
        self._hall_entries = hl_l
        self._sanctuary_wards = sw_d
        self._sanctuaries_dirty = False
        self._otherworld_summary = self._compute_otherworld_summary()

        self._citizen_system.sync_next_soul_seq(citizens)
        self._citizen_system.spatial.rebuild((c.id, c.x, c.y) for c in self._living_citizens)

        self._dirty_tiles.clear()
        self._dirty_citizens.clear()
        self._pending_events.clear()
        self._pending_notifications.clear()
        self._tick_ms_samples.clear()
        self._perf_warning = None

        # v0.7.1: Non-destructive load-time reconciliation of invalid active partner references
        # (preserves historical relationships as 'widowed', genealogy, and death records).
        reconciled_widows = self._bloodlines_system.reconcile_dangling_partners(
            self._living_citizens, self._citizen_by_id, self._dirty_citizens
        )
        if reconciled_farms > 0 or reconciled_widows > 0:
            self._sim_hash_dirty = True

        self._climate_telemetry = compute_climate_telemetry(tiles, metadata.height)
        self._population_summary = compute_population_summary(
            self._living_citizens,
            self._deceased_citizens,
            metadata.awakened,
            active_families=len(self._bloodlines_system.families),
            total_births=self._bloodlines_system.total_births_count,
        )
        self._civic_summary = self._compute_civic_summary()
        self._economy_summary = self._compute_economy_summary()
        self._arcana_summary = self._compute_arcana_summary()
        self._legends_summary = self._compute_legends_summary()

        sim_hash = compute_simulation_hash(
            metadata.width,
            metadata.height,
            tiles,
            citizens,
            settlements=list(self._settlement_system.settlements.values()),
            buildings=list(self._settlement_system.buildings.values()),
            farms=list(self._settlement_system.farms.values()),
            polities=list(self._governance_system.polities.values()),
            guilds=list(self._guild_system.guilds.values()),
            items=list(self._crafting_system.items.values()),
            trade_routes=list(self._trade_system.routes.values()),
            caravans=list(self._trade_system.caravans.values()),
            unclaimed_estates=list(self._wealth_system.unclaimed_estates.values()),
            research_projects=list(self._research_projects.values()),
            magitech_devices=list(self._magitech_devices.values()),
            wildlife=list(self._wildlife.values()) if self._wildlife else None,
            monsters=list(self._monsters.values()) if self._monsters else None,
            parties=list(self._parties.values()) if self._parties else None,
            quests=list(self._quests.values()) if self._quests else None,
            dungeon=self._dungeon,
            diplomacy=list(self._diplomacy.values()) if self._diplomacy else None,
            disasters=list(self._disasters.values()) if self._disasters else None,
        )
        if needs_v3_backfill:
            self._repo.backfill_v3_tile_fields(metadata.id, tiles, sim_hash)
        self._active_world = metadata.model_copy(update={"simulation_hash": sim_hash})
        self._sim_hash_dirty = False

    async def start(self) -> None:
        if self._loop_task is not None and not self._loop_task.done():
            return
        self._stop_event.clear()

        saved_worlds = self._repo.list_worlds()
        if saved_worlds and self._active_world is None:
            latest = saved_worlds[0]
            loaded = self._repo.get_world(latest.id)
            if loaded is not None:
                metadata, tiles, events = loaded
                citizens = self._repo.get_citizens(metadata.id, self._progression)
                self._active_world = metadata
                self._active_tiles = tiles
                self._active_events = events
                self._clock.reset(tick=metadata.current_tick, running=False)
                self._activate_systems(metadata, tiles, citizens, metadata.current_tick)
                self._climate_history = self._repo.get_climate_history(metadata.id)
                self._population_history = self._repo.get_population_history(metadata.id)
                self._notifications = self._repo.get_notifications(metadata.id)
                if not self._climate_history:
                    snap = self._clock.snapshot()
                    self._climate_history = self._repo.record_climate_history(
                        world_id=metadata.id,
                        tick=snap.tick,
                        year=snap.year,
                        north_season=snap.north_season,
                        south_season=snap.south_season,
                        telemetry=self._climate_telemetry,
                    )
                self._autosave = AutosaveStatus(
                    interval_ticks=metadata.autosave_interval,
                    seasonal_interval_ticks=SEASONAL_AUTOSAVE_TICKS,
                    last_saved_tick=metadata.current_tick,
                    last_save_reason="LOAD",
                    dirty=False,
                )

        self._loop_task = asyncio.create_task(self._tick_loop(), name="prometheus-clock-loop")

    async def stop(self) -> None:
        self._clock.pause()
        if self._chronicle_task is not None and not self._chronicle_task.done():
            self._chronicle_cancel = True
            try:
                await asyncio.wait_for(self._chronicle_task, timeout=5.0)
            except Exception:
                self._chronicle_task.cancel()
            self._chronicle_task = None

        self._stop_event.set()
        self._state_event.set()
        if self._loop_task is not None:
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            self._loop_task = None

        if self._active_world is not None:
            self._flush_persistence(log_event=False, force_full=False)

    def _flush_persistence(
        self,
        log_event: bool = False,
        event_category: str = "SNAPSHOT",
        event_message: Optional[str] = None,
        force_full: bool = False,
    ) -> Optional[Tuple[WorldMetadata, List[WorldEvent]]]:
        if self._active_world is None:
            return None
        sim_hash = self._ensure_sim_hash()
        summary = build_world_summary(self._active_tiles)
        self._climate_telemetry = compute_climate_telemetry(
            self._active_tiles, self._active_world.height
        )

        if force_full:
            tiles_to_save = self._active_tiles
            citizens_to_save = self._living_citizens + self._deceased_citizens
            fams_to_save = list(self._bloodlines_system.families.values()) if self._bloodlines_system else []
            rels_to_save = list(self._bloodlines_system.relationships.values()) if self._bloodlines_system else []
            mens_to_save = list(self._bloodlines_system.mentorships.values()) if self._bloodlines_system else []
            setts_to_save = list(self._settlement_system.settlements.values()) if self._settlement_system else []
            blds_to_save = list(self._settlement_system.buildings.values()) if self._settlement_system else []
            frms_to_save = list(self._settlement_system.farms.values()) if self._settlement_system else []
            deleted_farms = list(self._settlement_system.deleted_farms) if self._settlement_system else []
            pols_to_save = list(self._governance_system.polities.values()) if self._governance_system else []
            glds_to_save = list(self._guild_system.guilds.values()) if self._guild_system else []
            items_to_save = list(self._crafting_system.items.values()) if self._crafting_system else []
            deleted_items = list(self._crafting_system.deleted_items) if self._crafting_system else []
            routes_to_save = list(self._trade_system.routes.values()) if self._trade_system else []
            caravans_to_save = list(self._trade_system.caravans.values()) if self._trade_system else []
            txs_to_save = list(self._economy_system.pending_transactions) if self._economy_system else []
            estates_to_save = list(self._wealth_system.unclaimed_estates.values()) if self._wealth_system else []
            tech_recs_to_save = self._settlement_tech_records
            projs_to_save = list(self._research_projects.values())
            magitech_to_save = list(self._magitech_devices.values())
            discs_to_save = list(self._historical_discoveries)
            wildlife_to_save = list(self._wildlife.values())
            deleted_wildlife = list(self._deleted_wildlife)
            monsters_to_save = list(self._monsters.values())
            deleted_monsters = list(self._deleted_monsters)
            parties_to_save = list(self._parties.values())
            deleted_parties = list(self._deleted_parties)
            quests_to_save = list(self._quests.values())
            deleted_quests = list(self._deleted_quests)
            dungeon_to_save = self._dungeon
            exps_to_save = list(self._expeditions)
            combat_to_save = list(self._combat_records)
            diplomacy_to_save = list(self._diplomacy.values())
            disasters_to_save = list(self._disasters.values())
            deleted_disasters = list(self._deleted_disasters)
        else:
            tiles_to_save = [self._active_tiles[i] for i in self._dirty_tiles if 0 <= i < len(self._active_tiles)]
            citizens_to_save = [
                self._citizen_by_id[cid] for cid in self._dirty_citizens if cid in self._citizen_by_id
            ]
            fams_to_save = (
                [self._bloodlines_system.families[fid] for fid in self._bloodlines_system.dirty_families if fid in self._bloodlines_system.families]
                if self._bloodlines_system
                else []
            )
            rels_to_save = (
                [self._bloodlines_system.relationships[k] for k in self._bloodlines_system.dirty_relationships if k in self._bloodlines_system.relationships]
                if self._bloodlines_system
                else []
            )
            mens_to_save = (
                [self._bloodlines_system.mentorships[k] for k in self._bloodlines_system.dirty_mentorships if k in self._bloodlines_system.mentorships]
                if self._bloodlines_system
                else []
            )
            setts_to_save = (
                [self._settlement_system.settlements[sid] for sid in self._settlement_system.dirty_settlements if sid in self._settlement_system.settlements]
                if self._settlement_system
                else []
            )
            blds_to_save = (
                [self._settlement_system.buildings[bid] for bid in self._settlement_system.dirty_buildings if bid in self._settlement_system.buildings]
                if self._settlement_system
                else []
            )
            frms_to_save = (
                [self._settlement_system.farms[fid] for fid in self._settlement_system.dirty_farms if fid in self._settlement_system.farms]
                if self._settlement_system
                else []
            )
            deleted_farms = list(self._settlement_system.deleted_farms) if self._settlement_system else []
            pols_to_save = (
                [self._governance_system.polities[pid] for pid in self._governance_system.dirty_polities if pid in self._governance_system.polities]
                if self._governance_system
                else []
            )
            glds_to_save = (
                [self._guild_system.guilds[gid] for gid in self._guild_system.dirty_guilds if gid in self._guild_system.guilds]
                if self._guild_system
                else []
            )
            items_to_save = (
                [self._crafting_system.items[iid] for iid in self._crafting_system.dirty_items if iid in self._crafting_system.items]
                if self._crafting_system
                else []
            )
            deleted_items = list(self._crafting_system.deleted_items) if self._crafting_system else []
            routes_to_save = (
                [self._trade_system.routes[rid] for rid in self._trade_system.dirty_routes if rid in self._trade_system.routes]
                if self._trade_system
                else []
            )
            caravans_to_save = (
                [self._trade_system.caravans[cid] for cid in self._trade_system.dirty_caravans if cid in self._trade_system.caravans]
                if self._trade_system
                else []
            )
            txs_to_save = list(self._economy_system.pending_transactions) if self._economy_system else []
            estates_to_save = (
                [self._wealth_system.unclaimed_estates[eid] for eid in self._wealth_system.dirty_estates if eid in self._wealth_system.unclaimed_estates]
                if self._wealth_system
                else []
            )
            tech_recs_to_save = (
                {sid: self._settlement_tech_records[sid] for sid in self._settlement_system.dirty_settlements if sid in self._settlement_tech_records}
                if self._settlement_system
                else {}
            )
            projs_to_save = [self._research_projects[pid] for pid in self._dirty_projects if pid in self._research_projects]
            magitech_to_save = [self._magitech_devices[mid] for mid in self._dirty_magitech if mid in self._magitech_devices]
            discs_to_save = list(self._historical_discoveries) if self._discoveries_dirty else []
            wildlife_to_save = [self._wildlife[wid] for wid in self._dirty_wildlife if wid in self._wildlife]
            deleted_wildlife = list(self._deleted_wildlife)
            monsters_to_save = [self._monsters[mid] for mid in self._dirty_monsters if mid in self._monsters]
            deleted_monsters = list(self._deleted_monsters)
            parties_to_save = [self._parties[pid] for pid in self._dirty_parties if pid in self._parties]
            deleted_parties = list(self._deleted_parties)
            quests_to_save = [self._quests[qid] for qid in self._dirty_quests if qid in self._quests]
            deleted_quests = list(self._deleted_quests)
            dungeon_to_save = self._dungeon if self._dungeon_dirty else None
            exps_to_save = [ex for ex in self._expeditions if ex.id in self._dirty_expeditions]
            combat_to_save = list(self._pending_combat_records)
            diplomacy_to_save = [self._diplomacy[did] for did in self._dirty_diplomacy if did in self._diplomacy]
            disasters_to_save = [self._disasters[did] for did in self._dirty_disasters if did in self._disasters]
            deleted_disasters = list(self._deleted_disasters)

        if self._pending_events:
            self._active_events = self._repo.add_events_with_ticks(
                self._active_world.id, self._pending_events
            )
            self._pending_events.clear()
        if self._pending_notifications:
            inserted_batch = self._repo.add_notifications_with_ticks(
                self._active_world.id, self._pending_notifications
            )
            self._pending_notifications.clear()
            if inserted_batch:
                self._notifications = (inserted_batch[::-1] + self._notifications)[:120]

        saved = self._repo.save_world_progress(
            self._active_world.id,
            self._clock.tick,
            tiles=tiles_to_save,
            citizens=citizens_to_save,
            families=fams_to_save,
            relationships=rels_to_save,
            mentorships=mens_to_save,
            settlements=setts_to_save,
            buildings=blds_to_save,
            farms=frms_to_save,
            deleted_farm_ids=deleted_farms,
            polities=pols_to_save,
            guilds=glds_to_save,
            items=items_to_save,
            deleted_item_ids=deleted_items,
            trade_routes=routes_to_save,
            caravans=caravans_to_save,
            market_transactions=txs_to_save,
            unclaimed_estates=estates_to_save,
            settlement_tech_records=tech_recs_to_save,
            research_projects=projs_to_save,
            magitech_devices=magitech_to_save,
            historical_discoveries=discs_to_save,
            wildlife=wildlife_to_save,
            deleted_wildlife_ids=deleted_wildlife,
            monsters=monsters_to_save,
            deleted_monster_ids=deleted_monsters,
            parties=parties_to_save,
            deleted_party_ids=deleted_parties,
            quests=quests_to_save,
            deleted_quest_ids=deleted_quests,
            dungeon=dungeon_to_save,
            expeditions=exps_to_save,
            combat_records=combat_to_save,
            diplomacy=diplomacy_to_save,
            disasters=disasters_to_save,
            deleted_disaster_ids=deleted_disasters,
            ecosystems_initialized=self._active_world.ecosystems_initialized,
            labyrinth_discovered=self._active_world.labyrinth_discovered,
            labyrinth_x=self._active_world.labyrinth_x,
            labyrinth_y=self._active_world.labyrinth_y,
            summary=summary,
            simulation_hash=sim_hash,
            log_event=log_event,
            event_category=event_category,
            event_message=event_message,
        )
        if saved is not None:
            self._active_world, self._active_events = saved
            self._dirty_tiles.clear()
            self._dirty_citizens.clear()
            if self._bloodlines_system:
                self._bloodlines_system.dirty_families.clear()
                self._bloodlines_system.dirty_relationships.clear()
                self._bloodlines_system.dirty_mentorships.clear()
            if self._settlement_system:
                self._settlement_system.dirty_settlements.clear()
                self._settlement_system.dirty_buildings.clear()
                self._settlement_system.dirty_farms.clear()
                self._settlement_system.deleted_farms.clear()
            if self._governance_system:
                self._governance_system.dirty_polities.clear()
            if self._guild_system:
                self._guild_system.dirty_guilds.clear()
            if self._crafting_system:
                self._crafting_system.dirty_items.clear()
                self._crafting_system.deleted_items.clear()
            if self._trade_system:
                self._trade_system.dirty_routes.clear()
                self._trade_system.dirty_caravans.clear()
            if self._economy_system:
                self._economy_system.pending_transactions.clear()
            if self._wealth_system:
                self._wealth_system.dirty_estates.clear()
            self._dirty_projects.clear()
            self._dirty_magitech.clear()
            self._discoveries_dirty = False
            self._dirty_wildlife.clear()
            self._deleted_wildlife.clear()
            self._dirty_monsters.clear()
            self._deleted_monsters.clear()
            self._dirty_parties.clear()
            self._deleted_parties.clear()
            self._dirty_quests.clear()
            self._deleted_quests.clear()
            self._dungeon_dirty = False
            self._dirty_expeditions.clear()
            self._pending_combat_records.clear()
            self._dirty_diplomacy.clear()
            self._dirty_disasters.clear()
            self._deleted_disasters.clear()
            if force_full or self._sanctuaries_dirty:
                self._repo.save_sanctuary_wards(
                    self._active_world.id, list(self._sanctuary_wards.values())
                )
                self._sanctuaries_dirty = False
            if self._road_system is not None:
                roads_to_save = (
                    list(self._road_system.roads.values())
                    if force_full
                    else [
                        self._road_system.roads[rid]
                        for rid in self._road_system.dirty_roads
                        if rid in self._road_system.roads
                    ]
                )
                if roads_to_save:
                    self._repo.save_roads(self._active_world.id, roads_to_save)
                self._road_system.dirty_roads.clear()
            conflicts_to_save = (
                list(self._conflict_system.conflicts.values())
                if force_full
                else [
                    self._conflict_system.conflicts[cid]
                    for cid in self._conflict_system.dirty_conflicts
                    if cid in self._conflict_system.conflicts
                ]
            )
            if conflicts_to_save:
                self._repo.save_conflicts(self._active_world.id, conflicts_to_save)
            self._conflict_system.dirty_conflicts.clear()
            self._repo.save_armies(
                self._active_world.id,
                [a for a in self._military.armies.values() if force_full or a.id in self._military.dirty],
                self._military.deleted,
            )
            self._military.dirty.clear()
            self._military.deleted.clear()
            if self._kingdoms.dirty or force_full:
                self._repo.save_rivalry(self._active_world.id, self._kingdoms.state)
                self._kingdoms.dirty = False
            if self._goals.dirty or force_full:
                self._repo.save_goal(self._active_world.id, self._goals.state)
                self._goals.dirty = False
            if force_full:
                self.refresh_hall_of_legends(persist=True)
        return saved

    def subscribe(self) -> asyncio.Queue[Dict[str, Any]]:
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=64)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    def _broadcast(self, payload: Dict[str, Any]) -> None:
        stale: List[asyncio.Queue[Dict[str, Any]]] = []
        for queue in list(self._subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                stale.append(queue)
        for q in stale:
            self._subscribers.discard(q)

    def _broadcast_clock(
        self,
        season_changed: bool = False,
        new_notifications: Optional[List[SystemNotification]] = None,
        force: bool = False,
    ) -> None:
        now = time.monotonic()
        if (
            not force
            and not season_changed
            and not new_notifications
            and self._clock.speed >= 25
            and (now - self._last_ws_broadcast) < 0.065
        ):
            return
        self._last_ws_broadcast = now
        self._broadcast(
            {
                "type": "clock_update",
                "world_id": self.active_world_id,
                "clock": self._clock.snapshot().model_dump(),
                "climate": self._climate_telemetry.model_dump(),
                "population": self._population_summary.model_dump(),
                "civic": self._civic_summary.model_dump(),
                "economy": self._economy_summary.model_dump(),
                "arcana": self._arcana_summary.model_dump(),
                "legends": self._legends_summary.model_dump(),
                "autosave": self._autosave.model_dump(),
                "performance": self._get_performance_telemetry().model_dump(),
                "chronicle": self._chronicle_status.model_dump(),
                "season_changed": season_changed,
                "new_notifications": [n.model_dump() for n in (new_notifications or [])[:6]],
            }
        )

    def _broadcast_world_changed(self) -> None:
        self._last_ws_broadcast = time.monotonic()
        self._broadcast(
            {
                "type": "world_changed",
                "world_id": self.active_world_id,
                "clock": self._clock.snapshot().model_dump(),
                "climate": self._climate_telemetry.model_dump(),
                "population": self._population_summary.model_dump(),
                "civic": self._civic_summary.model_dump(),
                "economy": self._economy_summary.model_dump(),
                "arcana": self._arcana_summary.model_dump(),
                "legends": self._legends_summary.model_dump(),
                "autosave": self._autosave.model_dump(),
                "performance": self._get_performance_telemetry().model_dump(),
                "chronicle": self._chronicle_status.model_dump(),
            }
        )

    async def _tick_loop(self) -> None:
        while not self._stop_event.is_set():
            if not self._clock.running or self._active_world is None or self._chronicle_status.active:
                self._state_event.clear()
                await self._state_event.wait()
                continue

            interval = self._clock.interval_seconds
            self._state_event.clear()
            t0 = time.monotonic()
            try:
                self._advance_single_tick(in_chronicle=False)
            except Exception as exc:
                # Never allow an unexpected tick error to permanently kill the background loop task
                self._clock.pause()
                self._perf_warning = (
                    f"Simulation paused after unexpected tick error at tick {self._clock.tick}: {exc}"
                )
                self._broadcast_clock(season_changed=False, force=True)
                await asyncio.sleep(0.05)
                continue

            if interval <= 0.0:
                await asyncio.sleep(0)
                continue

            elapsed = time.monotonic() - t0
            remaining = max(0.0, interval - elapsed)
            if remaining > 0.0:
                try:
                    await asyncio.wait_for(self._state_event.wait(), timeout=remaining)
                except asyncio.TimeoutError:
                    pass
            else:
                await asyncio.sleep(0)

    def _consolidate_notifications(
        self,
        raw: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        high_speed: bool,
    ) -> List[Tuple[NotificationCategoryType, str, str, Optional[str]]]:
        if not raw:
            return []
        if not high_speed and len(raw) <= 6:
            return raw

        priority_cats = {
            "GENERATIONAL_MILESTONE",
            "SETTLEMENT_FOUNDED",
            "SETTLEMENT_UPGRADED",
            "SETTLEMENT_ABANDONED",
            "POLITY_FORMED",
            "GUILD_FOUNDED",
            "CLASS_AWAKENING",
            "CURRENCY_ADOPTED",
            "MARKET_OPENED",
            "MASTERWORK_CRAFTED",
            "TRADE_ROUTE_ESTABLISHED",
            "MAGICAL_AWAKENING",
            "SPELL_DISCOVERED",
            "UNIQUE_SKILL_ACQUIRED",
            "ENCHANTMENT_COMPLETED",
            "TECHNOLOGY_DISCOVERED",
            "MAGITECH_DEVELOPED",
            "QUEST_COMPLETED",
            "PARTY_FORMED",
            "DUNGEON_DISCOVERED",
            "FLOOR_CLEARED",
            "GUARDIAN_DEFEATED",
            "ARTIFACT_ASCENDED",
            "DIPLOMATIC_TREATY",
            "DISASTER_EVENT",
        }
        kept: List[Tuple[NotificationCategoryType, str, str, Optional[str]]] = []
        counts: Dict[NotificationCategoryType, int] = {}
        samples: Dict[NotificationCategoryType, Tuple[str, str, Optional[str]]] = {}

        for cat, title, msg, cid in raw:
            if cat in priority_cats and len(kept) < 4:
                kept.append((cat, title, msg, cid))
            else:
                counts[cat] = counts.get(cat, 0) + 1
                if cat not in samples:
                    samples[cat] = (title, msg, cid)

        for cat, cnt in counts.items():
            title, msg, cid = samples[cat]
            if cnt == 1:
                kept.append((cat, title, msg, cid))
            else:
                label = cat.replace("_", " ").title()
                kept.append((cat, f"{label} (×{cnt})", f"{cnt} events: {label} (including: {msg})", cid))
        return kept[:8]

    def _advance_single_tick(
        self,
        in_chronicle: bool = False,
        chronicle_stats: Optional[Dict[str, Any]] = None,
    ) -> ClockState:
        t_start = time.perf_counter()
        clock_state = self._clock.step(1)
        season_changed = False
        inserted_notifications: List[SystemNotification] = []

        if (
            self._active_world is not None
            and self._climate_system
            and self._ecology_system
            and self._freshwater_system
            and self._citizen_system
            and self._bloodlines_system
            and self._settlement_system
            and self._governance_system
            and self._guild_system
        ):
            # 1. Environmental engines (including O(D) depleted tile mana replenishment)
            # On 64x64 worlds (<=4096 tiles), execute every tick identically to v0.9.0.
            # On larger 128x128 / 256x256 worlds, update smooth sinusoidal climate every 5 ticks
            # and on season boundaries to avoid 65k-tile redundant per-tick sweeps.
            is_large_world = len(self._active_tiles) > 4096
            is_season_boundary_early = clock_state.tick > 0 and clock_state.tick % DAYS_PER_SEASON == 0
            if (not is_large_world) or clock_state.tick <= 1 or is_season_boundary_early or (clock_state.tick % 5 == 0):
                self._climate_system.apply_climate(self._active_tiles, clock_state.tick)
            self._ecology_system.step_ecology(
                self._active_tiles, clock_state.tick, dirty_tiles=self._dirty_tiles
            )
            self._freshwater_system.step_freshwater(
                self._active_tiles, clock_state.tick, dirty_tiles=self._dirty_tiles
            )
            if self._mana_system is not None:
                self._mana_system.step_tile_mana_regeneration(
                    self._active_tiles, self._dirty_tiles
                )
            if self._active_world.ecosystems_initialized:
                self._fauna_system.step_fauna(
                    tick=clock_state.tick,
                    world_id=self._active_world.id,
                    seed=self._active_world.seed,
                    world_theme=self._active_world.world_theme,
                    tiles=self._active_tiles,
                    width=self._active_world.width,
                    height=self._active_world.height,
                    settlements=self._settlement_system.settlements,
                    wildlife_by_id=self._wildlife,
                    monsters_by_id=self._monsters,
                    deleted_wildlife=self._deleted_wildlife,
                    deleted_monsters=self._deleted_monsters,
                    dirty_tiles=self._dirty_tiles,
                    dirty_wildlife=self._dirty_wildlife,
                    dirty_monsters=self._dirty_monsters,
                    ledger=self._settlement_system.ledger,
                    mana_system=self._mana_system,
                    active_disasters=list(self._disasters.values()),
                    sanctuary_wards=list(self._sanctuary_wards.values()),
                )
                if clock_state.tick % 5 == 0 and (not in_chronicle or (clock_state.tick % DAYS_PER_SEASON == 0)):
                    self._cached_threat_grid = self._fauna_system.compute_threat_grid(
                        self._active_world.width,
                        self._active_world.height,
                        self._wildlife,
                        self._monsters,
                        list(self._disasters.values()),
                    )
                    self._legends_summary = self._compute_legends_summary()
                    self._rev_threat += 1

            # 2. Autonomous Citizen + Bloodlines + Progression + Settlement + Arcana Engine (living souls only)
            citizen_events: List[Tuple[str, str]] = []
            raw_notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]] = []
            newborns: List[CitizenData] = []
            newly_deceased: List[CitizenData] = []

            prev_disc_len = len(self._historical_discoveries)
            active_research_sids = {
                p.settlement_id for p in self._research_projects.values() if p.status == "active"
            }

            self._settlement_system.breached_tiles = self._military.breached_tiles()
            if self._living_citizens:
                citizen_events, raw_notifications, newborns, newly_deceased = (
                    self._citizen_system.step_citizens(
                        living_citizens=self._living_citizens,
                        citizen_by_id=self._citizen_by_id,
                        tiles=self._active_tiles,
                        tick=clock_state.tick,
                        world_id=self._active_world.id,
                        year=clock_state.year,
                        dirty_tiles=self._dirty_tiles,
                        dirty_citizens=self._dirty_citizens,
                        chronicle_stats=chronicle_stats,
                        world_theme=self._active_world.world_theme,
                        historical_discoveries=self._historical_discoveries,
                        active_research_settlement_ids=active_research_sids,
                        wildlife_by_id=self._wildlife if self._active_world.ecosystems_initialized else None,
                        deleted_wildlife=self._deleted_wildlife,
                        dirty_wildlife=self._dirty_wildlife,
                        combat_records_out=self._pending_combat_records,
                    )
                )
                if self._pending_combat_records:
                    existing_ids = {r.id for r in self._combat_records}
                    new_crs = [r for r in self._pending_combat_records if r.id not in existing_ids]
                    if new_crs:
                        self._combat_records = (new_crs[::-1] + self._combat_records)[:150]

            if newborns:
                self._living_citizens.extend(newborns)
                for nb in newborns:
                    self._citizen_by_id[nb.id] = nb
                    if nb.home_settlement_id and nb.home_settlement_id in self._settlement_system.residents_by_settlement:
                        self._settlement_system.residents_by_settlement[nb.home_settlement_id].append(nb)
                    # v0.9: Rare organic Reincarnated soul roll on High Fantasy births when otherworld_enabled=True
                    if self._active_world.otherworld_enabled:
                        self._otherworld_system.maybe_mark_reincarnated_birth(
                            child=nb,
                            tick=clock_state.tick,
                            seed=self._active_world.seed,
                            world_theme=self._active_world.world_theme,
                            otherworld_enabled=self._active_world.otherworld_enabled,
                            living_citizens=self._living_citizens,
                            progression=self._progression,
                            notifications=raw_notifications,
                            global_events=citizen_events,
                        )

            if newly_deceased:
                dead_ids = {d.id for d in newly_deceased}
                self._living_citizens = [c for c in self._living_citizens if c.id not in dead_ids]
                self._deceased_citizens.extend(newly_deceased)
                for d in newly_deceased:
                    if d.home_settlement_id and d.home_settlement_id in self._settlement_system.residents_by_settlement:
                        self._settlement_system.residents_by_settlement[d.home_settlement_id] = [
                            r
                            for r in self._settlement_system.residents_by_settlement[d.home_settlement_id]
                            if r.id != d.id
                        ]
                        self._settlement_system.dirty_settlements.add(d.home_settlement_id)

            # 3b. v0.8 Legends: Adventurer registrations, escrowed quests, physical parties, Labyrinth, diplomacy & disasters
            if self._active_world.awakened and self._living_citizens and self._active_world.ecosystems_initialized:
                if self._dungeon is not None and not self._dungeon.discovered:
                    if self._dungeon_system.check_discovery(
                        tick=clock_state.tick,
                        dungeon=self._dungeon,
                        living_citizens=self._living_citizens,
                        progression=self._progression,
                        dirty_citizens=self._dirty_citizens,
                        notifications=raw_notifications,
                        global_events=citizen_events,
                    ):
                        self._active_world = self._active_world.model_copy(
                            update={"labyrinth_discovered": True}
                        )
                        self._dungeon_dirty = True

                if self._dungeon is not None and self._dungeon.discovered:
                    if self._dungeon_system.step_dormancy_replenishment(
                        tick=clock_state.tick,
                        dungeon=self._dungeon,
                        tiles=self._active_tiles,
                        width=self._active_world.width,
                        mana_system=self._mana_system,
                        ledger=self._settlement_system.ledger,
                        dirty_tiles=self._dirty_tiles,
                    ):
                        self._dungeon_dirty = True

                self._adventurer_system.evaluate_registrations_and_retirements(
                    tick=clock_state.tick,
                    world_theme=self._active_world.world_theme,
                    living_citizens=self._living_citizens,
                    settlements=self._settlement_system,
                    guilds=self._guild_system,
                    crafting=self._crafting_system,
                    progression=self._progression,
                    dirty_citizens=self._dirty_citizens,
                    notifications=raw_notifications,
                )
                self._adventurer_system.generate_and_expire_quests(
                    tick=clock_state.tick,
                    world_id=self._active_world.id,
                    seed=self._active_world.seed,
                    world_theme=self._active_world.world_theme,
                    settlements=self._settlement_system,
                    guilds=self._guild_system,
                    wildlife_by_id=self._wildlife,
                    monsters_by_id=self._monsters,
                    caravans_by_id=self._trade_system.caravans if self._trade_system else {},
                    research_projects=self._research_projects,
                    dungeon=self._dungeon,
                    quests_by_id=self._quests,
                    dirty_quests=self._dirty_quests,
                    deleted_quests=self._deleted_quests,
                    ledger=self._settlement_system.ledger,
                    transactions_out=self._economy_system.pending_transactions if self._economy_system else [],
                    unclaimed_estates=self._wealth_system.unclaimed_estates if self._wealth_system else None,
                )
                fallen_adv = self._adventurer_system.form_and_step_parties(
                    tick=clock_state.tick,
                    world_id=self._active_world.id,
                    seed=self._active_world.seed,
                    world_theme=self._active_world.world_theme,
                    tiles=self._active_tiles,
                    width=self._active_world.width,
                    height=self._active_world.height,
                    living_citizens=self._living_citizens,
                    citizen_by_id=self._citizen_by_id,
                    settlements=self._settlement_system,
                    bloodlines=self._bloodlines_system,
                    guilds=self._guild_system,
                    crafting=self._crafting_system,
                    wealth=self._wealth_system,
                    progression=self._progression,
                    fauna=self._fauna_system,
                    combat=self._combat_system,
                    wildlife_by_id=self._wildlife,
                    deleted_wildlife=self._deleted_wildlife,
                    dirty_wildlife=self._dirty_wildlife,
                    monsters_by_id=self._monsters,
                    dirty_monsters=self._dirty_monsters,
                    parties_by_id=self._parties,
                    dirty_parties=self._dirty_parties,
                    deleted_parties=self._deleted_parties,
                    quests_by_id=self._quests,
                    dirty_quests=self._dirty_quests,
                    dirty_citizens=self._dirty_citizens,
                    dirty_tiles=self._dirty_tiles,
                    notifications=raw_notifications,
                    global_events=citizen_events,
                    combat_records_out=self._pending_combat_records,
                    transactions_out=self._economy_system.pending_transactions if self._economy_system else [],
                    ledger=self._settlement_system.ledger,
                    chronicle_stats=chronicle_stats,
                    on_dungeon_delve=getattr(self, "_handle_party_dungeon_delve", None),
                )
                if fallen_adv:
                    f_ids = {d.id for d in fallen_adv}
                    self._living_citizens = [c for c in self._living_citizens if c.id not in f_ids]
                    self._deceased_citizens.extend(fallen_adv)
                    for d in fallen_adv:
                        self._citizen_system.spatial.remove(d.id)
                        if d.home_settlement_id and d.home_settlement_id in self._settlement_system.residents_by_settlement:
                            self._settlement_system.residents_by_settlement[d.home_settlement_id] = [
                                r
                                for r in self._settlement_system.residents_by_settlement[d.home_settlement_id]
                                if r.id != d.id
                            ]
                            self._settlement_system.dirty_settlements.add(d.home_settlement_id)
                if self._pending_combat_records:
                    existing_ids = {r.id for r in self._combat_records}
                    new_crs = [r for r in self._pending_combat_records if r.id not in existing_ids]
                    if new_crs:
                        self._combat_records = (new_crs[::-1] + self._combat_records)[:150]

                self._diplomacy_system.step_diplomacy(
                    tick=clock_state.tick,
                    world_id=self._active_world.id,
                    seed=self._active_world.seed,
                    polities=self._governance_system.polities,
                    settlements=self._settlement_system.settlements,
                    trade_routes=self._trade_system.routes if self._trade_system else {},
                    diplomacy_by_id=self._diplomacy,
                    dirty_diplomacy=self._dirty_diplomacy,
                    notifications=raw_notifications,
                    global_events=citizen_events,
                    chronicle_stats=chronicle_stats,
                )
                # Phase E (v1.1): Physical road network construction, labor & maintenance
                if self._road_system is not None:
                    prev_road_dirty = len(self._road_system.dirty_roads)
                    self._road_system.step(
                        tick=clock_state.tick,
                        world_id=self._active_world.id,
                        tiles=self._active_tiles,
                        settlements=self._settlement_system.settlements,
                        residents_by_settlement=self._settlement_system.residents_by_settlement,
                        trade_routes=self._trade_system.routes if self._trade_system else {},
                        ledger=self._settlement_system.ledger,
                        dirty_settlements=self._settlement_system.dirty_settlements,
                        notifications=raw_notifications,
                        global_events=citizen_events,
                    )
                    if len(self._road_system.dirty_roads) > prev_road_dirty:
                        self._rev_civic += 1

                # Phase E (v1.1): Abstract civilization conflicts with full inheritance & territory conservation
                def _rebuild_territory() -> None:
                    active_s = [s for s in self._settlement_system.settlements.values() if s.status != "abandoned"]
                    self._governance_system._rebuild_territory_cells(active_s, self._active_tiles)
                    self._rev_civic += 1

                prev_cf_dirty = len(self._conflict_system.dirty_conflicts)
                self._conflict_system.step(
                    tick=clock_state.tick,
                    world_id=self._active_world.id,
                    seed=self._active_world.seed,
                    polities=self._governance_system.polities,
                    settlements=self._settlement_system.settlements,
                    residents_by_settlement=self._settlement_system.residents_by_settlement,
                    diplomacy_by_id=self._diplomacy,
                    dirty_diplomacy=self._dirty_diplomacy,
                    dirty_settlements=self._settlement_system.dirty_settlements,
                    dirty_polities=self._governance_system.dirty_polities,
                    dirty_citizens=self._dirty_citizens,
                    on_citizen_casualty=lambda victim, cause: self._bury_fallen(
                        victim, cause, raw_notifications, citizen_events
                    ),
                    rebuild_territory_cb=_rebuild_territory,
                    notifications=raw_notifications,
                    global_events=citizen_events,
                    battles=self._battles() if self._kingdoms.active else None,
                )
                if len(self._conflict_system.dirty_conflicts) > prev_cf_dirty:
                    self._rev_civic += 1
                self._diplomacy_system.step_disasters(
                    tick=clock_state.tick,
                    world_id=self._active_world.id,
                    seed=self._active_world.seed,
                    world_theme=self._active_world.world_theme,
                    tiles=self._active_tiles,
                    width=self._active_world.width,
                    height=self._active_world.height,
                    settlements=self._settlement_system.settlements,
                    buildings=self._settlement_system.buildings,
                    disasters_by_id=self._disasters,
                    dirty_disasters=self._dirty_disasters,
                    deleted_disasters=self._deleted_disasters,
                    dirty_tiles=self._dirty_tiles,
                    dirty_buildings=self._settlement_system.dirty_buildings,
                    notifications=raw_notifications,
                    global_events=citizen_events,
                    chronicle_stats=chronicle_stats,
                )
                self._legends_summary = self._compute_legends_summary()

            # 3d. v1.1 Armies, raids and sieges (nothing to do unless the player raised some)
            if self._active_world.awakened and self._living_citizens:
                known_records = len(self._pending_combat_records)
                war = self._war_context(raw_notifications, citizen_events)
                if self._kingdoms.step(war, self._city_blocked_tiles):
                    self._rev_civic += 1
                if self._military.step(war):
                    self._rev_civic += 1
                self._goals.step(war)
                if len(self._pending_combat_records) > known_records:
                    self._combat_records = (self._pending_combat_records[known_records:][::-1] + self._combat_records)[:150]

            # 3c. v0.9 Otherworld: Rare Summoned/Transmigrated arrivals & Sanctuary Ward expiry
            if self._active_world.awakened and self._living_citizens:
                if self._sanctuary_wards:
                    expired_w = [wid for wid, w in self._sanctuary_wards.items() if clock_state.tick >= w.expires_tick]
                    for wid in expired_w:
                        self._sanctuary_wards.pop(wid, None)
                        self._sanctuaries_dirty = True
                if self._active_world.otherworld_enabled or any(c.origin_kind != "native" for c in self._living_citizens):
                    new_ow = self._otherworld_system.step_otherworld_arrivals(
                        tick=clock_state.tick,
                        world_id=self._active_world.id,
                        seed=self._active_world.seed,
                        world_theme=self._active_world.world_theme,
                        otherworld_enabled=self._active_world.otherworld_enabled,
                        tiles=self._active_tiles,
                        width=self._active_world.width,
                        height=self._active_world.height,
                        living_citizens=self._living_citizens,
                        deceased_citizens=self._deceased_citizens,
                        settlements=self._settlement_system.settlements,
                        species_registry=self._species_registry,
                        progression=self._progression,
                        dirty_citizens=self._dirty_citizens,
                        notifications=raw_notifications,
                        global_events=citizen_events,
                    )
                    if new_ow is not None:
                        self._living_citizens.append(new_ow)
                        self._citizen_by_id[new_ow.id] = new_ow
                        self._citizen_system.spatial.add(new_ow.id, new_ow.x, new_ow.y)
                        self._dirty_citizens.add(new_ow.id)
                if not in_chronicle or (clock_state.tick % DAYS_PER_SEASON == 0):
                    self._otherworld_summary = self._compute_otherworld_summary()

            # 3. Staggered v0.5-v0.7 Civic, Economic, Arcana & Research Macro-Systems
            if self._active_world.awakened and self._living_citizens:
                active_mgt_map = self._technology_system.active_magitech_map(self._magitech_devices)
                if self._crafting_system is not None:
                    self._crafting_system._active_magitech_by_settlement = active_mgt_map

                if clock_state.tick % 5 == 0 and self._settlement_system.settlements:
                    step_farms(
                        self._settlement_system.farms,
                        self._settlement_system.settlements,
                        self._settlement_system.buildings_by_settlement,
                        self._active_tiles,
                        self._active_world.width,
                        self._active_world.height,
                        clock_state.tick,
                        self._settlement_system.dirty_farms,
                        self._settlement_system.dirty_settlements,
                        active_magitech_by_settlement=active_mgt_map,
                    )
                    shortages = step_wells_and_spoilage(
                        self._settlement_system.settlements,
                        self._settlement_system.buildings_by_settlement,
                        self._active_tiles,
                        self._active_world.width,
                        clock_state.tick,
                        self._settlement_system.dirty_settlements,
                        self._settlement_system.ledger,
                        active_magitech_by_settlement=active_mgt_map,
                    )
                    if chronicle_stats is not None and shortages > 0:
                        chronicle_stats["shortage_events"] += shortages

                if clock_state.tick % 15 == 0:
                    self._settlement_system.evaluate_founding(
                        self._active_world.id,
                        self._living_citizens,
                        self._citizen_by_id,
                        self._citizen_system.spatial,
                        self._active_tiles,
                        clock_state.tick,
                        clock_state.year,
                        raw_notifications,
                        citizen_events,
                        self._dirty_citizens,
                        chronicle_stats,
                    )
                    self._settlement_system.evaluate_residency_and_migration(
                        self._living_citizens,
                        self._citizen_by_id,
                        clock_state.tick,
                        self._dirty_citizens,
                        chronicle_stats,
                    )
                    self._settlement_system.plan_settlement_construction(
                        self._active_tiles,
                        clock_state.tick,
                        world_theme=self._active_world.world_theme,
                    )
                    if self._economy_system and self._settlement_system.settlements:
                        self._economy_system.step_prices(
                            self._active_tiles, self._active_world.width, clock_state.tick
                        )
                    if self._settlement_system.settlements and self._mana_system is not None:
                        new_t, new_m = self._technology_system.step_research_and_magitech(
                            world_id=self._active_world.id,
                            world_theme=self._active_world.world_theme,
                            world_seed=self._active_world.seed,
                            tick=clock_state.tick,
                            settlements=self._settlement_system.settlements,
                            buildings_by_settlement=self._settlement_system.buildings_by_settlement,
                            residents_by_settlement=self._settlement_system.residents_by_settlement,
                            tiles=self._active_tiles,
                            width=self._active_world.width,
                            research_projects=self._research_projects,
                            settlement_tech_records=self._settlement_tech_records,
                            magitech_devices=self._magitech_devices,
                            historical_discoveries=self._historical_discoveries,
                            mana_system=self._mana_system,
                            progression=self._progression,
                            notifications=raw_notifications,
                            dirty_settlements=self._settlement_system.dirty_settlements,
                            dirty_citizens=self._dirty_citizens,
                            dirty_projects=self._dirty_projects,
                            dirty_magitech=self._dirty_magitech,
                            dirty_tiles=self._dirty_tiles,
                            ledger=self._settlement_system.ledger,
                        )
                        if chronicle_stats is not None:
                            chronicle_stats["technologies_discovered"] = chronicle_stats.get("technologies_discovered", 0) + new_t
                            chronicle_stats["magitech_devices_built"] = chronicle_stats.get("magitech_devices_built", 0) + new_m

                if clock_state.tick % 30 == 0:
                    # v0.7: Organic Magical Awakening & Unique Skills evaluation (strictly High Fantasy only)
                    new_aw = self._magic_system.evaluate_awakening(
                        world_theme=self._active_world.world_theme,
                        world_seed=self._active_world.seed,
                        tick=clock_state.tick,
                        living_citizens=self._living_citizens,
                        tiles=self._active_tiles,
                        width=self._active_world.width,
                        settlements=self._settlement_system.settlements,
                        buildings_by_settlement=self._settlement_system.buildings_by_settlement,
                        guilds=self._guild_system.guilds,
                        progression=self._progression,
                        notifications=raw_notifications,
                        dirty_citizens=self._dirty_citizens,
                    )
                    m_counts = {
                        c.id: self._bloodlines_system.mentor_session_count(c.id)
                        for c in self._living_citizens
                    }
                    new_uq = self._enchantment_system.evaluate_unique_skills(
                        world_id=self._active_world.id,
                        world_theme=self._active_world.world_theme,
                        tick=clock_state.tick,
                        living_citizens=self._living_citizens,
                        items=self._crafting_system.items if self._crafting_system else {},
                        mentorship_counts=m_counts,
                        historical_discoveries=self._historical_discoveries,
                        progression=self._progression,
                        notifications=raw_notifications,
                        dirty_citizens=self._dirty_citizens,
                    )
                    self._technology_system.refresh_knowledge_preservation(
                        self._settlement_system.settlements,
                        self._living_citizens,
                        self._historical_discoveries,
                    )
                    if chronicle_stats is not None:
                        chronicle_stats["magical_awakenings"] = chronicle_stats.get("magical_awakenings", 0) + new_aw
                        chronicle_stats["unique_skills_earned"] = chronicle_stats.get("unique_skills_earned", 0) + new_uq

                if clock_state.tick % 30 == 0 and self._settlement_system.settlements:
                    self._governance_system.step_governance(
                        self._citizen_by_id,
                        clock_state.tick,
                        raw_notifications,
                        citizen_events,
                        self._dirty_citizens,
                        chronicle_stats,
                    )
                    self._governance_system.step_polities_and_territory(
                        self._active_world.id,
                        self._active_tiles,
                        clock_state.tick,
                        raw_notifications,
                        citizen_events,
                        chronicle_stats,
                    )
                    self._guild_system.step_guilds_and_knowledge(
                        self._active_world.id,
                        self._citizen_by_id,
                        clock_state.tick,
                        raw_notifications,
                        citizen_events,
                        self._dirty_citizens,
                        chronicle_stats,
                        world_theme=self._active_world.world_theme,
                    )
                    if self._economy_system:
                        self._economy_system.step_currency_and_minting(
                            self._active_world.id,
                            clock_state.tick,
                            raw_notifications,
                            citizen_events,
                            ledger=self._settlement_system.ledger,
                            chronicle_stats=chronicle_stats,
                        )
                        self._economy_system.step_guild_economics(
                            self._citizen_by_id,
                            clock_state.tick,
                            self._dirty_citizens,
                            raw_notifications,
                        )
                    if self._trade_system:
                        self._trade_system.dispatch_caravans(
                            self._active_world.id,
                            self._active_tiles,
                            clock_state.tick,
                            self._dirty_citizens,
                        )

            if len(self._historical_discoveries) != prev_disc_len:
                self._discoveries_dirty = True

            if chronicle_stats is not None:
                chronicle_stats["births"] += len(newborns)
                chronicle_stats["deaths"] += len(newly_deceased)
                for cat, title, msg, _ in raw_notifications:
                    if cat == "CLASS_AWAKENING":
                        chronicle_stats["class_awakenings"] += 1
                    elif cat == "TITLE_ACQUIRED":
                        chronicle_stats["titles_earned"] += 1
                    elif cat == "FAMILY_FORMATION":
                        chronicle_stats["new_families"] += 1
                    elif cat in (
                        "GENERATIONAL_MILESTONE",
                        "SETTLEMENT_FOUNDED",
                        "SETTLEMENT_UPGRADED",
                        "SETTLEMENT_ABANDONED",
                        "POLITY_FORMED",
                        "GUILD_FOUNDED",
                        "CURRENCY_ADOPTED",
                        "MARKET_OPENED",
                        "MASTERWORK_CRAFTED",
                        "TRADE_ROUTE_ESTABLISHED",
                        "MAGICAL_AWAKENING",
                        "SPELL_DISCOVERED",
                        "UNIQUE_SKILL_ACQUIRED",
                        "ENCHANTMENT_COMPLETED",
                        "TECHNOLOGY_DISCOVERED",
                        "MAGITECH_DEVELOPED",
                    ):
                        chronicle_stats["highlights"].insert(0, f"Y{clock_state.year}: {msg}")
                        del chronicle_stats["highlights"][14:]

            # 4. Registered extension hooks
            if self._tick_hooks:
                all_c = self._living_citizens + self._deceased_citizens
                for hook in self._tick_hooks.values():
                    hook(clock_state.tick, self._active_tiles, all_c)

            # 5. Incremental telemetry (defer pure UI-display summaries during Chronicle Mode)
            self._sim_hash_dirty = True
            is_season_boundary = clock_state.tick > 0 and clock_state.tick % DAYS_PER_SEASON == 0
            if (not in_chronicle) or is_season_boundary or (clock_state.tick % 15 == 0):
                self._population_summary = compute_population_summary(
                    self._living_citizens,
                    self._deceased_citizens,
                    self._active_world.awakened,
                    active_families=len(self._bloodlines_system.families),
                    total_births=self._bloodlines_system.total_births_count,
                )
            if (not in_chronicle and clock_state.tick % 5 == 0) or is_season_boundary:
                self._civic_summary = self._compute_civic_summary()
                self._economy_summary = self._compute_economy_summary()
                self._arcana_summary = self._compute_arcana_summary()
                self._rev_civic += 1
                self._rev_economy += 1

            if in_chronicle:
                refresh_grid = is_season_boundary
            elif len(self._active_tiles) > 4096:
                refresh_grid = is_season_boundary or (clock_state.tick % 15 == 0)
            else:
                refresh_grid = (
                    is_season_boundary
                    or clock_state.tick % 5 == 0
                    or self._clock.speed <= 10
                )
            if refresh_grid:
                summary = build_world_summary(self._active_tiles)
                self._climate_telemetry = compute_climate_telemetry(
                    self._active_tiles, self._active_world.height
                )
                self._active_world = self._active_world.model_copy(
                    update={"current_tick": clock_state.tick, "summary": summary}
                )
            else:
                self._active_world = self._active_world.model_copy(
                    update={"current_tick": clock_state.tick}
                )

            if self._settlement_system and (
                self._settlement_system.dirty_settlements
                or self._settlement_system.dirty_buildings
                or self._settlement_system.dirty_farms
            ):
                self._rev_civic += 1
            if self._trade_system and (
                self._trade_system.dirty_routes or self._trade_system.dirty_caravans
            ):
                self._rev_economy += 1
            if citizen_events or raw_notifications:
                self._rev_events += 1
            if is_season_boundary:
                self._rev_history += 1

            self._autosave = self._autosave.model_copy(
                update={"dirty": clock_state.tick != self._autosave.last_saved_tick}
            )

            # 6. Persist significant global events & consolidated notifications
            defer_io = in_chronicle or self._clock.speed >= 25
            if citizen_events:
                if defer_io:
                    self._pending_events.extend(
                        (clock_state.tick, cat, msg) for cat, msg in citizen_events
                    )
                else:
                    self._active_events = self._repo.add_events_bulk(
                        self._active_world.id, clock_state.tick, citizen_events
                    )

            if raw_notifications:
                consolidated = self._consolidate_notifications(raw_notifications, defer_io)
                if defer_io:
                    self._pending_notifications.extend(
                        (clock_state.tick, cat, title, msg, cid)
                        for cat, title, msg, cid in consolidated
                    )
                    if len(self._pending_notifications) > 400:
                        del self._pending_notifications[:-400]
                else:
                    inserted_notifications = self._repo.add_notifications_bulk(
                        self._active_world.id, clock_state.tick, consolidated
                    )
                    if inserted_notifications:
                        self._notifications = (inserted_notifications[::-1] + self._notifications)[:120]

            # 7. Seasonal boundary (every 90 ticks): building wear/tiers, histories & seasonal autosave
            if is_season_boundary:
                season_changed = True
                if self._settlement_system.settlements:
                    season_notifs: List[Tuple[NotificationCategoryType, str, str, Optional[str]]] = []
                    season_evs: List[Tuple[str, str]] = []
                    self._settlement_system.step_seasonal_maintenance_and_tiers(
                        self._active_tiles,
                        clock_state.tick,
                        season_notifs,
                        season_evs,
                        chronicle_stats,
                        elapsed_ticks=SEASONAL_AUTOSAVE_TICKS,
                    )
                    self._civic_summary = self._compute_civic_summary()
                    self._economy_summary = self._compute_economy_summary()
                    if season_evs:
                        self._pending_events.extend((clock_state.tick, cat, msg) for cat, msg in season_evs)
                    if season_notifs:
                        self._pending_notifications.extend(
                            (clock_state.tick, cat, title, msg, cid)
                            for cat, title, msg, cid in season_notifs
                        )

                self._climate_history = self._repo.record_climate_history(
                    world_id=self._active_world.id,
                    tick=clock_state.tick,
                    year=clock_state.year,
                    north_season=clock_state.north_season,
                    south_season=clock_state.south_season,
                    telemetry=self._climate_telemetry,
                )
                if self._active_world.awakened:
                    self._population_history = self._repo.record_population_history(
                        self._active_world.id,
                        PopulationHistoryPoint(
                            tick=clock_state.tick,
                            year=clock_state.year,
                            living=self._population_summary.living,
                            deceased=self._population_summary.deceased,
                            births=self._population_summary.total_births,
                            families=self._population_summary.active_families,
                            max_generation=self._population_summary.max_generation,
                            average_level=self._population_summary.average_level,
                        ),
                    )

                season_msg = (
                    f"Year {clock_state.year} shift: North enters {clock_state.north_season}, "
                    f"South enters {clock_state.south_season} "
                    f"(N:{self._climate_telemetry.north_temperature * 100:.0f}% / "
                    f"EQ:{self._climate_telemetry.equator_temperature * 100:.0f}% / "
                    f"S:{self._climate_telemetry.south_temperature * 100:.0f}%)."
                )
                civic_note = (
                    f" | Settlements: {self._civic_summary.active_settlements} ({self._civic_summary.settled_population} settled), "
                    f"Guilds: {self._civic_summary.active_guilds}."
                    if self._active_world.awakened
                    else ""
                )
                eco_msg = (
                    f"Ecological survey: renewable reserves at "
                    f"{self._climate_telemetry.renewable_ratio * 100:.1f}% capacity{civic_note}"
                )
                self._repo.add_events_bulk(
                    self._active_world.id,
                    clock_state.tick,
                    [("SEASON", season_msg), ("ECOLOGY", eco_msg)],
                )
                sim_elapsed_ms = (time.perf_counter() - t_start) * 1000.0
                saved = self._flush_persistence(
                    log_event=True,
                    event_category="AUTOSAVE",
                    event_message=f"Seasonal autosave completed at tick {clock_state.tick} (90-tick cycle).",
                    force_full=False,
                )
                if saved is not None:
                    self._autosave = self._autosave.model_copy(
                        update={
                            "last_saved_tick": clock_state.tick,
                            "last_save_reason": "SEASONAL",
                            "dirty": False,
                        }
                    )
            elif (
                not in_chronicle
                and self._autosave.interval_ticks > 0
                and clock_state.tick > 0
                and clock_state.tick % self._autosave.interval_ticks == 0
            ):
                sim_elapsed_ms = (time.perf_counter() - t_start) * 1000.0
                saved = self._flush_persistence(log_event=False, force_full=False)
                if saved is not None:
                    self._autosave = self._autosave.model_copy(
                        update={
                            "last_saved_tick": clock_state.tick,
                            "last_save_reason": "PERIODIC",
                            "dirty": False,
                        }
                    )
            else:
                sim_elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        else:
            sim_elapsed_ms = (time.perf_counter() - t_start) * 1000.0

        # Track pure simulation tick latency (excluding periodic SQLite disk flush spikes)
        self._tick_ms_samples.append(sim_elapsed_ms)

        if not in_chronicle and len(self._tick_ms_samples) >= 10:
            avg_ms = sum(self._tick_ms_samples) / len(self._tick_ms_samples)
            if avg_ms > PERF_SAFE_PAUSE_TICK_MS and self._clock.running:
                self._clock.pause()
                self._perf_warning = (
                    f"Safe pause triggered: sustained tick latency {avg_ms:.0f} ms exceeded {PERF_SAFE_PAUSE_TICK_MS:.0f} ms "
                    f"hardware threshold ({len(self._living_citizens)} living souls). No citizens were removed."
                )
            elif avg_ms > PERF_WARN_TICK_MS:
                if self._clock.running and self._clock.speed > 10:
                    self._clock.set_speed(10)
                    self._perf_warning = (
                        f"High simulation load ({avg_ms:.0f} ms/tick): playback automatically stepped down to 10x."
                    )
                else:
                    self._perf_warning = (
                        f"Elevated simulation load ({avg_ms:.0f} ms/tick with {len(self._living_citizens)} living souls)."
                    )
            else:
                self._perf_warning = None

        if not in_chronicle:
            self._broadcast_clock(
                season_changed=season_changed,
                new_notifications=inserted_notifications,
                force=bool(self._perf_warning),
            )
        return clock_state

    # ---- Chronicle Mode (Historical Fast-Forward) ----

    def start_chronicle(self, years: int) -> ChronicleStatus:
        if self._active_world is None:
            raise RuntimeError("No active world loaded.")
        if self._chronicle_status.active:
            raise RuntimeError("Chronicle Mode fast-forward is already running.")
        if years < 1 or years > 200:
            raise ValueError("Chronicle years must be between 1 and 200.")

        self._clock.pause()
        self._state_event.set()
        start_tick = self._clock.tick
        target_tick = start_tick + years * DAYS_PER_YEAR
        self._chronicle_cancel = False
        self._chronicle_status = ChronicleStatus(
            active=True,
            start_tick=start_tick,
            target_tick=target_tick,
            current_tick=start_tick,
            years_requested=years,
            progress_pct=0.0,
            actual_tps=0.0,
        )
        self._chronicle_task = asyncio.create_task(
            self._run_chronicle_loop(years, start_tick, target_tick),
            name="prometheus-chronicle-loop",
        )
        return self._chronicle_status

    def cancel_chronicle(self) -> ChronicleStatus:
        if self._chronicle_status.active:
            self._chronicle_cancel = True
        return self._chronicle_status

    def get_chronicle_status(self) -> ChronicleStatus:
        return self._chronicle_status

    def get_last_chronicle_summary(self) -> Optional[ChronicleSummary]:
        return self._last_chronicle_summary

    async def _run_chronicle_loop(self, years: int, start_tick: int, target_tick: int) -> None:
        assert self._active_world is not None
        start_snap = self._clock.snapshot()
        start_living = len(self._living_citizens)
        start_settled = self._compute_civic_summary().settled_population
        start_wall = time.perf_counter()
        last_report_wall = start_wall
        stats: Dict[str, Any] = {
            "births": 0,
            "deaths": 0,
            "new_families": 0,
            "class_awakenings": 0,
            "titles_earned": 0,
            "settlements_founded": 0,
            "settlements_abandoned": 0,
            "buildings_constructed": 0,
            "agricultural_harvest_total": 0,
            "shortage_events": 0,
            "leadership_changes": 0,
            "polities_formed": 0,
            "guilds_founded": 0,
            "migrations": 0,
            "currencies_adopted": 0,
            "markets_opened": 0,
            "trade_transactions": 0,
            "items_crafted": 0,
            "goods_refined": 0,
            "trade_routes_established": 0,
            "caravans_completed": 0,
            "currency_minted": 0,
            "notable_items_crafted": [],
            "magical_awakenings": 0,
            "spells_discovered": 0,
            "spells_cast": 0,
            "unique_skills_earned": 0,
            "enchantments_completed": 0,
            "technologies_discovered": 0,
            "magitech_devices_built": 0,
            "combat_encounters": 0,
            "monsters_defeated": 0,
            "citizens_fallen_combat": 0,
            "quests_completed": 0,
            "parties_formed": 0,
            "expeditions_launched": 0,
            "dungeon_floors_cleared": 0,
            "guardians_defeated": 0,
            "artifacts_ascended": 0,
            "diplomatic_treaties": 0,
            "disasters_occurred": 0,
            "highlights": [],
        }

        total_ticks = max(1, target_tick - start_tick)
        batch_start = time.perf_counter()
        cancelled = False

        try:
            while self._clock.tick < target_tick and not self._stop_event.is_set():
                if self._chronicle_cancel:
                    cancelled = True
                    break

                self._advance_single_tick(in_chronicle=True, chronicle_stats=stats)

                now = time.perf_counter()
                if now - batch_start >= 0.02:
                    await asyncio.sleep(0)
                    batch_start = time.perf_counter()

                if now - last_report_wall >= 0.25 or self._clock.tick >= target_tick:
                    done_ticks = self._clock.tick - start_tick
                    elapsed_s = max(0.001, now - start_wall)
                    tps = done_ticks / elapsed_s
                    self._chronicle_status = ChronicleStatus(
                        active=True,
                        start_tick=start_tick,
                        target_tick=target_tick,
                        current_tick=self._clock.tick,
                        years_requested=years,
                        progress_pct=round(min(100.0, (done_ticks / total_ticks) * 100.0), 1),
                        actual_tps=round(tps, 1),
                    )
                    self._broadcast(
                        {
                            "type": "chronicle_progress",
                            "world_id": self.active_world_id,
                            "clock": self._clock.snapshot().model_dump(),
                            "population": self._population_summary.model_dump(),
                            "civic": self._compute_civic_summary().model_dump(),
                            "economy": self._compute_economy_summary().model_dump(),
                            "arcana": self._compute_arcana_summary().model_dump(),
                            "chronicle": self._chronicle_status.model_dump(),
                            "performance": self._get_performance_telemetry().model_dump(),
                        }
                    )
                    last_report_wall = now
        finally:
            self._clock.pause()
            self._civic_summary = self._compute_civic_summary()
            self._economy_summary = self._compute_economy_summary()
            self._arcana_summary = self._compute_arcana_summary()
            end_snap = self._clock.snapshot()
            elapsed_total = round(time.perf_counter() - start_wall, 2)
            self._flush_persistence(
                log_event=True,
                event_category="CHRONICLE",
                event_message=(
                    f"Chronicle fast-forward {'cancelled' if cancelled else 'completed'} "
                    f"(Year {start_snap.year} -> Year {end_snap.year}, "
                    f"+{stats['births']} births, -{stats['deaths']} deaths, "
                    f"{stats['settlements_founded']} settlements, {stats['items_crafted']} items crafted, "
                    f"{stats['trade_transactions']} trades in {elapsed_total:.1f}s)."
                ),
                force_full=False,
            )
            self._autosave = self._autosave.model_copy(
                update={
                    "last_saved_tick": self._clock.tick,
                    "last_save_reason": "CHRONICLE",
                    "dirty": False,
                }
            )
            summary = ChronicleSummary(
                start_tick=start_tick,
                end_tick=self._clock.tick,
                start_year=start_snap.year,
                end_year=end_snap.year,
                completed=not cancelled,
                cancelled=cancelled,
                births=stats["births"],
                deaths=stats["deaths"],
                start_living=start_living,
                end_living=len(self._living_citizens),
                new_families=stats["new_families"],
                class_awakenings=stats["class_awakenings"],
                titles_earned=stats["titles_earned"],
                max_generation=self._population_summary.max_generation,
                highest_level=self._population_summary.highest_level,
                settlements_founded=stats["settlements_founded"],
                settlements_abandoned=stats["settlements_abandoned"],
                start_settled=start_settled,
                end_settled=self._civic_summary.settled_population,
                buildings_constructed=stats["buildings_constructed"],
                agricultural_harvest_total=stats["agricultural_harvest_total"],
                shortage_events=stats["shortage_events"],
                leadership_changes=stats["leadership_changes"],
                polities_formed=stats["polities_formed"],
                guilds_founded=stats["guilds_founded"],
                migrations=stats["migrations"],
                currencies_adopted=stats["currencies_adopted"],
                markets_opened=stats["markets_opened"],
                trade_transactions=stats["trade_transactions"],
                items_crafted=stats["items_crafted"],
                goods_refined=stats["goods_refined"],
                trade_routes_established=stats["trade_routes_established"],
                caravans_completed=stats["caravans_completed"],
                currency_minted=stats["currency_minted"],
                notable_items_crafted=list(stats["notable_items_crafted"])[:10],
                magical_awakenings=stats["magical_awakenings"],
                spells_discovered=stats["spells_discovered"],
                spells_cast=stats["spells_cast"],
                unique_skills_earned=stats["unique_skills_earned"],
                enchantments_completed=stats["enchantments_completed"],
                technologies_discovered=stats["technologies_discovered"],
                magitech_devices_built=stats["magitech_devices_built"],
                combat_encounters=stats["combat_encounters"],
                monsters_defeated=stats["monsters_defeated"],
                citizens_fallen_combat=stats["citizens_fallen_combat"],
                quests_completed=stats["quests_completed"],
                parties_formed=stats["parties_formed"],
                expeditions_launched=stats["expeditions_launched"],
                dungeon_floors_cleared=stats["dungeon_floors_cleared"],
                guardians_defeated=stats["guardians_defeated"],
                artifacts_ascended=stats["artifacts_ascended"],
                diplomatic_treaties=stats["diplomatic_treaties"],
                disasters_occurred=stats["disasters_occurred"],
                elapsed_seconds=elapsed_total,
                highlights=stats["highlights"],
            )
            self._last_chronicle_summary = summary
            self._chronicle_status = ChronicleStatus(
                active=False,
                start_tick=start_tick,
                target_tick=target_tick,
                current_tick=self._clock.tick,
                years_requested=years,
                progress_pct=100.0 if not cancelled else self._chronicle_status.progress_pct,
                actual_tps=round(
                    max(0, self._clock.tick - start_tick) / max(0.001, elapsed_total), 1
                ),
            )
            self._broadcast(
                {
                    "type": "chronicle_complete",
                    "world_id": self.active_world_id,
                    "clock": end_snap.model_dump(),
                    "climate": self._climate_telemetry.model_dump(),
                    "population": self._population_summary.model_dump(),
                    "civic": self._civic_summary.model_dump(),
                    "economy": self._economy_summary.model_dump(),
                    "autosave": self._autosave.model_dump(),
                    "performance": self._get_performance_telemetry().model_dump(),
                    "chronicle": self._chronicle_status.model_dump(),
                    "summary": summary.model_dump(),
                }
            )

    def consume_resource(self, x: int, y: int, amount: int) -> int:
        if self._active_world is None:
            raise RuntimeError("No active world loaded.")
        if x < 0 or y < 0 or x >= self._active_world.width or y >= self._active_world.height:
            raise ValueError(f"Tile coordinates out of bounds: ({x}, {y})")
        idx = y * self._active_world.width + x
        tile = self._active_tiles[idx]
        harvested = consume_tile_resource(tile, amount)
        if harvested > 0:
            self._dirty_tiles.add(idx)
            self._sim_hash_dirty = True
            summary = build_world_summary(self._active_tiles)
            self._active_world = self._active_world.model_copy(update={"summary": summary})
            self._climate_telemetry = compute_climate_telemetry(
                self._active_tiles, self._active_world.height
            )
        return harvested

    def awaken_population(
        self,
        world_id: str,
        population_size: int = 100,
        allocation_mode: AllocationModeType = "balanced",
        species_weights: Optional[Dict[str, int]] = None,
        world_theme: Optional[WorldThemeType] = None,
        confirmed: bool = False,
    ) -> WorldFullState:
        if not confirmed:
            raise ValueError("Explicit observer confirmation is required before awakening life.")
        if self._active_world is None or self._active_world.id != world_id:
            loaded = self.load_world(world_id)
            if loaded is None:
                raise KeyError(f"World '{world_id}' was not found.")
        assert (
            self._active_world is not None
            and self._citizen_system is not None
            and self._bloodlines_system is not None
            and self._settlement_system is not None
            and self._governance_system is not None
            and self._guild_system is not None
        )

        if self._active_world.awakened or len(self._living_citizens) > 0 or len(self._deceased_citizens) > 0:
            raise RuntimeError(
                "First generation has already been awakened in this world. Duplicate founder initialization is blocked."
            )

        effective_theme = world_theme or self._active_world.world_theme
        tick = self._clock.tick

        founders = self._citizen_system.awaken_founders(
            world_id=self._active_world.id,
            tiles=self._active_tiles,
            current_tick=tick,
            world_theme=effective_theme,
            population_size=population_size,
            allocation_mode=allocation_mode,
            species_weights=species_weights,
        )
        self._partition_citizens(founders)
        self._bloodlines_system.reset_stores([], [], [], founders)
        self._settlement_system.reset_stores([], [], [], self._living_citizens)
        self._governance_system.reset_stores([])
        self._guild_system.reset_stores([])
        if self._crafting_system:
            self._crafting_system.reset_stores([])
        if self._wealth_system:
            self._wealth_system.reset_stores([])
        if self._economy_system:
            self._economy_system.reset_stores([])
        if self._trade_system:
            self._trade_system.reset_stores([], [])
        self._settlement_tech_records = {}
        self._research_projects = {}
        self._magitech_devices = {}
        self._historical_discoveries = []
        self._dirty_projects.clear()
        self._dirty_magitech.clear()
        self._discoveries_dirty = False
        self._citizen_system.sync_next_soul_seq(founders)
        self._citizen_system.spatial.rebuild((c.id, c.x, c.y) for c in self._living_citizens)

        self._population_summary = compute_population_summary(
            self._living_citizens, self._deceased_citizens, True, active_families=0, total_births=0
        )
        self._civic_summary = self._compute_civic_summary()
        self._economy_summary = self._compute_economy_summary()
        sim_hash = compute_simulation_hash(
            self._active_world.width,
            self._active_world.height,
            self._active_tiles,
            founders,
        )
        self._sim_hash_dirty = False

        breakdown = ", ".join(
            f"{self._species_registry.get(sid).name}: {cnt}"
            for sid, cnt in sorted(self._population_summary.species_living.items())
        )
        events_to_log = [
            (
                "AWAKENING",
                f"First Generation awakened ({len(founders)} souls, theme: {effective_theme}, mode: {allocation_mode}).",
            ),
            ("SPECIES_INIT", f"Founder species distribution — {breakdown}."),
        ]
        if world_theme and world_theme != self._active_world.world_theme:
            events_to_log.insert(
                0,
                (
                    "INTERVENTION",
                    f"Observer updated world theme from '{self._active_world.world_theme}' to '{world_theme}' prior to Awakening.",
                ),
            )

        metadata, events = self._repo.persist_awakening(
            world_id=self._active_world.id,
            world_theme=effective_theme,
            awakening_tick=tick,
            simulation_hash=sim_hash,
            citizens=founders,
            tiles=self._active_tiles,
            events_to_log=events_to_log,
        )
        snap = self._clock.snapshot()
        self._population_history = self._repo.record_population_history(
            metadata.id,
            PopulationHistoryPoint(
                tick=tick,
                year=snap.year,
                living=len(founders),
                deceased=0,
                births=0,
                families=0,
                max_generation=1,
                average_level=1.0,
            ),
        )
        notifs = self._repo.add_notifications_bulk(
            metadata.id,
            tick,
            [
                (
                    "GENERATIONAL_MILESTONE",
                    "FIRST GENERATION AWAKENED",
                    f"{len(founders)} First Generation souls awakened across the world.",
                    None,
                )
            ],
        )
        self._notifications = (notifs[::-1] + self._notifications)[:120]

        self._active_world = metadata.model_copy(
            update={"current_tick": tick, "summary": self._active_world.summary}
        )
        self._active_events = events
        self._dirty_tiles.clear()
        self._dirty_citizens.clear()
        self._autosave = self._autosave.model_copy(
            update={"last_saved_tick": tick, "last_save_reason": "AWAKENING", "dirty": False}
        )
        self._broadcast_world_changed()
        return self.get_active_state()  # type: ignore[return-value]

    def _initialize_ecosystems_internal(self, tick: int, log_event: bool = True) -> None:
        """Internal deterministic initializer for v0.8 wildlife, monsters (fantasy only), and Labyrinth hook."""
        if self._active_world is None or self._settlement_system is None:
            return
        wl_list, mon_list = self._fauna_system.initialize_ecosystems(
            world_id=self._active_world.id,
            seed=self._active_world.seed,
            world_theme=self._active_world.world_theme,
            tiles=self._active_tiles,
            width=self._active_world.width,
            height=self._active_world.height,
            settlements=self._settlement_system.settlements,
            tick=tick,
        )
        self._wildlife = {w.id: w for w in wl_list}
        self._monsters = {m.id: m for m in mon_list}
        dgn, guardians = self._dungeon_system.generate_labyrinth(
            world_id=self._active_world.id,
            seed=self._active_world.seed,
            world_theme=self._active_world.world_theme,
            tiles=self._active_tiles,
            width=self._active_world.width,
            height=self._active_world.height,
            settlements=self._settlement_system.settlements,
        )
        self._dungeon = dgn
        self._dungeon_dirty = dgn is not None
        for g in guardians:
            self._monsters[g.id] = g
        self._dirty_wildlife.update(self._wildlife.keys())
        self._dirty_monsters.update(self._monsters.keys())
        self._deleted_wildlife.clear()
        self._deleted_monsters.clear()
        self._active_world = self._active_world.model_copy(
            update={
                "ecosystems_initialized": True,
                "labyrinth_discovered": False,
                "labyrinth_x": dgn.x if dgn else None,
                "labyrinth_y": dgn.y if dgn else None,
            }
        )
        self._cached_threat_grid = self._fauna_system.compute_threat_grid(
            self._active_world.width,
            self._active_world.height,
            self._wildlife,
            self._monsters,
            list(self._disasters.values()),
        )
        self._legends_summary = self._compute_legends_summary()
        self._sim_hash_dirty = True
        msg = (
            f"Legends ecosystem initialized ({self._active_world.world_theme}): "
            f"{len(wl_list)} wildlife groups"
            + (f", {len(mon_list)} overworld fantasy monsters." if self._active_world.world_theme == "high_fantasy_isekai" else " (non-magical world: 0 monsters).")
        )
        self._flush_persistence(
            log_event=log_event,
            event_category="ECOLOGY",
            event_message=msg,
            force_full=False,
        )

    def initialize_legends_ecosystems(
        self,
        world_id: str,
        confirmed: bool = False,
    ) -> WorldFullState:
        """Explicit observer opt-in to activate v0.8 ecosystems on an existing migrated world."""
        if not confirmed:
            raise ValueError("Explicit observer confirmation is required before initializing Legends ecosystems.")
        if self._active_world is None or self._active_world.id != world_id:
            loaded = self.load_world(world_id)
            if loaded is None:
                raise KeyError(f"World '{world_id}' was not found.")
        assert self._active_world is not None
        if self._active_world.ecosystems_initialized:
            raise RuntimeError("Legends ecosystems are already initialized in this world.")
        self._clock.pause()
        self._initialize_ecosystems_internal(tick=self._clock.tick, log_event=True)
        self._autosave = self._autosave.model_copy(
            update={
                "last_saved_tick": self._clock.tick,
                "last_save_reason": "ECOSYSTEMS_INIT",
                "dirty": False,
            }
        )
        self._broadcast_world_changed()
        return self.get_active_state()  # type: ignore[return-value]

    def _handle_party_dungeon_delve(
        self,
        party: AdventurerPartyData,
        members: List[CitizenData],
        quest: QuestData,
        tick: int,
    ) -> bool:
        """Callback invoked when a physical adventuring party arrives at The Celestial Labyrinth."""
        if (
            self._active_world is None
            or self._settlement_system is None
            or self._bloodlines_system is None
            or self._citizen_system is None
        ):
            return False
        notifs: List[Tuple[NotificationCategoryType, str, str, Optional[str]]] = []
        evs: List[Tuple[str, str]] = []
        ok, fallen = self._dungeon_system.run_party_delve(
            party=party,
            members=members,
            quest=quest,
            tick=tick,
            world_id=self._active_world.id,
            seed=self._active_world.seed,
            world_theme=self._active_world.world_theme,
            dungeon=self._dungeon,
            monsters_by_id=self._monsters,
            dirty_monsters=self._dirty_monsters,
            bloodlines=self._bloodlines_system,
            crafting=self._crafting_system,
            wealth=self._wealth_system,
            progression=self._progression,
            fauna=self._fauna_system,
            combat=self._combat_system,
            ledger=self._settlement_system.ledger,
            dirty_citizens=self._dirty_citizens,
            notifications=notifs,
            global_events=evs,
            combat_records_out=self._pending_combat_records,
            expeditions_out=self._expeditions,
            dirty_expeditions=self._dirty_expeditions,
        )
        self._dungeon_dirty = True
        if evs:
            self._pending_events.extend((tick, cat, msg) for cat, msg in evs)
        if notifs:
            self._pending_notifications.extend((tick, cat, t, m, cid) for cat, t, m, cid in notifs)
        if fallen:
            f_ids = {d.id for d in fallen}
            self._living_citizens = [c for c in self._living_citizens if c.id not in f_ids]
            self._deceased_citizens.extend(fallen)
            for d in fallen:
                self._citizen_system.spatial.remove(d.id)
        return ok

    def get_legends_summary(self) -> LegendsSummary:
        self._legends_summary = self._compute_legends_summary()
        return self._legends_summary

    def get_bestiary(self) -> Dict[str, Any]:
        return {
            "wildlife": sorted(self._wildlife.values(), key=lambda w: w.id),
            "monsters": sorted(self._monsters.values(), key=lambda m: (m.status != "alive", m.dungeon_id is not None, m.id)),
            "wildlife_species": self._wildlife_registry.all(),
            "monster_species": self._monster_registry.all(),
        }

    def get_adventurers(self, include_retired: bool = True, include_fallen: bool = True) -> List[CitizenData]:
        rank_ord = {"SSS": 8, "SS": 7, "S": 6, "A": 5, "B": 4, "C": 3, "D": 2, "E": 1, "F": 0}
        out = [c for c in self._living_citizens if c.adventurer_rank is not None and (include_retired or not c.adventurer_retired)]
        if include_fallen:
            out.extend(c for c in self._deceased_citizens if c.adventurer_rank is not None or c.cause_of_death == "combat")
        out.sort(key=lambda c: (c.life_status != "alive", c.adventurer_retired, -rank_ord.get(c.adventurer_rank or "F", 0), -c.quests_completed, c.id))
        return out

    def get_parties(self) -> List[AdventurerPartyData]:
        return sorted(self._parties.values(), key=lambda p: (p.status == "disbanded", -p.formed_tick, p.id))

    def get_quests(self, status: Optional[str] = None) -> List[QuestData]:
        items = list(self._quests.values())
        if status:
            items = [q for q in items if q.status == status]
        items.sort(key=lambda q: (q.status not in ("open", "accepted"), -q.created_tick, q.id))
        return items

    def get_dungeon_state(self) -> Dict[str, Any]:
        return {
            "dungeon": self._dungeon,
            "expeditions": self._expeditions[:80],
        }

    def get_combat_records(self, limit: int = 80) -> List[CombatRecordData]:
        return self._combat_records[: max(1, min(150, limit))]

    def get_artifact_archive(self) -> List[ItemInstance]:
        if self._crafting_system is None:
            return []
        rarity_order = {"divine": 6, "mythic": 5, "legendary": 4, "epic": 3, "rare": 2, "uncommon": 1, "common": 0}
        items = [
            it for it in self._crafting_system.items.values()
            if it.rarity in ("divine", "mythic", "legendary", "epic")
            or it.enchantment_id is not None
            or it.cultural_significance in ("cherished_heirloom", "historic_relic")
        ]
        items.sort(key=lambda it: (-rarity_order.get(it.rarity, 0), -it.quality, -it.created_tick, it.id))
        return items[:120]

    def get_diplomacy(self) -> List[DiplomaticRelationData]:
        return sorted(self._diplomacy.values(), key=lambda d: (-d.trade_volume, d.id))

    def get_disasters(self) -> List[WorldDisasterData]:
        return sorted(self._disasters.values(), key=lambda d: (d.status != "active", -d.started_tick, d.id))

    def get_active_state(self) -> Optional[WorldFullState]:
        if self._active_world is None:
            return None
        self._ensure_sim_hash()
        self._civic_summary = self._compute_civic_summary()
        self._economy_summary = self._compute_economy_summary()
        return WorldFullState(
            armies=self.get_army_views(),
            rivalry=self._kingdoms.state.model_dump(),
            goal=self._goals.state.model_dump(),
            world=self._active_world,
            tiles=self._active_tiles,
            clock=self._clock.snapshot(),
            events=self._active_events,
            climate=self._climate_telemetry,
            climate_history=self._climate_history,
            population_history=self._population_history,
            autosave=self._autosave,
            citizens=self._living_citizens + self._deceased_citizens,
            population=self._population_summary,
            settlements=list(self._settlement_system.settlements.values()) if self._settlement_system else [],
            buildings=list(self._settlement_system.buildings.values()) if self._settlement_system else [],
            farms=list(self._settlement_system.farms.values()) if self._settlement_system else [],
            polities=list(self._governance_system.polities.values()) if self._governance_system else [],
            guilds=list(self._guild_system.guilds.values()) if self._guild_system else [],
            territory_cells=self._governance_system.territory_cells if self._governance_system else [],
            civic=self._civic_summary,
            trade_routes=self.get_trade_routes(),
            roads=sorted(self._road_system.roads.values(), key=lambda r: r.id) if self._road_system else [],
            conflicts=sorted(self._conflict_system.conflicts.values(), key=lambda c: (-c.started_tick, c.id)),
            caravans=self.get_caravans(),
            notable_items=self.get_items(limit=40),
            market_transactions=self.get_market_transactions(limit=60),
            economy=self._economy_summary,
            arcana=self._arcana_summary,
            research_projects=self.get_research_projects(),
            magitech_devices=self.get_magitech_devices(),
            historical_discoveries=self.get_historical_discoveries(),
            legends=self._compute_legends_summary(),
            wildlife=sorted(self._wildlife.values(), key=lambda w: w.id),
            monsters=sorted(self._monsters.values(), key=lambda m: (m.status != "alive", m.id)),
            parties=sorted(self._parties.values(), key=lambda p: (p.status == "disbanded", p.id)),
            quests=sorted(self._quests.values(), key=lambda q: (q.status not in ("open", "accepted"), -q.created_tick, q.id)),
            dungeon=self._dungeon,
            expeditions=self._expeditions[:80],
            combat_records=self._combat_records[:80],
            diplomacy=sorted(self._diplomacy.values(), key=lambda d: d.id),
            disasters=sorted(self._disasters.values(), key=lambda d: (d.status != "active", -d.started_tick, d.id)),
            otherworld=self._compute_otherworld_summary(),
            sanctuary_wards=sorted(self._sanctuary_wards.values(), key=lambda w: (w.started_tick, w.id)),
            notifications=self._notifications[:60],
            performance=self._get_performance_telemetry(),
            chronicle=self._chronicle_status,
        )

    def get_compact_map_frame(self, include_tiles: bool = False) -> Optional[CompactMapFrame]:
        if self._active_world is None:
            return None
        snap = self._clock.snapshot()
        markers = [
            [c.id, c.x, c.y, c.species_id, c.life_stage, c.current_action, c.origin_kind, c.biological_sex]
            for c in self._living_citizens
        ]
        wildlife_markers = [
            [w.id, w.x, w.y, w.species_id, w.diet, w.group_size, w.color]
            for w in self._wildlife.values()
            if w.status == "alive" and w.group_size > 0
        ]
        monster_markers = [
            [m.id, m.x, m.y, m.species_id, m.threat_rank, m.name, m.color]
            for m in self._monsters.values()
            if m.status == "alive" and m.dungeon_id is None
        ]
        party_markers = [
            [p.id, p.x, p.y, p.name, p.party_rank, p.status, len(p.member_ids)]
            for p in self._parties.values()
            if p.status != "disbanded"
        ]
        labyrinth_marker = (
            [self._dungeon.id, self._dungeon.x, self._dungeon.y, self._dungeon.name, self._dungeon.deepest_floor_cleared]
            if (self._dungeon is not None and self._dungeon.discovered)
            else None
        )
        return CompactMapFrame(
            world_id=self._active_world.id,
            tick=snap.tick,
            clock=snap,
            markers=markers,
            wildlife_markers=wildlife_markers,
            monster_markers=monster_markers,
            party_markers=party_markers,
            armies=self.get_army_views(),
            rivalry=self._kingdoms.state.model_dump(),
            goal=self._goals.state.model_dump(),
            tower_shots=[list(t) for t in self._military.shots],
            threat_grid=self._cached_threat_grid if self._active_world.ecosystems_initialized else None,
            labyrinth_marker=labyrinth_marker,
            disasters=[d for d in self._disasters.values() if d.status == "active"],
            sanctuary_wards=sorted(self._sanctuary_wards.values(), key=lambda w: (w.started_tick, w.id)),
            unclaimed_estate_markers=[
                [e.id, e.x, e.y, e.deceased_name, e.copper_balance, sum(e.materials.values())]
                for e in (self._wealth_system.unclaimed_estates.values() if self._wealth_system else [])
                if e.status == "unclaimed" and e.id.startswith("est-party-")
            ],
            tiles=self._active_tiles if include_tiles else None,
            settlements=list(self._settlement_system.settlements.values()) if self._settlement_system else [],
            buildings=list(self._settlement_system.buildings.values()) if self._settlement_system else [],
            farms=list(self._settlement_system.farms.values()) if self._settlement_system else [],
            polities=list(self._governance_system.polities.values()) if self._governance_system else [],
            guilds=list(self._guild_system.guilds.values()) if self._guild_system else [],
            territory_cells=self._governance_system.territory_cells if self._governance_system else [],
            civic=self._civic_summary,
            trade_routes=self.get_trade_routes(),
            roads=sorted(self._road_system.roads.values(), key=lambda r: r.id) if self._road_system else [],
            conflicts=sorted(self._conflict_system.conflicts.values(), key=lambda c: (-c.started_tick, c.id)),
            caravans=self.get_caravans(),
            economy=self._economy_summary,
            arcana=self._arcana_summary,
            legends=self._legends_summary,
            otherworld=self._otherworld_summary,
            summary=self._active_world.summary,
            climate=self._climate_telemetry,
            population=self._population_summary,
            autosave=self._autosave,
            performance=self._get_performance_telemetry(),
            chronicle=self._chronicle_status,
            events=self._active_events[:60],
            climate_history=self._climate_history,
            population_history=self._population_history,
            notifications=self._notifications[:60],
            simulation_hash=self._active_world.simulation_hash,
        )

    def get_compact_map_frame_delta(
        self,
        since_civic_rev: int = -1,
        since_economy_rev: int = -1,
        since_history_rev: int = -1,
        since_events_rev: int = -1,
        since_threat_rev: int = -1,
    ) -> Optional[Dict[str, Any]]:
        """
        Revision-gated delta map-frame payload (v1.0.1).
        Omits unchanged heavyweight arrays (settlements, buildings, farms, territory_cells,
        trade_routes, histories, events, notifications, threat_grid) when client already
        holds the current revision, cutting steady-state payload by >= 85% and eliminating
        65,536-int Pydantic re-validation overhead on 256x256 worlds.
        """
        if self._active_world is None:
            return None
        snap = self._clock.snapshot()
        payload: Dict[str, Any] = {
            "world_id": self._active_world.id,
            "tick": snap.tick,
            "clock": snap.model_dump(),
            "revisions": {
                "civic": self._rev_civic,
                "economy": self._rev_economy,
                "history": self._rev_history,
                "events": self._rev_events,
                "threat": self._rev_threat,
            },
            "markers": [
                [c.id, c.x, c.y, c.species_id, c.life_stage, c.current_action, c.origin_kind, c.biological_sex]
                for c in self._living_citizens
            ],
            "wildlife_markers": [
                [w.id, w.x, w.y, w.species_id, w.diet, w.group_size, w.color]
                for w in self._wildlife.values()
                if w.status == "alive" and w.group_size > 0
            ],
            "monster_markers": [
                [m.id, m.x, m.y, m.species_id, m.threat_rank, m.name, m.color]
                for m in self._monsters.values()
                if m.status == "alive" and m.dungeon_id is None
            ],
            "party_markers": [
                [p.id, p.x, p.y, p.name, p.party_rank, p.status, len(p.member_ids)]
                for p in self._parties.values()
                if p.status != "disbanded"
            ],
            "armies": self.get_army_views(),
            "rivalry": self._kingdoms.state.model_dump(),
            "goal": self._goals.state.model_dump(),
            "tower_shots": [list(t) for t in self._military.shots],
            "labyrinth_marker": (
                [
                    self._dungeon.id,
                    self._dungeon.x,
                    self._dungeon.y,
                    self._dungeon.name,
                    self._dungeon.deepest_floor_cleared,
                ]
                if (self._dungeon is not None and self._dungeon.discovered)
                else None
            ),
            "disasters": [d.model_dump() for d in self._disasters.values() if d.status == "active"],
            "sanctuary_wards": [
                w.model_dump()
                for w in sorted(self._sanctuary_wards.values(), key=lambda w: (w.started_tick, w.id))
            ],
            "unclaimed_estate_markers": [
                [e.id, e.x, e.y, e.deceased_name, e.copper_balance, sum(e.materials.values())]
                for e in (self._wealth_system.unclaimed_estates.values() if self._wealth_system else [])
                if e.status == "unclaimed" and e.id.startswith("est-party-")
            ],
            "caravans": [
                cv.model_dump()
                for cv in self.get_caravans()
                if cv.status in ("outbound", "returning")
            ],
            "civic": self._civic_summary.model_dump(),
            "economy": self._economy_summary.model_dump(),
            "arcana": self._arcana_summary.model_dump(),
            "legends": self._legends_summary.model_dump(),
            "otherworld": self._otherworld_summary.model_dump(),
            "summary": self._active_world.summary.model_dump(),
            "climate": self._climate_telemetry.model_dump(),
            "population": self._population_summary.model_dump(),
            "autosave": self._autosave.model_dump(),
            "performance": self._get_performance_telemetry().model_dump(),
            "chronicle": self._chronicle_status.model_dump(),
            "simulation_hash": self._active_world.simulation_hash,
        }

        if since_threat_rev != self._rev_threat:
            payload["threat_grid"] = (
                self._cached_threat_grid if self._active_world.ecosystems_initialized else None
            )

        if since_civic_rev != self._rev_civic:
            payload["roads"] = (
                [r.model_dump() for r in sorted(self._road_system.roads.values(), key=lambda r: r.id)]
                if self._road_system
                else []
            )
            payload["conflicts"] = [
                c.model_dump()
                for c in sorted(self._conflict_system.conflicts.values(), key=lambda c: (-c.started_tick, c.id))
            ]
            payload["settlements"] = (
                [s.model_dump() for s in self._settlement_system.settlements.values()]
                if self._settlement_system
                else []
            )
            payload["buildings"] = (
                [b.model_dump() for b in self._settlement_system.buildings.values()]
                if self._settlement_system
                else []
            )
            payload["farms"] = (
                [f.model_dump() for f in self._settlement_system.farms.values()]
                if self._settlement_system
                else []
            )
            payload["polities"] = (
                [p.model_dump() for p in self._governance_system.polities.values()]
                if self._governance_system
                else []
            )
            payload["guilds"] = (
                [g.model_dump() for g in self._guild_system.guilds.values()]
                if self._guild_system
                else []
            )
            payload["territory_cells"] = (
                [tc.model_dump() for tc in self._governance_system.territory_cells]
                if self._governance_system
                else []
            )

        if since_economy_rev != self._rev_economy:
            payload["trade_routes"] = [r.model_dump() for r in self.get_trade_routes()]

        if since_history_rev != self._rev_history:
            payload["climate_history"] = [c.model_dump() for c in self._climate_history]
            payload["population_history"] = [p.model_dump() for p in self._population_history]

        if since_events_rev != self._rev_events:
            payload["events"] = [e.model_dump() for e in self._active_events[:60]]
            payload["notifications"] = [n.model_dump() for n in self._notifications[:120]]

        return payload

    def get_army_views(self) -> List[Dict[str, Any]]:
        """Armies as the player sees them: soldiers summed up by kind."""
        out = []
        cities = self._settlement_system.settlements if self._settlement_system else {}
        yours = self._kingdoms.your_cities() or set()
        realm = self._kingdoms.state.polity_id
        at_war = {p for c in self._conflict_system.wars_of(realm) for p in (c.polity_a_id, c.polity_b_id)} if yours and realm else set()
        for a in self._military.armies.values():
            view = a.model_dump(exclude={"soldiers", "path", "world_id", "hit_points", "loot", "siege_deaths"})
            units: Dict[str, int] = {}
            for s in a.soldiers:
                units[s.unit] = units.get(s.unit, 0) + 1
            view["units"] = units
            view["at_sea"] = self._active_tiles[a.y * self._settlement_system.width + a.x].biome == "water"
            home = cities.get(a.home_settlement_id)
            # An enemy of the player: at war with their realm, or on its way to one of their cities.
            view["foe"] = a.ai and (a.target_id in yours or (home is not None and home.polity_id in at_war))
            out.append(view)
        return out

    def _war_context(
        self,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        events: List[Tuple[str, str]],
    ) -> WarContext:
        def rebuild() -> None:
            active = [s for s in self._settlement_system.settlements.values() if s.status != "abandoned"]
            self._governance_system._rebuild_territory_cells(active, self._active_tiles)
            self._rev_civic += 1

        self._military.travelling = set(self._trade_system.active_caravan_by_merchant)
        return WarContext(
            tick=self._clock.tick,
            world_id=self._active_world.id,
            seed=self._active_world.seed,
            theme=self._active_world.world_theme,
            tiles=self._active_tiles,
            ss=self._settlement_system,
            citizen_by_id=self._citizen_by_id,
            monsters=self._monsters,
            combat=self._combat_system,
            crafting=self._crafting_system,
            fauna=self._fauna_system,
            governance=self._governance_system,
            conflicts=self._conflict_system,
            dirty_citizens=self._dirty_citizens,
            dirty_monsters=self._dirty_monsters,
            dirty_tiles=self._dirty_tiles,
            notifications=notifications,
            events=events,
            bury=lambda c, cause: self._bury_fallen(c, cause, notifications, events),
            rebuild_territory=rebuild,
            combat_records=self._pending_combat_records,
            diplomacy=self._diplomacy,
            dirty_diplomacy=self._dirty_diplomacy,
            yours=self._kingdoms.your_cities(),
        )

    def get_goal_choices(self, settlement_id: str) -> Optional[List[GoalChoice]]:
        s = self._settlement_system.settlements.get(settlement_id) if self._settlement_system else None
        if s is None or s.status == "abandoned":
            return None
        return self._goals.choices(self._settlement_system, s)

    def _battles(self) -> Set[FrozenSet[str]]:
        """Pairs of realms with an army on its way to, or in front of, the other's cities."""
        out: Set[FrozenSet[str]] = set()
        cities = self._settlement_system.settlements
        for a in self._military.armies.values():
            home, goal = cities.get(a.home_settlement_id), cities.get(a.target_id or "")
            if a.side == "city" and home and goal and home.polity_id and goal.polity_id:
                out.add(frozenset((home.polity_id, goal.polity_id)))
        return out

    def _bury_fallen(
        self,
        victim: CitizenData,
        cause: str,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        events: List[Tuple[str, str]],
    ) -> None:
        """Record a death in war and settle everything the person leaves behind."""
        tick = self._clock.tick
        if victim.life_status == "alive":
            victim.life_status = "deceased"
            victim.death_tick = tick
            victim.cause_of_death = cause
            victim.decision_reason = f"Fell in war ({cause})."
            victim.milestones.insert(0, CitizenPersonalEvent(tick=tick, message=f"Fell in war ({cause})."))
        victim.health = 0.0
        victim.current_action = "deceased"
        self._bloodlines_system.handle_partner_death(victim, self._citizen_by_id, tick, self._dirty_citizens)
        self._trade_system.handle_merchant_death(victim, tick, self._dirty_citizens)
        self._wealth_system.settle_inheritance(
            self._active_world.id, victim, self._citizen_by_id, tick, notifications, events, self._dirty_citizens
        )
        self._citizen_system.spatial.remove(victim.id)
        ss = self._settlement_system
        home = ss.settlements.get(victim.home_settlement_id or "")
        if home is not None and home.id in ss.residents_by_settlement:
            ss.residents_by_settlement[home.id] = [r for r in ss.residents_by_settlement[home.id] if r.id != victim.id]
            home.resident_count = len(ss.residents_by_settlement[home.id])
            ss.dirty_settlements.add(home.id)
        self._living_citizens = [c for c in self._living_citizens if c.id != victim.id]
        self._deceased_citizens.append(victim)
        self._dirty_citizens.add(victim.id)

    def get_active_tiles_snapshot(self) -> Optional[ActiveTilesSnapshot]:
        if self._active_world is None:
            return None
        sim_hash = self._ensure_sim_hash()
        snap = self._clock.snapshot()
        return ActiveTilesSnapshot(
            world_id=self._active_world.id,
            tick=snap.tick,
            clock=snap,
            tiles=self._active_tiles,
            summary=self._active_world.summary,
            climate=self._climate_telemetry,
            events=self._active_events,
            climate_history=self._climate_history,
            population_history=self._population_history,
            autosave=self._autosave,
            citizens=self._living_citizens + self._deceased_citizens,
            population=self._population_summary,
            civic=self._civic_summary,
            notifications=self._notifications[:60],
            performance=self._get_performance_telemetry(),
            simulation_hash=sim_hash,
        )

    def get_settlements(self) -> List[SettlementData]:
        if self._settlement_system is None:
            return []
        return sorted(
            self._settlement_system.settlements.values(),
            key=lambda s: (s.status == "abandoned", -s.resident_count, s.id),
        )

    def get_settlement_detail(self, settlement_id: str) -> Optional[SettlementDetailResponse]:
        if self._settlement_system is None or self._governance_system is None or self._guild_system is None:
            return None
        sett = self._settlement_system.settlements.get(settlement_id)
        if sett is None:
            return None
        buildings = sorted(
            self._settlement_system.buildings_by_settlement.get(settlement_id, []),
            key=lambda b: (b.status == "abandoned", b.status == "under_construction", b.id),
        )
        farms = sorted(
            self._settlement_system.farms_by_settlement.get(settlement_id, []),
            key=lambda f: f.id,
        )
        residents = sorted(
            self._settlement_system.residents_by_settlement.get(settlement_id, []),
            key=lambda c: (-c.level, c.id),
        )
        guilds = [g for g in self._guild_system.guilds.values() if g.home_settlement_id == settlement_id]
        polity = self._governance_system.polities.get(sett.polity_id) if sett.polity_id else None
        market_items = (
            self._crafting_system.get_owned_items("settlement", settlement_id)
            if self._crafting_system
            else []
        )
        trade_routes = (
            [
                r
                for r in self._trade_system.routes.values()
                if r.settlement_a_id == settlement_id or r.settlement_b_id == settlement_id
            ]
            if self._trade_system
            else []
        )
        return SettlementDetailResponse(
            settlement=sett,
            buildings=buildings,
            farms=farms,
            residents=residents,
            guilds=guilds,
            polity=polity,
            market_items=market_items,
            trade_routes=trade_routes,
            technologies=list(self._settlement_tech_records.get(settlement_id, [])),
            research_projects=[p for p in self._research_projects.values() if p.settlement_id == settlement_id],
            magitech_devices=[d for d in self._magitech_devices.values() if d.settlement_id == settlement_id],
        )

    def get_polities(self) -> List[PolityData]:
        if self._governance_system is None:
            return []
        return sorted(
            self._governance_system.polities.values(),
            key=lambda p: (p.status != "active", -p.total_population, p.id),
        )

    def get_guilds(self) -> List[GuildData]:
        if self._guild_system is None:
            return []
        return sorted(
            self._guild_system.guilds.values(),
            key=lambda g: (-g.member_count, -g.reputation, g.id),
        )

    def get_territory_cells(self) -> List[TerritoryCell]:
        if self._governance_system is None:
            return []
        return self._governance_system.territory_cells

    def get_economy_summary(self) -> EconomySummary:
        self._economy_summary = self._compute_economy_summary()
        return self._economy_summary

    def get_trade_routes(self) -> List[TradeRouteData]:
        if self._trade_system is None:
            return []
        return sorted(
            self._trade_system.routes.values(),
            key=lambda r: (-int(r.agreement_active), -r.trips_completed, -r.total_copper_volume, r.id),
        )

    def get_caravans(self) -> List[CaravanData]:
        if self._trade_system is None:
            return []
        return sorted(
            self._trade_system.caravans.values(),
            key=lambda cv: (cv.status not in ("outbound", "returning"), -cv.departed_tick, cv.id),
        )

    def get_items(
        self,
        rarity: Optional[str] = None,
        owner_type: Optional[str] = None,
        limit: int = 120,
    ) -> List[ItemInstance]:
        if self._crafting_system is None:
            return []
        rarity_order = {
            "divine": 6,
            "mythic": 5,
            "legendary": 4,
            "epic": 3,
            "rare": 2,
            "uncommon": 1,
            "common": 0,
        }
        items = list(self._crafting_system.items.values())
        if rarity:
            items = [it for it in items if it.rarity == rarity]
        if owner_type:
            items = [it for it in items if it.owner_type == owner_type]
        items.sort(key=lambda it: (-rarity_order.get(it.rarity, 0), -it.quality, -it.created_tick, it.id))
        return items[: max(1, min(500, limit))]

    def get_market_transactions(self, limit: int = 120) -> List[MarketTransactionData]:
        if self._economy_system is None:
            return []
        return self._economy_system.transactions[: max(1, min(250, limit))]

    def get_unclaimed_estates(self) -> List[UnclaimedEstateData]:
        if self._wealth_system is None:
            return []
        return sorted(
            self._wealth_system.unclaimed_estates.values(),
            key=lambda ue: (ue.status != "unclaimed", -ue.death_tick, ue.id),
        )

    def get_arcana_summary(self) -> ArcanaSummary:
        self._arcana_summary = self._compute_arcana_summary()
        return self._arcana_summary

    def get_research_projects(self, status: Optional[str] = None) -> List[ResearchProjectData]:
        projs = list(self._research_projects.values())
        if status:
            projs = [p for p in projs if p.status == status]
        projs.sort(key=lambda p: (p.status != "active", -p.started_tick, p.id))
        return projs

    def get_magitech_devices(self) -> List[MagitechDeviceData]:
        return sorted(
            self._magitech_devices.values(),
            key=lambda d: (d.status != "active", -d.cycles_operated, d.id),
        )

    def get_historical_discoveries(self, kind: Optional[str] = None) -> List[HistoricalDiscoveryRecord]:
        items = list(self._historical_discoveries)
        if kind:
            items = [d for d in items if d.kind == kind]
        items.sort(key=lambda d: (-d.tick, d.id))
        return items

    def get_artifacts(self, limit: int = 80) -> List[ItemInstance]:
        if self._crafting_system is None:
            return []
        rarity_order = {"divine": 6, "mythic": 5, "legendary": 4, "epic": 3, "rare": 2, "uncommon": 1, "common": 0}
        arts = [
            it
            for it in self._crafting_system.items.values()
            if it.enchantment_id is not None
            or it.rarity in ("legendary", "mythic")
            or it.cultural_significance in ("cherished_heirloom", "historic_relic")
        ]
        arts.sort(key=lambda it: (-rarity_order.get(it.rarity, 0), -(1 if it.enchantment_id else 0), -it.quality, it.id))
        return arts[: max(1, min(250, limit))]

    def get_awakened_citizens(self, discipline: Optional[str] = None, limit: int = 100) -> List[CitizenData]:
        mages = [c for c in self._living_citizens if c.magical_awakened]
        if discipline:
            mages = [c for c in mages if c.primary_discipline == discipline or any(s.skill_id == f"magic_{discipline}" for s in c.skills)]
        mages.sort(key=lambda c: (-len(c.known_spells), -c.spells_cast_count, -c.level, c.id))
        return mages[: max(1, min(300, limit))]

    def _filter_citizens(
        self,
        species_id: Optional[str] = None,
        life_status: Optional[str] = None,
        life_stage: Optional[str] = None,
        generation: Optional[int] = None,
        class_designation: Optional[str] = None,
        family_id: Optional[str] = None,
        settlement_id: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[CitizenData]:
        if life_status == "alive":
            items = list(self._living_citizens)
        elif life_status == "deceased":
            items = list(self._deceased_citizens)
        else:
            items = self._living_citizens + self._deceased_citizens

        if species_id:
            items = [c for c in items if c.species_id == species_id]
        if life_stage:
            items = [c for c in items if c.life_stage == life_stage]
        if generation is not None:
            items = [c for c in items if c.progression.generation == generation]
        if class_designation:
            items = [c for c in items if c.class_designation == class_designation]
        if family_id:
            items = [c for c in items if c.family_id == family_id]
        if settlement_id:
            items = [c for c in items if c.home_settlement_id == settlement_id]
        if search:
            q = search.strip().lower()
            if q:
                fams = self._bloodlines_system.families if self._bloodlines_system else {}
                items = [
                    c
                    for c in items
                    if q in c.name.lower()
                    or q in c.id.lower()
                    or q in c.class_designation.lower()
                    or q in c.occupation.lower()
                    or (c.family_id and c.family_id in fams and q in fams[c.family_id].surname.lower())
                ]
        items.sort(key=lambda c: (0 if c.life_status == "alive" else 1, -c.level, c.id))
        return items

    def get_active_citizens(
        self,
        species_id: Optional[str] = None,
        life_status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[CitizenData]:
        return self._filter_citizens(
            species_id=species_id, life_status=life_status, search=search
        )

    def get_paginated_citizens(
        self,
        species_id: Optional[str] = None,
        life_status: Optional[str] = None,
        life_stage: Optional[str] = None,
        generation: Optional[int] = None,
        class_designation: Optional[str] = None,
        family_id: Optional[str] = None,
        settlement_id: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        limit: int = 50,
    ) -> PaginatedCitizensResponse:
        filtered = self._filter_citizens(
            species_id=species_id,
            life_status=life_status,
            life_stage=life_stage,
            generation=generation,
            class_designation=class_designation,
            family_id=family_id,
            settlement_id=settlement_id,
            search=search,
        )
        total = len(filtered)
        limit = max(1, min(200, limit))
        pages = max(1, (total + limit - 1) // limit)
        page = max(1, min(pages, page))
        start = (page - 1) * limit
        return PaginatedCitizensResponse(
            items=filtered[start : start + limit],
            total=total,
            page=page,
            limit=limit,
            pages=pages,
        )

    def get_citizen_detail(self, citizen_id: str) -> Optional[CitizenDetailResponse]:
        citizen = self._citizen_by_id.get(citizen_id)
        if citizen is None:
            return None
        surname = None
        home_name = None
        guild_name = None
        relationships = []
        family_members = []
        mentorships = []
        household_copper = 0
        if self._bloodlines_system is not None:
            if citizen.family_id and citizen.family_id in self._bloodlines_system.families:
                fam = self._bloodlines_system.families[citizen.family_id]
                surname = fam.surname
                household_copper = fam.treasury_copper
            relationships = self._bloodlines_system.get_relationships_for(
                citizen_id, self._citizen_by_id
            )
            family_members = self._bloodlines_system.get_family_members_for(
                citizen, self._citizen_by_id
            )
            mentorships = self._bloodlines_system.get_mentorships_for(
                citizen_id, self._citizen_by_id
            )
        if self._settlement_system is not None and citizen.home_settlement_id:
            hs = self._settlement_system.settlements.get(citizen.home_settlement_id)
            if hs is not None:
                home_name = hs.name
        if self._guild_system is not None and citizen.guild_id:
            g = self._guild_system.guilds.get(citizen.guild_id)
            if g is not None:
                guild_name = g.name
        owned_items = (
            self._crafting_system.get_owned_items("citizen", citizen_id)
            if self._crafting_system
            else []
        )
        army = self._military.armies.get(citizen.party_id or "")
        party_name = army.name if army else None
        active_quest_title = None
        if citizen.party_id and citizen.party_id in self._parties:
            pt = self._parties[citizen.party_id]
            party_name = pt.name
            if pt.active_quest_id and pt.active_quest_id in self._quests:
                active_quest_title = self._quests[pt.active_quest_id].title
        theme = self._active_world.world_theme if self._active_world else "high_fantasy_isekai"
        c_profile = self._combat_system.compute_citizen_combat_profile(citizen, self._crafting_system, theme)
        c_records = [cr for cr in self._combat_records if citizen_id in cr.attacker_ids][:15]
        return CitizenDetailResponse(
            citizen=citizen,
            family_surname=surname,
            home_settlement_name=home_name,
            guild_name=guild_name,
            relationships=relationships,
            family_members=family_members,
            mentorships=mentorships,
            owned_items=owned_items,
            household_copper=household_copper,
            party_name=party_name,
            active_quest_title=active_quest_title,
            combat_rating=c_profile.combat_rating,
            combat_records=c_records,
        )

    def get_family_tree(self, citizen_id: str) -> Optional[FamilyTreeResponse]:
        if self._bloodlines_system is None:
            return None
        return self._bloodlines_system.build_family_tree(citizen_id, self._citizen_by_id)

    def get_notifications(
        self,
        category: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 120,
    ) -> List[SystemNotification]:
        if self._active_world is None:
            return []
        return self._repo.get_notifications(
            self._active_world.id, limit=limit, category=category, search=search
        )

    def get_clock_state(self) -> ClockState:
        return self._clock.snapshot()

    def get_climate_telemetry(self) -> ClimateTelemetry:
        return self._climate_telemetry

    def get_population_summary(self) -> PopulationSummary:
        return self._population_summary

    def get_civic_summary(self) -> CivicSummary:
        return self._civic_summary

    def get_autosave_status(self) -> AutosaveStatus:
        return self._autosave

    def get_performance_telemetry(self) -> PerformanceTelemetry:
        return self._get_performance_telemetry()

    def _compute_otherworld_summary(self) -> OtherworldSummary:
        if self._active_world is None:
            return OtherworldSummary()
        all_c = self._living_citizens + self._deceased_citizens
        ow_all = [c for c in all_c if c.origin_kind != "native"]
        ow_living = [c for c in self._living_citizens if c.origin_kind != "native" and c.life_status == "alive"]
        ledger = self._settlement_system.ledger if self._settlement_system is not None else None
        unclaimed_exp = (
            sum(
                1
                for e in self._wealth_system.unclaimed_estates.values()
                if e.status == "unclaimed" and e.id.startswith("est-party-")
            )
            if self._wealth_system is not None
            else 0
        )
        return OtherworldSummary(
            otherworld_enabled=bool(self._active_world.otherworld_enabled),
            observer_mode=self._active_world.observer_mode,
            intervention_count=int(self._active_world.intervention_count),
            otherworlders_living=len(ow_living),
            otherworlders_total=len(ow_all),
            summoned_total=sum(1 for c in ow_all if c.origin_kind == "summoned"),
            reincarnated_total=sum(1 for c in ow_all if c.origin_kind == "reincarnated"),
            transmigrated_total=sum(1 for c in ow_all if c.origin_kind == "transmigrated"),
            active_sanctuaries=len(self._sanctuary_wards),
            unclaimed_expedition_estates=unclaimed_exp,
            hall_of_legends_count=len(self._hall_entries),
            chronicles_count=len(self._chronicles),
            observer_resources_granted=int(ledger.observer_resources_granted) if ledger else 0,
            observer_mana_injected=round(float(ledger.observer_mana_injected), 2) if ledger else 0.0,
            observer_mana_drained=round(float(ledger.observer_mana_drained), 2) if ledger else 0.0,
            expedition_estates_recovered=int(ledger.expedition_estates_recovered) if ledger else 0,
        )

    def set_otherworld_enabled(self, world_id: str, enabled: bool, confirmed: bool = False) -> WorldMetadata:
        """Explicitly opt an existing High Fantasy-Isekai world into or out of Otherworlder arrivals."""
        if not confirmed:
            raise ValueError("Explicit observer confirmation is required to change Otherworlder arrival settings.")
        if self._active_world is None or self._active_world.id != world_id:
            loaded = self.load_world(world_id)
            if loaded is None or self._active_world is None:
                raise ValueError(f"World '{world_id}' not found.")
        if enabled and self._active_world.world_theme != "high_fantasy_isekai":
            raise ValueError("Otherworlder arrivals are restricted strictly to High Fantasy-Isekai worlds.")
        updated = self._repo.update_otherworld_flags(world_id, otherworld_enabled=enabled)
        self._active_world = updated
        msg = (
            f"Observer enabled Otherworlder arrivals beyond the Veil at tick {self._clock.tick}."
            if enabled
            else f"Observer disabled new organic Otherworlder arrivals at tick {self._clock.tick}."
        )
        self._active_events = self._repo.add_event(world_id, self._clock.tick, "OTHERWORLD", msg)
        self._otherworld_summary = self._compute_otherworld_summary()
        self._broadcast_world_changed()
        return self._active_world

    def get_otherworlder_registry(self) -> List[OtherworlderRecordData]:
        if self._active_world is None or self._settlement_system is None:
            return []
        return self._otherworld_system.build_otherworlder_registry(
            all_citizens=self._living_citizens + self._deceased_citizens,
            citizen_by_id=self._citizen_by_id,
            settlements=self._settlement_system.settlements,
            bloodlines=self._bloodlines_system,
        )

    def set_observer_mode(
        self, world_id: str, mode: ObserverModeType, confirmed: bool = False
    ) -> WorldMetadata:
        """Toggle Observe Only <-> Intervention Enabled (requires explicit confirmation)."""
        if not confirmed:
            raise ValueError("Explicit observer confirmation is required to change Observer Mode.")
        if self._active_world is None or self._active_world.id != world_id:
            loaded = self.load_world(world_id)
            if loaded is None or self._active_world is None:
                raise ValueError(f"World '{world_id}' not found.")
        updated = self._repo.update_otherworld_flags(world_id, observer_mode=mode)
        self._active_world = updated
        msg = (
            f"Observer unlocked Intervention Mode at tick {self._clock.tick}. All interventions will be permanently audited."
            if mode == "intervention_enabled"
            else f"Observer returned world to Observe Only mode at tick {self._clock.tick}."
        )
        self._active_events = self._repo.add_event(
            world_id, self._clock.tick, "OBSERVER_MODE", msg
        )
        self._otherworld_summary = self._compute_otherworld_summary()
        self._broadcast_world_changed()
        return self._active_world

    def execute_intervention(
        self, world_id: str, req: ExecuteInterventionRequest
    ) -> ObserverInterventionData:
        """Execute a strictly bounded, confirmed, immutably audited Observer Intervention."""
        if self._active_world is None or self._active_world.id != world_id:
            loaded = self.load_world(world_id)
            if loaded is None or self._active_world is None:
                raise ValueError(f"World '{world_id}' not found.")
        if self._settlement_system is None or self._citizen_system is None:
            raise RuntimeError("Simulation subsystems are not initialized for active world.")

        notifs: List[Tuple[NotificationCategoryType, str, str, Optional[str]]] = []
        city_action = req.intervention_type in _CITY_ACTIONS
        city_events: List[Tuple[str, str]] = []
        if city_action:
            record, new_citizens = self._execute_city_action(req, notifs, city_events)
            new_citizen = None
            sanctuaries_changed = False
            for nc in new_citizens:
                self._living_citizens.append(nc)
                self._citizen_by_id[nc.id] = nc
                self._citizen_system.spatial.add(nc.id, nc.x, nc.y)
                self._dirty_citizens.add(nc.id)
        elif req.intervention_type in ("add_citizens", "found_settlement", "build_road"):
            record, new_citizens = self._execute_sovereign_intervention(req, notifs)
            if req.intervention_type == "found_settlement" and record.target_id in self._settlement_system.settlements:
                self._kingdoms.adopt(self._war_context(notifs, city_events), self._settlement_system.settlements[record.target_id])
            new_citizen = None
            sanctuaries_changed = False
            for nc in new_citizens:
                self._living_citizens.append(nc)
                self._citizen_by_id[nc.id] = nc
                self._citizen_system.spatial.add(nc.id, nc.x, nc.y)
                self._dirty_citizens.add(nc.id)
        else:
            record, new_citizen, sanctuaries_changed = self._intervention_system.execute_intervention(
                req=req,
                world=self._active_world,
                tick=self._clock.tick,
                tiles=self._active_tiles,
                living_citizens=self._living_citizens,
                citizen_by_id=self._citizen_by_id,
                settlements=self._settlement_system.settlements,
                sanctuary_wards=self._sanctuary_wards,
                species_registry=self._species_registry,
                progression=self._progression,
                ledger=self._settlement_system.ledger,
                dirty_tiles=self._dirty_tiles,
                dirty_citizens=self._dirty_citizens,
                dirty_settlements=self._settlement_system.dirty_settlements,
                notifications=notifs,
            )

        if new_citizen is not None:
            self._living_citizens.append(new_citizen)
            self._citizen_by_id[new_citizen.id] = new_citizen
            self._citizen_system.spatial.add(new_citizen.id, new_citizen.x, new_citizen.y)
            self._dirty_citizens.add(new_citizen.id)
        if sanctuaries_changed:
            self._sanctuaries_dirty = True

        new_count = self._active_world.intervention_count + 1
        updated_world = self._repo.update_otherworld_flags(
            world_id, intervention_count=new_count
        )
        self._active_world = updated_world
        self._repo.save_intervention(record)
        self._interventions.insert(0, record)
        if sanctuaries_changed:
            self._repo.save_sanctuary_wards(world_id, list(self._sanctuary_wards.values()))
            self._sanctuaries_dirty = False

        self._active_events = self._repo.add_events_with_ticks(
            world_id,
            [(self._clock.tick, "INTERVENTION", f"[INTERVENTION] {record.effect_summary}")]
            + [(self._clock.tick, cat, msg) for cat, msg in city_events],
        )
        if notifs:
            inserted = self._repo.add_notifications_bulk(
                world_id,
                self._clock.tick,
                [(cat, title, msg, cid) for cat, title, msg, cid in notifs],
            )
            self._notifications = (inserted[::-1] + self._notifications)[:150]

        self._sim_hash_dirty = True
        self._rev_civic += 1
        self._rev_events += 1
        self._ensure_sim_hash()
        self._population_summary = compute_population_summary(
            self._living_citizens, self._deceased_citizens, self._active_world.awakened
        )
        self._civic_summary = self._compute_civic_summary()
        self._otherworld_summary = self._compute_otherworld_summary()
        if city_action:
            # Building is a rapid-fire activity: save only what changed, and nudge clients instead of reloading them.
            self._flush_persistence(log_event=False)
            self._broadcast_clock(force=True)
        else:
            self._flush_persistence(log_event=False, force_full=True)
            self._broadcast_world_changed()
        return record

    def _city_blocked_tiles(self) -> Dict[Tuple[int, int], str]:
        blocked: Dict[Tuple[int, int], str] = {}
        if self._road_system is not None:
            for rd in self._road_system.roads.values():
                if rd.status != "abandoned":
                    blocked.update(((t[0], t[1]), "road") for t in rd.tiles)
        if self._dungeon is not None and self._dungeon.discovered:
            blocked[(self._dungeon.x, self._dungeon.y)] = "dungeon"
        return blocked

    def get_city_build_options(self, settlement_id: str, free: bool = False) -> Optional[CityBuildOptions]:
        ss = self._settlement_system
        s = ss.settlements.get(settlement_id) if ss is not None else None
        if ss is None or s is None or s.status == "abandoned" or self._active_world is None:
            return None
        options = city_management.build_options(
            ss, s, self._active_tiles, self._city_blocked_tiles(), self._active_world.world_theme, free
        )
        self._military.travelling = set(self._trade_system.active_caravan_by_merchant)
        options.units = self._military.unit_options(ss, s, free)
        options.recruits = len(self._military.recruits(ss, s))
        return options

    def _execute_city_action(
        self,
        req: ExecuteInterventionRequest,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
        events: List[Tuple[str, str]],
    ) -> Tuple[ObserverInterventionData, List[CitizenData]]:
        """Player-directed city building (v1.1), audited like every other intervention."""
        assert self._active_world is not None and self._settlement_system is not None
        world = self._active_world
        ss = self._settlement_system
        tick = self._clock.tick
        if world.observer_mode != "intervention_enabled":
            raise PermissionError("City building is off for this world. Turn it on first.")
        if not req.confirmed:
            raise ValueError("Every observer intervention requires explicit confirmation (confirmed=true).")

        ss.breached_tiles = self._military.breached_tiles()
        s = city_management.require_city(ss, req.target_settlement_id)
        action = req.intervention_type
        if action not in ("set_rivals", "offer_peace") and not (action == "set_goal" and req.goal is None):
            self._kingdoms.require_yours(s)
        x, y = s.x, s.y
        params: Dict[str, Any] = {"free": True} if req.free else {}
        delta: Dict[str, Any] = {}
        settlers: List[CitizenData] = []

        if action == "place_building":
            b = city_management.place_building(
                ss, s, req.building_type, req.x, req.y, self._active_tiles,
                self._city_blocked_tiles(), world.world_theme, req.free, tick,
            )
            if req.free:
                ss.complete_building(s, b, tick, notifications, events)
            x, y = b.x, b.y
            params.update(building_id=b.id, building_type=b.building_type)
            delta = {f"spent_{m}": q for m, q in (b.materials_paid or {}).items()}
            summary = f"Observer {'raised' if req.free else 'ordered'} a {b.name} in {s.name} at ({x},{y})."
        elif action in ("demolish_building", "repair_building", "prioritize_building"):
            b = city_management.require_building(ss, s, req.building_id)
            x, y = b.x, b.y
            params.update(building_id=b.id, building_type=b.building_type)
            if action == "demolish_building":
                returned = city_management.demolish_building(ss, s, b, tick)
                delta = {f"returned_{m}": q for m, q in returned.items()}
                summary = f"Observer removed the {b.name} in {s.name} at ({x},{y})."
            elif action == "repair_building":
                spent = city_management.repair_building(ss, s, b, req.free, tick)
                delta = {f"spent_{m}": q for m, q in spent.items()}
                summary = f"Observer repaired the {b.name} in {s.name} at ({x},{y})."
            else:
                if b.status != "under_construction":
                    raise ValueError(f"{b.name} is already built.")
                s.management.priority_building_id = b.id
                ss.dirty_settlements.add(s.id)
                summary = f"Observer asked {s.name} to build its {b.name} at ({x},{y}) next."
        elif action == "assign_workers":
            params["workers"] = city_management.set_workers(ss, s, req.workers)
            jobs = ", ".join(f"{n} {job}" for job, n in params["workers"].items()) or "none"
            summary = f"Observer set work assignments in {s.name}: {jobs}."
        elif action == "recruit_settlers":
            food_before = s.reserves.food
            count = city_management.charge_settlers(ss, s, req.population_count, req.free)
            settlers = self._spawn_observer_citizens(count, req.species_id, s.x, s.y, s, tick)
            ss._recompute_settlement_capacities(s)
            ss.dirty_settlements.add(s.id)
            params["count"] = len(settlers)
            delta = {"citizens_added": len(settlers), "spent_food": food_before - s.reserves.food}
            summary = f"Observer brought {len(settlers)} new settler{'' if len(settlers) == 1 else 's'} to {s.name}."
        elif action == "rename_settlement":
            name = " ".join((req.settlement_name or "").split())
            if not 1 <= len(name) <= 40:
                raise ValueError("A city name must be 1 to 40 characters long.")
            if any(o.id != s.id and o.name.lower() == name.lower() for o in ss.settlements.values()):
                raise ValueError(f"Another settlement is already called {name}.")
            old, s.name = s.name, name
            params.update(old_name=old, new_name=name)
            ss.add_history(s, tick, "RENAMED", f"{old} was renamed {name}.")
            summary = f"Observer renamed {old} to {name}."
        elif action == "place_walls":
            laid, problem = city_management.place_walls(
                ss, s, req.building_type, req.path, self._active_tiles,
                self._city_blocked_tiles(), world.world_theme, req.free, tick,
            )
            for b in laid:
                if req.free:
                    ss.complete_building(s, b, tick, [], [])
                for m, q in (b.materials_paid or {}).items():
                    delta[f"spent_{m}"] = delta.get(f"spent_{m}", 0) + q
            x, y = laid[0].x, laid[0].y
            params.update(building_type=laid[0].building_type, sections=len(laid), stopped=problem)
            summary = f"Observer ordered {len(laid)} section{'' if len(laid) == 1 else 's'} of {laid[0].name} in {s.name}."
        elif action == "train_soldiers":
            army, count = self._military.train(
                self._war_context(notifications, events), s, req.unit_type, req.population_count, req.army_id, req.free
            )
            params.update(army_id=army.id, unit=req.unit_type, count=count)
            summary = f"Observer enlisted {count} {req.unit_type if count == 1 else req.unit_type[:-3] + 'men' if req.unit_type.endswith('man') else req.unit_type + 's'} in {army.name}."
        elif action in ("command_army", "disband_army"):
            army = self._military.require(s, req.army_id)
            x, y = army.x, army.y
            params["army_id"] = army.id
            ctx = self._war_context(notifications, events)
            if action == "command_army":
                params["order"] = req.army_order
                summary = self._military.command(ctx, s, army, req.army_order, req.x, req.y, req.attack_city)
            else:
                count = self._military.disband(ctx, s, army)
                summary = f"Observer disbanded {army.name}; {count} returned to civilian life."
        elif action == "set_raids":
            s.management.raids = bool(req.raids)
            s.management.last_raid_tick = tick
            ss.dirty_settlements.add(s.id)
            params["raids"] = s.management.raids
            summary = f"Raiders {'may now attack' if s.management.raids else 'will leave alone'} {s.name}."
        elif action == "set_rivals":
            params["rivals"] = req.rivals
            summary = self._kingdoms.set_level(self._war_context(notifications, events), s, req.rivals)
        elif action == "offer_peace":
            summary = self._kingdoms.offer_peace(self._war_context(notifications, events), s)
        elif action == "set_goal":
            params["goal"] = req.goal
            summary = self._goals.choose(self._war_context(notifications, events), s, req.goal) if req.goal else self._goals.give_up()
        else:  # set_auto_build
            s.management.auto_build = bool(req.auto_build)
            ss.dirty_settlements.add(s.id)
            params["auto_build"] = s.management.auto_build
            who = "residents may choose" if s.management.auto_build else "only the Observer chooses"
            summary = f"In {s.name}, {who} new buildings."

        record = ObserverInterventionData(
            id=f"intv-{tick}-{world.intervention_count + 1:04d}",
            world_id=world.id,
            tick=tick,
            intervention_type=action,
            target_type="settlement",
            target_id=s.id,
            x=x,
            y=y,
            parameters=params,
            effect_summary=summary,
            ledger_delta=delta,
            confirmed=True,
            created_at=utc_now_iso(),
        )
        return record, settlers

    def _next_citizen_seq(self) -> int:
        max_n = 0
        for cid in self._citizen_by_id:
            if cid.startswith("soul-"):
                try:
                    max_n = max(max_n, int(cid.rsplit("-", 1)[-1]))
                except ValueError:
                    pass
        return max_n + 1

    def _spawn_observer_citizens(
        self,
        count: int,
        species_id: Optional[str],
        tx: int,
        ty: int,
        target_settlement: Optional[SettlementData],
        tick: int,
    ) -> List[CitizenData]:
        assert self._active_world is not None and self._citizen_system is not None
        world = self._active_world
        allowed_sp = self._species_registry.list_all(world.world_theme, include_aquatic=True)
        allowed_ids = {s.id for s in allowed_sp}
        if species_id and species_id != "balanced":
            if species_id not in allowed_ids:
                raise ValueError(
                    f"Species '{species_id}' is not enabled for theme '{world.world_theme}'."
                )
            alloc_mode = "custom"
            weights = {species_id: count}
        else:
            alloc_mode = "balanced"
            weights = None

        # Use deterministic sub-seed derived from world seed, tick & intervention count
        spawn_seed = f"{world.seed}-intv-{tick}-{world.intervention_count + 1}"
        temp_cs = CitizenSystem(
            spawn_seed,
            world.width,
            world.height,
            self._species_registry,
            self._progression,
            self._bloodlines_system,
        )
        raw_citizens = temp_cs.awaken_founders(
            world.id,
            self._active_tiles,
            tick,
            world.world_theme,
            count,
            alloc_mode,
            weights,
        )

        # Find passable land tiles within radius 0..3 around (tx, ty)
        land_spots: List[Tuple[int, int]] = []
        for rad in range(0, 4):
            for dy in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if max(abs(dx), abs(dy)) != rad:
                        continue
                    nx, ny = tx + dx, ty + dy
                    if 0 <= nx < world.width and 0 <= ny < world.height:
                        if self._active_tiles[ny * world.width + nx].biome != "water":
                            land_spots.append((nx, ny))
        if not land_spots:
            land_spots = [(tx, ty)]

        seq = self._next_citizen_seq()
        year = self._clock.snapshot().year
        out: List[CitizenData] = []
        for idx, c in enumerate(raw_citizens):
            px, py = land_spots[idx % len(land_spots)]
            new_id = f"soul-{seq + idx:04d}"
            c.id = new_id
            c.x = px
            c.y = py
            c.recent_positions = [[px, py]]
            c.observer_influenced = True
            c.progression.origin_tag = f"Observer-Introduced (Year {year})"
            if target_settlement is not None:
                c.home_settlement_id = target_settlement.id
                c.home_x = target_settlement.x
                c.home_y = target_settlement.y
                if self._settlement_system is not None:
                    self._settlement_system.residents_by_settlement.setdefault(
                        target_settlement.id, []
                    ).append(c)
            c.milestones.insert(
                0,
                CitizenPersonalEvent(
                    tick=tick,
                    message=f"Introduced to the world at ({px}, {py}) by Observer Intervention.",
                ),
            )
            out.append(c)

        if not world.awakened:
            self._repo.mark_world_awakened(world.id, tick)
            self._active_world = self._active_world.model_copy(
                update={"awakened": True, "awakening_tick": tick}
            )
        return out

    def _execute_sovereign_intervention(
        self,
        req: ExecuteInterventionRequest,
        notifications: List[Tuple[NotificationCategoryType, str, str, Optional[str]]],
    ) -> Tuple[ObserverInterventionData, List[CitizenData]]:
        """Phase B (v1.1): Bounded Observer Interventions for adding citizens & founding settlements/capitals."""
        assert self._active_world is not None
        assert self._settlement_system is not None and self._governance_system is not None
        world = self._active_world
        tick = self._clock.tick

        if world.observer_mode != "intervention_enabled":
            raise PermissionError(
                "World is in Observe Only mode. Explicitly enable Intervention Mode before issuing interventions."
            )
        if not req.confirmed:
            raise ValueError("Every observer intervention requires explicit confirmation (confirmed=true).")

        iid = f"intv-{tick}-{world.intervention_count + 1:04d}"
        now_iso = utc_now_iso()

        if req.intervention_type == "build_road":
            if self._road_system is None:
                raise RuntimeError("RoadSystem is not initialized for active world.")
            if not req.target_settlement_id or not req.target_settlement_b_id:
                raise ValueError("Two active settlements (target_settlement_id and target_settlement_b_id) are required.")
            sa = self._settlement_system.settlements.get(req.target_settlement_id)
            sb = self._settlement_system.settlements.get(req.target_settlement_b_id)
            if sa is None or sb is None or sa.status == "abandoned" or sb.status == "abandoned":
                raise ValueError("Both target settlements must exist and be active.")
            rtype = req.road_type or "stone_road"
            rd = self._road_system.create_observer_road(
                world_id=world.id,
                sa=sa,
                sb=sb,
                tiles=self._active_tiles,
                tick=tick,
                road_type=rtype,
            )
            summary = f"Observer constructed {rtype.replace('_', ' ')} '{rd.id}' linking {sa.name} and {sb.name} ({len(rd.tiles)} tiles)."
            notifications.append(("OBSERVER_INTERVENTION", "OBSERVER — ROAD CONSTRUCTED", summary, None))
            record = ObserverInterventionData(
                id=iid,
                world_id=world.id,
                tick=tick,
                intervention_type="build_road",
                target_type="settlement",
                target_id=rd.id,
                x=sa.x,
                y=sa.y,
                parameters={
                    "road_id": rd.id,
                    "settlement_a_id": sa.id,
                    "settlement_b_id": sb.id,
                    "road_type": rtype,
                    "tile_count": len(rd.tiles),
                },
                effect_summary=summary,
                ledger_delta={"road_tiles_built": len(rd.tiles)},
                confirmed=True,
                created_at=now_iso,
            )
            return record, []

        if req.intervention_type == "add_citizens":
            count = max(1, min(50, int(req.population_count or 5)))
            target_s: Optional[SettlementData] = None
            if req.target_settlement_id:
                target_s = self._settlement_system.settlements.get(req.target_settlement_id)
                if target_s is None or target_s.status == "abandoned":
                    raise ValueError("Selected settlement not found or abandoned.")
                tx, ty = target_s.x, target_s.y
            elif req.x is not None and req.y is not None:
                tx, ty = int(req.x), int(req.y)
            else:
                first_s = next(
                    (s for s in self._settlement_system.settlements.values() if s.status != "abandoned"),
                    None,
                )
                if first_s is not None:
                    target_s = first_s
                    tx, ty = first_s.x, first_s.y
                else:
                    lt = next((t for t in self._active_tiles if t.biome != "water"), self._active_tiles[0])
                    tx, ty = lt.x, lt.y

            if not (0 <= tx < world.width and 0 <= ty < world.height):
                raise ValueError(f"Coordinates ({tx},{ty}) are out of bounds.")
            if self._active_tiles[ty * world.width + tx].biome == "water":
                raise ValueError(f"Cannot place citizens on impassable water tile ({tx},{ty}).")

            spawned = self._spawn_observer_citizens(count, req.species_id, tx, ty, target_s, tick)
            if target_s is not None:
                target_s.resident_count = len(
                    self._settlement_system.residents_by_settlement.get(target_s.id, [])
                )
                self._settlement_system.dirty_settlements.add(target_s.id)

            sp_label = req.species_id if (req.species_id and req.species_id != "balanced") else "balanced species"
            loc_label = f"{target_s.name} ({tx},{ty})" if target_s else f"sector ({tx},{ty})"
            summary = f"Observer introduced {len(spawned)} {sp_label} citizens at {loc_label}."
            notifications.append(
                ("OBSERVER_INTERVENTION", "OBSERVER — CITIZENS INTRODUCED", summary, spawned[0].id if spawned else None)
            )
            record = ObserverInterventionData(
                id=iid,
                world_id=world.id,
                tick=tick,
                intervention_type="add_citizens",
                target_type="settlement" if target_s else "tile",
                target_id=target_s.id if target_s else None,
                x=tx,
                y=ty,
                parameters={"count": len(spawned), "species_id": sp_label},
                effect_summary=summary,
                ledger_delta={"citizens_added": len(spawned)},
                confirmed=True,
                created_at=now_iso,
            )
            return record, spawned

        # ---- found_settlement (supports uninhabited worlds before souls awaken!) ----
        if req.x is None or req.y is None:
            lt = next(
                (
                    t
                    for t in self._active_tiles
                    if t.biome != "water"
                    and not any(
                        s.x == t.x and s.y == t.y and s.status != "abandoned"
                        for s in self._settlement_system.settlements.values()
                    )
                ),
                None,
            )
            if lt is None:
                raise ValueError("No valid unoccupied land tile found on map.")
            tx, ty = lt.x, lt.y
        else:
            tx, ty = int(req.x), int(req.y)

        if not (0 <= tx < world.width and 0 <= ty < world.height):
            raise ValueError(f"Coordinates ({tx},{ty}) are out of bounds.")
        if self._active_tiles[ty * world.width + tx].biome == "water":
            raise ValueError(f"Cannot found a settlement on water tile ({tx},{ty}).")
        for existing_s in self._settlement_system.settlements.values():
            if existing_s.status != "abandoned" and existing_s.x == tx and existing_s.y == ty:
                raise ValueError(f"An active settlement '{existing_s.name}' already exists at ({tx},{ty}).")
        if (tx, ty) in self._settlement_system.occupied_building_tiles:
            raise ValueError(f"Another settlement already has a building at ({tx},{ty}).")

        tier: SettlementTierType = req.settlement_tier or "village"
        is_cap = bool(req.is_capital)
        sett_id = f"set-{self._settlement_system._next_settlement_seq:04d}"
        self._settlement_system._next_settlement_seq += 1

        raw_name = (req.settlement_name or "").strip()
        if not raw_name:
            raw_name = self._settlement_system._generate_settlement_name([], tick, tx, ty)

        tier_buildings: Dict[str, List[str]] = {
            "encampment": ["temporary_shelter"],
            "hamlet": ["temporary_shelter", "family_home", "well"],
            "village": ["family_home", "family_home", "well", "communal_hall", "storehouse"],
            "town": ["family_home", "family_home", "family_home", "well", "communal_hall", "storehouse", "granary", "marketplace", "basic_workshop"],
            "city": ["family_home", "family_home", "family_home", "family_home", "well", "communal_hall", "storehouse", "granary", "marketplace", "basic_workshop", "smeltery", "smithy", "learning_hall"],
        }
        tier_reserves: Dict[str, Tuple[int, int, int, int]] = {
            "encampment": (15, 15, 10, 5),
            "hamlet": (35, 35, 25, 15),
            "village": (60, 60, 45, 30),
            "town": (100, 100, 75, 55),
            "city": (160, 160, 120, 90),
        }
        r_food, r_water, r_timber, r_stone = tier_reserves.get(tier, (40, 40, 30, 20))
        reserves = SettlementReserves(
            food=r_food,
            water=r_water,
            timber=r_timber,
            stone=r_stone,
            food_capacity=max(80, r_food * 2),
            water_capacity=max(60, r_water * 2),
            material_capacity=max(120, (r_timber + r_stone) * 2),
        )
        # Audit starter reserves in ResourceLedger
        self._settlement_system.ledger.observer_resources_granted += (
            r_food + r_water + r_timber + r_stone
        )

        sett = SettlementData(
            id=sett_id,
            world_id=world.id,
            name=raw_name,
            tier=tier,
            status="active",
            is_capital=is_cap,
            x=tx,
            y=ty,
            founded_tick=tick,
            governance_type="elders_council" if tier in ("town", "city") else "informal_leadership",
            reserves=reserves,
            housing_capacity=0,
            resident_count=0,
        )

        # Place tier-appropriate completed starter buildings on nearby land tiles
        land_ring: List[Tuple[int, int]] = [(tx, ty)]
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = tx + dx, ty + dy
                if 0 <= nx < world.width and 0 <= ny < world.height:
                    if (nx, ny) in self._settlement_system.occupied_building_tiles:
                        continue
                    if self._active_tiles[ny * world.width + nx].biome != "water":
                        land_ring.append((nx, ny))

        b_list: List[BuildingData] = []
        housing_cap = 0
        for idx, btype in enumerate(tier_buildings.get(tier, ["temporary_shelter"])):
            bdef = self._settlement_system.building_registry.get(btype)
            bx, by = land_ring[idx % len(land_ring)]
            bid = f"bld-{self._settlement_system._next_building_seq:04d}"
            self._settlement_system._next_building_seq += 1
            bobj = BuildingData(
                id=bid,
                settlement_id=sett.id,
                building_type=btype,
                name=bdef.name if bdef else btype.replace("_", " ").title(),
                x=bx,
                y=by,
                status="complete",
                work_progress=float(bdef.work_required) if bdef else 10.0,
                work_required=float(bdef.work_required) if bdef else 10.0,
                condition=1.0,
                built_tick=tick,
                materials_paid={},
            )
            self._settlement_system.buildings[bid] = bobj
            self._settlement_system.occupied_building_tiles.add((bx, by))
            self._settlement_system.dirty_buildings.add(bid)
            b_list.append(bobj)
        self._settlement_system.buildings_by_settlement[sett.id] = b_list
        self._settlement_system.settlements[sett.id] = sett
        self._settlement_system.residents_by_settlement[sett.id] = []
        self._settlement_system._recompute_settlement_capacities(sett)
        self._settlement_system.add_history(
            sett,
            tick,
            "FOUNDING",
            f"Founded as a {tier.title()} by Observer Intervention.",
        )
        self._settlement_system.dirty_settlements.add(sett.id)

        polity_created_name: Optional[str] = None
        if is_cap:
            pol_id = f"pol-{self._governance_system._next_polity_seq:04d}"
            self._governance_system._next_polity_seq += 1
            pol_name = (req.polity_name or "").strip() or f"Realm of {sett.name}"
            pol_type: PolityType = (
                "kingdom" if tier == "city" else ("city_state" if tier == "town" else "independent_settlement")
            )
            pol_colors = ["#22D3EE", "#F59E0B", "#A78BFA", "#34D399", "#F43F5E", "#FB923C"]
            pol = PolityData(
                id=pol_id,
                world_id=world.id,
                name=pol_name,
                polity_type=pol_type,
                capital_settlement_id=sett.id,
                founded_tick=tick,
                status="active",
                color=pol_colors[(self._governance_system._next_polity_seq - 2) % len(pol_colors)],
                member_settlement_ids=[sett.id],
                total_population=0,
            )
            self._governance_system.polities[pol_id] = pol
            self._governance_system.dirty_polities.add(pol_id)
            sett.polity_id = pol_id
            sett.polity_name = pol_name
            polity_created_name = pol_name

        # Optional initial founders (0..40); leave 0 to create an uninhabited settlement/city before awakening!
        spawned: List[CitizenData] = []
        init_pop = max(0, min(40, int(req.population_count or 0)))
        if init_pop > 0:
            spawned = self._spawn_observer_citizens(init_pop, req.species_id, tx, ty, sett, tick)
            sett.resident_count = len(spawned)
            sett.founder_ids = [c.id for c in spawned[:4]]
            if is_cap and sett.polity_id and sett.polity_id in self._governance_system.polities:
                self._governance_system.polities[sett.polity_id].total_population = len(spawned)

        # Rebuild territorial overlay immediately so borders appear on the map
        active_setts = [s for s in self._settlement_system.settlements.values() if s.status != "abandoned"]
        self._governance_system._rebuild_territory_cells(active_setts, self._active_tiles)

        cap_tag = f" (Capital of {polity_created_name})" if polity_created_name else ""
        pop_tag = f" with {len(spawned)} founders" if spawned else " (uninhabited — ready for future souls)"
        summary = f"Observer founded {tier.title()} '{sett.name}'{cap_tag} at ({tx},{ty}) with {len(b_list)} buildings{pop_tag}."
        notifications.append(
            ("OBSERVER_INTERVENTION", f"OBSERVER — {tier.upper()} FOUNDED", summary, spawned[0].id if spawned else None)
        )
        record = ObserverInterventionData(
            id=iid,
            world_id=world.id,
            tick=tick,
            intervention_type="found_settlement",
            target_type="settlement",
            target_id=sett.id,
            x=tx,
            y=ty,
            parameters={
                "settlement_name": sett.name,
                "tier": tier,
                "is_capital": is_cap,
                "polity_name": polity_created_name,
                "buildings_count": len(b_list),
                "initial_population": len(spawned),
                "species_id": req.species_id or "balanced",
            },
            effect_summary=summary,
            ledger_delta={
                "buildings_created": len(b_list),
                "citizens_added": len(spawned),
                "reserves_food": r_food,
                "reserves_water": r_water,
                "reserves_timber": r_timber,
                "reserves_stone": r_stone,
            },
            confirmed=True,
            created_at=now_iso,
        )
        return record, spawned

    def get_interventions(self, limit: int = 100) -> List[ObserverInterventionData]:
        if self._active_world is None:
            return []
        return self._interventions[:limit]

    def get_ollama_status(self) -> OllamaStatusResponse:
        return self._ollama_client.check_status()

    def configure_ollama(self, req: OllamaConfigRequest) -> OllamaStatusResponse:
        return self._ollama_client.configure(
            enabled=req.enabled,
            base_url=req.base_url,
            model=req.model,
        )

    def get_chronicles(self, limit: int = 50) -> List[ChronicleEntryData]:
        if self._active_world is None:
            return []
        return self._chronicles[:limit]

    def generate_chronicle(
        self, world_id: str, req: GenerateChronicleRequest
    ) -> ChronicleEntryData:
        """
        Generate a strictly read-only historical chronicle (100% offline deterministic by default,
        with optional local loopback Ollama polishing when explicitly enabled).
        Never modifies any simulation state, tick, citizen, tile, or simulation_hash.
        """
        if self._active_world is None or self._active_world.id != world_id:
            loaded = self.load_world(world_id)
            if loaded is None or self._active_world is None:
                raise ValueError(f"World '{world_id}' not found.")
        entry = self._chronicle_narrator.generate_chronicle(
            world=self._active_world,
            current_tick=self._clock.tick,
            scope=req.scope,
            style=req.style,
            start_tick=req.start_tick,
            end_tick=req.end_tick,
            subject_id=req.subject_id,
            use_ollama=req.use_ollama,
            living_citizens=self._living_citizens,
            deceased_citizens=self._deceased_citizens,
            citizen_by_id=self._citizen_by_id,
            families=self._bloodlines_system.families if self._bloodlines_system else {},
            settlements=self._settlement_system.settlements if self._settlement_system else {},
            polities=self._governance_system.polities if self._governance_system else {},
            items=self._crafting_system.items if self._crafting_system else {},
            discoveries=self._historical_discoveries,
            dungeon=self._dungeon,
            events=self._active_events,
            interventions=self._interventions,
            ollama_client=self._ollama_client,
            existing_count=len(self._chronicles),
        )
        self._repo.save_chronicle_entry(entry)
        self._chronicles.insert(0, entry)
        self._otherworld_summary = self._compute_otherworld_summary()
        return entry

    def refresh_hall_of_legends(self, persist: bool = True) -> List[HallOfLegendsEntryData]:
        if self._active_world is None:
            return []
        entries = self._hall_system.build_archive(
            world_id=self._active_world.id,
            current_tick=self._clock.tick,
            living_citizens=self._living_citizens,
            deceased_citizens=self._deceased_citizens,
            citizen_by_id=self._citizen_by_id,
            families=self._bloodlines_system.families if self._bloodlines_system else {},
            settlements=self._settlement_system.settlements if self._settlement_system else {},
            polities=self._governance_system.polities if self._governance_system else {},
            items=self._crafting_system.items if self._crafting_system else {},
            dungeon=self._dungeon,
        )
        self._hall_entries = entries
        if persist:
            self._repo.save_hall_of_legends(self._active_world.id, entries)
        self._otherworld_summary = self._compute_otherworld_summary()
        return entries

    def get_hall_of_legends(
        self,
        category: Optional[str] = None,
        organic_only: bool = False,
        search: Optional[str] = None,
    ) -> List[HallOfLegendsEntryData]:
        if self._active_world is None:
            return []
        entries = self.refresh_hall_of_legends(persist=False)
        out = entries
        if category and category != "all":
            out = [e for e in out if e.category == category]
        if organic_only:
            out = [e for e in out if e.origin_purity == "organic"]
        if search:
            q = search.strip().lower()
            out = [
                e
                for e in out
                if q in e.name.lower() or q in e.subtitle.lower() or q in e.summary.lower()
            ]
        return out

    def get_bloodline_lineage_summary(self, family_id: str) -> Optional[BloodlineLineageSummary]:
        if self._active_world is None or self._bloodlines_system is None:
            return None
        return self._hall_system.build_bloodline_lineage_summary(
            family_id=family_id,
            families=self._bloodlines_system.families,
            all_citizens=self._living_citizens + self._deceased_citizens,
            items=self._crafting_system.items if self._crafting_system else {},
        )

    def get_packed_tiles(self) -> Optional[PackedTilesResponse]:
        """Return compact columnar tile arrays (~10x smaller than JSON TileData[]) for large-map Canvas rendering."""
        if self._active_world is None:
            return None
        biome_lut = ["water", "plains", "forest", "desert", "mountain"]
        biome_map = {k: i for i, k in enumerate(biome_lut)}
        wk_lut = ["land", "saltwater", "lake", "spring", "oasis"]
        wk_map = {k: i for i, k in enumerate(wk_lut)}
        res_lut = ["none", "fish", "grain", "timber", "forage", "stone", "ore", "minerals", "clay"]
        res_map = {k: i for i, k in enumerate(res_lut)}
        cond_lut = [
            "normal",
            "frozen",
            "snowpack",
            "drought",
            "arid_heat",
            "monsoon_lush",
            "temperate_bloom",
        ]
        cond_map = {k: i for i, k in enumerate(cond_lut)}

        n = len(self._active_tiles)
        biome_arr = [0] * n
        wk_arr = [0] * n
        res_arr = [0] * n
        cond_arr = [0] * n
        elev_arr = [0] * n
        moist_arr = [0] * n
        temp_arr = [0] * n
        arid_arr = [0] * n
        fert_arr = [0] * n
        mconc_arr = [0] * n
        mres_arr = [0] * n
        mmax_arr = [0] * n
        fw_arr = [0] * n
        ramt_arr = [0] * n
        rmax_arr = [0] * n

        for i, t in enumerate(self._active_tiles):
            b_idx = biome_map.get(t.biome)
            if b_idx is None:
                b_idx = len(biome_lut)
                biome_lut.append(t.biome)
                biome_map[t.biome] = b_idx
            biome_arr[i] = b_idx

            wk_idx = wk_map.get(t.water_kind)
            if wk_idx is None:
                wk_idx = len(wk_lut)
                wk_lut.append(t.water_kind)
                wk_map[t.water_kind] = wk_idx
            wk_arr[i] = wk_idx

            r_key = t.resource_type or "none"
            r_idx = res_map.get(r_key)
            if r_idx is None:
                r_idx = len(res_lut)
                res_lut.append(r_key)
                res_map[r_key] = r_idx
            res_arr[i] = r_idx

            c_key = t.seasonal_condition or "normal"
            c_idx = cond_map.get(c_key)
            if c_idx is None:
                c_idx = len(cond_lut)
                cond_lut.append(c_key)
                cond_map[c_key] = c_idx
            cond_arr[i] = c_idx

            elev_arr[i] = int(round(t.elevation * 1000))
            moist_arr[i] = int(round(t.moisture * 1000))
            temp_arr[i] = int(round(t.temperature * 1000))
            arid_arr[i] = int(round(t.aridity * 1000))
            fert_arr[i] = int(round(t.fertility * 1000))
            mconc_arr[i] = int(round(t.mana_concentration * 1000))
            mres_arr[i] = int(round(t.mana_reserve if t.mana_reserve is not None else 0.0))
            mmax_arr[i] = int(round(t.max_mana_reserve if t.max_mana_reserve is not None else 0.0))
            fw_arr[i] = int(t.freshwater_amount)
            ramt_arr[i] = int(t.resource_amount)
            rmax_arr[i] = int(t.max_resource_amount)

        return PackedTilesResponse(
            world_id=self._active_world.id,
            width=self._active_world.width,
            height=self._active_world.height,
            tick=self._clock.tick,
            biome_lut=biome_lut,
            water_kind_lut=wk_lut,
            resource_lut=res_lut,
            condition_lut=cond_lut,
            biome=biome_arr,
            water_kind=wk_arr,
            resource_type=res_arr,
            seasonal_condition=cond_arr,
            elevation=elev_arr,
            moisture=moist_arr,
            temperature=temp_arr,
            aridity=arid_arr,
            fertility=fert_arr,
            mana_conc=mconc_arr,
            mana_reserve=mres_arr,
            max_mana_reserve=mmax_arr,
            freshwater=fw_arr,
            resource_amount=ramt_arr,
            max_resource_amount=rmax_arr,
        )

    def create_world(
        self,
        name: str,
        seed: Optional[str] = None,
        world_theme: WorldThemeType = DEFAULT_NEW_WORLD_THEME,
        otherworld_enabled: Optional[bool] = None,
        width: int = 64,
        height: int = 64,
        confirmed_large_world: bool = False,
    ) -> WorldFullState:
        if width != height or width not in ALLOWED_WORLD_SIZES:
            raise ValueError(
                f"Unsupported world dimensions {width}x{height}. Allowed square sizes: {ALLOWED_WORLD_SIZES}."
            )
        if width >= 256 and not confirmed_large_world:
            raise ValueError(
                "256x256 continental worlds (65,536 tiles) require explicit observer confirmation "
                "due to higher memory, save-time, and tick-latency demands."
            )
        if self._chronicle_status.active:
            self.cancel_chronicle()
        effective_seed = (seed or "").strip()
        if not effective_seed:
            effective_seed = f"PRM-{secrets.token_hex(4).upper()}"

        generated = generate_world(seed=effective_seed, width=width, height=height)
        sim_hash = compute_simulation_hash(generated.width, generated.height, generated.tiles, [])
        metadata, events = self._repo.create_world(
            name=name,
            generated=generated,
            autosave_interval=DEFAULT_AUTOSAVE_INTERVAL,
            world_theme=world_theme,
            simulation_hash=sim_hash,
            otherworld_enabled=otherworld_enabled,
        )

        self._active_world = metadata
        self._active_tiles = generated.tiles
        self._active_events = events
        self._population_history = []
        self._notifications = []
        self._clock.reset(tick=0, running=False)
        self._activate_systems(metadata, generated.tiles, [], 0)

        # New worlds automatically initialize theme-appropriate v0.8 ecosystems
        # (Natural Civilization: wildlife only; High Fantasy-Isekai: wildlife + monsters + undiscovered Labyrinth).
        self._initialize_ecosystems_internal(tick=0, log_event=True)

        snap = self._clock.snapshot()
        self._climate_history = self._repo.record_climate_history(
            world_id=metadata.id,
            tick=0,
            year=snap.year,
            north_season=snap.north_season,
            south_season=snap.south_season,
            telemetry=self._climate_telemetry,
        )
        self._autosave = AutosaveStatus(
            interval_ticks=metadata.autosave_interval,
            seasonal_interval_ticks=SEASONAL_AUTOSAVE_TICKS,
            last_saved_tick=0,
            last_save_reason="GENESIS",
            dirty=False,
        )

        self._state_event.set()
        self._broadcast_world_changed()
        return self.get_active_state()  # type: ignore[return-value]

    def load_world(self, world_id: str) -> Optional[WorldFullState]:
        if self._chronicle_status.active:
            self.cancel_chronicle()
        loaded = self._repo.get_world(world_id)
        if loaded is None:
            return None
        metadata, tiles, _ = loaded
        citizens = self._repo.get_citizens(world_id, self._progression)
        events = self._repo.add_event(
            world_id=world_id,
            tick=metadata.current_tick,
            category="LOAD",
            message=f"Observation session restored at tick {metadata.current_tick}.",
        )
        self._active_world = metadata
        self._active_tiles = tiles
        self._active_events = events
        self._clock.reset(tick=metadata.current_tick, running=False)
        self._activate_systems(metadata, tiles, citizens, metadata.current_tick)
        self._climate_history = self._repo.get_climate_history(world_id)
        self._population_history = self._repo.get_population_history(world_id)
        self._notifications = self._repo.get_notifications(world_id)
        if not self._climate_history:
            snap = self._clock.snapshot()
            self._climate_history = self._repo.record_climate_history(
                world_id=world_id,
                tick=snap.tick,
                year=snap.year,
                north_season=snap.north_season,
                south_season=snap.south_season,
                telemetry=self._climate_telemetry,
            )
        self._autosave = AutosaveStatus(
            interval_ticks=metadata.autosave_interval,
            seasonal_interval_ticks=SEASONAL_AUTOSAVE_TICKS,
            last_saved_tick=metadata.current_tick,
            last_save_reason="LOAD",
            dirty=False,
        )

        self._state_event.set()
        self._broadcast_world_changed()
        return self.get_active_state()

    # ------------------------------------------------------------------
    # v1.0 World Management, Checkpoints, Backups, Archives & Analytics
    # ------------------------------------------------------------------

    @property
    def world_mgmt(self) -> WorldManagementService:
        return self._world_mgmt

    def _flush_if_active(self, world_id: str) -> None:
        if self._active_world is not None and self._active_world.id == world_id:
            self._flush_persistence(log_event=False, force_full=True)

    def rename_world(self, world_id: str, new_name: str) -> WorldMetadata:
        updated = self._world_mgmt.rename_world(world_id, new_name)
        if self._active_world is not None and self._active_world.id == world_id:
            self._active_world = self._active_world.model_copy(
                update={"name": updated.name, "updated_at": updated.updated_at}
            )
            self._active_events = self._repo.get_events(world_id)
            self._broadcast_world_changed()
        return updated

    def clone_world(self, source_world_id: str, new_name: str) -> WorldMetadata:
        self._flush_if_active(source_world_id)
        return self._world_mgmt.clone_world(source_world_id, new_name)

    def list_checkpoints(self, world_id: str) -> List[WorldCheckpointData]:
        return self._world_mgmt.list_checkpoints(world_id)

    def create_checkpoint(self, world_id: str, label: str, notes: str = "") -> WorldCheckpointData:
        self._flush_if_active(world_id)
        cp = self._world_mgmt.create_checkpoint(world_id, label=label, notes=notes)
        if self._active_world is not None and self._active_world.id == world_id:
            self._active_events = self._repo.get_events(world_id)
        return cp

    def rollback_checkpoint(
        self, world_id: str, checkpoint_id: str, confirmed: bool = False
    ) -> Tuple[Optional[WorldFullState], str]:
        was_active = self._active_world is not None and self._active_world.id == world_id
        if was_active:
            if self._chronicle_status.active:
                self.cancel_chronicle()
            self._clock.pause()
        restored_id, pre_backup = self._world_mgmt.rollback_checkpoint(
            world_id, checkpoint_id, confirmed=confirmed
        )
        state = self.load_world(restored_id) if was_active else None
        return state, pre_backup.name

    def list_backups(self, verify_all: bool = False) -> List[BackupInfoData]:
        return self._world_mgmt.list_backups(verify_all=verify_all)

    def create_manual_backup(self, label: str = "manual") -> BackupInfoData:
        if self._active_world is not None:
            self._flush_persistence(log_event=False, force_full=False)
        return self._world_mgmt.create_manual_backup(label=label)

    def verify_backup(self, filename: str) -> BackupInfoData:
        return self._world_mgmt.verify_backup(filename)

    def compare_timelines(
        self, left_kind: str, left_id: str, right_kind: str, right_id: str
    ) -> TimelineComparisonResponse:
        if left_kind == "world":
            self._flush_if_active(left_id)
        if right_kind == "world":
            self._flush_if_active(right_id)
        return self._world_mgmt.compare_timelines(left_kind, left_id, right_kind, right_id)

    def export_world_archive(self, world_id: str) -> Tuple[str, bytes, WorldArchiveManifest]:
        self._flush_if_active(world_id)
        return self._world_mgmt.export_world_archive(world_id)

    def import_world_archive(
        self,
        zip_bytes: bytes,
        new_name: Optional[str] = None,
        replace_world_id: Optional[str] = None,
        confirmed_replace: bool = False,
    ) -> ImportArchiveResponse:
        was_active_replaced = (
            replace_world_id is not None
            and self._active_world is not None
            and self._active_world.id == replace_world_id
        )
        if was_active_replaced:
            if self._chronicle_status.active:
                self.cancel_chronicle()
            self._clock.pause()
        res = self._world_mgmt.import_world_archive(
            zip_bytes=zip_bytes,
            new_name=new_name,
            replace_world_id=replace_world_id,
            confirmed_replace=confirmed_replace,
        )
        if was_active_replaced:
            self.load_world(res.world.id)
        return res

    def search_events(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        source_kind: Optional[str] = None,
        min_tick: Optional[int] = None,
        max_tick: Optional[int] = None,
        page: int = 1,
        limit: int = 50,
    ) -> EventSearchResponse:
        if self._active_world is None:
            return EventSearchResponse(items=[], total=0, page=1, limit=limit, pages=1)
        items, total = self._repo.search_events(
            world_id=self._active_world.id,
            query=query,
            category=category,
            source_kind=source_kind,
            min_tick=min_tick,
            max_tick=max_tick,
            page=page,
            limit=limit,
        )
        pages = max(1, (total + limit - 1) // limit)
        return EventSearchResponse(items=items, total=total, page=page, limit=limit, pages=pages)

    def search_death_records(
        self,
        query: Optional[str] = None,
        cause: Optional[str] = None,
        species_id: Optional[str] = None,
        min_year: Optional[int] = None,
        max_year: Optional[int] = None,
        page: int = 1,
        limit: int = 40,
    ) -> DeathRecordsResponse:
        """Phase F (v1.1): Searchable archive of deceased citizens with causes, ages, locations, families & events."""
        if self._active_world is None:
            return DeathRecordsResponse()
        q = (query or "").strip().lower()
        c_filter = (cause or "").strip().lower()
        sp_filter = (species_id or "").strip().lower()

        fams = self._bloodlines_system.families if self._bloodlines_system else {}
        setts = self._settlement_system.settlements if self._settlement_system else {}

        causes_summary: Dict[str, int] = {}
        matched: List[DeathRecordItem] = []

        for c in sorted(self._deceased_citizens, key=lambda x: (-(x.death_tick or 0), x.id)):
            cod = (c.cause_of_death or "unknown").strip()
            causes_summary[cod] = causes_summary.get(cod, 0) + 1

            dtick = int(c.death_tick or 0)
            dyear = (max(0, dtick) // DAYS_PER_YEAR) + 1
            if c_filter and c_filter not in cod.lower():
                continue
            if sp_filter and c.species_id.lower() != sp_filter:
                continue
            if min_year is not None and dyear < min_year:
                continue
            if max_year is not None and dyear > max_year:
                continue

            fam_name = fams[c.family_id].surname if (c.family_id and c.family_id in fams) else None
            sett_name = setts[c.home_settlement_id].name if (c.home_settlement_id and c.home_settlement_id in setts) else None
            heritage = c.progression.heritage_label or c.species_id.title()
            titles = [t.name for t in c.titles_earned[:4]]

            if q:
                hay = f"{c.name} {c.id} {fam_name or ''} {sett_name or ''} {cod} {heritage} {c.class_designation} {' '.join(titles)}".lower()
                if q not in hay:
                    continue

            assoc = [f"T{m.tick}: {m.message}" for m in c.milestones[:4]]
            matched.append(
                DeathRecordItem(
                    citizen_id=c.id,
                    name=c.name,
                    species_id=c.species_id,
                    heritage_label=heritage,
                    family_id=c.family_id,
                    family_surname=fam_name,
                    age_years=round(c.age_days / float(DAYS_PER_YEAR), 1),
                    life_stage=c.life_stage,
                    death_tick=dtick,
                    death_year=dyear,
                    cause_of_death=cod,
                    x=c.x,
                    y=c.y,
                    home_settlement_name=sett_name,
                    class_designation=c.class_designation,
                    level=c.level,
                    titles=titles,
                    associated_events=assoc,
                )
            )

        total = len(matched)
        safe_limit = max(1, min(100, limit))
        pages = max(1, (total + safe_limit - 1) // safe_limit)
        safe_page = max(1, min(pages, page))
        start = (safe_page - 1) * safe_limit
        return DeathRecordsResponse(
            items=matched[start : start + safe_limit],
            total=total,
            page=safe_page,
            limit=safe_limit,
            pages=pages,
            causes_summary=causes_summary,
        )

    def get_civilization_analytics(self) -> Optional[CivilizationAnalyticsResponse]:
        if self._active_world is None:
            return None
        snap = self._clock.snapshot()
        species_living: Dict[str, int] = {}
        species_deceased: Dict[str, int] = {}
        heritage_living: Dict[str, int] = {}
        deaths_by_cause: Dict[str, int] = {}
        adv_ranks: Dict[str, int] = {}
        partnered_ids: Set[str] = set()

        for c in self._living_citizens:
            species_living[c.species_id] = species_living.get(c.species_id, 0) + 1
            h_lbl = c.progression.heritage_label or c.species_id.title()
            heritage_living[h_lbl] = heritage_living.get(h_lbl, 0) + 1
            if c.partner_id:
                partnered_ids.add(c.id)
            if c.adventurer_rank:
                adv_ranks[c.adventurer_rank] = adv_ranks.get(c.adventurer_rank, 0) + 1
        for c in self._deceased_citizens:
            species_deceased[c.species_id] = species_deceased.get(c.species_id, 0) + 1
            cause = c.cause_of_death or "unknown"
            deaths_by_cause[cause] = deaths_by_cause.get(cause, 0) + 1

        total_births = sum(
            1 for c in (self._living_citizens + self._deceased_citizens)
            if c.progression.generation >= 2
        )
        total_deaths = len(self._deceased_citizens)
        partnerships_active = len(partnered_ids) // 2

        settlement_tiers: Dict[str, int] = {}
        governance_counts: Dict[str, int] = {}
        if self._settlement_system:
            for s in self._settlement_system.settlements.values():
                if s.status != "abandoned":
                    settlement_tiers[s.tier] = settlement_tiers.get(s.tier, 0) + 1
                    governance_counts[s.governance_type] = governance_counts.get(s.governance_type, 0) + 1

        top_bloodlines: List[Dict[str, Any]] = []
        if self._bloodlines_system:
            members_by_fam: Dict[str, List[CitizenData]] = {}
            for c in self._living_citizens + self._deceased_citizens:
                if c.family_id:
                    members_by_fam.setdefault(c.family_id, []).append(c)
            for fid, fam in self._bloodlines_system.families.items():
                mems = members_by_fam.get(fid, [])
                if not mems:
                    continue
                liv = sum(1 for m in mems if m.life_status == "alive")
                dec = len(mems) - liv
                max_g = max((m.progression.generation for m in mems), default=1)
                top_bloodlines.append(
                    {
                        "family_id": fid,
                        "surname": fam.surname,
                        "species_id": fam.species_id,
                        "living": liv,
                        "deceased": dec,
                        "total_members": len(mems),
                        "max_generation": max_g,
                        "treasury_copper": fam.treasury_copper,
                    }
                )
            top_bloodlines.sort(key=lambda b: (-b["total_members"], -b["living"], b["surname"]))
            top_bloodlines = top_bloodlines[:15]

        econ = self._compute_economy_summary()
        arc = self._compute_arcana_summary()
        leg = self._compute_legends_summary()
        ow = self._compute_otherworld_summary()

        return CivilizationAnalyticsResponse(
            world_id=self._active_world.id,
            world_name=self._active_world.name,
            tick=snap.tick,
            year=snap.year,
            width=self._active_world.width,
            height=self._active_world.height,
            population_history=list(self._population_history),
            climate_history=list(self._climate_history),
            species_living=species_living,
            species_deceased=species_deceased,
            heritage_living=heritage_living,
            partnerships_active=partnerships_active,
            total_births=total_births,
            total_deaths=total_deaths,
            deaths_by_cause=deaths_by_cause,
            settlement_tiers=settlement_tiers,
            governance_counts=governance_counts,
            adventurer_ranks=adv_ranks,
            top_bloodlines=top_bloodlines,
            economy_metrics=econ.model_dump(),
            arcana_metrics=arc.model_dump(),
            legends_metrics=leg.model_dump(),
            otherworld_metrics=ow.model_dump(),
            event_category_counts=self._repo.get_event_category_counts(self._active_world.id),
        )

    def save_world(
        self, world_id: str
    ) -> Optional[Tuple[WorldMetadata, List[WorldEvent], AutosaveStatus]]:
        if self._active_world is not None and self._active_world.id == world_id:
            saved = self._flush_persistence(
                log_event=True,
                event_category="SNAPSHOT",
                force_full=True,
            )
            if saved is None:
                return None
            metadata, events = saved
            self._autosave = self._autosave.model_copy(
                update={
                    "last_saved_tick": self._clock.tick,
                    "last_save_reason": "MANUAL",
                    "dirty": False,
                }
            )
            self._broadcast_clock(season_changed=False, force=True)
            return metadata, events, self._autosave

        existing = self._repo.get_world(world_id)
        if existing is None:
            return None
        saved = self._repo.save_world_progress(
            world_id,
            existing[0].current_tick,
            log_event=True,
            event_category="SNAPSHOT",
        )
        if saved is None:
            return None
        metadata, events = saved
        return metadata, events, self._autosave

    def delete_world(self, world_id: str) -> Tuple[bool, bool]:
        was_active = self._active_world is not None and self._active_world.id == world_id
        if was_active and self._chronicle_status.active:
            self.cancel_chronicle()
        deleted = self._repo.delete_world(world_id)
        if deleted and was_active:
            self._active_world = None
            self._active_tiles = []
            self._living_citizens = []
            self._deceased_citizens = []
            self._citizen_by_id = {}
            self._active_events = []
            self._climate_history = []
            self._population_history = []
            self._notifications = []
            self._dirty_tiles.clear()
            self._dirty_citizens.clear()
            self._climate_system = None
            self._ecology_system = None
            self._freshwater_system = None
            self._mana_system = None
            self._bloodlines_system = None
            self._settlement_system = None
            self._governance_system = None
            self._guild_system = None
            self._crafting_system = None
            self._wealth_system = None
            self._economy_system = None
            self._trade_system = None
            self._citizen_system = None
            self._climate_telemetry = compute_climate_telemetry([], 64)
            self._population_summary = compute_population_summary([], [], False)
            self._civic_summary = CivicSummary()
            self._economy_summary = EconomySummary()
            self._arcana_summary = ArcanaSummary()
            self._settlement_tech_records = {}
            self._research_projects = {}
            self._magitech_devices = {}
            self._historical_discoveries = []
            self._dirty_projects.clear()
            self._dirty_magitech.clear()
            self._discoveries_dirty = False
            self._wildlife = {}
            self._monsters = {}
            self._parties = {}
            self._quests = {}
            self._dungeon = None
            self._expeditions = []
            self._combat_records = []
            self._diplomacy = {}
            self._disasters = {}
            self._legends_summary = LegendsSummary()
            self._cached_threat_grid = []
            self._interventions = []
            self._chronicles = []
            self._hall_entries = []
            self._sanctuary_wards = {}
            self._sanctuaries_dirty = False
            self._otherworld_summary = OtherworldSummary()
            self._clock.reset(tick=0, running=False)
            self._autosave = AutosaveStatus(
                interval_ticks=DEFAULT_AUTOSAVE_INTERVAL,
                seasonal_interval_ticks=SEASONAL_AUTOSAVE_TICKS,
                last_saved_tick=0,
                last_save_reason="GENESIS",
                dirty=False,
            )
            self._state_event.set()
            self._broadcast_world_changed()
        return deleted, was_active

    def control(
        self,
        action: ControlActionType,
        speed: Optional[int] = None,
        autosave_interval: Optional[int] = None,
    ) -> ClockState:
        if self._active_world is None:
            raise RuntimeError("No active world loaded. Create or load a world first.")

        if action == "pause":
            if self._chronicle_status.active:
                self.cancel_chronicle()
            state = self._clock.pause()
            self._state_event.set()
            self._broadcast_clock(season_changed=False, force=True)
            return state

        if action == "resume":
            if self._chronicle_status.active:
                raise RuntimeError("Cannot resume live clock while Chronicle Mode is active.")
            self._perf_warning = None
            self._tick_ms_samples.clear()
            # Ensure background loop task is alive if it ever exited
            try:
                loop = asyncio.get_running_loop()
                if self._loop_task is None or self._loop_task.done():
                    self._stop_event.clear()
                    self._loop_task = loop.create_task(self._tick_loop(), name="prometheus-clock-loop")
            except RuntimeError:
                pass
            state = self._clock.resume()
            self._state_event.set()
            self._broadcast_clock(season_changed=False, force=True)
            return state

        if action == "step":
            if self._chronicle_status.active:
                raise RuntimeError("Cannot single-step while Chronicle Mode is active.")
            self._clock.pause()
            state = self._advance_single_tick(in_chronicle=False)
            self._ensure_sim_hash()
            self._state_event.set()
            return state

        if action == "set_speed":
            if speed is None:
                raise ValueError("Speed value is required for 'set_speed' action.")
            state = self._clock.set_speed(speed)
            self._state_event.set()
            self._broadcast_clock(season_changed=False, force=True)
            return state

        if action == "set_autosave":
            if autosave_interval is None or autosave_interval not in ALLOWED_AUTOSAVE_INTERVALS:
                raise ValueError(
                    f"Autosave interval must be one of {ALLOWED_AUTOSAVE_INTERVALS}."
                )
            updated = self._repo.update_autosave_interval(
                self._active_world.id, autosave_interval
            )
            if updated is not None:
                self._active_world = updated.model_copy(
                    update={
                        "current_tick": self._clock.tick,
                        "summary": self._active_world.summary,
                        "simulation_hash": self._active_world.simulation_hash,
                    }
                )
            self._autosave = self._autosave.model_copy(
                update={"interval_ticks": autosave_interval}
            )
            self._broadcast_clock(season_changed=False, force=True)
            return self._clock.snapshot()

        raise ValueError(f"Unsupported control action: {action}")
