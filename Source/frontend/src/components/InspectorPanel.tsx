import {
  Activity,
  Crosshair,
  Droplets,
  Leaf,
  ScrollText,
  Sparkles,
  Thermometer,
} from "lucide-react";
import {
  ArcanaGlyph,
  BloodlinesGlyph,
  CharacterGlyph,
  CivilizationGlyph,
  EconomyGlyph,
  LegendsGlyph,
  SkillsGlyph,
  WorldGlyph,
} from "./ui/FantasyIcons";
import type {
  ArcanaSummary,
  BiomeType,
  CaravanData,
  CitizenDetailResponse,
  CivicSummary,
  ClimateHistoryPoint,
  ClimateTelemetry,
  EconomySummary,
  FactionConflictData,
  GuildData,
  LegendsSummary,
  PolityData,
  PopulationHistoryPoint,
  PopulationSummary,
  RoadSegmentData,
  SettlementData,
  SpeciesConfig,
  TileData,
  TradeRouteData,
  WorldEvent,
  WorldMetadata,
} from "../types/simulation";
import {
  BIOME_COLORS,
  BIOME_LABELS,
  RESOURCE_COLORS,
  RESOURCE_LABELS,
  SEASONAL_CONDITION_COLORS,
  SEASONAL_CONDITION_LABELS,
  WATER_KIND_LABELS,
  formatCopper,
  getHemisphereLabel,
} from "../utils/mapColors";
import { ArcanaPanel } from "./ArcanaPanel";
import { BloodlinesPanel } from "./BloodlinesPanel";
import { CitizenDirectory } from "./CitizenDirectory";
import { CitizenStatusWindow } from "./CitizenStatusWindow";
import { CivicPanel } from "./CivicPanel";
import { ClimateChart } from "./ClimateChart";
import { EconomyPanel } from "./EconomyPanel";
import { LegendsPanel } from "./LegendsPanel";

export type RightTab = "sector" | "civic" | "economy" | "arcana" | "legends" | "bloodlines" | "souls" | "status";

interface InspectorPanelProps {
  activeTab: RightTab;
  onSelectTab: (tab: RightTab) => void;
  world: WorldMetadata | null;
  tick: number;
  selectedTile: TileData | null;
  climate: ClimateTelemetry;
  climateHistory: ClimateHistoryPoint[];
  populationHistory: PopulationHistoryPoint[];
  events: WorldEvent[];
  population: PopulationSummary;
  civic: CivicSummary;
  economy: EconomySummary;
  arcana: ArcanaSummary;
  legends: LegendsSummary;
  busy: boolean;
  settlements: SettlementData[];
  polities: PolityData[];
  guilds: GuildData[];
  tradeRoutes: TradeRouteData[];
  roads?: RoadSegmentData[];
  conflicts?: FactionConflictData[];
  caravans: CaravanData[];
  selectedSettlementId: string | null;
  speciesList: SpeciesConfig[];
  speciesMap: Record<string, SpeciesConfig>;
  selectedCitizenId: string | null;
  selectedCitizenDetail: CitizenDetailResponse | null;
  followingCitizenId: string | null;
  followingFamilyId?: string | null;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
  onSelectSettlementId: (settlementId: string | null) => void;
  onToggleFollow: (citizenId: string) => void;
  onToggleFollowBloodline?: (familyId: string) => void;
  onFocusMap: (x: number, y: number) => void;
  onManageCity: (settlementId: string) => void;
  onOpenFamilyTree: (citizenId: string) => void;
  onInitializeEcosystems: (worldId: string) => void;
}

const BIOME_ORDER: BiomeType[] = ["water", "plains", "forest", "desert", "mountain"];
const RENEWABLE_ORDER = ["fish", "grain", "timber", "forage"] as const;
const NONRENEWABLE_ORDER = ["stone", "ore", "minerals", "clay"] as const;

