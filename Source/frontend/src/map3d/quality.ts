/** How richly the 3D map is drawn, and when a computer that cannot keep up gets less. Strictly visual. */
export const MAP_QUALITIES = ["auto", "high", "medium", "light"] as const;
export type MapQuality = (typeof MAP_QUALITIES)[number];

export interface QualityLevel {
  /** Pixels drawn per screen pixel, at most. */
  sharpness: number;
  /** Side of the shadow map; 0 draws no shadows. */
  shadows: number;
  /** Modelled buildings, people and creatures, or their simple shapes. */
  detailed: boolean;
  grass: boolean;
}
/** From rich to light. */
export const LEVELS: QualityLevel[] = [
  { sharpness: 2, shadows: 2048, detailed: true, grass: true },
  { sharpness: 1, shadows: 1024, detailed: true, grass: false },
  { sharpness: 0.7, shadows: 0, detailed: false, grass: false },
];
export const LEVEL_OF: Record<Exclude<MapQuality, "auto">, number> = { high: 0, medium: 1, light: 2 };

/** The map aims for 30 pictures a second at rest and more while it moves; fewer than 20 is slow. */
const SLOW_MS = 50;
/** A verdict needs this many pictures and this much time. */
const SAMPLES = 10;
const WINDOW_MS = 2500;
/** Loading a world and changing level cost time that says nothing about the computer. */
const SETTLE_MS = 5000;
/** Longer gaps are hidden tabs and busy moments, not slow drawing. */
const GAP_MS = 700;

/** Watches the time between pictures and says when to draw less. It never goes back up by itself, so the look does not flicker. */
export class Pace {
  private gaps: number[] = [];
  private spent = 0;
  private since = 0;
  private last = 0;

  /** True when most of the last pictures came slowly. */
  tooSlow(now: number): boolean {
    const gap = now - this.last;
    this.last = now;
    if (this.since === 0) this.since = now;
    if (now - this.since < SETTLE_MS || gap > GAP_MS) return false;
    this.gaps.push(gap);
    this.spent += gap;
    if (this.gaps.length < SAMPLES || this.spent < WINDOW_MS) return false;
    const middle = this.gaps.sort((a, b) => a - b)[this.gaps.length >> 1];
    this.gaps = [];
    this.spent = 0;
    return middle > SLOW_MS;
  }

  restart(): void {
    this.gaps = [];
    this.spent = 0;
    this.since = this.last = 0;
  }
}
