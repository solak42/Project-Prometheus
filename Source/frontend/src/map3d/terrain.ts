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
    // A gentle beach instead of a step, so shorelines run smoothly.
    return -0.008 - Math.min(0.112, (SEA_LEVEL - elevation) * 5) - ((SEA_LEVEL - elevation) / SEA_LEVEL) * peak * 0.22;
  }
  const t = Math.min(1, (elevation - SEA_LEVEL) / (1 - SEA_LEVEL));
  return 0.008 + Math.min(0.052, (elevation - SEA_LEVEL) * 4) + peak * (0.2 * t + 0.8 * t * t * t);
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

/** A place where people have worked the land flat: centre in tile coordinates, level ground and smoothing around it. */
export interface Terrace {
  tx: number;
  ty: number;
  /** Half the width of the level square; 0 only smooths. */
  flat: number;
  /** Wider radius in which bumps and crags are smoothed away. */
  smooth: number;
}

/** Steepest bank between level sites, and between a site and the hillside: about 40 degrees. */
export const MAX_BANK = 0.85;

/**
 * Settles towns, buildings and roads into the landscape. Reads the natural heights in `base` and writes `hf.data`.
 * All sites are weighed together, so none cuts into its neighbour and mountains are dug back to a walkable bank.
 * Water stays water, land stays land, and the rim of the map keeps its shape.
 */
export function levelGround(hf: HeightField, base: Float32Array, terraces: Terrace[]): void {
  const { cols, rows, sub, data } = hf;
  data.set(base);
  if (terraces.length === 0) return;
  const around = (t: Terrace, reach: number, visit: (i: number, x: number, y: number) => void) => {
    const r1 = Math.min(rows - 2, Math.ceil((t.ty + reach) * sub));
    const c1 = Math.min(cols - 2, Math.ceil((t.tx + reach) * sub));
    for (let r = Math.max(1, Math.floor((t.ty - reach) * sub)); r <= r1; r += 1) {
      for (let c = Math.max(1, Math.floor((t.tx - reach) * sub)); c <= c1; c += 1) visit(r * cols + c, c / sub, r / sub);
    }
  };

  const mask = new Float32Array(data.length);
  for (const t of terraces) {
    around(t, t.smooth * 1.6, (i, x, y) => {
      const k = Math.max(0, Math.min(1, 2 - Math.hypot(x - t.tx, y - t.ty) / (t.smooth * 0.8)));
      mask[i] = Math.max(mask[i], k * k * (3 - 2 * k));
    });
  }
  let from = base;
  for (let pass = 0; pass < sub * 3; pass += 1) {
    const to = new Float32Array(from);
    for (let i = cols; i < to.length - cols; i += 1) {
      if (mask[i] > 0) to[i] = (from[i] * 2 + from[i - 1] + from[i + 1] + from[i - cols] + from[i + cols]) / 6;
    }
    from = to;
  }
  const dry = (i: number, h: number) => (base[i] > 0 ? Math.max(0.012, h) : base[i]);
  for (let i = 0; i < data.length; i += 1) if (mask[i] > 0) data[i] = dry(i, base[i] + (from[i] - base[i]) * mask[i]);

  const pads = terraces.filter((t) => t.flat > 0);
  const levels = siteLevels(pads, pads.map((t) => surfaceHeight(hf, t.tx, t.ty)));
  // The ground may rise or fall from every site no faster than the bank allows.
  const low = new Float32Array(data.length).fill(-Infinity);
  const high = new Float32Array(data.length).fill(Infinity);
  pads.forEach((t, n) => {
    around(t, t.flat + hf.peak / MAX_BANK, (i, x, y) => {
      const bank = MAX_BANK * Math.hypot(Math.max(0, Math.abs(x - t.tx) - t.flat), Math.max(0, Math.abs(y - t.ty) - t.flat));
      low[i] = Math.max(low[i], levels[n] - bank);
      high[i] = Math.min(high[i], levels[n] + bank);
    });
  });
  for (let i = 0; i < data.length; i += 1) if (high[i] < Infinity) data[i] = dry(i, Math.max(low[i], Math.min(high[i], data[i])));
}

