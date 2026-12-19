import { useEffect, useRef, useState } from "react";
import {
  Archive,
  BarChart3,
  ChevronDown,
  Cpu,
  FastForward,
  Menu,
  Pause,
  Play,
  PlusCircle,
  Save,
  SkipForward,
  Sparkles,
} from "lucide-react";
import {
  ChronicleGlyph,
  LegendsGlyph,
  OtherworldGlyph,
  SettingsGlyph,
} from "./ui/FantasyIcons";
import type {
  AutosaveStatus,
  ChronicleStatus,
  CivicSummary,
  ClockState,
  PopulationSummary,
  WorldMetadata,
} from "../types/simulation";
import { PrometheusEmblem } from "./ui/SystemPrimitives";
import { APP_VERSION_LABEL } from "../config/version";

interface TopTelemetryBarProps {
  world: WorldMetadata | null;
  worlds: WorldMetadata[];
  clock: ClockState;
  population: PopulationSummary;
  civic: CivicSummary;
  autosave: AutosaveStatus;
  chronicle: ChronicleStatus;
  busy: boolean;
  onSelectWorld: (worldId: string) => void;
  onToggleRun: () => void;
  onStep: () => void;
  onSetSpeed: (speed: number) => void;
  onSetAutosaveInterval: (interval: number) => void;
  onSave: () => void;
  onOpenChronicle: () => void;
  onOpenGenesis: () => void;
  onOpenWorldManager: () => void;
  onOpenHallOfLegends: () => void;
  onOpenNarrator: () => void;
  onOpenObserverConsole: () => void;
  onOpenObservatory: () => void;
  onOpenDiagnostics: () => void;
  onOpenSettings: () => void;
  onResetInterface?: () => void;
}

const SPEEDS = [1, 2, 5, 10, 25, 50, 100, 999] as const;
const AUTOSAVE_OPTIONS: Array<{ value: number; label: string }> = [
  { value: 0, label: "Seasonal (90t)" },
  { value: 15, label: "Every 15t" },
  { value: 30, label: "Every 30t" },
  { value: 45, label: "Every 45t" },
  { value: 90, label: "Every 90t" },
];

