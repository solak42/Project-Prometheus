import { describe, expect, it } from "vitest";
import registry from "../../../backend/app/simulation/data/buildings_registry.json";
import { BUILDING_MODELS, buildingGeometry, siteGeometry } from "../map3d/buildingModels";
import { BUILD_KEYS, BUILD_SLOTS, buildSlotForKey, formatGoods, whyNot } from "./catalog";

const option = { building_type: "smithy", name: "", description: "", cost: {}, missing: {}, blocked_reason: null, tiles: [] };

describe("city building catalog", () => {
  it("offers a slot, a hotkey and a 3D model for every building the simulation knows", () => {
    const ids = registry.buildings.map((b) => b.id).sort();
    expect(BUILD_SLOTS.map((s) => s.type).sort()).toEqual(ids);
    expect(Object.keys(BUILDING_MODELS).sort()).toEqual(ids);
    expect(BUILD_KEYS).toHaveLength(ids.length);
  });

  it("keeps every model on its own tile", () => {
    for (const geo of [...Object.keys(BUILDING_MODELS).map(buildingGeometry), siteGeometry()]) {
      geo.computeBoundingBox();
      const { min, max } = geo.boundingBox!;
      expect(Math.max(-min.x, max.x, -min.z, max.z)).toBeLessThanOrEqual(0.52);
      expect(min.y).toBeLessThanOrEqual(0);
      expect(max.y).toBeLessThan(1.6);
    }
  });

  it("maps keys to slots and ignores the rest", () => {
    expect(buildSlotForKey("q")?.type).toBe("family_home");
    expect(buildSlotForKey("S")?.type).toBe("smithy");
    expect(buildSlotForKey("p")).toBeNull();
    expect(buildSlotForKey("Escape")).toBeNull();
    expect(buildSlotForKey("")).toBeNull();
  });

  it("explains what is missing", () => {
    expect(formatGoods({ timber: 10, clay: 4 })).toBe("10 wood, 4 clay");
    expect(whyNot(option)).toBeNull();
    expect(whyNot({ ...option, missing: { stone: 3 } })).toBe("Needs 3 stone more.");
    expect(whyNot({ ...option, missing: { stone: 3 }, blocked_reason: "Limit reached." })).toBe("Limit reached.");
    expect(whyNot(undefined)).not.toBeNull();
  });
});
