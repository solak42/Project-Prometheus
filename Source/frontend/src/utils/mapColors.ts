import type {
  BiomeType,
  CitizenActionType,
  CropStateType,
  GovernanceType,
  ItemRarityType,
  LifeStageType,
  MapLayer,
  PolityType,
  ResourceType,
  SeasonalConditionType,
  SettlementTierType,
  SkillRankType,
  TileData,
  WaterKindType,
} from "../types/simulation";

export const BIOME_COLORS: Record<BiomeType, string> = {
  water: "#0E2D4C",
  plains: "#4A6B4E",
  forest: "#1E4A3B",
  desert: "#9A7D4D",
  mountain: "#5B6878",
};

export const BIOME_LABELS: Record<BiomeType, string> = {
  water: "Water",
  plains: "Plains",
  forest: "Forest",
  desert: "Desert",
  mountain: "Mountain",
};

export const WATER_KIND_LABELS: Record<WaterKindType, string> = {
  land: "Dry Land",
  saltwater: "Saltwater Ocean (Undrinkable)",
  lake: "Inland Freshwater Lake",
  spring: "Freshwater Spring / Stream",
  oasis: "Desert Freshwater Oasis",
};

export const ACTION_LABELS: Record<CitizenActionType, string> = {
  idle: "Idle",
  explore: "Exploring",
  move: "Traveling",
  gather_food: "Gathering Food",
  gather_timber: "Harvesting Timber",
  gather_stone: "Quarrying Stone",
  gather_clay: "Digging Clay",
  gather_ore: "Mining Ore",
  gather_minerals: "Gathering Minerals",
  eat: "Eating",
  use_salve: "Applying Salve",
  find_water: "Seeking Water",
  drink: "Drinking",
  rest: "Resting",
  seek_safer_terrain: "Seeking Shelter",
  socialize: "Socializing",
  care_for_child: "Caring for Child",
  teach: "Mentoring",
  learn: "Studying",
  build: "Constructing",
  maintain: "Repairing Structure",
  farm_work: "Farming Crops",
  deposit_reserves: "Stocking Reserves",
  migrate: "Migrating",
  guild_work: "Guild Activity",
  govern: "Civic Administration",
  craft: "Crafting",
  repair_item: "Repairing Gear",
  trade: "Trading at Market",
  trade_travel: "Leading Caravan",
  cast_spell: "Casting Spell",
  meditate_mana: "Meditating (Mana)",
  study_magic: "Studying Arcana",
  enchant_item: "Enchanting Gear",
  research_tech: "Researching Tech",
  hunt: "Hunting Game",
  combat: "In Combat",
  retreat: "Tactical Retreat",
  quest_travel: "Quest Expedition",
  dungeon_delve: "Delving Labyrinth",
  recover_injury: "Recovering Injury",
  soldier_guard: "Standing Guard",
  soldier_march: "Marching",
  soldier_fight: "In Battle",
  deceased: "Deceased",
};

export const DISCIPLINE_COLORS: Record<string, string> = {
  fire: "#F97316",
  water: "#38BDF8",
  earth: "#D97706",
  wind: "#67E8F9",
  lightning: "#FACC15",
  ice: "#93C5FD",
  nature: "#34D399",
  light: "#FDE047",
  shadow: "#818CF8",
  arcane: "#C084FC",
};

export const CULTURAL_SIGNIFICANCE_LABELS: Record<string, string> = {
  ordinary: "Ordinary",
  notable: "Notable Craft",
  cherished_heirloom: "Cherished Heirloom",
  historic_relic: "Historic Relic",
};

export const RARITY_COLORS: Record<ItemRarityType, string> = {
  common: "#94A3B8",
  uncommon: "#34D399",
  rare: "#22D3EE",
  epic: "#C084FC",
  legendary: "#FBBF24",
  mythic: "#F97316",
  divine: "#FDA4AF",
};

export const RARITY_LABELS: Record<ItemRarityType, string> = {
  common: "Common",
  uncommon: "Uncommon",
  rare: "Rare",
  epic: "Epic",
  legendary: "Legendary",
  mythic: "Mythic",
  divine: "Divine",
};

export const COMMODITY_LABELS: Record<string, string> = {
  food: "Raw Food",
  water: "Freshwater",
  timber: "Timber",
  stone: "Stone",
  clay: "Clay",
  ore: "Raw Ore",
  minerals: "Minerals",
  planks: "Planks",
  pottery: "Pottery",
  woven_cloth: "Woven Cloth",
  herbal_salve: "Herbal Salve",
  preserved_food: "Preserved Rations",
  metal_ingot: "Metal Ingot",
  raw_hide: "Raw Hide",
  leather: "Cured Leather",
  monster_hide: "Monster Hide",
  chitin_plate: "Chitin Plate",
  mana_core: "Mana Core",
  aether_shard: "Aether Shard",
};

