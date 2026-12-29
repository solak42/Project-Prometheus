import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Building2,
  Compass,
  Crown,
  Flag,
  Hammer,
  History,
  Landmark,
  ScrollText,
  Shield,
  Sprout,
  Users,
  Wheat,
} from "lucide-react";
import type {
  BuildingData,
  CivicSummary,
  FactionConflictData,
  GuildData,
  PolityData,
  RoadSegmentData,
  SettlementData,
  SettlementDetailResponse,
  SpeciesConfig,
} from "../types/simulation";
import {
  CROP_STATE_COLORS,
  CROP_STATE_LABELS,
  GOVERNANCE_LABELS,
  POLITY_TYPE_LABELS,
  SETTLEMENT_TIER_COLORS,
  SETTLEMENT_TIER_LABELS,
  SKILL_RANK_COLORS,
  formatCopper,
} from "../utils/mapColors";
import { api } from "../api/client";

interface CivicPanelProps {
  civic: CivicSummary;
  settlements: SettlementData[];
  polities: PolityData[];
  guilds: GuildData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  selectedSettlementId: string | null;
  tick: number;
  speciesMap: Record<string, SpeciesConfig>;
  onSelectSettlement: (settlementId: string | null) => void;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
  onFocusMap: (x: number, y: number) => void;
  onManageCity: (settlementId: string) => void;
}

type CivicSubTab = "settlements" | "polities" | "guilds" | "conflicts";

/** Original sculpted heraldic banner emblem for Kingdoms (Polities) & Guilds. */
function HeraldicBanner({
  color,
  variant = "kingdom",
  size = 18,
}: {
  color: string;
  variant?: "kingdom" | "guild";
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={Math.round(size * 1.25)}
      viewBox="0 0 20 25"
      aria-hidden="true"
      className="imperial-banner-badge"
    >
      {/* Gilded banner crossbar & finials */}
      <line x1="2" y1="2.5" x2="18" y2="2.5" stroke="#F2DA97" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="2" cy="2.5" r="1.3" fill="#E5C171" />
      <circle cx="18" cy="2.5" r="1.3" fill="#E5C171" />
      {/* Swallowtail cloth body */}
      <path
        d="M4 3.5 H16 V21.5 L10 17.5 L4 21.5 Z"
        fill={color}
        fillOpacity="0.88"
        stroke="#E5C171"
        strokeWidth="1.1"
      />
      {/* Central heraldic charge */}
      {variant === "kingdom" ? (
        <polygon points="10,6.5 11.4,9.8 14.8,10.2 12.1,12.3 12.9,15.5 10,13.7 7.1,15.5 7.9,12.3 5.2,10.2 8.6,9.8" fill="#F7E3A4" />
      ) : (
        <path d="M10 6.8 L13.6 8.6 L13.1 12.8 L10 15.2 L6.9 12.8 L6.4 8.6 Z" fill="none" stroke="#F7E3A4" strokeWidth="1.2" />
      )}
    </svg>
  );
}

