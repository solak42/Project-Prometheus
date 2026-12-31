export type BiomeType = "water" | "plains" | "forest" | "desert" | "mountain";
export type WaterKindType = "land" | "saltwater" | "lake" | "spring" | "oasis";
export type WorldThemeType = "high_fantasy_isekai" | "natural_civilization";

export type ResourceType =
  | "none"
  | "fish"
  | "grain"
  | "clay"
  | "timber"
  | "forage"
  | "stone"
  | "minerals"
  | "ore";

export type SeasonType = "Spring" | "Summer" | "Autumn" | "Winter";

export type SeasonalConditionType =
  | "marine"
  | "marine_ice"
  | "freezing"
  | "frost"
  | "arid"
  | "arid_heat"
  | "lush"
  | "temperate";

export type LifeStageType =
  | "infancy"
  | "childhood"
  | "adolescence"
  | "adulthood"
  | "elderhood";

export type SkillRankType = "F" | "E" | "D" | "C" | "B" | "A" | "S" | "SS" | "SSS";

export type CitizenActionType =
  | "idle"
  | "explore"
  | "move"
  | "gather_food"
  | "gather_timber"
  | "gather_stone"
  | "gather_clay"
  | "gather_ore"
  | "gather_minerals"
  | "eat"
  | "use_salve"
  | "find_water"
  | "drink"
  | "rest"
  | "seek_safer_terrain"
  | "socialize"
  | "care_for_child"
  | "teach"
  | "learn"
  | "build"
  | "maintain"
  | "farm_work"
  | "deposit_reserves"
  | "migrate"
  | "guild_work"
  | "govern"
  | "craft"
  | "repair_item"
  | "trade"
  | "trade_travel"
  | "cast_spell"
  | "meditate_mana"
  | "study_magic"
  | "enchant_item"
  | "research_tech"
  | "hunt"
  | "combat"
  | "retreat"
  | "quest_travel"
  | "dungeon_delve"
  | "recover_injury"
  | "soldier_guard"
  | "soldier_march"
  | "soldier_fight"
  | "deceased";

export type LifeStatusType = "alive" | "deceased";
export type AllocationModeType = "balanced" | "randomized" | "custom";

export type NotificationCategoryType =
  | "LEVEL_UP"
  | "SKILL_ACQUIRED"
  | "SKILL_RANK_INCREASED"
  | "CLASS_AWAKENING"
  | "TITLE_ACQUIRED"
  | "NEW_LIFE"
  | "FAMILY_FORMATION"
  | "GENERATIONAL_MILESTONE"
  | "SETTLEMENT_FOUNDED"
  | "SETTLEMENT_UPGRADED"
  | "SETTLEMENT_ABANDONED"
  | "BUILDING_COMPLETED"
  | "LEADERSHIP_CHANGE"
  | "POLITY_FORMED"
  | "GUILD_FOUNDED"
  | "CURRENCY_ADOPTED"
  | "MARKET_OPENED"
  | "MASTERWORK_CRAFTED"
  | "TRADE_ROUTE_ESTABLISHED"
  | "INHERITANCE_TRANSFERRED"
  | "MAGICAL_AWAKENING"
  | "SPELL_DISCOVERED"
  | "SPELL_LEARNED"
  | "MAGICAL_RANK_INCREASED"
  | "UNIQUE_SKILL_ACQUIRED"
  | "ENCHANTMENT_COMPLETED"
  | "TECHNOLOGY_DISCOVERED"
  | "MAGITECH_DEVELOPED"
  | "QUEST_COMPLETED"
  | "PARTY_FORMED"
  | "DUNGEON_DISCOVERED"
  | "FLOOR_CLEARED"
  | "GUARDIAN_DEFEATED"
  | "ARTIFACT_ASCENDED"
  | "DIPLOMATIC_TREATY"
  | "DISASTER_EVENT"
  | "OTHERWORLDER_ARRIVAL"
  | "OBSERVER_INTERVENTION";

export type SoulOriginKindType = "native" | "summoned" | "reincarnated" | "transmigrated";
export type ObserverModeType = "observe_only" | "intervention_enabled";
export type EventSourceKindType = "organic" | "intervention";
export type OriginPurityType = "organic" | "observer_influenced";
export type InterventionType =
  | "summon_otherworlder"
  | "grant_blessing"
  | "sanctuary_ward"
  | "mana_disturbance"
  | "resource_grant"
  | "add_citizens"
  | "found_settlement"
  | "build_road"
  | "place_building"
  | "demolish_building"
  | "repair_building"
  | "prioritize_building"
  | "assign_workers"
  | "recruit_settlers"
  | "rename_settlement"
  | "set_auto_build"
  | "place_walls"
  | "train_soldiers"
  | "command_army"
  | "disband_army"
  | "set_raids"
  | "set_rivals"
  | "offer_peace"
  | "set_goal";
export type CityJob = "build" | "food" | "timber" | "stone" | "clay" | "ore";
export type ChronicleScopeType = "era" | "recent_decade" | "citizen" | "bloodline" | "settlement";
export type ChronicleStyleType = "archival_telemetry" | "chronicler_annals" | "biographical_dossier";
export type NarratorModeType = "deterministic" | "ollama_readonly";
export type HallCategoryType =
  | "notable_citizens"
  | "rulers_and_founders"
  | "great_bloodlines"
  | "renowned_adventurers"
  | "archmages_and_scholars"
  | "historic_artifacts"
  | "labyrinth_conquerors"
  | "fallen_heroes_and_otherworlders";

export type CulturalSignificanceType = "ordinary" | "notable" | "cherished_heirloom" | "historic_relic";
export type TechTrackType = "scientific" | "arcane" | "magitech";
export type MagitechStatusType = "active" | "dormant";

export type ItemRarityType =
  | "common"
  | "uncommon"
  | "rare"
  | "epic"
  | "legendary"
  | "mythic"
  | "divine";
export type ItemCategoryType =
  | "tool"
  | "clothing"
  | "boots"
  | "pack"
  | "accessory"
  | "weapon"
  | "shield"
  | "armor";
export type EquipSlotType = "tool" | "clothing" | "boots" | "accessory" | "weapon" | "shield" | "armor";
export type ItemOwnerType = "citizen" | "settlement" | "guild" | "unclaimed";
export type CaravanStatusType = "outbound" | "returning" | "completed" | "aborted";

export type SettlementTierType = "encampment" | "hamlet" | "village" | "town" | "city";
export type SettlementStatusType = "active" | "declining" | "abandoned";
export type GovernanceType =
  | "informal_leadership"
  | "elders_council"
  | "clan_council"
  | "elected_leadership"
  | "hereditary_leadership";
export type PolityType =
  | "independent_settlement"
  | "clan_territory"
  | "confederation"
  | "city_state"
  | "kingdom";
export type BuildingStatusType = "under_construction" | "complete" | "damaged" | "abandoned";
export type CropStateType = "fallow" | "planted" | "growing" | "ready" | "withered";

export type MapLayer =
  | "biome"
  | "settlements"
  | "territory"
  | "trade"
  | "threat"
  | "mana"
  | "density"
  | "temperature"
  | "aridity"
  | "resources"
  | "elevation"
  | "moisture";

/** Compact living citizen marker tuple: [id, x, y, species_id, life_stage, action, origin_kind?] */
export type CompactMarker = [
  string,
  number,
  number,
  string,
  LifeStageType,
  CitizenActionType,
  SoulOriginKindType?,
  biological_sex?: string,
];
export type UnclaimedEstateMarker = [string, number, number, string, number];
export type WildlifeMarker = [string, number, number, string, string, number, string];
export type MonsterMarker = [string, number, number, string, string, string, string];
export type PartyMarker = [string, number, number, string, string, string, number];
export type LabyrinthMarker = [string, number, number, string, number];

