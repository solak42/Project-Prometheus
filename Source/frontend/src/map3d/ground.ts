/**
 * Works out where roads, streets and town squares run, as distance fields the terrain shader draws from.
 * Pure maths (no three.js / DOM), strictly visual: streets are scenery laid between real buildings.
 */
import type { BuildingData, RoadSegmentData, SettlementData } from "../types/simulation";

/** Distances are stored up to this many tiles from the middle of a road. */
export const REACH = 0.6;

export interface GroundField {
  /** Texels per tile. */
  res: number;
  cols: number;
  rows: number;
  /** RGBA: closeness to a dirt road, to a paved road, trodden ground, lamplight after dark. */
  data: Uint8Array;
  /** Where street lamps stand. */
  lamps: Point[];
}

export type Point = [number, number];

/** Rounds a tile path into a flowing line, keeping its ends (Chaikin corner cutting). */
export function smoothPath(points: Point[], rounds = 2, ease = 0): Point[] {
  let pts = points;
  // Tile paths zigzag; ease each step towards its neighbours before rounding the corners.
  for (let r = 0; r < ease; r += 1) {
    const from = pts;
    pts = from.map(([x, y], i): Point =>
      i === 0 || i === from.length - 1 ? [x, y] : [(from[i - 1][0] + x * 2 + from[i + 1][0]) / 4, (from[i - 1][1] + y * 2 + from[i + 1][1]) / 4]
    );
  }
  for (let r = 0; r < rounds && pts.length > 2; r += 1) {
    const out: Point[] = [pts[0]];
    for (let i = 0; i < pts.length - 1; i += 1) {
      const [ax, ay] = pts[i];
      const [bx, by] = pts[i + 1];
      if (i > 0) out.push([ax * 0.75 + bx * 0.25, ay * 0.75 + by * 0.25]);
      if (i < pts.length - 2) out.push([ax * 0.25 + bx * 0.75, ay * 0.25 + by * 0.75]);
    }
    out.push(pts[pts.length - 1]);
    pts = out;
  }
  return pts;
}

/** Quarter turn (0–3) that points a building's front (+z, south) towards its town centre. */
export function facing(x: number, y: number, towardX: number, towardY: number): number {
  const dx = towardX - x;
  const dy = towardY - y;
  if (dx === 0 && dy === 0) return 0;
  return Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 1 : 3) : dy > 0 ? 0 : 2;
}
const FRONT: Point[] = [[0, 1], [1, 0], [0, -1], [-1, 0]];

/** Lane from a building's door along the edges between tiles, so it never cuts through a neighbour. */
export function lane(x: number, y: number, sx: number, sy: number): Point[] {
  const f = facing(x, y, sx, sy);
  const [fx, fy] = FRONT[f];
  const start: Point = [x + 0.5 + fx * 0.5, y + 0.5 + fy * 0.5];
  const nearX = x > sx ? sx + 1 : x < sx ? sx : start[0] > sx + 0.5 ? sx + 1 : sx;
  const nearY = y > sy ? sy + 1 : y < sy ? sy : start[1] > sy + 0.5 ? sy + 1 : sy;
  const corner: Point = fx !== 0 ? [start[0], nearY] : [nearX, start[1]];
  return [start, corner, [nearX, nearY], [sx + 0.5, sy + 0.5]];
}

const SQUARE: Record<string, number> = { encampment: 0.5, hamlet: 0.6, village: 0.75, town: 0.95, city: 1.1 };
const LANELESS = new Set(["palisade", "stone_wall", "gate"]);

