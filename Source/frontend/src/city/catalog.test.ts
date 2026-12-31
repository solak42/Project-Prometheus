import { describe, expect, it } from "vitest";
import registry from "../../../backend/app/simulation/data/buildings_registry.json";
import { BUILDING_MODELS, buildingGeometry, siteGeometry } from "../map3d/buildingModels";
import { BUILD_KEYS, BUILD_SLOTS, DEFENCE_SLOTS, buildSlotForKey, formatGoods, wallLine, whyNot } from "./catalog";

const option = { building_type: "smithy", name: "", description: "", cost: {}, missing: {}, blocked_reason: null, tiles: [], is_wall: false };

describe("city building catalog", () => {
  it("offers a slot, a hotkey and a 3D model for every building the simulation knows", () => {
    const ids = registry.buildings.map((b) => b.id).sort();
    expect([...BUILD_SLOTS, ...DEFENCE_SLOTS].map((s) => s.type).sort()).toEqual(ids);
    expect(Object.keys(BUILDING_MODELS).sort()).toEqual(ids);
    expect(BUILD_KEYS).toHaveLength(BUILD_SLOTS.length);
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
    expect(buildSlotForKey("town", "q")?.type).toBe("family_home");
    expect(buildSlotForKey("town", "S")?.type).toBe("smithy");
    expect(buildSlotForKey("town", "p")).toBeNull();
    expect(buildSlotForKey("town", "Escape")).toBeNull();
    expect(buildSlotForKey("town", "")).toBeNull();
    expect(buildSlotForKey("defence", "e")?.type).toBe("gate");
    expect(buildSlotForKey("defence", "a")?.type).toBe("stable");
    expect(buildSlotForKey("defence", "s")?.type).toBe("harbour");
    expect(buildSlotForKey("defence", "d")).toBeNull();
    expect(buildSlotForKey("army", "q")).toBeNull();
  });

  it("draws walls without diagonal gaps", () => {
    expect(wallLine(3, 3, 3, 3)).toEqual([[3, 3]]);
    expect(wallLine(0, 0, 3, 0)).toEqual([[0, 0], [1, 0], [2, 0], [3, 0]]);
    for (const [bx, by] of [[5, 2], [-4, 7], [-3, -3], [0, -6]]) {
      const line = wallLine(0, 0, bx, by);
      expect(line).toHaveLength(Math.abs(bx) + Math.abs(by) + 1);
      expect(line[line.length - 1]).toEqual([bx, by]);
      for (let i = 1; i < line.length; i += 1) {
        expect(Math.abs(line[i][0] - line[i - 1][0]) + Math.abs(line[i][1] - line[i - 1][1])).toBe(1);
      }
    }
  });

  it("explains what is missing", () => {
    expect(formatGoods({ timber: 10, clay: 4 })).toBe("10 wood, 4 clay");
    expect(whyNot(option)).toBeNull();
    expect(whyNot({ ...option, missing: { stone: 3 } })).toBe("Needs 3 stone more.");
    expect(whyNot({ ...option, missing: { stone: 3 }, blocked_reason: "Limit reached." })).toBe("Limit reached.");
    expect(whyNot(undefined)).not.toBeNull();
  });
});