export interface SpeciesConfig {
  id: string;
  name: string;
  color: string;
  average_lifespan_years: number;
  lifespan_variance_ratio: number;
  infancy_end_years: number;
  childhood_end_years: number;
  adolescence_end_years: number;
  adulthood_end_years: number;
  fertility_max_years: number;
  gestation_ticks: number;
  reproduction_cooldown_years: number;
  base_conception_chance: number;
  compatible_species: string[];
  adult_min_age_ratio: number;
  adult_max_age_ratio: number;
  biological_sexes: string[];
  attribute_modifiers: Record<string, number>;
  mana_capacity_multiplier: number;
  mana_recovery_multiplier: number;
  food_metabolism: number;
  water_metabolism: number;
  comfort_temp_min: number;
  comfort_temp_max: number;
  movement_efficiency: number;
  perception_bonus: number;
  preferred_biomes: BiomeType[];
  natural_affinities: string[];
  description: string;
}

export interface TileData {
  x: number;
  y: number;
  biome: BiomeType;
  elevation: number;
  moisture: number;
  temperature: number;
  base_moisture: number;
  base_temperature: number;
  aridity: number;
  fertility: number;
  seasonal_condition: SeasonalConditionType;
  mana_concentration: number;
  mana_reserve?: number | null;
  max_mana_reserve?: number | null;
  water_kind: WaterKindType;
  freshwater_amount: number;
  max_freshwater_amount: number;
  resource_type: ResourceType;
  resource_amount: number;
  max_resource_amount: number;
  resource_renewable: boolean;
}

export interface CitizenAttributes {
  STR: number;
  DEX: number;
  VIT: number;
  INT: number;
  AGI: number;
  WIS: number;
  CHA: number;
  LUK: number;
}

export interface CitizenAptitudes {
  physical: number;
  magical: number;
  crafting: number;
  learning: number;
  social: number;
  survival: number;
}

export interface CitizenTraits {
  curiosity: number;
  sociability: number;
  diligence: number;
  caution: number;
  ambition: number;
}

export interface CitizenNeeds {
  hunger: number;
  thirst: number;
  fatigue: number;
  safety: number;
}

export interface CitizenMemoryEntry {
  x: number;
  y: number;
  kind: "food" | "water" | "safe" | "settlement";
  last_seen_tick: number;
}

export interface CitizenPersonalEvent {
  tick: number;
  message: string;
}

export interface SkillEntry {
  skill_id: string;
  name: string;
  xp: number;
  rank: SkillRankType;
  rank_label: string;
  historical_highest_rank?: SkillRankType | null;
  next_rank_xp: number | null;
  acquired_tick: number;
}

export interface TitleRecord {
  title_id: string;
  name: string;
  reason: string;
  earned_tick: number;
}

export interface ClassHistoryEntry {
  class_id: string;
  class_name: string;
  earned_tick: number;
  reason: string;
}

export interface CitizenProgression {
  titles: string[];
  unique_skills: string[];
  equipment: Record<string, string | null>;
  elemental_affinities: Record<string, number>;
  natural_lifespan_years: number;
  generation: number;
  origin_tag: string;
  ancestry_composition?: Record<string, number>;
  heritage_label?: string | null;
}

export interface CitizenData {
  id: string;
  world_id: string;
  name: string;
  species_id: string;
  biological_sex: string;
  age_days: number;
  life_stage: LifeStageType;
  x: number;
  y: number;
  health: number;
  max_health: number;
  mana: number;
  max_mana: number;
  stamina: number;
  max_stamina: number;
  level: number;
  experience: number;
  experience_to_next: number;
  class_designation: string;
  occupation: string;
  life_status: LifeStatusType;
  cause_of_death: string | null;
  death_tick: number | null;
  current_action: CitizenActionType;
  decision_reason: string;
  family_id: string | null;
  mother_id: string | null;
  father_id: string | null;
  partner_id: string | null;
  pregnancy_ticks_remaining: number;
  pregnancy_partner_id: string | null;
  reproduction_cooldown: number;
  visited_sectors_count: number;
  home_settlement_id: string | null;
  home_x: number | null;
  home_y: number | null;
  nomadic_preference: number;
  guild_id: string | null;
  copper_balance: number;
  lifetime_earnings: number;
  lifetime_spending: number;
  equipped_items: Record<string, string | null>;
  recent_transactions: CitizenTransactionEntry[];
  inheritance_settled: boolean;
  last_salve_tick: number;
  magical_awakened?: boolean;
  awakening_tick?: number | null;
  primary_discipline?: string | null;
  awakening_reason?: string | null;
  mana_fatigue?: number;
  spells_cast_count?: number;
  active_buffs?: ActiveSpellBuff[];
  known_spells?: CitizenSpellEntry[];
  unique_skills_earned?: UniqueSkillRecord[];
  adventurer_rank?: SkillRankType | null;
  adventurer_reputation?: number;
  adventurer_retired?: boolean;
  party_id?: string | null;
  injury_severity?: number;
  injury_ticks?: number;
  combat_victories?: number;
  combat_retreats?: number;
  monsters_defeated?: number;
  quests_completed?: number;
  dungeons_explored?: number;
  origin_kind?: SoulOriginKindType;
  otherworld_background_id?: string | null;
  otherworld_arrival_tick?: number | null;
  otherworld_memories?: string[];
  otherworld_trait_id?: string | null;
  observer_influenced?: boolean;
  attributes: CitizenAttributes;
  aptitudes: CitizenAptitudes;
  traits: CitizenTraits;
  needs: CitizenNeeds;
  inventory: Record<string, number>;
  memory: CitizenMemoryEntry[];
  recent_positions: number[][];
  stuck_ticks: number;
  progression: CitizenProgression;
  skills: SkillEntry[];
  titles_earned: TitleRecord[];
  class_history: ClassHistoryEntry[];
  milestones: CitizenPersonalEvent[];
  recent_events: CitizenPersonalEvent[];
}

export interface RelationshipView {
  other_id: string;
  other_name: string;
  other_species_id: string;
  other_life_status: LifeStatusType;
  familiarity: number;
  trust: number;
  friendship: number;
  respect: number;
  affection: number;
  rivalry: number;
  family_bond: string;
}

export interface FamilyMemberRef {
  id: string;
  name: string;
  species_id: string;
  life_stage: LifeStageType;
  life_status: LifeStatusType;
  generation: number;
  relation: string;
}

export interface MentorshipView {
  role: "mentor" | "student";
  other_id: string;
  other_name: string;
  skill_id: string;
  skill_name: string;
  sessions_count: number;
  started_tick: number;
}

export interface CitizenTransactionEntry {
  tick: number;
  kind: string;
  summary: string;
  copper_delta: number;
}

export interface ItemProvenanceEntry {
  tick: number;
  event: string;
  actor_id: string | null;
  actor_name: string;
}

