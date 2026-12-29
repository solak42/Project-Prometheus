/** Paints flat map features (territory, farms, roads, zones, grid) onto a canvas draped over the terrain. */
import type {
  FactionConflictData,
  FarmPlotData,
  MapLayer,
  RoadSegmentData,
  SanctuaryWardData,
  SettlementData,
  TerritoryCell,
  TileData,
  TradeRouteData,
  WorldDisasterData,
} from "../types/simulation";
import { CROP_STATE_COLORS, RESOURCE_COLORS } from "../utils/mapColors";

export interface OverlayInput {
  width: number;
  height: number;
  layer: MapLayer;
  tiles: TileData[];
  settlements: SettlementData[];
  farms: FarmPlotData[];
  roads: RoadSegmentData[];
  tradeRoutes: TradeRouteData[];
  territoryCells: TerritoryCell[];
  conflicts: FactionConflictData[];
  disasters: WorldDisasterData[];
  sanctuaryWards: SanctuaryWardData[];
  showInfra: boolean;
  showGrid: boolean;
  showNodes: boolean;
}

export function paintOverlay(canvas: HTMLCanvasElement, input: OverlayInput): void {
  const { width, height, layer, tiles, settlements } = input;
  const px = Math.max(4, Math.floor(2048 / Math.max(width, height)));
  if (canvas.width !== width * px || canvas.height !== height * px) {
    canvas.width = width * px;
    canvas.height = height * px;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.scale(px, px); // from here on, 1 unit = 1 tile
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (layer === "territory" || layer === "settlements") {
    const strength = layer === "territory" ? 1 : 0.5;
    const owner = new Map<number, string>();
    for (const c of input.territoryCells) if (c.layer === "political") owner.set(c.y * width + c.x, c.color);
    for (const c of input.territoryCells) {
      ctx.globalAlpha =
        strength * (c.layer === "overlap" ? 0.5 : c.layer === "political" ? 0.42 : c.layer === "community" ? 0.28 : 0.16);
      ctx.fillStyle = c.layer === "overlap" ? "#F59E0B" : c.color;
      ctx.fillRect(c.x, c.y, 1, 1);
      if (c.layer !== "political") continue;
      ctx.globalAlpha = 0.5 + strength * 0.45;
      const edge = 0.12;
      if (owner.get((c.y - 1) * width + c.x) !== c.color) ctx.fillRect(c.x, c.y, 1, edge);
      if (owner.get((c.y + 1) * width + c.x) !== c.color) ctx.fillRect(c.x, c.y + 1 - edge, 1, edge);
      if (c.x === 0 || owner.get(c.y * width + c.x - 1) !== c.color) ctx.fillRect(c.x, c.y, edge, 1);
      if (c.x === width - 1 || owner.get(c.y * width + c.x + 1) !== c.color) ctx.fillRect(c.x + 1 - edge, c.y, edge, 1);
    }
    ctx.globalAlpha = 1;
  }

  if (layer === "biome" || layer === "settlements") {
    // Springs and oases read as small clear pools.
    ctx.fillStyle = "rgba(92, 176, 204, 0.85)";
    for (const t of tiles) {
      if (t.water_kind !== "spring" && t.water_kind !== "oasis") continue;
      ctx.beginPath();
      ctx.ellipse(t.x + 0.5, t.y + 0.55, 0.17, 0.11, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  if (input.showInfra) {
    for (const f of input.farms) {
      ctx.fillStyle = "#6E5233";
      ctx.fillRect(f.x + 0.06, f.y + 0.06, 0.88, 0.88);
      ctx.fillStyle = CROP_STATE_COLORS[f.crop_state] ?? "#22C55E";
      ctx.globalAlpha = 0.85;
      for (let row = 0; row < 5; row += 1) ctx.fillRect(f.x + 0.12, f.y + 0.13 + row * 0.16, 0.76, 0.09);
      ctx.globalAlpha = 1;
    }
  }

  if (layer === "biome" || layer === "settlements" || layer === "trade" || layer === "territory") {
    for (const road of input.roads) {
      if (road.status === "abandoned" || !road.tiles || road.tiles.length < 2) continue;
      const stone = road.road_type === "stone_road";
      const pts = road.tiles.map(([x, y]) => [x + 0.5, y + 0.5]);
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length - 1; i += 1) {
        ctx.quadraticCurveTo(pts[i][0], pts[i][1], (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2);
      }
      ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
      ctx.setLineDash(road.status === "under_construction" ? [0.35, 0.35] : []);
      ctx.strokeStyle = "rgba(52, 38, 24, 0.75)";
      ctx.lineWidth = stone ? 0.38 : 0.3;
      ctx.stroke();
      ctx.strokeStyle = stone ? "#CFCBC0" : road.status === "damaged" ? "#96754F" : "#C49A66";
      ctx.lineWidth = stone ? 0.26 : 0.18;
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }

  if (layer === "trade" || layer === "settlements") {
    for (const r of input.tradeRoutes) {
      ctx.beginPath();
      ctx.moveTo(r.ax + 0.5, r.ay + 0.5);
      ctx.quadraticCurveTo((r.ax + r.bx) / 2 + 0.5, (r.ay + r.by) / 2 + 0.5 - Math.min(1.5, r.distance * 0.05), r.bx + 0.5, r.by + 0.5);
      ctx.strokeStyle = r.agreement_active ? "rgba(251, 191, 36, 0.92)" : "rgba(56, 210, 238, 0.85)";
      ctx.lineWidth = Math.min(0.3, 0.12 + Math.log2(Math.max(1, r.trips_completed)) * 0.04);
      ctx.setLineDash(r.agreement_active ? [] : [0.5, 0.4]);
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }

  const zone = (x: number, y: number, radius: number, stroke: string, fill: string | null) => {
    ctx.beginPath();
    ctx.arc(x + 0.5, y + 0.5, radius, 0, Math.PI * 2);
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.setLineDash([0.45, 0.35]);
    ctx.lineWidth = 0.16;
    ctx.strokeStyle = stroke;
    ctx.stroke();
    ctx.setLineDash([]);
  };
  for (const d of input.disasters) {
    if (d.status !== "active") continue;
    const surge = d.disaster_type === "leyline_mana_surge";
    zone(d.x, d.y, Math.max(1.5, d.radius), surge ? "#C084FC" : "#F59E0B", surge ? "rgba(192,132,252,0.26)" : "rgba(245,158,11,0.26)");
  }
  for (const w of input.sanctuaryWards) zone(w.x, w.y, Math.max(1.5, w.radius), "#7DD3FC", "rgba(56,189,248,0.2)");
  const warring = new Set<string>();
  for (const c of input.conflicts) {
    if (c.status === "active") for (const id of [c.polity_a_id, c.polity_b_id, ...c.ally_a_ids, ...c.ally_b_ids]) warring.add(id);
  }
  for (const s of settlements) {
    if (s.status !== "abandoned" && s.polity_id && warring.has(s.polity_id)) zone(s.x, s.y, 1.9, "#F43F5E", null);
  }

  if (input.showNodes && (layer === "biome" || layer === "resources")) {
    for (const t of tiles) {
      if (t.resource_type === "none" || t.resource_amount <= 0) continue;
      ctx.fillStyle = RESOURCE_COLORS[t.resource_type];
      ctx.beginPath();
      ctx.arc(t.x + 0.5, t.y + 0.5, 0.13, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  if (input.showGrid) {
    ctx.strokeStyle = "rgba(240, 236, 220, 0.3)";
    ctx.lineWidth = 0.04;
    ctx.beginPath();
    for (let x = 0; x <= width; x += 1) {
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
    }
    for (let y = 0; y <= height; y += 1) {
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
    }
    ctx.stroke();
  }
}
