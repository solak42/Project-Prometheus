/** Presentation of buildings, goods and jobs. What is allowed and what it costs always comes from the simulation. */
import {
  Anvil, Axe, BookOpen, BrickWall, Castle, DoorOpen, Fence, Swords, Droplets, Flame, Gem, Hammer, Home, Landmark, Mountain, ScrollText, Shield, Sparkles, Store, Tent, Warehouse, Wheat,
  createLucideIcon, Ship, type LucideIcon,
} from "lucide-react";
import type { BuildOption, CityJob } from "../types/simulation";

export interface BuildSlot {
  type: string;
  label: string;
  icon: LucideIcon;
}

/** Grid order, five to a row; each slot sits on the matching key of the left hand. */
export const BUILD_SLOTS: BuildSlot[] = [
  { type: "family_home", label: "House", icon: Home },
  { type: "farm_plot", label: "Farm", icon: Wheat },
  { type: "storehouse", label: "Storehouse", icon: Warehouse },
  { type: "granary", label: "Granary", icon: Wheat },
  { type: "well", label: "Well", icon: Droplets },
  { type: "basic_workshop", label: "Workshop", icon: Hammer },
  { type: "smithy", label: "Blacksmith", icon: Anvil },
  { type: "smeltery", label: "Smeltery", icon: Flame },
  { type: "marketplace", label: "Market", icon: Store },
  { type: "temporary_shelter", label: "Shelter", icon: Tent },
  { type: "communal_hall", label: "Town hall", icon: Landmark },
  { type: "learning_hall", label: "School", icon: BookOpen },
  { type: "guild_hall", label: "Guild hall", icon: Shield },
  { type: "administrative_hall", label: "Admin hall", icon: ScrollText },
  { type: "arcane_academy", label: "Academy", icon: Sparkles },
];
const Horseshoe = createLucideIcon("Horseshoe", [
  ["path", { d: "M9.5 20.5H6.2C3.6 15.5 2.8 3.5 12 3.5s8.4 12 5.8 17h-3.3c2.2-5 2.8-13-2.5-13s-4.7 8-2.5 13Z", key: "shoe" }],
]);
export const DEFENCE_SLOTS: BuildSlot[] = [
  { type: "palisade", label: "Wood wall", icon: Fence },
  { type: "stone_wall", label: "Stone wall", icon: BrickWall },
  { type: "gate", label: "Gate", icon: DoorOpen },
  { type: "watchtower", label: "Watchtower", icon: Castle },
  { type: "barracks", label: "Barracks", icon: Swords },
  { type: "stable", label: "Stable", icon: Horseshoe },
  { type: "harbour", label: "Harbour", icon: Ship },
];
export const BUILD_KEYS = "QWERTASDFGZXCVB";

export type CityPage = "town" | "defence" | "army";
export const CITY_PAGES: Array<{ id: CityPage; label: string }> = [
  { id: "town", label: "Town" },
  { id: "defence", label: "Defence" },
  { id: "army", label: "Army" },
];
export const slotsFor = (page: CityPage): BuildSlot[] => (page === "town" ? BUILD_SLOTS : page === "defence" ? DEFENCE_SLOTS : []);
export const slotLabel = (type: string): string => [...BUILD_SLOTS, ...DEFENCE_SLOTS].find((s) => s.type === type)?.label ?? type;

export const GOODS_LABELS: Record<string, string> = {
  food: "Food", water: "Water", timber: "Wood", stone: "Stone", clay: "Clay", ore: "Ore", minerals: "Minerals", planks: "Planks",
};

export const CITY_JOBS: Array<{ id: CityJob; label: string; icon: LucideIcon; hint: string }> = [
  { id: "build", label: "Build", icon: Hammer, hint: "Raise the buildings you have ordered" },
  { id: "food", label: "Food", icon: Wheat, hint: "Work the farms and gather food" },
  { id: "timber", label: "Wood", icon: Axe, hint: "Chop wood" },
  { id: "stone", label: "Stone", icon: Mountain, hint: "Quarry stone" },
  { id: "clay", label: "Clay", icon: Droplets, hint: "Dig clay" },
  { id: "ore", label: "Ore", icon: Gem, hint: "Mine ore for the smeltery" },
];

/** Tiles of a wall from one corner to the other. Every step is up, down or sideways, so nobody slips through a corner. */
export function wallLine(ax: number, ay: number, bx: number, by: number): Array<[number, number]> {
  const out: Array<[number, number]> = [[ax, ay]];
  const dx = Math.abs(bx - ax);
  const dy = Math.abs(by - ay);
  const sx = Math.sign(bx - ax);
  const sy = Math.sign(by - ay);
  let [x, y, i, j] = [ax, ay, 0, 0];
  while (i < dx || j < dy) {
    if (j >= dy || (i < dx && (i + 0.5) * dy <= (j + 0.5) * dx)) {
      x += sx;
      i += 1;
    } else {
      y += sy;
      j += 1;
    }
    out.push([x, y]);
  }
  return out;
}

export function buildSlotForKey(page: CityPage, key: string): BuildSlot | null {
  return key.length === 1 ? (slotsFor(page)[BUILD_KEYS.indexOf(key.toUpperCase())] ?? null) : null;
}

/** "10 wood, 4 clay" */
export function formatGoods(goods: Record<string, number>): string {
  return Object.entries(goods)
    .map(([k, n]) => `${n} ${(GOODS_LABELS[k] ?? k).toLowerCase()}`)
    .join(", ");
}

/** Why a building cannot be ordered right now, or null when it can. */
export function whyNot(option: BuildOption | undefined): string | null {
  if (!option) return "Not available in this world.";
  if (option.blocked_reason) return option.blocked_reason;
  return Object.keys(option.missing).length > 0 ? `Needs ${formatGoods(option.missing)} more.` : null;
}
