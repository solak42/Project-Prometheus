import { describe, expect, it } from "vitest";
import type { TileData } from "../types/simulation";
import {
  SEA_LEVEL,
  buildHeightField,
  elevationToHeight,
  levelGround,
  meshHeight,
  pickTile,
  sampleHeight,
  scatterDecor,
  scatterTrees,
  settlementHouses,
  surfaceHeight,
} from "./terrain";

function world(size: number, elevation: (x: number, y: number) => number): TileData[] {
  const tiles: TileData[] = [];
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const e = elevation(x, y);
      tiles.push({ x, y, elevation: e, biome: e < SEA_LEVEL ? "water" : "forest" } as TileData);
    }
  }
  return tiles;
}

describe("3D terrain", () => {
  it("keeps water below and land above sea level, rising monotonically", () => {
    expect(elevationToHeight(SEA_LEVEL - 0.0001, 6)).toBeLessThan(0);
    expect(elevationToHeight(SEA_LEVEL, 6)).toBeGreaterThan(0);
    for (let e = 0.02; e <= 1; e += 0.02) {
      expect(elevationToHeight(e, 6)).toBeGreaterThan(elevationToHeight(e - 0.02, 6));
    }
  });

  it("places tile centres on the correct side of the shoreline", () => {
    const hf = buildHeightField(world(16, (x) => (x < 8 ? 0.2 : 0.5)), 16, 16);
    expect(sampleHeight(hf, 6.5, 8.5)).toBeLessThan(0);
    expect(surfaceHeight(hf, 6.5, 8.5)).toBe(0);
    expect(sampleHeight(hf, 9.5, 8.5)).toBeGreaterThan(0);
  });

  it("picks the tile directly beneath a vertical ray", () => {
    const hf = buildHeightField(world(16, () => 0.5), 16, 16);
    for (const [x, y] of [[0, 0], [3, 12], [15, 15]]) {
      const hit = pickTile(hf, { x: x + 0.5 - 8, y: 50, z: y + 0.5 - 8 }, { x: 0, y: -1, z: 0 });
      expect(hit).toEqual({ x, y });
    }
  });

  it("stops at a mountain in front of the ground behind it, and misses off-map rays", () => {
    const hf = buildHeightField(world(32, (_x, y) => (y >= 14 && y <= 17 ? 1 : 0.4)), 32, 32);
    const len = Math.hypot(1, 0.12);
    const hit = pickTile(hf, { x: 0.5, y: 4, z: 30 }, { x: 0, y: -0.12 / len, z: -1 / len });
    expect(hit?.x).toBe(16);
    expect(hit!.y).toBeGreaterThanOrEqual(14);
    expect(hit!.y).toBeLessThanOrEqual(18);
    expect(pickTile(hf, { x: 0, y: 10, z: 0 }, { x: 0, y: 1, z: 0 })).toBeNull();
    expect(pickTile(hf, { x: 100, y: 10, z: 0 }, { x: 0, y: -1, z: 0 })).toBeNull();
  });

  it("scatters trees deterministically, within limits and off blocked tiles", () => {
    const tiles = world(16, () => 0.5);
    const blocked = new Set([5 * 16 + 5]);
    const a = scatterTrees(tiles, 16, blocked, 200);
    expect(a.length).toBeGreaterThan(120);
    expect(a.length).toBeLessThanOrEqual(200);
    expect(a).toEqual(scatterTrees(tiles, 16, blocked, 200));
    expect(a.some((t) => Math.floor(t.tx) === 5 && Math.floor(t.ty) === 5)).toBe(false);
  });

  it("gives larger settlements more dwellings", () => {
    const n = (["encampment", "hamlet", "village", "town", "city"] as const).map(
      (tier) => settlementHouses("set-1", tier, 4, 4).length
    );
    expect([...n].sort((p, q) => p - q)).toEqual(n);
    expect(new Set(n).size).toBe(5);
  });

  it("matches the drawn triangles at and between corners", () => {
    const hf = buildHeightField(world(16, (x, y) => 0.4 + ((x * 7 + y * 3) % 5) * 0.05), 16, 16);
    expect(meshHeight(hf, 4.25, 6.5)).toBeCloseTo(sampleHeight(hf, 4.25, 6.5), 5);
    const [a, b] = [hf.data[20 * hf.cols + 17], hf.data[21 * hf.cols + 16]];
    expect(meshHeight(hf, 16.5 / hf.sub, 20.5 / hf.sub)).toBeCloseTo((a + b) / 2, 5);
  });

  it("dresses the land the same way every time, without touching water or blocked rocks", () => {
    const tiles = world(24, (x) => (x < 8 ? 0.2 : 0.5));
    const blocked = new Set([12 * 24 + 12]);
    const d = scatterDecor(tiles, 24, blocked, 5000);
    expect(d).toEqual(scatterDecor(tiles, 24, blocked, 5000));
    expect(d.tufts.length).toBeGreaterThan(50);
    expect([...d.rocks, ...d.tufts, ...d.flowers].every((t) => t.tx >= 8)).toBe(true);
    expect(d.rocks.some((t) => Math.floor(t.tx) === 12 && Math.floor(t.ty) === 12)).toBe(false);
  });

  it("levels the land under a building, keeps the coast, and restores the hill when it is cleared", () => {
    const hf = buildHeightField(world(24, (x, y) => (x < 4 ? 0.2 : 0.6 + ((x * 5 + y * 3) % 7) * 0.05)), 24, 24);
    const wild = new Float32Array(hf.data);
    levelGround(hf, wild, [{ tx: 12.5, ty: 12.5, flat: 0.5, ease: 0.5, smooth: 1.3 }, { tx: 4.5, ty: 12.5, flat: 0.5, ease: 0.5, smooth: 1.3 }]);
    const pad = [[12.1, 12.1], [12.9, 12.5], [12.5, 12.9]].map(([x, y]) => sampleHeight(hf, x, y));
    expect(Math.max(...pad) - Math.min(...pad)).toBeLessThan(0.02);
    expect(hf.data.every((h, i) => h > 0 === wild[i] > 0)).toBe(true);
    expect(sampleHeight(hf, 20.5, 20.5)).toBe(sampleHeight({ ...hf, data: wild }, 20.5, 20.5));
    levelGround(hf, wild, []);
    expect(hf.data).toEqual(wild);
  });
});
