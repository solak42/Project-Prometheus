import { describe, expect, it } from "vitest";
import { mixFor, parseVolumes, type Surroundings } from "./ambience";

const quiet: Surroundings = {
  near: 1, night: 0, forest: 0, water: 0, cold: 0, town: 0, work: 0, battle: 0, rain: 0, snow: 0, wind: 0.15, flashes: 0, dawnOrDusk: false,
};

describe("world sounds", () => {
  it("follows what the map is showing", () => {
    const meadow = mixFor(quiet);
    expect(meadow.often.bird).toBeGreaterThan(0);
    expect(meadow.steady.voices + meadow.steady.rain + meadow.steady.waves + meadow.often.clash + meadow.often.hammer).toBe(0);
    expect(mixFor({ ...quiet, forest: 1 }).often.bird).toBeGreaterThan(meadow.often.bird * 3);
    expect(mixFor({ ...quiet, night: 1 }).often.bird).toBe(0);
    expect(mixFor({ ...quiet, night: 1 }).steady.crickets).toBeGreaterThan(0.5);
    expect(mixFor({ ...quiet, battle: 1 }).often.clash).toBeGreaterThan(1);
  });
  it("fades with distance and never leaves its range", () => {
    const busy = { ...quiet, town: 1, work: 1, battle: 1, water: 1, forest: 1, rain: 1, wind: 1, cold: 1, night: 0.5 };
    const far = mixFor({ ...busy, near: 0 });
    expect(far.steady.voices + far.often.hammer + far.often.clash).toBe(0);
    for (const near of [0, 0.5, 1]) for (const v of Object.values(mixFor({ ...busy, near }).steady)) {
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1.2);
    }
  });
  it("reads volumes and treats anything odd as silence", () => {
    expect(parseVolumes("0.5,0,1,2")).toEqual({ nature: 0.5, weather: 0, town: 1, battle: 1 });
    for (const bad of [null, "", "off", "1,2", "a,b,c,d"]) expect(parseVolumes(bad)).toBeNull();
  });
});
