import { describe, expect, it } from "vitest";
import type { ArmyView, BuildingData, GoalState, SettlementData } from "../types/simulation";
import { GUIDE_STEPS, goalProgress, guideDone, type GuideFacts } from "./guide";

const city = { id: "c1", management: { workers: {} } } as unknown as SettlementData;
const building = (over: Partial<BuildingData>) => ({ settlement_id: "c1", building_type: "family_home", status: "under_construction", player_ordered: true, ...over }) as BuildingData;
const goal = (over: Partial<GoalState>): GoalState => ({
  goal_id: "raids", status: "active", title: "", settlement_id: "c1", started_tick: 0, ended_tick: null, progress: 2, target: 5, target_tier: null, note: "", won: [], ...over,
});
const facts = (over: Partial<GuideFacts> = {}): GuideFacts => ({ cityOpen: false, cities: [city], buildings: [], armies: [], goal: null, ...over });

describe("guided start", () => {
  it("starts with nothing done and ticks steps off from the world", () => {
    expect(guideDone([], facts())).toEqual([]);
    expect(guideDone([], facts({ cityOpen: true, buildings: [building({})] }))).toEqual(["open", "build"]);
    expect(guideDone(["open"], facts({ buildings: [building({ status: "complete" })] }))).toEqual(["open", "build", "run"]);
  });

  it("does not count what residents or rivals did", () => {
    const theirs = { side: "city", ai: true, home_settlement_id: "c1" } as ArmyView;
    const f = facts({ buildings: [building({ player_ordered: false }), building({ settlement_id: "c2" })], armies: [theirs] });
    expect(guideDone([], f)).toEqual([]);
  });

  it("keeps finished steps when the world moves on", () => {
    const before = GUIDE_STEPS.slice(0, 6).map((s) => s.id);
    expect(guideDone(before, facts())).toBe(before);
    expect(guideDone(before, facts({ goal: goal({}) }))).toHaveLength(GUIDE_STEPS.length);
  });
});

describe("goal progress", () => {
  it("reads naturally for every goal", () => {
    expect(goalProgress(goal({}))).toEqual({ share: 0.4, text: "2 of 5 raids beaten" });
    expect(goalProgress(goal({ goal_id: "unite", progress: 3, target: 10 })).text).toBe("3 of 10 cities");
    expect(goalProgress(goal({ goal_id: "survive", progress: 400, target: 1800 })).text).toBe("1 of 5 years, 40 days");
    expect(goalProgress(goal({ goal_id: "survive", progress: 1800, target: 1800 }))).toEqual({ share: 1, text: "5 of 5 years" });
    expect(goalProgress(goal({ goal_id: "grow", progress: 1, target: 2, target_tier: "town" })).text).toBe("1 of 2 steps to Town");
  });
});
