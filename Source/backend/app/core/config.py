"""Local configuration for Project Prometheus v1.0.1: System Awakening / Realm Awakening."""

import os
import sys
from pathlib import Path
from typing import Dict

APP_NAME = "Project Prometheus"
APP_VERSION = "1.1.0-dev.10"
MILESTONE_NAME = "Sovereign Worlds — Imperial Edition"

HOST = "127.0.0.1"
PORT = 8000

IS_FROZEN = bool(getattr(sys, "frozen", False))

if IS_FROZEN:
    # PyInstaller one-dir / one-file bundle root (read-only installation assets)
    PROJECT_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    _default_user_data = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Project Prometheus" / "data"
    )
    DATA_DIR = Path(os.environ.get("PROMETHEUS_DATA_DIR", str(_default_user_data)))
    _SIM_DATA_DIR = PROJECT_ROOT / "app" / "simulation" / "data"
else:
    PROJECT_ROOT = Path(__file__).resolve().parents[3]
    DATA_DIR = (
        Path(os.environ["PROMETHEUS_DATA_DIR"])
        if "PROMETHEUS_DATA_DIR" in os.environ
        else (PROJECT_ROOT / "data")
    )
    _SIM_DATA_DIR = Path(__file__).resolve().parents[1] / "simulation" / "data"

BACKUPS_DIR = DATA_DIR / "backups"
CHECKPOINTS_DIR = DATA_DIR / "checkpoints"
DEFAULT_DB_PATH = DATA_DIR / "prometheus.db"
SPECIES_REGISTRY_PATH = _SIM_DATA_DIR / "species_registry.json"
SKILLS_REGISTRY_PATH = _SIM_DATA_DIR / "skills_registry.json"
CLASSES_REGISTRY_PATH = _SIM_DATA_DIR / "classes_registry.json"
TITLES_REGISTRY_PATH = _SIM_DATA_DIR / "titles_registry.json"
BUILDINGS_REGISTRY_PATH = _SIM_DATA_DIR / "buildings_registry.json"
GUILDS_REGISTRY_PATH = _SIM_DATA_DIR / "guilds_registry.json"
RECIPES_REGISTRY_PATH = _SIM_DATA_DIR / "recipes_registry.json"
DISCIPLINES_REGISTRY_PATH = _SIM_DATA_DIR / "disciplines_registry.json"
SPELLS_REGISTRY_PATH = _SIM_DATA_DIR / "spells_registry.json"
UNIQUE_SKILLS_REGISTRY_PATH = _SIM_DATA_DIR / "unique_skills_registry.json"
ENCHANTMENTS_REGISTRY_PATH = _SIM_DATA_DIR / "enchantments_registry.json"
TECHNOLOGIES_REGISTRY_PATH = _SIM_DATA_DIR / "technologies_registry.json"
WILDLIFE_REGISTRY_PATH = _SIM_DATA_DIR / "wildlife_registry.json"
MONSTERS_REGISTRY_PATH = _SIM_DATA_DIR / "monsters_registry.json"
QUESTS_REGISTRY_PATH = _SIM_DATA_DIR / "quests_registry.json"
DUNGEONS_REGISTRY_PATH = _SIM_DATA_DIR / "dungeons_registry.json"
DISASTERS_REGISTRY_PATH = _SIM_DATA_DIR / "disasters_registry.json"
OTHERWORLD_REGISTRY_PATH = _SIM_DATA_DIR / "otherworld_registry.json"

WORLD_WIDTH = 64
WORLD_HEIGHT = 64
ALLOWED_WORLD_SIZES = (64, 128, 256)
CONTINENTAL_NOISE_SCALE: Dict[int, float] = {64: 1.0, 128: 1.35, 256: 1.85}

# v1.0 World Archive safety bounds
ARCHIVE_FORMAT_VERSION = "1.0"
ARCHIVE_MAX_BYTES = 128 * 1024 * 1024  # 128 MiB uncompressed archive safety limit

# 999 represents MAX sustainable hardware speed (never skips simulation calculations)
MAX_SPEED_SENTINEL = 999
ALLOWED_SPEEDS = (1, 2, 5, 10, 25, 50, 100, MAX_SPEED_SENTINEL)
ALLOWED_AUTOSAVE_INTERVALS = (0, 15, 30, 45, 90)
DEFAULT_AUTOSAVE_INTERVAL = 30

ALLOWED_WORLD_THEMES = ("high_fantasy_isekai", "natural_civilization")
DEFAULT_NEW_WORLD_THEME = "high_fantasy_isekai"
LEGACY_MIGRATED_WORLD_THEME = "natural_civilization"

# Configurable freshwater balancing parameters
FRESHWATER_MOIST_LAND_CHANCE = 0.22
FRESHWATER_DESERT_OASIS_CHANCE = 0.07
FRESHWATER_MOIST_THRESHOLD = 0.44

# Configurable settlement founding balancing parameters (v0.5)
SETTLEMENT_MIN_FOUNDERS = 4
SETTLEMENT_SUSTAINED_TICKS = 20
SETTLEMENT_PREFERRED_SPACING = 7
SETTLEMENT_MIN_RICH_SPACING = 4
SETTLEMENT_ABANDON_TICKS = 30

