"""Pydantic v2 data contracts for Project Prometheus v0.9: Otherworld."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field, model_validator

BiomeType = Literal["water", "plains", "forest", "desert", "mountain"]
WaterKindType = Literal["land", "saltwater", "lake", "spring", "oasis"]
WorldThemeType = Literal["high_fantasy_isekai", "natural_civilization"]
ResourceType = Literal[
    "none",
    "fish",
    "grain",
    "clay",
    "timber",
    "forage",
    "stone",
    "minerals",
    "ore",
]
SeasonType = Literal["Spring", "Summer", "Autumn", "Winter"]
SeasonalConditionType = Literal[
    "marine",
    "marine_ice",
    "freezing",
    "frost",
    "arid",
    "arid_heat",
    "lush",
    "temperate",
]
LifeStageType = Literal["infancy", "childhood", "adolescence", "adulthood", "elderhood"]
SkillRankType = Literal["F", "E", "D", "C", "B", "A", "S", "SS", "SSS"]
CitizenActionType = Literal[
    "idle",
    "explore",
    "move",
    "gather_food",
    "eat",
    "find_water",
    "drink",
    "rest",
    "seek_safer_terrain",
    "socialize",
    "care_for_child",
    "teach",
    "learn",
    "gather_timber",
    "gather_stone",
    "gather_clay",
    "gather_ore",
    "gather_minerals",
    "build",
    "maintain",
    "farm_work",
    "deposit_reserves",
    "migrate",
    "guild_work",
    "govern",
    "craft",
    "repair_item",
    "trade",
    "trade_travel",
    "use_salve",
    "cast_spell",
    "meditate_mana",
    "study_magic",
    "enchant_item",
    "research_tech",
    "hunt",
    "combat",
    "retreat",
    "quest_travel",
    "dungeon_delve",
    "recover_injury",
    "soldier_guard",
    "soldier_march",
    "soldier_fight",
    "deceased",
]
LifeStatusType = Literal["alive", "deceased"]
AllocationModeType = Literal["balanced", "randomized", "custom"]
ControlActionType = Literal["pause", "resume", "step", "set_speed", "set_autosave"]
NotificationCategoryType = Literal[
    "LEVEL_UP",
    "SKILL_ACQUIRED",
    "SKILL_RANK_INCREASED",
    "CLASS_AWAKENING",
    "TITLE_ACQUIRED",
    "NEW_LIFE",
    "FAMILY_FORMATION",
    "GENERATIONAL_MILESTONE",
    "SETTLEMENT_FOUNDED",
    "SETTLEMENT_UPGRADED",
    "SETTLEMENT_ABANDONED",
    "BUILDING_COMPLETED",
    "LEADERSHIP_CHANGE",
    "POLITY_FORMED",
    "GUILD_FOUNDED",
    "CURRENCY_ADOPTED",
    "MARKET_OPENED",
    "TRADE_ROUTE_ESTABLISHED",
    "MASTERWORK_CRAFTED",
    "INHERITANCE_TRANSFERRED",
    "MAGICAL_AWAKENING",
    "SPELL_DISCOVERED",
    "SPELL_LEARNED",
    "MAGICAL_RANK_INCREASED",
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
    "OTHERWORLDER_ARRIVAL",
    "OBSERVER_INTERVENTION",
    "ROAD_COMPLETED",
    "FACTION_CONFLICT",
]
SoulOriginKindType = Literal["native", "summoned", "reincarnated", "transmigrated"]
ObserverModeType = Literal["observe_only", "intervention_enabled"]
EventSourceKindType = Literal["organic", "intervention"]
OriginPurityType = Literal["organic", "observer_influenced"]
InterventionType = Literal[
    "summon_otherworlder",
    "grant_blessing",
    "sanctuary_ward",
    "mana_disturbance",
    "resource_grant",
    "add_citizens",
    "found_settlement",
    "build_road",
    # v1.1 player-directed city building
    "place_building",
    "demolish_building",
    "repair_building",
    "prioritize_building",
    "assign_workers",
    "recruit_settlers",
    "rename_settlement",
    "set_auto_build",
    # v1.1 walls, towers and armies
    "place_walls",
    "train_soldiers",
    "command_army",
    "disband_army",
    "set_raids",
    # v1.1 rival kingdoms
    "set_rivals",
    "offer_peace",
    # v1.1 goals
    "set_goal",
]
ChronicleScopeType = Literal["era", "recent_decade", "citizen", "bloodline", "settlement"]
ChronicleStyleType = Literal["archival_telemetry", "chronicler_annals", "biographical_dossier"]
NarratorModeType = Literal["deterministic", "ollama_readonly"]
HallCategoryType = Literal[
    "notable_citizens",
    "rulers_and_founders",
    "great_bloodlines",
    "renowned_adventurers",
    "archmages_and_scholars",
    "historic_artifacts",
    "labyrinth_conquerors",
    "fallen_heroes_and_otherworlders",
]
WildlifeDietType = Literal["herbivore", "omnivore", "predator", "aquatic"]
MonsterCategoryType = Literal[
    "slime",
    "magical_beast",
    "elemental",
    "construct",
    "undead",
    "wyvern",
    "dragon",
    "ancient_guardian",
    "dungeon_guardian",
]
ThreatRankType = Literal["F", "E", "D", "C", "B", "A", "S", "SS", "SSS"]
PartyStatusType = Literal["forming", "traveling", "engaged", "delving", "returning", "disbanded"]
QuestStatusType = Literal["open", "accepted", "completed", "failed", "expired"]
DiplomaticStateType = Literal[
    "neutral",
    "trade_pact",
    "non_aggression",
    "alliance",
    "dispute",
    "defensive_skirmish",
]
DisasterStatusType = Literal["active", "resolved"]
CulturalSignificanceType = Literal["ordinary", "notable", "cherished_heirloom", "historic_relic"]
TechTrackType = Literal["scientific", "arcane", "magitech"]
MagitechStatusType = Literal["active", "dormant"]
ItemRarityType = Literal["common", "uncommon", "rare", "epic", "legendary", "mythic", "divine"]
ItemCategoryType = Literal["tool", "clothing", "boots", "accessory", "weapon", "shield", "armor"]
EquipSlotType = Literal["tool", "clothing", "boots", "accessory", "weapon", "shield", "armor"]
ItemOwnerType = Literal["citizen", "settlement", "guild", "caravan", "unclaimed"]
CaravanStatusType = Literal["outbound", "returning", "completed", "aborted"]
SettlementTierType = Literal["encampment", "hamlet", "village", "town", "city"]
SettlementStatusType = Literal["active", "declining", "abandoned"]
GovernanceType = Literal[
    "informal_leadership",
    "elders_council",
    "clan_council",
    "elected_leadership",
    "hereditary_leadership",
]
PolityType = Literal[
    "independent_settlement",
    "clan_territory",
    "confederation",
    "city_state",
    "kingdom",
]
CropStateType = Literal["fallow", "planted", "growing", "ready", "withered"]
BuildingStatusType = Literal["under_construction", "complete", "damaged", "abandoned"]

RENEWABLE_RESOURCE_TYPES = frozenset({"fish", "grain", "timber", "forage"})
NONRENEWABLE_RESOURCE_TYPES = frozenset({"stone", "ore", "minerals", "clay"})
FOOD_RESOURCE_TYPES = frozenset({"fish", "grain", "forage"})
MATERIAL_RESOURCE_TYPES = frozenset({"timber", "stone", "clay", "ore", "minerals"})
ALL_COMMODITY_KEYS = (
    "food",
    "water",
    "timber",
    "stone",
    "clay",
    "ore",
    "minerals",
    "planks",
    "pottery",
    "woven_cloth",
    "herbal_salve",
    "preserved_food",
    "metal_ingot",
    "raw_hide",
    "leather",
    "monster_hide",
    "chitin_plate",
    "mana_core",
    "aether_shard",
)
MATERIAL_STORAGE_KEYS = (
    "timber",
    "stone",
    "clay",
    "ore",
    "minerals",
    "planks",
    "pottery",
    "woven_cloth",
    "herbal_salve",
    "metal_ingot",
    "raw_hide",
    "leather",
    "monster_hide",
    "chitin_plate",
    "mana_core",
    "aether_shard",
)

ATTRIBUTE_KEYS = ("STR", "DEX", "VIT", "INT", "AGI", "WIS", "CHA", "LUK")
APTITUDE_KEYS = ("physical", "magical", "crafting", "learning", "social", "survival")
ELEMENTAL_AFFINITY_KEYS = (
    "fire",
    "water",
    "earth",
    "wind",
    "lightning",
    "ice",
    "nature",
    "light",
    "shadow",
    "arcane",
)


class SpeciesConfig(BaseModel):
    id: str
    name: str
    color: str
    average_lifespan_years: int
    lifespan_variance_ratio: float = 0.15
    infancy_end_years: int = 2
    childhood_end_years: int = 11
    adolescence_end_years: int = 18
    adulthood_end_years: int = 60
    fertility_max_years: int = 46
    gestation_ticks: int = 270
    reproduction_cooldown_years: int = 3
    base_conception_chance: float = 0.012
    compatible_species: List[str] = Field(default_factory=list)
    adult_min_age_ratio: float = 0.16
    adult_max_age_ratio: float = 0.35
    biological_sexes: List[str] = Field(default_factory=lambda: ["female", "male"])
    attribute_modifiers: Dict[str, int]
    mana_capacity_multiplier: float = 1.0
    mana_recovery_multiplier: float = 1.0
    food_metabolism: float = 1.0
    water_metabolism: float = 1.0
    comfort_temp_min: float = 0.22
    comfort_temp_max: float = 0.82
    movement_efficiency: float = 1.0
    perception_bonus: int = 0
    preferred_biomes: List[BiomeType]
    natural_affinities: List[str]
    aquatic_capable: bool = False
    optional_aquatic: bool = False
    description: str
    name_prefixes: List[str]
    name_middles: List[str]
    name_suffixes: List[str]

    @model_validator(mode="after")
    def _default_compat(self) -> "SpeciesConfig":
        if not self.compatible_species:
            self.compatible_species = [self.id]
        return self


class SkillDefinition(BaseModel):
    id: str
    name: str
    category: str
    primary_attribute: str
    aptitude: str
    description: str


class ClassDefinition(BaseModel):
    id: str
    name: str
    min_level: int
    min_life_stage: LifeStageType = "adolescence"
    required_skills: Dict[str, SkillRankType]
    min_mentorships: int = 0
    primary_attribute: str = "WIS"
    description: str


class TitleDefinition(BaseModel):
    id: str
    name: str
    description: str


class BuildingDefinition(BaseModel):
    id: str
    name: str
    category: str
    material_costs: Dict[str, int]
    alt_material_costs: Optional[Dict[str, int]] = None
    work_required: int
    housing_bonus: int = 0
    exposure_mitigation: float = 0.0
    food_storage_bonus: int = 0
    water_storage_bonus: int = 0
    material_storage_bonus: int = 0
    maintenance_cost: Dict[str, int] = Field(default_factory=dict)
    # Share of normal seasonal wear; walls are built to last.
    wear: float = 1.0
    max_per_settlement: int = 10
    min_fertility: float = 0.0
    min_base_moisture: float = 0.0
    description: str


class GuildTypeDefinition(BaseModel):
    id: str
    name: str
    purpose: str
    focus_skills: List[str]
    name_prefixes: List[str]
    name_suffixes: List[str]


class CommodityDefinition(BaseModel):
    id: str
    name: str
    base_price: int
    elasticity: float = 0.85
    perishable: bool = False
    spoilage_mult: float = 0.0


class RecipeDefinition(BaseModel):
    id: str
    name: str
    output_kind: Literal["commodity", "item"]
    output_id: str
    output_qty: int = 1
    inputs: Dict[str, int]
    waste_units: int = 0
    required_building: str
    required_tool_tag: Optional[str] = None
    skill_id: str
    min_skill_rank: SkillRankType = "F"
    labor_ticks: int = 2
    description: str


class ItemTemplateDefinition(BaseModel):
    id: str
    name: str
    category: ItemCategoryType
    equip_slot: EquipSlotType
    icon: str
    materials: List[str] = Field(default_factory=list)
    repair_material: str = "timber"
    base_value_copper: int = 25
    max_durability: int = 50
    material_tier: int = 1
    functional_bonuses: Dict[str, float] = Field(default_factory=dict)
    reserved_combat_stats: Dict[str, float] = Field(default_factory=dict)
    description: str


class DisciplineDefinition(BaseModel):
    id: str
    name: str
    color: str
    skill_id: str
    primary_attribute: str
    resonance_biomes: List[str] = Field(default_factory=list)
    resonance_conditions: List[str] = Field(default_factory=list)
    resonance_buildings: List[str] = Field(default_factory=list)
    description: str


class SpellComplexityTierDef(BaseModel):
    tier: int
    name: str
    min_skill_rank: SkillRankType
    description: str


class SpellDefinition(BaseModel):
    id: str
    name: str
    discipline: str
    complexity_tier: int
    min_skill_rank: SkillRankType = "F"
    mana_cost: float
    cast_ticks: int = 1
    duration_ticks: int = 1
    cooldown_ticks: int = 10
    effect_type: str
    effect_magnitude: float
    requires_settlement: bool = False
    requires_freshwater: bool = False
    description: str


class UniqueSkillDefinition(BaseModel):
    id: str
    name: str
    category: str
    bonus_key: str
    bonus_value: float
    requirements_summary: str
    description: str


class EnchantmentDefinition(BaseModel):
    id: str
    name: str
    discipline: str
    allowed_slots: List[EquipSlotType]
    materials: Dict[str, int]
    mana_cost: float
    min_enchanting_rank: SkillRankType = "F"
    bonuses: Dict[str, float] = Field(default_factory=dict)
    value_copper_bonus: int = 80
    description: str


class TechnologyDefinition(BaseModel):
    id: str
    name: str
    track: TechTrackType
    tier: int = 1
    prerequisites: List[str] = Field(default_factory=list)
    required_resources: List[str] = Field(default_factory=list)
    required_buildings: List[str] = Field(default_factory=list)
    required_skills: List[str] = Field(default_factory=list)
    research_cost: float = 50.0
    effect_summary: str
    description: str


class MagitechDeviceDefinition(BaseModel):
    id: str
    name: str
    required_tech: str
    required_building: str
    material_costs: Dict[str, int]
    mana_upkeep_season: float
    effect_summary: str
    description: str


class CitizenSpellEntry(BaseModel):
    spell_id: str
    name: str
    discipline: str
    complexity_tier: int
    mastery_xp: float = 0.0
    mastery_rank: SkillRankType = "F"
    times_cast: int = 0
    learned_tick: int = 0
    source: str = "discovery"


class ActiveSpellBuff(BaseModel):
    spell_id: str
    name: str
    effect_type: str
    magnitude: float
    expires_tick: int


class UniqueSkillRecord(BaseModel):
    skill_id: str
    name: str
    category: str
    bonus_key: str
    bonus_value: float
    earned_tick: int
    reason: str


class SettlementTechRecord(BaseModel):
    tech_id: str
    name: str
    track: TechTrackType
    discovered_tick: int
    discovered_by_id: Optional[str] = None
    discovered_by_name: str = ""
    source: str = "research"


class HistoricalDiscoveryRecord(BaseModel):
    id: str
    world_id: str
    kind: Literal["spell", "technology", "magitech", "unique_skill"]
    ref_id: str
    name: str
    discoverer_id: Optional[str] = None
    discoverer_name: str = ""
    settlement_id: Optional[str] = None
    settlement_name: Optional[str] = None
    tick: int
    currently_preserved: bool = True
    details: str = ""


class ResearchProjectData(BaseModel):
    id: str
    world_id: str
    settlement_id: str
    settlement_name: str = ""
    target_kind: Literal["technology", "spell"]
    target_id: str
    target_name: str
    track: str = "scientific"
    progress: float = 0.0
    required_progress: float = 50.0
    lead_citizen_id: Optional[str] = None
    lead_citizen_name: Optional[str] = None
    contributors_count: int = 0
    started_tick: int = 0
    completed_tick: Optional[int] = None
    status: Literal["active", "completed", "abandoned"] = "active"


class MagitechDeviceData(BaseModel):
    id: str
    world_id: str
    settlement_id: str
    settlement_name: str = ""
    device_type: str
    name: str
    status: MagitechStatusType = "active"
    mana_upkeep_season: float = 2.0
    installed_tick: int = 0
    cycles_operated: int = 0
    last_powered_tick: int = 0


class ArcanaSummary(BaseModel):
    world_theme: WorldThemeType = "high_fantasy_isekai"
    awakened_living: int = 0
    awakened_adults: int = 0
    living_adults: int = 0
    awakening_rate_pct: float = 0.0
    discipline_counts: Dict[str, int] = Field(default_factory=dict)
    spells_discovered_count: int = 0
    total_spells_known: int = 0
    total_spells_cast: int = 0
    unique_skills_count: int = 0
    enchanted_items_count: int = 0
    legendary_items_count: int = 0
    mythic_items_count: int = 0
    divine_items_count: int = 0
    heirloom_items_count: int = 0
    scientific_techs_discovered: int = 0
    arcane_techs_discovered: int = 0
    active_research_projects: int = 0
    arcane_academies_count: int = 0
    arcane_guilds_count: int = 0
    magitech_devices_active: int = 0
    magitech_devices_dormant: int = 0
    total_mana_crystal_charge: float = 0.0
    mean_tile_mana_reserve_ratio: float = 1.0
    lost_discoveries_count: int = 0


class CitizenTransactionEntry(BaseModel):
    tick: int
    kind: str
    summary: str
    copper_delta: int = 0


class TileData(BaseModel):
    x: int
    y: int
    biome: BiomeType
    elevation: float
    moisture: float
    temperature: float
    base_moisture: Optional[float] = None
    base_temperature: Optional[float] = None
    aridity: float = 0.0
    fertility: float = 0.5
    seasonal_condition: SeasonalConditionType = "temperate"
    mana_concentration: float = 0.0
    mana_reserve: Optional[float] = None
    max_mana_reserve: Optional[float] = None
    water_kind: WaterKindType = "land"
    freshwater_amount: int = 0
    max_freshwater_amount: int = 0
    resource_type: ResourceType
    resource_amount: int
    max_resource_amount: Optional[int] = None
    resource_renewable: bool = False

    @model_validator(mode="after")
    def _populate_defaults(self) -> "TileData":
        if self.base_moisture is None:
            self.base_moisture = self.moisture
        if self.base_temperature is None:
            self.base_temperature = self.temperature
        if self.max_resource_amount is None:
            self.max_resource_amount = self.resource_amount
        if self.max_mana_reserve is None:
            self.max_mana_reserve = round(20.0 + max(0.0, self.mana_concentration) * 80.0, 1)
        if self.mana_reserve is None:
            self.mana_reserve = self.max_mana_reserve
        self.resource_renewable = self.resource_type in RENEWABLE_RESOURCE_TYPES
        return self


class CitizenAttributes(BaseModel):
    STR: int
    DEX: int
    VIT: int
    INT: int
    AGI: int
    WIS: int
    CHA: int
    LUK: int


class CitizenAptitudes(BaseModel):
    physical: float
    magical: float
    crafting: float
    learning: float
    social: float
    survival: float


class CitizenTraits(BaseModel):
    curiosity: float
    sociability: float
    diligence: float
    caution: float
    ambition: float


class CitizenNeeds(BaseModel):
    hunger: float = 1.0
    thirst: float = 1.0
    fatigue: float = 1.0
    safety: float = 1.0


class CitizenMemoryEntry(BaseModel):
    x: int
    y: int
    kind: Literal["food", "water", "safe", "settlement"]
    last_seen_tick: int


class CitizenPersonalEvent(BaseModel):
    tick: int
    message: str


class SkillEntry(BaseModel):
    skill_id: str
    name: str
    xp: float = 0.0
    rank: SkillRankType = "F"
    historical_highest_rank: Optional[SkillRankType] = None
    rank_label: str = "Novice"
    next_rank_xp: Optional[int] = 40
    acquired_tick: int = 0


class TitleRecord(BaseModel):
    title_id: str
    name: str
    reason: str
    earned_tick: int


class ClassHistoryEntry(BaseModel):
    class_id: str
    class_name: str
    earned_tick: int
    reason: str


class CitizenProgression(BaseModel):
    titles: List[str] = Field(default_factory=list)
    unique_skills: List[str] = Field(default_factory=list)
    equipment: Dict[str, Optional[str]] = Field(
        default_factory=lambda: {"weapon": None, "armor": None, "accessory": None}
    )
    elemental_affinities: Dict[str, float] = Field(default_factory=dict)
    natural_lifespan_years: int = 80
    generation: int = 1
    origin_tag: str = "First Generation (Founder)"
    ancestry_composition: Dict[str, float] = Field(default_factory=dict)
    heritage_label: Optional[str] = None


class CitizenData(BaseModel):
    id: str
    world_id: str
    name: str
    species_id: str
    biological_sex: str
    age_days: int
    life_stage: LifeStageType = "adulthood"
    x: int
    y: int
    health: float
    max_health: float
    mana: float
    max_mana: float
    stamina: float
    max_stamina: float
    level: int = 1
    experience: int = 0
    experience_to_next: int = 100
    class_designation: str = "Unawakened"
    occupation: str = "Wanderer"
    life_status: LifeStatusType = "alive"
    cause_of_death: Optional[str] = None
    death_tick: Optional[int] = None
    current_action: CitizenActionType = "idle"
    decision_reason: str = "Recently awakened."
    family_id: Optional[str] = None
    mother_id: Optional[str] = None
    father_id: Optional[str] = None
    partner_id: Optional[str] = None
    pregnancy_ticks_remaining: int = 0
    pregnancy_partner_id: Optional[str] = None
    reproduction_cooldown: int = 0
    visited_sectors_count: int = 1
    home_settlement_id: Optional[str] = None
    home_x: Optional[int] = None
    home_y: Optional[int] = None
    nomadic_preference: float = 0.35
    guild_id: Optional[str] = None
    copper_balance: int = 0
    equipped_items: Dict[str, Optional[str]] = Field(
        default_factory=lambda: {
            "tool": None,
            "clothing": None,
            "boots": None,
            "accessory": None,
            "weapon": None,
            "shield": None,
            "armor": None,
        }
    )
    inheritance_settled: bool = False
    lifetime_earnings: int = 0
    lifetime_spent: int = 0
    last_salve_tick: int = -100
    recent_transactions: List[CitizenTransactionEntry] = Field(default_factory=list)
    # v0.7 Arcana magical progression & state
    magical_awakened: bool = False
    awakening_tick: Optional[int] = None
    primary_discipline: Optional[str] = None
    awakening_reason: Optional[str] = None
    mana_fatigue: float = 0.0
    spells_cast_count: int = 0
    healing_acts_count: int = 0
    harvests_count: int = 0
    tech_breakthroughs_count: int = 0
    spell_cooldowns: Dict[str, int] = Field(default_factory=dict)
    active_buffs: List[ActiveSpellBuff] = Field(default_factory=list)
    known_spells: List[CitizenSpellEntry] = Field(default_factory=list)
    unique_skills_earned: List[UniqueSkillRecord] = Field(default_factory=list)
    # v0.8 Legends adventurer, combat, injury & expedition fields
    adventurer_rank: Optional[ThreatRankType] = None
    adventurer_reputation: float = 0.0
    adventurer_retired: bool = False
    party_id: Optional[str] = None
    injury_severity: float = 0.0
    injury_ticks: int = 0
    combat_victories: int = 0
    combat_retreats: int = 0
    monsters_defeated: int = 0
    quests_completed: int = 0
    dungeons_explored: int = 0
    # v0.9 Otherworld & Observer Intervention fields
    origin_kind: SoulOriginKindType = "native"
    otherworld_background_id: Optional[str] = None
    otherworld_arrival_tick: Optional[int] = None
    otherworld_memories: List[str] = Field(default_factory=list)
    otherworld_trait_id: Optional[str] = None
    observer_influenced: bool = False
    attributes: CitizenAttributes
    aptitudes: CitizenAptitudes
    traits: CitizenTraits
    needs: CitizenNeeds
    inventory: Dict[str, int] = Field(
        default_factory=lambda: {"food": 2, "water": 2, "timber": 0, "stone": 0, "clay": 0}
    )
    memory: List[CitizenMemoryEntry] = Field(default_factory=list)
    recent_positions: List[List[int]] = Field(default_factory=list)
    stuck_ticks: int = 0
    progression: CitizenProgression
    skills: List[SkillEntry] = Field(default_factory=list)
    titles_earned: List[TitleRecord] = Field(default_factory=list)
    class_history: List[ClassHistoryEntry] = Field(default_factory=list)
    milestones: List[CitizenPersonalEvent] = Field(default_factory=list)
    recent_events: List[CitizenPersonalEvent] = Field(default_factory=list)


# ---- v0.5 Settlements, Construction, Agriculture, Governance, Polities & Guilds ----

class BuildingData(BaseModel):
    id: str
    settlement_id: str
    building_type: str
    name: str
    x: int
    y: int
    status: BuildingStatusType = "under_construction"
    work_progress: float = 0.0
    work_required: float = 10.0
    condition: float = 1.0
    built_tick: Optional[int] = None
    owner_citizen_id: Optional[str] = None
    player_ordered: bool = False
    # None: raised before payments were recorded. {}: built for free.
    materials_paid: Optional[Dict[str, int]] = None


class FarmPlotData(BaseModel):
    id: str
    settlement_id: str
    x: int
    y: int
    crop_state: CropStateType = "fallow"
    growth_progress: float = 0.0
    watered_level: float = 0.5
    tended_ticks: int = 0
    last_harvest_yield: int = 0
    total_harvested: int = 0


class LeadershipHistoryEntry(BaseModel):
    tick: int
    leader_id: Optional[str] = None
    leader_name: str
    governance_type: GovernanceType
    reason: str


class SettlementKnowledgeEntry(BaseModel):
    skill_id: str
    skill_name: str
    highest_rank: SkillRankType
    master_citizen_id: Optional[str] = None
    master_name: str = ""
    recorded_tick: int = 0


class SettlementHistoryEntry(BaseModel):
    tick: int
    category: str
    message: str


class SettlementReserves(BaseModel):
    food: int = 0
    water: int = 0
    timber: int = 0
    stone: int = 0
    clay: int = 0
    ore: int = 0
    minerals: int = 0
    planks: int = 0
    pottery: int = 0
    woven_cloth: int = 0
    herbal_salve: int = 0
    preserved_food: int = 0
    metal_ingot: int = 0
    raw_hide: int = 0
    leather: int = 0
    monster_hide: int = 0
    chitin_plate: int = 0
    mana_core: int = 0
    aether_shard: int = 0
    food_capacity: int = 80
    water_capacity: int = 60
    material_capacity: int = 120


# Jobs a player can assign, in the order the available residents fill them.
CITY_JOBS = ("build", "food", "timber", "stone", "clay", "ore")


class SettlementManagement(BaseModel):
    """Player orders for a city. The defaults leave the residents entirely to themselves."""

    auto_build: bool = True
    workers: Dict[str, int] = Field(default_factory=dict)
    priority_building_id: Optional[str] = None
    # Raiders only ever come to cities whose player asked for them.
    raids: bool = False
    last_raid_tick: int = 0
    raids_faced: int = 0
    raids_beaten: int = 0


class SettlementData(BaseModel):
    id: str
    world_id: str
    name: str
    tier: SettlementTierType = "encampment"
    status: SettlementStatusType = "active"
    is_capital: bool = False
    x: int
    y: int
    founded_tick: int
    abandoned_tick: Optional[int] = None
    zero_pop_ticks: int = 0
    founder_ids: List[str] = Field(default_factory=list)
    polity_id: Optional[str] = None
    polity_name: Optional[str] = None
    governance_type: GovernanceType = "informal_leadership"
    leader_id: Optional[str] = None
    leader_name: Optional[str] = None
    council_ids: List[str] = Field(default_factory=list)
    legitimacy: float = 0.72
    reserves: SettlementReserves = Field(default_factory=SettlementReserves)
    housing_capacity: int = 0
    resident_count: int = 0
    buildings_complete: int = 0
    buildings_constructing: int = 0
    farms_count: int = 0
    total_harvested: int = 0
    total_spoiled: int = 0
    shortage_ticks: int = 0
    treasury_copper: int = 0
    currency_issuing: bool = False
    currency_accepted: bool = False
    currency_name: Optional[str] = None
    minted_this_season: int = 0
    market_prices: Dict[str, int] = Field(default_factory=dict)
    trade_partner_ids: List[str] = Field(default_factory=list)
    production_counts: Dict[str, int] = Field(default_factory=dict)
    # v0.7 Arcana civic mana, spell archive, and technologies
    mana_crystal_charge: float = 0.0
    mana_crystal_capacity: float = 200.0
    spell_archive: List[str] = Field(default_factory=list)
    discovered_tech_ids: List[str] = Field(default_factory=list)
    active_rime_until_tick: int = 0
    active_kiln_until_tick: int = 0
    active_irrigation_until_tick: int = 0
    leadership_history: List[LeadershipHistoryEntry] = Field(default_factory=list)
    knowledge_archive: List[SettlementKnowledgeEntry] = Field(default_factory=list)
    recent_history: List[SettlementHistoryEntry] = Field(default_factory=list)
    management: SettlementManagement = Field(default_factory=SettlementManagement)


class ItemProvenanceEntry(BaseModel):
    tick: int
    event: str
    actor_id: Optional[str] = None
    actor_name: str = ""


class ItemInstance(BaseModel):
    id: str
    world_id: str
    template_id: str
    name: str
    category: ItemCategoryType
    equip_slot: EquipSlotType
    icon: str
    materials: List[str] = Field(default_factory=list)
    creator_id: Optional[str] = None
    creator_name: str = "Unknown"
    created_settlement_id: Optional[str] = None
    created_settlement_name: Optional[str] = None
    created_tick: int = 0
    quality: int = 40
    original_quality: int = 40
    rarity: ItemRarityType = "common"
    durability: int = 50
    max_durability: int = 50
    repairs_count: int = 0
    owner_type: ItemOwnerType = "citizen"
    owner_id: str = ""
    location_x: int = 0
    location_y: int = 0
    value_copper: int = 25
    functional_bonuses: Dict[str, float] = Field(default_factory=dict)
    reserved_combat_stats: Dict[str, float] = Field(default_factory=dict)
    enchantment_id: Optional[str] = None
    enchantment_name: Optional[str] = None
    enchantment_bonuses: Dict[str, float] = Field(default_factory=dict)
    cultural_significance: CulturalSignificanceType = "ordinary"
    generations_held: int = 1
    artifact_title: Optional[str] = None
    is_heirloom: bool = False
    provenance: List[ItemProvenanceEntry] = Field(default_factory=list)


class TradeRouteData(BaseModel):
    id: str
    world_id: str
    settlement_a_id: str
    settlement_a_name: str
    settlement_b_id: str
    settlement_b_name: str
    ax: int
    ay: int
    bx: int
    by: int
    distance: int
    trips_completed: int = 0
    total_goods_moved: int = 0
    total_copper_volume: int = 0
    primary_goods: List[str] = Field(default_factory=list)
    agreement_active: bool = False
    established_tick: int = 0
    last_trip_tick: int = 0


class CaravanData(BaseModel):
    id: str
    world_id: str
    merchant_id: str
    merchant_name: str
    origin_settlement_id: str
    origin_name: str
    destination_settlement_id: str
    destination_name: str
    x: int
    y: int
    dest_x: int
    dest_y: int
    status: CaravanStatusType = "outbound"
    cargo: Dict[str, int] = Field(default_factory=dict)
    purse_copper: int = 0
    departed_tick: int = 0
    expected_profit_copper: int = 0


class MarketTransactionData(BaseModel):
    id: Optional[int] = None
    world_id: str
    tick: int
    settlement_id: str
    settlement_name: str
    kind: Literal[
        "buy",
        "sell",
        "barter",
        "caravan",
        "mint",
        "wage",
        "inheritance",
        "guild",
        "quest_escrow",
        "quest_reward",
        "quest_refund",
    ]
    actor_id: Optional[str] = None
    actor_name: str = ""
    commodity_or_item: str
    quantity: int = 1
    copper_amount: int = 0
    summary: str


class UnclaimedEstateData(BaseModel):
    id: str
    world_id: str
    deceased_citizen_id: str
    deceased_name: str
    death_tick: int
    copper_balance: int = 0
    item_ids: List[str] = Field(default_factory=list)
    materials: Dict[str, int] = Field(default_factory=dict)
    x: int = 0
    y: int = 0
    status: Literal["unclaimed", "claimed"] = "unclaimed"


class EconomySummary(BaseModel):
    total_currency_copper: int = 0
    currency_minted_total: int = 0
    currency_retired_total: int = 0
    issuing_settlements: int = 0
    currency_accepting_settlements: int = 0
    active_markets: int = 0
    active_workshops: int = 0
    active_smelteries: int = 0
    active_smithies: int = 0
    active_trade_routes: int = 0
    trade_agreements: int = 0
    active_caravans: int = 0
    total_items: int = 0
    rarity_counts: Dict[str, int] = Field(default_factory=dict)
    total_trade_transactions: int = 0
    total_trade_volume_copper: int = 0
    total_goods_crafted: int = 0
    unclaimed_estates_count: int = 0
    unclaimed_copper: int = 0


class SettlementDetailResponse(BaseModel):
    settlement: SettlementData
    buildings: List[BuildingData] = Field(default_factory=list)
    farms: List[FarmPlotData] = Field(default_factory=list)
    residents: List[CitizenData] = Field(default_factory=list)
    guilds: List["GuildData"] = Field(default_factory=list)
    polity: Optional["PolityData"] = None
    market_items: List[ItemInstance] = Field(default_factory=list)
    trade_routes: List[TradeRouteData] = Field(default_factory=list)
    roads: List["RoadSegmentData"] = Field(default_factory=list)
    conflicts: List["FactionConflictData"] = Field(default_factory=list)
    technologies: List[SettlementTechRecord] = Field(default_factory=list)
    research_projects: List[ResearchProjectData] = Field(default_factory=list)
    magitech_devices: List[MagitechDeviceData] = Field(default_factory=list)


class PolityData(BaseModel):
    id: str
    world_id: str
    name: str
    polity_type: PolityType = "independent_settlement"
    capital_settlement_id: str
    leader_id: Optional[str] = None
    leader_name: Optional[str] = None
    founded_tick: int
    status: Literal["active", "dissolved"] = "active"
    color: str = "#22D3EE"
    member_settlement_ids: List[str] = Field(default_factory=list)
    total_population: int = 0


class GuildMemberView(BaseModel):
    citizen_id: str
    name: str
    species_id: str
    level: int
    role: Literal["leader", "member"]
    life_status: LifeStatusType
    joined_tick: int


class GuildData(BaseModel):
    id: str
    world_id: str
    name: str
    guild_type: str
    guild_type_name: str
    purpose: str
    home_settlement_id: Optional[str] = None
    home_settlement_name: Optional[str] = None
    leader_id: Optional[str] = None
    leader_name: Optional[str] = None
    founded_tick: int
    guild_rank: str = "F"
    reputation: float = 0.1
    treasury_copper: int = 0
    shared_reserves: Dict[str, int] = Field(default_factory=dict)
    member_count: int = 0
    members: List[GuildMemberView] = Field(default_factory=list)
    activity_log: List[SettlementHistoryEntry] = Field(default_factory=list)


class TerritoryCell(BaseModel):
    """Distinguishes resource-use area, local community influence, formal polity territory, and overlap."""

    x: int
    y: int
    layer: Literal["resource_use", "community", "political", "overlap"]
    settlement_id: str
    polity_id: Optional[str] = None
    color: str


class CivicSummary(BaseModel):
    active_settlements: int = 0
    abandoned_settlements: int = 0
    settled_population: int = 0
    nomadic_population: int = 0
    total_buildings: int = 0
    under_construction: int = 0
    total_farms: int = 0
    total_polities: int = 0
    active_guilds: int = 0
    total_food_reserves: int = 0
    total_water_reserves: int = 0
    total_harvested: int = 0
    tier_counts: Dict[str, int] = Field(default_factory=dict)
    governance_counts: Dict[str, int] = Field(default_factory=dict)
    polity_type_counts: Dict[str, int] = Field(default_factory=dict)


class RelationshipView(BaseModel):
    other_id: str
    other_name: str
    other_species_id: str
    other_life_status: LifeStatusType
    familiarity: float
    trust: float
    friendship: float
    respect: float
    affection: float
    rivalry: float
    family_bond: str


class FamilyMemberRef(BaseModel):
    id: str
    name: str
    species_id: str
    life_stage: LifeStageType
    life_status: LifeStatusType
    generation: int
    relation: str


class MentorshipView(BaseModel):
    role: Literal["mentor", "student"]
    other_id: str
    other_name: str
    skill_id: str
    skill_name: str
    sessions_count: int
    started_tick: int


class CitizenDetailResponse(BaseModel):
    citizen: CitizenData
    family_surname: Optional[str] = None
    home_settlement_name: Optional[str] = None
    guild_name: Optional[str] = None
    relationships: List[RelationshipView] = Field(default_factory=list)
    family_members: List[FamilyMemberRef] = Field(default_factory=list)
    mentorships: List[MentorshipView] = Field(default_factory=list)
    owned_items: List[ItemInstance] = Field(default_factory=list)
    household_copper: int = 0
    party_name: Optional[str] = None
    active_quest_title: Optional[str] = None
    combat_rating: float = 0.0
    combat_records: List["CombatRecordData"] = Field(default_factory=list)


class FamilyTreeNode(BaseModel):
    id: str
    name: str
    species_id: str
    life_stage: LifeStageType
    life_status: LifeStatusType
    generation: int
    level: int
    class_designation: str
    mother_id: Optional[str] = None
    father_id: Optional[str] = None
    partner_id: Optional[str] = None
    relation_to_root: str
    heritage_label: Optional[str] = None


class FamilyTreeResponse(BaseModel):
    root_id: str
    family_surname: Optional[str] = None
    nodes: List[FamilyTreeNode] = Field(default_factory=list)


class SystemNotification(BaseModel):
    id: Optional[int] = None
    world_id: str
    tick: int
    category: NotificationCategoryType
    title: str
    message: str
    citizen_id: Optional[str] = None
    created_at: str


class PopulationHistoryPoint(BaseModel):
    tick: int
    year: int
    living: int
    deceased: int
    births: int
    families: int
    max_generation: int
    average_level: float


class PerformanceTelemetry(BaseModel):
    avg_tick_ms: float = 0.0
    actual_tps: float = 0.0
    target_speed: int = 1
    warning: Optional[str] = None
    living_count: int = 0
    archived_count: int = 0
    memory_mb: float = 0.0
    world_width: int = 64
    world_height: int = 64
    recommended_max_speed: int = 25
    hardware_tier: str = "standard"


class ChronicleStatus(BaseModel):
    active: bool = False
    start_tick: int = 0
    target_tick: int = 0
    current_tick: int = 0
    years_requested: int = 0
    progress_pct: float = 0.0
    actual_tps: float = 0.0


class ChronicleSummary(BaseModel):
    start_tick: int
    end_tick: int
    start_year: int
    end_year: int
    completed: bool
    cancelled: bool
    births: int
    deaths: int
    start_living: int
    end_living: int
    new_families: int
    class_awakenings: int
    titles_earned: int
    max_generation: int
    highest_level: int
    settlements_founded: int = 0
    settlements_abandoned: int = 0
    start_settled: int = 0
    end_settled: int = 0
    buildings_constructed: int = 0
    agricultural_harvest_total: int = 0
    shortage_events: int = 0
    leadership_changes: int = 0
    polities_formed: int = 0
    guilds_founded: int = 0
    migrations: int = 0
    currencies_adopted: int = 0
    markets_opened: int = 0
    trade_transactions: int = 0
    items_crafted: int = 0
    goods_refined: int = 0
    trade_routes_established: int = 0
    caravans_completed: int = 0
    currency_minted: int = 0
    notable_items_crafted: List[str] = Field(default_factory=list)
    magical_awakenings: int = 0
    spells_discovered: int = 0
    spells_cast: int = 0
    unique_skills_earned: int = 0
    enchantments_completed: int = 0
    technologies_discovered: int = 0
    magitech_devices_built: int = 0
    # v0.8 Legends chronicle counters
    combat_encounters: int = 0
    monsters_defeated: int = 0
    citizens_fallen_combat: int = 0
    quests_completed: int = 0
    parties_formed: int = 0
    expeditions_launched: int = 0
    dungeon_floors_cleared: int = 0
    guardians_defeated: int = 0
    artifacts_ascended: int = 0
    diplomatic_treaties: int = 0
    disasters_occurred: int = 0
    elapsed_seconds: float
    highlights: List[str] = Field(default_factory=list)


class PopulationSummary(BaseModel):
    total: int = 0
    living: int = 0
    deceased: int = 0
    awakened: bool = False
    total_births: int = 0
    active_families: int = 0
    max_generation: int = 0
    average_level: float = 1.0
    highest_level: int = 1
    highest_skill_rank: str = "F"
    species_living: Dict[str, int] = Field(default_factory=dict)
    species_deceased: Dict[str, int] = Field(default_factory=dict)
    ancestry_living: Dict[str, int] = Field(default_factory=dict)
    life_stage_counts: Dict[str, int] = Field(default_factory=dict)
    generation_counts: Dict[str, int] = Field(default_factory=dict)
    class_counts: Dict[str, int] = Field(default_factory=dict)
    skill_counts: Dict[str, int] = Field(default_factory=dict)
    deaths_by_cause: Dict[str, int] = Field(default_factory=dict)
    mean_health_ratio: float = 1.0
    mean_mana_ratio: float = 1.0
    mean_hunger: float = 1.0
    mean_thirst: float = 1.0


class WorldSummary(BaseModel):
    total_tiles: int
    land_tiles: int
    water_tiles: int
    biome_counts: Dict[str, int]
    biome_percentages: Dict[str, float]
    resource_counts: Dict[str, int]
    resource_totals: Dict[str, int]


class ClimateTelemetry(BaseModel):
    mean_temperature: float
    north_temperature: float
    equator_temperature: float
    south_temperature: float
    mean_moisture: float
    mean_aridity: float
    mean_fertility: float
    mean_mana: float = 0.0
    freshwater_tiles: int = 0
    freshwater_total: int = 0
    freezing_tiles: int
    arid_tiles: int
    lush_tiles: int
    renewable_total: int
    renewable_capacity: int
    renewable_ratio: float
    nonrenewable_total: int
    nonrenewable_capacity: int
    nonrenewable_ratio: float


class ClimateHistoryPoint(BaseModel):
    id: Optional[int] = None
    world_id: str
    tick: int
    year: int
    north_season: SeasonType
    south_season: SeasonType
    mean_temperature: float
    north_temperature: float
    equator_temperature: float
    south_temperature: float
    mean_moisture: float
    mean_aridity: float
    mean_fertility: float
    renewable_total: int
    nonrenewable_total: int
    created_at: str


class AutosaveStatus(BaseModel):
    interval_ticks: int = 30
    seasonal_interval_ticks: int = 90
    last_saved_tick: int = 0
    last_save_reason: str = "GENESIS"
    dirty: bool = False


class ClockState(BaseModel):
    tick: int = 0
    year: int = 1
    season: SeasonType = "Spring"
    north_season: SeasonType = "Spring"
    south_season: SeasonType = "Autumn"
    day: int = 1
    day_of_year: int = 1
    running: bool = False
    speed: int = 1


class WorldEvent(BaseModel):
    id: Optional[int] = None
    world_id: str
    tick: int
    category: str
    message: str
    source_kind: EventSourceKindType = "organic"
    created_at: str


class WorldMetadata(BaseModel):
    id: str
    name: str
    seed: str
    width: int
    height: int
    current_tick: int
    world_hash: str
    simulation_hash: str = ""
    world_theme: WorldThemeType = "high_fantasy_isekai"
    awakened: bool = False
    awakening_tick: Optional[int] = None
    ecosystems_initialized: bool = False
    labyrinth_discovered: bool = False
    labyrinth_x: Optional[int] = None
    labyrinth_y: Optional[int] = None
    otherworld_enabled: bool = False
    observer_mode: ObserverModeType = "observe_only"
    intervention_count: int = 0
    summary: WorldSummary
    autosave_interval: int = 30
    created_at: str
    updated_at: str


# ---- v0.8 Legends: Wildlife, Monsters, Combat, Adventurers, Labyrinth, Diplomacy & Disasters ----


class WildlifeEntityData(BaseModel):
    id: str
    world_id: str
    species_id: str
    name: str
    diet: WildlifeDietType = "herbivore"
    x: int
    y: int
    home_x: int
    home_y: int
    group_size: int = 4
    max_group_size: int = 8
    health: float = 35.0
    max_health: float = 35.0
    level: int = 1
    threat_rank: ThreatRankType = "F"
    hunger: float = 1.0
    age_days: int = 0
    status: Literal["alive", "deceased"] = "alive"
    last_repro_tick: int = 0
    color: str = "#a3e635"


class MonsterEntityData(BaseModel):
    id: str
    world_id: str
    species_id: str
    name: str
    category: MonsterCategoryType = "magical_beast"
    threat_rank: ThreatRankType = "D"
    level: int = 5
    x: int
    y: int
    home_x: int
    home_y: int
    health: float = 100.0
    max_health: float = 100.0
    mana: float = 30.0
    max_mana: float = 30.0
    attack: float = 16.0
    defense: float = 12.0
    magic_power: float = 12.0
    agility: float = 12.0
    elemental_affinity: str = "nature"
    abilities: List[str] = Field(default_factory=list)
    territory_radius: int = 5
    aggression: float = 0.45
    status: Literal["alive", "defeated"] = "alive"
    is_unique_guardian: bool = False
    dungeon_id: Optional[str] = None
    floor_number: Optional[int] = None
    age_days: int = 0
    kills_count: int = 0
    defeated_tick: Optional[int] = None
    defeated_by_names: List[str] = Field(default_factory=list)
    color: str = "#f43f5e"


class AdventurerPartyData(BaseModel):
    id: str
    world_id: str
    name: str
    guild_id: Optional[str] = None
    guild_name: Optional[str] = None
    leader_id: str
    leader_name: str
    member_ids: List[str] = Field(default_factory=list)
    member_names: List[str] = Field(default_factory=list)
    x: int
    y: int
    home_settlement_id: Optional[str] = None
    target_x: Optional[int] = None
    target_y: Optional[int] = None
    active_quest_id: Optional[str] = None
    dungeon_id: Optional[str] = None
    current_floor: Optional[int] = None
    status: PartyStatusType = "forming"
    provisions_food: int = 0
    provisions_water: int = 0
    provisions_salve: int = 0
    loot_copper: int = 0
    loot_materials: Dict[str, int] = Field(default_factory=dict)
    party_rank: ThreatRankType = "F"
    formed_tick: int = 0
    expeditions_completed: int = 0
    retreat_reason: Optional[str] = None


class QuestData(BaseModel):
    id: str
    world_id: str
    quest_type: str
    title: str
    description: str = ""
    rank: ThreatRankType = "F"
    issuer_type: Literal["settlement", "guild", "citizen"] = "settlement"
    issuer_id: str
    issuer_name: str = ""
    guild_id: Optional[str] = None
    target_x: int = 0
    target_y: int = 0
    target_entity_id: Optional[str] = None
    target_resource: Optional[str] = None
    target_amount: int = 0
    target_floor: Optional[int] = None
    escrow_copper: int = 0
    escrow_item_ids: List[str] = Field(default_factory=list)
    status: QuestStatusType = "open"
    assigned_party_id: Optional[str] = None
    assigned_citizen_ids: List[str] = Field(default_factory=list)
    created_tick: int = 0
    expires_tick: int = 0
    completed_tick: Optional[int] = None
    outcome_summary: str = ""


class DungeonRoomData(BaseModel):
    room_id: str
    name: str
    kind: Literal["entry", "chamber", "resource", "hazard", "lair", "alcove", "guardian_sanctum"]
    explored: bool = False
    cleared: bool = False
    resource_cache: Dict[str, int] = Field(default_factory=dict)
    hazard_note: str = ""


class DungeonFloorData(BaseModel):
    dungeon_id: str
    floor_number: int
    name: str
    theme_elements: List[str] = Field(default_factory=list)
    threat_rank: ThreatRankType = "D"
    environmental_effect: str = ""
    rooms: List[DungeonRoomData] = Field(default_factory=list)
    explored_rooms: int = 0
    total_rooms: int = 7
    exploration_pct: float = 0.0
    guardian_id: Optional[str] = None
    guardian_name: str = ""
    guardian_rank: ThreatRankType = "D"
    guardian_defeated: bool = False
    guardian_defeated_tick: Optional[int] = None
    guardian_victors: List[str] = Field(default_factory=list)
    minor_creatures_remaining: int = 3
    last_visited_tick: int = 0
    unlocked: bool = False


class DungeonData(BaseModel):
    id: str
    world_id: str
    name: str = "The Celestial Labyrinth"
    x: int
    y: int
    discovered: bool = False
    discovered_tick: Optional[int] = None
    discovered_by_id: Optional[str] = None
    discovered_by_name: str = ""
    deepest_floor_reached: int = 0
    deepest_floor_cleared: int = 0
    total_expeditions: int = 0
    total_casualties: int = 0
    floors: List[DungeonFloorData] = Field(default_factory=list)


class ExpeditionRecordData(BaseModel):
    id: str
    world_id: str
    dungeon_id: str
    dungeon_name: str = "The Celestial Labyrinth"
    party_id: str
    party_name: str
    leader_name: str
    member_names: List[str] = Field(default_factory=list)
    floor_number: int = 1
    floor_name: str = ""
    started_tick: int = 0
    ended_tick: Optional[int] = None
    outcome: Literal["active", "explored", "floor_cleared", "guardian_defeated", "retreated", "casualties"] = "active"
    rooms_mapped: int = 0
    casualties: int = 0
    loot_summary: str = ""
    notes: str = ""


class CombatRecordData(BaseModel):
    id: str
    world_id: str
    tick: int
    x: int
    y: int
    location_label: str = "Wilderness"
    encounter_kind: Literal["hunt", "monster", "dungeon", "guardian", "skirmish"] = "monster"
    attacker_ids: List[str] = Field(default_factory=list)
    attacker_names: List[str] = Field(default_factory=list)
    defender_id: str = ""
    defender_name: str = ""
    defender_rank: ThreatRankType = "F"
    rounds: int = 1
    outcome: Literal["victory", "retreat", "defeat", "draw"] = "victory"
    damage_dealt: float = 0.0
    damage_taken: float = 0.0
    casualties: List[str] = Field(default_factory=list)
    notable_spells: List[str] = Field(default_factory=list)
    notable_items: List[str] = Field(default_factory=list)
    loot_summary: str = ""
    summary: str = ""


class DiplomaticRelationData(BaseModel):
    id: str
    world_id: str
    polity_a_id: str
    polity_a_name: str
    polity_b_id: str
    polity_b_name: str
    state: DiplomaticStateType = "neutral"
    trust: float = 0.5
    border_friction: float = 0.0
    trade_volume: int = 0
    last_change_tick: int = 0
    notes: str = ""


class WorldDisasterData(BaseModel):
    id: str
    world_id: str
    disaster_type: str
    name: str
    x: int
    y: int
    radius: int = 4
    severity: float = 0.5
    started_tick: int = 0
    duration_ticks: int = 25
    ends_tick: int = 25
    status: DisasterStatusType = "active"
    trigger_reason: str = ""
    impact_summary: str = ""


class LegendsSummary(BaseModel):
    ecosystems_initialized: bool = False
    wildlife_groups_alive: int = 0
    wildlife_individuals_total: int = 0
    monsters_alive: int = 0
    monsters_defeated_total: int = 0
    registered_adventurers: int = 0
    retired_adventurers: int = 0
    active_parties: int = 0
    open_quests: int = 0
    active_quests: int = 0
    completed_quests: int = 0
    total_escrow_copper: int = 0
    labyrinth_discovered: bool = False
    labyrinth_deepest_cleared: int = 0
    labyrinth_expeditions: int = 0
    guardians_defeated: int = 0
    combat_encounters_total: int = 0
    combat_casualties_total: int = 0
    divine_artifacts_count: int = 0
    mythic_artifacts_count: int = 0
    legendary_artifacts_count: int = 0
    active_disasters: int = 0
    diplomatic_alliances: int = 0
    diplomatic_trade_pacts: int = 0
    diplomatic_disputes: int = 0
    adventurer_rank_counts: Dict[str, int] = Field(default_factory=dict)


class InitializeEcosystemsRequest(BaseModel):
    confirmed: bool = Field(default=False)


class WorldFullState(BaseModel):
    armies: List[Dict[str, Any]] = Field(default_factory=list)
    rivalry: Dict[str, Any] = Field(default_factory=dict)
    goal: Dict[str, Any] = Field(default_factory=dict)
    world: WorldMetadata
    tiles: List[TileData]
    clock: ClockState
    events: List[WorldEvent]
    climate: ClimateTelemetry
    climate_history: List[ClimateHistoryPoint]
    population_history: List[PopulationHistoryPoint] = Field(default_factory=list)
    autosave: AutosaveStatus
    citizens: List[CitizenData] = Field(default_factory=list)
    population: PopulationSummary = Field(default_factory=PopulationSummary)
    settlements: List[SettlementData] = Field(default_factory=list)
    buildings: List[BuildingData] = Field(default_factory=list)
    farms: List[FarmPlotData] = Field(default_factory=list)
    polities: List[PolityData] = Field(default_factory=list)
    guilds: List[GuildData] = Field(default_factory=list)
    territory_cells: List[TerritoryCell] = Field(default_factory=list)
    civic: CivicSummary = Field(default_factory=CivicSummary)
    trade_routes: List[TradeRouteData] = Field(default_factory=list)
    roads: List["RoadSegmentData"] = Field(default_factory=list)
    conflicts: List["FactionConflictData"] = Field(default_factory=list)
    caravans: List[CaravanData] = Field(default_factory=list)
    notable_items: List[ItemInstance] = Field(default_factory=list)
    market_transactions: List[MarketTransactionData] = Field(default_factory=list)
    economy: EconomySummary = Field(default_factory=EconomySummary)
    arcana: ArcanaSummary = Field(default_factory=ArcanaSummary)
    research_projects: List[ResearchProjectData] = Field(default_factory=list)
    magitech_devices: List[MagitechDeviceData] = Field(default_factory=list)
    historical_discoveries: List[HistoricalDiscoveryRecord] = Field(default_factory=list)
    legends: LegendsSummary = Field(default_factory=LegendsSummary)
    wildlife: List[WildlifeEntityData] = Field(default_factory=list)
    monsters: List[MonsterEntityData] = Field(default_factory=list)
    parties: List[AdventurerPartyData] = Field(default_factory=list)
    quests: List[QuestData] = Field(default_factory=list)
    dungeon: Optional[DungeonData] = None
    expeditions: List[ExpeditionRecordData] = Field(default_factory=list)
    combat_records: List[CombatRecordData] = Field(default_factory=list)
    diplomacy: List[DiplomaticRelationData] = Field(default_factory=list)
    disasters: List[WorldDisasterData] = Field(default_factory=list)
    otherworld: "OtherworldSummary" = Field(default_factory=lambda: OtherworldSummary())
    sanctuary_wards: List["SanctuaryWardData"] = Field(default_factory=list)
    notifications: List[SystemNotification] = Field(default_factory=list)
    performance: PerformanceTelemetry = Field(default_factory=PerformanceTelemetry)
    chronicle: ChronicleStatus = Field(default_factory=ChronicleStatus)


class CompactMapFrame(BaseModel):
    world_id: str
    tick: int
    clock: ClockState
    markers: List[List[Any]] = Field(default_factory=list)
    wildlife_markers: List[List[Any]] = Field(default_factory=list)
    monster_markers: List[List[Any]] = Field(default_factory=list)
    party_markers: List[List[Any]] = Field(default_factory=list)
    armies: List[Dict[str, Any]] = Field(default_factory=list)
    rivalry: Dict[str, Any] = Field(default_factory=dict)
    goal: Dict[str, Any] = Field(default_factory=dict)
    tower_shots: List[List[int]] = Field(default_factory=list)
    threat_grid: Optional[List[int]] = None
    labyrinth_marker: Optional[List[Any]] = None
    disasters: List[WorldDisasterData] = Field(default_factory=list)
    sanctuary_wards: List["SanctuaryWardData"] = Field(default_factory=list)
    unclaimed_estate_markers: List[List[Any]] = Field(default_factory=list)
    tiles: Optional[List[TileData]] = None
    settlements: List[SettlementData] = Field(default_factory=list)
    buildings: List[BuildingData] = Field(default_factory=list)
    farms: List[FarmPlotData] = Field(default_factory=list)
    polities: List[PolityData] = Field(default_factory=list)
    guilds: List[GuildData] = Field(default_factory=list)
    territory_cells: List[TerritoryCell] = Field(default_factory=list)
    civic: CivicSummary = Field(default_factory=CivicSummary)
    trade_routes: List[TradeRouteData] = Field(default_factory=list)
    roads: List["RoadSegmentData"] = Field(default_factory=list)
    conflicts: List["FactionConflictData"] = Field(default_factory=list)
    caravans: List[CaravanData] = Field(default_factory=list)
    economy: EconomySummary = Field(default_factory=EconomySummary)
    arcana: ArcanaSummary = Field(default_factory=ArcanaSummary)
    legends: LegendsSummary = Field(default_factory=LegendsSummary)
    otherworld: "OtherworldSummary" = Field(default_factory=lambda: OtherworldSummary())
    summary: WorldSummary
    climate: ClimateTelemetry
    population: PopulationSummary
    autosave: AutosaveStatus
    performance: PerformanceTelemetry
    chronicle: ChronicleStatus
    events: List[WorldEvent] = Field(default_factory=list)
    climate_history: List[ClimateHistoryPoint] = Field(default_factory=list)
    population_history: List[PopulationHistoryPoint] = Field(default_factory=list)
    notifications: List[SystemNotification] = Field(default_factory=list)
    simulation_hash: str = ""


class ActiveTilesSnapshot(BaseModel):
    world_id: str
    tick: int
    clock: ClockState
    tiles: List[TileData]
    summary: WorldSummary
    climate: ClimateTelemetry
    events: List[WorldEvent]
    climate_history: List[ClimateHistoryPoint]
    population_history: List[PopulationHistoryPoint] = Field(default_factory=list)
    autosave: AutosaveStatus
    citizens: List[CitizenData] = Field(default_factory=list)
    population: PopulationSummary = Field(default_factory=PopulationSummary)
    civic: CivicSummary = Field(default_factory=CivicSummary)
    notifications: List[SystemNotification] = Field(default_factory=list)
    performance: PerformanceTelemetry = Field(default_factory=PerformanceTelemetry)
    simulation_hash: str = ""


class PaginatedCitizensResponse(BaseModel):
    items: List[CitizenData]
    total: int
    page: int
    limit: int
    pages: int


class CreateWorldRequest(BaseModel):
    name: str = Field(default="Prometheus Prime", min_length=1, max_length=64)
    seed: Optional[str] = Field(default=None, max_length=128)
    world_theme: WorldThemeType = Field(default="high_fantasy_isekai")
    otherworld_enabled: Optional[bool] = Field(default=None)
    width: int = Field(default=64)
    height: int = Field(default=64)
    confirmed_large_world: bool = Field(default=False)


class AwakenPopulationRequest(BaseModel):
    population_size: int = Field(default=100, ge=1, le=5000)
    allocation_mode: AllocationModeType = Field(default="balanced")
    species_weights: Optional[Dict[str, int]] = Field(default=None)
    world_theme: Optional[WorldThemeType] = Field(default=None)
    confirmed: bool = Field(default=False)


class ChronicleRequest(BaseModel):
    years: int = Field(default=1, ge=1, le=200)


class SimulationControlRequest(BaseModel):
    action: ControlActionType
    speed: Optional[int] = Field(default=None)
    autosave_interval: Optional[int] = Field(default=None)


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    milestone: str
    active_world_id: Optional[str] = None
    offline_ready: bool = True


class SaveWorldResponse(BaseModel):
    world: WorldMetadata
    events: List[WorldEvent]
    autosave: AutosaveStatus


class DeleteWorldResponse(BaseModel):
    deleted: bool
    world_id: str
    was_active: bool


# ---- v0.9 Otherworld: Beyond the Veil, Observer Interventions, Narration & Hall of Legends ----


class SanctuaryWardData(BaseModel):
    id: str
    world_id: str
    x: int
    y: int
    radius: int = 4
    started_tick: int = 0
    expires_tick: int = 60
    label: str = "Sanctuary Ward"


class ObserverInterventionData(BaseModel):
    id: str
    world_id: str
    tick: int
    intervention_type: str
    target_type: str = "world"
    target_id: Optional[str] = None
    x: Optional[int] = None
    y: Optional[int] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    effect_summary: str = ""
    ledger_delta: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = ""


class ChronicleEntryData(BaseModel):
    id: str
    world_id: str
    scope: ChronicleScopeType = "era"
    style: ChronicleStyleType = "chronicler_annals"
    narrator_mode: NarratorModeType = "deterministic"
    model_name: Optional[str] = None
    title: str
    start_tick: int = 0
    end_tick: int = 0
    subject_id: Optional[str] = None
    subject_name: Optional[str] = None
    source_fact_hash: str = ""
    deterministic_text: str = ""
    narrative_text: str = ""
    contains_interventions: bool = False
    created_at: str = ""


class HallOfLegendsEntryData(BaseModel):
    id: str
    world_id: str
    category: HallCategoryType
    entity_type: str = "citizen"
    entity_id: str
    name: str
    subtitle: str = ""
    score: float = 0.0
    achieved_tick: int = 0
    origin_purity: OriginPurityType = "organic"
    life_status: Optional[str] = None
    summary: str = ""
    details: Dict[str, Any] = Field(default_factory=dict)


class OtherworlderRecordData(BaseModel):
    citizen_id: str
    name: str
    species_id: str
    origin_kind: SoulOriginKindType
    life_status: LifeStatusType
    age_years: float
    level: int
    class_designation: str
    occupation: str
    arrival_tick: int
    death_tick: Optional[int] = None
    cause_of_death: Optional[str] = None
    x: int
    y: int
    background_id: Optional[str] = None
    background_name: str = ""
    former_realm_label: str = ""
    trait_id: Optional[str] = None
    trait_name: str = ""
    trait_description: str = ""
    memories: List[str] = Field(default_factory=list)
    observer_influenced: bool = False
    home_settlement_id: Optional[str] = None
    home_settlement_name: Optional[str] = None
    family_id: Optional[str] = None
    family_surname: Optional[str] = None
    parent_names: List[str] = Field(default_factory=list)
    partner_name: Optional[str] = None
    children_count: int = 0
    descendants_count: int = 0
    titles: List[str] = Field(default_factory=list)
    unique_skills: List[str] = Field(default_factory=list)
    quests_completed: int = 0
    monsters_defeated: int = 0
    milestones: List[CitizenPersonalEvent] = Field(default_factory=list)


class OtherworldSummary(BaseModel):
    otherworld_enabled: bool = False
    observer_mode: ObserverModeType = "observe_only"
    intervention_count: int = 0
    otherworlders_living: int = 0
    otherworlders_total: int = 0
    summoned_total: int = 0
    reincarnated_total: int = 0
    transmigrated_total: int = 0
    active_sanctuaries: int = 0
    unclaimed_expedition_estates: int = 0
    hall_of_legends_count: int = 0
    chronicles_count: int = 0
    observer_resources_granted: int = 0
    observer_mana_injected: float = 0.0
    observer_mana_drained: float = 0.0
    expedition_estates_recovered: int = 0


class BloodlineLineageMember(BaseModel):
    citizen_id: str
    name: str
    species_id: str
    generation: int
    life_status: LifeStatusType
    age_years: float
    level: int
    class_designation: str
    origin_kind: SoulOriginKindType = "native"
    observer_influenced: bool = False
    x: int
    y: int
    titles_count: int = 0


class BloodlineLineageSummary(BaseModel):
    family_id: str
    surname: str
    founded_tick: int
    max_generation: int
    living_count: int
    deceased_count: int
    recommended_follow_citizen_id: Optional[str] = None
    heirlooms: List[str] = Field(default_factory=list)
    members: List[BloodlineLineageMember] = Field(default_factory=list)


class EnableOtherworldRequest(BaseModel):
    enabled: bool = True
    confirmed: bool = False


class SetObserverModeRequest(BaseModel):
    observer_mode: ObserverModeType
    confirmed: bool = False


class ExecuteInterventionRequest(BaseModel):
    intervention_type: InterventionType
    target_citizen_id: Optional[str] = None
    target_settlement_id: Optional[str] = None
    x: Optional[int] = None
    y: Optional[int] = None
    species_id: Optional[str] = None
    background_id: Optional[str] = None
    resource_type: Optional[str] = None
    amount: Optional[int] = None
    mana_delta: Optional[float] = None
    duration_ticks: Optional[int] = None
    population_count: Optional[int] = None
    settlement_name: Optional[str] = None
    settlement_tier: Optional[SettlementTierType] = None
    is_capital: Optional[bool] = False
    polity_name: Optional[str] = None
    target_settlement_b_id: Optional[str] = None
    road_type: Optional[Literal["dirt_road", "stone_road"]] = None
    # v1.1 city building
    building_type: Optional[str] = None
    building_id: Optional[str] = None
    workers: Optional[Dict[str, int]] = None
    auto_build: Optional[bool] = None
    free: bool = False
    # v1.1 walls and armies
    path: Optional[List[Tuple[int, int]]] = Field(default=None, max_length=64)
    unit_type: Optional[str] = None
    army_id: Optional[str] = None
    army_order: Optional[Literal["go", "stop", "return"]] = None
    attack_city: bool = False
    raids: Optional[bool] = None
    rivals: Optional[Literal["off", "cautious", "bold"]] = None
    # Which goal to play for; empty gives the current one up.
    goal: Optional[Literal["grow", "raids", "survive", "unite"]] = None
    confirmed: bool = False


class BuildOption(BaseModel):
    building_type: str
    name: str
    description: str
    cost: Dict[str, int] = Field(default_factory=dict)
    missing: Dict[str, int] = Field(default_factory=dict)
    blocked_reason: Optional[str] = None
    tiles: List[List[int]] = Field(default_factory=list)
    is_wall: bool = False


class SoldierData(BaseModel):
    citizen_id: str
    unit: str


class GoalWon(BaseModel):
    goal_id: str
    title: str
    tick: int


class GoalData(BaseModel):
    """The goal the player is playing for in this world, if any, and those already reached."""

    goal_id: Optional[Literal["grow", "raids", "survive", "unite"]] = None
    status: Literal["none", "active", "won", "lost"] = "none"
    title: str = ""
    settlement_id: Optional[str] = None
    started_tick: int = 0
    ended_tick: Optional[int] = None
    progress: int = 0
    target: int = 0
    target_tier: Optional[SettlementTierType] = None
    baseline: int = 0
    # What is still missing while the goal runs, or how it ended.
    note: str = ""
    won: List[GoalWon] = Field(default_factory=list)


class GoalChoice(BaseModel):
    id: Literal["grow", "raids", "survive", "unite"]
    title: str
    level: str
    description: str
    # What choosing it switches on in the world.
    changes: str
    target: int
    blocked_reason: Optional[str] = None


class RivalryData(BaseModel):
    """Whether other realms act by themselves, and which realm the player leads."""

    level: Literal["off", "cautious", "bold"] = "off"
    polity_id: Optional[str] = None
    city_ids: List[str] = Field(default_factory=list)
    since_tick: int = 0
    # Realms that joined forces against one of the player's cities, and the day they mean to stand before it.
    league_ids: List[str] = Field(default_factory=list)
    league_target_id: Optional[str] = None
    league_tick: int = 0


class ArmyData(BaseModel):
    """A city's army of residents, or a band of raiders from beyond the map."""

    id: str
    world_id: str
    name: str
    side: Literal["city", "raiders"] = "city"
    # Raised and led by a rival kingdom.
    ai: bool = False
    # The city an army belongs to, or the one raiders are after.
    home_settlement_id: str
    x: int
    y: int
    soldiers: List[SoldierData] = Field(default_factory=list)
    order: Literal["guard", "move", "attack", "return"] = "guard"
    status: Literal["mustering", "idle", "marching", "fighting"] = "idle"
    post_x: int
    post_y: int
    path: List[List[int]] = Field(default_factory=list)
    target_kind: Optional[Literal["army", "monster", "settlement"]] = None
    target_id: Optional[str] = None
    target_name: str = ""
    # Progress of a siege or of raiders plundering a city, 0 to 1.
    siege: float = 0.0
    siege_deaths: int = 0
    formed_tick: int = 0
    ready_tick: int = 0
    food: int = 0
    water: int = 0
    kills: int = 0
    losses: int = 0
    note: str = ""
    # It crossed water, and its ships are waiting.
    ships: bool = False
    # Raiders are counted, not named.
    count: int = 0
    first_count: int = 0
    hit_points: float = 0.0
    loot: Dict[str, int] = Field(default_factory=dict)
    # Shown to the player; refreshed by the simulation.
    health: float = 1.0
    power: int = 0