export function formatCopper(copper: number): string {
  const val = Math.max(0, Math.floor(copper || 0));
  const gold = Math.floor(val / 10000);
  const rem = val % 10000;
  const silver = Math.floor(rem / 100);
  const cop = rem % 100;
  if (gold > 0) return `${gold}g ${silver}s ${cop}c`;
  if (silver > 0) return `${silver}s ${cop}c`;
  return `${cop}c`;
}

export const SETTLEMENT_TIER_LABELS: Record<SettlementTierType, string> = {
  encampment: "Encampment",
  hamlet: "Hamlet",
  village: "Village",
  town: "Town",
  city: "City",
};

export const SETTLEMENT_TIER_COLORS: Record<SettlementTierType, string> = {
  encampment: "#38BDF8",
  hamlet: "#34D399",
  village: "#22D3EE",
  town: "#A78BFA",
  city: "#FBBF24",
};

export const GOVERNANCE_LABELS: Record<GovernanceType, string> = {
  informal_leadership: "Informal Leadership",
  elders_council: "Elders' Council",
  clan_council: "Clan Council",
  elected_leadership: "Elected Leadership",
  hereditary_leadership: "Hereditary Leadership",
};

export const POLITY_TYPE_LABELS: Record<PolityType, string> = {
  independent_settlement: "Independent Settlement",
  clan_territory: "Clan Territory",
  confederation: "Confederation",
  city_state: "City-State",
  kingdom: "Kingdom",
};

export const CROP_STATE_LABELS: Record<CropStateType, string> = {
  fallow: "Fallow",
  planted: "Planted",
  growing: "Growing",
  ready: "Ready to Harvest",
  withered: "Withered",
};

export const CROP_STATE_COLORS: Record<CropStateType, string> = {
  fallow: "#64748B",
  planted: "#84CC16",
  growing: "#22C55E",
  ready: "#FBBF24",
  withered: "#EF4444",
};

export const LIFE_STAGE_LABELS: Record<LifeStageType, string> = {
  infancy: "Infant",
  childhood: "Child",
  adolescence: "Adolescent",
  adulthood: "Adult",
  elderhood: "Elder",
};

export const SKILL_RANK_COLORS: Record<SkillRankType, string> = {
  F: "#94A3B8",
  E: "#38BDF8",
  D: "#34D399",
  C: "#22D3EE",
  B: "#A78BFA",
  A: "#C084FC",
  S: "#FBBF24",
  SS: "#F59E0B",
  SSS: "#FDE047",
};

export const SEASONAL_CONDITION_LABELS: Record<SeasonalConditionType, string> = {
  marine: "Open Marine",
  marine_ice: "Sea Ice",
  freezing: "Freezing",
  frost: "Frost",
  arid: "Arid",
  arid_heat: "Extreme Heat",
  lush: "Lush",
  temperate: "Temperate",
};

export const SEASONAL_CONDITION_COLORS: Record<SeasonalConditionType, string> = {
  marine: "#38BDF8",
  marine_ice: "#BAE6FD",
  freezing: "#60A5FA",
  frost: "#93C5FD",
  arid: "#F59E0B",
  arid_heat: "#EF4444",
  lush: "#34D399",
  temperate: "#94A3B8",
};

export const RESOURCE_COLORS: Record<ResourceType, string> = {
  none: "#141D2B",
  fish: "#38BDF8",
  grain: "#EAB308",
  clay: "#D97706",
  timber: "#22C55E",
  forage: "#84CC16",
  stone: "#94A3B8",
  minerals: "#C084FC",
  ore: "#F97316",
};

export const RESOURCE_LABELS: Record<ResourceType, string> = {
  none: "None",
  fish: "Fish",
  grain: "Grain",
  clay: "Clay",
  timber: "Timber",
  forage: "Forage",
  stone: "Stone",
  minerals: "Minerals",
  ore: "Ore",
};

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  const num = parseInt(clean, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function rgbString(r: number, g: number, b: number): string {
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)));
  return `rgb(${clamp(r)}, ${clamp(g)}, ${clamp(b)})`;
}

function lerpColor(a: [number, number, number], b: [number, number, number], t: number): string {
  const clamped = Math.max(0, Math.min(1, t));
  return rgbString(
    a[0] + (b[0] - a[0]) * clamped,
    a[1] + (b[1] - a[1]) * clamped,
    a[2] + (b[2] - a[2]) * clamped
  );
}

