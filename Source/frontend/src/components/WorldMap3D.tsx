import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState } from "react";
import { Ambience, parseVolumes } from "../audio/ambience";
import type { OverlayInput } from "../map3d/overlay";
import { MAP_QUALITIES, type MapQuality } from "../map3d/quality";
import { WorldScene, type BuildTool, type MarkerInput, type PickResult } from "../map3d/WorldScene";
import type { ArmyView, BuildingData, RoadSegmentData, TileData, TowerShot } from "../types/simulation";

export interface WorldMap3DHandle {
  zoomBy: (factor: number) => void;
  rotateBy: (radians: number) => void;
  faceNorth: () => void;
  toggleTilt: () => void;
  resetView: () => void;
  focusTile: (x: number, y: number, close?: boolean) => void;
}

interface WorldMap3DProps extends Omit<OverlayInput, "width" | "height">, Omit<MarkerInput, "layer" | "showInfra"> {
  worldId: string;
  width: number;
  height: number;
  viewport: { width: number; height: number };
  buildings: BuildingData[];
  roads: RoadSegmentData[];
  densityMap: Map<number, number>;
  threatGrid: number[] | null;
  selectedTile: TileData | null;
  selectedSettlementId: string | null;
  buildTool: BuildTool | null;
  armies: ArmyView[];
  towerShots: TowerShot[];
  selectedArmyId: string | null;
  /** Where to look when the scene first opens, instead of the whole world. */
  startAt: { x: number; y: number } | null;
  /** The person the camera travels with. */
  follow: { id: string; x: number; y: number } | null;
  selectedBuilding: { x: number; y: number } | null;
  onPick: (hit: PickResult, keepTool: boolean) => void;
  onRightClick: (hit: PickResult | null) => void;
  onHover: (tile: { x: number; y: number } | null) => void;
  onView: (zoom: number, bearingDeg: number) => void;
  onFps: (fps: number) => void;
  /** Called when WebGL is unavailable so the parent can fall back to the 2D map. */
  onUnavailable: () => void;
}

function motionAllowed(): boolean {
  return document.documentElement.getAttribute("data-decorative-anim") !== "false";
}

function qualityWanted(): MapQuality {
  return MAP_QUALITIES.find((q) => q === document.documentElement.getAttribute("data-map-quality")) ?? "auto";
}