export interface ItemInstance {
  id: string;
  world_id: string;
  template_id: string;
  name: string;
  category: ItemCategoryType;
  equip_slot: EquipSlotType;
  icon: string;
  materials: string[];
  creator_id: string | null;
  creator_name: string;
  created_settlement_id: string | null;
  created_settlement_name: string;
  created_tick: number;
  quality: number;
  original_quality: number;
  rarity: ItemRarityType;
  durability: number;
  max_durability: number;
  repairs_count: number;
  owner_type: ItemOwnerType;
  owner_id: string;
  location_x: number;
  location_y: number;
  value_copper: number;
  functional_bonuses: Record<string, number>;
  reserved_combat_stats: Record<string, number>;
  enchantment_id?: string | null;
  enchantment_name?: string | null;
  enchantment_bonuses?: Record<string, number>;
  cultural_significance?: CulturalSignificanceType;
  generations_held?: number;
  artifact_title: string | null;
  is_heirloom: boolean;
  provenance: ItemProvenanceEntry[];
}

export interface CitizenSpellEntry {
  spell_id: string;
  name: string;
  discipline: string;
  complexity_tier: number;
  mastery_xp: number;
  mastery_rank: SkillRankType;
  times_cast: number;
  learned_tick: number;
  source: string;
}

export interface ActiveSpellBuff {
  spell_id: string;
  name: string;
  effect_type: string;
  magnitude: number;
  expires_tick: number;
}

export interface UniqueSkillRecord {
  skill_id: string;
  name: string;
  category: string;
  bonus_key: string;
  bonus_value: number;
  earned_tick: number;
  reason: string;
}

export interface SettlementTechRecord {
  tech_id: string;
  name: string;
  track: TechTrackType;
  discovered_tick: number;
  discovered_by_id: string | null;
  discovered_by_name: string;
  source: string;
}

export interface HistoricalDiscoveryRecord {
  id: string;
  world_id: string;
  kind: "spell" | "technology" | "magitech" | "unique_skill";
  ref_id: string;
  name: string;
  discoverer_id: string | null;
  discoverer_name: string;
  settlement_id: string | null;
  settlement_name: string | null;
  tick: number;
  currently_preserved: boolean;
  details: string;
}

export interface ResearchProjectData {
  id: string;
  world_id: string;
  settlement_id: string;
  settlement_name: string;
  target_kind: "technology" | "spell";
  target_id: string;
  target_name: string;
  track: string;
  progress: number;
  required_progress: number;
  lead_citizen_id: string | null;
  lead_citizen_name: string | null;
  contributors_count: number;
  started_tick: number;
  completed_tick: number | null;
  status: "active" | "completed" | "abandoned";
}

export interface MagitechDeviceData {
  id: string;
  world_id: string;
  settlement_id: string;
  settlement_name: string;
  device_type: string;
  name: string;
  status: MagitechStatusType;
  mana_upkeep_season: number;
  installed_tick: number;
  cycles_operated: number;
  last_powered_tick: number;
}

export interface ArcanaSummary {
  world_theme: WorldThemeType;
  awakened_living: number;
  awakened_adults: number;
  living_adults: number;
  awakening_rate_pct: number;
  discipline_counts: Record<string, number>;
  spells_discovered_count: number;
  total_spells_known: number;
  total_spells_cast: number;
  unique_skills_count: number;
  enchanted_items_count: number;
  legendary_items_count: number;
  mythic_items_count: number;
  heirloom_items_count: number;
  scientific_techs_discovered: number;
  arcane_techs_discovered: number;
  active_research_projects: number;
  arcane_academies_count: number;
  arcane_guilds_count: number;
  magitech_devices_active: number;
  magitech_devices_dormant: number;
  total_mana_crystal_charge: number;
  mean_tile_mana_reserve_ratio: number;
  lost_discoveries_count: number;
}

export interface TradeRouteData {
  id: string;
  world_id: string;
  settlement_a_id: string;
  settlement_a_name: string;
  settlement_b_id: string;
  settlement_b_name: string;
  ax: number;
  ay: number;
  bx: number;
  by: number;
  distance: number;
  trips_completed: number;
  total_goods_moved: number;
  total_copper_volume: number;
  primary_goods: string[];
  agreement_active: boolean;
  established_tick: number;
  last_trip_tick: number;
}

export interface CaravanData {
  id: string;
  world_id: string;
  merchant_id: string;
  merchant_name: string;
  origin_settlement_id: string;
  origin_name: string;
  destination_settlement_id: string;
  destination_name: string;
  x: number;
  y: number;
  dest_x: number;
  dest_y: number;
  status: CaravanStatusType;
  cargo: Record<string, number>;
  purse_copper: number;
  departed_tick: number;
  expected_profit_copper: number;
}

export interface MarketTransactionData {
  id: number | null;
  world_id: string;
  tick: number;
  settlement_id: string;
  settlement_name: string;
  kind: "buy" | "sell" | "barter" | "caravan" | "mint" | "wage" | "inheritance" | "guild";
  actor_id: string | null;
  actor_name: string;
  commodity_or_item: string;
  quantity: number;
  copper_amount: number;
  summary: string;
}

export interface UnclaimedEstateData {
  id: string;
  world_id: string;
  deceased_citizen_id: string;
  deceased_name: string;
  death_tick: number;
  copper_balance: number;
  item_ids: string[];
  x: number;
  y: number;
  status: "unclaimed" | "claimed";
}

export interface EconomySummary {
  total_currency_copper: number;
  currency_minted_total: number;
  currency_retired_total: number;
  issuing_settlements: number;
  currency_accepting_settlements: number;
  active_markets: number;
  active_workshops: number;
  active_smelteries: number;
  active_smithies: number;
  active_trade_routes: number;
  trade_agreements: number;
  active_caravans: number;
  total_items: number;
  rarity_counts: Record<string, number>;
  total_trade_transactions: number;
  total_trade_volume_copper: number;
  total_goods_crafted: number;
  unclaimed_estates_count: number;
  unclaimed_copper: number;
}

export interface BuildingData {
  id: string;
  settlement_id: string;
  building_type: string;
  name: string;
  x: number;
  y: number;
  status: BuildingStatusType;
  work_progress: number;
  work_required: number;
  condition: number;
  built_tick: number | null;
  owner_citizen_id?: string | null;
  player_ordered?: boolean;
}

export interface SettlementManagement {
  auto_build: boolean;
  workers: Partial<Record<CityJob, number>>;
  priority_building_id: string | null;
  raids: boolean;
  last_raid_tick: number;
  raids_faced: number;
  raids_beaten: number;
}

export interface BuildOption {
  building_type: string;
  name: string;
  description: string;
  cost: Record<string, number>;
  missing: Record<string, number>;
  blocked_reason: string | null;
  tiles: Array<[number, number]>;
  is_wall: boolean;
}

export interface ArmyUnitOption {
  unit: string;
  name: string;
  description: string;
  cost: Record<string, number>;
  missing: Record<string, number>;
  blocked_reason: string | null;
}

export type GoalId = "grow" | "raids" | "survive" | "unite";
/** What the player is playing for in this world. Measured by the simulation. */
export interface GoalState {
  goal_id: GoalId | null;
  status: "none" | "active" | "won" | "lost";
  title: string;
  settlement_id: string | null;
  started_tick: number;
  ended_tick: number | null;
  progress: number;
  target: number;
  target_tier: SettlementTierType | null;
  note: string;
  won: Array<{ goal_id: string; title: string; tick: number }>;
}

export interface GoalChoice {
  id: GoalId;
  title: string;
  level: string;
  description: string;
  changes: string;
  target: number;
  blocked_reason: string | null;
}

export type RivalLevel = "off" | "cautious" | "bold";
/** Whether other realms act by themselves, and which one the player leads. */
export interface RivalryState {
  level: RivalLevel;
  polity_id: string | null;
  city_ids: string[];
  since_tick: number;
}

