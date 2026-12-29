import { useEffect, useRef, useState } from "react";
import { ArrowUp, Check, Hammer, MapPin, Minus, Pencil, Play, Plus, Trash2, UserPlus, Users, Wrench, X } from "lucide-react";
import { BUILD_KEYS, BUILD_SLOTS, CITY_JOBS, GOODS_LABELS, formatGoods, whyNot } from "../city/catalog";
import type { CityBuilder } from "../city/useCityBuilder";
import type { CityBuildOptions, CityJob, SettlementData, SettlementTierType } from "../types/simulation";
import { SETTLEMENT_TIER_LABELS } from "../utils/mapColors";

interface CityCommandPanelProps {
  builder: CityBuilder;
  running: boolean;
  onToggleRun: () => void;
  onSelectSettlement: (id: string) => void;
  onFocusMap: (x: number, y: number) => void;
}

const MATERIALS = ["timber", "stone", "clay", "ore"] as const;

function Cost({ cost, missing }: { cost: Record<string, number>; missing?: Record<string, number> }) {
  const goods = Object.entries(cost);
  if (goods.length === 0) return <span className="city-cost">Free</span>;
  return (
    <span className="city-costs">
      {goods.map(([k, n]) => (
        <span key={k} className={`city-cost ${missing?.[k] ? "is-short" : ""}`}>
          {n} {(GOODS_LABELS[k] ?? k).toLowerCase()}
        </span>
      ))}
    </span>
  );
}

/** Command deck shown instead of the chronicle while the player builds. */
export function CityCommandPanel({ builder: b, running, onToggleRun, onSelectSettlement, onFocusMap }: CityCommandPanelProps) {
  const { city } = b;
  return (
    <section className="city-deck" aria-label="City builder">
      <div className="city-bar">
        <strong className="city-bar-title">
          <Hammer size={14} /> Build
        </strong>
        {city && b.unlocked ? <Resources city={city} /> : <span className="city-bar-fill" />}
        {b.unlocked && (
          <label className="city-check" title="Build instantly without materials, and bring settlers for free">
            <input type="checkbox" checked={b.free} onChange={(e) => b.setFree(e.target.checked)} />
            Free build
          </label>
        )}
        <button type="button" className="btn btn-xs btn-subtle" onClick={b.close} title="Leave city building (Esc)">
          <X size={12} /> Close
        </button>
      </div>

      {!b.unlocked ? (
        <div className="city-notice">
          <p>
            This world is set to <strong>Observe Only</strong>. City building lets you shape it yourself. Everything you do is
            recorded in the world's history as your influence.
          </p>
          <button type="button" className="btn btn-gold" onClick={() => void b.unlock()}>
            <Hammer size={13} /> Turn on city building
          </button>
        </div>
      ) : (
        <div className="city-columns">
          {city && <CityColumn key={city.id} builder={b} city={city} onSelectSettlement={onSelectSettlement} onFocusMap={onFocusMap} />}
          {b.tool?.kind === "found" ? (
            <FoundColumn builder={b} />
          ) : b.selectedBuilding ? (
            <BuildingColumn key={b.selectedBuilding.id} builder={b} />
          ) : city ? (
            <BuildColumn builder={b} running={running} onToggleRun={onToggleRun} />
          ) : (
            <div className="city-notice">
              <p>Choose a city on the map, or start a new one.</p>
              <button type="button" className="btn btn-gold" onClick={() => b.setTool({ kind: "found" })}>
                <MapPin size={13} /> Found a city
              </button>
            </div>
          )}
          {city && <VillagerColumn key={`${city.id}-v`} builder={b} city={city} />}
        </div>
      )}
    </section>
  );
}

function Resources({ city }: { city: SettlementData }) {
  const r = city.reserves;
  const crowded = city.resident_count >= city.housing_capacity;
  return (
    <div className="city-goods mono-value">
      <span title={`Food: ${r.food} of ${r.food_capacity}`}>
        Food <b>{r.food}</b>
      </span>
      <span title={`Water: ${r.water} of ${r.water_capacity}`}>
        Water <b>{r.water}</b>
      </span>
      {MATERIALS.map((m) => (
        <span key={m} title={`${GOODS_LABELS[m]} (all materials share ${r.material_capacity} storage)`}>
          {GOODS_LABELS[m]} <b>{r[m]}</b>
        </span>
      ))}
      <span className={crowded ? "text-amber" : ""} title={crowded ? "Full: build houses for more people" : "Residents and housing"}>
        <Users size={11} /> <b>{city.resident_count}/{city.housing_capacity}</b>
      </span>
    </div>
  );
}