const WorldMap3D = forwardRef<WorldMap3DHandle, WorldMap3DProps>(function WorldMap3D(props, ref) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const labelsRef = useRef<HTMLDivElement | null>(null);
  const [scene, setScene] = useState<WorldScene | null>(null);
  const latest = useRef(props);
  latest.current = props;

  useEffect(() => {
    const canvas = canvasRef.current;
    const labels = labelsRef.current;
    if (!canvas || !labels) return;
    let created: WorldScene;
    try {
      created = new WorldScene(canvas, labels, {
        onPick: (hit, keepTool) => latest.current.onPick(hit, keepTool),
        onRightClick: (hit) => latest.current.onRightClick(hit),
        onHover: (tile) => latest.current.onHover(tile),
        onView: (zoom, bearing) => latest.current.onView(zoom, bearing),
        onFps: (fps) => latest.current.onFps(fps),
      });
    } catch (err) {
      console.warn("3D map unavailable, using the 2D map instead.", err);
      latest.current.onUnavailable();
      return;
    }
    setScene(created);
    const root = document.documentElement;
    const ambience = new Ambience();
    const listen = window.setInterval(() => {
      const around = created.surroundings();
      if (around) ambience.hear(around);
    }, 500);
    const follow = () => {
      created.setSky(root.getAttribute("data-day") ?? "cycle", root.getAttribute("data-weather") ?? "auto");
      ambience.setVolumes(parseVolumes(root.getAttribute("data-world-sounds")));
      created.setAnimated(motionAllowed());
      created.setQuality(qualityWanted());
    };
    follow();
    const observer = new MutationObserver(follow);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-decorative-anim", "data-map-quality", "data-day", "data-weather", "data-world-sounds"] });
    return () => {
      observer.disconnect();
      window.clearInterval(listen);
      ambience.dispose();
      created.dispose();
      setScene(null);
    };
  }, []);

  useImperativeHandle(
    ref,
    () => ({
      zoomBy: (f) => scene?.zoomBy(f),
      rotateBy: (r) => scene?.rotateBy(r),
      faceNorth: () => scene?.faceNorth(),
      toggleTilt: () => scene?.toggleTilt(),
      resetView: () => scene?.resetView(),
      focusTile: (x, y, close) => scene?.focusTile(x, y, close),
    }),
    [scene]
  );

  const { worldId, width, height, viewport, tiles, layer, densityMap, threatGrid } = props;
  const { settlements, buildings, farms, roads, tradeRoutes, territoryCells, conflicts } = props;
  const { showInfra, showGrid, showNodes, showCitizens, selectedTile, selectedSettlementId, selectedCitizenId } = props;
  const { markers, speciesMap, wildlife, monsters, parties, caravans, estates, labyrinth } = props;

  useEffect(() => {
    scene?.resize(viewport.width, viewport.height);
  }, [scene, viewport.width, viewport.height]);

  const fittedWorld = useRef<{ scene: WorldScene; id: string } | null>(null);
  useEffect(() => {
    if (!scene || tiles.length === 0) return;
    const refit = fittedWorld.current?.scene !== scene || fittedWorld.current.id !== worldId;
    fittedWorld.current = { scene, id: worldId };
    scene.setTerrain(tiles, width, height, refit);
    const start = latest.current.startAt;
    if (refit && start) scene.focusTile(start.x, start.y, true);
  }, [scene, tiles, width, height, worldId]);

  const density = layer === "density" ? densityMap : null;
  const threat = layer === "threat" ? threatGrid : null;
  useEffect(() => {
    if (tiles.length > 0) scene?.setColors(layer, density, threat);
  }, [scene, tiles, layer, density, threat]);

  // The backend resends these small lists every sync; compare by content so the overlay repaints only on real change.
  const zonesKey = JSON.stringify([
    props.disasters.map((d) => [d.id, d.status]),
    props.sanctuaryWards.map((w) => [w.id, w.radius]),
  ]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const zones = useMemo(() => ({ disasters: props.disasters, sanctuaryWards: props.sanctuaryWards }), [zonesKey]);
  useEffect(() => {
    scene?.setWorldWeather(worldId, zones.disasters);
  }, [scene, worldId, zones]);

  // Only resource dots depend on per-tile amounts; pools and everything else follow the world.
  const overlayTiles = showNodes ? tiles : tiles.length > 0;
  useEffect(() => {
    if (!scene || latest.current.tiles.length === 0) return;
    scene.setOverlay({
      width, height, layer, tiles: latest.current.tiles, settlements, farms, tradeRoutes, territoryCells, conflicts,
      ...zones, showInfra, showGrid, showNodes,
    });
  }, [scene, worldId, width, height, layer, overlayTiles, settlements, farms, tradeRoutes, territoryCells, conflicts, zones, showInfra, showGrid, showNodes]);

  const hasTiles = tiles.length > 0;
  useEffect(() => {
    if (!scene || !hasTiles) return;
    scene.setStructures(settlements, buildings, farms, roads, selectedSettlementId, layer, showInfra);
  }, [scene, hasTiles, worldId, settlements, buildings, farms, roads, selectedSettlementId, layer, showInfra]);

  useEffect(() => {
    if (!scene || !hasTiles) return;
    scene.setMarkers({ layer, markers, speciesMap, selectedCitizenId, showCitizens, showInfra, wildlife, monsters, parties, caravans, estates, labyrinth });
  }, [scene, hasTiles, worldId, layer, markers, speciesMap, selectedCitizenId, showCitizens, showInfra, wildlife, monsters, parties, caravans, estates, labyrinth]);

  const [followId, followX, followY] = [props.follow?.id, props.follow?.x, props.follow?.y];
  useEffect(() => {
    if (hasTiles) scene?.setFollow(followId === undefined ? null : { id: followId, x: followX!, y: followY! });
  }, [scene, hasTiles, worldId, followId, followX, followY]);

  const { armies, towerShots, selectedArmyId } = props;
  useEffect(() => {
    if (hasTiles) scene?.setArmies(armies, towerShots, selectedArmyId);
  }, [scene, hasTiles, worldId, armies, towerShots, selectedArmyId]);

  const selX = selectedTile?.x;
  const selY = selectedTile?.y;
  useEffect(() => {
    scene?.setSelectedTile(selX !== undefined && selY !== undefined ? { x: selX, y: selY } : null);
  }, [scene, worldId, hasTiles, selX, selY]);

  const { buildTool, selectedBuilding } = props;
  useEffect(() => {
    if (hasTiles) scene?.setTool(buildTool);
  }, [scene, worldId, hasTiles, buildTool]);
  const bldX = selectedBuilding?.x;
  const bldY = selectedBuilding?.y;
  useEffect(() => {
    scene?.setSelectedBuilding(bldX !== undefined && bldY !== undefined ? { x: bldX, y: bldY } : null);
  }, [scene, worldId, hasTiles, bldX, bldY]);

  return (
    <div className="map3d-stage">
      <canvas ref={canvasRef} className="map3d-canvas" aria-label="3D world map" />
      <div ref={labelsRef} className="map3d-labels" />
    </div>
  );
});

export default WorldMap3D;
