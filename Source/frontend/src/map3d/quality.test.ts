import { describe, expect, it } from "vitest";
import { LEVELS, LEVEL_OF, Pace } from "./quality";

/** Feeds pictures `gap` ms apart for `seconds` and tells after how many ms the map is found too slow, or null. */
function run(pace: Pace, gap: (i: number) => number, seconds: number): number | null {
  let now = 1000;
  for (let i = 0; now < 1000 + seconds * 1000; i += 1) {
    if (pace.tooSlow(now)) return now - 1000;
    now += gap(i);
  }
  return null;
}

describe("map quality", () => {
  it("gets lighter from level to level", () => {
    for (let i = 1; i < LEVELS.length; i += 1) {
      expect(LEVELS[i].sharpness).toBeLessThan(LEVELS[i - 1].sharpness);
      expect(LEVELS[i].shadows).toBeLessThan(LEVELS[i - 1].shadows);
    }
    expect(Object.values(LEVEL_OF)).toEqual([0, 1, 2]);
  });

  it("leaves a computer alone that keeps up, even with hiccups", () => {
    expect(run(new Pace(), () => 33, 60)).toBeNull();
    expect(run(new Pace(), (i) => (i % 5 ? 33 : 300), 60)).toBeNull();
    expect(run(new Pace(), (i) => (i % 2 ? 1000 : 16), 120)).toBeNull();
  });

  it("notices a slow one within seconds, but not while the world loads", () => {
    const at = run(new Pace(), () => 90, 60)!;
    expect(at).toBeGreaterThan(5000);
    expect(at).toBeLessThan(12000);
    expect(run(new Pace(), (i) => (i < 25 ? 180 : 20), 60)).toBeNull();
  });
});
