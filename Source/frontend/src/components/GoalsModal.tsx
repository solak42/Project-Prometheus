import { useEffect, useState } from "react";
import { Check, Flag, HelpCircle, Trophy, X } from "lucide-react";
import { api } from "../api/client";
import { goalProgress } from "../city/guide";
import type { CityBuilder } from "../city/useCityBuilder";
import type { GoalChoice, GoalState } from "../types/simulation";

interface GoalsModalProps {
  open: boolean;
  builder: CityBuilder;
  goal: GoalState | null;
  onClose: () => void;
  onStartGuide: () => void;
}

export function GoalsModal({ open, builder: b, goal, onClose, onStartGuide }: GoalsModalProps) {
  const realm = b.rivalry && b.rivalry.level !== "off" ? b.rivalry.city_ids : null;
  const cities = realm && realm.length > 0 ? b.cities.filter((c) => realm.includes(c.id)) : b.cities;
  const [picked, setPicked] = useState<string | null>(null);
  const city = cities.find((c) => c.id === picked) ?? cities.find((c) => c.id === b.city?.id) ?? cities[0] ?? null;
  const cityId = city?.id ?? null;
  const [choices, setChoices] = useState<GoalChoice[]>([]);
  const [busy, setBusy] = useState(false);
  const status = goal?.status ?? "none";

  useEffect(() => {
    if (!open || !cityId) return;
    let live = true;
    api
      .getGoalChoices(cityId)
      .then((c) => live && setChoices(c))
      .catch(() => live && setChoices([]));
    return () => {
      live = false;
    };
  }, [open, cityId, status]);

  if (!open) return null;

  const choose = async (id: GoalChoice["id"] | null) => {
    const target = id ? cityId : goal?.settlement_id ?? cityId;
    if (!target) return;
    setBusy(true);
    try {
      if (!b.unlocked) await b.unlock();
      const rec = await b.order({ intervention_type: "set_goal", target_settlement_id: target, goal: id });
      if (rec && id) onClose();
    } finally {
      setBusy(false);
    }
  };
  const p = goal && status !== "none" ? goalProgress(goal) : null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-panel goals-panel" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="Goals">
        <div className="modal-header">
          <div className="modal-title-group">
            <Flag size={16} className="text-gold" />
            <h3>GOALS</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close goals">
            <X size={16} />
          </button>
        </div>
        <div className="modal-body goals-body">
          {goal && p && (
            <section className={`goals-now is-${status}`}>
              <div>
                <strong>
                  {status === "won" ? "Reached: " : status === "lost" ? "Lost: " : "Playing for: "}
                  {goal.title}
                </strong>
                <p>
                  {p.text}
                  {goal.note && <> · {goal.note}</>}
                </p>
              </div>
              {status === "active" && (
                <button type="button" className="btn btn-xs btn-subtle" disabled={busy} onClick={() => void choose(null)}>
                  Give up
                </button>
              )}
              <div className="guide-bar">
                <span style={{ width: `${p.share * 100}%` }} />
              </div>
            </section>
          )}

          {city ? (
            <>
              <label className="goals-city">
                Your city
                <select className="select-input" value={city.id} onChange={(e) => setPicked(e.target.value)}>
                  {cities.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.resident_count})
                    </option>
                  ))}
                </select>
              </label>
              <div className="goals-list">
                {choices.map((c) => (
                  <article key={c.id} className={`goals-choice ${c.blocked_reason ? "is-off" : ""}`}>
                    <header>
                      <strong>{c.title}</strong>
                      <span className={`goals-level lv-${c.id}`}>{c.level}</span>
                    </header>
                    <p>{c.description}</p>
                    <p className="muted">{c.blocked_reason ?? c.changes}</p>
                    <button type="button" className="btn btn-xs btn-gold" disabled={busy || c.blocked_reason !== null} onClick={() => void choose(c.id)}>
                      {status === "active" ? (goal?.goal_id === c.id ? "Start again" : "Switch to this") : "Choose"}
                    </button>
                  </article>
                ))}
              </div>
              {!b.unlocked && <p className="muted">This world is set to Observe Only. Choosing a goal turns on city building.</p>}
            </>
          ) : (
            <p>This world has no city yet. Found one with the Build button above the map, then come back to choose a goal.</p>
          )}

          {goal && goal.won.length > 0 && (
            <p className="goals-won">
              <Trophy size={13} /> Reached in this world:{" "}
              {goal.won.map((w) => `${w.title} (year ${Math.floor(w.tick / 360) + 1})`).join(", ")}
            </p>
          )}
        </div>
        <div className="goals-foot">
          <button type="button" className="btn btn-xs btn-subtle" onClick={onStartGuide}>
            <HelpCircle size={12} /> Start the guide
          </button>
          <button type="button" className="btn btn-xs btn-subtle" onClick={onClose}>
            <Check size={12} /> Close
          </button>
        </div>
      </div>
    </div>
  );
}
