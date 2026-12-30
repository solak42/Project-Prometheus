/**
 * Persistent client-side UI preferences, themes, accessibility & dashboard layout (v1.0.1).
 * Strictly visual/client-side — never mutates SQLite or authoritative simulation state.
 */

export type ThemeId =
  | "imperial_edition"
  | "realm_awakening"
  | "system_awakening"
  | "arcane_system"
  | "celestial_archive"
  | "prometheus_classic"
  | "light_system";

export type DensityMode = "compact" | "standard" | "comfortable";
export type FontScalePct = 85 | 95 | 100 | 110 | 120;

export interface UserPreferences {
  theme: ThemeId;
  fontScale: FontScalePct;
  density: DensityMode;
  panelOpacity: number; // 0.72 .. 1.0
  reducedMotion: boolean;
  decorativeAnimations: boolean;
  detailedBuildings: boolean; // Off for slower computers
  soundAlerts: boolean; // Disabled by default
}

export interface LayoutPreferences {
  rightWidth: number; // 280 .. 480
  rightCollapsed: boolean;
  telemetryOpen: boolean;
  notifHeight: number; // 110 .. 340
  notifCollapsed: boolean;
  fullscreenMap: boolean;
  compactMode: boolean;
}

const PREFS_KEY = "prometheus.v11.prefs";
const LAYOUT_KEY = "prometheus.v101.layout";

export const THEME_META: Array<{
  id: ThemeId;
  name: string;
  tagline: string;
  swatches: [string, string, string, string];
}> = [
  {
    id: "imperial_edition",
    name: "Realm Awakening — Imperial Edition",
    tagline: "Graphical Fantasy · Ornate gold/silver filigree frames, arched portraits & carved stone",
    swatches: ["#0E0B09", "#1B1511", "#E5C171", "#8B2432"],
  },
  {
    id: "realm_awakening",
    name: "Realm Awakening (Lightweight)",
    tagline: "Streamlined Fantasy · Dark slate, aged bronze & antique gold without ornate frames",
    swatches: ["#0B0E16", "#161B26", "#C8A464", "#5CC8D8"],
  },
  {
    id: "system_awakening",
    name: "System Awakening",
    tagline: "Translucent charcoal, midnight navy, precision cyan & brushed silver",
    swatches: ["#070B13", "#0E1525", "#38BDF8", "#CBD5E1"],
  },
  {
    id: "arcane_system",
    name: "Arcane System",
    tagline: "Obsidian slate, deep indigo, arcane violet & silver",
    swatches: ["#090712", "#141026", "#A78BFA", "#D8DCF0"],
  },
  {
    id: "celestial_archive",
    name: "Celestial Archive",
    tagline: "Midnight blue, archival navy, warm ivory & burnished gold",
    swatches: ["#08101E", "#101B30", "#EAB308", "#F5F0E1"],
  },
  {
    id: "prometheus_classic",
    name: "Prometheus Classic",
    tagline: "Original v1.0 scientific planetary observation terminal",
    swatches: ["#060A10", "#0C1422", "#22D3EE", "#94A3B8"],
  },
  {
    id: "light_system",
    name: "Light System",
    tagline: "Frosted pale blue-white, crisp panels & deep slate text",
    swatches: ["#EFF4FA", "#FFFFFF", "#0284C7", "#0F172A"],
  },
];

function detectReducedMotion(): boolean {
  try {
    return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  } catch {
    return false;
  }
}

export const DEFAULT_PREFERENCES: UserPreferences = {
  theme: "imperial_edition",
  fontScale: 100,
  density: "standard",
  panelOpacity: 0.96,
  reducedMotion: detectReducedMotion(),
  decorativeAnimations: true,
  detailedBuildings: true,
  soundAlerts: false,
};

export const DEFAULT_LAYOUT: LayoutPreferences = {
  rightWidth: 356,
  rightCollapsed: false,
  telemetryOpen: false,
  notifHeight: 168,
  notifCollapsed: false,
  fullscreenMap: false,
  compactMode: false,
};

const VALID_THEMES = new Set<ThemeId>([
  "imperial_edition",
  "realm_awakening",
  "system_awakening",
  "arcane_system",
  "celestial_archive",
  "prometheus_classic",
  "light_system",
]);

export function loadUserPreferences(): UserPreferences {
  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (!raw) return { ...DEFAULT_PREFERENCES };
    const parsed = JSON.parse(raw) as Partial<UserPreferences>;
    const theme =
      parsed.theme && VALID_THEMES.has(parsed.theme) ? parsed.theme : DEFAULT_PREFERENCES.theme;
    return {
      ...DEFAULT_PREFERENCES,
      ...parsed,
      theme,
      panelOpacity: Math.max(0.72, Math.min(1.0, Number(parsed.panelOpacity ?? DEFAULT_PREFERENCES.panelOpacity))),
    };
  } catch {
    return { ...DEFAULT_PREFERENCES };
  }
}

export function resetAllInterfaceSettings(): {
  prefs: UserPreferences;
  layout: LayoutPreferences;
} {
  try {
    window.localStorage.removeItem(PREFS_KEY);
    window.localStorage.removeItem(LAYOUT_KEY);
  } catch {
    // ignore storage errors
  }
  const prefs = { ...DEFAULT_PREFERENCES };
  const layout = { ...DEFAULT_LAYOUT };
  saveUserPreferences(prefs);
  saveLayoutPreferences(layout);
  applyPreferencesToDocument(prefs);
  return { prefs, layout };
}

export function saveUserPreferences(prefs: UserPreferences): void {
  try {
    window.localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // ignore storage quota errors
  }
}

export function loadLayoutPreferences(): LayoutPreferences {
  try {
    const raw = window.localStorage.getItem(LAYOUT_KEY);
    if (!raw) return { ...DEFAULT_LAYOUT };
    const parsed = JSON.parse(raw) as Partial<LayoutPreferences>;
    return {
      ...DEFAULT_LAYOUT,
      ...parsed,
      rightWidth: Math.max(280, Math.min(480, Number(parsed.rightWidth ?? DEFAULT_LAYOUT.rightWidth))),
      notifHeight: Math.max(110, Math.min(340, Number(parsed.notifHeight ?? DEFAULT_LAYOUT.notifHeight))),
    };
  } catch {
    return { ...DEFAULT_LAYOUT };
  }
}

export function saveLayoutPreferences(layout: LayoutPreferences): void {
  try {
    window.localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout));
  } catch {
    // ignore storage quota errors
  }
}

export function applyPreferencesToDocument(prefs: UserPreferences): void {
  const root = document.documentElement;
  root.setAttribute("data-theme", prefs.theme);
  root.setAttribute("data-density", prefs.density);
  root.setAttribute("data-reduced-motion", prefs.reducedMotion ? "true" : "false");
  root.setAttribute(
    "data-decorative-anim",
    prefs.reducedMotion || !prefs.decorativeAnimations ? "false" : "true"
  );
  root.setAttribute("data-detailed-buildings", prefs.detailedBuildings ? "true" : "false");
  root.style.setProperty("--font-scale", `${prefs.fontScale / 100}`);
  root.style.setProperty("--panel-opacity", `${prefs.panelOpacity.toFixed(2)}`);
}
