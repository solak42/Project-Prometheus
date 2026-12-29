/** Presentation of buildings, goods and jobs. What is allowed and what it costs always comes from the simulation. */
import {
  Anvil, Axe, BookOpen, Droplets, Flame, Gem, Hammer, Home, Landmark, Mountain, ScrollText, Shield, Sparkles, Store, Tent, Warehouse, Wheat,
  type LucideIcon,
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
export const BUILD_KEYS = "QWERTASDFGZXCVB";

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

export function buildSlotForKey(key: string): BuildSlot | null {
  return key.length === 1 ? (BUILD_SLOTS[BUILD_KEYS.indexOf(key.toUpperCase())] ?? null) : null;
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
