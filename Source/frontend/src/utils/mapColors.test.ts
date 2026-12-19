import { describe, expect, it } from "vitest";
import type { TileData } from "../types/simulation";
import {
  ACTION_LABELS,
  BIOME_COLORS,
  CROP_STATE_LABELS,
  CULTURAL_SIGNIFICANCE_LABELS,
  DISCIPLINE_COLORS,
  GOVERNANCE_LABELS,
  LIFE_STAGE_LABELS,
  POLITY_TYPE_LABELS,
  RARITY_COLORS,
  SEASONAL_CONDITION_LABELS,
  SETTLEMENT_TIER_LABELS,
  SKILL_RANK_COLORS,
  WATER_KIND_LABELS,
  formatAgeYears,
  formatCopper,
  generateClientSeed,
  getHemisphereLabel,
  getTileColor,
} from "./mapColors";

const sampleTile: TileData = {
  x: 10,
  y: 20,
  biome: "forest",
  elevation: 0.52,
  moisture: 0.74,
  temperature: 0.61,
  base_moisture: 0.7,
  base_temperature: 0.55,
  aridity: 0.36,
  fertility: 0.78,
  seasonal_condition: "lush",
  mana_concentration: 0.68,
  water_kind: "spring",
  freshwater_amount: 64,
  max_freshwater_amount: 70,
  resource_type: "timber",
  resource_amount: 80,
  max_resource_amount: 90,
  resource_renewable: true,
};

describe("mapColors utilities", () => {
  it("defines distinct colors for all five permanent biomes", () => {
    const values = Object.values(BIOME_COLORS);
    expect(values).toHaveLength(5);
    expect(new Set(values).size).toBe(5);
  });

  it("returns valid rgb strings across all eight v0.3 map layers", () => {
    for (const layer of [
      "biome",
      "mana",
      "density",
      "temperature",
      "aridity",
      "resources",
      "elevation",
      "moisture",
    ] as const) {
      const color = getTileColor(sampleTile, layer, 2);
      expect(color).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    }
  });

  it("classifies northern, equatorial, and southern latitudes cleanly", () => {
    expect(getHemisphereLabel(4, 64)).toBe("NORTH");
    expect(getHemisphereLabel(32, 64)).toBe("EQUATOR");
    expect(getHemisphereLabel(59, 64)).toBe("SOUTH");
  });

  it("maps seasonal conditions, freshwater kinds, and citizen ages", () => {
    expect(SEASONAL_CONDITION_LABELS.freezing).toBe("Freezing");
    expect(WATER_KIND_LABELS.saltwater).toContain("Undrinkable");
    expect(formatAgeYears(725)).toBe("2y 5d");
  });

  it("generates formatted PRM-XXXXXX client seeds", () => {
    const seed = generateClientSeed();
    expect(seed).toMatch(/^PRM-[A-Z2-9]{6}$/);
  });

  it("maps v0.4 life stages, social/mentorship actions, and F-SSS skill ranks", () => {
    expect(Object.keys(LIFE_STAGE_LABELS)).toHaveLength(5);
    expect(ACTION_LABELS.socialize).toBe("Socializing");
    expect(ACTION_LABELS.care_for_child).toBe("Caring for Child");
    expect(ACTION_LABELS.teach).toBe("Mentoring");
    expect(ACTION_LABELS.learn).toBe("Studying");
    expect(Object.keys(SKILL_RANK_COLORS)).toEqual([
      "F",
      "E",
      "D",
      "C",
      "B",
      "A",
      "S",
      "SS",
      "SSS",
    ]);
  });

  it("maps v0.5 settlements, territories, governance, polities, crops, and civic actions", () => {
    for (const layer of ["settlements", "territory"] as const) {
      expect(getTileColor(sampleTile, layer)).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    }
    expect(Object.keys(SETTLEMENT_TIER_LABELS)).toEqual([
      "encampment",
      "hamlet",
      "village",
      "town",
      "city",
    ]);
    expect(Object.keys(GOVERNANCE_LABELS)).toHaveLength(5);
    expect(Object.keys(POLITY_TYPE_LABELS)).toHaveLength(5);
    expect(Object.keys(CROP_STATE_LABELS)).toHaveLength(5);
    expect(ACTION_LABELS.build).toBe("Constructing");
    expect(ACTION_LABELS.farm_work).toBe("Farming Crops");
    expect(ACTION_LABELS.migrate).toBe("Migrating");
    expect(ACTION_LABELS.govern).toBe("Civic Administration");
  });

  it("formats Copper/Silver/Gold denominations and supports v0.6 trade layer & rarities", () => {
    expect(formatCopper(0)).toBe("0c");
    expect(formatCopper(125)).toBe("1s 25c");
    expect(formatCopper(10250)).toBe("1g 2s 50c");
    expect(getTileColor(sampleTile, "trade", 0)).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    expect(Object.keys(RARITY_COLORS)).toEqual([
      "common",
      "uncommon",
      "rare",
      "epic",
      "legendary",
      "mythic",
      "divine",
    ]);
    expect(ACTION_LABELS.craft).toBe("Crafting");
    expect(ACTION_LABELS.trade_travel).toBe("Leading Caravan");
  });

  it("supports v0.7 Arcana actions, 10 elemental disciplines, cultural significance, and live mana reserve shading", () => {
    expect(Object.keys(DISCIPLINE_COLORS)).toHaveLength(10);
    expect(CULTURAL_SIGNIFICANCE_LABELS.historic_relic).toBe("Historic Relic");
    expect(ACTION_LABELS.cast_spell).toBe("Casting Spell");
    expect(ACTION_LABELS.meditate_mana).toBe("Meditating (Mana)");
    expect(ACTION_LABELS.enchant_item).toBe("Enchanting Gear");
    expect(ACTION_LABELS.research_tech).toBe("Researching Tech");

    const fullMana = getTileColor({ ...sampleTile, mana_reserve: 74, max_mana_reserve: 74 }, "mana");
    const depletedMana = getTileColor({ ...sampleTile, mana_reserve: 0, max_mana_reserve: 74 }, "mana");
    expect(fullMana).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    expect(depletedMana).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    expect(fullMana).not.toBe(depletedMana);
  });

  it("supports v0.8 Legends threat layer, combat/expedition actions, and wildlife/monster commodities", () => {
    const safeCol = getTileColor(sampleTile, "threat", 0, 0);
    const highThreat = getTileColor(sampleTile, "threat", 0, 88);
    expect(safeCol).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    expect(highThreat).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
    expect(safeCol).not.toBe(highThreat);
    expect(ACTION_LABELS.hunt).toBe("Hunting Game");
    expect(ACTION_LABELS.combat).toBe("In Combat");
    expect(ACTION_LABELS.retreat).toBe("Tactical Retreat");
    expect(ACTION_LABELS.dungeon_delve).toBe("Delving Labyrinth");
    expect(ACTION_LABELS.recover_injury).toBe("Recovering Injury");
  });
});