/** A city's army, or raiders on their way to one. */
export interface ArmyView {
  id: string;
  name: string;
  side: "city" | "raiders";
  /** Led by a rival kingdom. */
  ai?: boolean;
  /** At war with the player, or marching on one of their cities. */
  foe?: boolean;
  home_settlement_id: string;
  x: number;
  y: number;
  order: "guard" | "move" | "attack" | "return";
  status: "mustering" | "idle" | "marching" | "fighting";
  post_x: number;
  post_y: number;
  target_kind: "army" | "monster" | "settlement" | null;
  target_id: string | null;
  target_name: string;
  siege: number;
  /** Has taken to ships of its own. */
  ships?: boolean;
  /** Stands on open water right now. */
  at_sea?: boolean;
  formed_tick: number;
  ready_tick: number;
  food: number;
  water: number;
  kills: number;
  losses: number;
  note: string;
  count: number;
  first_count: number;
  health: number;
  power: number;
  units: Record<string, number>;
}
/** [from x, from y, to x, to y] */
export type TowerShot = [number, number, number, number];

export interface CityBuildOptions {
  settlement_id: string;
  options: BuildOption[];
  worker_count: number;
  settler_food_cost: number;
  repair_costs: Record<string, Record<string, number>>;
  refunds: Record<string, Record<string, number>>;
  rank_goal: { tier: SettlementTierType; at_risk: boolean; needs: string[] } | null;
  units: ArmyUnitOption[];
  recruits: number;
}

export interface FarmPlotData {
  id: string;
  settlement_id: string;
  x: number;
  y: number;
  crop_state: CropStateType;
  growth_progress: number;
  watered_level: number;
  tended_ticks: number;
  last_harvest_yield: number;
  total_harvested: number;
}

export interface LeadershipHistoryEntry {
  tick: number;
  leader_id: string;
  leader_name: string;
  governance_type: GovernanceType;
  reason: string;
}

export interface SettlementKnowledgeEntry {
  skill_id: string;
  skill_name: string;
  highest_rank: SkillRankType;
  master_citizen_id: string | null;
  master_name: string;
  recorded_tick: number;
}

export interface SettlementHistoryEntry {
  tick: number;
  category: string;
  message: string;
}

export interface SettlementReserves {
  food: number;
  water: number;
  timber: number;
  stone: number;
  clay: number;
  ore?: number;
  minerals?: number;
  planks?: number;
  pottery?: number;
  woven_cloth?: number;
  herbal_salve?: number;
  preserved_food?: number;
  metal_ingot?: number;
  food_capacity: number;
  water_capacity: number;
  material_capacity: number;
}

export interface SettlementData {
  management: SettlementManagement;
  id: string;
  world_id: string;
  name: string;
  tier: SettlementTierType;
  status: SettlementStatusType;
  x: number;
  y: number;
  founded_tick: number;
  abandoned_tick: number | null;
  zero_pop_ticks: number;
  founder_ids: string[];
  polity_id: string | null;
  polity_name?: string | null;
  is_capital: boolean;
  governance_type: GovernanceType;
  leader_id: string | null;
  leader_name: string | null;
  council_ids: string[];
  legitimacy: number;
  reserves: SettlementReserves;
  housing_capacity: number;
  resident_count: number;
  buildings_complete: number;
  buildings_constructing: number;
  farms_count: number;
  total_harvested: number;
  total_spoiled: number;
  shortage_ticks: number;
  treasury_copper: number;
  currency_issuing: boolean;
  currency_accepted: boolean;
  currency_name: string | null;
  minted_this_season: number;
  market_prices: Record<string, number>;
  trade_partner_ids: string[];
  production_counts: Record<string, number>;
  mana_crystal_charge?: number;
  mana_crystal_capacity?: number;
  spell_archive?: string[];
  discovered_tech_ids?: string[];
  leadership_history: LeadershipHistoryEntry[];
  knowledge_archive: SettlementKnowledgeEntry[];
  recent_history: SettlementHistoryEntry[];
}

export interface PolityData {
  id: string;
  world_id: string;
  name: string;
  polity_type: PolityType;
  capital_settlement_id: string;
  leader_id: string | null;
  leader_name: string | null;
  founded_tick: number;
  status: "active" | "dissolved";
  color: string;
  member_settlement_ids: string[];
  total_population: number;
}

export interface GuildMemberView {
  citizen_id: string;
  name: string;
  species_id: string;
  level: number;
  role: "leader" | "member";
  life_status: LifeStatusType;
  joined_tick: number;
}

export interface GuildData {
  id: string;
  world_id: string;
  name: string;
  guild_type: string;
  guild_type_name: string;
  purpose: string;
  home_settlement_id: string | null;
  home_settlement_name: string | null;
  leader_id: string | null;
  leader_name: string | null;
  founded_tick: number;
  guild_rank: string;
  reputation: number;
  treasury_copper: number;
  shared_reserves: Record<string, number>;
  member_count: number;
  members: GuildMemberView[];
  activity_log: SettlementHistoryEntry[];
}

export interface SettlementDetailResponse {
  settlement: SettlementData;
  buildings: BuildingData[];
  farms: FarmPlotData[];
  residents: CitizenData[];
  guilds: GuildData[];
  polity: PolityData | null;
  market_items: ItemInstance[];
  trade_routes: TradeRouteData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  technologies?: SettlementTechRecord[];
  research_projects?: ResearchProjectData[];
  magitech_devices?: MagitechDeviceData[];
}

export interface TerritoryCell {
  x: number;
  y: number;
  layer: "resource_use" | "community" | "political" | "overlap";
  settlement_id: string;
  polity_id: string | null;
  color: string;
}

export interface CivicSummary {
  active_settlements: number;
  abandoned_settlements: number;
  settled_population: number;
  nomadic_population: number;
  total_buildings: number;
  under_construction: number;
  total_farms: number;
  total_polities: number;
  active_guilds: number;
  total_food_reserves: number;
  total_water_reserves: number;
  total_harvested: number;
  tier_counts: Record<string, number>;
  governance_counts: Record<string, number>;
  polity_type_counts: Record<string, number>;
}

export interface CitizenDetailResponse {
  citizen: CitizenData;
  family_surname: string | null;
  home_settlement_name: string | null;
  guild_name: string | null;
  relationships: RelationshipView[];
  family_members: FamilyMemberRef[];
  mentorships: MentorshipView[];
  owned_items: ItemInstance[];
  household_copper: number;
  party_name?: string | null;
  active_quest_title?: string | null;
  combat_rating?: number;
  combat_records?: CombatRecordData[];
}

export interface FamilyTreeNode {
  id: string;
  name: string;
  species_id: string;
  life_stage: LifeStageType;
  life_status: LifeStatusType;
  generation: number;
  level: number;
  class_designation: string;
  mother_id: string | null;
  father_id: string | null;
  partner_id: string | null;
  relation_to_root: string;
  heritage_label?: string | null;
}

export interface FamilyTreeResponse {
  root_id: string;
  family_surname: string | null;
  nodes: FamilyTreeNode[];
}

export interface SystemNotification {
  id: number | null;
  world_id: string;
  tick: number;
  category: NotificationCategoryType;
  title: string;
  message: string;
  citizen_id: string | null;
  created_at: string;
}

export interface PopulationHistoryPoint {
  tick: number;
  year: number;
  living: number;
  deceased: number;
  births: number;
  families: number;
  max_generation: number;
  average_level: number;
}

