import { describe, expect, it } from "vitest";
import { BUILDS, FLOOR_GUARDIANS, creatureModel, newCreature, stepCreature } from "./creatures";

describe("creatures of the 3D map", () => {
  it("has a model for every part", () => {
    for (const b of Object.values(BUILDS)) for (const p of [...b.parts, ...(b.crest ? [b.crest] : [])]) expect(creatureModel(p), p).toBeTruthy();
  });

  it("knows a guardian for each of the five floors", () => {
    expect(new Set(FLOOR_GUARDIANS).size).toBe(5);
    for (const g of FLOOR_GUARDIANS) expect(BUILDS[g], g).toBeTruthy();
  });

  it("wanders, grazes and stays near its spot", () => {
    for (const kind of Object.keys(BUILDS)) {
      const c = newCreature({ id: `${kind}-1`, kind, tx: 5.5, ty: 7.5, size: 1, color: "#888888", crest: true, roam: 0.2 });
      let walked = 0;
      let most = 0;
      for (let i = 0; i < 6000; i += 1) {
        const [x, y] = [c.x, c.y];
        stepCreature(c, 0.03);
        walked += Math.hypot(c.x - x, c.y - y);
        most = Math.max(most, c.act);
        expect(Math.hypot(c.x - 5.5, c.y - 7.5)).toBeLessThan(0.21);
      }
      expect(walked).toBeGreaterThan(0.5);
      expect(most).toBeGreaterThan(0.9);
    }
  });
});
