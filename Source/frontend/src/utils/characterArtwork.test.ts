import { describe, expect, it } from "vitest";
import {
  PROFESSION_CHARACTER_ARTWORK,
  SPECIES_CHARACTER_ARTWORK,
  resolveCharacterArtwork,
} from "./characterArtwork";

describe("characterArtwork species & profession resolution", () => {
  it("resolves bundled offline illustrations for all 6 core species", () => {
    for (const sp of ["human", "elf", "dwarf", "beastfolk", "dragonkin", "demon"]) {
      const art = resolveCharacterArtwork({
        species_id: sp,
        class_designation: "Unawakened",
        occupation: "farmer",
        current_action: "idle",
        adventurer_rank: null,
        magical_awakened: false,
      });
      expect(art).not.toBeNull();
      expect(art?.speciesId).toBe(sp);
      expect(art?.url).toBe(`/ui/imperial/characters/${sp}.jpg`);
      expect(art?.headshotUrl).toBe(`/ui/imperial/characters/${sp}_head.jpg`);
      expect(art?.url).not.toMatch(/^https?:\/\//i);
      expect(art?.headshotUrl).not.toMatch(/^https?:\/\//i);
    }
  });

  it("returns null for species without bundled illustrations so procedural portrait fallback triggers", () => {
    const art = resolveCharacterArtwork({
      species_id: "mermaid",
      class_designation: "Unawakened",
      occupation: "gatherer",
      current_action: "idle",
      adventurer_rank: null,
      magical_awakened: false,
    });
    expect(art).toBeNull();
  });

  it("supports future profession-specific overrides cleanly", () => {
    PROFESSION_CHARACTER_ARTWORK["human:mage"] = {
      speciesId: "human",
      profession: "mage",
      url: "/ui/imperial/characters/human_mage.jpg",
      headshotUrl: "/ui/imperial/characters/human_mage_head.jpg",
      label: "Human Mage",
      headshotPosition: "50% 20%",
    };
    const art = resolveCharacterArtwork({
      species_id: "human",
      class_designation: "Arcane Mage",
      occupation: "scholar",
      current_action: "idle",
      adventurer_rank: null,
      magical_awakened: true,
    });
    expect(art?.url).toBe("/ui/imperial/characters/human_mage.jpg");
    delete PROFESSION_CHARACTER_ARTWORK["human:mage"];
    expect(SPECIES_CHARACTER_ARTWORK.human.url).toBe("/ui/imperial/characters/human.jpg");
  });
});
