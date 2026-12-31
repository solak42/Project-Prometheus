import { RotateCcw, Sliders, Volume2, VolumeX, X } from "lucide-react";
import {
  DEFAULT_PREFERENCES,
  THEME_META,
  type DensityMode,
  type FontScalePct,
  type UserPreferences,
} from "../../design/preferences";

/** Original geometric Prometheus System crest (100% original SVG, zero copyrighted logos). */
export function PrometheusEmblem({ size = 24 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="prom-emblem"
    >
      <polygon
        points="9,2 19,2 26,9 26,19 19,26 9,26 2,19 2,9"
        stroke="currentColor"
        strokeWidth="1.4"
        fill="none"
        opacity="0.85"
      />
      <polygon
        points="14,6 22,14 14,22 6,14"
        stroke="currentColor"
        strokeWidth="1.1"
        fill="none"
        opacity="0.45"
      />
      <rect
        x="11.5"
        y="11.5"
        width="5"
        height="5"
        transform="rotate(45 14 14)"
        fill="currentColor"
      />
    </svg>
  );
}

/** Color-coded RPG vital/stat bar with tabular monospace readout. */
export function StatBar({
  label,
  value,
  max,
  tone = "cyan",
  subtext,
}: {
  label: string;
  value: number;
  max: number;
  tone?: "vital" | "mana" | "stamina" | "xp" | "cyan" | "amber" | "danger";
  subtext?: string;
}) {
  const safeMax = Math.max(0.0001, max);
  const pct = Math.max(0, Math.min(100, (value / safeMax) * 100));
  return (
    <div className="sys-statbar">
      <div className="sys-statbar-head mono-value">
        <span className="sys-statbar-label">{label}</span>
        <span className="sys-statbar-val">
          {Math.round(value)}/{Math.round(max)}
          {subtext ? <span className="muted"> · {subtext}</span> : null}
        </span>
      </div>
      <div className="sys-statbar-track">
        <div className={`sys-statbar-fill tone-${tone}`} style={{ width: `${pct.toFixed(1)}%` }} />
      </div>
    </div>
  );
}

interface SystemSettingsModalProps {
  open: boolean;
  prefs: UserPreferences;
  onChangePrefs: (next: UserPreferences) => void;
  onResetLayout: () => void;
  onClose: () => void;
}

const FONT_SCALES: FontScalePct[] = [85, 95, 100, 110, 120];
const DENSITIES: Array<{ id: DensityMode; label: string }> = [
  { id: "compact", label: "Compact" },
  { id: "standard", label: "Standard" },
  { id: "comfortable", label: "Comfortable" },
];