export function InspectorPanel({
  activeTab,
  onSelectTab,
  world,
  tick,
  selectedTile,
  climate,
  climateHistory,
  populationHistory,
  events,
  population,
  civic,
  economy,
  arcana,
  legends,
  busy,
  settlements,
  polities,
  guilds,
  tradeRoutes,
  roads = [],
  conflicts = [],
  caravans,
  selectedSettlementId,
  speciesList,
  speciesMap,
  selectedCitizenId,
  selectedCitizenDetail,
  followingCitizenId,
  followingFamilyId = null,
  onSelectCitizenId,
  onSelectSettlementId,
  onToggleFollow,
  onToggleFollowBloodline,
  onFocusMap,
  onManageCity,
  onOpenFamilyTree,
  onInitializeEcosystems,
}: InspectorPanelProps) {
  const formatDelta = (live: number, base: number) => {
    const diff = (live - base) * 100;
    const sign = diff >= 0 ? "+" : "";
    return `${sign}${diff.toFixed(1)}%`;
  };

  return (
    <aside className="side-dock right-dock">
      <div className="dock-tab-bar" role="tablist" aria-label="Inspector views">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "sector"}
          className={`dock-tab ${activeTab === "sector" ? "active" : ""}`}
          onClick={() => onSelectTab("sector")}
        >
          <WorldGlyph size={13} />
          <span>Planet</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "civic"}
          className={`dock-tab ${activeTab === "civic" ? "active-emerald" : ""}`}
          onClick={() => onSelectTab("civic")}
        >
          <CivilizationGlyph size={13} />
          <span>Civic</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "economy"}
          className={`dock-tab ${activeTab === "economy" ? "active-gold" : ""}`}
          onClick={() => onSelectTab("economy")}
        >
          <EconomyGlyph size={13} />
          <span>Econ</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "arcana"}
          className={`dock-tab ${activeTab === "arcana" ? "active-violet" : ""}`}
          onClick={() => onSelectTab("arcana")}
        >
          <ArcanaGlyph size={13} />
          <span>Arcana</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "legends"}
          className={`dock-tab ${activeTab === "legends" ? "active-gold" : ""}`}
          onClick={() => onSelectTab("legends")}
        >
          <LegendsGlyph size={13} />
          <span>Legends</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "bloodlines"}
          className={`dock-tab ${activeTab === "bloodlines" ? "active-gold" : ""}`}
          onClick={() => onSelectTab("bloodlines")}
        >
          <BloodlinesGlyph size={13} />
          <span>Lines</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "souls"}
          className={`dock-tab ${activeTab === "souls" ? "active-violet" : ""}`}
          onClick={() => onSelectTab("souls")}
        >
          <CharacterGlyph size={13} />
          <span>Souls</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "status"}
          className={`dock-tab ${activeTab === "status" ? "active-violet" : ""}`}
          onClick={() => onSelectTab("status")}
        >
          <SkillsGlyph size={13} />
          <span>Status</span>
        </button>
      </div>

      {activeTab === "civic" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <CivilizationGlyph size={14} className="text-emerald" />
            <h2>CIVIC &amp; KINGDOMS</h2>
            <span className="panel-tag mono-value">{civic.active_settlements} SETTS</span>
          </div>
          <div className="status-scroll">
            <CivicPanel
              civic={civic}
              settlements={settlements}
              polities={polities}
              guilds={guilds}
              roads={roads}
              conflicts={conflicts}
              selectedSettlementId={selectedSettlementId}
              tick={tick}
              speciesMap={speciesMap}
              onSelectSettlement={onSelectSettlementId}
              onSelectCitizenId={onSelectCitizenId}
              onFocusMap={onFocusMap}
              onManageCity={onManageCity}
            />
          </div>
        </section>
      )}

      {activeTab === "economy" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <EconomyGlyph size={14} className="text-gold" />
            <h2>ECONOMY &amp; COMMERCE</h2>
            <span className="panel-tag mono-value">{formatCopper(economy.total_currency_copper)}</span>
          </div>
          <div className="status-scroll">
            <EconomyPanel
              economy={economy}
              settlements={settlements}
              tradeRoutes={tradeRoutes}
              caravans={caravans}
              tick={tick}
              onSelectSettlement={(sid) => {
                onSelectSettlementId(sid);
                onSelectTab("civic");
              }}
              onSelectCitizenId={(cid) => onSelectCitizenId(cid)}
              onFocusMap={onFocusMap}
            />
          </div>
        </section>
      )}

      {activeTab === "legends" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <LegendsGlyph size={14} className="text-gold" />
            <h2>LEGENDS &amp; ADVENTURERS</h2>
            <span className="panel-tag mono-value">
              {legends.ecosystems_initialized ? `${legends.registered_adventurers}A · ${legends.monsters_alive}M` : "OPT-IN"}
            </span>
          </div>
          <div className="status-scroll">
            <LegendsPanel
              world={world}
              legends={legends}
              tick={tick}
              busy={busy}
              onSelectCitizenId={onSelectCitizenId}
              onFocusMap={onFocusMap}
              onInitializeEcosystems={onInitializeEcosystems}
            />
          </div>
        </section>
      )}

      {activeTab === "arcana" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <ArcanaGlyph size={14} className="text-violet" />
            <h2>ARCANA, TECH &amp; MAGITECH</h2>
            <span className="panel-tag mono-value">
              {arcana.world_theme === "high_fantasy_isekai"
                ? `${arcana.awakened_living} MAGES`
                : `${arcana.scientific_techs_discovered} TECHS`}
            </span>
          </div>
          <div className="status-scroll">
            <ArcanaPanel
              arcana={arcana}
              tick={tick}
              onSelectCitizenId={onSelectCitizenId}
              onSelectSettlementId={(sid) => {
                onSelectSettlementId(sid);
                onSelectTab("civic");
              }}
            />
          </div>
        </section>
      )}

      {activeTab === "bloodlines" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <BloodlinesGlyph size={14} className="text-gold" />
            <h2>BLOODLINES &amp; DEMOGRAPHICS</h2>
            <span className="panel-tag mono-value">GEN {population.max_generation}</span>
          </div>
          <div className="status-scroll">
            <BloodlinesPanel
              population={population}
              populationHistory={populationHistory}
              speciesList={speciesList}
            />
          </div>
        </section>
      )}

      {activeTab === "souls" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <CharacterGlyph size={14} className="text-violet" />
            <h2>CITIZEN DIRECTORY</h2>
            <span className="panel-tag mono-value">{population.living} ALIVE</span>
          </div>
          <CitizenDirectory
            worldId={world?.id ?? null}
            tick={tick}
            population={population}
            speciesList={speciesList}
            speciesMap={speciesMap}
            selectedCitizenId={selectedCitizenId}
            onSelectCitizenId={onSelectCitizenId}
          />
        </section>
      )}

      {activeTab === "status" && (
        <section className="panel panel-grow">
          <div className="panel-header">
            <Sparkles size={14} className="text-violet" />
            <h2>SOUL STATUS WINDOW</h2>
            {selectedCitizenDetail && (
              <span className="panel-tag mono-value">LV.{selectedCitizenDetail.citizen.level}</span>
            )}
          </div>
          <div className="status-scroll">
            <CitizenStatusWindow
              detail={selectedCitizenDetail}
              speciesMap={speciesMap}
              isFollowing={
                selectedCitizenDetail !== null &&
                followingCitizenId === selectedCitizenDetail.citizen.id
              }
              isFollowingBloodline={
                selectedCitizenDetail !== null &&
                selectedCitizenDetail.citizen.family_id !== null &&
                followingFamilyId === selectedCitizenDetail.citizen.family_id
              }
              onToggleFollow={onToggleFollow}
              onToggleFollowBloodline={onToggleFollowBloodline}
              onFocusMap={onFocusMap}
              onSelectCitizenId={(cid) => onSelectCitizenId(cid)}
              onSelectSettlementId={(sid) => {
                onSelectSettlementId(sid);
                onSelectTab("civic");
              }}
              onOpenFamilyTree={onOpenFamilyTree}
            />
          </div>
        </section>
      )}

      {activeTab === "sector" && (
        <>
          <section className="panel">
            <div className="panel-header">
              <Crosshair size={14} className="text-cyan" />
              <h2>SECTOR INSPECTOR</h2>
              {selectedTile && world && (
                <span className="panel-tag mono-value">
                  ({selectedTile.x}, {selectedTile.y}) ·{" "}
                  {getHemisphereLabel(selectedTile.y, world.height)}
                </span>
              )}
            </div>

            {selectedTile ? (
              <div className="inspector-body">
                <div className="tile-hero">
                  <div className="tile-biome-col">
                    <span className="micro-label">PERMANENT BIOME</span>
                    <div className="tile-biome-row">
                      <span
                        className="biome-badge-swatch"
                        style={{ backgroundColor: BIOME_COLORS[selectedTile.biome] }}
                      />
                      <span className="tile-biome-name">
                        {BIOME_LABELS[selectedTile.biome].toUpperCase()}
                      </span>
                    </div>
                  </div>

                  <div className="tile-cond-col">
                    <span className="micro-label">SEASONAL STATE</span>
                    <span
                      className="condition-pill mono-value"
                      style={{
                        borderColor: `${SEASONAL_CONDITION_COLORS[selectedTile.seasonal_condition]}66`,
                        color: SEASONAL_CONDITION_COLORS[selectedTile.seasonal_condition],
                      }}
                    >
                      {SEASONAL_CONDITION_LABELS[selectedTile.seasonal_condition].toUpperCase()}
                    </span>
                  </div>
                </div>

                <div className="metric-stack">
                  <MetricRow label="AMBIENT MANA" value={selectedTile.mana_concentration} accent="#A78BFA" />
                  {selectedTile.max_mana_reserve !== undefined && selectedTile.max_mana_reserve !== null && (
                    <MetricRow
                      label="MANA RESERVE"
                      value={
                        selectedTile.max_mana_reserve > 0
                          ? (selectedTile.mana_reserve ?? selectedTile.max_mana_reserve) / selectedTile.max_mana_reserve
                          : 0
                      }
                      extra={`${(selectedTile.mana_reserve ?? selectedTile.max_mana_reserve).toFixed(0)}/${selectedTile.max_mana_reserve.toFixed(0)}`}
                      accent="#C084FC"
                    />
                  )}
                  <MetricRow
                    label="TEMPERATURE"
                    value={selectedTile.temperature}
                    extra={formatDelta(selectedTile.temperature, selectedTile.base_temperature)}
                    accent="#F59E0B"
                  />
                  <MetricRow
                    label="MOISTURE"
                    value={selectedTile.moisture}
                    extra={formatDelta(selectedTile.moisture, selectedTile.base_moisture)}
                    accent="#22D3EE"
                  />
                  <MetricRow label="ARIDITY" value={selectedTile.aridity} accent="#EA580C" />
                  <MetricRow label="FERTILITY" value={selectedTile.fertility} accent="#10B981" />
                  <MetricRow label="ELEVATION" value={selectedTile.elevation} accent="#38BDF8" />
                </div>

                <div className="resource-box">
                  <div className="resource-box-top">
                    <span className="micro-label vital-label">
                      <Droplets size={11} className="text-cyan" /> FRESHWATER
                    </span>
                    <span className="mono-value">
                      {selectedTile.max_freshwater_amount > 0
                        ? `${selectedTile.freshwater_amount}/${selectedTile.max_freshwater_amount}`
                        : "NONE"}
                    </span>
                  </div>
                  <div className="muted" style={{ fontSize: "10.5px" }}>
                    {WATER_KIND_LABELS[selectedTile.water_kind]}
                  </div>
                </div>

                <div className="resource-box">
                  <div className="resource-box-top">
                    <span className="micro-label">
                      RESOURCE{" "}
                      {selectedTile.resource_type !== "none" && (
                        <em className={`res-kind-tag ${selectedTile.resource_renewable ? "ren" : "nonren"}`}>
                          {selectedTile.resource_renewable ? "RENEWABLE" : "NON-RENEWABLE"}
                        </em>
                      )}
                    </span>
                    <span className="mono-value">
                      {selectedTile.resource_type === "none"
                        ? "NONE"
                        : `${RESOURCE_LABELS[selectedTile.resource_type].toUpperCase()} · ${selectedTile.resource_amount}/${selectedTile.max_resource_amount}`}
                    </span>
                  </div>
                  <div className="meter-track">
                    <div
                      className="meter-fill"
                      style={{
                        width: `${
                          selectedTile.max_resource_amount > 0
                            ? (selectedTile.resource_amount / selectedTile.max_resource_amount) * 100
                            : 0
                        }%`,
                        backgroundColor: RESOURCE_COLORS[selectedTile.resource_type],
                      }}
                    />
                  </div>
                </div>
              </div>
            ) : (
              <div className="empty-box">
                Click any tile on the planetary viewport to inspect permanent biome, mana concentration, freshwater, and seasonal conditions.
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-header">
              <Thermometer size={14} className="text-cyan" />
              <h2>ENVIRONMENTAL TELEMETRY</h2>
              {world && <span className="panel-tag mono-value">CLIMATE &amp; MANA</span>}
            </div>

            {world ? (
              <div className="telemetry-body">
                <div className="hemi-temp-grid mono-value">
                  <div className="hemi-stat">
                    <span className="micro-label">NORTH AVG</span>
                    <span className="text-amber">{(climate.north_temperature * 100).toFixed(1)}%</span>
                  </div>
                  <div className="hemi-stat">
                    <span className="micro-label">EQUATOR</span>
                    <span className="text-emerald">{(climate.equator_temperature * 100).toFixed(1)}%</span>
                  </div>
                  <div className="hemi-stat">
                    <span className="micro-label">SOUTH AVG</span>
                    <span className="text-cyan">{(climate.south_temperature * 100).toFixed(1)}%</span>
                  </div>
                </div>

                <div className="climate-mini-row mono-value">
                  <span className="text-violet">MANA {(climate.mean_mana * 100).toFixed(0)}%</span>
                  <span>FW {climate.freshwater_tiles}</span>
                  <span>ARID {(climate.mean_aridity * 100).toFixed(0)}%</span>
                  <span>FERT {(climate.mean_fertility * 100).toFixed(0)}%</span>
                </div>

                <div className="condition-counts mono-value">
                  <span className="cond-chip lush">LUSH: {climate.lush_tiles}</span>
                  <span className="cond-chip arid">ARID: {climate.arid_tiles}</span>
                  <span className="cond-chip freeze">FREEZE: {climate.freezing_tiles}</span>
                </div>

                <ClimateChart history={climateHistory} />

                <div className="sub-section-title">
                  <Leaf size={12} className="text-emerald" />
                  <span>SEASONAL RESOURCES (RENEWABLE VS FINITE)</span>
                </div>

                <div className="capacity-stack">
                  <div className="metric-row">
                    <div className="metric-top">
                      <span className="micro-label">RENEWABLE STOCK</span>
                      <span className="mono-value text-emerald">
                        {(climate.renewable_ratio * 100).toFixed(1)}% ({climate.renewable_total.toLocaleString()})
                      </span>
                    </div>
                    <div className="meter-track">
                      <div
                        className="meter-fill"
                        style={{ width: `${climate.renewable_ratio * 100}%`, backgroundColor: "#10B981" }}
                      />
                    </div>
                  </div>

                  <div className="metric-row">
                    <div className="metric-top">
                      <span className="micro-label">NON-RENEWABLE STOCK</span>
                      <span className="mono-value">
                        {(climate.nonrenewable_ratio * 100).toFixed(1)}% ({climate.nonrenewable_total.toLocaleString()})
                      </span>
                    </div>
                    <div className="meter-track">
                      <div
                        className="meter-fill"
                        style={{ width: `${climate.nonrenewable_ratio * 100}%`, backgroundColor: "#94A3B8" }}
                      />
                    </div>
                  </div>
                </div>

                <div className="resource-grid">
                  {[...RENEWABLE_ORDER, ...NONRENEWABLE_ORDER].map((res) => (
                    <div key={res} className="resource-cell">
                      <span className="res-name">
                        <span
                          className="swatch swatch-round"
                          style={{ backgroundColor: RESOURCE_COLORS[res] }}
                        />
                        {RESOURCE_LABELS[res]}
                      </span>
                      <span className="mono-value res-stat">
                        {(world.summary.resource_totals[res] ?? 0).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="empty-box">No active climate telemetry stream.</div>
            )}
          </section>

          <section className="panel">
            <div className="panel-header">
              <WorldGlyph size={14} className="text-cyan" />
              <h2>PERMANENT BIOMES</h2>
              {world && <span className="panel-tag mono-value">{world.summary.total_tiles} TILES</span>}
            </div>

            {world ? (
              <div className="telemetry-body">
                <div className="land-water-strip mono-value">
                  <span>LAND: {world.summary.land_tiles}</span>
                  <span>WATER: {world.summary.water_tiles}</span>
                </div>

                <div className="biome-bars">
                  {BIOME_ORDER.map((biome) => {
                    const pct = world.summary.biome_percentages[biome] ?? 0;
                    const count = world.summary.biome_counts[biome] ?? 0;
                    return (
                      <div key={biome} className="biome-bar-row">
                        <div className="biome-bar-label">
                          <span className="biome-dot" style={{ backgroundColor: BIOME_COLORS[biome] }} />
                          <span>{BIOME_LABELS[biome]}</span>
                        </div>
                        <div className="meter-track">
                          <div
                            className="meter-fill"
                            style={{ width: `${pct}%`, backgroundColor: BIOME_COLORS[biome] }}
                          />
                        </div>
                        <span className="biome-bar-val mono-value">
                          {pct.toFixed(1)}% <em className="muted">({count})</em>
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div className="empty-box">No active planetary geography.</div>
            )}
          </section>

          <section className="panel log-panel">
            <div className="panel-header">
              <ScrollText size={14} className="text-cyan" />
              <h2>HISTORICAL &amp; ECOLOGICAL LOG</h2>
              <span className="panel-tag mono-value">{events.length}</span>
            </div>

            <div className="event-list">
              {events.length === 0 ? (
                <div className="empty-box">No historical entries recorded yet.</div>
              ) : (
                events.map((ev, index) => (
                  <div key={ev.id ?? `${ev.tick}-${index}`} className={`event-item cat-${ev.category.toLowerCase()}`}>
                    <div className="event-meta mono-value">
                      <span className="event-cat">
                        <Activity size={10} /> {ev.category}
                      </span>
                      <span className="muted">T{String(ev.tick).padStart(4, "0")}</span>
                    </div>
                    <p className="event-msg">{ev.message}</p>
                  </div>
                ))
              )}
            </div>
          </section>
        </>
      )}
    </aside>
  );
}

function MetricRow({
  label,
  value,
  extra,
  accent,
}: {
  label: string;
  value: number;
  extra?: string;
  accent: string;
}) {
  return (
    <div className="metric-row">
      <div className="metric-top">
        <span className="micro-label">{label}</span>
        <span className="mono-value">
          {(value * 100).toFixed(1)}%
          {extra ? <em className="muted"> ({extra})</em> : <em className="muted"> ({value.toFixed(3)})</em>}
        </span>
      </div>
      <div className="meter-track">
        <div
          className="meter-fill"
          style={{ width: `${Math.max(0, Math.min(100, value * 100))}%`, backgroundColor: accent }}
        />
      </div>
    </div>
  );
}