export function CivicPanel({
  civic,
  settlements,
  polities,
  guilds,
  roads = [],
  conflicts = [],
  selectedSettlementId,
  tick,
  speciesMap,
  onSelectSettlement,
  onSelectCitizenId,
  onFocusMap,
  onManageCity,
}: CivicPanelProps) {
  const [subTab, setSubTab] = useState<CivicSubTab>("settlements");
  const [showRuins, setShowRuins] = useState(true);
  const [conflictQuery, setConflictQuery] = useState("");
  const [detail, setDetail] = useState<SettlementDetailResponse | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const polityMap = useMemo(() => {
    const m: Record<string, PolityData> = {};
    for (const p of polities) m[p.id] = p;
    return m;
  }, [polities]);

  const filteredSettlements = useMemo(() => {
    const list = showRuins ? settlements : settlements.filter((s) => s.status !== "abandoned");
    return [...list].sort((a, b) => {
      if (a.status === "abandoned" && b.status !== "abandoned") return 1;
      if (a.status !== "abandoned" && b.status === "abandoned") return -1;
      if (a.is_capital !== b.is_capital) return a.is_capital ? -1 : 1;
      return b.resident_count - a.resident_count || a.name.localeCompare(b.name);
    });
  }, [settlements, showRuins]);

  useEffect(() => {
    if (!selectedSettlementId) {
      setDetail(null);
      return;
    }
    let alive = true;
    setLoadingDetail(true);
    api
      .getSettlementDetail(selectedSettlementId)
      .then((res) => {
        if (alive) setDetail(res);
      })
      .catch(() => {
        if (alive) setDetail(null);
      })
      .finally(() => {
        if (alive) setLoadingDetail(false);
      });
    return () => {
      alive = false;
    };
    // The settlement list changes with every order, so a paused city still shows its latest state.
  }, [selectedSettlementId, tick, settlements]);

  const activePolities = useMemo(
    () => polities.filter((p) => p.status === "active").sort((a, b) => b.total_population - a.total_population),
    [polities]
  );

  const totalLiving = civic.settled_population + civic.nomadic_population;
  const settledPct = totalLiving > 0 ? Math.round((civic.settled_population / totalLiving) * 100) : 0;

  return (
    <div className="civic-panel">
      {/* Compact Civic Overview Strip */}
      <div className="civic-kpi-grid mono-value">
        <div className="civic-kpi">
          <span className="micro-label">SETTLEMENTS</span>
          <span className="text-emerald">
            {civic.active_settlements}
            {civic.abandoned_settlements > 0 && (
              <em className="muted" style={{ fontStyle: "normal", fontSize: 10 }}>
                {" "}
                / {civic.abandoned_settlements} ruins
              </em>
            )}
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">SETTLED / NOMAD</span>
          <span className="text-cyan">
            {settledPct}% <em className="muted" style={{ fontStyle: "normal", fontSize: 10 }}>({civic.settled_population}/{civic.nomadic_population})</em>
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">INFRA / FARMS</span>
          <span className="text-gold">
            {civic.total_buildings}
            {civic.under_construction > 0 ? `+${civic.under_construction}` : ""} · {civic.total_farms}F
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">POLITIES / GUILDS</span>
          <span className="text-violet">
            {civic.total_polities}P · {civic.active_guilds}G
          </span>
        </div>
      </div>

      {/* Sub-navigation bar */}
      <div className="civic-subtab-bar">
        <button
          type="button"
          className={`btn btn-xs ${subTab === "settlements" ? "btn-cyan" : "btn-subtle"}`}
          onClick={() => setSubTab("settlements")}
        >
          <Building2 size={11} />
          <span>Settlements ({settlements.length})</span>
        </button>
        <button
          type="button"
          className={`btn btn-xs ${subTab === "polities" ? "btn-gold" : "btn-subtle"}`}
          onClick={() => setSubTab("polities")}
        >
          <Flag size={11} />
          <span>Polities ({activePolities.length})</span>
        </button>
        <button
          type="button"
          className={`btn btn-xs ${subTab === "guilds" ? "btn-violet" : "btn-subtle"}`}
          onClick={() => setSubTab("guilds")}
        >
          <Shield size={11} />
          <span>Guilds ({guilds.length})</span>
        </button>
        <button
          type="button"
          className={`btn btn-xs ${subTab === "conflicts" ? "btn-amber" : "btn-subtle"}`}
          onClick={() => setSubTab("conflicts")}
        >
          <Compass size={11} />
          <span>Roads &amp; Wars ({roads.length}/{conflicts.length})</span>
        </button>
      </div>

      {/* SETTLEMENTS TAB */}
      {subTab === "settlements" && (
        <div className="civic-section">
          {selectedSettlementId && detail ? (
            <SettlementInspectorView
              detail={detail}
              speciesMap={speciesMap}
              loading={loadingDetail}
              onBack={() => onSelectSettlement(null)}
              onFocusMap={onFocusMap}
              onManageCity={onManageCity}
              onSelectCitizenId={onSelectCitizenId}
            />
          ) : (
            <>
              <div className="civic-list-toolbar">
                <span className="micro-label">COMMUNITY DIRECTORY</span>
                <label className="civic-toggle-label">
                  <input
                    type="checkbox"
                    checked={showRuins}
                    onChange={(e) => setShowRuins(e.target.checked)}
                  />
                  <span>Show Ruins</span>
                </label>
              </div>
              {filteredSettlements.length === 0 ? (
                <div className="empty-box">
                  No settlements have emerged yet. Cooperative souls with an established family,
                  local food, freshwater, and timber will organically found Encampments over time.
                </div>
              ) : (
                <div className="civic-card-list">
                  {filteredSettlements.map((s) => {
                    const tierColor = s.status === "abandoned" ? "#64748B" : SETTLEMENT_TIER_COLORS[s.tier];
                    const pol = s.polity_id ? polityMap[s.polity_id] : null;
                    return (
                      <button
                        key={s.id}
                        type="button"
                        className={`civic-item-card ${s.status === "abandoned" ? "is-ruins" : ""}`}
                        onClick={() => {
                          onSelectSettlement(s.id);
                          onFocusMap(s.x, s.y);
                        }}
                      >
                        <div className="civic-item-top">
                          <span className="civic-item-name">
                            {s.is_capital && <Crown size={11} className="text-gold" />}
                            {s.name}
                          </span>
                          <span
                            className="civic-tier-pill mono-value"
                            style={{ borderColor: `${tierColor}77`, color: tierColor }}
                          >
                            {s.status === "abandoned" ? "RUINS" : SETTLEMENT_TIER_LABELS[s.tier].toUpperCase()}
                          </span>
                        </div>
                        <div className="civic-item-meta mono-value muted">
                          <span>
                            {s.resident_count}/{s.housing_capacity} pop
                          </span>
                          <span>·</span>
                          <span>{s.buildings_complete} bld</span>
                          <span>·</span>
                          <span>{s.farms_count} farms</span>
                          <span>·</span>
                          <span>
                            F:{s.reserves.food} W:{s.reserves.water}
                          </span>
                        </div>
                        <div className="civic-item-sub">
                          <span className="muted" style={{ fontSize: 10 }}>
                            {s.status === "abandoned"
                              ? `Abandoned at T${s.abandoned_tick ?? "?"}`
                              : `${GOVERNANCE_LABELS[s.governance_type]}${s.leader_name ? ` · ${s.leader_name}` : ""}`}
                          </span>
                          {pol && (
                            <span
                              className="polity-dot-tag mono-value"
                              style={{ borderColor: `${pol.color}66`, color: pol.color }}
                            >
                              {pol.name}
                            </span>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* POLITIES TAB */}
      {subTab === "polities" && (
        <div className="civic-section">
          {activePolities.length === 0 ? (
            <div className="empty-box">
              No formal polities formed yet. Settlements organize into Independent Freeholds, Clan
              Territories, Confederations, City-States, and Kingdoms through genuine trust and civic
              infrastructure.
            </div>
          ) : (
            <div className="civic-card-list">
              {activePolities.map((p) => {
                const members = settlements.filter((s) => p.member_settlement_ids.includes(s.id));
                return (
                  <div key={p.id} className="civic-detail-card">
                    <div className="civic-item-top">
                      <span className="civic-item-name" style={{ color: p.color }}>
                        <HeraldicBanner color={p.color || "#8B2432"} variant="kingdom" size={16} />
                        {p.name}
                      </span>
                      <span
                        className="civic-tier-pill mono-value"
                        style={{ borderColor: `${p.color}77`, color: p.color }}
                      >
                        {POLITY_TYPE_LABELS[p.polity_type].toUpperCase()}
                      </span>
                    </div>
                    <div className="civic-item-meta mono-value muted" style={{ marginTop: 4 }}>
                      <span>POP {p.total_population}</span>
                      <span>·</span>
                      <span>{p.member_settlement_ids.length} SETTLEMENT{p.member_settlement_ids.length === 1 ? "" : "S"}</span>
                      <span>·</span>
                      <span>FOUNDED T{p.founded_tick}</span>
                    </div>
                    {p.leader_id && p.leader_name && (
                      <div style={{ marginTop: 6 }}>
                        <button
                          type="button"
                          className="btn btn-xs btn-subtle"
                          onClick={() => onSelectCitizenId(p.leader_id!)}
                        >
                          <Crown size={10} className="text-gold" />
                          <span>Leader: {p.leader_name}</span>
                        </button>
                      </div>
                    )}
                    <div className="civic-chip-row" style={{ marginTop: 6 }}>
                      {members.map((m) => (
                        <button
                          key={m.id}
                          type="button"
                          className="btn btn-xs btn-subtle mono-value"
                          onClick={() => {
                            setSubTab("settlements");
                            onSelectSettlement(m.id);
                            onFocusMap(m.x, m.y);
                          }}
                        >
                          {m.is_capital && <Crown size={9} className="text-gold" />}
                          <span>
                            {m.name} ({m.resident_count})
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* GUILDS TAB */}
      {subTab === "guilds" && (
        <div className="civic-section">
          {guilds.length === 0 ? (
            <div className="empty-box">
              No autonomous guilds established yet. Settled citizens with shared practical skills
              and mutual trust found Explorer, Gatherer, Builder, Learning, Support, and Adventurer
              Foundation guilds naturally.
            </div>
          ) : (
            <div className="civic-card-list">
              {guilds.map((g) => (
                <div key={g.id} className="civic-detail-card">
                  <div className="civic-item-top">
                    <span className="civic-item-name text-violet">
                      <HeraldicBanner color="#4E3A85" variant="guild" size={15} />
                      {g.name}
                    </span>
                    <span className="civic-tier-pill mono-value" style={{ borderColor: "#A78BFA77", color: "#A78BFA" }}>
                      RANK {g.guild_rank} · {g.member_count} MBR
                    </span>
                  </div>
                  <div className="muted" style={{ fontSize: 10, marginTop: 2 }}>
                    {g.guild_type_name} · {g.home_settlement_name ?? "Nomadic"} · Founded T{g.founded_tick}
                  </div>
                  <p className="civic-purpose">{g.purpose}</p>

                  {g.leader_id && g.leader_name && (
                    <div className="civic-chip-row" style={{ marginBottom: 6 }}>
                      <button
                        type="button"
                        className="btn btn-xs btn-gold-outline"
                        onClick={() => onSelectCitizenId(g.leader_id!)}
                      >
                        <Crown size={10} />
                        <span>Guildmaster: {g.leader_name}</span>
                      </button>
                    </div>
                  )}

                  {g.members.length > 0 && (
                    <div className="civic-chip-row">
                      {g.members.slice(0, 8).map((m) => (
                        <button
                          key={m.citizen_id}
                          type="button"
                          className="btn btn-xs btn-subtle mono-value"
                          onClick={() => onSelectCitizenId(m.citizen_id)}
                        >
                          {m.name} (Lv.{m.level}
                          {m.life_status === "deceased" ? "†" : ""})
                        </button>
                      ))}
                    </div>
                  )}

                  {g.activity_log.length > 0 && (
                    <div className="civic-mini-log">
                      {g.activity_log.slice(0, 3).map((act, i) => (
                        <div key={i} className="civic-mini-log-row">
                          <span className="mono-value muted">T{act.tick}</span>
                          <span>{act.message}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ROADS & CONFLICTS TAB (Phase E) */}
      {subTab === "conflicts" && (
        <div className="civic-section">
          <div className="civic-list-toolbar" style={{ gap: 6, marginBottom: 8 }}>
            <input
              type="text"
              className="text-input"
              placeholder="Search conflicts or roads by polity, settlement, cause..."
              value={conflictQuery}
              onChange={(e) => setConflictQuery(e.target.value)}
              style={{ flex: 1, fontSize: 11, padding: "4px 8px" }}
            />
          </div>

          <div className="micro-label" style={{ marginBottom: 6 }}>
            FACTION CONFLICTS ({conflicts.length})
          </div>
          {conflicts.length === 0 ? (
            <div className="empty-box" style={{ marginBottom: 12 }}>
              No inter-polity conflicts recorded. Polities maintain peace unless border friction, resource scarcity, or trade rivalries escalate.
            </div>
          ) : (
            <div className="civic-card-list" style={{ marginBottom: 12 }}>
              {conflicts
                .filter((cf) => {
                  const q = conflictQuery.trim().toLowerCase();
                  if (!q) return true;
                  return (
                    cf.polity_a_name.toLowerCase().includes(q) ||
                    cf.polity_b_name.toLowerCase().includes(q) ||
                    cf.cause.toLowerCase().includes(q) ||
                    cf.status.toLowerCase().includes(q) ||
                    cf.outcome_summary.toLowerCase().includes(q)
                  );
                })
                .map((cf) => (
                  <div key={cf.id} className="civic-item-card" style={{ cursor: "default" }}>
                    <div className="civic-item-top">
                      <span className="civic-item-name">
                        {cf.polity_a_name} vs {cf.polity_b_name}
                      </span>
                      <span
                        className="civic-tier-pill mono-value"
                        style={{
                          borderColor: cf.status === "active" ? "#F43F5E88" : "#34D39988",
                          color: cf.status === "active" ? "#FB7185" : "#34D399",
                        }}
                      >
                        {cf.status.replace("_", " ").toUpperCase()}
                      </span>
                    </div>
                    <div className="civic-item-meta mono-value muted">
                      <span>Cause: {cf.cause.replace("_", " ")}</span>
                      <span>·</span>
                      <span>Casualties: {cf.casualties_a + cf.casualties_b}</span>
                      <span>·</span>
                      <span>Displaced: {cf.displaced_count}</span>
                    </div>
                    <div className="muted" style={{ fontSize: 10.5, marginTop: 4 }}>
                      {cf.outcome_summary || cf.cause_detail}
                    </div>
                    {cf.settlements_changed.length > 0 && (
                      <div className="mono-value" style={{ fontSize: 10, color: "#FBBF24", marginTop: 3 }}>
                        Territorial Shift: {cf.settlements_changed.join(", ")}
                      </div>
                    )}
                  </div>
                ))}
            </div>
          )}

          <div className="micro-label" style={{ marginBottom: 6 }}>
            PHYSICAL ROAD NETWORK ({roads.length})
          </div>
          {roads.length === 0 ? (
            <div className="empty-box">
              No roads constructed yet. Settlements with timber and stone reserves will organically build dirt and stone highways along active trade corridors.
            </div>
          ) : (
            <div className="civic-card-list">
              {roads
                .filter((rd) => {
                  const q = conflictQuery.trim().toLowerCase();
                  if (!q) return true;
                  return (
                    rd.settlement_a_name.toLowerCase().includes(q) ||
                    rd.settlement_b_name.toLowerCase().includes(q) ||
                    rd.road_type.toLowerCase().includes(q) ||
                    rd.status.toLowerCase().includes(q)
                  );
                })
                .map((rd) => (
                  <div
                    key={rd.id}
                    className="civic-item-card"
                    onClick={() => {
                      if (rd.tiles.length > 0) {
                        const mid = rd.tiles[Math.floor(rd.tiles.length / 2)];
                        onFocusMap(mid[0], mid[1]);
                      }
                    }}
                  >
                    <div className="civic-item-top">
                      <span className="civic-item-name">
                        {rd.settlement_a_name} ↔ {rd.settlement_b_name}
                      </span>
                      <span className="civic-tier-pill mono-value">
                        {rd.road_type === "stone_road" ? "STONE" : "DIRT"} · {rd.status.replace("_", " ").toUpperCase()}
                      </span>
                    </div>
                    <div className="civic-item-meta mono-value muted">
                      <span>{rd.tiles.length} tiles</span>
                      <span>·</span>
                      <span>Cond {Math.round(rd.condition * 100)}%</span>
                      {rd.status === "under_construction" && (
                        <>
                          <span>·</span>
                          <span>
                            Work {rd.work_progress.toFixed(1)}/{rd.work_required.toFixed(1)}
                          </span>
                        </>
                      )}
                      {rd.observer_built && (
                        <>
                          <span>·</span>
                          <span style={{ color: "#FBBF24" }}>OBSERVER</span>
                        </>
                      )}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function SettlementInspectorView({
  detail,
  speciesMap,
  loading,
  onBack,
  onFocusMap,
  onManageCity,
  onSelectCitizenId,
}: {
  detail: SettlementDetailResponse;
  speciesMap: Record<string, SpeciesConfig>;
  loading: boolean;
  onBack: () => void;
  onFocusMap: (x: number, y: number) => void;
  onManageCity: (settlementId: string) => void;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
}) {
  const { settlement: s, buildings, farms, residents, guilds, polity } = detail;
  const tierColor = s.status === "abandoned" ? "#64748B" : SETTLEMENT_TIER_COLORS[s.tier];
  const res = s.reserves;
  const matUsed =
    res.timber +
    res.stone +
    res.clay +
    (res.ore ?? 0) +
    (res.minerals ?? 0) +
    (res.planks ?? 0) +
    (res.pottery ?? 0) +
    (res.woven_cloth ?? 0) +
    (res.herbal_salve ?? 0) +
    (res.preserved_food ?? 0) +
    (res.metal_ingot ?? 0);

  const constructing = buildings.filter((b) => b.status === "under_construction");
  const built = buildings.filter((b) => b.status === "complete" || b.status === "damaged");

  return (
    <div className="settlement-inspector">
      <div className="civic-back-row">
        <button type="button" className="btn btn-xs btn-subtle" onClick={onBack}>
          ← All Settlements
        </button>
        <button
          type="button"
          className="btn btn-xs btn-cyan-outline"
          onClick={() => onFocusMap(s.x, s.y)}
        >
          <Compass size={11} />
          <span>
            Locate ({s.x}, {s.y})
          </span>
        </button>
        {s.status !== "abandoned" && (
          <button type="button" className="btn btn-xs btn-gold" onClick={() => onManageCity(s.id)}>
            <Hammer size={11} />
            <span>Build &amp; manage</span>
          </button>
        )}
        {loading && <span className="muted mono-value" style={{ fontSize: 10 }}>syncing...</span>}
      </div>

      {/* Hero Card */}
      <div className="civic-detail-card">
        <div className="civic-item-top">
          <span className="civic-hero-title">
            {s.is_capital && <Crown size={14} className="text-gold" />}
            {s.name}
          </span>
          <span
            className="civic-tier-pill mono-value"
            style={{ borderColor: `${tierColor}88`, color: tierColor }}
          >
            {s.status === "abandoned" ? "HISTORICAL RUINS" : SETTLEMENT_TIER_LABELS[s.tier].toUpperCase()}
          </span>
        </div>
        <div className="civic-item-meta mono-value muted" style={{ marginTop: 4 }}>
          <span>FOUNDED T{s.founded_tick}</span>
          {s.abandoned_tick !== null && <span>· ABANDONED T{s.abandoned_tick}</span>}
          <span>·</span>
          <span>
            HOUSING {s.resident_count}/{s.housing_capacity}
          </span>
        </div>
        {polity && (
          <div className="civic-polity-banner mono-value" style={{ borderColor: `${polity.color}55`, color: polity.color }}>
            <Flag size={11} />
            <span>
              {polity.name} ({POLITY_TYPE_LABELS[polity.polity_type]})
              {s.is_capital ? " · CAPITAL" : ""}
            </span>
          </div>
        )}
        {s.shortage_ticks >= 30 && s.status !== "abandoned" && (
          <div className="civic-shortage-banner mono-value">
            <AlertTriangle size={11} />
            <span>RESOURCE SHORTAGE PRESSURE ({s.shortage_ticks}t) — RATIONING VULNERABLE FIRST</span>
          </div>
        )}
      </div>

      {/* Governance & Mortal Leadership */}
      <div className="civic-detail-card">
        <div className="sub-section-title">
          <Landmark size={11} className="text-gold" />
          <span>GOVERNANCE &amp; LEADERSHIP</span>
          <span className="mono-value muted" style={{ marginLeft: "auto" }}>
            LEGIT {Math.round(s.legitimacy * 100)}%
          </span>
        </div>
        <div className="civic-gov-row">
          <span className="muted" style={{ fontSize: 11 }}>
            {GOVERNANCE_LABELS[s.governance_type]}
          </span>
          {s.leader_id && s.leader_name ? (
            <button
              type="button"
              className="btn btn-xs btn-gold-outline"
              onClick={() => onSelectCitizenId(s.leader_id!)}
            >
              <Crown size={10} />
              <span>{s.leader_name}</span>
            </button>
          ) : (
            <span className="muted mono-value" style={{ fontSize: 10 }}>
              No current leader
            </span>
          )}
        </div>
        {s.leadership_history.length > 0 && (
          <div className="civic-mini-log" style={{ marginTop: 6 }}>
            <div className="micro-label" style={{ marginBottom: 2 }}>
              <History size={9} style={{ verticalAlign: "middle", marginRight: 3 }} />
              LEADERSHIP SUCCESSION RECORD
            </div>
            {s.leadership_history.slice(0, 4).map((lh, i) => (
              <div key={i} className="civic-mini-log-row">
                <span className="mono-value text-gold">T{lh.tick}</span>
                <span>
                  <strong>{lh.leader_name}</strong> — {lh.reason}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Communal Reserves */}
      <div className="civic-detail-card">
        <div className="sub-section-title">
          <Wheat size={11} className="text-emerald" />
          <span>COMMUNAL RESERVES &amp; COMMERCE</span>
          <span className="mono-value muted" style={{ marginLeft: "auto" }}>
            HARV {s.total_harvested} · SPOIL {s.total_spoiled}
          </span>
        </div>
        <div className="civic-item-meta mono-value" style={{ marginBottom: 6, fontSize: 10 }}>
          <span className="text-gold">TREASURY: {formatCopper(s.treasury_copper ?? 0)}</span>
          <span>·</span>
          <span className={s.currency_issuing ? "text-gold" : s.currency_accepted ? "text-cyan" : "muted"}>
            {s.currency_issuing
              ? `MINTING ${s.currency_name ?? "COIN"}`
              : s.currency_accepted
                ? `ACCEPTS ${s.currency_name ?? "COIN"}`
                : "BARTER"}
          </span>
          {detail.trade_routes && detail.trade_routes.length > 0 && (
            <>
              <span>·</span>
              <span className="text-cyan">{detail.trade_routes.length} ROUTES</span>
            </>
          )}
        </div>
        <ReserveMeter label="FOOD" value={res.food} max={res.food_capacity} color="#34D399" />
        <ReserveMeter label="WATER" value={res.water} max={res.water_capacity} color="#38BDF8" />
        <ReserveMeter
          label={`MATERIALS (T:${res.timber} S:${res.stone} C:${res.clay} O:${res.ore ?? 0} I:${res.metal_ingot ?? 0})`}
          value={matUsed}
          max={res.material_capacity}
          color="#F59E0B"
        />
      </div>

      {/* Construction & Infrastructure */}
      <div className="civic-detail-card">
        <div className="sub-section-title">
          <Hammer size={11} className="text-cyan" />
          <span>
            INFRASTRUCTURE ({built.length} BUILT{constructing.length > 0 ? `, ${constructing.length} ACTIVE` : ""})
          </span>
        </div>
        {constructing.length > 0 && (
          <div className="civic-sub-list">
            {constructing.map((b: BuildingData) => {
              const pct = Math.min(100, Math.round((b.work_progress / Math.max(1, b.work_required)) * 100));
              return (
                <div key={b.id} className="civic-progress-item">
                  <div className="civic-item-top mono-value" style={{ fontSize: 10 }}>
                    <span className="text-amber">BUILDING: {b.name}</span>
                    <span>{pct}%</span>
                  </div>
                  <div className="meter-track">
                    <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: "#F59E0B" }} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {built.length === 0 ? (
          <div className="muted" style={{ fontSize: 11 }}>
            No completed structures yet.
          </div>
        ) : (
          <div className="civic-building-grid mono-value">
            {built.map((b) => (
              <div key={b.id} className={`civic-bld-pill ${b.status === "damaged" ? "damaged" : ""}`}>
                <span>{b.name}</span>
                <span className={b.condition < 0.45 ? "text-amber" : "text-emerald"}>
                  {Math.round(b.condition * 100)}%
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Farm Plots */}
      {farms.length > 0 && (
        <div className="civic-detail-card">
          <div className="sub-section-title">
            <Sprout size={11} className="text-emerald" />
            <span>AGRICULTURAL PLOTS ({farms.length})</span>
          </div>
          <div className="civic-building-grid mono-value">
            {farms.map((f) => (
              <div key={f.id} className="civic-bld-pill">
                <span style={{ color: CROP_STATE_COLORS[f.crop_state] }}>
                  {CROP_STATE_LABELS[f.crop_state]}
                </span>
                <span>
                  {f.crop_state === "growing" || f.crop_state === "planted"
                    ? `${Math.round(f.growth_progress * 100)}%`
                    : `Y:${f.total_harvested}`}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Settlement Knowledge Archive */}
      {s.knowledge_archive.length > 0 && (
        <div className="civic-detail-card">
          <div className="sub-section-title">
            <BookOpen size={11} className="text-violet" />
            <span>KNOWLEDGE ARCHIVE ({s.knowledge_archive.length})</span>
          </div>
          <div className="civic-building-grid mono-value">
            {s.knowledge_archive.map((k) => (
              <div key={k.skill_id} className="civic-bld-pill" title={k.master_name ? `Master: ${k.master_name}` : undefined}>
                <span>{k.skill_name}</span>
                <span style={{ color: SKILL_RANK_COLORS[k.highest_rank] }}>
                  {k.highest_rank}
                  {k.master_name ? ` · ${k.master_name.split(" ")[0]}` : ""}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Local Guilds */}
      {guilds.length > 0 && (
        <div className="civic-detail-card">
          <div className="sub-section-title">
            <Shield size={11} className="text-violet" />
            <span>LOCAL GUILDS ({guilds.length})</span>
          </div>
          <div className="civic-chip-row">
            {guilds.map((g) => (
              <span key={g.id} className="polity-dot-tag mono-value" style={{ borderColor: "#A78BFA66", color: "#A78BFA" }}>
                {g.name} ({g.member_count})
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Living Residents */}
      <div className="civic-detail-card">
        <div className="sub-section-title">
          <Users size={11} className="text-cyan" />
          <span>LIVING RESIDENTS ({residents.length})</span>
        </div>
        {residents.length === 0 ? (
          <div className="muted" style={{ fontSize: 11 }}>
            No living residents currently reside here.
          </div>
        ) : (
          <div className="civic-chip-row">
            {residents.slice(0, 18).map((r) => (
              <button
                key={r.id}
                type="button"
                className="btn btn-xs btn-subtle mono-value"
                onClick={() => onSelectCitizenId(r.id, { x: r.x, y: r.y })}
              >
                <span
                  className="species-dot-xs"
                  style={{ backgroundColor: speciesMap[r.species_id]?.color ?? "#A78BFA" }}
                />
                <span>
                  {r.name} (Lv.{r.level})
                </span>
              </button>
            ))}
            {residents.length > 18 && (
              <span className="muted mono-value" style={{ fontSize: 10 }}>
                +{residents.length - 18} more
              </span>
            )}
          </div>
        )}
      </div>

      {/* Settlement History */}
      {s.recent_history.length > 0 && (
        <div className="civic-detail-card">
          <div className="sub-section-title">
            <ScrollText size={11} className="text-cyan" />
            <span>SETTLEMENT CHRONICLE</span>
          </div>
          <div className="civic-mini-log">
            {s.recent_history.slice(0, 10).map((ev, i) => (
              <div key={i} className="civic-mini-log-row">
                <span className="mono-value muted">T{ev.tick}</span>
                <span>{ev.message}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ReserveMeter({
  label,
  value,
  max,
  color,
}: {
  label: string;
  value: number;
  max: number;
  color: string;
}) {
  const pct = Math.min(100, (value / Math.max(1, max)) * 100);
  return (
    <div style={{ marginBottom: 5 }}>
      <div className="civic-item-top mono-value" style={{ fontSize: 10 }}>
        <span className="muted">{label}</span>
        <span>
          {value} / {max}
        </span>
      </div>
      <div className="meter-track">
        <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}
