/**
 * Pure terrain math for the 3D world map (no three.js / DOM dependency, so it is unit-testable).
 * Strictly visual: reads tile data, never mutates simulation state.
 *
 * World space: 1 unit = 1 tile, map centred on the origin, tile (x, y) → (x + 0.5 - W/2, z = y + 0.5 - H/2),
 * north (y = 0) is -Z and sea level is height 0.
 */
import type { TileData } from "../types/simulation";

/** Backend world-gen rule: every tile below this elevation is water, everything else is land. */
export const SEA_LEVEL = 0.34;

/** Deterministic 0..1 hash (visual placement only; no Math.random so scenery never jumps between frames). */
export function hash01(x: number, y: number, salt = 0): number {
  let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(salt | 0, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

export function hashString(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i += 1) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return h | 0;
}

/** Tallest possible peak, in tiles. Grows slower than the map so large worlds do not become spikes. */
export function peakHeight(worldSize: number): number {
  return 6.5 * Math.sqrt(Math.max(16, worldSize) / 64);
}

/** Elevation (0..1) → height above sea level. Lowlands stay gentle; mountains rise steeply. */
export function elevationToHeight(elevation: number, peak: number): number {
  if (elevation < SEA_LEVEL) {
    return -0.12 - ((SEA_LEVEL - elevation) / SEA_LEVEL) * peak * 0.22;
  }
  const t = Math.min(1, (elevation - SEA_LEVEL) / (1 - SEA_LEVEL));
  return 0.06 + peak * (0.2 * t + 0.8 * t * t * t);
}

export interface HeightField {
  width: number;
  height: number;
  /** Vertices per tile edge. */
  sub: number;
  cols: number;
  rows: number;
  peak: number;
  data: Float32Array;
}

export function meshSubdivision(width: number, height: number): number {
  const size = Math.max(width, height);
  return size <= 64 ? 4 : size <= 128 ? 3 : 2;
}

export function buildHeightField(tiles: TileData[], width: number, height: number): HeightField {
  const peak = peakHeight(Math.max(width, height));
  const elev = new Float32Array(width * height).fill(SEA_LEVEL);
  for (const t of tiles) {
    if (t.x >= 0 && t.y >= 0 && t.x < width && t.y < height) elev[t.y * width + t.x] = t.elevation;
  }
  const at = (x: number, y: number) =>
    elev[Math.max(0, Math.min(height - 1, y)) * width + Math.max(0, Math.min(width - 1, x))];

  const sub = meshSubdivision(width, height);
  const cols = width * sub + 1;
  const rows = height * sub + 1;
  const data = new Float32Array(cols * rows);
  for (let r = 0; r < rows; r += 1) {
    const fy = r / sub - 0.5;
    const y0 = Math.floor(fy);
    const ty = fy - y0;
    for (let c = 0; c < cols; c += 1) {
      const fx = c / sub - 0.5;
      const x0 = Math.floor(fx);
      const tx = fx - x0;
      const e =
        (at(x0, y0) * (1 - tx) + at(x0 + 1, y0) * tx) * (1 - ty) +
        (at(x0, y0 + 1) * (1 - tx) + at(x0 + 1, y0 + 1) * tx) * ty;
      let h = elevationToHeight(e, peak);
      if (e > 0.7) {
        // Craggy detail on high ground only, so settled lowlands stay level.
        h += (hash01(c, r, 7) - 0.5) * peak * 0.09 * Math.min(1, (e - 0.7) / 0.15);
      }
      data[r * cols + c] = h;
    }
  }
  return { width, height, sub, cols, rows, peak, data };
}

/** Terrain height at fractional tile coordinates (tile (x, y) spans x..x+1, y..y+1). */
export function sampleHeight(hf: HeightField, tx: number, ty: number): number {
  const fx = Math.max(0, Math.min(hf.cols - 1.001, tx * hf.sub));
  const fy = Math.max(0, Math.min(hf.rows - 1.001, ty * hf.sub));
  const c = Math.floor(fx);
  const r = Math.floor(fy);
  const u = fx - c;
  const v = fy - r;
  const i = r * hf.cols + c;
  return (
    (hf.data[i] * (1 - u) + hf.data[i + 1] * u) * (1 - v) +
    (hf.data[i + hf.cols] * (1 - u) + hf.data[i + hf.cols + 1] * u) * v
  );
}

/** Height that things stand on: the ground, or the water surface over seas and lakes. */
export function surfaceHeight(hf: HeightField, tx: number, ty: number): number {
  return Math.max(0, sampleHeight(hf, tx, ty));
}

type Vec3 = { x: number; y: number; z: number };

/**
 * Finds the tile under a camera ray by marching the height field.
 * Far cheaper than triangle raycasting on 500k+ triangles, so it can run on every pointer move.
 */
export function pickTile(hf: HeightField, origin: Vec3, dir: Vec3): { x: number; y: number } | null {
  const halfW = hf.width / 2;
  const halfH = hf.height / 2;
  // Clip the ray to the box that contains the terrain.
  let tMin = 0;
  let tMax = Infinity;
  const slabs: Array<[number, number, number, number]> = [
    [origin.x, dir.x, -halfW, halfW],
    [origin.y, dir.y, -0.01, hf.peak * 1.2],
    [origin.z, dir.z, -halfH, halfH],
  ];
  for (const [o, d, lo, hi] of slabs) {
    if (Math.abs(d) < 1e-9) {
      if (o < lo || o > hi) return null;
      continue;
    }
    const a = (lo - o) / d;
    const b = (hi - o) / d;
    tMin = Math.max(tMin, Math.min(a, b));
    tMax = Math.min(tMax, Math.max(a, b));
  }
  if (tMin > tMax || !Number.isFinite(tMax)) return null;

  const gap = (t: number) =>
    origin.y + dir.y * t - surfaceHeight(hf, origin.x + dir.x * t + halfW, origin.z + dir.z * t + halfH);
  const toTile = (t: number) => ({
    x: Math.max(0, Math.min(hf.width - 1, Math.floor(origin.x + dir.x * t + halfW))),
    y: Math.max(0, Math.min(hf.height - 1, Math.floor(origin.z + dir.z * t + halfH))),
  });
  if (gap(tMin) <= 0) return toTile(tMin);
  const step = 0.25;
  for (let prev = tMin, t = tMin + step; prev < tMax; prev = t, t += step) {
    const end = Math.min(t, tMax);
    if (gap(end) <= 0) {
      let lo = prev;
      let hi = end;
      for (let i = 0; i < 12; i += 1) {
        const mid = (lo + hi) / 2;
        if (gap(mid) <= 0) hi = mid;
        else lo = mid;
      }
      return toTile(hi);
    }
  }
  return null;
}

export interface ScatterItem {
  /** Fractional tile coordinates. */
  tx: number;
  ty: number;
  scale: number;
  rot: number;
  shade: number;
}

/** Deterministic tree placement on forest tiles, thinned evenly to stay within `limit` instances. */
export function scatterTrees(
  tiles: TileData[],
  width: number,
  blocked: ReadonlySet<number>,
  limit: number
): ScatterItem[] {
  let forest = 0;
  for (const t of tiles) if (t.biome === "forest") forest += 1;
  if (forest === 0) return [];
  const perTile = Math.min(5, limit / forest);
  const out: ScatterItem[] = [];
  for (const t of tiles) {
    // A few lone trees keep the plains from looking bare.
    const want = t.biome === "forest" ? perTile : t.biome === "plains" ? Math.min(0.08, perTile * 0.03) : 0;
    if (want === 0 || blocked.has(t.y * width + t.x)) continue;
    const count = Math.floor(want) + (hash01(t.x, t.y, 11) < want % 1 ? 1 : 0);
    for (let i = 0; i < count && out.length < limit; i += 1) {
      out.push({
        tx: t.x + 0.08 + hash01(t.x, t.y, 20 + i) * 0.84,
        ty: t.y + 0.08 + hash01(t.x, t.y, 40 + i) * 0.84,
        scale: 0.75 + hash01(t.x, t.y, 60 + i) * 0.6,
        rot: hash01(t.x, t.y, 80 + i) * Math.PI * 2,
        shade: 0.78 + hash01(t.x, t.y, 100 + i) * 0.4,
      });
    }
  }
  return out;
}

const TIER_HOUSES = { encampment: 4, hamlet: 7, village: 12, town: 20, city: 34 } as const;

/** Ring layout of dwellings around a settlement centre: denser and wider with each tier. */
export function settlementHouses(
  id: string,
  tier: keyof typeof TIER_HOUSES,
  x: number,
  y: number
): ScatterItem[] {
  const seed = hashString(id);
  const total = TIER_HOUSES[tier] ?? 4;
  const out: ScatterItem[] = [];
  let ring = 0;
  while (out.length < total) {
    const radius = 0.48 + ring * 0.36;
    const slots = Math.floor((Math.PI * 2 * radius) / 0.42);
    const offset = hash01(seed, ring, 1) * Math.PI * 2;
    for (let i = 0; i < slots && out.length < total; i += 1) {
      const a = offset + ((i + (hash01(seed, i, ring) - 0.5) * 0.35) / slots) * Math.PI * 2;
      out.push({
        tx: x + 0.5 + Math.cos(a) * radius,
        ty: y + 0.5 + Math.sin(a) * radius,
        scale: 0.85 + hash01(seed, i, ring + 50) * 0.35,
        rot: -a + Math.PI / 2,
        shade: 0.85 + hash01(seed, i, ring + 90) * 0.3,
      });
    }
    ring += 1;
  }
  return out;
}