class ArmyUnitOption(BaseModel):
    unit: str
    name: str
    description: str
    cost: Dict[str, int] = Field(default_factory=dict)
    missing: Dict[str, int] = Field(default_factory=dict)
    blocked_reason: Optional[str] = None


class CityRankGoal(BaseModel):
    """The rank a city is working towards, or the one it is about to lose at the next seasonal review."""

    tier: SettlementTierType
    at_risk: bool = False
    needs: List[str] = Field(default_factory=list)


class CityBuildOptions(BaseModel):
    """What a city can build and where, as decided by the simulation."""

    settlement_id: str
    options: List[BuildOption] = Field(default_factory=list)
    worker_count: int = 0
    settler_food_cost: int = 0
    repair_costs: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    refunds: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    rank_goal: Optional[CityRankGoal] = None
    units: List[ArmyUnitOption] = Field(default_factory=list)
    recruits: int = 0


class RoadSegmentData(BaseModel):
    """Phase E (v1.1): Physically constructed, maintained road connecting two settlements."""

    id: str
    world_id: str
    settlement_a_id: str
    settlement_b_id: str
    settlement_a_name: str
    settlement_b_name: str
    road_type: Literal["dirt_road", "stone_road"] = "dirt_road"
    status: Literal["under_construction", "complete", "damaged", "abandoned"] = "under_construction"
    tiles: List[List[int]] = Field(default_factory=list)
    work_progress: float = 0.0
    work_required: float = 12.0
    condition: float = 1.0
    built_tick: Optional[int] = None
    observer_built: bool = False


