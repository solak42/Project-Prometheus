/** Terrain colouring for the 3D map. Data layers reuse the 2D ramps so both views share one legend. */
import type { BiomeType, MapLayer, TileData } from "../types/simulation";
import { getTileColor } from "../utils/mapColors";

/** Slightly brighter than the 2D swatches because scene lighting darkens slopes. */
export const BIOME_COLORS_3D: Record<BiomeType, string> = {
  water: "#1C5F7E",
  plains: "#76964F",
  forest: "#3E6B40",
  desert: "#CBA766",
  mountain: "#7F7D7C",
};

/** Layers that show the natural landscape (with trees) instead of a data heat-map. */
export function isLandscapeLayer(layer: MapLayer): boolean {
  return layer === "biome" || layer === "settlements" || layer === "territory" || layer === "trade";
}

type Rgb = [number, number, number];
const cache = new Map<string, Rgb>();

export function parseColor(css: string): Rgb {
  const hit = cache.get(css);
  if (hit) return hit;
  let rgb: Rgb;
  if (css.startsWith("#")) {
    const n = parseInt(css.slice(1), 16);
    rgb = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  } else {
    const parts = css.match(/[\d.]+/g) ?? [];
    rgb = [Number(parts[0] ?? 0), Number(parts[1] ?? 0), Number(parts[2] ?? 0)];
  }
  if (cache.size > 20000) cache.clear();
  cache.set(css, rgb);
  return rgb;
}

const mix = (a: Rgb, b: Rgb, t: number): Rgb => [
  a[0] + (b[0] - a[0]) * t,
  a[1] + (b[1] - a[1]) * t,
  a[2] + (b[2] - a[2]) * t,
];

const SNOW: Rgb = [232, 238, 244];
const LUSH: Rgb = [86, 148, 62];
const DRY: Rgb = [178, 156, 92];
const SAND: Rgb = [206, 184, 130];
const ICE: Rgb = [186, 214, 226];

export function terrainColor(tile: TileData, layer: MapLayer, density: number, threat: number): Rgb {
  if (!isLandscapeLayer(layer)) return parseColor(getTileColor(tile, layer, density, threat));
  let c = parseColor(BIOME_COLORS_3D[tile.biome]);
  const season = tile.seasonal_condition;
  if (tile.biome === "water") {
    c = tile.elevation > 0.27 ? mix(c, SAND, (tile.elevation - 0.27) * 6) : c;
    return season === "marine_ice" ? mix(c, ICE, 0.75) : c;
  }
  if (tile.biome === "plains" || tile.biome === "forest") {
    if (season === "lush") c = mix(c, LUSH, 0.3);
    else if (season === "arid" || season === "arid_heat") c = mix(c, DRY, 0.35);
  }
  if (season === "freezing") c = mix(c, SNOW, 0.62);
  else if (season === "frost") c = mix(c, SNOW, 0.3);
  return c;
}
