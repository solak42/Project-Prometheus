import { describe, expect, it } from "vitest";
import { inferProfessionArchetype } from "./SoulPortrait";
import type { CitizenData } from "../types/simulation";

function mockCitizen(overrides: Partial<CitizenData> = {}): CitizenData {
  return {
    id: "soul-0001",
    world_id: "w-1",
    name: "Aelira",
    species_id: "elf",
    life_status: "alive",
    life_stage: "adulthood",
    age_ticks: 5400,
    max_lifespan_ticks: 288000,
    x: 10,
    y: 10,
    home_x: 10,
    home_y: 10,
    home_settlement_id: null,
    family_id: null,
    partner_id: null,
    parent_a_id: null,
    parent_b_id: null,
    children_ids: [],
    guild_id: null,
    health: 100,
    max_health: 100,
    stamina: 100,
    max_stamina: 100,
    mana: 50,
    max_mana: 50,
    needs: { hunger: 0.1, thirst: 0.1, fatigue: 0.1, safety: 0.9, social: 0.7 },
    attributes: { STR: 10, DEX: 10, VIT: 10, INT: 10, AGI: 10, WIS: 10, CHA: 10, LUK: 10 },
    aptitudes: { physical: 0.5, magical: 0.5, crafting: 0.5, learning: 0.5, social: 0.5, survival: 0.5 },
    traits: { curiosity: 0.5, sociability: 0.5, diligence: 0.5, caution: 0.5, ambition: 0.5 },
    progression: {
      titles: [],
      unique_skills: [],
      equipment: {},
      natural_lifespan_years: 800,
      generation: 1,
      origin_tag: "First Generation",
      heritage_label: "Elf",
      ancestry_composition: { elf: 1.0 },
      elemental_affinities: { fire: 0.2 },
    },
    class_designation: "Unawakened",
    occupation: "Forager",
    skills: [],
    titles_earned: [],
    inventory: {},
    copper_balance: 0,
    equipped: {},
    current_action: "forage",
    decision_reason: "Foraging",
    recent_positions: [],
    milestones: [],
    magical_awakened: false,
    adventurer_rank: null,
    adventurer_reputation: 0,
    adventurer_retired: false,
    party_id: null,
    origin_kind: "native",
    observer_influenced: false,
    ...overrides,
  } as unknown as CitizenData;
}

describe("SoulPortrait profession inference", () => {
  it("recognizes all 7 supported profession archetypes", () => {
    expect(inferProfessionArchetype(mockCitizen({ adventurer_rank: "C" }))).toBe("adventurer");
    expect(inferProfessionArchetype(mockCitizen({ magical_awakened: true }))).toBe("mage");
    expect(inferProfessionArchetype(mockCitizen({ occupation: "Guild Merchant" }))).toBe("merchant");
    expect(inferProfessionArchetype(mockCitizen({ class_designation: "Master Blacksmith" }))).toBe("builder");
    expect(inferProfessionArchetype(mockCitizen({ occupation: "Archivist Scholar" }))).toBe("scholar");
    expect(inferProfessionArchetype(mockCitizen({ occupation: "Master Farmer" }))).toBe("farmer");
    expect(inferProfessionArchetype(mockCitizen())).toBe("gatherer");
  });
});