export interface PerformanceTelemetry {
  avg_tick_ms: number;
  actual_tps: number;
  target_speed: number;
  warning: string | null;
  living_count: number;
  archived_count: number;
  memory_mb?: number;
  world_width?: number;
  world_height?: number;
  recommended_max_speed?: number;
  hardware_tier?: string;
}

export interface ChronicleStatus {
  active: boolean;
  start_tick: number;
  target_tick: number;
  current_tick: number;
  years_requested: number;
  progress_pct: number;
  actual_tps: number;
}

export interface ChronicleSummary {
  start_tick: number;
  end_tick: number;
  start_year: number;
  end_year: number;
  completed: boolean;
  cancelled: boolean;
  births: number;
  deaths: number;
  start_living: number;
  end_living: number;
  new_families: number;
  class_awakenings: number;
  titles_earned: number;
  max_generation: number;
  highest_level: number;
  settlements_founded: number;
  settlements_abandoned: number;
  start_settled: number;
  end_settled: number;
  buildings_constructed: number;
  agricultural_harvest_total: number;
  shortage_events: number;
  leadership_changes: number;
  polities_formed: number;
  guilds_founded: number;
  migrations: number;
  currencies_adopted?: number;
  markets_opened?: number;
  trade_transactions?: number;
  items_crafted?: number;
  goods_refined?: number;
  trade_routes_established?: number;
  caravans_completed?: number;
  currency_minted?: number;
  notable_items_crafted?: string[];
  magical_awakenings?: number;
  spells_discovered?: number;
  spells_cast?: number;
  unique_skills_earned?: number;
  enchantments_completed?: number;
  technologies_discovered?: number;
  magitech_devices_built?: number;
  combat_encounters?: number;
  monsters_defeated?: number;
  citizens_fallen_combat?: number;
  quests_completed?: number;
  parties_formed?: number;
  expeditions_launched?: number;
  dungeon_floors_cleared?: number;
  guardians_defeated?: number;
  artifacts_ascended?: number;
  diplomatic_treaties?: number;
  disasters_occurred?: number;
  elapsed_seconds: number;
  highlights: string[];
}

export interface PopulationSummary {
  total: number;
  living: number;
  deceased: number;
  awakened: boolean;
  total_births: number;
  active_families: number;
  max_generation: number;
  average_level: number;
  highest_level: number;
  highest_skill_rank: SkillRankType;
  species_living: Record<string, number>;
  species_deceased: Record<string, number>;
  ancestry_living?: Record<string, number>;
  life_stage_counts: Record<string, number>;
  generation_counts: Record<string, number>;
  class_counts: Record<string, number>;
  skill_counts: Record<string, number>;
  deaths_by_cause: Record<string, number>;
  mean_health_ratio: number;
  mean_mana_ratio: number;
  mean_hunger: number;
  mean_thirst: number;
}

export interface WorldSummary {
  total_tiles: number;
  land_tiles: number;
  water_tiles: number;
  biome_counts: Record<BiomeType, number>;
  biome_percentages: Record<BiomeType, number>;
  resource_counts: Record<Exclude<ResourceType, "none">, number>;
  resource_totals: Record<Exclude<ResourceType, "none">, number>;
}

export interface ClimateTelemetry {
  mean_temperature: number;
  north_temperature: number;
  equator_temperature: number;
  south_temperature: number;
  mean_moisture: number;
  mean_aridity: number;
  mean_fertility: number;
  mean_mana: number;
  freshwater_tiles: number;
  freshwater_total: number;
  freezing_tiles: number;
  arid_tiles: number;
  lush_tiles: number;
  renewable_total: number;
  renewable_capacity: number;
  renewable_ratio: number;
  nonrenewable_total: number;
  nonrenewable_capacity: number;
  nonrenewable_ratio: number;
}

export interface ClimateHistoryPoint {
  id: number | null;
  world_id: string;
  tick: number;
  year: number;
  north_season: SeasonType;
  south_season: SeasonType;
  mean_temperature: number;
  north_temperature: number;
  equator_temperature: number;
  south_temperature: number;
  mean_moisture: number;
  mean_aridity: number;
  mean_fertility: number;
  renewable_total: number;
  nonrenewable_total: number;
  created_at: string;
}

export interface AutosaveStatus {
  interval_ticks: number;
  seasonal_interval_ticks: number;
  last_saved_tick: number;
  last_save_reason: string;
  dirty: boolean;
}

export interface ClockState {
  tick: number;
  year: number;
  season: SeasonType;
  north_season: SeasonType;
  south_season: SeasonType;
  day: number;
  day_of_year: number;
  running: boolean;
  speed: number;
}

export interface WorldEvent {
  id: number | null;
  world_id: string;
  tick: number;
  category: string;
  message: string;
  source_kind?: EventSourceKindType;
  created_at: string;
}

export interface WorldMetadata {
  id: string;
  name: string;
  seed: string;
  width: number;
  height: number;
  current_tick: number;
  world_hash: string;
  simulation_hash: string;
  world_theme: WorldThemeType;
  awakened: boolean;
  awakening_tick: number | null;
  ecosystems_initialized?: boolean;
  labyrinth_discovered?: boolean;
  labyrinth_x?: number | null;
  labyrinth_y?: number | null;
  otherworld_enabled?: boolean;
  observer_mode?: ObserverModeType;
  intervention_count?: number;
  summary: WorldSummary;
  autosave_interval: number;
  created_at: string;
  updated_at: string;
}

export interface WildlifeEntityData {
  id: string;
  world_id: string;
  species_id: string;
  name: string;
  diet: "herbivore" | "omnivore" | "predator" | "aquatic";
  x: number;
  y: number;
  home_x: number;
  home_y: number;
  group_size: number;
  max_group_size: number;
  health: number;
  max_health: number;
  level: number;
  threat_rank: SkillRankType;
  hunger: number;
  age_days: number;
  status: "alive" | "deceased";
  last_repro_tick: number;
  color: string;
}

export interface MonsterEntityData {
  id: string;
  world_id: string;
  species_id: string;
  name: string;
  category: string;
  threat_rank: SkillRankType;
  level: number;
  x: number;
  y: number;
  home_x: number;
  home_y: number;
  health: number;
  max_health: number;
  mana: number;
  max_mana: number;
  attack: number;
  defense: number;
  magic_power: number;
  agility: number;
  elemental_affinity: string;
  abilities: string[];
  territory_radius: number;
  aggression: number;
  status: "alive" | "defeated";
  is_unique_guardian: boolean;
  dungeon_id: string | null;
  floor_number: number | null;
  age_days: number;
  kills_count: number;
  defeated_tick: number | null;
  defeated_by_names: string[];
  color: string;
}

export interface AdventurerPartyData {
  id: string;
  world_id: string;
  name: string;
  guild_id: string | null;
  guild_name: string | null;
  leader_id: string;
  leader_name: string;
  member_ids: string[];
  member_names: string[];
  x: number;
  y: number;
  home_settlement_id: string | null;
  target_x: number | null;
  target_y: number | null;
  active_quest_id: string | null;
  dungeon_id: string | null;
  current_floor: number | null;
  status: "forming" | "traveling" | "engaged" | "delving" | "returning" | "disbanded";
  provisions_food: number;
  provisions_water: number;
  provisions_salve: number;
  loot_copper: number;
  loot_materials: Record<string, number>;
  party_rank: SkillRankType;
  formed_tick: number;
  expeditions_completed: number;
  retreat_reason: string | null;
}