# Configurable economic & currency balancing parameters (v0.6)
COPPER_PER_SILVER = 100
COPPER_PER_GOLD = 10000
PRICE_MIN_MULT = 0.35
PRICE_MAX_MULT = 3.20
SEASONAL_MINT_CAP_PER_RESIDENT = 15
TRADE_ROUTE_MAX_RANGE = 28
HERBAL_SALVE_COOLDOWN_TICKS = 15
MAX_STORED_MARKET_TRANSACTIONS = 150

# Configurable mana, arcana & Magitech balancing parameters (v0.7)
MANA_TILE_RESERVE_BASE = 20.0
MANA_TILE_RESERVE_SCALE = 80.0
MANA_TILE_REGEN_RATE = 0.045
MANA_FATIGUE_CAST_BASE = 0.085
MANA_FATIGUE_DECAY_TICK = 0.018
MANA_FATIGUE_REST_BONUS = 0.032
MANA_FATIGUE_HARD_LIMIT = 0.85
MAX_ENCHANTMENTS_PER_ITEM = 1
MANA_CRYSTAL_CHARGE_UNIT = 25.0
MANA_CRYSTAL_DEFAULT_CAPACITY = 200.0
ARCANA_AWAKENING_CADENCE_TICKS = 30
TECH_RESEARCH_CADENCE_TICKS = 15

# Configurable building wear & caravan survival parameters (v0.7.1 Stabilization)
# Building wear is normalized per 90-tick season so total decay reflects elapsed ticks only.
BUILDING_WEAR_PER_SEASON = 0.032
# Emergency survival abort thresholds during physical caravan travel (needs are 1.0=full, 0.0=empty).
CARAVAN_ABORT_THIRST = 0.30
CARAVAN_ABORT_HUNGER = 0.28
CARAVAN_ABORT_HEALTH_RATIO = 0.50
CARAVAN_REST_FATIGUE = 0.28
CARAVAN_REST_STAMINA_RATIO = 0.20

# Configurable v0.8 Legends ecology, combat, adventurers, dungeon & disaster balancing parameters
WILDLIFE_INITIAL_GROUPS = 28
WILDLIFE_MAX_GROUPS_WORLD = 42
MONSTER_INITIAL_OVERWORLD = 14
MONSTER_MAX_OVERWORLD = 22
MONSTER_SETTLEMENT_BUFFER = 5
FAUNA_STEP_CADENCE_TICKS = 5
FAUNA_REPRO_CADENCE_TICKS = 30
COMBAT_RETREAT_HP_RATIO = 0.40
COMBAT_RETREAT_STAMINA_RATIO = 0.15
QUEST_GENERATION_CADENCE_TICKS = 15
MAX_ACTIVE_QUESTS_WORLD = 24
MAX_ACTIVE_PARTIES_WORLD = 14
PARTY_MIN_MEMBERS = 2
PARTY_MAX_MEMBERS = 5
LABYRINTH_FLOORS_COUNT = 5
LABYRINTH_REPLENISH_DORMANCY_TICKS = 180
DIPLOMACY_CADENCE_TICKS = 30
DISASTER_EVAL_CADENCE_TICKS = 90
DISASTER_MAX_CONCURRENT = 2
MAX_STORED_COMBAT_RECORDS = 150
DIVINE_MIN_DAMAGE_SHARE = 0.15
DIVINE_MIN_MITIGATION_SHARE = 0.15
DIVINE_MIN_DECISIVE_SPELLS = 2

# Configurable v0.9 Otherworld, Observer Intervention & Local Ollama parameters
OTHERWORLD_ARRIVAL_CADENCE_TICKS = 180
OTHERWORLD_ARRIVAL_COOLDOWN_TICKS = 360
OTHERWORLD_REINCARNATION_CHANCE = 0.02
OTHERWORLD_CONVERGENCE_CHANCE = 0.12
OTHERWORLD_MAX_CONCURRENT_CAP = 6
SANCTUARY_DEFAULT_DURATION_TICKS = 60
SANCTUARY_DEFAULT_RADIUS = 4
BLESSING_DEFAULT_DURATION_TICKS = 45
OLLAMA_DEFAULT_BASE_URL = "http://127.0.0.1:11434"
OLLAMA_DEFAULT_MODEL = "llama3.2"
OLLAMA_HEALTH_TIMEOUT_SECONDS = 2.0
OLLAMA_GENERATE_TIMEOUT_SECONDS = 30.0
MAX_STORED_CHRONICLES = 60
MAX_STORED_INTERVENTIONS = 250

# Population initialization bounds
DEFAULT_INITIAL_POPULATION = 100
MIN_INITIAL_POPULATION = 1
MAX_INITIAL_POPULATION = 5000

# Hardware protection thresholds (never culls citizens; warns/steps down/pauses safely)
PERF_WARN_TICK_MS = 180.0
PERF_SAFE_PAUSE_TICK_MS = 1500.0
MAX_STORED_NOTIFICATIONS = 500

DAYS_PER_SEASON = 90
SEASONS = ("Spring", "Summer", "Autumn", "Winter")
OPPOSITE_SEASON: Dict[str, str] = {
    "Spring": "Autumn",
    "Summer": "Winter",
    "Autumn": "Spring",
    "Winter": "Summer",
}
DAYS_PER_YEAR = DAYS_PER_SEASON * len(SEASONS)
SEASONAL_AUTOSAVE_TICKS = DAYS_PER_SEASON

CORS_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
]
