import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Box,
  Building2,
  ChevronDown,
  Compass,
  Footprints,
  Grid3x3,
  Hammer,
  Layers,
  LocateFixed,
  Map as MapIcon,
  Minus,
  Mountain,
  Plus,
  RotateCcw,
  RotateCw,
  Search,
  Sparkles,
  Users,
  Volume2,
  VolumeX,
} from "lucide-react";
import { ImperialCompassRose } from "./ui/ImperialFrames";
import type { WorldMap3DHandle } from "./WorldMap3D";
import type { CityBuilder } from "../city/useCityBuilder";
import type { PickResult } from "../map3d/WorldScene";
import { BIOME_COLORS_3D } from "../map3d/colors";
import type {
  BuildingData,
  CaravanData,
  CartographicStyle,
  CompactMarker,
  FactionConflictData,
  FarmPlotData,
  LabyrinthMarker,
  MapLayer,
  MonsterMarker,
  PartyMarker,
  ArmyView,
  TowerShot,
  PolityData,
  RoadSegmentData,
  SanctuaryWardData,
  SettlementData,
  SpeciesConfig,
  TerritoryCell,
  TileData,
  TradeRouteData,
  UnclaimedEstateMarker,
  WildlifeMarker,
  WorldDisasterData,
  WorldMetadata,
} from "../types/simulation";
import {
  BIOME_COLORS,
  BIOME_LABELS,
  CROP_STATE_COLORS,
  RESOURCE_COLORS,
  RESOURCE_LABELS,
  SEASONAL_CONDITION_LABELS,
  SETTLEMENT_TIER_COLORS,
  SETTLEMENT_TIER_LABELS,
  getTileColor,
} from "../utils/mapColors";

interface WorldCanvasProps {
  world: WorldMetadata | null;
  tiles: TileData[];
  markers: CompactMarker[];
  wildlifeMarkers?: WildlifeMarker[];
  monsterMarkers?: MonsterMarker[];
  partyMarkers?: PartyMarker[];
  armies: ArmyView[];
  towerShots: TowerShot[];
  threatGrid?: number[] | null;
  labyrinthMarker?: LabyrinthMarker | null;
  disasters?: WorldDisasterData[];
  sanctuaryWards?: SanctuaryWardData[];
  unclaimedEstateMarkers?: UnclaimedEstateMarker[];
  settlements: SettlementData[];
  buildings: BuildingData[];
  farms: FarmPlotData[];
  polities: PolityData[];
  territoryCells: TerritoryCell[];
  tradeRoutes: TradeRouteData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  caravans: CaravanData[];
  speciesMap: Record<string, SpeciesConfig>;
  selectedTile: TileData | null;
  selectedCitizenId: string | null;
  selectedSettlementId: string | null;
  followingCitizenId: string | null;
  focusRequest: { x: number; y: number; nonce: number; close?: boolean } | null;
  builder: CityBuilder;
  onSelectTile: (tile: TileData) => void;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
  onSelectSettlementId: (settlementId: string) => void;
  onFpsSample?: (fps: number) => void;
  worldSounds: boolean;
  /** Follows someone picked at random, or stops. */
  onFollowSomeone: () => void;
  onToggleSounds: () => void;
}

const TILE_PX = 16;
const CHUNK_TILES = 64;

interface TerrainChunk {
  cx: number;
  cy: number;
  startX: number;
  startY: number;
  tilesW: number;
  tilesH: number;
  canvas: HTMLCanvasElement;
}

// Loaded on demand so the 3D engine never slows down app start-up or 2D-only use.
const WorldMap3D = lazy(() => import("./WorldMap3D"));

type MapView = "3d" | "2d";
const VIEW_KEY = "prometheus.v11.mapView";

function loadMapView(): MapView {
  try {
    return window.localStorage.getItem(VIEW_KEY) === "2d" ? "2d" : "3d";
  } catch {
    return "3d";
  }
}

const LAYER_GROUPS: Array<{ title: string; layers: Array<{ id: MapLayer; label: string }> }> = [
  {
    title: "Civilization",
    layers: [
      { id: "settlements", label: "Settlements" },
      { id: "territory", label: "Territory" },
      { id: "trade", label: "Trade" },
      { id: "density", label: "Density" },
      { id: "threat", label: "Threat" },
    ],
  },
  {
    title: "Land & Climate",
    layers: [
      { id: "biome", label: "Biomes" },
      { id: "elevation", label: "Elevation" },
      { id: "resources", label: "Resources" },
      { id: "mana", label: "Mana" },
      { id: "temperature", label: "Temperature" },
      { id: "moisture", label: "Moisture" },
      { id: "aridity", label: "Aridity" },
    ],
  },
];
const LAYER_LABELS = Object.fromEntries(
  LAYER_GROUPS.flatMap((g) => g.layers.map((l) => [l.id, l.label]))
) as Record<MapLayer, string>;