export interface QuestData {
  id: string;
  world_id: string;
  quest_type: string;
  title: string;
  description: string;
  rank: SkillRankType;
  issuer_type: "settlement" | "guild" | "citizen";
  issuer_id: string;
  issuer_name: string;
  guild_id: string | null;
  target_x: number;
  target_y: number;
  target_entity_id: string | null;
  target_resource: string | null;
  target_amount: number;
  target_floor: number | null;
  escrow_copper: number;
  escrow_item_ids: string[];
  status: "open" | "accepted" | "completed" | "failed" | "expired";
  assigned_party_id: string | null;
  assigned_citizen_ids: string[];
  created_tick: number;
  expires_tick: number;
  completed_tick: number | null;
  outcome_summary: string;
}

export interface DungeonRoomData {
  room_id: string;
  name: string;
  kind: string;
  explored: boolean;
  cleared: boolean;
  resource_cache: Record<string, number>;
  hazard_note: string;
}

export interface DungeonFloorData {
  dungeon_id: string;
  floor_number: number;
  name: string;
  theme_elements: string[];
  threat_rank: SkillRankType;
  environmental_effect: string;
  rooms: DungeonRoomData[];
  explored_rooms: number;
  total_rooms: number;
  exploration_pct: number;
  guardian_id: string | null;
  guardian_name: string;
  guardian_rank: SkillRankType;
  guardian_defeated: boolean;
  guardian_defeated_tick: number | null;
  guardian_victors: string[];
  minor_creatures_remaining: number;
  last_visited_tick: number;
  unlocked: boolean;
}

export interface DungeonData {
  id: string;
  world_id: string;
  name: string;
  x: number;
  y: number;
  discovered: boolean;
  discovered_tick: number | null;
  discovered_by_id: string | null;
  discovered_by_name: string;
  deepest_floor_reached: number;
  deepest_floor_cleared: number;
  total_expeditions: number;
  total_casualties: number;
  floors: DungeonFloorData[];
}

export interface ExpeditionRecordData {
  id: string;
  world_id: string;
  dungeon_id: string;
  dungeon_name: string;
  party_id: string;
  party_name: string;
  leader_name: string;
  member_names: string[];
  floor_number: number;
  floor_name: string;
  started_tick: number;
  ended_tick: number | null;
  outcome: string;
  rooms_mapped: number;
  casualties: number;
  loot_summary: string;
  notes: string;
}

export interface CombatRecordData {
  id: string;
  world_id: string;
  tick: number;
  x: number;
  y: number;
  location_label: string;
  encounter_kind: "hunt" | "monster" | "dungeon" | "guardian" | "skirmish";
  attacker_ids: string[];
  attacker_names: string[];
  defender_id: string;
  defender_name: string;
  defender_rank: SkillRankType;
  rounds: number;
  outcome: "victory" | "retreat" | "defeat" | "draw";
  damage_dealt: number;
  damage_taken: number;
  casualties: string[];
  notable_spells: string[];
  notable_items: string[];
  loot_summary: string;
  summary: string;
}

export interface DiplomaticRelationData {
  id: string;
  world_id: string;
  polity_a_id: string;
  polity_a_name: string;
  polity_b_id: string;
  polity_b_name: string;
  state: "neutral" | "trade_pact" | "non_aggression" | "alliance" | "dispute" | "defensive_skirmish";
  trust: number;
  border_friction: number;
  trade_volume: number;
  last_change_tick: number;
  notes: string;
}

export interface WorldDisasterData {
  id: string;
  world_id: string;
  disaster_type: string;
  name: string;
  x: number;
  y: number;
  radius: number;
  severity: number;
  started_tick: number;
  duration_ticks: number;
  ends_tick: number;
  status: "active" | "resolved";
  trigger_reason: string;
  impact_summary: string;
}

export interface LegendsSummary {
  ecosystems_initialized: boolean;
  wildlife_groups_alive: number;
  wildlife_individuals_total: number;
  monsters_alive: number;
  monsters_defeated_total: number;
  registered_adventurers: number;
  retired_adventurers: number;
  active_parties: number;
  open_quests: number;
  active_quests: number;
  completed_quests: number;
  total_escrow_copper: number;
  labyrinth_discovered: boolean;
  labyrinth_deepest_cleared: number;
  labyrinth_expeditions: number;
  guardians_defeated: number;
  combat_encounters_total: number;
  combat_casualties_total: number;
  divine_artifacts_count: number;
  mythic_artifacts_count: number;
  legendary_artifacts_count: number;
  active_disasters: number;
  diplomatic_alliances: number;
  diplomatic_trade_pacts: number;
  diplomatic_disputes: number;
  adventurer_rank_counts: Record<string, number>;
}

export interface BestiaryResponse {
  wildlife: WildlifeEntityData[];
  monsters: MonsterEntityData[];
  wildlife_species: Array<Record<string, unknown>>;
  monster_species: Array<Record<string, unknown>>;
}

export interface DungeonStateResponse {
  dungeon: DungeonData | null;
  expeditions: ExpeditionRecordData[];
}

export interface WorldFullState {
  armies?: ArmyView[];
  rivalry?: RivalryState;
  goal?: GoalState;
  world: WorldMetadata;
  tiles: TileData[];
  clock: ClockState;
  events: WorldEvent[];
  climate: ClimateTelemetry;
  climate_history: ClimateHistoryPoint[];
  population_history: PopulationHistoryPoint[];
  autosave: AutosaveStatus;
  citizens: CitizenData[];
  population: PopulationSummary;
  settlements: SettlementData[];
  buildings: BuildingData[];
  farms: FarmPlotData[];
  polities: PolityData[];
  guilds: GuildData[];
  territory_cells: TerritoryCell[];
  civic: CivicSummary;
  trade_routes: TradeRouteData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  caravans: CaravanData[];
  notable_items: ItemInstance[];
  market_transactions: MarketTransactionData[];
  economy: EconomySummary;
  arcana?: ArcanaSummary;
  research_projects?: ResearchProjectData[];
  magitech_devices?: MagitechDeviceData[];
  historical_discoveries?: HistoricalDiscoveryRecord[];
  legends?: LegendsSummary;
  wildlife?: WildlifeEntityData[];
  monsters?: MonsterEntityData[];
  parties?: AdventurerPartyData[];
  quests?: QuestData[];
  dungeon?: DungeonData | null;
  expeditions?: ExpeditionRecordData[];
  combat_records?: CombatRecordData[];
  diplomacy?: DiplomaticRelationData[];
  disasters?: WorldDisasterData[];
  otherworld?: OtherworldSummary;
  sanctuary_wards?: SanctuaryWardData[];
  notifications: SystemNotification[];
  performance: PerformanceTelemetry;
  chronicle: ChronicleStatus;
}

export interface CompactMapFrame {
  world_id: string;
  tick: number;
  clock: ClockState;
  markers: CompactMarker[];
  wildlife_markers?: WildlifeMarker[];
  monster_markers?: MonsterMarker[];
  party_markers?: PartyMarker[];
  armies?: ArmyView[];
  rivalry?: RivalryState;
  goal?: GoalState;
  tower_shots?: TowerShot[];
  threat_grid?: number[] | null;
  labyrinth_marker?: LabyrinthMarker | null;
  disasters?: WorldDisasterData[];
  sanctuary_wards?: SanctuaryWardData[];
  unclaimed_estate_markers?: UnclaimedEstateMarker[];
  tiles: TileData[] | null;
  settlements: SettlementData[];
  buildings: BuildingData[];
  farms: FarmPlotData[];
  polities: PolityData[];
  guilds: GuildData[];
  territory_cells: TerritoryCell[];
  civic: CivicSummary;
  trade_routes: TradeRouteData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  caravans: CaravanData[];
  economy: EconomySummary;
  arcana?: ArcanaSummary;
  legends?: LegendsSummary;
  otherworld?: OtherworldSummary;
  summary: WorldSummary;
  climate: ClimateTelemetry;
  population: PopulationSummary;
  autosave: AutosaveStatus;
  performance: PerformanceTelemetry;
  chronicle: ChronicleStatus;
  events: WorldEvent[];
  climate_history: ClimateHistoryPoint[];
  population_history: PopulationHistoryPoint[];
  notifications: SystemNotification[];
  simulation_hash: string;
}

