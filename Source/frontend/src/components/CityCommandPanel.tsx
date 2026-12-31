import { useEffect, useRef, useState } from "react";
import { ArrowUp, Check, Flag, Hammer, Home, MapPin, Minus, Pencil, Play, Plus, Shield, Swords, Trash2, UserPlus, Users, Wrench, X } from "lucide-react";
import { BUILD_KEYS, CITY_JOBS, CITY_PAGES, GOODS_LABELS, formatGoods, slotLabel, slotsFor, whyNot } from "../city/catalog";
import type { CityBuilder } from "../city/useCityBuilder";
import type { ArmyView, CityBuildOptions, CityJob, RivalLevel, SettlementData, SettlementTierType } from "../types/simulation";
import { SETTLEMENT_TIER_LABELS } from "../utils/mapColors";

interface CityCommandPanelProps {
  builder: CityBuilder;
  running: boolean;
  tick: number;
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
export function CityCommandPanel({ builder: b, running, tick, onToggleRun, onSelectSettlement, onFocusMap }: CityCommandPanelProps) {
  const { city } = b;
  return (
    <section className="city-deck" aria-label="City builder">
      <div className="city-bar">
        {city && b.unlocked && !b.isRival ? (
          <div className="city-tabs" role="tablist" aria-label="City pages">
            {CITY_PAGES.map(({ id, label }, i) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={b.page === id}
                className={`city-tab ${b.page === id ? "is-on" : ""}`}
                title={`${label} (${i + 1})`}
                onClick={(e) => {
                  e.currentTarget.blur();
                  b.setPage(id);
                }}
              >
                {id === "town" ? <Hammer size={13} /> : id === "defence" ? <Shield size={13} /> : <Swords size={13} />}
                {label}
                {id === "army" && b.raiders.length + b.invaders.length > 0 && <span className="city-alert" title="Enemies are coming">!</span>}
              </button>
            ))}
          </div>
        ) : (
          <strong className="city-bar-title">
            <Hammer size={14} /> Build
          </strong>
        )}
        {city && b.unlocked && !b.isRival ? <Resources city={city} /> : <span className="city-bar-fill" />}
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
          ) : city && b.isRival ? (
            <RivalColumn key={city.id} builder={b} city={city} onSelectSettlement={onSelectSettlement} onFocusMap={onFocusMap} />
          ) : city && b.page === "army" ? (
            <ArmyColumns builder={b} city={city} tick={tick} onFocusMap={onFocusMap} />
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
          {city && !b.isRival && (b.page !== "army" || b.tool?.kind === "found") && <VillagerColumn key={`${city.id}-v`} builder={b} city={city} />}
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
          {!b.isRival && (
            <button type="button" className="city-icon-btn" onClick={() => setDraft(city.name)} title="Rename city" aria-label="Rename city">
              <Pencil size={12} />
            </button>
          )}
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
      {!b.isRival && (
        <label className="city-check" title="When off, only you decide what gets built here">
          <input
            type="checkbox"
            checked={city.management.auto_build}
            onChange={(e) => void b.order({ intervention_type: "set_auto_build", target_settlement_id: city.id, auto_build: e.target.checked })}
          />
          Residents also build
        </label>
      )}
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
  const label = type ? slotLabel(type) : undefined;
  const slots = slotsFor(b.page);
  const reason = type && b.options ? whyNot(option) : null;
  const sites = b.cityBuildings.filter((x) => x.status === "under_construction").length;
  return (
    <div className="city-col city-col-build">
      <div className={`city-grid ${b.page === "defence" ? "is-row" : ""}`} onMouseLeave={() => setHover(null)}>
        {slots.map(({ type: t, label: name, icon: Icon }, i) => {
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
            {b.wallPlan && !hover ? (
              <span className="city-costs">
                <span className="city-cost">
                  {b.wallPlan.sections} {b.wallPlan.sections === 1 ? "section" : "sections"}
                </span>
                <Cost cost={b.wallPlan.cost} />
              </span>
            ) : (
              <Cost cost={option.cost} missing={option.missing} />
            )}
            {reason ? (
              <span className="text-amber">{reason}</span>
            ) : b.tool?.kind === "place" && !hover ? (
              <span className="muted">
                {b.wallStart ? "Click where the wall should end. Hold Shift to carry on around the corner."
                : b.tool.type === "gate" ? "Click a green tile. Gates also fit into walls and onto roads."
                : b.wallTool ? "Click where the wall should start."
                : "Click a green tile. Shift places more, right-click cancels."}
              </span>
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
            <strong>{sites > 0 ? `Building ${sites} ${sites === 1 ? "site" : "sites"}` : b.page === "defence" ? "Choose a defence" : "Choose a building"}</strong>
            {b.page === "defence" ? (
              <span className="muted">
                Enemies look for a gap or a gate first, so leave one where your towers and soldiers can meet them. Your own people walk through walls
                freely.
              </span>
            ) : (
              <>
                <span className="muted">Click a finished one on the map to repair or remove it.</span>
                <RankGoal goal={b.options?.rank_goal ?? null} />
              </>
            )}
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

/** What an army is doing, in a few words. */
function armyStatus(a: ArmyView, tick: number): string {
  if (a.status === "mustering") return `Training, ${Math.max(1, a.ready_tick - tick)} ${a.ready_tick - tick > 1 ? "days" : "day"} left`;
  if (a.order === "attack") {
    if (a.siege > 0) return `Besieging ${a.target_name}, ${Math.round(a.siege * 100)}%`;
    return a.status === "fighting" ? `Fighting ${a.target_name}` : `Marching on ${a.target_name}`;
  }
  if (a.status === "fighting") return a.note.startsWith("Fighting") ? a.note.replace(/\.$/, "") : "Fighting raiders";
  if (a.order === "return") return a.at_sea ? "Sailing home" : "Heading home";
  return a.status === "marching" ? (a.at_sea ? "At sea" : "Marching") : "On guard";
}

const UNIT_LABELS: Record<string, [string, string]> = {
  spearman: ["spearman", "spearmen"], archer: ["archer", "archers"], swordsman: ["swordsman", "swordsmen"], horseman: ["horseman", "horsemen"],
};
const unitText = (units: Record<string, number>) =>
  Object.entries(units).map(([u, n]) => `${n} ${UNIT_LABELS[u]?.[n === 1 ? 0 : 1] ?? u}`).join(", ");

function ArmyColumns({
  builder: b,
  city,
  tick,
  onFocusMap,
}: {
  builder: CityBuilder;
  city: SettlementData;
  tick: number;
  onFocusMap: (x: number, y: number) => void;
}) {
  const [disbanding, setDisbanding] = useState<string | null>(null);
  const [rivals, setRivals] = useState<RivalLevel | null>(null);
  const a = b.selectedArmy;
  const sending = b.tool?.kind === "send";
  const home = a && Math.max(Math.abs(a.x - city.x), Math.abs(a.y - city.y)) <= 2;
  if (b.siege) {
    const { army, city: target } = b.siege;
    return (
      <div className="city-notice">
        <p>
          <strong>Attack {target.name}?</strong> This starts a war. {army.name} will break through its walls and lay siege until it falls or you call them
          back. People on both sides can die.
        </p>
        <div className="city-row">
          <button type="button" className="btn btn-xs btn-danger" onClick={() => void b.command(army, "go", target.x, target.y, true)}>
            <Swords size={12} /> Attack {target.name}
          </button>
          <button type="button" className="btn btn-xs btn-subtle" onClick={() => void b.command(army, "go", target.x, target.y)}>
            Just march there
          </button>
          <button type="button" className="btn btn-xs btn-subtle" onClick={() => b.setSiege(null)}>
            Cancel
          </button>
        </div>
      </div>
    );
  }
  if (rivals) return <RivalsNotice builder={b} city={city} level={rivals} onDone={() => setRivals(null)} />;
  return (
    <>
      <div className="city-col city-col-armies">
        {b.invaders.map((r) => (
          <button key={r.id} type="button" className="city-army is-raiders" onClick={() => onFocusMap(r.x, r.y)} title={`Strength ${r.power}. Show on the map`}>
            <Swords size={13} />
            <strong>
              {r.name}, {r.count}
            </strong>
            <span>
              {r.siege > 0 && r.target_id === city.id ? `besieging the city, ${Math.round(r.siege * 100)}%`
              : r.status === "fighting" ? "in battle"
              : `${Math.max(Math.abs(r.x - city.x), Math.abs(r.y - city.y))} tiles away`}
            </span>
          </button>
        ))}
        {b.raiders.map((r) => (
          <button key={r.id} type="button" className="city-army is-raiders" onClick={() => onFocusMap(r.x, r.y)} title="Show on the map">
            <Swords size={13} />
            <strong>
              {r.count} {r.count === 1 ? "raider" : "raiders"}
            </strong>
            <span>
              {r.siege > 0 ? "plundering the city!"
              : r.status === "fighting" ? "in battle"
              : `${Math.max(Math.abs(r.x - city.x), Math.abs(r.y - city.y))} tiles away`}
            </span>
          </button>
        ))}
        {b.armies.map((x) => (
          <button
            key={x.id}
            type="button"
            className={`city-army ${x.id === a?.id ? "is-on" : ""}`}
            aria-pressed={x.id === a?.id}
            title={`${unitText(x.units)} · strength ${x.power} · ${x.kills} beaten, ${x.losses} lost`}
            onClick={() => {
              b.setSelectedArmyId(x.id);
              onFocusMap(x.x, x.y);
            }}
          >
            <Flag size={13} />
            <span className="city-army-text">
              <strong>{x.name}</strong>
              <span>{unitText(x.units)}</span>
            </span>
            <span className="city-army-status">{armyStatus(x, tick)}</span>
            <span className="meter-track" title={`Health ${Math.round(x.health * 100)}%`}>
              <span className="meter-fill" style={{ width: `${Math.round(x.health * 100)}%`, backgroundColor: x.health < 0.45 ? "#EF4444" : "#34D399" }} />
            </span>
          </button>
        ))}
        {a ? (
          <>
            <div className="city-row city-actions">
              <button
                type="button"
                className={`btn btn-xs ${sending ? "btn-gold" : "btn-subtle"}`}
                aria-pressed={sending}
                onClick={() => b.setTool(sending ? null : { kind: "send" })}
                title="Then click a place, a monster, raiders or another city"
              >
                <MapPin size={12} /> Send
              </button>
              <button type="button" className="btn btn-xs btn-subtle" onClick={() => void b.command(a, "stop")}>
                <Shield size={12} /> Hold here
              </button>
              <button type="button" className="btn btn-xs btn-subtle" disabled={Boolean(home) && a.order === "guard"} onClick={() => void b.command(a, "return")}>
                <Home size={12} /> Go home
              </button>
              <button
                type="button"
                className={`btn btn-xs ${disbanding === a.id ? "btn-danger" : "btn-subtle"}`}
                disabled={!home}
                title={home ? "Soldiers become villagers again" : "Bring them home first"}
                onBlur={() => setDisbanding(null)}
                onClick={() => {
                  if (disbanding !== a.id) return setDisbanding(a.id);
                  setDisbanding(null);
                  void b.order({ intervention_type: "disband_army", target_settlement_id: city.id, army_id: a.id });
                }}
              >
                <Trash2 size={12} /> {disbanding === a.id ? "Confirm" : "Disband"}
              </button>
            </div>
            <span className="muted city-small">
              {sending ? "Click where they should go: a place, a monster, raiders or another city."
              : a.note || (home ? "Right-click the map to send them. Hurt soldiers heal at home." : `Carrying ${a.food} food and ${a.water} water.`)}
            </span>
          </>
        ) : (
          <div className="city-empty">
            <strong>No army yet</strong>
            <span className="muted">Train soldiers from your own residents. They stop working while they serve, and eat from the city's stores.</span>
          </div>
        )}
      </div>
      <TrainColumn builder={b} city={city} onRivals={setRivals} />
    </>
  );
}

const RIVAL_LEVELS: Array<[RivalLevel, string]> = [["off", "Off"], ["cautious", "Cautious"], ["bold", "Bold"]];

/** What changes when other realms start to act, before the player agrees to it. */
function RivalsNotice({ builder: b, city, level, onDone }: { builder: CityBuilder; city: SettlementData; level: RivalLevel; onDone: () => void }) {
  const mine = b.cities.filter((c) => c.id === city.id || (city.polity_id && c.polity_id === city.polity_id));
  const on = level !== "off";
  return (
    <div className="city-notice">
      {on ? (
        <p>
          <strong>Play against rival kingdoms?</strong> You will lead {city.polity_name ?? city.name} ({mine.map((c) => c.name).join(", ")}). All other realms
          raise walls and armies and go to war by themselves, also against you. They leave everyone in peace for the first {level === "bold" ? "season" : "two seasons"}.
          {level === "bold" && "Once a year, weaker neighbours may join forces against you. Treaties hold them back for two or three years. "}
          Cities you lose join the winner.
        </p>
      ) : (
        <p>
          <strong>Turn rival kingdoms off?</strong> Their armies go home and disband. Cities stay with whoever holds them now, and you can manage every city again.
        </p>
      )}
      <div className="city-row">
        <button
          type="button"
          className={`btn btn-xs ${on ? "btn-danger" : "btn-gold"}`}
          onClick={() => {
            onDone();
            void b.order({ intervention_type: "set_rivals", target_settlement_id: city.id, rivals: level });
          }}
        >
          {on ? <Swords size={12} /> : <Check size={12} />} {on ? "Start" : "Turn off"}
        </button>
        <button type="button" className="btn btn-xs btn-subtle" onClick={onDone}>
          Cancel
        </button>
      </div>
    </div>
  );
}

/** A city of another realm: what is known about it, and what can be done about it. */
function RivalColumn({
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
  const war = b.warWith(city.polity_id);
  const home = b.cities.find((c) => b.rivalry?.city_ids.includes(c.id) && c.is_capital) ?? b.cities.find((c) => b.rivalry?.city_ids.includes(c.id));
  const walls = b.cityBuildings.filter((x) => ["palisade", "stone_wall", "gate"].includes(x.building_type) && x.status !== "under_construction").length;
  const towers = b.cityBuildings.filter((x) => x.building_type === "watchtower" && x.status === "complete").length;
  const soldiers = b.armies.reduce((n, a) => n + a.count, 0);
  const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
  return (
    <div className="city-notice">
      <p>
        <strong>{city.name}</strong> belongs to {city.polity_name ?? "no realm"}
        {war ? <span className="text-amber">, which is at war with you</span> : ""}. It has {count(city.resident_count, "resident", "residents")}, {count(soldiers, "soldier", "soldiers")},{" "}
        {count(walls, "wall section", "wall sections")} and {count(towers, "watchtower", "watchtowers")}. To attack it, send an army from one of your own cities.
      </p>
      <div className="city-row">
        {war && (
          <button type="button" className="btn btn-xs btn-gold" onClick={() => void b.order({ intervention_type: "offer_peace", target_settlement_id: city.id })}>
            <Flag size={12} /> Offer peace
          </button>
        )}
        {home && (
          <button
            type="button"
            className="btn btn-xs btn-subtle"
            onClick={() => {
              onSelectSettlement(home.id);
              onFocusMap(home.x, home.y);
            }}
          >
            <Home size={12} /> Back to {home.name}
          </button>
        )}
      </div>
    </div>
  );
}

function TrainColumn({ builder: b, city, onRivals }: { builder: CityBuilder; city: SettlementData; onRivals: (level: RivalLevel) => void }) {
  const units = b.options?.units ?? [];
  const recruits = b.options?.recruits ?? 0;
  const block = units.length > 0 && units.every((u) => u.blocked_reason) ? units[0].blocked_reason : null;
  const train = (unit: string, n: number) =>
    void b.order({ intervention_type: "train_soldiers", target_settlement_id: city.id, unit_type: unit, population_count: n, army_id: b.selectedArmy?.id, free: b.free });
  return (
    <div className="city-col city-col-train">
      <div className="city-row">
        <strong>Train soldiers</strong>
        <span className="muted city-small">{recruits} free to serve</span>
      </div>
      {block ? (
        <div className="city-row city-block">
          <span className="text-amber">{block}</span>
          {!b.cityBuildings.some((x) => x.building_type === "barracks") && (
            <button type="button" className="btn btn-xs btn-subtle" onClick={() => b.setPage("defence")}>
              <Shield size={12} /> Defence page
            </button>
          )}
        </div>
      ) : (
        units.map((u) => {
          const most = (n: number) => u.blocked_reason === null && recruits >= n && Object.entries(u.cost).every(([m, q]) => city.reserves[m as "food"] >= q * n);
          return (
            <div key={u.unit} className="city-unit" title={u.blocked_reason ?? u.description}>
              <span>{u.name}</span>
              {u.blocked_reason ? <span className="text-amber city-small">{u.blocked_reason}</span> : <Cost cost={u.cost} missing={u.missing} />}
              {[1, 5].map((n) => (
                <button key={n} type="button" className="btn btn-xs btn-subtle" disabled={!most(n)} onClick={() => train(u.unit, n)} aria-label={`Train ${n} ${u.name}`}>
                  +{n}
                </button>
              ))}
            </div>
          );
        })
      )}
      <label className="city-check city-rivals" title="Other realms build defences, raise armies and go to war by themselves">
        Rival kingdoms
        <select
          className="select-input"
          value={b.rivalry?.level ?? "off"}
          onChange={(e) => {
            e.currentTarget.blur();
            onRivals(e.target.value as RivalLevel);
          }}
        >
          {RIVAL_LEVELS.map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className="city-check" title="Raids start about a season after you turn this on, and each one is bigger than the last">
        <input
          type="checkbox"
          checked={city.management.raids}
          onChange={(e) => void b.order({ intervention_type: "set_raids", target_settlement_id: city.id, raids: e.target.checked })}
        />
        Raiders may attack {city.name}
      </label>
    </div>
  );
}
