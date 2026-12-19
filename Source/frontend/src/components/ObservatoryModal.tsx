import { useCallback, useEffect, useState } from "react";
import { BarChart3, Download, FileCode2, FileJson, FileText, Search, X } from "lucide-react";
import { api } from "../api/client";
import type {
  ChronicleEntryData,
  CivilizationAnalyticsResponse,
  DeathRecordsResponse,
  EventSearchResponse,
  WorldMetadata,
} from "../types/simulation";

interface ObservatoryModalProps {
  open: boolean;
  world: WorldMetadata | null;
  onClose: () => void;
}

type ObsTab = "analytics" | "deaths" | "history" | "exports";

function buildPolyline(
  points: number[],
  width: number,
  height: number,
  maxVal: number,
  minVal = 0
): string {
  if (points.length === 0) return "";
  const padX = 8;
  const padY = 10;
  const usableW = Math.max(1, width - padX * 2);
  const usableH = Math.max(1, height - padY * 2);
  const span = Math.max(0.0001, maxVal - minVal);
  return points
    .map((v, idx) => {
      const x = padX + (points.length === 1 ? usableW / 2 : (idx / (points.length - 1)) * usableW);
      const y = height - padY - ((v - minVal) / span) * usableH;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

function triggerOfflineDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function ObservatoryModal({ open, world, onClose }: ObservatoryModalProps) {
  const [tab, setTab] = useState<ObsTab>("analytics");
  const [analytics, setAnalytics] = useState<CivilizationAnalyticsResponse | null>(null);
  const [chronicles, setChronicles] = useState<ChronicleEntryData[]>([]);
  const [eventRes, setEventRes] = useState<EventSearchResponse | null>(null);
  const [deathRes, setDeathRes] = useState<DeathRecordsResponse | null>(null);
  const [deathQuery, setDeathQuery] = useState("");
  const [deathCause, setDeathCause] = useState("ALL");
  const [deathSpecies, setDeathSpecies] = useState("ALL");
  const [deathPage, setDeathPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Search filters
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("ALL");
  const [sourceKind, setSourceKind] = useState("all");
  const [minTick, setMinTick] = useState("");
  const [maxTick, setMaxTick] = useState("");
  const [page, setPage] = useState(1);

  const loadAnalytics = useCallback(async () => {
    if (!world) return;
    setLoading(true);
    setError(null);
    try {
      const [ana, chs, dths] = await Promise.all([
        api.getCivilizationAnalytics(),
        api.listChronicles(30),
        api.searchDeaths({ page: 1, limit: 40 }),
      ]);
      setAnalytics(ana);
      setChronicles(chs);
      setDeathRes(dths);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load civilization analytics.");
    } finally {
      setLoading(false);
    }
  }, [world]);

  const runEventSearch = useCallback(
    async (targetPage = 1) => {
      if (!world) return;
      setLoading(true);
      setError(null);
      try {
        const res = await api.searchEvents({
          query: query.trim() || undefined,
          category: category !== "ALL" ? category : undefined,
          source_kind: sourceKind !== "all" ? sourceKind : undefined,
          min_tick: minTick.trim() ? Number(minTick) : undefined,
          max_tick: maxTick.trim() ? Number(maxTick) : undefined,
          page: targetPage,
          limit: 40,
        });
        setEventRes(res);
        setPage(targetPage);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to search historical events.");
      } finally {
        setLoading(false);
      }
    },
    [world, query, category, sourceKind, minTick, maxTick]
  );

  useEffect(() => {
    if (!open || !world) return;
    void loadAnalytics();
    void runEventSearch(1);
  }, [open, world?.id, loadAnalytics]);

  if (!open) return null;

  const popHist = analytics?.population_history ?? [];
  const climHist = analytics?.climate_history ?? [];
  const maxPop = Math.max(
    10,
    ...popHist.map((p) => Math.max(p.living, p.deceased, p.families))
  );
  const categories = ["ALL", ...Object.keys(analytics?.event_category_counts ?? {})];

  const handleExportMarkdown = () => {
    if (!world || !analytics) return;
    const lines: string[] = [
      `# Project Prometheus — Civilization Report: ${analytics.world_name}`,
      "",
      `- **World ID**: \`${analytics.world_id}\``,
      `- **Seed**: \`${world.seed}\``,
      `- **Scale**: \`${analytics.width}×${analytics.height}\``,
      `- **Theme**: \`${world.world_theme}\``,
      `- **Simulation Date**: Year ${analytics.year} (Tick ${analytics.tick})`,
      `- **World Hash**: \`${world.world_hash}\``,
      `- **Simulation Hash**: \`${world.simulation_hash}\``,
      "",
      "## Species Distribution",
      ...Object.entries(analytics.species_living).map(
        ([sp, cnt]) =>
          `- **${sp}**: ${cnt} living (${analytics.species_deceased[sp] ?? 0} deceased)`
      ),
      "",
      "## Causes of Death",
      ...(Object.keys(analytics.deaths_by_cause).length > 0
        ? Object.entries(analytics.deaths_by_cause).map(([k, v]) => `- **${k}**: ${v}`)
        : ["- None recorded"]),
      "",
      "## Top Bloodlines",
      ...(analytics.top_bloodlines.length > 0
        ? analytics.top_bloodlines.map(
            (b) =>
              `- **House ${b.surname}** (${b.species_id}): ${b.living} living / ${b.deceased} deceased · Gen ${b.max_generation} · Treasury ${b.treasury_copper}c`
          )
        : ["- No bloodlines recorded yet"]),
      "",
      "## Saved Chronicles",
      ...(chronicles.length > 0
        ? chronicles.flatMap((c) => [
            `### ${c.title} (Ticks ${c.start_tick}–${c.end_tick})`,
            c.narrative_text,
            "",
          ])
        : ["- No chronicles generated yet."]),
    ];
    const safe = analytics.world_name.replace(/[^a-zA-Z0-9_-]+/g, "_").slice(0, 32);
    triggerOfflineDownload(
      `${safe}_Y${analytics.year}_report.md`,
      lines.join("\n"),
      "text/markdown;charset=utf-8"
    );
  };

  const handleExportHtml = () => {
    if (!world || !analytics) return;
    const speciesRows = Object.entries(analytics.species_living)
      .map(
        ([sp, cnt]) =>
          `<tr><td>${escapeHtml(sp)}</td><td>${cnt}</td><td>${analytics.species_deceased[sp] ?? 0}</td></tr>`
      )
      .join("");
    const bloodRows = analytics.top_bloodlines
      .map(
        (b) =>
          `<tr><td>House ${escapeHtml(b.surname)}</td><td>${escapeHtml(b.species_id)}</td><td>${b.living}</td><td>${b.deceased}</td><td>Gen ${b.max_generation}</td></tr>`
      )
      .join("");
    const chronBlocks = chronicles
      .map(
        (c) =>
          `<section class="card"><h3>${escapeHtml(c.title)} <small>(Ticks ${c.start_tick}–${c.end_tick})</small></h3><pre>${escapeHtml(c.narrative_text)}</pre></section>`
      )
      .join("");
    const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Prometheus Report — ${escapeHtml(analytics.world_name)}</title>
<style>
body{background:#070b12;color:#e2e8f0;font-family:Segoe UI,Consolas,monospace;margin:28px;line-height:1.5}
h1,h2,h3{color:#22d3ee;margin-top:20px} .meta{color:#94a3b8;font-size:13px}
table{width:100%;border-collapse:collapse;margin:10px 0} th,td{border:1px solid #1e293b;padding:6px 10px;text-align:left}
th{background:#0f172a;color:#38bdf8} .card{background:#0d1422;border:1px solid #1e293b;padding:14px;margin:12px 0;border-radius:6px}
pre{white-space:pre-wrap;font-family:inherit;color:#cbd5e1}
</style></head><body>
<h1>Project Prometheus — Offline Civilization Report</h1>
<p class="meta"><strong>${escapeHtml(analytics.world_name)}</strong> · Seed ${escapeHtml(world.seed)} · ${analytics.width}×${analytics.height} · Year ${analytics.year} (Tick ${analytics.tick}) · Theme ${escapeHtml(world.world_theme)}</p>
<h2>Species Demographics</h2>
<table><thead><tr><th>Species</th><th>Living</th><th>Deceased</th></tr></thead><tbody>${speciesRows || "<tr><td colspan='3'>Uninhabited</td></tr>"}</tbody></table>
<h2>Leading Bloodlines</h2>
<table><thead><tr><th>House</th><th>Species</th><th>Living</th><th>Deceased</th><th>Max Gen</th></tr></thead><tbody>${bloodRows || "<tr><td colspan='5'>None</td></tr>"}</tbody></table>
<h2>Recorded Chronicles</h2>
${chronBlocks || "<p class='meta'>No chronicles generated yet.</p>"}
</body></html>`;
    const safe = analytics.world_name.replace(/[^a-zA-Z0-9_-]+/g, "_").slice(0, 32);
    triggerOfflineDownload(
      `${safe}_Y${analytics.year}_report.html`,
      html,
      "text/html;charset=utf-8"
    );
  };

  const handleExportJson = () => {
    if (!world || !analytics) return;
    const payload = {
      exported_offline: true,
      world,
      analytics,
      chronicles,
      recent_events_sample: eventRes?.items ?? [],
    };
    const safe = analytics.world_name.replace(/[^a-zA-Z0-9_-]+/g, "_").slice(0, 32);
    triggerOfflineDownload(
      `${safe}_Y${analytics.year}_analytics.json`,
      JSON.stringify(payload, null, 2),
      "application/json;charset=utf-8"
    );
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel modal-wide"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Historical Observatory"
      >
        <div className="modal-header">
          <div className="modal-title-group">
            <BarChart3 size={16} className="text-cyan" />
            <h3>HISTORICAL OBSERVATORY &amp; ANALYTICS</h3>
            {world && (
              <span className="badge badge-cyan mono-value">
                {world.name} · {world.width}×{world.height}
              </span>
            )}
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close Observatory">
            <X size={16} />
          </button>
        </div>

        <div className="modal-tabs">
          <button
            type="button"
            className={`modal-tab ${tab === "analytics" ? "active" : ""}`}
            onClick={() => setTab("analytics")}
          >
            Population &amp; Analytics
          </button>
          <button
            type="button"
            className={`modal-tab ${tab === "deaths" ? "active" : ""}`}
            onClick={() => setTab("deaths")}
          >
            Death Records ({deathRes?.total ?? 0})
          </button>
          <button
            type="button"
            className={`modal-tab ${tab === "history" ? "active" : ""}`}
            onClick={() => setTab("history")}
          >
            Global Event Search ({eventRes?.total ?? 0})
          </button>
          <button
            type="button"
            className={`modal-tab ${tab === "exports" ? "active" : ""}`}
            onClick={() => setTab("exports")}
          >
            Offline Exports
          </button>
        </div>

        <div className="modal-body">
          {!world && <p className="muted">Load or generate a world to view analytics.</p>}
          {error && <div className="alert-banner alert-error">{error}</div>}
          {loading && !analytics && <p className="muted">Loading telemetry...</p>}

          {world && analytics && tab === "analytics" && (
            <div className="obs-grid">
              <div className="obs-card" style={{ gridColumn: "1 / -1" }}>
                <div className="obs-card-title">POPULATION OBSERVATORY — DEMOGRAPHICS &amp; ANCESTRY</div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 8, marginBottom: 10 }}>
                  <div className="metric-box">
                    <span className="metric-label">TOTAL BIRTHS</span>
                    <span className="metric-value text-cyan">{analytics.total_births ?? 0}</span>
                  </div>
                  <div className="metric-box">
                    <span className="metric-label">TOTAL DEATHS</span>
                    <span className="metric-value text-amber">{analytics.total_deaths ?? 0}</span>
                  </div>
                  <div className="metric-box">
                    <span className="metric-label">ACTIVE PARTNERSHIPS</span>
                    <span className="metric-value text-emerald">{analytics.partnerships_active ?? 0}</span>
                  </div>
                  <div className="metric-box">
                    <span className="metric-label">HERITAGE LINEAGES</span>
                    <span className="metric-value text-violet">
                      {Object.keys(analytics.heritage_living ?? {}).length}
                    </span>
                  </div>
                </div>
                {analytics.heritage_living && Object.keys(analytics.heritage_living).length > 0 && (
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {Object.entries(analytics.heritage_living)
                      .sort((a, b) => b[1] - a[1])
                      .map(([hLabel, hCnt]) => (
                        <span key={hLabel} className="panel-tag mono-value">
                          {hLabel}: {hCnt}
                        </span>
                      ))}
                  </div>
                )}
              </div>

              <div className="obs-card">
                <div className="obs-card-title">POPULATION &amp; BLOODLINE TRAJECTORY</div>
                {popHist.length > 0 ? (
                  <svg viewBox="0 0 420 130" className="obs-svg-chart">
                    <polyline
                      fill="none"
                      stroke="#22D3EE"
                      strokeWidth="2"
                      points={buildPolyline(
                        popHist.map((p) => p.living),
                        420,
                        130,
                        maxPop
                      )}
                    />
                    <polyline
                      fill="none"
                      stroke="#F59E0B"
                      strokeWidth="1.6"
                      strokeDasharray="4,2"
                      points={buildPolyline(
                        popHist.map((p) => p.deceased),
                        420,
                        130,
                        maxPop
                      )}
                    />
                    <polyline
                      fill="none"
                      stroke="#A78BFA"
                      strokeWidth="1.5"
                      points={buildPolyline(
                        popHist.map((p) => p.families),
                        420,
                        130,
                        maxPop
                      )}
                    />
                  </svg>
                ) : (
                  <p className="muted small">Awaken souls and advance ticks to plot population curves.</p>
                )}
                <div className="obs-legend mono-value">
                  <span style={{ color: "#22D3EE" }}>● Living</span>
                  <span style={{ color: "#F59E0B" }}>┈ Deceased</span>
                  <span style={{ color: "#A78BFA" }}>● Families</span>
                  <span className="muted">Samples: {popHist.length}</span>
                </div>
              </div>

              <div className="obs-card">
                <div className="obs-card-title">PLANETARY CLIMATE CURVES</div>
                {climHist.length > 0 ? (
                  <svg viewBox="0 0 420 130" className="obs-svg-chart">
                    <polyline
                      fill="none"
                      stroke="#38BDF8"
                      strokeWidth="1.8"
                      points={buildPolyline(
                        climHist.map((c) => c.north_temperature),
                        420,
                        130,
                        1,
                        0
                      )}
                    />
                    <polyline
                      fill="none"
                      stroke="#34D399"
                      strokeWidth="1.8"
                      points={buildPolyline(
                        climHist.map((c) => c.equator_temperature),
                        420,
                        130,
                        1,
                        0
                      )}
                    />
                    <polyline
                      fill="none"
                      stroke="#FB923C"
                      strokeWidth="1.8"
                      points={buildPolyline(
                        climHist.map((c) => c.south_temperature),
                        420,
                        130,
                        1,
                        0
                      )}
                    />
                  </svg>
                ) : (
                  <p className="muted small">No climate history recorded yet.</p>
                )}
                <div className="obs-legend mono-value">
                  <span style={{ color: "#38BDF8" }}>● North Temp</span>
                  <span style={{ color: "#34D399" }}>● Equator</span>
                  <span style={{ color: "#FB923C" }}>● South Temp</span>
                  <span className="muted">Samples: {climHist.length}</span>
                </div>
              </div>

              <div className="obs-card">
                <div className="obs-card-title">SPECIES &amp; MORTALITY</div>
                <div className="obs-kv-list mono-value">
                  {Object.entries(analytics.species_living).length > 0 ? (
                    Object.entries(analytics.species_living).map(([sp, cnt]) => (
                      <div key={sp} className="obs-kv-row">
                        <span>{sp}</span>
                        <span>
                          <strong className="text-cyan">{cnt}</strong> alive ·{" "}
                          <span className="muted">{analytics.species_deceased[sp] ?? 0} dec</span>
                        </span>
                      </div>
                    ))
                  ) : (
                    <span className="muted">No living population</span>
                  )}
                </div>
                {Object.keys(analytics.deaths_by_cause).length > 0 && (
                  <>
                    <div className="obs-subhead">DEATHS BY CAUSE</div>
                    <div className="obs-pill-row mono-value">
                      {Object.entries(analytics.deaths_by_cause).map(([cause, n]) => (
                        <span key={cause} className="mini-pill">
                          {cause}: {n}
                        </span>
                      ))}
                    </div>
                  </>
                )}
              </div>

              <div className="obs-card">
                <div className="obs-card-title">CIVILIZATION, ECONOMY &amp; ARCANA</div>
                <div className="obs-kv-list mono-value">
                  <div className="obs-kv-row">
                    <span>Currency Supply</span>
                    <strong>{analytics.economy_metrics.total_currency_copper ?? 0}c</strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Trade Routes / Markets</span>
                    <strong>
                      {analytics.economy_metrics.active_trade_routes ?? 0} /{" "}
                      {analytics.economy_metrics.active_markets ?? 0}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Awakened Mages / Spells Cast</span>
                    <strong>
                      {analytics.arcana_metrics.awakened_living ?? 0} /{" "}
                      {analytics.arcana_metrics.total_spells_cast ?? 0}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Sci / Arcane Techs</span>
                    <strong>
                      {analytics.arcana_metrics.scientific_techs_discovered ?? 0} /{" "}
                      {analytics.arcana_metrics.arcane_techs_discovered ?? 0}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Quests Completed / Monsters Slain</span>
                    <strong>
                      {analytics.legends_metrics.completed_quests ?? 0} /{" "}
                      {analytics.legends_metrics.monsters_defeated_total ?? 0}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Otherworlders / Hall Entries</span>
                    <strong>
                      {analytics.otherworld_metrics.otherworlders_total ?? 0} /{" "}
                      {analytics.otherworld_metrics.hall_of_legends_count ?? 0}
                    </strong>
                  </div>
                </div>
              </div>

              <div className="obs-card obs-span-2">
                <div className="obs-card-title">LEADING BLOODLINES &amp; DYNASTIES</div>
                {analytics.top_bloodlines.length > 0 ? (
                  <table className="data-table mono-value">
                    <thead>
                      <tr>
                        <th>House</th>
                        <th>Species</th>
                        <th>Living</th>
                        <th>Deceased</th>
                        <th>Max Gen</th>
                        <th>Treasury</th>
                      </tr>
                    </thead>
                    <tbody>
                      {analytics.top_bloodlines.map((b) => (
                        <tr key={b.family_id}>
                          <td>House {b.surname}</td>
                          <td>{b.species_id}</td>
                          <td className="text-cyan">{b.living}</td>
                          <td className="muted">{b.deceased}</td>
                          <td>G{b.max_generation}</td>
                          <td>{b.treasury_copper}c</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="muted small">No families formed yet.</p>
                )}
              </div>
            </div>
          )}

          {world && tab === "deaths" && (
            <div className="obs-card">
              <div className="obs-card-title">SEARCHABLE DEATH RECORDS &amp; MEMORIAL ARCHIVE</div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
                <input
                  type="text"
                  className="text-input"
                  placeholder="Search by name, house, settlement, cause, title..."
                  value={deathQuery}
                  onChange={(e) => setDeathQuery(e.target.value)}
                  style={{ flex: 2, minWidth: 180 }}
                />
                <select
                  className="select-input"
                  value={deathCause}
                  onChange={(e) => setDeathCause(e.target.value)}
                  style={{ flex: 1, minWidth: 130 }}
                >
                  <option value="ALL">All Causes</option>
                  {Object.entries(deathRes?.causes_summary ?? {})
                    .sort((a, b) => b[1] - a[1])
                    .map(([causeKey, cnt]) => (
                      <option key={causeKey} value={causeKey}>
                        {causeKey} ({cnt})
                      </option>
                    ))}
                </select>
                <select
                  className="select-input"
                  value={deathSpecies}
                  onChange={(e) => setDeathSpecies(e.target.value)}
                  style={{ flex: 1, minWidth: 120 }}
                >
                  <option value="ALL">All Species</option>
                  {Object.keys(analytics?.species_deceased ?? {}).map((sp) => (
                    <option key={sp} value={sp}>
                      {sp}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-cyan btn-sm"
                  onClick={async () => {
                    setDeathPage(1);
                    const res = await api.searchDeaths({
                      query: deathQuery,
                      cause: deathCause,
                      species_id: deathSpecies,
                      page: 1,
                      limit: 40,
                    });
                    setDeathRes(res);
                  }}
                >
                  <Search size={12} /> Search
                </button>
              </div>
              {!deathRes || deathRes.items.length === 0 ? (
                <div className="empty-box">No matching death records found in this world&apos;s memorial archives.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 380, overflowY: "auto" }}>
                  {deathRes.items.map((d) => (
                    <div key={d.citizen_id} className="civic-item-card" style={{ cursor: "default" }}>
                      <div className="civic-item-top">
                        <span className="civic-item-name">
                          {d.name} {d.family_surname ? `· House ${d.family_surname}` : ""}
                        </span>
                        <span className="civic-tier-pill mono-value" style={{ color: "#FB7185", borderColor: "#F43F5E66" }}>
                          {d.cause_of_death}
                        </span>
                      </div>
                      <div className="civic-item-meta mono-value muted">
                        <span>{d.heritage_label || d.species_id}</span>
                        <span>·</span>
                        <span>Age {d.age_years}y ({d.life_stage})</span>
                        <span>·</span>
                        <span>Died Y{d.death_year} (T{d.death_tick})</span>
                        <span>·</span>
                        <span>
                          {d.home_settlement_name ? `${d.home_settlement_name} ` : ""}({d.x}, {d.y})
                        </span>
                      </div>
                      {d.associated_events.length > 0 && (
                        <div className="muted" style={{ fontSize: 10.5, marginTop: 4 }}>
                          {d.associated_events.slice(0, 2).join(" | ")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
              {deathRes && deathRes.pages > 1 && (
                <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8 }}>
                  <button
                    type="button"
                    className="btn btn-subtle btn-xs"
                    disabled={deathPage <= 1}
                    onClick={async () => {
                      const next = Math.max(1, deathPage - 1);
                      setDeathPage(next);
                      setDeathRes(await api.searchDeaths({ query: deathQuery, cause: deathCause, species_id: deathSpecies, page: next, limit: 40 }));
                    }}
                  >
                    Prev
                  </button>
                  <span className="mono-value muted" style={{ fontSize: 11 }}>
                    Page {deathRes.page} / {deathRes.pages} ({deathRes.total} records)
                  </span>
                  <button
                    type="button"
                    className="btn btn-subtle btn-xs"
                    disabled={deathPage >= deathRes.pages}
                    onClick={async () => {
                      const next = Math.min(deathRes.pages, deathPage + 1);
                      setDeathPage(next);
                      setDeathRes(await api.searchDeaths({ query: deathQuery, cause: deathCause, species_id: deathSpecies, page: next, limit: 40 }));
                    }}
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          )}

          {world && tab === "history" && (
            <div className="obs-history-wrap">
              <div className="obs-filter-bar">
                <input
                  type="text"
                  className="text-input"
                  placeholder="Search full SQLite event archive..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") void runEventSearch(1);
                  }}
                />
                <select
                  className="select-input"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  {categories.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
                <select
                  className="select-input"
                  value={sourceKind}
                  onChange={(e) => setSourceKind(e.target.value)}
                >
                  <option value="all">All Sources</option>
                  <option value="organic">Organic Only</option>
                  <option value="intervention">Interventions Only</option>
                </select>
                <input
                  type="number"
                  className="text-input input-narrow"
                  placeholder="Min tick"
                  value={minTick}
                  onChange={(e) => setMinTick(e.target.value)}
                />
                <input
                  type="number"
                  className="text-input input-narrow"
                  placeholder="Max tick"
                  value={maxTick}
                  onChange={(e) => setMaxTick(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => void runEventSearch(1)}
                >
                  <Search size={13} /> Search
                </button>
              </div>

              <div className="obs-event-list">
                {(eventRes?.items ?? []).map((ev) => (
                  <div key={ev.id} className="obs-event-row">
                    <span className="mono-value muted">T{ev.tick}</span>
                    <span className="mini-pill">{ev.category}</span>
                    {ev.source_kind === "intervention" && (
                      <span className="mini-pill pill-amber">INTERVENTION</span>
                    )}
                    <span className="obs-event-msg">{ev.message}</span>
                  </div>
                ))}
                {eventRes && eventRes.items.length === 0 && (
                  <p className="muted">No historical events match the current filter.</p>
                )}
              </div>

              {eventRes && eventRes.pages > 1 && (
                <div className="pager-bar mono-value">
                  <button
                    type="button"
                    className="btn btn-ghost"
                    disabled={page <= 1}
                    onClick={() => void runEventSearch(page - 1)}
                  >
                    Prev
                  </button>
                  <span>
                    Page {eventRes.page} / {eventRes.pages} ({eventRes.total} events)
                  </span>
                  <button
                    type="button"
                    className="btn btn-ghost"
                    disabled={page >= eventRes.pages}
                    onClick={() => void runEventSearch(page + 1)}
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          )}

          {world && analytics && tab === "exports" && (
            <div className="obs-exports-grid">
              <div className="obs-card">
                <div className="obs-card-title">100% OFFLINE REPORT EXPORTS</div>
                <p className="muted small">
                  Generated locally in your browser from live SQLite telemetry with zero external services or uploads.
                </p>
                <div className="export-actions-row">
                  <button type="button" className="btn btn-primary" onClick={handleExportMarkdown}>
                    <FileText size={14} /> Download Markdown (.md)
                  </button>
                  <button type="button" className="btn btn-primary" onClick={handleExportHtml}>
                    <FileCode2 size={14} /> Download Standalone HTML (.html)
                  </button>
                  <button type="button" className="btn btn-ghost" onClick={handleExportJson}>
                    <FileJson size={14} /> Download Analytics JSON (.json)
                  </button>
                  <a
                    className="btn btn-ghost"
                    href={api.exportArchiveUrl(world.id)}
                    download
                  >
                    <Download size={14} /> Export World Snapshot (.promworld.zip)
                  </a>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
