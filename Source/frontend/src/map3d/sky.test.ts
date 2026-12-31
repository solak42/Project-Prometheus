import { describe, expect, it } from "vitest";
import { DAY_MS, hourAt, hourFor, NIGHT_MS, OPENING_HOUR, skyAt } from "./sky";
import { SPELL_MS, WEATHER, weatherFor, type WeatherKind } from "./weather";

describe("time of day", () => {
  it("opens in the morning and comes round again", () => {
    expect(hourAt(0)).toBeCloseTo(OPENING_HOUR);
    expect(hourAt(DAY_MS + NIGHT_MS)).toBeCloseTo(OPENING_HOUR);
    for (let t = 0; t < 3e6; t += 7000) {
      const h = hourAt(t);
      expect(h).toBeGreaterThanOrEqual(0);
      expect(h).toBeLessThan(24);
    }
  });
  it("stands still at midday when motion is off, unless an hour was chosen", () => {
    expect(hourFor("cycle", 5e5, false)).toBe(13);
    expect(hourFor("night", 0, false)).toBe(23);
    expect(hourFor("18.5", 0, true)).toBe(18.5);
    expect(hourFor("", 0, false)).toBe(13);
  });
  it("changes smoothly, with the sun and moon trading places only while both are dark", () => {
    let last = skyAt(0);
    for (let h = 0.02; h <= 24.02; h += 0.02) {
      const s = skyAt(h);
      expect(Math.abs(s.lightPower - last.lightPower)).toBeLessThan(0.08);
      expect(Math.abs(s.night - last.night)).toBeLessThan(0.03);
      const jump = Math.hypot(...s.toward.map((v, i) => v - last.toward[i]));
      if (jump > 0.1) expect(s.lightPower + last.lightPower).toBeLessThan(0.12);
      expect(s.toward[1]).toBeGreaterThan(0.25);
      last = s;
    }
  });
  it("is dark at night and bright by day", () => {
    expect(skyAt(23).night).toBe(1);
    expect(skyAt(13).night).toBe(0);
    expect(skyAt(23).lightPower).toBeLessThan(skyAt(13).lightPower / 2);
  });
});

describe("weather", () => {
  const share = (tile: Parameters<typeof weatherFor>[0]) => {
    const n: Partial<Record<WeatherKind, number>> = {};
    for (let i = 0; i < 4000; i += 1) {
      const k = weatherFor({ ...tile, x: (i * 37) % 256, y: (i * 91) % 256 }, 1234, i);
      n[k] = (n[k] ?? 0) + 1 / 4000;
    }
    return n;
  };
  it("suits the climate", () => {
    const at = { x: 0, y: 0, moisture: 0.7, temperature: 0.6 };
    const lush = share({ ...at, seasonal_condition: "lush" });
    const cold = share({ ...at, temperature: 0.1, seasonal_condition: "freezing" });
    const desert = share({ ...at, moisture: 0.05, seasonal_condition: "arid_heat" });
    expect(lush.snow).toBeUndefined();
    expect(cold.rain).toBeUndefined();
    expect(cold.snow).toBeGreaterThan(0.2);
    expect((lush.rain ?? 0) + (lush.storm ?? 0)).toBeGreaterThan(5 * ((desert.rain ?? 0) + (desert.storm ?? 0)));
    expect(desert.dust).toBeGreaterThan(0.03);
    for (const kinds of [lush, cold, desert]) expect(kinds.clear).toBeGreaterThan(0.25);
  });
  it("is the same for a whole region and lasts a while", () => {
    const tile = { x: 23, y: 23, moisture: 0.6, temperature: 0.5, seasonal_condition: "temperate" as const };
    expect(weatherFor(tile, 5, 9)).toBe(weatherFor({ ...tile, x: 40, y: 40 }, 5, 9));
    expect(SPELL_MS).toBeGreaterThan(30_000);
    for (const w of Object.values(WEATHER)) for (const v of Object.values(w)) expect(v).toBeLessThanOrEqual(1);
  });
});