/** What the city needs for its next rank, or to keep the one it has. */
function RankGoal({ goal }: { goal: CityBuildOptions["rank_goal"] }) {
  if (!goal) return null;
  const needs = goal.needs.length > 0 ? `needs ${goal.needs.join(", ")}` : "ready at the next season";
  const text = `${goal.at_risk ? "To stay a" : "Next,"} ${SETTLEMENT_TIER_LABELS[goal.tier]}: ${needs}`;
  return (
    <span className={`city-small city-goal ${goal.at_risk ? "text-amber" : "muted"}`} title={`${text}. Ranks are reviewed every season.`}>
      {text}
    </span>
  );
}

function CityColumn({
  builder: b,
  city,
  onSelectSettlement,
  onFocusMap,
}: {
  builder: CityBuilder;
  city: SettlementData;
  onSelectSettlement: (id: string) => void;
  onFocusMap: (x: number, y: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const rename = async () => {
    const name = draft?.trim();
    if (name && name !== city.name && !(await b.order({ intervention_type: "rename_settlement", target_settlement_id: city.id, settlement_name: name }))) return;
    setDraft(null);
  };
  return (
    <div className="city-col city-col-info">
      {draft === null ? (
        <div className="city-row">
          <select
            className="select-input city-select"
            aria-label="City"
            value={city.id}
            onChange={(e) => {
              const next = b.cities.find((c) => c.id === e.target.value);
              e.currentTarget.blur();
              if (!next) return;
              onSelectSettlement(next.id);
              onFocusMap(next.x, next.y);
            }}
          >
            {b.cities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <button type="button" className="city-icon-btn" onClick={() => setDraft(city.name)} title="Rename city" aria-label="Rename city">
            <Pencil size={12} />
          </button>
        </div>
      ) : (
        <form
          className="city-row"
          onSubmit={(e) => {
            e.preventDefault();
            void rename();
          }}
        >
          <input
            autoFocus
            type="text"
            className="text-input city-select"
            aria-label="New city name"
            maxLength={40}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && setDraft(null)}
          />
          <button type="submit" className="city-icon-btn" title="Save name" aria-label="Save name">
            <Check size={12} />
          </button>
        </form>
      )}
      <span className="muted city-small">
        {SETTLEMENT_TIER_LABELS[city.tier]} · {city.buildings_complete} buildings
      </span>
      <label className="city-check" title="When off, only you decide what gets built here">
        <input
          type="checkbox"
          checked={city.management.auto_build}
          onChange={(e) => void b.order({ intervention_type: "set_auto_build", target_settlement_id: city.id, auto_build: e.target.checked })}
        />
        Residents also build
      </label>
      <button
        type="button"
        className={`btn btn-xs ${b.tool?.kind === "found" ? "btn-gold" : "btn-subtle"}`}
        aria-pressed={b.tool?.kind === "found"}
        onClick={() => b.setTool(b.tool?.kind === "found" ? null : { kind: "found" })}
      >
        <MapPin size={12} /> Found a new city
      </button>
    </div>
  );
}

function BuildColumn({ builder: b, running, onToggleRun }: { builder: CityBuilder; running: boolean; onToggleRun: () => void }) {
  const [hover, setHover] = useState<string | null>(null);
  const type = hover ?? (b.tool?.kind === "place" ? b.tool.type : null);
  const option = b.options?.options.find((o) => o.building_type === type);
  const label = BUILD_SLOTS.find((s) => s.type === type)?.label;
  const reason = type && b.options ? whyNot(option) : null;
  const sites = b.cityBuildings.filter((x) => x.status === "under_construction").length;
  return (
    <div className="city-col city-col-build">
      <div className="city-grid" onMouseLeave={() => setHover(null)}>
        {BUILD_SLOTS.map(({ type: t, label: name, icon: Icon }, i) => {
          const o = b.options?.options.find((it) => it.building_type === t);
          const off = !b.options || whyNot(o) !== null;
          const on = b.tool?.kind === "place" && b.tool.type === t;
          return (
            <button
              key={t}
              type="button"
              className={`city-slot ${on ? "is-on" : ""} ${off ? "is-off" : ""}`}
              aria-pressed={on}
              aria-disabled={off}
              aria-label={`${name} (${BUILD_KEYS[i]})`}
              onMouseEnter={() => setHover(t)}
              onFocus={() => setHover(t)}
              onBlur={() => setHover(null)}
              onClick={(e) => {
                e.currentTarget.blur();
                b.pickTool(t);
              }}
            >
              <kbd>{BUILD_KEYS[i]}</kbd>
              <Icon size={16} />
              <span>{name}</span>
            </button>
          );
        })}
      </div>
      <div className="city-detail">
        {type && option ? (
          <>
            <strong>{label}</strong>
            <Cost cost={option.cost} missing={option.missing} />
            {reason ? (
              <span className="text-amber">{reason}</span>
            ) : b.tool?.kind === "place" && !hover ? (
              <span className="muted">Click a green tile. Shift places more, right-click cancels.</span>
            ) : (
              <span className="city-desc">{option.description}</span>
            )}
          </>
        ) : type ? (
          <>
            <strong>{label}</strong>
            <span className="muted">{b.options ? reason : "Loading…"}</span>
          </>
        ) : sites > 0 && !running ? (
          <>
            <strong>
              {sites} {sites === 1 ? "site is" : "sites are"} waiting
            </strong>
            <span className="muted">Time is paused, so nobody is working.</span>
            <button type="button" className="btn btn-xs btn-gold" onClick={onToggleRun}>
              <Play size={11} /> Start time
            </button>
          </>
        ) : (
          <>
            <strong>{sites > 0 ? `Building ${sites} ${sites === 1 ? "site" : "sites"}` : "Choose a building"}</strong>
            <span className="muted">Click a finished one on the map to repair or remove it.</span>
            <RankGoal goal={b.options?.rank_goal ?? null} />
          </>
        )}
      </div>
    </div>
  );
}

function BuildingColumn({ builder: b }: { builder: CityBuilder }) {
  const [confirming, setConfirming] = useState(false);
  const x = b.selectedBuilding!;
  const target = { target_settlement_id: x.settlement_id, building_id: x.id };
  const site = x.status === "under_construction";
  const pct = Math.round(site ? (x.work_progress / Math.max(1, x.work_required)) * 100 : x.condition * 100);
  const repair = b.options?.repair_costs[x.id];
  const refund = b.options?.refunds[x.id] ?? {};
  const back = Object.keys(refund).length > 0 ? `Returns ${formatGoods(refund)}` : "Returns no materials";
  const urgent = b.city?.management.priority_building_id === x.id;
  return (
    <div className="city-col city-col-building">
      <div className="city-row">
        <strong>{x.name}</strong>
        <span className="muted city-small">{site ? "Under construction" : x.status === "damaged" ? "Damaged" : "In use"}</span>
        <button type="button" className="city-icon-btn city-push" onClick={() => b.setSelectedBuildingId(null)} title="Back to buildings" aria-label="Back to buildings">
          <X size={12} />
        </button>
      </div>
      <div className="city-meter">
        <span className="muted city-small">{site ? "Progress" : "Condition"}</span>
        <div className="meter-track">
          <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: site ? "#F59E0B" : x.condition < 0.45 ? "#EF4444" : "#34D399" }} />
        </div>
        <span className="mono-value city-small">{pct}%</span>
      </div>
      <div className="city-row city-actions">
        {site ? (
          <button
            type="button"
            className="btn btn-xs btn-subtle"
            disabled={urgent}
            onClick={() => void b.order({ intervention_type: "prioritize_building", ...target })}
          >
            <ArrowUp size={12} /> {urgent ? "Building this first" : "Build this first"}
          </button>
        ) : (
          <button
            type="button"
            className="btn btn-xs btn-subtle"
            disabled={!repair}
            title={repair ? undefined : "No repairs needed"}
            onClick={() => void b.order({ intervention_type: "repair_building", ...target, free: b.free })}
          >
            <Wrench size={12} /> Repair{repair && Object.keys(repair).length > 0 ? ` (${formatGoods(repair)})` : ""}
          </button>
        )}
        <button
          type="button"
          className={`btn btn-xs ${confirming ? "btn-danger" : "btn-subtle"}`}
          title={back}
          onClick={() => (confirming ? void b.order({ intervention_type: "demolish_building", ...target }) : setConfirming(true))}
          onBlur={() => setConfirming(false)}
        >
          <Trash2 size={12} /> {confirming ? "Click again to confirm" : site ? "Cancel site" : "Demolish"}
        </button>
      </div>
      <span className="muted city-small">{back} when {site ? "cancelled" : "demolished"}.</span>
    </div>
  );
}

