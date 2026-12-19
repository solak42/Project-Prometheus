import { useState } from "react";
import { Award, FastForward, Square, X } from "lucide-react";
import type { ChronicleStatus, ChronicleSummary, WorldMetadata } from "../types/simulation";
import { formatCopper } from "../utils/mapColors";

interface ChronicleModalProps {
  open: boolean;
  world: WorldMetadata | null;
  status: ChronicleStatus;
  summary: ChronicleSummary | null;
  onStart: (years: number) => Promise<void>;
  onCancelRun: () => Promise<void>;
  onClose: () => void;
}

const PRESET_YEARS = [1, 10, 50, 100] as const;

export function ChronicleModal({
  open,
  world,
  status,
  summary,
  onStart,
  onCancelRun,
  onClose,
}: ChronicleModalProps) {
  const [selectedYears, setSelectedYears] = useState<number>(10);
  const [customYears, setCustomYears] = useState<string>("25");
  const [useCustom, setUseCustom] = useState(false);

  if (!open || !world) return null;

  const effectiveYears = useCustom
    ? Math.max(1, Math.min(200, Number(customYears) || 1))
    : selectedYears;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="chronicle-title">
      <div className="modal-card modal-wide">
        <div className="modal-header">
          <FastForward size={18} className="text-gold" />
          <h3 id="chronicle-title">CHRONICLE MODE — HISTORICAL FAST-FORWARD</h3>
          {!status.active && (
            <button type="button" className="hud-icon-btn" style={{ marginLeft: "auto" }} onClick={onClose} aria-label="Close">
              <X size={14} />
            </button>
          )}
        </div>

        <p className="modal-body">
          Advance <strong>{world.name}</strong> deterministically through decades of history without
          skipping any survival, climate, reproduction, or progression calculations. Graphical
          refreshes are throttled during fast-forward, seasonal autosaves remain active, and the
          clock automatically pauses at the target year.
        </p>

        {status.active ? (
          <div className="chronicle-progress-box">
            <div className="chronicle-progress-top mono-value">
              <span className="text-gold">ADVANCING {status.years_requested} YEARS...</span>
              <span>{status.progress_pct.toFixed(1)}%</span>
            </div>
            <div className="meter-track" style={{ height: 9 }}>
              <div
                className="meter-fill"
                style={{ width: `${status.progress_pct}%`, backgroundColor: "#FBBF24" }}
              />
            </div>
            <div className="chronicle-progress-meta mono-value muted">
              <span>
                TICK {status.current_tick.toLocaleString()} / {status.target_tick.toLocaleString()}
              </span>
              <span className="text-cyan">{status.actual_tps.toFixed(0)} ticks/s</span>
            </div>
            <div className="modal-actions">
              <button type="button" className="btn btn-amber" onClick={onCancelRun}>
                <Square size={13} />
                <span>Stop &amp; Save Safely</span>
              </button>
            </div>
          </div>
        ) : (
          <div className="chronicle-launcher">
            <div className="micro-label">SELECT FAST-FORWARD DURATION</div>
            <div className="chronicle-preset-row">
              {PRESET_YEARS.map((yr) => (
                <button
                  key={yr}
                  type="button"
                  className={`btn mono-value ${!useCustom && selectedYears === yr ? "btn-gold" : "btn-subtle"}`}
                  onClick={() => {
                    setUseCustom(false);
                    setSelectedYears(yr);
                  }}
                >
                  +{yr} {yr === 1 ? "Year" : "Years"}
                </button>
              ))}
              <div className="custom-year-box">
                <input
                  type="number"
                  min={1}
                  max={200}
                  className="terminal-input mono-value"
                  style={{ width: 72 }}
                  value={customYears}
                  onFocus={() => setUseCustom(true)}
                  onChange={(e) => {
                    setUseCustom(true);
                    setCustomYears(e.target.value);
                  }}
                  aria-label="Custom years"
                />
                <span className="muted mono-value" style={{ fontSize: 11 }}>
                  yrs
                </span>
              </div>
            </div>

            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={onClose}>
                Close
              </button>
              <button
                type="button"
                className="btn btn-gold"
                onClick={() => onStart(effectiveYears)}
              >
                <FastForward size={14} />
                <span>
                  Run Chronicle (+{effectiveYears}y / {(effectiveYears * 360).toLocaleString()} ticks)
                </span>
              </button>
            </div>
          </div>
        )}

        {summary && !status.active && (
          <div className="chronicle-summary-card">
            <div className="sub-section-title">
              <Award size={13} className="text-gold" />
              <span>
                LAST CHRONICLE REPORT — YEAR {summary.start_year} TO YEAR {summary.end_year}
                {summary.cancelled ? " (STOPPED EARLY)" : ""}
              </span>
              <span className="mono-value muted" style={{ marginLeft: "auto" }}>
                {summary.elapsed_seconds.toFixed(1)}s
              </span>
            </div>

            <div className="chronicle-stat-grid mono-value">
              <div className="chronicle-stat">
                <span className="micro-label">LIVING SOULS</span>
                <span className="text-emerald">
                  {summary.start_living} → {summary.end_living}
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">BIRTHS / DEATHS</span>
                <span>
                  <em className="text-emerald">+{summary.births}</em> /{" "}
                  <em className="text-amber">-{summary.deaths}</em>
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">NEW FAMILIES</span>
                <span className="text-cyan">{summary.new_families}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">CLASS AWAKENINGS</span>
                <span className="text-violet">{summary.class_awakenings}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">MAX GENERATION</span>
                <span className="text-gold">GEN {summary.max_generation}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">HIGHEST LEVEL</span>
                <span className="text-gold">LV.{summary.highest_level}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">SETTLEMENTS</span>
                <span className="text-emerald">
                  +{summary.settlements_founded ?? 0}
                  {(summary.settlements_abandoned ?? 0) > 0 && (
                    <em className="text-amber" style={{ fontStyle: "normal" }}>
                      {" "}
                      / -{summary.settlements_abandoned}
                    </em>
                  )}
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">SETTLED POP</span>
                <span className="text-cyan">
                  {summary.start_settled ?? 0} → {summary.end_settled ?? 0}
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">BUILDINGS BUILT</span>
                <span className="text-gold">{summary.buildings_constructed ?? 0}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">FARM HARVEST</span>
                <span className="text-emerald">+{summary.agricultural_harvest_total ?? 0}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">LEADERSHIP / POLITIES</span>
                <span className="text-violet">
                  {summary.leadership_changes ?? 0}L · {summary.polities_formed ?? 0}P
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">GUILDS / MIGRATIONS</span>
                <span className="text-cyan">
                  {summary.guilds_founded ?? 0}G · {summary.migrations ?? 0}M
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">MARKETS / CURRENCY</span>
                <span className="text-gold">
                  +{summary.markets_opened ?? 0}M · +{summary.currencies_adopted ?? 0}C
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">COIN MINTED</span>
                <span className="text-gold">{formatCopper(summary.currency_minted ?? 0)}</span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">ITEMS / REFINED</span>
                <span className="text-violet">
                  {summary.items_crafted ?? 0}I · {summary.goods_refined ?? 0}G
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">TRADES / CARAVANS</span>
                <span className="text-cyan">
                  {summary.trade_transactions ?? 0}T · {summary.caravans_completed ?? 0}C
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">AWAKENED / SPELLS</span>
                <span className="text-violet">
                  +{summary.magical_awakenings ?? 0}M · {summary.spells_cast ?? 0}C
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">TECH / MAGITECH</span>
                <span className="text-emerald">
                  +{summary.technologies_discovered ?? 0}T · +{summary.magitech_devices_built ?? 0}M
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">ENCHANTS / UNIQUE</span>
                <span className="text-gold">
                  {summary.enchantments_completed ?? 0}E · {summary.unique_skills_earned ?? 0}U
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">COMBAT / MONSTERS</span>
                <span className="text-amber">
                  {summary.combat_encounters ?? 0}C · {summary.monsters_defeated ?? 0}M · {summary.citizens_fallen_combat ?? 0}†
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">QUESTS / PARTIES</span>
                <span className="text-cyan">
                  {summary.quests_completed ?? 0}Q · {summary.parties_formed ?? 0}P
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">LABYRINTH / RELICS</span>
                <span className="text-violet">
                  {summary.dungeon_floors_cleared ?? 0}F · {summary.guardians_defeated ?? 0}G · {summary.artifacts_ascended ?? 0}A
                </span>
              </div>
              <div className="chronicle-stat">
                <span className="micro-label">TREATIES / HAZARDS</span>
                <span className="text-emerald">
                  {summary.diplomatic_treaties ?? 0}T · {summary.disasters_occurred ?? 0}D
                </span>
              </div>
            </div>

            {summary.notable_items_crafted && summary.notable_items_crafted.length > 0 && (
              <div className="chronicle-highlights" style={{ marginTop: 8 }}>
                <div className="micro-label">NOTABLE CRAFTED EQUIPMENT</div>
                {summary.notable_items_crafted.map((itemStr, i) => (
                  <div key={i} className="chronicle-highlight-row text-violet">
                    ◆ {itemStr}
                  </div>
                ))}
              </div>
            )}

            {summary.highlights.length > 0 && (
              <div className="chronicle-highlights">
                <div className="micro-label">HISTORICAL HIGHLIGHTS</div>
                {summary.highlights.map((h, i) => (
                  <div key={i} className="chronicle-highlight-row">
                    • {h}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
