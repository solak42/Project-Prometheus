import { describe, expect, it } from "vitest";
import { BUILDING_MODELS, COTTAGES, WALL_ARMS } from "./buildingModels";
import { DETAILED_MODELS } from "./detailedModels";

describe("detailed models", () => {
  it("has one for everything that can stand on the map, and no strays", () => {
    const expected = [
      ...Object.keys(BUILDING_MODELS),
      ...Object.keys(WALL_ARMS).map((t) => `arm_${t}`),
      ...COTTAGES.map((_, i) => `cottage_${i}`),
      ...["encampment", "hamlet", "village", "town", "city", "ruins"].map((t) => `centre_${t}`),
      "tent",
      "labyrinth",
    ];
    expect(Object.keys(DETAILED_MODELS).sort()).toEqual(expected.sort());
  });
});