export function SystemSettingsModal({
  open,
  prefs,
  onChangePrefs,
  onResetLayout,
  onClose,
}: SystemSettingsModalProps) {
  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel modal-wide"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="System Appearance and Layout Settings"
      >
        <div className="modal-header">
          <div className="modal-title-group">
            <Sliders size={16} className="text-cyan" />
            <h3>SYSTEM APPEARANCE, THEMES &amp; ACCESSIBILITY</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close Settings">
            <X size={16} />
          </button>
        </div>

        <div className="modal-body">
          <p className="muted small">
            All themes and layout settings are 100% offline, persisted locally in your browser, and
            never alter simulation state or history.
          </p>

          <div className="obs-card">
            <div className="obs-card-title">INTERFACE THEME ({THEME_META.length} OFFLINE THEMES)</div>
            <div className="theme-picker-grid">
              {THEME_META.map((t) => {
                const active = prefs.theme === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    className={`theme-card ${active ? "active" : ""}`}
                    onClick={() => onChangePrefs({ ...prefs, theme: t.id })}
                  >
                    <div className="theme-swatches">
                      {t.swatches.map((hex, i) => (
                        <span key={i} className="theme-swatch" style={{ backgroundColor: hex }} />
                      ))}
                    </div>
                    <div className="theme-card-name">
                      {t.name} {active && <span className="mini-pill pill-cyan">ACTIVE</span>}
                    </div>
                    <div className="theme-card-desc">{t.tagline}</div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="obs-grid">
            <div className="obs-card">
              <div className="obs-card-title">TYPOGRAPHY &amp; DENSITY</div>
              <div className="settings-row">
                <span className="small">Font Scaling</span>
                <div className="mgr-btn-row">
                  {FONT_SCALES.map((sc) => (
                    <button
                      key={sc}
                      type="button"
                      className={`btn btn-xs mono-value ${
                        prefs.fontScale === sc ? "btn-primary" : "btn-ghost"
                      }`}
                      onClick={() => onChangePrefs({ ...prefs, fontScale: sc })}
                    >
                      {sc}%
                    </button>
                  ))}
                </div>
              </div>

              <div className="settings-row">
                <span className="small">Interface Density</span>
                <div className="mgr-btn-row">
                  {DENSITIES.map((d) => (
                    <button
                      key={d.id}
                      type="button"
                      className={`btn btn-xs ${
                        prefs.density === d.id ? "btn-primary" : "btn-ghost"
                      }`}
                      onClick={() => onChangePrefs({ ...prefs, density: d.id })}
                    >
                      {d.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="settings-row">
                <span className="small">
                  Panel Opacity (<span className="mono-value">{Math.round(prefs.panelOpacity * 100)}%</span>)
                </span>
                <input
                  type="range"
                  min={72}
                  max={100}
                  step={2}
                  value={Math.round(prefs.panelOpacity * 100)}
                  onChange={(e) =>
                    onChangePrefs({ ...prefs, panelOpacity: Number(e.target.value) / 100 })
                  }
                />
              </div>
            </div>

            <div className="obs-card">
              <div className="obs-card-title">MOTION, AUDIO &amp; LAYOUT</div>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={prefs.reducedMotion}
                  onChange={(e) => onChangePrefs({ ...prefs, reducedMotion: e.target.checked })}
                />
                <span>Reduced Motion Mode (disables transitions &amp; animations)</span>
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={prefs.decorativeAnimations && !prefs.reducedMotion}
                  disabled={prefs.reducedMotion}
                  onChange={(e) =>
                    onChangePrefs({ ...prefs, decorativeAnimations: e.target.checked })
                  }
                />
                <span>Subtle Decorative System Transitions</span>
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={prefs.detailedBuildings}
                  onChange={(e) => onChangePrefs({ ...prefs, detailedBuildings: e.target.checked })}
                />
                <span>Detailed 3D Buildings, People and Creatures (turn off if the map feels slow)</span>
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={prefs.soundAlerts}
                  onChange={(e) => onChangePrefs({ ...prefs, soundAlerts: e.target.checked })}
                />
                <span>
                  {prefs.soundAlerts ? <Volume2 size={12} /> : <VolumeX size={12} />} Optional
                  Local Notification Chime (Off by default)
                </span>
              </label>

              <div className="mgr-btn-row" style={{ marginTop: 8 }}>
                <button type="button" className="btn btn-ghost btn-xs" onClick={onResetLayout}>
                  <RotateCcw size={12} /> Reset Panel Layout
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-xs"
                  onClick={() => onChangePrefs({ ...DEFAULT_PREFERENCES })}
                >
                  Reset Theme Defaults
                </button>
              </div>
            </div>
          </div>

          <div className="obs-card">
            <div className="obs-card-title">KEYBOARD SHORTCUTS</div>
            <div className="shortcut-grid mono-value small">
              <span><strong>Space</strong> Pause / Resume</span>
              <span><strong>.</strong> Single Step (+1)</span>
              <span><strong>F</strong> Full-Screen Map</span>
              <span><strong>N</strong> Toggle Notifications</span>
              <span><strong>I</strong> Toggle Right Inspector</span>
              <span><strong>T</strong> Toggle Telemetry Drawer</span>
              <span><strong>Shift+R</strong> Reset Layout</span>
              <span><strong>Esc</strong> Close Modal / Menu</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
