/** The guided start and the wording of goals. Steps tick themselves off from what is really in the world. */
import { SETTLEMENT_TIER_LABELS } from "../utils/mapColors";
import type { ArmyView, BuildingData, GoalState, SettlementData } from "../types/simulation";

export type GuideStepId = "open" | "build" | "run" | "work" | "barracks" | "army" | "goal";

export interface GuideFacts {
  /** City building is on, the deck is open and one of the player's own cities is chosen. */
  cityOpen: boolean;
  /** The player's own cities, or every city while no rivals act. */
  cities: SettlementData[];
  buildings: BuildingData[];
  armies: ArmyView[];
  goal: GoalState | null;
}

interface GuideStep {
  id: GuideStepId;
  title: string;
  text: string;
  done: (f: GuideFacts) => boolean;
}

const mine = (f: GuideFacts) => {
  const ids = new Set(f.cities.map((c) => c.id));
  return f.buildings.filter((b) => ids.has(b.settlement_id) && b.status !== "abandoned");
};

export const GUIDE_STEPS: GuideStep[] = [
  {
    id: "open",
    title: "Open your city",
    text: "Press B, or the Build button above the map. The panel below the map is where you run your city. If the game asks, turn on city building.",
    done: (f) => f.cityOpen,
  },
  {
    id: "build",
    title: "Order a building",
    text: "Choose a building on the Town page, then click a green tile. Your residents build it with the city's own goods.",
    done: (f) => mine(f).some((b) => b.player_ordered),
  },
  {
    id: "run",
    title: "Let time pass",
    text: "Nothing happens while time stands still. Press Run or the Space bar and wait until your building is finished.",
    done: (f) => mine(f).some((b) => b.player_ordered && b.status === "complete"),
  },
  {
    id: "work",
    title: "Give people jobs",
    text: "Use + on the right of the Town page to send people to food, wood or stone. The rest decide for themselves.",
    done: (f) => f.cities.some((c) => Object.values(c.management.workers).some((n) => (n ?? 0) > 0)),
  },
  {
    id: "barracks",
    title: "Build a barracks",
    text: "Open the Defence page, place a barracks and let time pass until it stands. Without one you cannot train soldiers.",
    done: (f) => mine(f).some((b) => b.building_type === "barracks" && b.status === "complete"),
  },
  {
    id: "army",
    title: "Train soldiers",
    text: "On the Army page, press +1 or +5 next to Spearman. Right-click the map to send them somewhere.",
    done: (f) => f.armies.some((a) => a.side === "city" && !a.ai && f.cities.some((c) => c.id === a.home_settlement_id)),
  },
  {
    id: "goal",
    title: "Choose a goal",
    text: "Now you know the basics. Pick something to play for, from calm to very hard.",
    done: (f) => f.goal !== null && f.goal.status !== "none",
  },
];

/** The steps finished by now, keeping those finished or skipped earlier. The same list comes back when nothing changed. */
export function guideDone(before: GuideStepId[], facts: GuideFacts): GuideStepId[] {
  const next = GUIDE_STEPS.filter((s) => before.includes(s.id) || s.done(facts)).map((s) => s.id);
  return next.length === before.length ? before : next;
}

export interface GoalProgress {
  share: number;
  text: string;
}

const YEAR = 360;

export function goalProgress(g: GoalState): GoalProgress {
  const share = g.target > 0 ? Math.min(1, Math.max(0, g.progress / g.target)) : 0;
  if (g.goal_id === "raids") return { share, text: `${g.progress} of ${g.target} raids beaten` };
  if (g.goal_id === "unite") return { share, text: `${g.progress} of ${g.target} cities` };
  if (g.goal_id === "survive") {
    const years = Math.floor(g.progress / YEAR);
    return { share, text: `${years} of ${g.target / YEAR} years${g.progress < g.target ? `, ${g.progress % YEAR} days` : ""}` };
  }
  const rank = g.target_tier ? SETTLEMENT_TIER_LABELS[g.target_tier] : "";
  return { share, text: g.progress >= g.target ? `${rank} reached` : `${g.progress} of ${g.target} steps to ${rank}` };
}