export function buildGround(
  width: number,
  height: number,
  roads: RoadSegmentData[],
  settlements: SettlementData[],
  buildings: BuildingData[]
): GroundField {
  const res = Math.max(width, height) <= 64 ? 16 : 8;
  const cols = width * res;
  const rows = height * res;
  const data = new Uint8Array(cols * rows * 4);
  const raise = (px: number, py: number, channel: number, value: number) => {
    const i = (py * cols + px) * 4 + channel;
    if (value > data[i]) data[i] = value;
  };
  /** `inset` narrows a line by treating it as further away than it is. */
  const stroke = (pts: Point[], channel: number, inset: number) => {
    for (let i = 0; i < pts.length - 1; i += 1) {
      const [ax, ay] = pts[i];
      const [bx, by] = pts[i + 1];
      const ux = bx - ax;
      const uy = by - ay;
      const len2 = ux * ux + uy * uy || 1;
      const x0 = Math.max(0, Math.floor((Math.min(ax, bx) - REACH) * res));
      const x1 = Math.min(cols - 1, Math.ceil((Math.max(ax, bx) + REACH) * res));
      const y0 = Math.max(0, Math.floor((Math.min(ay, by) - REACH) * res));
      const y1 = Math.min(rows - 1, Math.ceil((Math.max(ay, by) + REACH) * res));
      for (let py = y0; py <= y1; py += 1) {
        for (let px = x0; px <= x1; px += 1) {
          const x = (px + 0.5) / res;
          const y = (py + 0.5) / res;
          const t = Math.max(0, Math.min(1, ((x - ax) * ux + (y - ay) * uy) / len2));
          const d = Math.hypot(x - ax - ux * t, y - ay - uy * t) + inset;
          if (d < REACH) raise(px, py, channel, 255 * (1 - d / REACH));
        }
      }
    }
  };
  const disc = (cx: number, cy: number, radius: number, channel: number, soft: number) => {
    const reach = radius + soft;
    for (let py = Math.max(0, Math.floor((cy - reach) * res)); py <= Math.min(rows - 1, (cy + reach) * res); py += 1) {
      for (let px = Math.max(0, Math.floor((cx - reach) * res)); px <= Math.min(cols - 1, (cx + reach) * res); px += 1) {
        const d = Math.max(0, Math.hypot((px + 0.5) / res - cx, (py + 0.5) / res - cy) - radius);
        if (d < soft) raise(px, py, channel, 255 * (1 - d / soft));
      }
    }
  };

  for (const r of roads) {
    if (r.status === "abandoned" || !r.tiles || r.tiles.length < 2) continue;
    let pts = smoothPath(r.tiles.map(([x, y]): Point => [x + 0.5, y + 0.5]), 1, 3);
    // A road being laid grows from one end; the rest is only marked out.
    if (r.status === "under_construction") {
      stroke(pts, 0, 0.1);
      pts = pts.slice(0, Math.max(2, Math.round(pts.length * Math.min(1, r.work_progress / Math.max(1, r.work_required)))));
    }
    stroke(pts, r.road_type === "stone_road" ? 1 : 0, r.status === "damaged" ? 0.06 : 0);
  }

  const lamps: Point[] = [];
  const lamp = (x: number, y: number) => {
    if (x < 0.1 || y < 0.1 || x > width - 0.1 || y > height - 0.1 || lamps.some(([a, b]) => Math.hypot(a - x, b - y) < 0.55)) return;
    lamps.push([x, y]);
    disc(x, y, 0, 3, 0.95);
  };
  const towns = new Map(settlements.filter((s) => s.status !== "abandoned").map((s) => [s.id, s]));
  for (const s of towns.values()) {
    const paved = s.tier === "town" || s.tier === "city";
    const r = SQUARE[s.tier] ?? 0.6;
    if (s.tier !== "encampment") {
      const n = paved ? 6 : 3;
      for (let i = 0; i < n; i += 1) lamp(s.x + 0.5 + Math.sin(((i + 0.5) / n) * Math.PI * 2) * (r + 0.12), s.y + 0.5 + Math.cos(((i + 0.5) / n) * Math.PI * 2) * (r + 0.12));
    }
    disc(s.x + 0.5, s.y + 0.5, r * 1.25, 2, 1.1);
    if (paved) {
      disc(s.x + 0.5, s.y + 0.5, r - 0.2, 1, REACH);
      stroke([[s.x + 0.5, s.y + 0.5], [s.x + 0.5, s.y + 2.6]], 1, 0.03); // the high street, up to the front gate
    }
  }
  for (const b of buildings) {
    const s = towns.get(b.settlement_id);
    if (!s || b.status === "abandoned" || LANELESS.has(b.building_type)) continue;
    disc(b.x + 0.5, b.y + 0.5, 0.3, 2, 0.5);
    if ((b.x === s.x && b.y === s.y) || Math.max(Math.abs(b.x - s.x), Math.abs(b.y - s.y)) > 12) continue;
    if (b.status !== "under_construction" && b.building_type !== "farm_plot") {
      // One beside every front door.
      const [fx, fy] = FRONT[facing(b.x, b.y, s.x, s.y)];
      lamp(b.x + 0.5 + fx * 0.47 + fy * 0.33, b.y + 0.5 + fy * 0.47 - fx * 0.33);
    }
    const paved = (s.tier === "town" || s.tier === "city") && b.building_type !== "farm_plot" && b.building_type !== "temporary_shelter";
    stroke(smoothPath(lane(b.x, b.y, s.x, s.y)), paved ? 1 : 0, paved ? 0.09 : 0.05);
  }
  return { res, cols, rows, data, lamps };
}

/** Tiles from the middle of the nearest road or street; REACH when there is none close by. */
export function roadDistance(g: GroundField, tx: number, ty: number): number {
  const px = Math.max(0, Math.min(g.cols - 1, Math.floor(tx * g.res)));
  const py = Math.max(0, Math.min(g.rows - 1, Math.floor(ty * g.res)));
  const i = (py * g.cols + px) * 4;
  return (1 - Math.max(g.data[i], g.data[i + 1]) / 255) * REACH;
}