ConflictCauseType = Literal[
    "territory",
    "settlement",
    "resources",
    "political_dispute",
    "trade_rivalry",
]
ConflictStatusType = Literal["active", "peace_treaty", "truce"]


class FactionConflictData(BaseModel):
    """Phase E (v1.1): Abstract, simulation-driven inter-polity conflict with traceable outcomes."""

    id: str
    world_id: str
    polity_a_id: str
    polity_a_name: str
    polity_b_id: str
    polity_b_name: str
    ally_a_ids: List[str] = Field(default_factory=list)
    ally_b_ids: List[str] = Field(default_factory=list)
    cause: ConflictCauseType = "territory"
    cause_detail: str = ""
    status: ConflictStatusType = "active"
    started_tick: int
    ended_tick: Optional[int] = None
    intensity: float = 0.4
    casualties_a: int = 0
    casualties_b: int = 0
    displaced_count: int = 0
    settlements_changed: List[str] = Field(default_factory=list)
    outcome_summary: str = ""


class GenerateChronicleRequest(BaseModel):
    scope: ChronicleScopeType = "era"
    style: ChronicleStyleType = "chronicler_annals"
    start_tick: Optional[int] = None
    end_tick: Optional[int] = None
    subject_id: Optional[str] = None
    use_ollama: bool = False


