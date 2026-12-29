import { describe, expect, it } from "vitest";
import type { BuildingData, RoadSegmentData, SettlementData } from "../types/simulation";
import { REACH, buildGround, facing, lane, roadDistance, smoothPath } from "./ground";

const road = (over: Partial<RoadSegmentData>) =>
  ({ id: "r", road_type: "dirt_road", status: "complete", work_progress: 1, work_required: 1, tiles: [2, 3, 4, 5, 6, 7, 8, 9].map((x) => [x, 5]), ...over }) as RoadSegmentData;
const town = { id: "s", tier: "town", status: "active", x: 16, y: 16 } as SettlementData;
const building = (building_type: string, x: number, y: number) => ({ id: "b", settlement_id: "s", building_type, status: "complete", x, y }) as BuildingData;

describe("roads and streets on the 3D map", () => {
  it("smooths a zigzag path but keeps both ends", () => {
    const path: Array<[number, number]> = [[0, 0], [1, 0], [1, 1], [2, 1], [2, 2]];
    const out = smoothPath(path, 2, 2);
    expect(out[0]).toEqual([0, 0]);
    expect(out[out.length - 1]).toEqual([2, 2]);
    expect(out.length).toBeGreaterThan(path.length);
  });

  it("marks dirt and paved roads apart and leaves open land alone", () => {
    const dirt = buildGround(32, 32, [road({})], [], []);
    const paved = buildGround(32, 32, [road({ road_type: "stone_road" })], [], []);
    const at = (5 * dirt.res * dirt.cols + 5 * dirt.res + (dirt.res / 2) * (dirt.cols + 1)) * 4;
    expect(dirt.data[at]).toBeGreaterThan(220);
    expect(dirt.data[at + 1]).toBe(0);
    expect(paved.data[at + 1]).toBeGreaterThan(220);
    expect(roadDistance(dirt, 5.5, 5.5)).toBeLessThan(0.1);
    expect(roadDistance(dirt, 5.5, 8.5)).toBeCloseTo(REACH);
  });

  it("shows only the finished part of a road at full width, and nothing of an abandoned one", () => {
    const half = buildGround(32, 32, [road({ status: "under_construction", work_progress: 0.4 })], [], []);
    expect(roadDistance(half, 3.5, 5.5)).toBeLessThan(roadDistance(half, 8.5, 5.5));
    expect(buildGround(32, 32, [road({ status: "abandoned" })], [], []).data.every((v) => v === 0)).toBe(true);
  });

  it("turns fronts towards the town and leads a lane from each door to the square", () => {
    expect([facing(16, 12, 16, 16), facing(12, 16, 16, 16), facing(16, 20, 16, 16), facing(20, 16, 16, 16)]).toEqual([0, 1, 2, 3]);
    for (const [x, y] of [[12, 13], [19, 14], [16, 19], [13, 16], [20, 21], [17, 16]]) {
      const pts = lane(x, y, 16, 16);
      expect(pts[pts.length - 1]).toEqual([16.5, 16.5]);
      // Runs along tile edges, never through the middle of the building's own tile or a neighbour's.
      for (let i = 0; i < pts.length - 2; i += 1) {
        const [[ax, ay], [bx, by]] = [pts[i], pts[i + 1]];
        expect((ax === bx && Number.isInteger(ax)) || (ay === by && Number.isInteger(ay))).toBe(true);
      }
    }
  });

  it("lays lanes to homes but not to walls", () => {
    const home = buildGround(32, 32, [], [town], [building("family_home", 12, 12)]);
    const wall = buildGround(32, 32, [], [town], [building("stone_wall", 12, 12)]);
    const [x, y] = lane(12, 12, 16, 16)[0];
    expect(roadDistance(home, x, y)).toBeLessThan(0.3);
    expect(roadDistance(wall, x, y)).toBeCloseTo(REACH);
  });
});