export interface PaginatedCitizensResponse {
  items: CitizenData[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface SaveWorldResponse {
  world: WorldMetadata;
  events: WorldEvent[];
  autosave: AutosaveStatus;
}

export interface AwakenPopulationRequest {
  population_size: number;
  allocation_mode: AllocationModeType;
  species_weights?: Record<string, number>;
  world_theme?: WorldThemeType;
  confirmed: boolean;
}

export interface WsMessage {
  type: "clock_update" | "world_changed" | "chronicle_progress" | "chronicle_complete";
  world_id: string | null;
  clock: ClockState;
  climate?: ClimateTelemetry;
  population?: PopulationSummary;
  civic?: CivicSummary;
  economy?: EconomySummary;
  arcana?: ArcanaSummary;
  legends?: LegendsSummary;
  autosave?: AutosaveStatus;
  performance?: PerformanceTelemetry;
  chronicle?: ChronicleStatus;
  season_changed?: boolean;
  new_notifications?: SystemNotification[];
  summary?: ChronicleSummary;
}

// ---- v0.9 Otherworld: Beyond the Veil, Observer Interventions, Narration & Hall of Legends ----

export interface SanctuaryWardData {
  id: string;
  world_id: string;
  x: number;
  y: number;
  radius: number;
  started_tick: number;
  expires_tick: number;
  label: string;
}

export interface ObserverInterventionData {
  id: string;
  world_id: string;
  tick: number;
  intervention_type: string;
  target_type: string;
  target_id: string | null;
  x: number | null;
  y: number | null;
  parameters: Record<string, unknown>;
  effect_summary: string;
  ledger_delta: Record<string, unknown>;
  created_at: string;
}

export interface ChronicleEntryData {
  id: string;
  world_id: string;
  scope: ChronicleScopeType;
  style: ChronicleStyleType;
  narrator_mode: NarratorModeType;
  model_name: string | null;
  title: string;
  start_tick: number;
  end_tick: number;
  subject_id: string | null;
  subject_name: string | null;
  source_fact_hash: string;
  deterministic_text: string;
  narrative_text: string;
  contains_interventions: boolean;
  created_at: string;
}

export interface HallOfLegendsEntryData {
  id: string;
  world_id: string;
  category: HallCategoryType;
  entity_type: string;
  entity_id: string;
  name: string;
  subtitle: string;
  score: number;
  achieved_tick: number;
  origin_purity: OriginPurityType;
  life_status: string | null;
  summary: string;
  details: Record<string, unknown>;
}

export interface OtherworlderRecordData {
  citizen_id: string;
  name: string;
  species_id: string;
  origin_kind: SoulOriginKindType;
  life_status: LifeStatusType;
  age_years: number;
  level: number;
  class_designation: string;
  occupation: string;
  arrival_tick: number;
  death_tick: number | null;
  cause_of_death: string | null;
  x: number;
  y: number;
  background_id: string | null;
  background_name: string;
  former_realm_label: string;
  trait_id: string | null;
  trait_name: string;
  trait_description: string;
  memories: string[];
  observer_influenced: boolean;
  home_settlement_id: string | null;
  home_settlement_name: string | null;
  family_id: string | null;
  family_surname: string | null;
  parent_names: string[];
  partner_name: string | null;
  children_count: number;
  descendants_count: number;
  titles: string[];
  unique_skills: string[];
  quests_completed: number;
  monsters_defeated: number;
  milestones: CitizenPersonalEvent[];
}

export interface OtherworldSummary {
  otherworld_enabled: boolean;
  observer_mode: ObserverModeType;
  intervention_count: number;
  otherworlders_living: number;
  otherworlders_total: number;
  summoned_total: number;
  reincarnated_total: number;
  transmigrated_total: number;
  active_sanctuaries: number;
  unclaimed_expedition_estates: number;
  hall_of_legends_count: number;
  chronicles_count: number;
  observer_resources_granted: number;
  observer_mana_injected: number;
  observer_mana_drained: number;
  expedition_estates_recovered: number;
}

export interface BloodlineLineageMember {
  citizen_id: string;
  name: string;
  species_id: string;
  generation: number;
  life_status: LifeStatusType;
  age_years: number;
  level: number;
  class_designation: string;
  origin_kind: SoulOriginKindType;
  observer_influenced: boolean;
  x: number;
  y: number;
  titles_count: number;
}

export interface BloodlineLineageSummary {
  family_id: string;
  surname: string;
  founded_tick: number;
  max_generation: number;
  living_count: number;
  deceased_count: number;
  recommended_follow_citizen_id: string | null;
  heirlooms: string[];
  members: BloodlineLineageMember[];
}

export interface ExecuteInterventionRequest {
  intervention_type: InterventionType;
  target_citizen_id?: string | null;
  target_settlement_id?: string | null;
  x?: number | null;
  y?: number | null;
  species_id?: string | null;
  background_id?: string | null;
  resource_type?: string | null;
  amount?: number | null;
  mana_delta?: number | null;
  duration_ticks?: number | null;
  population_count?: number | null;
  settlement_name?: string | null;
  settlement_tier?: SettlementTierType | null;
  is_capital?: boolean;
  polity_name?: string | null;
  target_settlement_b_id?: string | null;
  road_type?: "dirt_road" | "stone_road" | null;
  building_type?: string | null;
  building_id?: string | null;
  workers?: Partial<Record<CityJob, number>> | null;
  auto_build?: boolean | null;
  free?: boolean;
  path?: Array<[number, number]> | null;
  unit_type?: string | null;
  army_id?: string | null;
  army_order?: "go" | "stop" | "return" | null;
  attack_city?: boolean;
  raids?: boolean | null;
  rivals?: RivalLevel | null;
  /** Which goal to play for; null gives the current one up. */
  goal?: GoalId | null;
  confirmed: boolean;
}

export interface RoadSegmentData {
  id: string;
  world_id: string;
  settlement_a_id: string;
  settlement_b_id: string;
  settlement_a_name: string;
  settlement_b_name: string;
  road_type: "dirt_road" | "stone_road";
  status: "under_construction" | "complete" | "damaged" | "abandoned";
  tiles: number[][];
  work_progress: number;
  work_required: number;
  condition: number;
  built_tick: number | null;
  observer_built: boolean;
}

export interface FactionConflictData {
  id: string;
  world_id: string;
  polity_a_id: string;
  polity_a_name: string;
  polity_b_id: string;
  polity_b_name: string;
  ally_a_ids: string[];
  ally_b_ids: string[];
  cause: "territory" | "settlement" | "resources" | "political_dispute" | "trade_rivalry";
  cause_detail: string;
  status: "active" | "peace_treaty" | "truce";
  started_tick: number;
  ended_tick: number | null;
  intensity: number;
  casualties_a: number;
  casualties_b: number;
  displaced_count: number;
  settlements_changed: string[];
  outcome_summary: string;
}

export interface GenerateChronicleRequest {
  scope: ChronicleScopeType;
  style: ChronicleStyleType;
  start_tick?: number | null;
  end_tick?: number | null;
  subject_id?: string | null;
  use_ollama?: boolean;
}

export interface OllamaStatusResponse {
  enabled: boolean;
  base_url: string;
  model: string;
  available: boolean;
  installed_models: string[];
  read_only_enforced: boolean;
  status_message: string;
}

export interface OtherworldBackgroundDef {
  id: string;
  name: string;
  former_realm_label: string;
  summary: string;
  domain_focus: string[];
  memories: string[];
}

export interface OtherworldTraitDef {
  id: string;
  name: string;
  description: string;
  bonus_key: string;
  bonus_value: number;
}

// ---- v1.0 Worlds Without End Types ----

export type CartographicStyle = "rich" | "classic";

export interface PackedTilesResponse {
  world_id: string;
  width: number;
  height: number;
  tick: number;
  biome_lut: string[];
  water_kind_lut: string[];
  resource_lut: string[];
  condition_lut: string[];
  biome: number[];
  water_kind: number[];
  resource_type: number[];
  seasonal_condition: number[];
  elevation: number[];
  moisture: number[];
  temperature: number[];
  aridity: number[];
  fertility: number[];
  mana_conc: number[];
  mana_reserve: number[];
  max_mana_reserve: number[];
  freshwater: number[];
  resource_amount: number[];
  max_resource_amount: number[];
}

export interface WorldCheckpointData {
  id: string;
  world_id: string;
  label: string;
  tick: number;
  year: number;
  notes: string;
  snapshot_path: string;
  size_bytes: number;
  world_hash: string;
  simulation_hash: string;
  summary: Record<string, unknown>;
  created_at: string;
}

export interface BackupInfoData {
  filename: string;
  path: string;
  size_bytes: number;
  created_at: string;
  integrity_ok: boolean | null;
}

export interface TimelineComparisonSnapshot {
  ref_id: string;
  label: string;
  kind: "world" | "checkpoint";
  tick: number;
  year: number;
  width: number;
  height: number;
  world_theme: string;
  living: number;
  deceased: number;
  families: number;
  max_generation: number;
  settlements_active: number;
  buildings_complete: number;
  polities: number;
  guilds: number;
  awakened_mages: number;
  otherworlders_total: number;
  completed_quests: number;
  total_currency_copper: number;
  hall_entries: number;
  interventions: number;
  simulation_hash: string;
}

export interface TimelineComparisonResponse {
  left: TimelineComparisonSnapshot;
  right: TimelineComparisonSnapshot;
  deltas: Record<string, number>;
}

export interface WorldArchiveManifest {
  archive_format_version: string;
  archive_type: "world_snapshot";
  replay_note: string;
  app_version: string;
  schema_version: number;
  source_world_id: string;
  world_name: string;
  seed: string;
  width: number;
  height: number;
  world_theme: string;
  current_tick: number;
  world_hash: string;
  simulation_hash: string;
  exported_at: string;
  db_sha256: string;
  db_size_bytes: number;
  table_counts: Record<string, number>;
}

export interface ImportArchiveResponse {
  world: WorldMetadata;
  manifest: WorldArchiveManifest;
  imported_as_new_id: boolean;
  pre_import_backup: string | null;
}

export interface EventSearchResponse {
  items: WorldEvent[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface DeathRecordItem {
  citizen_id: string;
  name: string;
  species_id: string;
  heritage_label?: string | null;
  family_id?: string | null;
  family_surname?: string | null;
  age_years: number;
  life_stage: LifeStageType;
  death_tick: number;
  death_year: number;
  cause_of_death: string;
  x: number;
  y: number;
  home_settlement_name?: string | null;
  class_designation: string;
  level: number;
  titles: string[];
  associated_events: string[];
}

export interface DeathRecordsResponse {
  items: DeathRecordItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
  causes_summary: Record<string, number>;
}

export interface CivilizationAnalyticsResponse {
  world_id: string;
  world_name: string;
  tick: number;
  year: number;
  width: number;
  height: number;
  population_history: PopulationHistoryPoint[];
  climate_history: ClimateHistoryPoint[];
  species_living: Record<string, number>;
  species_deceased: Record<string, number>;
  heritage_living?: Record<string, number>;
  partnerships_active?: number;
  total_births?: number;
  total_deaths?: number;
  ancestry_living?: Record<string, number>;
  deaths_by_cause: Record<string, number>;
  settlement_tiers: Record<string, number>;
  governance_counts: Record<string, number>;
  adventurer_ranks: Record<string, number>;
  top_bloodlines: Array<{
    family_id: string;
    surname: string;
    species_id: string;
    living: number;
    deceased: number;
    total_members: number;
    max_generation: number;
    treasury_copper: number;
  }>;
  economy_metrics: Record<string, number>;
  arcana_metrics: Record<string, number>;
  legends_metrics: Record<string, number>;
  otherworld_metrics: Record<string, number>;
  event_category_counts: Record<string, number>;
}

export interface SystemDiagnosticsResponse {
  app_name: string;
  version: string;
  milestone: string;
  python_version: string;
  platform_label: string;
  host_binding: string;
  offline_ready: boolean;
  static_frontend_served: boolean;
  db_path: string;
  db_size_bytes: number;
  db_integrity_ok: boolean;
  schema_version: number;
  saved_worlds_count: number;
  backups_count: number;
  checkpoints_count: number;
  process_memory_mb: number;
  active_world_id: string | null;
  active_world_size: string | null;
  active_tick: number;
  avg_tick_ms: number;
  recommended_max_speed: number;
  ollama_enabled: boolean;
  ollama_status: string;
}

// ---- v1.0.1 System Awakening Delta Transport ----

export interface MapFrameRevisions {
  civic: number;
  economy: number;
  history: number;
  events: number;
  threat: number;
}

export interface MapFrameDeltaResponse {
  world_id: string;
  tick: number;
  clock: ClockState;
  revisions: MapFrameRevisions;
  markers: CompactMarker[];
  wildlife_markers?: WildlifeMarker[];
  monster_markers?: MonsterMarker[];
  party_markers?: PartyMarker[];
  armies?: ArmyView[];
  rivalry?: RivalryState;
  goal?: GoalState;
  tower_shots?: TowerShot[];
  labyrinth_marker?: LabyrinthMarker | null;
  disasters?: WorldDisasterData[];
  sanctuary_wards?: SanctuaryWardData[];
  unclaimed_estate_markers?: UnclaimedEstateMarker[];
  caravans?: CaravanData[];
  civic: CivicSummary;
  economy?: EconomySummary;
  arcana?: ArcanaSummary;
  legends?: LegendsSummary;
  otherworld?: OtherworldSummary;
  summary: WorldSummary;
  climate: ClimateTelemetry;
  population: PopulationSummary;
  autosave: AutosaveStatus;
  performance: PerformanceTelemetry;
  chronicle: ChronicleStatus;
  simulation_hash: string;
  // Revision-gated optional heavyweight arrays (present only when revision changed)
  threat_grid?: number[] | null;
  settlements?: SettlementData[];
  buildings?: BuildingData[];
  farms?: FarmPlotData[];
  polities?: PolityData[];
  guilds?: GuildData[];
  territory_cells?: TerritoryCell[];
  trade_routes?: TradeRouteData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  climate_history?: ClimateHistoryPoint[];
  population_history?: PopulationHistoryPoint[];
  events?: WorldEvent[];
  notifications?: SystemNotification[];
}