class OllamaConfigRequest(BaseModel):
    enabled: bool = False
    base_url: str = "http://127.0.0.1:11434"
    model: str = "llama3.2"


class OllamaStatusResponse(BaseModel):
    enabled: bool = False
    base_url: str = "http://127.0.0.1:11434"
    model: str = "llama3.2"
    available: bool = False
    installed_models: List[str] = Field(default_factory=list)
    read_only_enforced: bool = True
    status_message: str = "Local Ollama narration is disabled by default."


WorldFullState.model_rebuild()
CompactMapFrame.model_rebuild()


# ---- v1.0 Worlds Without End: Packed Tiles, World Management, Archives, Analytics & Diagnostics ----


class PackedTilesResponse(BaseModel):
    """Compact columnar representation of WxH terrain tiles (~10x smaller than TileData[] JSON)."""

    world_id: str
    width: int
    height: int
    tick: int
    biome_lut: List[str]
    water_kind_lut: List[str]
    resource_lut: List[str]
    condition_lut: List[str]
    biome: List[int]
    water_kind: List[int]
    resource_type: List[int]
    seasonal_condition: List[int]
    elevation: List[int]  # quantized 0..1000
    moisture: List[int]  # quantized 0..1000
    temperature: List[int]  # quantized 0..1000
    aridity: List[int]  # quantized 0..1000
    fertility: List[int]  # quantized 0..1000
    mana_conc: List[int]  # quantized 0..1000
    mana_reserve: List[int]  # quantized int
    max_mana_reserve: List[int]
    freshwater: List[int]
    resource_amount: List[int]
    max_resource_amount: List[int]


class RenameWorldRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class CloneWorldRequest(BaseModel):
    new_name: str = Field(min_length=1, max_length=64)


class WorldCheckpointData(BaseModel):
    id: str
    world_id: str
    label: str
    tick: int
    year: int
    notes: str = ""
    snapshot_path: str
    size_bytes: int = 0
    world_hash: str = ""
    simulation_hash: str = ""
    summary: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = ""


class CreateCheckpointRequest(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    notes: str = Field(default="", max_length=300)


class RollbackCheckpointRequest(BaseModel):
    confirmed: bool = False


class BackupInfoData(BaseModel):
    filename: str
    path: str
    size_bytes: int
    created_at: str
    integrity_ok: Optional[bool] = None


class TimelineComparisonSnapshot(BaseModel):
    ref_id: str
    label: str
    kind: Literal["world", "checkpoint"]
    tick: int
    year: int
    width: int = 64
    height: int = 64
    world_theme: str = "high_fantasy_isekai"
    living: int = 0
    deceased: int = 0
    families: int = 0
    max_generation: int = 0
    settlements_active: int = 0
    buildings_complete: int = 0
    polities: int = 0
    guilds: int = 0
    awakened_mages: int = 0
    otherworlders_total: int = 0
    completed_quests: int = 0
    total_currency_copper: int = 0
    hall_entries: int = 0
    interventions: int = 0
    simulation_hash: str = ""


class TimelineComparisonResponse(BaseModel):
    left: TimelineComparisonSnapshot
    right: TimelineComparisonSnapshot
    deltas: Dict[str, int] = Field(default_factory=dict)


class WorldArchiveManifest(BaseModel):
    archive_format_version: str = "1.0"
    archive_type: Literal["world_snapshot"] = "world_snapshot"
    replay_note: str = (
        "Portable World Snapshot Archive preserving full state, citizens, bloodlines, "
        "artifacts, and history at export tick (distinct from a Tick-0 deterministic seed replay)."
    )
    app_version: str = "1.0.0"
    schema_version: int = 10
    source_world_id: str
    world_name: str
    seed: str
    width: int
    height: int
    world_theme: str
    current_tick: int
    world_hash: str
    simulation_hash: str
    exported_at: str
    db_sha256: str
    db_size_bytes: int
    table_counts: Dict[str, int] = Field(default_factory=dict)


class ImportArchiveResponse(BaseModel):
    world: WorldMetadata
    manifest: WorldArchiveManifest
    imported_as_new_id: bool = True
    pre_import_backup: Optional[str] = None


class EventSearchResponse(BaseModel):
    items: List[WorldEvent]
    total: int
    page: int
    limit: int
    pages: int


class CivilizationAnalyticsResponse(BaseModel):
    world_id: str
    world_name: str
    tick: int
    year: int
    width: int
    height: int
    population_history: List[PopulationHistoryPoint] = Field(default_factory=list)
    climate_history: List[ClimateHistoryPoint] = Field(default_factory=list)
    species_living: Dict[str, int] = Field(default_factory=dict)
    species_deceased: Dict[str, int] = Field(default_factory=dict)
    ancestry_living: Dict[str, int] = Field(default_factory=dict)
    heritage_living: Dict[str, int] = Field(default_factory=dict)
    partnerships_active: int = 0
    total_births: int = 0
    total_deaths: int = 0
    deaths_by_cause: Dict[str, int] = Field(default_factory=dict)
    settlement_tiers: Dict[str, int] = Field(default_factory=dict)
    governance_counts: Dict[str, int] = Field(default_factory=dict)
    adventurer_ranks: Dict[str, int] = Field(default_factory=dict)
    top_bloodlines: List[Dict[str, Any]] = Field(default_factory=list)
    economy_metrics: Dict[str, Any] = Field(default_factory=dict)
    arcana_metrics: Dict[str, Any] = Field(default_factory=dict)
    legends_metrics: Dict[str, Any] = Field(default_factory=dict)
    otherworld_metrics: Dict[str, Any] = Field(default_factory=dict)
    event_category_counts: Dict[str, int] = Field(default_factory=dict)


class DeathRecordItem(BaseModel):
    """Phase F (v1.1): Searchable individual death record with cause, age, location, family & events."""

    citizen_id: str
    name: str
    species_id: str
    heritage_label: Optional[str] = None
    family_id: Optional[str] = None
    family_surname: Optional[str] = None
    age_years: float
    life_stage: LifeStageType
    death_tick: int
    death_year: int
    cause_of_death: str
    x: int
    y: int
    home_settlement_name: Optional[str] = None
    class_designation: str = "Unawakened"
    level: int = 1
    titles: List[str] = Field(default_factory=list)
    associated_events: List[str] = Field(default_factory=list)


class DeathRecordsResponse(BaseModel):
    items: List[DeathRecordItem] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    limit: int = 40
    pages: int = 1
    causes_summary: Dict[str, int] = Field(default_factory=dict)


class SystemDiagnosticsResponse(BaseModel):
    app_name: str
    version: str
    milestone: str
    python_version: str
    platform_label: str
    host_binding: str
    offline_ready: bool = True
    static_frontend_served: bool = False
    db_path: str
    db_size_bytes: int
    db_integrity_ok: bool
    schema_version: int
    saved_worlds_count: int
    backups_count: int
    checkpoints_count: int
    process_memory_mb: float
    active_world_id: Optional[str] = None
    active_world_size: Optional[str] = None
    active_tick: int = 0
    avg_tick_ms: float = 0.0
    recommended_max_speed: int = 25
    ollama_enabled: bool = False
    ollama_status: str = ""


WorldFullState.model_rebuild()
CompactMapFrame.model_rebuild()
