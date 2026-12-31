import { useState } from "react";
import {
  Archive,
  BarChart3,
  Check,
  ChevronLeft,
  Copy,
  Cpu,
  Flag,
  Maximize2,
  Minimize2,
  PlusCircle,
  ShieldAlert,
  Sparkles,
  Swords,
  Users,
} from "lucide-react";
import {
  ChronicleGlyph,
  LegendsGlyph,
  OtherworldGlyph,
  SettingsGlyph,
  WorldGlyph,
} from "./ui/FantasyIcons";
import type {
  CivicSummary,
  ClimateTelemetry,
  ClockState,
  EconomySummary,
  LegendsSummary,
  OtherworldSummary,
  PopulationSummary,
  WorldMetadata,
} from "../types/simulation";

interface LeftNavRailProps {
  world: WorldMetadata | null;
  clock: ClockState;
  climate: ClimateTelemetry;
  population: PopulationSummary;
  civic: CivicSummary;
  economy: EconomySummary;
  legends: LegendsSummary;
  otherworld: OtherworldSummary;
  telemetryOpen: boolean;
  fullscreenMap: boolean;
  busy: boolean;
  onToggleTelemetry: () => void;
  onToggleFullscreen: () => void;
  onOpenGenesis: () => void;
  onOpenWorldManager: () => void;
  onOpenAwakening: () => void;
  onInitializeLegends: () => void;
  onOpenObservatory: () => void;
  onOpenHallOfLegends: () => void;
  onOpenGoals: () => void;
  onOpenNarrator: () => void;
  onOpenObserverConsole: () => void;
  onOpenDiagnostics: () => void;
  onOpenSettings: () => void;
}

