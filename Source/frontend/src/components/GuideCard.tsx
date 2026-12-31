import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Flag, HelpCircle, Trophy, X } from "lucide-react";
import type { CityBuilder } from "../city/useCityBuilder";
import { GUIDE_STEPS, goalProgress, guideDone, type GuideStepId } from "../city/guide";
import type { ArmyView, BuildingData, GoalState } from "../types/simulation";

const KEY = "prometheus.v11.guide";

export interface GuideMemory {
  /** Asked once; after that the guide is on or off until the player changes it. */
  mode: "ask" | "on" | "off";
  folded: boolean;
  /** Finished steps for each world. */
  done: Record<string, GuideStepId[]>;
}

export function loadGuide(): GuideMemory {
  try {
    return { mode: "ask", folded: false, done: {}, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
  } catch {
    return { mode: "ask", folded: false, done: {} };
  }
}

export function saveGuide(memory: GuideMemory): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(memory));
  } catch {
    // Private windows may refuse storage; the guide then simply asks again.
  }
}

interface GuideCardProps {
  worldId: string;
  builder: CityBuilder;
  buildings: BuildingData[];
  armies: ArmyView[];
  goal: GoalState | null;
  running: boolean;
  memory: GuideMemory;
  onMemory: (next: GuideMemory) => void;
  onRun: () => void;
  onOpenGoals: () => void;
}

/** Sits on the map: the next step for newcomers, and how the chosen goal is going. */
export function GuideCard({ worldId, builder: b, buildings, armies, goal, running, memory, onMemory, onRun, onOpenGoals }: GuideCardProps) {
  const done = memory.done[worldId] ?? [];
  const [endSeen, setEndSeen] = useState<number | null>(null);
  const realm = b.rivalry && b.rivalry.level !== "off" ? b.rivalry.city_ids : null;
  const guiding = memory.mode === "on";
  const step = guiding ? GUIDE_STEPS.find((s) => !done.includes(s.id)) : undefined;

  useEffect(() => {
    if (!guiding) return;
    const next = guideDone(done, {
      cityOpen: b.active && b.unlocked && b.city !== null && !b.isRival,
      cities: realm ? b.cities.filter((c) => realm.includes(c.id)) : b.cities,
      buildings,
      armies,
      goal,
    });
    if (next !== done) onMemory({ ...memory, done: { ...memory.done, [worldId]: next } });
  });

  // The control a step is about glows while its card is open.
  const glow = step && !memory.folded ? step.id : null;
  useEffect(() => {
    if (!glow) return;
    document.documentElement.setAttribute("data-guide", glow);
    return () => document.documentElement.removeAttribute("data-guide");
  }, [glow]);

  const show = (id: GuideStepId) => {
    if (id === "goal") return onOpenGoals();
    if (id === "run") {
      if (!running) onRun();
      return;
    }
    if (!b.active || !b.city || b.isRival) b.open(realm?.[0]);
    if (id === "open") return;
    b.setPage(id === "barracks" ? "defence" : id === "army" ? "army" : "town");
  };

  const goalOn = goal !== null && (goal.status === "active" || ((goal.status === "won" || goal.status === "lost") && endSeen !== goal.ended_tick));
  const finished = guiding && !step;
  if (memory.mode !== "ask" && !step && !finished && !goalOn) return null;
  const p = goal && goalOn ? goalProgress(goal) : null;

  return (
    <aside className="guide-stack" aria-label="Guide and goal">
      {goal && p && (
        <section className={`guide-card is-goal is-${goal.status}`}>
          <header>
            {goal.status === "won" ? <Trophy size={13} /> : <Flag size={13} />}
            <button type="button" className="guide-title" onClick={onOpenGoals} title="Open goals">
              {goal.status === "won" ? "Goal reached: " : goal.status === "lost" ? "Goal lost: " : ""}
              {goal.title}
            </button>
            {goal.status !== "active" && (
              <button type="button" className="guide-icon" onClick={() => setEndSeen(goal.ended_tick)} title="Close" aria-label="Close">
                <X size={13} />
              </button>
            )}
          </header>
          <div className="guide-bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(p.share * 100)} aria-label={goal.title}>
            <span style={{ width: `${p.share * 100}%` }} />
          </div>
          <p>
            <strong>{p.text}</strong>
            {goal.note && <> · {goal.note}</>}
          </p>
          {goal.status !== "active" && (
            <button type="button" className="btn btn-xs btn-gold" onClick={onOpenGoals}>
              Choose another goal
            </button>
          )}
        </section>
      )}

      {memory.mode === "ask" && !goalOn && (
        <section className="guide-card">
          <header>
            <HelpCircle size={13} />
            <strong className="guide-title">New to building cities?</strong>
          </header>
          <p>A short guide shows you the basics in {GUIDE_STEPS.length} steps, while you play. Or pick a goal and start right away.</p>
          <div className="guide-actions">
            <button type="button" className="btn btn-xs btn-gold" onClick={() => onMemory({ ...memory, mode: "on", folded: false })}>
              Start the guide
            </button>
            <button type="button" className="btn btn-xs btn-subtle" onClick={onOpenGoals}>
              Goals
            </button>
            <button type="button" className="btn btn-xs btn-subtle" onClick={() => onMemory({ ...memory, mode: "off" })}>
              No thanks
            </button>
          </div>
        </section>
      )}

      {step && (
        <section className="guide-card">
          <header>
            <HelpCircle size={13} />
            <strong className="guide-title">{step.title}</strong>
            <span className="guide-count">
              {GUIDE_STEPS.indexOf(step) + 1} of {GUIDE_STEPS.length}
            </span>
            <button type="button" className="guide-icon" onClick={() => onMemory({ ...memory, folded: !memory.folded })} title={memory.folded ? "Show" : "Fold"} aria-label={memory.folded ? "Show the guide" : "Fold the guide"}>
              {memory.folded ? <ChevronDown size={13} /> : <ChevronUp size={13} />}
            </button>
            <button type="button" className="guide-icon" onClick={() => onMemory({ ...memory, mode: "off" })} title="Close the guide (find it again under Goals)" aria-label="Close the guide">
              <X size={13} />
            </button>
          </header>
          {!memory.folded && (
            <>
              <p>{step.text}</p>
              <div className="guide-actions">
                <button type="button" className="btn btn-xs btn-gold" onClick={() => show(step.id)}>
                  {step.id === "run" ? "Run" : step.id === "goal" ? "Show goals" : "Show me"}
                </button>
                <button
                  type="button"
                  className="btn btn-xs btn-subtle"
                  onClick={() => onMemory({ ...memory, done: { ...memory.done, [worldId]: GUIDE_STEPS.filter((s) => s.id === step.id || done.includes(s.id)).map((s) => s.id) } })}
                >
                  Skip this step
                </button>
              </div>
            </>
          )}
        </section>
      )}

      {finished && (
        <section className="guide-card">
          <header>
            <Trophy size={13} />
            <strong className="guide-title">That was the guide</strong>
          </header>
          <p>You know the basics now. The flag on the left opens your goals at any time.</p>
          <div className="guide-actions">
            <button type="button" className="btn btn-xs btn-gold" onClick={() => onMemory({ ...memory, mode: "off" })}>
              Done
            </button>
          </div>
        </section>
      )}
    </aside>
  );
}