/** Moves site heights as little as needed for a bank of at most `MAX_BANK` to fit between every two of them. */
function siteLevels(pads: Terrace[], wanted: number[]): number[] {
  const most = Math.max(0, ...wanted);
  const links: Array<[number, number, number]> = [];
  for (let a = 0; a < pads.length; a += 1) {
    for (let b = a + 1; b < pads.length; b += 1) {
      const both = pads[a].flat + pads[b].flat;
      const rise = MAX_BANK * Math.hypot(Math.max(0, Math.abs(pads[a].tx - pads[b].tx) - both), Math.max(0, Math.abs(pads[a].ty - pads[b].ty) - both));
      if (rise < most) links.push([a, b, rise]);
    }
  }
  // Lowest and highest fits; anything halfway between two fits also fits.
  const dug = [...wanted];
  const raised = [...wanted];
  for (let changed = true; changed; ) {
    changed = false;
    for (const [a, b, rise] of links) {
      for (const [p, q] of [[a, b], [b, a]]) {
        if (dug[p] > dug[q] + rise + 1e-6) { dug[p] = dug[q] + rise; changed = true; }
        if (raised[p] < raised[q] - rise - 1e-6) { raised[p] = raised[q] - rise; changed = true; }
      }
    }
  }
  return dug.map((h, i) => (h + raised[i]) / 2);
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

/** Rocks on high and dry ground, grass tufts and flowers on open land. */
export function scatterDecor(
  tiles: TileData[],
  width: number,
  blocked: ReadonlySet<number>,
  limit: number
): { rocks: ScatterItem[]; tufts: ScatterItem[]; flowers: ScatterItem[] } {
  const out = { rocks: [] as ScatterItem[], tufts: [] as ScatterItem[], flowers: [] as ScatterItem[] };
  const thin = Math.min(1, limit / Math.max(1, tiles.length * 1.5));
  const put = (list: ScatterItem[], t: TileData, chance: number, most: number, salt: number) => {
    for (let i = 0; i < most; i += 1) {
      if (hash01(t.x, t.y, salt + i) >= chance * thin) continue;
      list.push({
        tx: t.x + 0.06 + hash01(t.x, t.y, salt + 20 + i) * 0.88,
        ty: t.y + 0.06 + hash01(t.x, t.y, salt + 40 + i) * 0.88,
        scale: 0.6 + hash01(t.x, t.y, salt + 60 + i) * 0.9,
        rot: hash01(t.x, t.y, salt + 80 + i) * Math.PI * 2,
        shade: 0.8 + hash01(t.x, t.y, salt + 100 + i) * 0.4,
      });
    }
  };
  for (const t of tiles) {
    if (t.biome === "water") continue;
    const taken = blocked.has(t.y * width + t.x);
    if (!taken) put(out.rocks, t, t.biome === "mountain" ? 0.5 : t.biome === "desert" ? 0.12 : 0.04, 2, 200);
    if (t.biome === "plains" || t.biome === "forest") {
      put(out.tufts, t, taken ? 0.25 : 0.55, 4, 400);
      if (!taken) put(out.flowers, t, 0.12, 2, 600);
    }
  }
  return out;
}

/** Height of the drawn mesh itself, triangle by triangle, for things that must sit exactly on it. */
export function meshHeight(hf: HeightField, tx: number, ty: number): number {
  const fx = Math.max(0, Math.min(hf.cols - 1.001, tx * hf.sub));
  const fy = Math.max(0, Math.min(hf.rows - 1.001, ty * hf.sub));
  const c = Math.floor(fx);
  const r = Math.floor(fy);
  const u = fx - c;
  const v = fy - r;
  const i = r * hf.cols + c;
  const [a, right, below, far] = [hf.data[i], hf.data[i + 1], hf.data[i + hf.cols], hf.data[i + hf.cols + 1]];
  return u + v <= 1 ? a + (right - a) * u + (below - a) * v : far + (below - far) * (1 - u) + (right - far) * (1 - v);
}

const TIER_HOUSES = { encampment: 4, hamlet: 7, village: 12, town: 20, city: 34 } as const;
/** Distance from the centre to the innermost homes, leaving room for the hall or castle and its square. */
const TIER_SQUARE = { encampment: 0.6, hamlet: 0.68, village: 0.8, town: 1.08, city: 1.2 } as const;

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
    const radius = (TIER_SQUARE[tier] ?? 0.6) + ring * 0.46;
    const slots = Math.floor((Math.PI * 2 * radius) / 0.5);
    const offset = hash01(seed, ring, 1) * Math.PI * 2;
    for (let i = 0; i < slots && out.length < total; i += 1) {
      const a = offset + ((i + (hash01(seed, i, ring) - 0.5) * 0.35) / slots) * Math.PI * 2;
      out.push({
        tx: x + 0.5 + Math.cos(a) * radius,
        ty: y + 0.5 + Math.sin(a) * radius,
        scale: 0.85 + hash01(seed, i, ring + 50) * 0.35,
        rot: -a - Math.PI / 2,
        shade: 0.85 + hash01(seed, i, ring + 90) * 0.3,
      });
    }
    ring += 1;
  }
  return out;
}