export function TopTelemetryBar({
  world,
  worlds,
  clock,
  population,
  civic,
  autosave,
  chronicle,
  busy,
  onSelectWorld,
  onToggleRun,
  onStep,
  onSetSpeed,
  onSetAutosaveInterval,
  onSave,
  onOpenChronicle,
  onOpenGenesis,
  onOpenWorldManager,
  onOpenHallOfLegends,
  onOpenNarrator,
  onOpenObserverConsole,
  onOpenObservatory,
  onOpenDiagnostics,
  onOpenSettings,
  onResetInterface,
}: TopTelemetryBarProps) {
  const [toolsOpen, setToolsOpen] = useState(false);
  const toolsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!toolsOpen) return;
    const onDocClick = (e: MouseEvent) => {
      if (toolsRef.current && !toolsRef.current.contains(e.target as Node)) {
        setToolsOpen(false);
      }
    };
    window.addEventListener("mousedown", onDocClick);
    return () => window.removeEventListener("mousedown", onDocClick);
  }, [toolsOpen]);

  const formattedTick = String(clock.tick).padStart(5, "0");
  const formattedYear = String(clock.year).padStart(2, "0");
  const formattedDay = String(clock.day).padStart(2, "0");
  const northSeason = (clock.north_season || clock.season).slice(0, 3).toUpperCase();
  const southSeason = (clock.south_season || "Autumn").slice(0, 3).toUpperCase();

  return (
    <header className="top-bar-v2" role="banner">
      {/* Left: Brand + Active World Switcher */}
      <div className="tb2-left">
        <div className="tb2-brand">
          <PrometheusEmblem size={22} />
          <span className="tb2-brand-name">PROMETHEUS</span>
          <span className="tb2-version mono-value">{APP_VERSION_LABEL}</span>
        </div>

        <div className="tb2-divider" />

        <div className="tb2-world-picker">
          <select
            className="tb2-world-select"
            aria-label="Active World"
            value={world?.id ?? ""}
            disabled={busy || worlds.length === 0}
            onChange={(e) => {
              if (e.target.value && e.target.value !== world?.id) {
                onSelectWorld(e.target.value);
              }
            }}
          >
            {worlds.length === 0 && <option value="">No Saved Worlds</option>}
            {worlds.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name} ({w.width}×{w.height} · T{w.current_tick})
              </option>
            ))}
          </select>
          {world && (
            <span
              className={`tb2-theme-dot ${
                world.world_theme === "high_fantasy_isekai" ? "dot-violet" : "dot-cyan"
              }`}
              title={
                world.world_theme === "high_fantasy_isekai"
                  ? "High Fantasy–Isekai World"
                  : "Natural Civilization World"
              }
            >
              {world.world_theme === "high_fantasy_isekai" ? (
                <Sparkles size={11} />
              ) : (
                "NAT"
              )}
            </span>
          )}
        </div>

        {world && (
          <div className="tb2-vitals mono-value" title="Living Souls / Settlements / Max Generation">
            <span className="text-emerald">{population.living}</span>
            <span className="muted"> souls</span>
            <span className="tb2-dot">·</span>
            <span className="text-cyan">{civic.active_settlements}</span>
            <span className="muted"> setts</span>
          </div>
        )}
      </div>

      {/* Center: Calendar + Playback + Speed + Chronicle */}
      <div className="tb2-center">
        <div className="tb2-calendar mono-value" title={`Tick ${clock.tick} · Year ${clock.year}, Day ${clock.day}`}>
          <span className="tb2-cal-main">
            Y{formattedYear}·D{formattedDay}
          </span>
          <span className="tb2-hemi hemi-n" title={`North: ${clock.north_season || clock.season}`}>
            N:{northSeason}
          </span>
          <span className="tb2-hemi hemi-s" title={`South: ${clock.south_season || "Autumn"}`}>
            S:{southSeason}
          </span>
          <span className="tb2-tick muted">T{formattedTick}</span>
          <span
            className={`tb2-run-dot ${
              chronicle.active ? "chronicle" : clock.running ? "running" : "paused"
            }`}
            title={
              chronicle.active
                ? `Chronicle Mode (${chronicle.progress_pct.toFixed(0)}%)`
                : clock.running
                ? "Running"
                : "Paused"
            }
          />
        </div>

        <div className="tb2-playback">
          <button
            type="button"
            className={`tb2-btn ${clock.running ? "tb2-btn-amber" : "tb2-btn-cyan"}`}
            onClick={onToggleRun}
            disabled={!world || busy || chronicle.active}
            title={clock.running ? "Pause simulation (Space)" : "Resume simulation (Space)"}
          >
            {clock.running ? <Pause size={13} /> : <Play size={13} />}
            <span>{clock.running ? "Pause" : "Run"}</span>
          </button>

          <button
            type="button"
            className="tb2-btn tb2-btn-ghost"
            onClick={onStep}
            disabled={!world || busy || chronicle.active}
            title="Advance 1 tick (.)"
          >
            <SkipForward size={13} />
            <span>+1</span>
          </button>

          <select
            className="tb2-speed-select mono-value"
            aria-label="Simulation speed"
            value={clock.speed}
            disabled={!world || busy || chronicle.active}
            onChange={(e) => onSetSpeed(Number(e.target.value))}
          >
            {SPEEDS.map((spd) => (
              <option key={spd} value={spd}>
                {spd === 999 ? "MAX" : `${spd}x`}
              </option>
            ))}
          </select>

          <button
            type="button"
            className={`tb2-btn ${chronicle.active ? "tb2-btn-gold" : "tb2-btn-ghost"}`}
            onClick={onOpenChronicle}
            disabled={!world || busy}
            title="Chronicle Mode — Historical Fast-Forward"
          >
            <FastForward size={13} className="text-gold" />
            <span>{chronicle.active ? `${chronicle.progress_pct.toFixed(0)}%` : "Chronicle"}</span>
          </button>
        </div>
      </div>

      {/* Right: Save + Tools Popover + Settings */}
      <div className="tb2-right">
        <button
          type="button"
          className={`tb2-btn ${autosave.dirty ? "tb2-btn-cyan-outline" : "tb2-btn-ghost"}`}
          onClick={onSave}
          disabled={!world || busy}
          title={`Save world to SQLite (Last: ${autosave.last_save_reason} T${autosave.last_saved_tick})`}
        >
          <Save size={13} />
          <span>Save</span>
          {autosave.dirty && <span className="tb2-dirty-dot" aria-label="Unsaved changes" />}
        </button>

        <div className="tb2-tools-wrap" ref={toolsRef}>
          <button
            type="button"
            className={`tb2-btn tb2-btn-ghost ${toolsOpen ? "active" : ""}`}
            onClick={() => setToolsOpen((v) => !v)}
            aria-expanded={toolsOpen}
            aria-haspopup="menu"
            title="World & Observation Tools"
          >
            <Menu size={13} />
            <span>Tools</span>
            <ChevronDown size={12} />
          </button>

          {toolsOpen && (
            <div className="tb2-popover" role="menu">
              <div className="tb2-pop-label">WORLDS</div>
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                onClick={() => {
                  setToolsOpen(false);
                  onOpenGenesis();
                }}
              >
                <PlusCircle size={13} className="text-cyan" />
                <span>World Genesis (New Planet)</span>
              </button>
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                onClick={() => {
                  setToolsOpen(false);
                  onOpenWorldManager();
                }}
              >
                <Archive size={13} className="text-cyan" />
                <span>Worlds, Checkpoints &amp; Archives</span>
              </button>

              <div className="tb2-pop-sep" />
              <div className="tb2-pop-label">OBSERVATION</div>
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                disabled={!world}
                onClick={() => {
                  setToolsOpen(false);
                  onOpenObservatory();
                }}
              >
                <BarChart3 size={13} className="text-cyan" />
                <span>Planetary Observatory</span>
              </button>
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                disabled={!world}
                onClick={() => {
                  setToolsOpen(false);
                  onOpenHallOfLegends();
                }}
              >
                <LegendsGlyph size={14} className="text-gold" />
                <span>Hall of Legends &amp; Otherworlders</span>
              </button>
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                disabled={!world}
                onClick={() => {
                  setToolsOpen(false);
                  onOpenNarrator();
                }}
              >
                <ChronicleGlyph size={14} className="text-violet" />
                <span>Chronicle Annals (Narrator)</span>
              </button>
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                disabled={!world}
                onClick={() => {
                  setToolsOpen(false);
                  onOpenObserverConsole();
                }}
              >
                <OtherworldGlyph size={14} className="text-amber" />
                <span>Observer Console</span>
              </button>

              <div className="tb2-pop-sep" />
              <div className="tb2-pop-label">AUTOSAVE INTERVAL</div>
              <div className="tb2-pop-row">
                <select
                  className="tb2-pop-select mono-value"
                  aria-label="Autosave interval"
                  value={autosave.interval_ticks}
                  disabled={!world || busy}
                  onChange={(e) => onSetAutosaveInterval(Number(e.target.value))}
                >
                  {AUTOSAVE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="tb2-pop-sep" />
              <button
                type="button"
                className="tb2-pop-item"
                role="menuitem"
                onClick={() => {
                  setToolsOpen(false);
                  onOpenDiagnostics();
                }}
              >
                <Cpu size={13} />
                <span>System Diagnostics</span>
              </button>
              {onResetInterface && (
                <button
                  type="button"
                  className="tb2-pop-item"
                  role="menuitem"
                  onClick={() => {
                    setToolsOpen(false);
                    onResetInterface();
                  }}
                >
                  <SettingsGlyph size={13} className="text-gold" />
                  <span>Reset Interface Settings</span>
                </button>
              )}
            </div>
          )}
        </div>

        <button
          type="button"
          className="tb2-btn tb2-btn-icon"
          onClick={onOpenSettings}
          title="System Preferences, Themes & Accessibility"
          aria-label="System Preferences"
        >
          <SettingsGlyph size={15} />
        </button>
      </div>
    </header>
  );
}