function FoundColumn({ builder: b }: { builder: CityBuilder }) {
  const { plan, setPlan } = b;
  return (
    <div className="city-col city-col-found">
      <strong>{b.founding ? "Founding your city…" : "Click the map where your city should stand"}</strong>
      <div className="city-fields">
        <label>
          Name
          <input type="text" className="text-input" maxLength={40} placeholder="Chosen for you" value={plan.name} onChange={(e) => setPlan({ ...plan, name: e.target.value })} />
        </label>
        <label>
          Start as
          <select className="select-input" value={plan.tier} onChange={(e) => setPlan({ ...plan, tier: e.target.value as SettlementTierType })}>
            {(["encampment", "hamlet", "village", "town", "city"] as const).map((t) => (
              <option key={t} value={t}>
                {SETTLEMENT_TIER_LABELS[t]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Settlers
          <input
            type="number"
            className="text-input"
            min={0}
            max={40}
            value={plan.settlers}
            onChange={(e) => setPlan({ ...plan, settlers: Math.max(0, Math.min(40, Math.round(Number(e.target.value) || 0))) })}
          />
        </label>
        {b.city && (
          <button type="button" className="btn btn-xs btn-subtle" onClick={() => b.setTool(null)}>
            Cancel
          </button>
        )}
      </div>
      <span className="muted city-small">Pick land near fresh water, forest and stone. Bigger starts come with more buildings and supplies, but a city only keeps its rank with enough people.</span>
    </div>
  );
}

function VillagerColumn({ builder: b, city }: { builder: CityBuilder; city: SettlementData }) {
  // Clicks show at once and are sent together a moment later.
  const [draft, setDraft] = useState<Partial<Record<CityJob, number>> | null>(null);
  const timer = useRef<number | null>(null);
  const pending = useRef<(() => void) | null>(null);
  const workers = draft ?? city.management.workers;
  const total = b.options?.worker_count ?? 0;
  const busy = CITY_JOBS.reduce((n, j) => n + (workers[j.id] ?? 0), 0);
  const idle = Math.max(0, total - busy);

  useEffect(
    () => () => {
      if (timer.current !== null) window.clearTimeout(timer.current);
      pending.current?.();
    },
    []
  );

  const change = (job: CityJob, by: number) => {
    const next = { ...workers, [job]: Math.max(0, (workers[job] ?? 0) + by) };
    setDraft(next);
    if (timer.current !== null) window.clearTimeout(timer.current);
    const send = () => {
      timer.current = null;
      pending.current = null;
      void b.order({ intervention_type: "assign_workers", target_settlement_id: city.id, workers: next }).then(() => {
        if (timer.current === null) setDraft(null);
      });
    };
    pending.current = send;
    timer.current = window.setTimeout(send, 350);
  };

  const price = b.options?.settler_food_cost ?? 0;
  const recruitBlock =
    price === 0 ? null
    : city.resident_count >= city.housing_capacity ? "Build houses first"
    : city.reserves.food < price ? `Needs ${price} food`
    : null;
  return (
    <div className="city-col city-col-people">
      <div className="city-row">
        <strong>Villagers</strong>
        <span className="muted city-small">
          {busy === 0 ? `${total} choosing their own work` : `${idle} of ${total} unassigned`}
        </span>
      </div>
      <div className="city-jobs">
        {CITY_JOBS.map(({ id, label, icon: Icon, hint }) => (
          <div key={id} className="city-job" title={hint}>
            <Icon size={12} />
            <span>{label}</span>
            <button type="button" className="city-icon-btn" disabled={!workers[id]} onClick={() => change(id, -1)} aria-label={`Fewer on ${label}`}>
              <Minus size={11} />
            </button>
            <b className="mono-value">{workers[id] ?? 0}</b>
            <button type="button" className="city-icon-btn" disabled={idle === 0} onClick={() => change(id, 1)} aria-label={`More on ${label}`}>
              <Plus size={11} />
            </button>
          </div>
        ))}
      </div>
      <button
        type="button"
        className="btn btn-xs btn-subtle"
        disabled={!b.options || recruitBlock !== null}
        onClick={() => void b.order({ intervention_type: "recruit_settlers", target_settlement_id: city.id, population_count: 1, free: b.free })}
      >
        <UserPlus size={12} /> {recruitBlock ? `Add villager: ${recruitBlock.toLowerCase()}` : `Add villager (${price ? `${price} food` : "free"})`}
      </button>
    </div>
  );
}
