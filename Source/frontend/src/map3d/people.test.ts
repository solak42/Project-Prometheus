import { describe, expect, it } from "vitest";
import { PERSON_PARTS, personModel } from "./detailedPeople";
import { ACT, SPECIES, citizenLook, SADDLE, soldierLook } from "./people";

const look = (id: string, species = "human", stage = "adulthood", action = "idle", afloat = false) => citizenLook(id, species, stage, action, "#38BDF8", afloat);

describe("people of the 3D map", () => {
  it("gives the same person the same looks every time", () => {
    expect(look("c-1")).toEqual(look("c-1"));
    expect(new Set(Array.from({ length: 30 }, (_, i) => look(`c-${i}`).hair.getHexString())).size).toBeGreaterThan(3);
  });

  it("knows every species, and sizes people by age and kind", () => {
    for (const s of SPECIES) expect(look("c-1", s).body.startsWith(`${s}:`)).toBe(true);
    expect(look("c-1", "unheard-of").body.startsWith("human:")).toBe(true);
    const sizes = ["infancy", "childhood", "adolescence", "adulthood"].map((stage) => look("c-1", "human", stage).tall);
    expect([...sizes].sort((a, b) => a - b)).toEqual(sizes);
    expect(look("c-1", "dwarf").tall).toBeLessThan(look("c-1", "elf").tall);
    expect(look("c-1", "mermaid", "adulthood", "idle", true).body).toBe("mermaid:swimmer");
    expect(look("c-1", "mermaid").body).not.toBe("mermaid:swimmer");
  });

  it("puts the right tool in their hands, but no axes for children", () => {
    expect(look("c-1", "human", "adulthood", "gather_timber")).toMatchObject({ act: "work", tools: ["axe"] });
    expect(look("c-1", "human", "adulthood", "learn").tools).toEqual(["book"]);
    expect(look("c-1", "human", "childhood", "gather_timber").tools).toEqual([]);
    expect(look("c-1", "human", "elderhood").tools).toEqual(["stick"]);
    expect(Object.keys(ACT)).toContain(look("c-1", "human", "adulthood", "something new").act);
  });

  it("arms each kind of soldier, and raiders by default", () => {
    expect(soldierLook("a|0", "archer", "#fff", false).tools).toEqual(["bow"]);
    expect(soldierLook("a|0", "spearman", "#fff", true).act).toBe("fight");
    expect(soldierLook("a|0", "horseman", "#fff", false)).toMatchObject({ act: "ride", lift: SADDLE });
    expect(soldierLook("a|0", "horseman", "#fff", true, true)).toMatchObject({ act: "fight", lift: undefined });
    expect(soldierLook("a|0", "raider", "#fff", false).body).toBe("human:raider");
    expect(soldierLook("a|0", "trebuchet", "#fff", false).body).toBe("human:raider");
  });

  it("has a model for every part anyone can be made of", () => {
    const parts = new Set<string>();
    const add = (l: { parts: string[]; tools: string[] }) => [...l.parts, ...l.tools.map((t) => `tool_${t}`)].forEach((p) => parts.add(p));
    const actions = ["idle", "craft", "farm_work", "gather_timber", "gather_stone", "gather_clay", "gather_food", "trade", "trade_travel", "build", "learn", "cast_spell", "hunt", "combat"];
    for (const s of SPECIES) for (const sex of ["female", "male", "neutral"]) for (const stage of ["infancy", "adulthood", "elderhood"])
      for (let i = 0; i < 120; i += 1) add(citizenLook(`c-${i}`, s, stage, actions[i % actions.length], "#fff", i % 5 === 0, sex));
    for (const unit of ["spearman", "archer", "swordsman", "horseman", "raider"]) for (let i = 0; i < 40; i += 1) add(soldierLook(`a|${i}`, unit, "#fff", false));
    expect([...parts].filter((p) => !personModel(p))).toEqual([]);
    expect(PERSON_PARTS.filter((p) => !parts.has(p))).toEqual([]);
  });

  it("shows women and men as the world knows them", () => {
    const born = (sex: string, stage = "adulthood", species = "human") => citizenLook("c-5", species, stage, "idle", "#fff", false, sex).parts;
    expect(born("female").slice(0, 2).every((p) => p.endsWith("_f"))).toBe(true);
    expect(born("male").slice(0, 2).every((p) => p.endsWith("_m"))).toBe(true);
    for (let i = 0; i < 60; i += 1) expect(citizenLook(`c-${i}`, "dwarf", "childhood", "idle", "#fff", false, "male").parts.some((p) => p.startsWith("beard"))).toBe(false);
    expect(born("male", "adulthood", "dwarf")).toContain("beard_dwarf");
    expect(born("female", "adulthood", "dwarf").some((p) => p.startsWith("beard"))).toBe(false);
  });
});
