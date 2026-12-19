import type { CitizenData } from "../types/simulation";
import { inferProfessionArchetype, type ProfessionArchetype } from "../components/SoulPortrait";

export interface CharacterArtworkEntry {
  speciesId: string;
  /** Full-body illustration URL (used in Full Body mode and Click-to-Enlarge lightbox) */
  url: string;
  /** Dedicated close-up headshot illustration URL (used in Headshot mode inside portrait-arch.png) */
  headshotUrl: string;
  label: string;
  /** CSS object-position for headshot centering inside portrait-arch.png */
  headshotPosition: string;
  /** Optional profession key if this artwork is profession-specific */
  profession?: ProfessionArchetype;
}

/**
 * Representative offline species illustrations bundled under /ui/imperial/characters/.
 * Both full-body and dedicated headshot portraits are bundled locally for 100% offline use.
 */
export const SPECIES_CHARACTER_ARTWORK: Record<string, CharacterArtworkEntry> = {
  human: {
    speciesId: "human",
    url: "/ui/imperial/characters/human.jpg",
    headshotUrl: "/ui/imperial/characters/human_head.jpg",
    label: "Human Representative Illustration",
    headshotPosition: "50% 20%",
  },
  elf: {
    speciesId: "elf",
    url: "/ui/imperial/characters/elf.jpg",
    headshotUrl: "/ui/imperial/characters/elf_head.jpg",
    label: "Elf Representative Illustration",
    headshotPosition: "50% 20%",
  },
  dwarf: {
    speciesId: "dwarf",
    url: "/ui/imperial/characters/dwarf.jpg",
    headshotUrl: "/ui/imperial/characters/dwarf_head.jpg",
    label: "Dwarf Representative Illustration",
    headshotPosition: "50% 22%",
  },
  beastfolk: {
    speciesId: "beastfolk",
    url: "/ui/imperial/characters/beastfolk.jpg",
    headshotUrl: "/ui/imperial/characters/beastfolk_head.jpg",
    label: "Beastfolk Representative Illustration",
    headshotPosition: "50% 20%",
  },
  dragonkin: {
    speciesId: "dragonkin",
    url: "/ui/imperial/characters/dragonkin.jpg",
    headshotUrl: "/ui/imperial/characters/dragonkin_head.jpg",
    label: "Dragonkin Representative Illustration",
    headshotPosition: "50% 18%",
  },
  demon: {
    speciesId: "demon",
    url: "/ui/imperial/characters/demon.jpg",
    headshotUrl: "/ui/imperial/characters/demon_head.jpg",
    label: "Demon Representative Illustration",
    headshotPosition: "50% 22%",
  },
};

/**
 * Future-ready profession-specific artwork overrides keyed by `${speciesId}:${profession}`.
 */
export const PROFESSION_CHARACTER_ARTWORK: Record<string, CharacterArtworkEntry> = {};

/**
 * Deterministically resolve the offline illustration for a citizen.
 * - Checks future profession-specific artwork first (`${primarySpecies}:${profession}`).
 * - Falls back to the citizen's primary species illustration (mixed-ancestry citizens use
 *   their primary `species_id` while their full `heritage_label` is shown separately).
 * - Returns null if no bundled illustration exists for that species so the procedural
 *   `SoulPortrait` SVG renders seamlessly as fallback.
 */
export function resolveCharacterArtwork(
  citizen: Pick<
    CitizenData,
    "species_id" | "class_designation" | "occupation" | "current_action" | "adventurer_rank" | "magical_awakened"
  >
): CharacterArtworkEntry | null {
  const primarySpecies = (citizen.species_id || "").toLowerCase();
  const profession = inferProfessionArchetype(citizen as CitizenData);
  const profKey = `${primarySpecies}:${profession}`;

  if (PROFESSION_CHARACTER_ARTWORK[profKey]) {
    return PROFESSION_CHARACTER_ARTWORK[profKey];
  }
  return SPECIES_CHARACTER_ARTWORK[primarySpecies] ?? null;
}
