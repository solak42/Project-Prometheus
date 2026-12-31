import { describe, expect, it } from "vitest";
import type { CitizenDetailResponse } from "../types/simulation";
import { ageAt, lifeStory, nextToFollow, plain } from "./lifeStory";

const person = (citizen: object, family: object[] = []) =>
  ({
    citizen: { age_days: 3600, life_status: "alive", death_tick: null, cause_of_death: null, milestones: [], recent_events: [], titles_earned: [], class_history: [], ...citizen },
    family_members: family,
  }) as unknown as CitizenDetailResponse;

describe("life story", () => {
  it("speaks plainly and leaves out what does not matter", () => {
    expect(plain("Welcomed newborn child Elden.")).toBe("Had a child, Elden");
    expect(plain("Awakened class [Educator]: Reached Lv.12")).toBe("Became an Educator");
    expect(plain("Acquired skill [Pottery] (Rank F).")).toBeNull();
    expect(plain("Reached Level 14 (cared for Elden).")).toBeNull();
    expect(plain("Reached Level 15 (cooperated with Vaelion III).")).toBe("Reached level 15");
    expect(plain("Teaching advanced from Rank A to Rank S (Grandmaster).")).toBe("Reached grandmaster level in Teaching");
    expect(plain("Trading advanced from Rank C to Rank B (Expert).")).toBeNull();
    expect(plain("Something new happened.")).toBe("Something new happened");
  });
  it("tells the newest first, with ages, once each", () => {
    const story = lifeStory(
      person({
        milestones: [{ tick: 900, message: "Welcomed newborn child Ada." }, { tick: 100, message: "Awakened class [Farmer]: x" }],
        recent_events: [{ tick: 950, message: "Completed trade caravan to Oak." }, { tick: 500, message: "Completed trade caravan to Oak." }],
        class_history: [{ class_id: "f", class_name: "Farmer", earned_tick: 100, reason: "" }],
      }),
      1000
    );
    expect(story.map((s) => s.text)).toEqual(["Led a caravan to Oak, 2 times", "Had a child, Ada", "Became a Farmer"]);
    expect(story.map((s) => s.age)).toEqual([9, 9, 7]);
  });
  it("counts the age of the dead up to their last day", () => {
    const story = lifeStory(person({ life_status: "deceased", death_tick: 500, cause_of_death: "old_age", milestones: [{ tick: 140, message: "Welcomed newborn child Ada." }] }), 9000);
    expect(story[0]).toEqual({ tick: 500, age: 10, text: "Died (old age)" });
    expect(story[1].age).toBe(9);
    expect(ageAt(100, 0, 200)).toBeNull();
  });
  it("offers the living family, children first", () => {
    const f = (name: string, relation: string, life_status = "alive") => ({ id: name, name, relation, life_status });
    expect(nextToFollow(person({}, [f("Bo", "Sibling"), f("Cy", "Partner"), f("Di", "Child", "deceased"), f("Ed", "Child")])).map((m) => m.name)).toEqual(["Ed", "Cy", "Bo"]);
  });
});