export function getTileColor(
  tile: TileData,
  layer: MapLayer,
  densityCount = 0,
  threatLevel = 0
): string {
  if (layer === "biome" || layer === "settlements" || layer === "territory" || layer === "trade") {
    const [r, g, b] = hexToRgb(BIOME_COLORS[tile.biome]);
    const dim = layer === "territory" || layer === "trade" ? 0.60 : layer === "settlements" ? 0.78 : 1.0;
    if (tile.biome === "water") {
      if (tile.water_kind === "lake") {
        return rgbString(24 * dim, 92 * dim, 134 * dim);
      }
      const depth = tile.elevation / 0.34;
      return rgbString((r + depth * 18) * dim, (g + depth * 32) * dim, (b + depth * 42) * dim);
    }
    if (tile.biome === "mountain") {
      const peak = Math.max(0, (tile.elevation - 0.76) / 0.24);
      return rgbString((r + peak * 95) * dim, (g + peak * 98) * dim, (b + peak * 105) * dim);
    }
    const relief = (tile.elevation - 0.5) * 30;
    return rgbString((r + relief) * dim, (g + relief) * dim, (b + relief) * dim);
  }

  if (layer === "mana") {
    const cap = tile.max_mana_reserve && tile.max_mana_reserve > 0 ? tile.max_mana_reserve : 100;
    const reserveRatio =
      tile.mana_reserve !== undefined && tile.mana_reserve !== null
        ? Math.max(0, Math.min(1, tile.mana_reserve / cap))
        : 1.0;
    const m = tile.mana_concentration * (0.28 + 0.72 * reserveRatio);
    if (m < 0.38) {
      return lerpColor([10, 14, 28], [67, 56, 202], m / 0.38);
    }
    if (m < 0.74) {
      return lerpColor([67, 56, 202], [167, 139, 250], (m - 0.38) / 0.36);
    }
    return lerpColor([167, 139, 250], [233, 213, 255], (m - 0.74) / 0.26);
  }

  if (layer === "density") {
    if (tile.biome === "water") {
      return "rgb(8, 22, 38)";
    }
    if (densityCount <= 0) {
      return "rgb(15, 24, 38)";
    }
    const norm = Math.min(1, densityCount / 4);
    if (norm < 0.5) {
      return lerpColor([14, 116, 144], [34, 211, 238], norm * 2);
    }
    return lerpColor([34, 211, 238], [192, 132, 252], (norm - 0.5) * 2);
  }

  if (layer === "threat") {
    if (tile.biome === "water") {
      return "rgb(9, 25, 44)";
    }
    if (threatLevel <= 0) {
      return "rgb(14, 30, 38)";
    }
    const norm = Math.min(1, threatLevel / 100);
    if (norm < 0.45) {
      return lerpColor([22, 101, 52], [245, 158, 11], norm / 0.45);
    }
    return lerpColor([245, 158, 11], [225, 29, 72], (norm - 0.45) / 0.55);
  }

  if (layer === "resources") {
    if (tile.resource_type === "none") {
      return tile.biome === "water" ? "#0A1726" : "#141E2C";
    }
    const base = hexToRgb(RESOURCE_COLORS[tile.resource_type]);
    const cap = Math.max(1, tile.max_resource_amount || 100);
    const fillRatio = tile.resource_amount / cap;
    const intensity = 0.32 + fillRatio * 0.68;
    return rgbString(base[0] * intensity, base[1] * intensity, base[2] * intensity);
  }

  if (layer === "temperature") {
    const t = tile.temperature;
    if (t < 0.25) {
      return lerpColor([23, 37, 84], [56, 189, 248], t / 0.25);
    }
    if (t < 0.55) {
      return lerpColor([56, 189, 248], [16, 185, 129], (t - 0.25) / 0.3);
    }
    if (t < 0.78) {
      return lerpColor([16, 185, 129], [245, 158, 11], (t - 0.55) / 0.23);
    }
    return lerpColor([245, 158, 11], [220, 38, 38], (t - 0.78) / 0.22);
  }

  if (layer === "aridity") {
    if (tile.biome === "water") {
      return "rgb(11, 37, 64)";
    }
    const a = tile.aridity;
    if (a < 0.35) {
      return lerpColor([13, 148, 136], [74, 222, 128], a / 0.35);
    }
    if (a < 0.65) {
      return lerpColor([74, 222, 128], [245, 158, 11], (a - 0.35) / 0.3);
    }
    return lerpColor([245, 158, 11], [194, 65, 12], (a - 0.65) / 0.35);
  }

  if (layer === "elevation") {
    if (tile.elevation < 0.34) {
      return lerpColor([6, 22, 46], [24, 92, 138], tile.elevation / 0.34);
    }
    if (tile.elevation < 0.76) {
      return lerpColor([28, 86, 76], [148, 163, 130], (tile.elevation - 0.34) / 0.42);
    }
    return lerpColor([118, 130, 146], [236, 244, 252], (tile.elevation - 0.76) / 0.24);
  }

  return lerpColor([64, 46, 26], [34, 211, 238], tile.moisture);
}

export function getHemisphereLabel(y: number, height: number): "NORTH" | "EQUATOR" | "SOUTH" {
  const lat = 1 - (2 * y) / Math.max(1, height - 1);
  if (lat > 0.22) return "NORTH";
  if (lat < -0.22) return "SOUTH";
  return "EQUATOR";
}

export function formatAgeYears(ageDays: number): string {
  const years = Math.floor(ageDays / 360);
  const days = ageDays % 360;
  return `${years}y ${days}d`;
}

export function generateClientSeed(): string {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let suffix = "";
  for (let i = 0; i < 6; i += 1) {
    suffix += chars[Math.floor(Math.random() * chars.length)];
  }
  return `PRM-${suffix}`;
}
