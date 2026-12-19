import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Search, Users } from "lucide-react";
import { api } from "../api/client";
import type {
  CitizenData,
  LifeStageType,
  PopulationSummary,
  SpeciesConfig,
} from "../types/simulation";
import { ACTION_LABELS, LIFE_STAGE_LABELS, formatAgeYears } from "../utils/mapColors";

interface CitizenDirectoryProps {
  worldId: string | null;
  tick: number;
  population: PopulationSummary;
  speciesList: SpeciesConfig[];
  speciesMap: Record<string, SpeciesConfig>;
  selectedCitizenId: string | null;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
}

const PAGE_LIMIT = 50;

export function CitizenDirectory({
  worldId,
  tick,
  population,
  speciesList,
  speciesMap,
  selectedCitizenId,
  onSelectCitizenId,
}: CitizenDirectoryProps) {
  const [search, setSearch] = useState("");
  const [speciesFilter, setSpeciesFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<"all" | "alive" | "deceased">("alive");
  const [stageFilter, setStageFilter] = useState<string>("all");
  const [genFilter, setGenFilter] = useState<string>("all");
  const [page, setPage] = useState(1);

  const [items, setItems] = useState<CitizenData[]>([]);
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(1);
  const [loading, setLoading] = useState(false);

  // Reset to page 1 when filters change
  useEffect(() => {
    setPage(1);
  }, [search, speciesFilter, statusFilter, stageFilter, genFilter, worldId]);

  useEffect(() => {
    if (!worldId || !population.awakened) {
      setItems([]);
      setTotal(0);
      setPages(1);
      return;
    }
    let cancelled = false;
    setLoading(true);
    const timer = window.setTimeout(() => {
      void api
        .listCitizensPaged({
          species_id: speciesFilter === "all" ? undefined : speciesFilter,
          life_status: statusFilter === "all" ? undefined : statusFilter,
          life_stage: stageFilter === "all" ? undefined : stageFilter,
          generation: genFilter === "all" ? undefined : Number(genFilter),
          search: search.trim() || undefined,
          page,
          limit: PAGE_LIMIT,
        })
        .then((res) => {
          if (cancelled) return;
          setItems(res.items);
          setTotal(res.total);
          setPages(res.pages);
        })
        .catch(() => {
          // ignore transient refresh errors
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 60);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [worldId, tick, population.awakened, population.living, population.deceased, speciesFilter, statusFilter, stageFilter, genFilter, search, page]);

  if (!population.awakened) {
    return (
      <div className="empty-box">
        This world is currently uninhabited. Use <strong>Awaken First Generation</strong> in the left
        dock when you are ready to introduce autonomous souls.
      </div>
    );
  }

  const maxGen = Math.max(1, population.max_generation || 1);
  const genOptions = Array.from({ length: maxGen }, (_, i) => i + 1);

  return (
    <div className="directory-wrap">
      <div className="pop-summary-box">
        <div className="pop-totals mono-value">
          <span className="text-emerald">ALIVE: {population.living}</span>
          <span className="text-amber">ARCHIVED: {population.deceased}</span>
          <span className="text-gold">FAMILIES: {population.active_families}</span>
        </div>

        <div className="species-bars">
          {speciesList.map((sp) => {
            const aliveCnt = population.species_living[sp.id] ?? 0;
            const deadCnt = population.species_deceased[sp.id] ?? 0;
            if (aliveCnt === 0 && deadCnt === 0) return null;
            const pct = population.living > 0 ? (aliveCnt / population.living) * 100 : 0;
            return (
              <div key={sp.id} className="species-bar-row">
                <span className="species-bar-name">
                  <span className="species-dot" style={{ backgroundColor: sp.color }} />
                  {sp.name}
                </span>
                <div className="meter-track">
                  <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: sp.color }} />
                </div>
                <span className="mono-value species-bar-val">
                  {aliveCnt}
                  {deadCnt > 0 && <em className="muted"> (-{deadCnt})</em>}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      <div className="dir-filters">
        <div className="search-box">
          <Search size={13} className="muted" />
          <input
            type="text"
            className="search-input"
            placeholder="Search name, house, class, or ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="filter-row">
          <select
            className="filter-select"
            value={speciesFilter}
            onChange={(e) => setSpeciesFilter(e.target.value)}
            aria-label="Filter by species"
          >
            <option value="all">All Species</option>
            {speciesList.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <select
            className="filter-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as "all" | "alive" | "deceased")}
            aria-label="Filter by life status"
          >
            <option value="alive">Living ({population.living})</option>
            <option value="deceased">Historical / Deceased ({population.deceased})</option>
            <option value="all">All Recorded ({population.total})</option>
          </select>
        </div>

        <div className="filter-row">
          <select
            className="filter-select"
            value={stageFilter}
            onChange={(e) => setStageFilter(e.target.value)}
            aria-label="Filter by life stage"
          >
            <option value="all">All Life Stages</option>
            {(["infancy", "childhood", "adolescence", "adulthood", "elderhood"] as LifeStageType[]).map(
              (st) => (
                <option key={st} value={st}>
                  {LIFE_STAGE_LABELS[st]}
                </option>
              )
            )}
          </select>

          <select
            className="filter-select"
            value={genFilter}
            onChange={(e) => setGenFilter(e.target.value)}
            aria-label="Filter by generation"
          >
            <option value="all">All Generations</option>
            {genOptions.map((g) => (
              <option key={g} value={String(g)}>
                Generation {g}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="dir-count mono-value muted">
        <Users size={11} />
        <span>
          {loading ? "Loading..." : `${total.toLocaleString()} matched · Page ${page}/${pages}`}
        </span>
        {pages > 1 && (
          <div className="pager-btns">
            <button
              type="button"
              className="hud-icon-btn"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              aria-label="Previous page"
            >
              <ChevronLeft size={12} />
            </button>
            <button
              type="button"
              className="hud-icon-btn"
              disabled={page >= pages}
              onClick={() => setPage((p) => Math.min(pages, p + 1))}
              aria-label="Next page"
            >
              <ChevronRight size={12} />
            </button>
          </div>
        )}
      </div>

      <div className="citizen-list">
        {items.length === 0 ? (
          <div className="empty-box">No souls match the current filters.</div>
        ) : (
          items.map((c) => {
            const sp = speciesMap[c.species_id];
            const isSel = c.id === selectedCitizenId;
            const hpPct = Math.round((c.health / Math.max(1, c.max_health)) * 100);
            return (
              <button
                key={c.id}
                type="button"
                className={`citizen-row ${isSel ? "selected" : ""} ${c.life_status}`}
                onClick={() => onSelectCitizenId(c.id, { x: c.x, y: c.y })}
              >
                <div className="citizen-row-top">
                  <span className="citizen-row-name">
                    <span
                      className="species-dot"
                      style={{ backgroundColor: sp?.color ?? "#A78BFA" }}
                    />
                    {c.name}
                    <span className="mini-lv mono-value text-gold">Lv.{c.level}</span>
                  </span>
                  <span className="mono-value muted">
                    G{c.progression.generation} · {LIFE_STAGE_LABELS[c.life_stage]} ·{" "}
                    {formatAgeYears(c.age_days)}
                  </span>
                </div>
                <div className="citizen-row-bottom mono-value">
                  <span className="text-cyan">
                    {c.class_designation !== "Unawakened"
                      ? `${c.class_designation.toUpperCase()} · `
                      : ""}
                    {ACTION_LABELS[c.current_action].toUpperCase()}
                  </span>
                  <span>
                    {c.life_status === "alive"
                      ? `HP ${hpPct}% · SK:${c.skills.length}`
                      : `† ${(c.cause_of_death ?? "unknown").replace("_", " ").toUpperCase()}`}
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </div>
  );
}