function drawSettlementIcon(
  ctx: CanvasRenderingContext2D,
  s: SettlementData,
  cx: number,
  cy: number,
  isSelected: boolean,
  zoom: number
) {
  const isRuins = s.status === "abandoned";
  const color = isRuins ? "#64748B" : SETTLEMENT_TIER_COLORS[s.tier];
  const strokeW = Math.max(1.2 / zoom, 1.0);

  ctx.save();
  ctx.lineWidth = strokeW;

  // Capital golden crown halo (political designation independent of size tier)
  if (s.is_capital && !isRuins) {
    ctx.beginPath();
    ctx.arc(cx, cy, 10.5, 0, Math.PI * 2);
    ctx.strokeStyle = "#FDE047";
    ctx.lineWidth = Math.max(1.6 / zoom, 1.2);
    ctx.stroke();
    // Small 3-point crown crest above icon
    ctx.fillStyle = "#FDE047";
    ctx.beginPath();
    ctx.moveTo(cx - 4.2, cy - 8.2);
    ctx.lineTo(cx - 3.2, cy - 12.2);
    ctx.lineTo(cx - 1.2, cy - 9.8);
    ctx.lineTo(cx, cy - 13.0);
    ctx.lineTo(cx + 1.2, cy - 9.8);
    ctx.lineTo(cx + 3.2, cy - 12.2);
    ctx.lineTo(cx + 4.2, cy - 8.2);
    ctx.closePath();
    ctx.fill();
  }

  // Dark contrast halo behind icon
  ctx.fillStyle = "rgba(6, 10, 16, 0.88)";
  ctx.beginPath();
  ctx.arc(cx, cy, 7.6, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = isSelected ? "#FFFFFF" : color;
  ctx.fillStyle = color;

  if (isRuins) {
    // Abandoned / Ruins: muted broken dashed outline
    ctx.setLineDash([2.2, 2.0]);
    ctx.strokeRect(cx - 4.5, cy - 4.5, 9, 9);
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(cx - 3, cy - 3);
    ctx.lineTo(cx + 3, cy + 3);
    ctx.stroke();
  } else if (s.tier === "encampment") {
    // Encampment: crisp triangular tent
    ctx.beginPath();
    ctx.moveTo(cx, cy - 5.5);
    ctx.lineTo(cx + 5.2, cy + 4.2);
    ctx.lineTo(cx - 5.2, cy + 4.2);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "#060A10";
    ctx.stroke();
  } else if (s.tier === "hamlet") {
    // Hamlet: compact pitched house
    ctx.beginPath();
    ctx.moveTo(cx, cy - 5.6);
    ctx.lineTo(cx + 5.0, cy - 1.2);
    ctx.lineTo(cx + 4.0, cy - 1.2);
    ctx.lineTo(cx + 4.0, cy + 4.6);
    ctx.lineTo(cx - 4.0, cy + 4.6);
    ctx.lineTo(cx - 4.0, cy - 1.2);
    ctx.lineTo(cx - 5.0, cy - 1.2);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "#060A10";
    ctx.stroke();
  } else if (s.tier === "village") {
    // Village: dual-roof community cluster
    ctx.fillRect(cx - 5.5, cy - 0.5, 4.5, 5.0);
    ctx.fillRect(cx + 0.5, cy - 2.0, 5.0, 6.5);
    ctx.beginPath();
    ctx.moveTo(cx - 6.0, cy - 0.5);
    ctx.lineTo(cx - 3.25, cy - 3.8);
    ctx.lineTo(cx - 0.5, cy - 0.5);
    ctx.moveTo(cx, cy - 2.0);
    ctx.lineTo(cx + 3.0, cy - 5.6);
    ctx.lineTo(cx + 6.0, cy - 2.0);
    ctx.fill();
  } else if (s.tier === "town") {
    // Town: fortified walled square bastion
    ctx.fillRect(cx - 5.2, cy - 4.2, 10.4, 8.8);
    ctx.fillRect(cx - 5.8, cy - 6.0, 2.8, 2.4);
    ctx.fillRect(cx - 1.4, cy - 6.0, 2.8, 2.4);
    ctx.fillRect(cx + 3.0, cy - 6.0, 2.8, 2.4);
    ctx.strokeStyle = "#060A10";
    ctx.strokeRect(cx - 5.2, cy - 4.2, 10.4, 8.8);
  } else {
    // City: 8-point radiant citadel star
    ctx.beginPath();
    for (let i = 0; i < 8; i++) {
      const angle = (i * Math.PI) / 4 - Math.PI / 2;
      const r = i % 2 === 0 ? 6.8 : 3.4;
      const px = cx + Math.cos(angle) * r;
      const py = cy + Math.sin(angle) * r;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "#060A10";
    ctx.stroke();
  }

  if (isSelected) {
    ctx.beginPath();
    ctx.arc(cx, cy, 13.0, 0, Math.PI * 2);
    ctx.strokeStyle = "#22D3EE";
    ctx.lineWidth = Math.max(1.8 / zoom, 1.3);
    ctx.stroke();
  }

  ctx.restore();
}

export function WorldCanvas({
  world,
  tiles,
  markers,
  wildlifeMarkers = [],
  monsterMarkers = [],
  partyMarkers = [],
  armies,
  towerShots,
  threatGrid = null,
  labyrinthMarker = null,
  disasters = [],
  sanctuaryWards = [],
  unclaimedEstateMarkers = [],
  settlements,
  buildings,
  farms,
  polities,
  territoryCells,
  tradeRoutes,
  roads = [],
  conflicts = [],
  caravans,
  speciesMap,
  selectedTile,
  selectedCitizenId,
  selectedSettlementId,
  followingCitizenId,
  focusRequest,
  builder,
  onSelectTile,
  onSelectCitizenId,
  onSelectSettlementId,
  onFpsSample,
  worldSounds,
  onFollowSomeone,
  onToggleSounds,
}: WorldCanvasProps) {
  const fpsRef = useRef<{ frames: number; lastTs: number }>({
    frames: 0,
    lastTs: typeof performance !== "undefined" ? performance.now() : 0,
  });
  const containerRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const chunksRef = useRef<TerrainChunk[]>([]);

  const [layer, setLayer] = useState<MapLayer>("biome");
  const [cartoStyle, setCartoStyle] = useState<CartographicStyle>("rich");
  const [showGrid, setShowGrid] = useState(false);
  const [showResourceNodes, setShowResourceNodes] = useState(false);
  const [showCitizens, setShowCitizens] = useState(true);
  const [showInfra, setShowInfra] = useState(true);
  const [mapSearch, setMapSearch] = useState("");
  const [showSearchResults, setShowSearchResults] = useState(false);
  const [hoveredCoord, setHoveredCoord] = useState<{ x: number; y: number } | null>(null);
  const [viewportSize, setViewportSize] = useState({ width: 800, height: 600 });

  const [mapView, setMapView] = useState<MapView>(loadMapView);
  const [view3dFailed, setView3dFailed] = useState(false);
  const is3d = mapView === "3d" && !view3dFailed;
  const map3dRef = useRef<WorldMap3DHandle | null>(null);
  const compassRef = useRef<HTMLButtonElement | null>(null);
  const [zoom3d, setZoom3d] = useState(1);
  const [layerMenuOpen, setLayerMenuOpen] = useState(false);
  const layerMenuRef = useRef<HTMLDivElement | null>(null);

  const { buildTool, selectedBuilding, hoverTile } = builder;
  const selectedArmyId = builder.active && builder.page === "army" ? (builder.selectedArmy?.id ?? null) : null;
  useEffect(() => hoverTile(hoveredCoord), [hoverTile, hoveredCoord]);

  const switchView = (next: MapView) => {
    setMapView(next);
    setHoveredCoord(null);
    try {
      window.localStorage.setItem(VIEW_KEY, next);
    } catch {
      // preference simply is not remembered
    }
  };

  useEffect(() => {
    if (!layerMenuOpen) return;
    const onDown = (e: PointerEvent) => {
      if (!layerMenuRef.current?.contains(e.target as Node)) setLayerMenuOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setLayerMenuOpen(false);
    };
    window.addEventListener("pointerdown", onDown);
    window.addEventListener("keydown", onKey, true);
    return () => {
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("keydown", onKey, true);
    };
  }, [layerMenuOpen]);

  const [camera, setCamera] = useState({ x: 0, y: 0, zoom: 1 });
  const dragRef = useRef<{
    active: boolean;
    moved: boolean;
    startX: number;
    startY: number;
    originCamX: number;
    originCamY: number;
  }>({
    active: false,
    moved: false,
    startX: 0,
    startY: 0,
    originCamX: 0,
    originCamY: 0,
  });

  const worldWidth = world?.width ?? 64;
  const worldHeight = world?.height ?? 64;
  const mapPixelWidth = worldWidth * TILE_PX;
  const mapPixelHeight = worldHeight * TILE_PX;

  const tileGrid = useMemo(() => {
    const arr: Array<TileData | undefined> = new Array(worldWidth * worldHeight);
    for (const tile of tiles) {
      arr[tile.y * worldWidth + tile.x] = tile;
    }
    return arr;
  }, [tiles, worldWidth, worldHeight]);

  const getTileAt = useCallback(
    (x: number, y: number): TileData | undefined => {
      if (x < 0 || y < 0 || x >= worldWidth || y >= worldHeight) return undefined;
      return tileGrid[y * worldWidth + x];
    },
    [tileGrid, worldWidth, worldHeight]
  );

  const densityMap = useMemo(() => {
    const counts = new Map<number, number>();
    for (const m of markers) {
      const idx = m[2] * worldWidth + m[1];
      counts.set(idx, (counts.get(idx) ?? 0) + 1);
    }
    return counts;
  }, [markers, worldWidth]);

  const hoveredTile = hoveredCoord ? getTileAt(hoveredCoord.x, hoveredCoord.y) ?? null : null;

  const minAllowedZoom = worldWidth >= 256 ? 0.14 : worldWidth >= 128 ? 0.22 : 0.30;

  const userInteractedRef = useRef(false);

  const resetCamera = useCallback(
    (vpW: number, vpH: number) => {
      const padX = 16;
      const padTop = 44;
      const padBottom = 34;
      const availW = Math.max(120, vpW - padX * 2);
      const availH = Math.max(120, vpH - padTop - padBottom);
      const fitZoom = Math.min(availW / mapPixelWidth, availH / mapPixelHeight);
      const clampedZoom = Math.max(minAllowedZoom, Math.min(2.5, fitZoom));
      const x = (vpW - mapPixelWidth * clampedZoom) / 2;
      const y = padTop + (availH - mapPixelHeight * clampedZoom) / 2;
      setCamera({ x, y, zoom: clampedZoom });
    },
    [mapPixelWidth, mapPixelHeight, minAllowedZoom]
  );

  const centerOnTile = useCallback(
    (tx: number, ty: number, minZoom?: number, close?: boolean) => {
      map3dRef.current?.focusTile(tx, ty, close);
      setCamera((prev) => {
        const nextZoom = minZoom ? Math.max(prev.zoom, minZoom) : prev.zoom;
        const wx = (tx + 0.5) * TILE_PX;
        const wy = (ty + 0.5) * TILE_PX;
        return {
          zoom: nextZoom,
          x: viewportSize.width / 2 - wx * nextZoom,
          y: viewportSize.height / 2 - wy * nextZoom,
        };
      });
    },
    [viewportSize.width, viewportSize.height]
  );

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const updateSize = () => {
      const rect = el.getBoundingClientRect();
      setViewportSize({
        width: Math.max(200, Math.floor(rect.width)),
        height: Math.max(200, Math.floor(rect.height)),
      });
    };
    updateSize();
    const observer = new ResizeObserver(updateSize);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (world) {
      userInteractedRef.current = false;
      resetCamera(viewportSize.width, viewportSize.height);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [world?.id]);

  // Keep map crisply fitted as container layout settles or resizes until the user manually pans/zooms
  useEffect(() => {
    if (world && !userInteractedRef.current) {
      resetCamera(viewportSize.width, viewportSize.height);
    }
  }, [world, viewportSize.width, viewportSize.height, resetCamera]);

  // Each request moves the camera once; a later resize must not pull the view back.
  const focusedNonce = useRef(0);
  useEffect(() => {
    if (focusRequest && focusRequest.nonce !== focusedNonce.current) {
      focusedNonce.current = focusRequest.nonce;
      userInteractedRef.current = true;
      centerOnTile(focusRequest.x, focusRequest.y, focusRequest.close ? 2 : 1.35, focusRequest.close);
    }
  }, [focusRequest, centerOnTile]);

  const followedMarker = useMemo(
    () => (followingCitizenId ? markers.find((m) => m[0] === followingCitizenId) ?? null : null),
    [followingCitizenId, markers]
  );
  // The dead have no marker: the camera stays where they were last seen.
  const lastSeen = useRef<{ id: string; x: number; y: number } | null>(null);
  if (followedMarker) lastSeen.current = { id: followedMarker[0], x: followedMarker[1], y: followedMarker[2] };
  const follow = followingCitizenId !== null && !builder.active && lastSeen.current?.id === followingCitizenId ? lastSeen.current : null;

  useEffect(() => {
    if (followedMarker && !is3d) {
      centerOnTile(followedMarker[1], followedMarker[2], 1.35);
    }
  }, [followedMarker?.[0], followedMarker?.[1], followedMarker?.[2], centerOnTile, is3d]);

  // Rebuild chunked 64x64 offscreen terrain buffers (1 chunk for 64x64, 4 for 128x128, 16 for 256x256)
  useEffect(() => {
    if (is3d || !world || tiles.length === 0) {
      chunksRef.current = [];
      return;
    }

    const showDots = showResourceNodes && (layer === "biome" || layer === "resources");
    const isRich = cartoStyle === "rich";
    const chunksX = Math.ceil(worldWidth / CHUNK_TILES);
    const chunksY = Math.ceil(worldHeight / CHUNK_TILES);
    const built: TerrainChunk[] = [];

    for (let cy = 0; cy < chunksY; cy += 1) {
      for (let cx = 0; cx < chunksX; cx += 1) {
        const startX = cx * CHUNK_TILES;
        const startY = cy * CHUNK_TILES;
        const tilesW = Math.min(CHUNK_TILES, worldWidth - startX);
        const tilesH = Math.min(CHUNK_TILES, worldHeight - startY);

        const offscreen = document.createElement("canvas");
        offscreen.width = tilesW * TILE_PX;
        offscreen.height = tilesH * TILE_PX;
        const ctx = offscreen.getContext("2d");
        if (!ctx) continue;

        for (let ly = 0; ly < tilesH; ly += 1) {
          const gy = startY + ly;
          const py = ly * TILE_PX;
          for (let lx = 0; lx < tilesW; lx += 1) {
            const gx = startX + lx;
            const px = lx * TILE_PX;
            const idx = gy * worldWidth + gx;
            const tile = tileGrid[idx];
            if (!tile) continue;

            const dCount = layer === "density" ? densityMap.get(idx) ?? 0 : 0;
            const tVal = layer === "threat" && threatGrid ? threatGrid[idx] ?? 0 : 0;
            ctx.fillStyle = getTileColor(tile, layer, dCount, tVal);
            ctx.fillRect(px, py, TILE_PX, TILE_PX);

            // Rich cartographic visual pass (purely visual; zero simulation mutation)
            if (isRich && layer === "biome") {
              if (tile.biome === "water") {
                // Bathymetry depth tint + shallow coastal shelf glow next to land
                const nN = getTileAt(gx, gy - 1);
                const nS = getTileAt(gx, gy + 1);
                const nW = getTileAt(gx - 1, gy);
                const nE = getTileAt(gx + 1, gy);
                const adjLand =
                  (nN && nN.biome !== "water") ||
                  (nS && nS.biome !== "water") ||
                  (nW && nW.biome !== "water") ||
                  (nE && nE.biome !== "water");
                if (adjLand) {
                  ctx.fillStyle =
                    tile.water_kind === "lake"
                      ? "rgba(56, 189, 248, 0.22)"
                      : "rgba(34, 211, 238, 0.16)";
                  ctx.fillRect(px, py, TILE_PX, TILE_PX);
                } else if (tile.elevation < 0.22) {
                  ctx.fillStyle = "rgba(4, 10, 24, 0.26)";
                  ctx.fillRect(px, py, TILE_PX, TILE_PX);
                }
                // Crisp coastal shoreline strokes along water->land borders (fantasy atlas ink + foam contour)
                ctx.fillStyle = "rgba(216, 179, 106, 0.28)";
                if (nN && nN.biome !== "water") ctx.fillRect(px, py, TILE_PX, 1.8);
                if (nS && nS.biome !== "water") ctx.fillRect(px, py + TILE_PX - 1.8, TILE_PX, 1.8);
                if (nW && nW.biome !== "water") ctx.fillRect(px, py, 1.8, TILE_PX);
                if (nE && nE.biome !== "water") ctx.fillRect(px + TILE_PX - 1.8, py, 1.8, TILE_PX);
                ctx.fillStyle = "rgba(186, 230, 253, 0.24)";
                if (nN && nN.biome !== "water") ctx.fillRect(px, py + 1.8, TILE_PX, 1);
                if (nS && nS.biome !== "water") ctx.fillRect(px, py + TILE_PX - 2.8, TILE_PX, 1);
                if (nW && nW.biome !== "water") ctx.fillRect(px + 1.8, py, 1, TILE_PX);
                if (nE && nE.biome !== "water") ctx.fillRect(px + TILE_PX - 2.8, py, 1, TILE_PX);
              } else {
                // NW-to-SE directional elevation hillshading
                const nW = getTileAt(gx - 1, gy);
                const nN = getTileAt(gx, gy - 1);
                const slope =
                  tile.elevation -
                  ((nW ? nW.elevation : tile.elevation) + (nN ? nN.elevation : tile.elevation)) * 0.5;
                if (slope > 0.015) {
                  ctx.fillStyle = `rgba(255, 248, 232, ${Math.min(0.18, slope * 1.4)})`;
                  ctx.fillRect(px, py, TILE_PX, TILE_PX);
                } else if (slope < -0.015) {
                  ctx.fillStyle = `rgba(4, 8, 18, ${Math.min(0.24, -slope * 1.7)})`;
                  ctx.fillRect(px, py, TILE_PX, TILE_PX);
                }

                // Phase H (v1.1): 2.5D Fantasy Atlas micro-geography artwork (forest canopies, snow-capped peaks, dunes, meadows)
                const h = ((gx * 73856093) ^ (gy * 19349663)) & 15;
                if (tile.biome === "forest" && (h & 3) !== 0) {
                  const tx0 = px + 4 + (h % 5);
                  const ty0 = py + 4 + ((h >> 1) % 4);
                  // Soft ground shadow
                  ctx.fillStyle = "rgba(6, 14, 10, 0.38)";
                  ctx.beginPath();
                  ctx.ellipse(tx0 + 1.5, ty0 + 5.5, 4.2, 1.8, 0, 0, Math.PI * 2);
                  ctx.fill();
                  // Layered 2.5D pine/canopy silhouette
                  ctx.fillStyle = "rgba(18, 72, 44, 0.78)";
                  ctx.beginPath();
                  ctx.moveTo(tx0, ty0 - 2.5);
                  ctx.lineTo(tx0 - 3.6, ty0 + 4.8);
                  ctx.lineTo(tx0 + 3.6, ty0 + 4.8);
                  ctx.closePath();
                  ctx.fill();
                  // Sunlit western crown highlight
                  ctx.fillStyle = "rgba(110, 231, 183, 0.24)";
                  ctx.beginPath();
                  ctx.moveTo(tx0, ty0 - 2.5);
                  ctx.lineTo(tx0 - 3.2, ty0 + 4.2);
                  ctx.lineTo(tx0, ty0 + 3.5);
                  ctx.closePath();
                  ctx.fill();
                } else if (tile.biome === "mountain") {
                  // 2.5D sunlit western slope + deep shadowed eastern flank
                  ctx.fillStyle = "rgba(218, 206, 184, 0.16)";
                  ctx.beginPath();
                  ctx.moveTo(px + TILE_PX * 0.5, py + 2.5);
                  ctx.lineTo(px + 2.0, py + TILE_PX - 2.8);
                  ctx.lineTo(px + TILE_PX * 0.5, py + TILE_PX - 2.8);
                  ctx.closePath();
                  ctx.fill();
                  ctx.fillStyle = "rgba(6, 10, 18, 0.42)";
                  ctx.beginPath();
                  ctx.moveTo(px + TILE_PX * 0.5, py + 2.5);
                  ctx.lineTo(px + TILE_PX - 2.0, py + TILE_PX - 2.8);
                  ctx.lineTo(px + TILE_PX * 0.5, py + TILE_PX - 2.8);
                  ctx.closePath();
                  ctx.fill();
                  // Snow cap on alpine peaks
                  if (tile.elevation > 0.78) {
                    ctx.fillStyle = "rgba(241, 245, 249, 0.72)";
                    ctx.beginPath();
                    ctx.moveTo(px + TILE_PX * 0.5, py + 2.5);
                    ctx.lineTo(px + TILE_PX * 0.5 - 2.8, py + 6.4);
                    ctx.lineTo(px + TILE_PX * 0.5, py + 5.6);
                    ctx.lineTo(px + TILE_PX * 0.5 + 2.8, py + 6.4);
                    ctx.closePath();
                    ctx.fill();
                  }
                  ctx.strokeStyle = tile.elevation > 0.80 ? "rgba(242, 236, 225, 0.58)" : "rgba(200, 186, 158, 0.36)";
                  ctx.lineWidth = 1.0;
                  ctx.beginPath();
                  ctx.moveTo(px + 2.0, py + TILE_PX - 2.8);
                  ctx.lineTo(px + TILE_PX * 0.5, py + 2.5);
                  ctx.lineTo(px + TILE_PX - 2.0, py + TILE_PX - 2.8);
                  ctx.stroke();
                } else if (tile.biome === "desert" && (h & 3) === 0) {
                  // Curved sand-dune crest + shadow
                  ctx.strokeStyle = "rgba(251, 191, 36, 0.24)";
                  ctx.lineWidth = 1.1;
                  ctx.beginPath();
                  ctx.moveTo(px + 2, py + 8 + (h % 3));
                  ctx.quadraticCurveTo(px + TILE_PX * 0.5, py + 5 + (h % 3), px + TILE_PX - 2, py + 8 + (h % 3));
                  ctx.stroke();
                } else if (tile.biome === "plains" && (h & 7) === 1) {
                  // Subtle meadow tuft
                  ctx.fillStyle = "rgba(163, 230, 53, 0.14)";
                  ctx.fillRect(px + 4 + (h % 6), py + 5 + ((h >> 2) % 5), 2, 1.5);
                }
              }
            }

            if (layer === "biome" && (tile.water_kind === "spring" || tile.water_kind === "oasis")) {
              ctx.fillStyle = "rgba(56, 189, 248, 0.65)";
              ctx.fillRect(px + 2, py + 2, 3.5, 3.5);
              if (isRich) {
                ctx.strokeStyle = "rgba(125, 211, 252, 0.55)";
                ctx.lineWidth = 0.8;
                ctx.strokeRect(px + 1, py + 1, 5.5, 5.5);
              }
            }

            if (showDots && tile.resource_type !== "none" && tile.resource_amount > 0) {
              ctx.fillStyle = RESOURCE_COLORS[tile.resource_type];
              const radius = layer === "resources" ? 3.2 : 1.75;
              ctx.beginPath();
              ctx.arc(px + TILE_PX * 0.5, py + TILE_PX * 0.5, radius, 0, Math.PI * 2);
              ctx.fill();
            }
          }
        }

        if (showGrid) {
          ctx.strokeStyle = "rgba(148, 163, 184, 0.15)";
          ctx.lineWidth = 0.75;
          ctx.beginPath();
          for (let x = 0; x <= tilesW; x += 1) {
            ctx.moveTo(x * TILE_PX, 0);
            ctx.lineTo(x * TILE_PX, tilesH * TILE_PX);
          }
          for (let y = 0; y <= tilesH; y += 1) {
            ctx.moveTo(0, y * TILE_PX);
            ctx.lineTo(tilesW * TILE_PX, y * TILE_PX);
          }
          ctx.stroke();
        }

        // Sector reference lines every 16 tiles
        ctx.strokeStyle = "rgba(34, 211, 238, 0.13)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        for (let lx = 0; lx <= tilesW; lx += 1) {
          const gx = startX + lx;
          if (gx > 0 && gx < worldWidth && gx % 16 === 0) {
            ctx.moveTo(lx * TILE_PX, 0);
            ctx.lineTo(lx * TILE_PX, tilesH * TILE_PX);
          }
        }
        for (let ly = 0; ly <= tilesH; ly += 1) {
          const gy = startY + ly;
          if (gy > 0 && gy < worldHeight && gy % 16 === 0) {
            ctx.moveTo(0, ly * TILE_PX);
            ctx.lineTo(tilesW * TILE_PX, ly * TILE_PX);
          }
        }
        ctx.stroke();

        // Equator line if it intersects this chunk
        const eqTileY = worldHeight / 2;
        if (eqTileY >= startY && eqTileY <= startY + tilesH) {
          const localEqY = (eqTileY - startY) * TILE_PX;
          ctx.save();
          ctx.strokeStyle = "rgba(34, 211, 238, 0.34)";
          ctx.setLineDash([6, 4]);
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(0, localEqY);
          ctx.lineTo(tilesW * TILE_PX, localEqY);
          ctx.stroke();
          ctx.restore();
        }

        built.push({ cx, cy, startX, startY, tilesW, tilesH, canvas: offscreen });
      }
    }

    chunksRef.current = built;
  }, [is3d, world, tiles, tileGrid, getTileAt, layer, cartoStyle, showGrid, showResourceNodes, densityMap, threatGrid, worldWidth, worldHeight]);

  // High-performance batched Canvas rendering (scales cleanly to 5,000+ living souls)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(viewportSize.width * dpr);
    canvas.height = Math.floor(viewportSize.height * dpr);
    canvas.style.width = `${viewportSize.width}px`;
    canvas.style.height = `${viewportSize.height}px`;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#060A10";
    ctx.fillRect(0, 0, viewportSize.width, viewportSize.height);

    ctx.fillStyle = "rgba(56, 189, 248, 0.08)";
    const spacing = 28;
    for (let y = spacing; y < viewportSize.height; y += spacing) {
      for (let x = spacing; x < viewportSize.width; x += spacing) {
        ctx.fillRect(x, y, 1, 1);
      }
    }

    const chunks = chunksRef.current;
    if (!world || chunks.length === 0) return;

    // Visible world-coordinate frustum for culling chunks & markers on 128x128 / 256x256 maps
    const viewMinX = -camera.x / camera.zoom - TILE_PX * 2;
    const viewMinY = -camera.y / camera.zoom - TILE_PX * 2;
    const viewMaxX = (viewportSize.width - camera.x) / camera.zoom + TILE_PX * 2;
    const viewMaxY = (viewportSize.height - camera.y) / camera.zoom + TILE_PX * 2;
    const isMacroLod = camera.zoom < 0.52;
    const isRich = cartoStyle === "rich";

    ctx.save();
    ctx.translate(camera.x, camera.y);
    ctx.scale(camera.zoom, camera.zoom);
    ctx.imageSmoothingEnabled = camera.zoom < 1.5;

    ctx.shadowColor = layer === "mana" ? "rgba(167, 139, 250, 0.3)" : "rgba(34, 211, 238, 0.22)";
    ctx.shadowBlur = 14;
    for (const chunk of chunks) {
      const cx0 = chunk.startX * TILE_PX;
      const cy0 = chunk.startY * TILE_PX;
      const cw = chunk.tilesW * TILE_PX;
      const ch = chunk.tilesH * TILE_PX;
      if (cx0 + cw < viewMinX || cy0 + ch < viewMinY || cx0 > viewMaxX || cy0 > viewMaxY) {
        continue;
      }
      ctx.drawImage(chunk.canvas, cx0, cy0);
    }
    ctx.shadowBlur = 0;

    ctx.strokeStyle = layer === "mana" ? "rgba(167, 139, 250, 0.55)" : "rgba(34, 211, 238, 0.45)";
    ctx.lineWidth = Math.max(1 / camera.zoom, 0.8);
    ctx.strokeRect(0, 0, mapPixelWidth, mapPixelHeight);

    if (buildTool) {
      ctx.fillStyle = "rgba(107, 227, 138, 0.35)";
      for (const [x, y] of buildTool.highlight) ctx.fillRect(x * TILE_PX + 1, y * TILE_PX + 1, TILE_PX - 2, TILE_PX - 2);
      for (const [x, y, ok] of buildTool.line ?? []) {
        ctx.fillStyle = ok ? "rgba(255, 216, 77, 0.85)" : "rgba(255, 90, 78, 0.6)";
        ctx.fillRect(x * TILE_PX + 2, y * TILE_PX + 2, TILE_PX - 4, TILE_PX - 4);
      }
      if (hoveredTile) {
        ctx.fillStyle = buildTool.canPlace(hoveredTile.x, hoveredTile.y) ? "rgba(107, 227, 138, 0.8)" : "rgba(255, 90, 78, 0.75)";
        ctx.fillRect(hoveredTile.x * TILE_PX + 2, hoveredTile.y * TILE_PX + 2, TILE_PX - 4, TILE_PX - 4);
      }
    }
    if (selectedBuilding) {
      ctx.strokeStyle = "#FFD84D";
      ctx.lineWidth = Math.max(2 / camera.zoom, 1.4);
      ctx.strokeRect(selectedBuilding.x * TILE_PX, selectedBuilding.y * TILE_PX, TILE_PX, TILE_PX);
    }

    if (hoveredTile) {
      const hx = hoveredTile.x * TILE_PX;
      const hy = hoveredTile.y * TILE_PX;
      ctx.strokeStyle = "rgba(226, 232, 240, 0.85)";
      ctx.lineWidth = Math.max(1.2 / camera.zoom, 0.9);
      ctx.strokeRect(hx + 0.5, hy + 0.5, TILE_PX - 1, TILE_PX - 1);
    }

    if (selectedTile) {
      const sx = selectedTile.x * TILE_PX;
      const sy = selectedTile.y * TILE_PX;
      ctx.strokeStyle = "#22D3EE";
      ctx.lineWidth = Math.max(2 / camera.zoom, 1.4);
      ctx.strokeRect(sx, sy, TILE_PX, TILE_PX);
      ctx.fillStyle = "rgba(34, 211, 238, 0.18)";
      ctx.fillRect(sx, sy, TILE_PX, TILE_PX);
    }

    // Territorial influence layers with crisp outer-perimeter borders in Rich mode
    if ((layer === "territory" || layer === "settlements") && territoryCells.length > 0) {
      const alphaScale = layer === "territory" ? 1.0 : 0.45;
      const politicalOwnerByCoord = isRich ? new Map<number, string>() : null;
      if (politicalOwnerByCoord) {
        for (const cell of territoryCells) {
          if (cell.layer === "political") {
            politicalOwnerByCoord.set(cell.y * worldWidth + cell.x, cell.color);
          }
        }
      }
      for (const cell of territoryCells) {
        const tx = cell.x * TILE_PX;
        const ty = cell.y * TILE_PX;
        if (tx + TILE_PX < viewMinX || ty + TILE_PX < viewMinY || tx > viewMaxX || ty > viewMaxY) {
          continue;
        }
        if (cell.layer === "overlap") {
          ctx.fillStyle = `rgba(245, 158, 11, ${0.34 * alphaScale})`;
          ctx.fillRect(tx, ty, TILE_PX, TILE_PX);
          ctx.strokeStyle = `rgba(251, 191, 36, ${0.7 * alphaScale})`;
          ctx.lineWidth = 0.7;
          ctx.beginPath();
          ctx.moveTo(tx + 2, ty + TILE_PX - 2);
          ctx.lineTo(tx + TILE_PX - 2, ty + 2);
          ctx.stroke();
        } else {
          ctx.save();
          ctx.globalAlpha =
            (cell.layer === "political" ? 0.30 : cell.layer === "community" ? 0.20 : 0.12) *
            alphaScale;
          ctx.fillStyle = cell.color;
          ctx.fillRect(tx, ty, TILE_PX, TILE_PX);
          ctx.restore();
          if (cell.layer === "political" && politicalOwnerByCoord) {
            // Outer-perimeter border only where adjacent tile has different owner
            ctx.save();
            ctx.globalAlpha = layer === "territory" ? 0.85 : 0.55;
            ctx.strokeStyle = cell.color;
            ctx.lineWidth = Math.max(1.6 / camera.zoom, 1.3);
            ctx.beginPath();
            if (politicalOwnerByCoord.get((cell.y - 1) * worldWidth + cell.x) !== cell.color) {
              ctx.moveTo(tx, ty + 0.5);
              ctx.lineTo(tx + TILE_PX, ty + 0.5);
            }
            if (politicalOwnerByCoord.get((cell.y + 1) * worldWidth + cell.x) !== cell.color) {
              ctx.moveTo(tx, ty + TILE_PX - 0.5);
              ctx.lineTo(tx + TILE_PX, ty + TILE_PX - 0.5);
            }
            if (politicalOwnerByCoord.get(cell.y * worldWidth + (cell.x - 1)) !== cell.color) {
              ctx.moveTo(tx + 0.5, ty);
              ctx.lineTo(tx + 0.5, ty + TILE_PX);
            }
            if (politicalOwnerByCoord.get(cell.y * worldWidth + (cell.x + 1)) !== cell.color) {
              ctx.moveTo(tx + TILE_PX - 0.5, ty);
              ctx.lineTo(tx + TILE_PX - 0.5, ty + TILE_PX);
            }
            ctx.stroke();
            ctx.restore();
          } else if (cell.layer === "political" && layer === "territory") {
            ctx.save();
            ctx.globalAlpha = 0.45;
            ctx.strokeStyle = cell.color;
            ctx.lineWidth = 0.6;
            ctx.strokeRect(tx + 0.3, ty + 0.3, TILE_PX - 0.6, TILE_PX - 0.6);
            ctx.restore();
          }
        }
      }
    }

    // Infrastructure markers (buildings & farms) — suppressed at macro orbit LOD for clean readability
    if (showInfra && !isMacroLod && (buildings.length > 0 || farms.length > 0)) {
      for (const f of farms) {
        const fx = f.x * TILE_PX + 2;
        const fy = f.y * TILE_PX + 2;
        if (fx + TILE_PX < viewMinX || fy + TILE_PX < viewMinY || fx > viewMaxX || fy > viewMaxY) continue;
        ctx.fillStyle = CROP_STATE_COLORS[f.crop_state] ?? "#22C55E";
        ctx.globalAlpha = 0.75;
        ctx.fillRect(fx, fy, TILE_PX - 4, TILE_PX - 4);
        ctx.globalAlpha = 1.0;
        ctx.strokeStyle = "rgba(6, 10, 16, 0.85)";
        ctx.lineWidth = 0.8;
        ctx.strokeRect(fx, fy, TILE_PX - 4, TILE_PX - 4);
      }
      for (const b of buildings) {
        if (b.status === "abandoned" || b.building_type === "farm_plot") continue;
        if (b.building_type === "palisade" || b.building_type === "stone_wall") {
          // Walls fill their tile so a line of them reads as one.
          ctx.fillStyle = b.status === "under_construction" ? "#F59E0B" : b.building_type === "palisade" ? "#8A5F38" : "#A9A49A";
          ctx.fillRect(b.x * TILE_PX + 1, b.y * TILE_PX + 1, TILE_PX - 2, TILE_PX - 2);
          continue;
        }
        const bx = b.x * TILE_PX + 4;
        const by = b.y * TILE_PX + 4;
        if (bx + TILE_PX < viewMinX || by + TILE_PX < viewMinY || bx > viewMaxX || by > viewMaxY) continue;
        ctx.fillStyle =
          b.status === "under_construction"
            ? "#F59E0B"
            : b.status === "damaged"
            ? "#EF4444"
            : b.building_type === "marketplace"
            ? "#FBBF24"
            : b.building_type === "smeltery" || b.building_type === "smithy"
            ? "#F97316"
            : b.building_type === "watchtower" || ["barracks", "stable", "harbour"].includes(b.building_type) || b.building_type === "gate"
            ? "#C8453B"
            : "#CBD5E1";
        ctx.fillRect(bx, by, 7, 7);
        ctx.strokeStyle = "#060A10";
        ctx.lineWidth = 0.8;
        ctx.strokeRect(bx, by, 7, 7);
      }
    }

    // Phase E (v1.1): Physically Constructed Dirt & Stone Roads
    if (
      (layer === "biome" || layer === "settlements" || layer === "trade" || layer === "territory") &&
      roads.length > 0
    ) {
      ctx.save();
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      for (const rd of roads) {
        if (rd.status === "abandoned" || !rd.tiles || rd.tiles.length < 2) continue;
        const isStone = rd.road_type === "stone_road";
        const isBuilding = rd.status === "under_construction";
        ctx.beginPath();
        ctx.moveTo((rd.tiles[0][0] + 0.5) * TILE_PX, (rd.tiles[0][1] + 0.5) * TILE_PX);
        for (let i = 1; i < rd.tiles.length; i += 1) {
          ctx.lineTo((rd.tiles[i][0] + 0.5) * TILE_PX, (rd.tiles[i][1] + 0.5) * TILE_PX);
        }
        // Dark roadbed casing for legibility
        ctx.strokeStyle = "rgba(12, 16, 24, 0.72)";
        ctx.lineWidth = isStone ? 5.2 : 4.0;
        ctx.setLineDash(isBuilding ? [4, 4] : []);
        ctx.stroke();

        // Surface stroke (dressed slate-stone vs warm packed-earth dirt)
        ctx.strokeStyle = isStone
          ? rd.status === "damaged"
            ? "#94A3B8"
            : "#CBD5E1"
          : rd.status === "damaged"
          ? "#8B6B4A"
          : "#B98B5A";
        ctx.lineWidth = isStone ? 3.0 : 2.2;
        ctx.stroke();
      }
      ctx.restore();
    }

    // Phase E (v1.1): Active Faction Conflict Frontier Halos
    if (conflicts.length > 0) {
      const warringPolities = new Set<string>();
      for (const cf of conflicts) {
        if (cf.status !== "active") continue;
        warringPolities.add(cf.polity_a_id);
        warringPolities.add(cf.polity_b_id);
        for (const a of cf.ally_a_ids) warringPolities.add(a);
        for (const b of cf.ally_b_ids) warringPolities.add(b);
      }
      if (warringPolities.size > 0) {
        ctx.save();
        for (const s of settlements) {
          if (s.status === "abandoned" || !s.polity_id || !warringPolities.has(s.polity_id)) continue;
          const cx = (s.x + 0.5) * TILE_PX;
          const cy = (s.y + 0.5) * TILE_PX;
          ctx.beginPath();
          ctx.arc(cx, cy, TILE_PX * 1.45, 0, Math.PI * 2);
          ctx.strokeStyle = "rgba(244, 63, 94, 0.85)";
          ctx.lineWidth = 2.0;
          ctx.setLineDash([4, 3]);
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    // v0.6 / v1.0 Trade Routes & Styled Roads
    if (
      (layer === "trade" || (showInfra && (layer === "settlements" || (isRich && layer === "biome")))) &&
      tradeRoutes.length > 0
    ) {
      ctx.save();
      for (const r of tradeRoutes) {
        const x1 = (r.ax + 0.5) * TILE_PX;
        const y1 = (r.ay + 0.5) * TILE_PX;
        const x2 = (r.bx + 0.5) * TILE_PX;
        const y2 = (r.by + 0.5) * TILE_PX;
        const mx = (x1 + x2) / 2;
        const my = (y1 + y2) / 2 - Math.min(24, r.distance * 0.7);
        const roadWidth = Math.min(3.4, 1.2 + Math.log2(Math.max(1, r.trips_completed)) * 0.6);
        if (isRich) {
          // Subtle dark road-bed underlay for clean legibility over biomes
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.quadraticCurveTo(mx, my, x2, y2);
          ctx.strokeStyle = "rgba(6, 10, 16, 0.55)";
          ctx.lineWidth = roadWidth + 2.0;
          ctx.setLineDash([]);
          ctx.stroke();
        }
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.quadraticCurveTo(mx, my, x2, y2);
        const dimForBiome = layer === "biome" ? 0.48 : 1.0;
        ctx.strokeStyle = r.agreement_active
          ? `rgba(251, 191, 36, ${0.88 * dimForBiome})`
          : `rgba(34, 211, 238, ${0.68 * dimForBiome})`;
        ctx.lineWidth = roadWidth;
        ctx.setLineDash(r.agreement_active ? [] : [4, 3]);
        ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.restore();
    }

    if ((layer === "trade" || showInfra) && caravans.length > 0) {
      ctx.save();
      for (const cv of caravans) {
        if (cv.status !== "outbound" && cv.status !== "returning") continue;
        const cx = (cv.x + 0.5) * TILE_PX;
        const cy = (cv.y + 0.5) * TILE_PX;
        ctx.fillStyle = cv.status === "outbound" ? "#FBBF24" : "#38BDF8";
        ctx.strokeStyle = "#060A10";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(cx, cy - 5.2);
        ctx.lineTo(cx + 5.2, cy);
        ctx.lineTo(cx, cy + 5.2);
        ctx.lineTo(cx - 5.2, cy);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
      ctx.restore();
    }

    // Batched marker drawing grouped by species color
    if (showCitizens && markers.length > 0) {
      const tileOffsets = new Int16Array(worldWidth * worldHeight);
      const byColor = new Map<string, Array<[number, number, number]>>();
      const otherworldPositions: Array<[number, number]> = [];
      let selectedPos: [number, number, string] | null = null;
      const denseMode = markers.length > 1000 && camera.zoom < 1.25;

      for (const m of markers) {
        const id = m[0];
        const mx = m[1];
        const my = m[2];
        const spId = m[3];
        const stage = m[4];
        const originKind = m[6];
        const baseCx = (mx + 0.5) * TILE_PX;
        const baseCy = (my + 0.5) * TILE_PX;
        if (baseCx < viewMinX || baseCy < viewMinY || baseCx > viewMaxX || baseCy > viewMaxY) {
          continue;
        }
        // At macro continental zoom, draw only Otherworlders & selected citizen for crisp overview
        if (isMacroLod && id !== selectedCitizenId && (!originKind || originKind === "native")) {
          continue;
        }

        const tIdx = my * worldWidth + mx;
        const stackIdx = tileOffsets[tIdx];
        tileOffsets[tIdx] = stackIdx + 1;

        const ox = stackIdx === 0 ? 0 : ((stackIdx % 3) - 1) * 3.4;
        const oy = stackIdx === 0 ? 0 : ((Math.floor(stackIdx / 3) % 3) - 1) * 3.4;
        const cx = baseCx + ox;
        const cy = baseCy + oy;
        const color = speciesMap[spId]?.color ?? "#A78BFA";

        if (originKind && originKind !== "native") {
          otherworldPositions.push([cx, cy]);
        }

        if (id === selectedCitizenId) {
          selectedPos = [cx, cy, color];
          continue;
        }
        const radius = stage === "infancy" || stage === "childhood" ? 2.4 : denseMode ? 2.8 : 3.4;
        let bucket = byColor.get(color);
        if (!bucket) {
          bucket = [];
          byColor.set(color, bucket);
        }
        bucket.push([cx, cy, radius]);
      }

      if (denseMode) {
        for (const [color, pts] of byColor) {
          ctx.fillStyle = color;
          for (const [cx, cy, r] of pts) {
            ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
          }
        }
      } else {
        ctx.lineWidth = Math.max(1.1 / camera.zoom, 0.9);
        ctx.strokeStyle = "#070B11";
        for (const [color, pts] of byColor) {
          ctx.fillStyle = color;
          ctx.beginPath();
          for (const [cx, cy, r] of pts) {
            ctx.moveTo(cx + r, cy);
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
          }
          ctx.fill();
          ctx.stroke();
        }
      }

      if (otherworldPositions.length > 0) {
        ctx.save();
        ctx.strokeStyle = "#C084FC";
        ctx.lineWidth = Math.max(1.6 / camera.zoom, 1.2);
        for (const [cx, cy] of otherworldPositions) {
          ctx.beginPath();
          ctx.moveTo(cx, cy - 7.5);
          ctx.lineTo(cx + 7.5, cy);
          ctx.lineTo(cx, cy + 7.5);
          ctx.lineTo(cx - 7.5, cy);
          ctx.closePath();
          ctx.stroke();
        }
        ctx.restore();
      }

      if (selectedPos) {
        const [cx, cy, color] = selectedPos;
        ctx.beginPath();
        ctx.arc(cx, cy, 5.2, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
        ctx.lineWidth = Math.max(1.5 / camera.zoom, 1.2);
        ctx.strokeStyle = "#FFFFFF";
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(cx, cy, 9.8, 0, Math.PI * 2);
        ctx.strokeStyle = "#FBBF24";
        ctx.lineWidth = Math.max(1.8 / camera.zoom, 1.3);
        ctx.stroke();
      }
    }

    // v0.8 Legends Overlays: Wildlife, Monsters, Parties, Active Disasters & Discovered Celestial Labyrinth
    if (disasters.length > 0) {
      for (const d of disasters) {
        if (d.status !== "active") continue;
        const dx = (d.x + 0.5) * TILE_PX;
        const dy = (d.y + 0.5) * TILE_PX;
        const rPx = Math.max(1.5, d.radius) * TILE_PX;
        ctx.save();
        ctx.beginPath();
        ctx.arc(dx, dy, rPx, 0, Math.PI * 2);
        ctx.fillStyle = d.disaster_type === "leyline_mana_surge" ? "rgba(192, 132, 252, 0.14)" : "rgba(245, 158, 11, 0.14)";
        ctx.fill();
        ctx.setLineDash([4, 3]);
        ctx.strokeStyle = d.disaster_type === "leyline_mana_surge" ? "#C084FC" : "#F59E0B";
        ctx.lineWidth = Math.max(1.2 / camera.zoom, 1.0);
        ctx.stroke();
        ctx.restore();
      }
    }

    if (wildlifeMarkers.length > 0 && (layer === "threat" || layer === "biome" || layer === "resources")) {
      for (const wl of wildlifeMarkers) {
        const wx = (wl[1] + 0.5) * TILE_PX;
        const wy = (wl[2] + 0.5) * TILE_PX;
        ctx.fillStyle = wl[6] || "#a3e635";
        ctx.fillRect(wx - 2.2, wy - 2.2, 4.4, 4.4);
      }
    }

    if (monsterMarkers.length > 0) {
      for (const mon of monsterMarkers) {
        const mx = (mon[1] + 0.5) * TILE_PX;
        const my = (mon[2] + 0.5) * TILE_PX;
        ctx.save();
        ctx.fillStyle = mon[6] || "#f43f5e";
        ctx.strokeStyle = "#060A10";
        ctx.lineWidth = Math.max(1.2 / camera.zoom, 0.9);
        ctx.beginPath();
        ctx.moveTo(mx, my - 5.2);
        ctx.lineTo(mx + 4.8, my);
        ctx.lineTo(mx, my + 5.2);
        ctx.lineTo(mx - 4.8, my);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    }

    for (const [x0, y0, x1, y1] of towerShots) {
      ctx.strokeStyle = "#FFD84D";
      ctx.lineWidth = Math.max(1.4 / camera.zoom, 1);
      ctx.beginPath();
      ctx.moveTo((x0 + 0.5) * TILE_PX, (y0 + 0.5) * TILE_PX);
      ctx.lineTo((x1 + 0.5) * TILE_PX, (y1 + 0.5) * TILE_PX);
      ctx.stroke();
    }
    for (const a of armies) {
      const px = (a.x + 0.5) * TILE_PX;
      const py = (a.y + 0.5) * TILE_PX;
      ctx.save();
      ctx.beginPath();
      ctx.arc(px, py, 7.5, 0, Math.PI * 2);
      ctx.fillStyle = a.side === "raiders" || a.foe ? "#8C1D18" : a.ai ? "#5E6673" : "#2F6DB5";
      ctx.fill();
      ctx.strokeStyle = a.id === selectedArmyId ? "#FFD84D" : "#F8FAFC";
      ctx.lineWidth = a.id === selectedArmyId ? 2.4 : 1.2;
      ctx.stroke();
      ctx.fillStyle = "#FFFFFF";
      ctx.font = "bold 8px sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(String(a.count), px, py + 0.5);
      ctx.restore();
    }

    if (partyMarkers.length > 0) {
      for (const pt of partyMarkers) {
        const px = (pt[1] + 0.5) * TILE_PX;
        const py = (pt[2] + 0.5) * TILE_PX;
        ctx.save();
        ctx.fillStyle = "#22D3EE";
        ctx.strokeStyle = "#060A10";
        ctx.lineWidth = Math.max(1.3 / camera.zoom, 1.0);
        ctx.beginPath();
        ctx.moveTo(px, py - 6.0);
        ctx.lineTo(px + 5.0, py + 4.2);
        ctx.lineTo(px - 5.0, py + 4.2);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    }

    if (labyrinthMarker) {
      const lx = (labyrinthMarker[1] + 0.5) * TILE_PX;
      const ly = (labyrinthMarker[2] + 0.5) * TILE_PX;
      ctx.save();
      ctx.beginPath();
      ctx.arc(lx, ly, 9.5, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(15, 10, 35, 0.9)";
      ctx.fill();
      ctx.strokeStyle = "#F59E0B";
      ctx.lineWidth = Math.max(1.8 / camera.zoom, 1.3);
      ctx.stroke();
      ctx.fillStyle = "#C084FC";
      ctx.beginPath();
      for (let i = 0; i < 8; i++) {
        const a = (i * Math.PI) / 4 - Math.PI / 2;
        const r = i % 2 === 0 ? 6.2 : 2.8;
        const sx = lx + Math.cos(a) * r;
        const sy = ly + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(sx, sy);
        else ctx.lineTo(sx, sy);
      }
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }

    // v0.9 Overlays: Sanctuary Wards & KI-029 Unclaimed Fallen Expedition Estates
    if (sanctuaryWards.length > 0) {
      for (const w of sanctuaryWards) {
        const wx = (w.x + 0.5) * TILE_PX;
        const wy = (w.y + 0.5) * TILE_PX;
        const rPx = Math.max(1.5, w.radius) * TILE_PX;
        ctx.save();
        ctx.beginPath();
        ctx.arc(wx, wy, rPx, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(56, 189, 248, 0.10)";
        ctx.fill();
        ctx.setLineDash([5, 3]);
        ctx.strokeStyle = "#38BDF8";
        ctx.lineWidth = Math.max(1.4 / camera.zoom, 1.0);
        ctx.stroke();
        ctx.restore();
      }
    }

    if (unclaimedEstateMarkers.length > 0) {
      for (const est of unclaimedEstateMarkers) {
        const ex = (est[1] + 0.5) * TILE_PX;
        const ey = (est[2] + 0.5) * TILE_PX;
        ctx.save();
        ctx.fillStyle = "#F59E0B";
        ctx.strokeStyle = "#060A10";
        ctx.lineWidth = Math.max(1.1 / camera.zoom, 0.9);
        ctx.beginPath();
        ctx.moveTo(ex, ey - 4.4);
        ctx.lineTo(ex + 4.4, ey);
        ctx.lineTo(ex, ey + 4.4);
        ctx.lineTo(ex - 4.4, ey);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    }

    // Settlement markers & zoom-dependent LOD labels with AABB collision decluttering
    if (settlements.length > 0) {
      const showLabels = camera.zoom >= 0.72 || layer === "settlements" || layer === "territory";
      const visibleSetts = settlements
        .filter((s) => {
          const sx = (s.x + 0.5) * TILE_PX;
          const sy = (s.y + 0.5) * TILE_PX;
          if (sx < viewMinX - 40 || sy < viewMinY - 40 || sx > viewMaxX + 40 || sy > viewMaxY + 40) {
            return false;
          }
          const isSel = s.id === selectedSettlementId;
          if (isMacroLod && !isSel && !s.is_capital && s.status === "abandoned") return false;
          return true;
        })
        .sort((a, b) => {
          const aSel = a.id === selectedSettlementId ? 1 : 0;
          const bSel = b.id === selectedSettlementId ? 1 : 0;
          if (aSel !== bSel) return bSel - aSel;
          const aCap = a.is_capital && a.status !== "abandoned" ? 1 : 0;
          const bCap = b.is_capital && b.status !== "abandoned" ? 1 : 0;
          if (aCap !== bCap) return bCap - aCap;
          const aAct = a.status !== "abandoned" ? 1 : 0;
          const bAct = b.status !== "abandoned" ? 1 : 0;
          if (aAct !== bAct) return bAct - aAct;
          return b.resident_count - a.resident_count;
        });

      const placedBoxes: Array<[number, number, number, number]> = [];
      for (const s of visibleSetts) {
        const sx = (s.x + 0.5) * TILE_PX;
        const sy = (s.y + 0.5) * TILE_PX;
        const isSel = s.id === selectedSettlementId;
        drawSettlementIcon(ctx, s, sx, sy, isSel, camera.zoom);

        const labelAllowed =
          isSel ||
          (showLabels && (s.status !== "abandoned" || layer === "settlements")) ||
          (isMacroLod && (s.is_capital || s.tier === "city" || s.tier === "town"));
        if (labelAllowed) {
          const fontSize = Math.max(8, Math.min(12, 10 / Math.max(0.6, camera.zoom * 0.85)));
          ctx.font = `600 ${fontSize}px "Cascadia Mono", Consolas, monospace`;
          ctx.textAlign = "center";
          ctx.textBaseline = "top";
          const label = s.status === "abandoned" ? `${s.name} [Ruins]` : `${s.name} (${s.resident_count})`;
          const tw = ctx.measureText(label).width;
          const bx1 = sx - tw / 2 - 4;
          const by1 = sy + 8.5;
          const bx2 = sx + tw / 2 + 4;
          const by2 = by1 + fontSize + 4;
          const collides =
            !isSel &&
            placedBoxes.some(
              ([px1, py1, px2, py2]) => bx1 < px2 && bx2 > px1 && by1 < py2 && by2 > py1
            );
          if (!collides) {
            placedBoxes.push([bx1, by1, bx2, by2]);
            ctx.fillStyle = "rgba(6, 10, 16, 0.84)";
            ctx.fillRect(sx - tw / 2 - 3, sy + 9, tw + 6, fontSize + 3);
            ctx.fillStyle =
              s.status === "abandoned"
                ? "#94A3B8"
                : s.is_capital
                ? "#FDE047"
                : SETTLEMENT_TIER_COLORS[s.tier];
            ctx.fillText(label, sx, sy + 10.5);
          }
        }
      }
    }

    ctx.restore();

    if (onFpsSample && typeof performance !== "undefined") {
      fpsRef.current.frames += 1;
      const now = performance.now();
      const elapsed = now - fpsRef.current.lastTs;
      if (elapsed >= 1200) {
        const measured = Math.round((fpsRef.current.frames * 1000) / elapsed);
        fpsRef.current.frames = 0;
        fpsRef.current.lastTs = now;
        onFpsSample(measured);
      }
    }
  }, [
    world,
    tiles,
    markers,
    wildlifeMarkers,
    monsterMarkers,
    partyMarkers,
    armies,
    towerShots,
    selectedArmyId,
    labyrinthMarker,
    disasters,
    settlements,
    buildings,
    farms,
    polities,
    territoryCells,
    tradeRoutes,
    roads,
    conflicts,
    caravans,
    speciesMap,
    selectedCitizenId,
    selectedSettlementId,
    showCitizens,
    showInfra,
    camera,
    viewportSize,
    hoveredTile,
    selectedTile,
    buildTool,
    selectedBuilding,
    layer,
    cartoStyle,
    showGrid,
    showResourceNodes,
    mapPixelWidth,
    mapPixelHeight,
    worldWidth,
    worldHeight,
    sanctuaryWards,
    unclaimedEstateMarkers,
    is3d,
  ]);

  const screenToWorldCoords = (clientX: number, clientY: number) => {
    const canvas = canvasRef.current;
    if (!canvas || !world) return null;
    const rect = canvas.getBoundingClientRect();
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    const wx = (sx - camera.x) / camera.zoom;
    const wy = (sy - camera.y) / camera.zoom;
    return { wx, wy, tx: Math.floor(wx / TILE_PX), ty: Math.floor(wy / TILE_PX) };
  };

  // Native non-passive wheel listener (resolves KI-015 passive listener console warning)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const onWheel = (event: WheelEvent) => {
      if (!world) return;
      event.preventDefault();
      userInteractedRef.current = true;
      const rect = canvas.getBoundingClientRect();
      const pointerX = event.clientX - rect.left;
      const pointerY = event.clientY - rect.top;
      const factor = event.deltaY < 0 ? 1.14 : 0.88;
      setCamera((prev) => {
        const nextZoom = Math.max(minAllowedZoom, Math.min(4.5, prev.zoom * factor));
        const worldX = (pointerX - prev.x) / prev.zoom;
        const worldY = (pointerY - prev.y) / prev.zoom;
        return {
          zoom: nextZoom,
          x: pointerX - worldX * nextZoom,
          y: pointerY - worldY * nextZoom,
        };
      });
    };
    canvas.addEventListener("wheel", onWheel, { passive: false });
    return () => canvas.removeEventListener("wheel", onWheel);
  }, [world, minAllowedZoom, is3d]);

  const mapSearchMatches = useMemo(() => {
    const q = mapSearch.trim().toLowerCase();
    if (!q || !world) return [];
    const results: Array<{
      id: string;
      label: string;
      kind: string;
      x: number;
      y: number;
      settlementId?: string;
    }> = [];

    // Direct coordinate jump: "x,y" or "x y"
    const coordMatch = /^(\d+)\s*[,\s]\s*(\d+)$/.exec(q);
    if (coordMatch) {
      const cx = Number(coordMatch[1]);
      const cy = Number(coordMatch[2]);
      if (cx >= 0 && cy >= 0 && cx < world.width && cy < world.height) {
        results.push({ id: `coord-${cx}-${cy}`, label: `Sector (${cx}, ${cy})`, kind: "TILE", x: cx, y: cy });
      }
    }

    for (const s of settlements) {
      if (s.name.toLowerCase().includes(q) || s.tier.toLowerCase().includes(q)) {
        results.push({
          id: `sett-${s.id}`,
          label: `${s.name} (${s.tier})`,
          kind: s.is_capital ? "CAPITAL" : "SETTLEMENT",
          x: s.x,
          y: s.y,
          settlementId: s.id,
        });
      }
    }
    if (labyrinthMarker && ("labyrinth".includes(q) || "celestial".includes(q) || "dungeon".includes(q))) {
      results.push({
        id: "labyrinth",
        label: "The Celestial Labyrinth",
        kind: "DUNGEON",
        x: labyrinthMarker[1],
        y: labyrinthMarker[2],
      });
    }
    for (const d of disasters) {
      if (d.status === "active" && d.name.toLowerCase().includes(q)) {
        results.push({
          id: `dis-${d.id}`,
          label: d.name,
          kind: "DISASTER",
          x: d.x,
          y: d.y,
        });
      }
    }
    return results.slice(0, 8);
  }, [mapSearch, world, settlements, labyrinthMarker, disasters]);

  const handleMouseDown = (event: React.MouseEvent<HTMLCanvasElement>) => {
    if (event.button !== 0 || !world) return;
    dragRef.current = {
      active: true,
      moved: false,
      startX: event.clientX,
      startY: event.clientY,
      originCamX: camera.x,
      originCamY: camera.y,
    };
  };

  const handleMouseMove = (event: React.MouseEvent<HTMLCanvasElement>) => {
    if (!world) return;
    if (dragRef.current.active) {
      const dx = event.clientX - dragRef.current.startX;
      const dy = event.clientY - dragRef.current.startY;
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
        dragRef.current.moved = true;
        userInteractedRef.current = true;
      }
      setCamera((prev) => ({
        ...prev,
        x: dragRef.current.originCamX + dx,
        y: dragRef.current.originCamY + dy,
      }));
      return;
    }

    const pos = screenToWorldCoords(event.clientX, event.clientY);
    if (!pos || pos.tx < 0 || pos.ty < 0 || pos.tx >= world.width || pos.ty >= world.height) {
      setHoveredCoord(null);
      return;
    }
    setHoveredCoord({ x: pos.tx, y: pos.ty });
  };

  /** Offers a map click to the city builder first. Returns true when it used the click. */
  const offerToBuilder = (x: number, y: number, keepTool: boolean) => builder.active && builder.clickTile(x, y, keepTool);

  const handleMouseUp = (event: React.MouseEvent<HTMLCanvasElement>) => {
    if (!dragRef.current.active) return;
    const wasDrag = dragRef.current.moved;
    dragRef.current.active = false;
    if (wasDrag || !world) return;

    const pos = screenToWorldCoords(event.clientX, event.clientY);
    if (!pos || pos.tx < 0 || pos.ty < 0 || pos.tx >= world.width || pos.ty >= world.height) return;

    if (offerToBuilder(pos.tx, pos.ty, event.shiftKey)) return;

    // Prioritize clicking on a Settlement marker
    if (settlements.length > 0) {
      const hitSett = settlements.find((s) => {
        const cx = (s.x + 0.5) * TILE_PX;
        const cy = (s.y + 0.5) * TILE_PX;
        return Math.hypot(pos.wx - cx, pos.wy - cy) <= 11.0;
      });
      if (hitSett) {
        onSelectSettlementId(hitSett.id);
        return;
      }
    }

    if (showCitizens && markers.length > 0) {
      const hit = markers.find((m) => {
        const cx = (m[1] + 0.5) * TILE_PX;
        const cy = (m[2] + 0.5) * TILE_PX;
        return Math.hypot(pos.wx - cx, pos.wy - cy) <= 9.0;
      });
      if (hit) {
        onSelectCitizenId(hit[0], { x: hit[1], y: hit[2] });
        return;
      }
    }

    const clickedTile = getTileAt(pos.tx, pos.ty);
    if (clickedTile) {
      onSelectTile(clickedTile);
    }
  };

  const handleRightClick3d = (hit: PickResult | null) => {
    if (!hit) return;
    const s = hit.kind === "settlement" ? settlements.find((it) => it.id === hit.id) : null;
    const at = hit.kind === "settlement" ? s : hit;
    if (at) builder.rightClick(at.x, at.y);
  };

  const handlePick3d = (hit: PickResult, keepTool: boolean) => {
    if (hit.kind === "army") {
      if (builder.active && builder.page === "army" && builder.armies.some((a) => a.id === hit.id)) builder.setSelectedArmyId(hit.id);
      else {
        const tile = getTileAt(hit.x, hit.y);
        if (tile) onSelectTile(tile);
      }
      return;
    }
    if (hit.kind !== "settlement" && offerToBuilder(hit.x, hit.y, keepTool)) return;
    if (hit.kind === "settlement") {
      // Clicking the open city again reaches the building on its centre tile.
      const s = builder.city;
      if (s && s.id === hit.id && offerToBuilder(s.x, s.y, false)) return;
      onSelectSettlementId(hit.id);
    } else if (hit.kind === "citizen") {
      onSelectCitizenId(hit.id, { x: hit.x, y: hit.y });
    } else {
      const tile = getTileAt(hit.x, hit.y);
      if (tile) onSelectTile(tile);
    }
  };

  const handleView3d = (zoom: number, bearingDeg: number) => {
    setZoom3d(Math.round(zoom * 10) / 10);
    // Written straight to the DOM: this runs every frame while rotating.
    compassRef.current?.style.setProperty("--bearing", `${bearingDeg.toFixed(1)}deg`);
  };

  const zoomBy = (factor: number) => {
    if (is3d) {
      map3dRef.current?.zoomBy(factor);
      return;
    }
    userInteractedRef.current = true;
    const cx = viewportSize.width / 2;
    const cy = viewportSize.height / 2;
    setCamera((prev) => {
      const nextZoom = Math.max(minAllowedZoom, Math.min(4.5, prev.zoom * factor));
      const wx = (cx - prev.x) / prev.zoom;
      const wy = (cy - prev.y) / prev.zoom;
      return {
        zoom: nextZoom,
        x: cx - wx * nextZoom,
        y: cy - wy * nextZoom,
      };
    });
  };

  const biomeSwatches = is3d ? BIOME_COLORS_3D : BIOME_COLORS;
  const toggles = [
    { label: "Souls", hint: "living citizens", icon: Users, on: showCitizens, set: setShowCitizens },
    { label: "Buildings", hint: "buildings, farms and caravans", icon: Building2, on: showInfra, set: setShowInfra },
    { label: "Resources", hint: "resource deposits", icon: Sparkles, on: showResourceNodes, set: setShowResourceNodes },
    { label: "Grid", hint: "tile gridlines", icon: Grid3x3, on: showGrid, set: setShowGrid },
  ];

  return (
    <div className={`viewport-shell ${is3d ? "is-3d" : ""}`} ref={containerRef}>
      {is3d ? (
        world && (
          <Suspense fallback={<div className="map3d-loading mono-value">RAISING TERRAIN…</div>}>
            <WorldMap3D
              ref={map3dRef}
              worldId={world.id}
              startAt={builder.active ? builder.city : null}
              follow={follow}
              width={worldWidth}
              height={worldHeight}
              viewport={viewportSize}
              tiles={tiles}
              layer={layer}
              densityMap={densityMap}
              threatGrid={threatGrid}
              settlements={settlements}
              buildings={buildings}
              farms={farms}
              roads={roads}
              tradeRoutes={tradeRoutes}
              territoryCells={territoryCells}
              conflicts={conflicts}
              disasters={disasters}
              sanctuaryWards={sanctuaryWards}
              markers={markers}
              speciesMap={speciesMap}
              wildlife={wildlifeMarkers}
              monsters={monsterMarkers}
              parties={partyMarkers}
              armies={armies}
              towerShots={towerShots}
              selectedArmyId={selectedArmyId}
              caravans={caravans}
              estates={unclaimedEstateMarkers}
              labyrinth={labyrinthMarker}
              showCitizens={showCitizens}
              showInfra={showInfra}
              showGrid={showGrid}
              showNodes={showResourceNodes}
              selectedTile={selectedTile}
              selectedCitizenId={builder.active ? null : selectedCitizenId}
              selectedSettlementId={selectedSettlementId}
              buildTool={builder.buildTool}
              selectedBuilding={builder.selectedBuilding}
              onRightClick={handleRightClick3d}
              onPick={handlePick3d}
              onHover={setHoveredCoord}
              onView={handleView3d}
              onFps={(fps) => onFpsSample?.(fps)}
              onUnavailable={() => setView3dFailed(true)}
            />
          </Suspense>
        )
      ) : (
        <canvas
          ref={canvasRef}
          className="world-canvas"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onContextMenu={(e) => {
            if (!builder.active) return;
            e.preventDefault();
            const pos = screenToWorldCoords(e.clientX, e.clientY);
            if (pos && getTileAt(pos.tx, pos.ty)) builder.rightClick(pos.tx, pos.ty);
          }}
          onMouseLeave={() => {
            dragRef.current.active = false;
            setHoveredCoord(null);
          }}
        />
      )}

      {!world && (
        <div className="viewport-empty-overlay">
          <Compass size={32} className="text-cyan" />
          <h3>AWAITING PLANETARY SUBSTRATE</h3>
          <p>
            Configure a seed in the World Genesis dock or restore an archived world from local SQLite storage.
          </p>
        </div>
      )}

      <div className="hud-top-bar">
        <div className="hud-top-group">
          <div className="hud-pill-group hud-layer-picker" ref={layerMenuRef}>
            <button
              type="button"
              className="hud-tab hud-layer-btn"
              onClick={() => setLayerMenuOpen((v) => !v)}
              disabled={!world}
              aria-expanded={layerMenuOpen}
              title="Choose what the map shows"
            >
              <Layers size={13} />
              <span>{LAYER_LABELS[layer]}</span>
              <ChevronDown size={12} />
            </button>
            {layerMenuOpen && (
              <div className="hud-layer-menu">
                {LAYER_GROUPS.map((group) => (
                  <div key={group.title} className="hud-layer-group">
                    <span className="micro-label">{group.title}</span>
                    {group.layers.map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        className={`hud-layer-item ${layer === opt.id ? "active" : ""}`}
                        aria-pressed={layer === opt.id}
                        onClick={() => {
                          setLayer(opt.id);
                          setLayerMenuOpen(false);
                        }}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="hud-pill-group">
            <button
              type="button"
              className={`hud-tab hud-build-btn ${builder.active ? "active" : ""}`}
              onClick={() => (builder.active ? builder.close() : builder.open())}
              disabled={!world}
              aria-pressed={builder.active}
              title="Build and manage cities (B)"
            >
              <Hammer size={13} />
              <span>Build</span>
            </button>
          </div>

          <div className="hud-pill-group">
            {toggles.map(({ label, hint, icon: Icon, on, set }) => (
              <button
                key={label}
                type="button"
                className={`hud-tab hud-toggle ${on ? "active" : ""}`}
                onClick={() => set((v) => !v)}
                disabled={!world}
                aria-pressed={on}
                aria-label={label}
                title={`${on ? "Hide" : "Show"} ${hint}`}
              >
                <Icon size={13} />
                <span className="hud-toggle-label">{label}</span>
              </button>
            ))}
          </div>

          {world && (
            <div className="hud-search-wrap">
              <Search size={12} className="text-cyan" />
              <input
                type="text"
                className="hud-search-input"
                value={mapSearch}
                onChange={(e) => {
                  setMapSearch(e.target.value);
                  setShowSearchResults(true);
                }}
                onFocus={() => setShowSearchResults(true)}
                onBlur={() => window.setTimeout(() => setShowSearchResults(false), 180)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && mapSearchMatches.length > 0) {
                    e.preventDefault();
                    const first = mapSearchMatches[0];
                    centerOnTile(first.x, first.y, 1.4);
                    if (first.settlementId) {
                      onSelectSettlementId(first.settlementId);
                    } else {
                      const t = getTileAt(first.x, first.y);
                      if (t) onSelectTile(t);
                    }
                    setMapSearch("");
                    setShowSearchResults(false);
                  }
                }}
                placeholder="Find a place or x,y"
                aria-label="Search map locations"
              />
              {showSearchResults && mapSearchMatches.length > 0 && (
                <div className="hud-search-dropdown">
                  {mapSearchMatches.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      className="hud-search-item"
                      onMouseDown={() => {
                        centerOnTile(item.x, item.y, 1.4);
                        if (item.settlementId) {
                          onSelectSettlementId(item.settlementId);
                        } else {
                          const t = getTileAt(item.x, item.y);
                          if (t) onSelectTile(t);
                        }
                        setMapSearch("");
                        setShowSearchResults(false);
                      }}
                    >
                      <span className="hud-search-kind">{item.kind}</span>
                      <span>{item.label}</span>
                      <span className="mono-value muted">
                        ({item.x},{item.y})
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="hud-top-group">
          {!is3d && (
            <div className="hud-pill-group">
              <button
                type="button"
                className={`hud-tab ${cartoStyle === "rich" ? "active" : ""}`}
                onClick={() => setCartoStyle((prev) => (prev === "rich" ? "classic" : "rich"))}
                disabled={!world}
                aria-pressed={cartoStyle === "rich"}
                title="Toggle illustrated relief (visual only)"
              >
                <Mountain size={12} />
                <span>Relief</span>
              </button>
            </div>
          )}
          <div className="hud-pill-group" role="group" aria-label="Map view">
            <button
              type="button"
              className={`hud-tab ${is3d ? "active" : ""}`}
              onClick={() => switchView("3d")}
              disabled={!world || view3dFailed}
              aria-pressed={is3d}
              title={view3dFailed ? "3D needs WebGL, which is not available on this PC" : "3D terrain view"}
            >
              <Box size={12} />
              <span>3D</span>
            </button>
            <button
              type="button"
              className={`hud-tab ${!is3d ? "active" : ""}`}
              onClick={() => switchView("2d")}
              disabled={!world}
              aria-pressed={!is3d}
              title="Flat 2D map"
            >
              <MapIcon size={12} />
              <span>2D</span>
            </button>
          </div>
        </div>
      </div>

      {world && (
        <div className="hud-nav" role="group" aria-label="Map camera">
          {is3d && (
            <button
              ref={compassRef}
              type="button"
              className="hud-compass"
              onClick={() => map3dRef.current?.faceNorth()}
              title="Face north"
            >
              <ImperialCompassRose />
              <Compass size={26} className="hud-compass-fallback" />
              <span className="hud-compass-n">N</span>
            </button>
          )}
          <div className="hud-pill-group hud-nav-stack">
            <button type="button" className="hud-icon-btn" onClick={() => zoomBy(1.3)} title="Zoom in">
              <Plus size={15} />
            </button>
            <span className="zoom-readout mono-value">{is3d ? `${zoom3d.toFixed(1)}×` : `${Math.round(camera.zoom * 100)}%`}</span>
            <button type="button" className="hud-icon-btn" onClick={() => zoomBy(1 / 1.3)} title="Zoom out">
              <Minus size={15} />
            </button>
            {is3d && (
              <>
                <span className="hud-nav-sep" />
                <button type="button" className="hud-icon-btn" onClick={() => map3dRef.current?.rotateBy(-Math.PI / 4)} title="Rotate left">
                  <RotateCcw size={14} />
                </button>
                <button type="button" className="hud-icon-btn" onClick={() => map3dRef.current?.rotateBy(Math.PI / 4)} title="Rotate right">
                  <RotateCw size={14} />
                </button>
                <button type="button" className="hud-icon-btn" onClick={() => map3dRef.current?.toggleTilt()} title="Switch between angled and top-down">
                  <Mountain size={14} />
                </button>
                <button
                  type="button"
                  className="hud-icon-btn"
                  onClick={onToggleSounds}
                  aria-pressed={worldSounds}
                  title={worldSounds ? "Turn world sounds off" : "Turn world sounds on"}
                >
                  {worldSounds ? <Volume2 size={14} /> : <VolumeX size={14} />}
                </button>
              </>
            )}
            <button
              type="button"
              className="hud-icon-btn hud-follow"
              onClick={onFollowSomeone}
              disabled={markers.length === 0}
              aria-pressed={followingCitizenId !== null}
              title={followingCitizenId ? "Stop following" : "Follow someone and watch their life"}
            >
              <Footprints size={14} />
            </button>
            <span className="hud-nav-sep" />
            <button
              type="button"
              className="hud-icon-btn"
              onClick={() => {
                map3dRef.current?.resetView();
                userInteractedRef.current = false;
                resetCamera(viewportSize.width, viewportSize.height);
              }}
              title="Show the whole map"
            >
              <LocateFixed size={14} />
            </button>
          </div>
        </div>
      )}

      {world && (
        <div className="hud-bottom-bar">
          <div className="legend-bar">
            {layer === "biome" &&
              (Object.keys(BIOME_COLORS) as Array<keyof typeof BIOME_COLORS>).map((b) => (
                <span key={b} className="legend-item">
                  <span className="swatch" style={{ backgroundColor: biomeSwatches[b] }} />
                  <span>{BIOME_LABELS[b]}</span>
                </span>
              ))}
            {layer === "settlements" && (
              <>
                {(["encampment", "hamlet", "village", "town", "city"] as const).map((tier) => (
                  <span key={tier} className="legend-item">
                    <span className="swatch" style={{ backgroundColor: SETTLEMENT_TIER_COLORS[tier] }} />
                    <span>{SETTLEMENT_TIER_LABELS[tier]}</span>
                  </span>
                ))}
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#FDE047" }} />
                  <span>Capital</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#64748B" }} />
                  <span>Ruins</span>
                </span>
              </>
            )}
            {layer === "territory" && (
              <>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "rgba(34, 211, 238, 0.7)" }} />
                  <span>Political</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "rgba(52, 211, 153, 0.45)" }} />
                  <span>Community</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "rgba(148, 163, 184, 0.35)" }} />
                  <span>Resource-Use</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#F59E0B" }} />
                  <span>Overlap</span>
                </span>
              </>
            )}
            {layer === "trade" && (
              <>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#FBBF24" }} />
                  <span>Treaty Road / Outbound Caravan</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#38BDF8" }} />
                  <span>Active Route / Returning Caravan</span>
                </span>
              </>
            )}
            {layer === "threat" && (
              <>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#F43F5E" }} />
                  <span>Monster Territory</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#22D3EE" }} />
                  <span>Adventurer Party</span>
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ backgroundColor: "#F59E0B" }} />
                  <span>Active Disaster / Unclaimed Estate</span>
                </span>
              </>
            )}
            {layer === "mana" && (
              <span className="legend-gradient">
                <span>LOW MANA</span>
                <span className="grad-bar grad-mana" />
                <span>HIGH MANA</span>
              </span>
            )}
            {layer === "density" && (
              <span className="legend-gradient">
                <span>EMPTY</span>
                <span className="grad-bar grad-density" />
                <span>DENSE SOULS</span>
              </span>
            )}
            {layer === "resources" &&
              (["fish", "grain", "clay", "timber", "forage", "stone", "minerals", "ore"] as const).map(
                (r) => (
                  <span key={r} className="legend-item">
                    <span className="swatch swatch-round" style={{ backgroundColor: RESOURCE_COLORS[r] }} />
                    <span>{RESOURCE_LABELS[r]}</span>
                  </span>
                )
              )}
            {layer === "temperature" && (
              <span className="legend-gradient">
                <span>FREEZE 0.0</span>
                <span className="grad-bar grad-temperature" />
                <span>HOT 1.0</span>
              </span>
            )}
            {layer === "aridity" && (
              <span className="legend-gradient">
                <span>WET 0.0</span>
                <span className="grad-bar grad-aridity" />
                <span>PARCHED 1.0</span>
              </span>
            )}
            {layer === "elevation" && (
              <span className="legend-gradient">
                <span>ABYSS 0.0</span>
                <span className="grad-bar grad-elevation" />
                <span>PEAK 1.0</span>
              </span>
            )}
            {layer === "moisture" && (
              <span className="legend-gradient">
                <span>ARID 0.0</span>
                <span className="grad-bar grad-moisture" />
                <span>SATURATED 1.0</span>
              </span>
            )}
          </div>

          <div className="cursor-bar mono-value">
            {hoveredTile ? (
              <>
                <span>
                  X:{String(hoveredTile.x).padStart(2, "0")} Y:{String(hoveredTile.y).padStart(2, "0")}
                </span>
                <span className="sep">|</span>
                <span className="text-cyan">{BIOME_LABELS[hoveredTile.biome].toUpperCase()}</span>
                <span className="sep">·</span>
                <span>{SEASONAL_CONDITION_LABELS[hoveredTile.seasonal_condition].toUpperCase()}</span>
                <span className="sep">|</span>
                <span className="text-violet">M:{Math.round(hoveredTile.mana_concentration * 100)}%</span>
                <span>T:{Math.round(hoveredTile.temperature * 100)}%</span>
              </>
            ) : (
              <span className="muted">{is3d ? "Drag to pan · Right-drag to rotate · Scroll to zoom" : "Drag to pan · Scroll to zoom"}</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