export function LeftNavRail({
  world,
  clock,
  climate,
  population,
  civic,
  economy,
  legends,
  otherworld,
  telemetryOpen,
  fullscreenMap,
  busy,
  onToggleTelemetry,
  onToggleFullscreen,
  onOpenGenesis,
  onOpenWorldManager,
  onOpenAwakening,
  onInitializeLegends,
  onOpenObservatory,
  onOpenHallOfLegends,
  onOpenGoals,
  onOpenNarrator,
  onOpenObserverConsole,
  onOpenDiagnostics,
  onOpenSettings,
}: LeftNavRailProps) {
  const [copiedHash, setCopiedHash] = useState(false);

  const handleCopyHash = async () => {
    if (!world) return;
    try {
      await navigator.clipboard.writeText(world.world_hash);
      setCopiedHash(true);
      window.setTimeout(() => setCopiedHash(false), 1500);
    } catch {
      // Clipboard API unavailable
    }
  };

  return (
    <div className="left-rail-shell">
      <nav className="left-nav-rail" aria-label="Primary observation navigation">
        <div className="rail-group">
          <button
            type="button"
            className={`rail-btn ${telemetryOpen ? "active" : ""}`}
            onClick={onToggleTelemetry}
            data-tooltip="Planetary Telemetry (T)"
            title="Planetary Telemetry & Awakening Core (T)"
            aria-label="Toggle Planetary Telemetry Drawer"
            aria-pressed={telemetryOpen}
          >
            <WorldGlyph size={18} />
          </button>

          <button
            type="button"
            className={`rail-btn ${fullscreenMap ? "active" : ""}`}
            onClick={onToggleFullscreen}
            data-tooltip="Full-Screen Atlas (F)"
            title="Toggle Full-Screen Map (F)"
            aria-label="Toggle Full-Screen Map"
            aria-pressed={fullscreenMap}
          >
            {fullscreenMap ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
          </button>

          <div className="rail-divider" />

          <button
            type="button"
            className="rail-btn"
            onClick={onOpenGenesis}
            data-tooltip="World Genesis"
            title="World Genesis — Create New Planet"
            aria-label="World Genesis"
          >
            <PlusCircle size={18} />
          </button>

          <button
            type="button"
            className="rail-btn"
            onClick={onOpenWorldManager}
            data-tooltip="Worlds & Archives"
            title="Worlds, Checkpoints & Portable Archives"
            aria-label="Worlds and Archives"
          >
            <Archive size={18} />
          </button>

          <div className="rail-divider" />

          <button
            type="button"
            className="rail-btn rail-goals"
            onClick={onOpenGoals}
            disabled={!world}
            data-tooltip="Goals & Guide"
            title="Goals and the guided start"
            aria-label="Goals and guide"
          >
            <Flag size={18} />
          </button>

          <button
            type="button"
            className="rail-btn"
            onClick={onOpenObservatory}
            disabled={!world}
            data-tooltip="Observatory Analytics"
            title="Planetary Observatory & Analytics"
            aria-label="Planetary Observatory"
          >
            <BarChart3 size={18} />
          </button>

          <button
            type="button"
            className="rail-btn"
            onClick={onOpenHallOfLegends}
            disabled={!world}
            data-tooltip="Hall of Legends"
            title="Hall of Legends & Otherworlder Registry"
            aria-label="Hall of Legends"
          >
            <LegendsGlyph size={18} />
          </button>

          <button
            type="button"
            className="rail-btn"
            onClick={onOpenNarrator}
            disabled={!world}
            data-tooltip="Chronicle Annals"
            title="Historical Annals & Chronicle Narrator"
            aria-label="Historical Annals"
          >
            <ChronicleGlyph size={18} />
          </button>

          <button
            type="button"
            className={`rail-btn ${
              world?.observer_mode === "intervention_enabled" ? "rail-btn-amber" : ""
            }`}
            onClick={onOpenObserverConsole}
            disabled={!world}
            data-tooltip="Observer Console"
            title="Observer Console & Authorized Interventions"
            aria-label="Observer Console"
          >
            {world?.observer_mode === "intervention_enabled" ? (
              <ShieldAlert size={18} />
            ) : (
              <OtherworldGlyph size={18} />
            )}
          </button>
        </div>

        <div className="rail-group rail-group-bottom">
          <button
            type="button"
            className="rail-btn"
            onClick={onOpenDiagnostics}
            data-tooltip="System Diagnostics"
            title="System Diagnostics & Performance"
            aria-label="System Diagnostics"
          >
            <Cpu size={18} />
          </button>
          <button
            type="button"
            className="rail-btn"
            onClick={onOpenSettings}
            data-tooltip="Themes & Preferences"
            title="System Preferences, Themes & Accessibility"
            aria-label="System Settings"
          >
            <SettingsGlyph size={18} />
          </button>
        </div>
      </nav>

      {telemetryOpen && (
        <aside className="telemetry-drawer" aria-label="Planetary Telemetry Drawer">
          <div className="telemetry-drawer-header">
            <div className="telemetry-drawer-title">
              <WorldGlyph size={15} className="text-gold" />
              <span>PLANETARY TELEMETRY</span>
            </div>
            <button
              type="button"
              className="btn-icon-mini"
              onClick={onToggleTelemetry}
              title="Collapse Telemetry Drawer (T)"
              aria-label="Collapse Telemetry Drawer"
            >
              <ChevronLeft size={14} />
            </button>
          </div>

          <div className="telemetry-drawer-body">
            {world ? (
              <>
                <div className="td-section">
                  <div className="td-world-name">{world.name}</div>
                  <div className="td-badges">
                    <span
                      className={`td-chip ${
                        world.world_theme === "high_fantasy_isekai" ? "chip-violet" : "chip-cyan"
                      }`}
                    >
                      {world.world_theme === "high_fantasy_isekai"
                        ? "High Fantasy–Isekai"
                        : "Natural Civilization"}
                    </span>
                    <span className="td-chip mono-value">
                      {world.width}×{world.height}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="td-hash-btn mono-value"
                    onClick={handleCopyHash}
                    title={`Seed: ${world.seed}\nTerrain Hash: ${world.world_hash}\nSim Hash: ${world.simulation_hash}`}
                  >
                    <span>SEED {world.seed}</span>
                    <span className="muted">·{world.world_hash.slice(0, 8)}</span>
                    {copiedHash ? (
                      <Check size={11} className="text-emerald" />
                    ) : (
                      <Copy size={11} />
                    )}
                  </button>
                </div>

                {/* Population & Civilization Snapshot */}
                <div className="td-section">
                  <div className="td-section-label">
                    <Users size={11} className="text-cyan" /> CIVILIZATION VITALS
                  </div>
                  <div className="td-stat-grid mono-value">
                    <div className="td-stat">
                      <span className="td-stat-k">Living</span>
                      <span className="td-stat-v text-emerald">{population.living}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Deceased</span>
                      <span className="td-stat-v muted">{population.deceased}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Families</span>
                      <span className="td-stat-v">{population.active_families}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Max Gen</span>
                      <span className="td-stat-v text-gold">G{population.max_generation}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Settlements</span>
                      <span className="td-stat-v text-cyan">{civic.active_settlements}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Polities</span>
                      <span className="td-stat-v">{civic.total_polities}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Guilds</span>
                      <span className="td-stat-v">{civic.active_guilds}</span>
                    </div>
                    <div className="td-stat">
                      <span className="td-stat-k">Trade Routes</span>
                      <span className="td-stat-v">{economy.active_trade_routes}</span>
                    </div>
                  </div>
                </div>

                {/* Climate & Seasons */}
                <div className="td-section">
                  <div className="td-section-label">CLIMATE &amp; SEASONS</div>
                  <div className="td-kv-list mono-value">
                    <div className="td-kv">
                      <span>North / South</span>
                      <span>
                        {clock.north_season || clock.season} / {clock.south_season || "Autumn"}
                      </span>
                    </div>
                    <div className="td-kv">
                      <span>Mean Temp</span>
                      <span>{(climate.mean_temperature * 100).toFixed(0)}°</span>
                    </div>
                    <div className="td-kv">
                      <span>Moisture / Aridity</span>
                      <span>
                        {(climate.mean_moisture * 100).toFixed(0)}% /{" "}
                        {(climate.mean_aridity * 100).toFixed(0)}%
                      </span>
                    </div>
                    <div className="td-kv">
                      <span>Ambient Mana</span>
                      <span className="text-violet">
                        {(climate.mean_mana * 100).toFixed(0)}%
                      </span>
                    </div>
                    <div className="td-kv">
                      <span>Renewables</span>
                      <span className="text-emerald">
                        {(climate.renewable_ratio * 100).toFixed(0)}%
                      </span>
                    </div>
                  </div>
                </div>

                {/* Awakening & Ecosystem Core */}
                <div className="td-section">
                  <div className="td-section-label">
                    <Sparkles size={11} className="text-violet" /> SUBSTRATE SYSTEMS
                  </div>
                  <div className="td-kv-list mono-value">
                    <div className="td-kv">
                      <span>Souls</span>
                      <span className={population.awakened ? "text-emerald" : "muted"}>
                        {population.awakened ? "AWAKENED" : "UNINHABITED"}
                      </span>
                    </div>
                    <div className="td-kv">
                      <span>Legends Eco</span>
                      <span className={world.ecosystems_initialized ? "text-emerald" : "muted"}>
                        {world.ecosystems_initialized
                          ? `${legends.wildlife_groups_alive}W / ${legends.monsters_alive}M`
                          : "DISABLED"}
                      </span>
                    </div>
                    <div className="td-kv">
                      <span>Otherworlders</span>
                      <span className={world.otherworld_enabled ? "text-violet" : "muted"}>
                        {world.otherworld_enabled
                          ? `${otherworld.otherworlders_living} active`
                          : "DISABLED"}
                      </span>
                    </div>
                    <div className="td-kv">
                      <span>Observer Mode</span>
                      <span
                        className={
                          world.observer_mode === "intervention_enabled"
                            ? "text-amber"
                            : "text-cyan"
                        }
                      >
                        {world.observer_mode === "intervention_enabled"
                          ? "INTERVENTION"
                          : "OBSERVE ONLY"}
                      </span>
                    </div>
                  </div>

                  {!population.awakened && (
                    <button
                      type="button"
                      className="btn btn-cyan full-width"
                      style={{ marginTop: 8 }}
                      disabled={busy}
                      onClick={onOpenAwakening}
                    >
                      <Sparkles size={13} />
                      <span>Awaken Initial Souls</span>
                    </button>
                  )}

                  {population.awakened && !world.ecosystems_initialized && (
                    <button
                      type="button"
                      className="btn btn-subtle full-width"
                      style={{ marginTop: 8 }}
                      disabled={busy}
                      onClick={onInitializeLegends}
                    >
                      <Swords size={13} />
                      <span>Initialize Legends Ecology</span>
                    </button>
                  )}
                </div>
              </>
            ) : (
              <div className="td-empty">
                <p>No planetary substrate loaded.</p>
                <button type="button" className="btn btn-cyan" onClick={onOpenGenesis}>
                  <PlusCircle size={13} />
                  <span>Create World</span>
                </button>
              </div>
            )}
          </div>
        </aside>
      )}
    </div>
  );
}
