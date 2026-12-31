/**
 * Time of day over the 3D map. Pure maths, strictly visual: the hour follows the wall clock while the map is open
 * and never touches the simulation, whose days pass far too quickly to light a scene by.
 */

/** What the player chose: a day that passes, or one hour that stays. */
export type DayMode = "cycle" | "day" | "evening" | "night";

export const DAY_MS = 8.5 * 60_000;
export const NIGHT_MS = 3.5 * 60_000;
/** The map always opens on a bright morning. */
export const OPENING_HOUR = 9;

const HOURS: Record<Exclude<DayMode, "cycle">, number> = { day: 13, evening: 17.7, night: 23 };

/** 0–24. Daylight (6–18) passes slower than the night. */
export function hourAt(elapsedMs: number): number {
  const total = DAY_MS + NIGHT_MS;
  const start = ((OPENING_HOUR - 6) / 12) * DAY_MS;
  const t = (((elapsedMs + start) % total) + total) % total;
  return t < DAY_MS ? 6 + (t / DAY_MS) * 12 : (18 + ((t - DAY_MS) / NIGHT_MS) * 12) % 24;
}

/** The hour for a setting; a plain number is accepted too. Without motion a passing day stands still at noon. */
export function hourFor(mode: string, elapsedMs: number, moving: boolean): number {
  if (mode in HOURS) return HOURS[mode as Exclude<DayMode, "cycle">];
  const fixed = Number(mode);
  if (mode !== "" && Number.isFinite(fixed)) return ((fixed % 24) + 24) % 24;
  return moving ? hourAt(elapsedMs) : HOURS.day;
}

type Rgb = [number, number, number];
export interface Sky {
  /** Towards the sun, or the moon at night. Not normalised. */
  toward: Rgb;
  light: Rgb;
  lightPower: number;
  above: Rgb;
  below: Rgb;
  ambientPower: number;
  /** 0 by day, 1 when every window is lit. */
  night: number;
  /** Laid over the backdrop behind the map. */
  back: Rgb;
  backAlpha: number;
}

const rgb = (hex: string): Rgb => [0, 2, 4].map((i) => parseInt(hex.slice(1 + i, 3 + i), 16) / 255) as Rgb;
type Key = [hour: number, light: Rgb, power: number, above: Rgb, below: Rgb, ambient: number, night: number, back: Rgb, alpha: number];
const key = (hour: number, light: string, power: number, above: string, below: string, ambient: number, night: number, back: string, alpha: number): Key => [
  hour, rgb(light), power, rgb(above), rgb(below), ambient, night, rgb(back), alpha,
];
const DARK = ["#9DB4EA", 1.0, "#5E76B4", "#2B2C3C", 1.0, 1, "#0A1026", 0.62] as const;
const KEYS: Key[] = [
  key(0, ...DARK),
  key(4.4, ...DARK),
  key(5.2, "#9DB4EA", 0, "#6C7DB0", "#37343F", 0.95, 0.85, "#3A3454", 0.5),
  key(5.21, "#FF9E68", 0, "#6C7DB0", "#37343F", 0.95, 0.85, "#3A3454", 0.5),
  key(6.4, "#FFAE72", 2.9, "#C8C4E0", "#66544C", 1.3, 0.35, "#C98A72", 0.34),
  key(8, "#FFDDAE", 2.8, "#D8E4FC", "#6A5945", 1.45, 0, "#9FB6CC", 0.12),
  key(10.5, "#FFF1D6", 2.5, "#DCEBFF", "#6B5A45", 1.55, 0, "#9FB6CC", 0),
  key(15.5, "#FFF1D6", 2.5, "#DCEBFF", "#6B5A45", 1.55, 0, "#9FB6CC", 0),
  key(17, "#FFC27A", 3.5, "#E4D9E2", "#735A48", 1.4, 0.12, "#D99A63", 0.2),
  key(18.2, "#FF9048", 3.1, "#CDB0C8", "#6A5046", 1.22, 0.55, "#C2673F", 0.36),
  key(19.3, "#E8744C", 0, "#7C7BB2", "#40384A", 0.98, 0.9, "#4B3558", 0.5),
  key(19.31, "#9DB4EA", 0, "#7C7BB2", "#40384A", 0.98, 0.9, "#4B3558", 0.5),
  key(20.4, ...DARK),
  key(24, ...DARK),
];

const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const mix3 = (a: Rgb, b: Rgb, t: number): Rgb => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];

export function skyAt(hour: number): Sky {
  const h = ((hour % 24) + 24) % 24;
  const i = Math.max(1, KEYS.findIndex((k) => k[0] > h));
  const [a, b] = [KEYS[i - 1], KEYS[i]];
  const t = (h - a[0]) / (b[0] - a[0]);
  // The sun rises in the east (+x) and keeps to the south (+z); the moon follows it twelve hours later.
  const sun = h >= 5.205 && h < 19.305;
  const run = sun ? (h - 5.2) / 14.1 : ((h - 19.3 + 24) % 24) / 9.9;
  const angle = Math.PI * run;
  return {
    // Never quite at the horizon, where shadows would cross the whole world.
    toward: [Math.cos(angle), Math.max(0.3, Math.sin(angle) * (sun ? 1.1 : 0.95)), 0.42],
    light: mix3(a[1], b[1], t),
    lightPower: mix(a[2], b[2], t),
    above: mix3(a[3], b[3], t),
    below: mix3(a[4], b[4], t),
    ambientPower: mix(a[5], b[5], t),
    night: mix(a[6], b[6], t),
    back: mix3(a[7], b[7], t),
    backAlpha: mix(a[8], b[8], t),
  };
}
