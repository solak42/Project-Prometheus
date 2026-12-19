import { Activity, Bell, Database, Maximize2, PanelRight, Radio } from "lucide-react";
import type {
  AutosaveStatus,
  PerformanceTelemetry,
  WorldMetadata,
} from "../types/simulation";
import { THEME_META, type ThemeId } from "../design/preferences";

interface BottomStatusBarProps {
  world: WorldMetadata | null;
  wsConnected: boolean;
  performance: PerformanceTelemetry;
  autosave: AutosaveStatus;
  canvasFps: number;
  themeId: ThemeId;
  notifCollapsed: boolean;
  unreadNotifications: number;
  rightCollapsed: boolean;
  fullscreenMap: boolean;
  onToggleNotif: () => void;
  onToggleRight: () => void;
  onToggleFullscreen: () => void;
  onOpenSettings: () => void;
}

export function BottomStatusBar({
  world,
  wsConnected,
  performance,
  autosave,
  canvasFps,
  themeId,
  notifCollapsed,
  unreadNotifications,
  rightCollapsed,
  fullscreenMap,
  onToggleNotif,
  onToggleRight,
  onToggleFullscreen,
  onOpenSettings,
}: BottomStatusBarProps) {
  const themeMeta = THEME_META.find((t) => t.id === themeId);

  return (
    <footer className="bottom-status-bar mono-value" role="contentinfo">
      <div className="bsb-group">
        <span className={`bsb-item ${wsConnected ? "text-emerald" : "text-amber"}`}>
          <Radio size={11} />
          <span>{wsConnected ? "LINK 127.0.0.1:8000" : "RECONNECTING"}</span>
        </span>
        <span className="bsb-sep">·</span>
        <span className="bsb-item" title="100% Local Offline Execution">
          OFFLINE
        </span>
        {world && (
          <>
            <span className="bsb-sep">·</span>
            <span
              className={`bsb-item ${performance.warning ? "text-amber" : ""}`}
              title={
                performance.warning ??
                `Average tick: ${performance.avg_tick_ms.toFixed(1)} ms | Actual: ${performance.actual_tps.toFixed(1)} TPS`
              }
            >
              <Activity size={11} />
              <span>
                {performance.actual_tps.toFixed(1)} TPS ({performance.avg_tick_ms.toFixed(1)}ms)
              </span>
            </span>
            <span className="bsb-sep">·</span>
            <span className="bsb-item" title="Measured Canvas frame rate">
              {canvasFps > 0 ? `${canvasFps} FPS` : "IDLE FPS"}
            </span>
            {performance.memory_mb ? (
              <>
                <span className="bsb-sep">·</span>
                <span className="bsb-item" title="Backend process resident memory">
                  {Math.round(performance.memory_mb)} MB RAM
                </span>
              </>
            ) : null}
            <span className="bsb-sep">·</span>
            <span
              className={`bsb-item ${autosave.dirty ? "text-amber" : "text-emerald"}`}
              title={`SQLite Schema v10 · Last save: ${autosave.last_save_reason} @ Tick ${autosave.last_saved_tick}`}
            >
              <Database size={11} />
              <span>
                SQLite v10 · {autosave.dirty ? "UNSAVED" : `SAVED T${autosave.last_saved_tick}`}
              </span>
            </span>
          </>
        )}
      </div>

      <div className="bsb-group">
        {world && (
          <span className="bsb-item bsb-scale">
            {world.width}×{world.height}
          </span>
        )}
        <button
          type="button"
          className="bsb-btn"
          onClick={onOpenSettings}
          title="Change visual theme & preferences"
        >
          {themeMeta?.name ?? "System Awakening"}
        </button>
        <button
          type="button"
          className={`bsb-btn ${!notifCollapsed ? "active" : ""}`}
          onClick={onToggleNotif}
          title="Toggle Notification Center (N)"
        >
          <Bell size={11} />
          <span>Feed{unreadNotifications > 0 ? ` (${unreadNotifications})` : ""}</span>
        </button>
        <button
          type="button"
          className={`bsb-btn ${!rightCollapsed ? "active" : ""}`}
          onClick={onToggleRight}
          title="Toggle Right Inspector (I)"
        >
          <PanelRight size={11} />
          <span>Inspector</span>
        </button>
        <button
          type="button"
          className={`bsb-btn ${fullscreenMap ? "active" : ""}`}
          onClick={onToggleFullscreen}
          title="Toggle Full-Screen Map (F)"
        >
          <Maximize2 size={11} />
          <span>Map</span>
        </button>
      </div>
    </footer>
  );
}
