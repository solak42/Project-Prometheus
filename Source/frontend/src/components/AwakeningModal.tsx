import { useEffect, useState } from "react";
import { Sparkles, Users } from "lucide-react";
import type {
  AllocationModeType,
  AwakenPopulationRequest,
  SpeciesConfig,
  WorldMetadata,
  WorldThemeType,
} from "../types/simulation";

interface AwakeningModalProps {
  open: boolean;
  world: WorldMetadata | null;
  allSpecies: SpeciesConfig[];
  busy: boolean;
  onConfirm: (payload: AwakenPopulationRequest) => Promise<void>;
  onCancel: () => void;
}

export function AwakeningModal({
  open,
  world,
  allSpecies,
  busy,
  onConfirm,
  onCancel,
}: AwakeningModalProps) {
  const [theme, setTheme] = useState<WorldThemeType>("high_fantasy_isekai");
  const [populationSize, setPopulationSize] = useState(100);
  const [allocationMode, setAllocationMode] = useState<AllocationModeType>("balanced");
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    if (!open || !world) return;
    setTheme(world.world_theme);
    setPopulationSize(100);
    setAllocationMode("balanced");
    setConfirmed(false);
    const initial: Record<string, number> = {};
    for (const s of allSpecies) {
      initial[s.id] = 10;
    }
    setWeights(initial);
  }, [open, world, allSpecies]);

  if (!open || !world) return null;

  const visibleSpecies =
    theme === "natural_civilization"
      ? allSpecies.filter((s) => s.id === "human")
      : allSpecies;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!confirmed) return;
    await onConfirm({
      population_size: Math.max(1, Math.min(5000, populationSize)),
      allocation_mode: theme === "natural_civilization" ? "balanced" : allocationMode,
      species_weights: allocationMode === "custom" ? weights : undefined,
      world_theme: theme,
      confirmed: true,
    });
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="awaken-title">
      <div className="modal-card modal-wide">
        <div className="modal-header">
          <Sparkles size={18} className="text-violet" />
          <h3 id="awaken-title">AWAKENING — INTRODUCE FIRST GENERATION</h3>
        </div>

        <p className="modal-body">
          Introduce autonomous First Generation founders into <strong>{world.name}</strong> (seed{" "}
          <span className="mono-value text-cyan">{world.seed}</span>, tick {world.current_tick}).
          Founders begin at <strong>Level 1 (Unawakened)</strong> with viable starting access to
          food and freshwater—survival is never guaranteed.
        </p>

        <form className="awaken-form" onSubmit={handleSubmit}>
          <div className="awaken-grid">
            <label className="field">
              <span className="micro-label">WORLD THEME</span>
              <select
                className="terminal-input"
                value={theme}
                onChange={(e) => setTheme(e.target.value as WorldThemeType)}
                disabled={busy}
              >
                <option value="high_fantasy_isekai">High Fantasy–Isekai (6 Intelligent Species)</option>
                <option value="natural_civilization">Natural Civilization (Human Only)</option>
              </select>
            </label>

            <label className="field">
              <span className="micro-label">INITIAL POPULATION (RECOMMENDED: 100)</span>
              <div className="pop-input-row">
                <input
                  type="range"
                  min={10}
                  max={2500}
                  step={10}
                  value={Math.min(2500, populationSize)}
                  onChange={(e) => setPopulationSize(Number(e.target.value))}
                  disabled={busy}
                />
                <input
                  type="number"
                  className="terminal-input mono-value pop-num"
                  min={1}
                  max={5000}
                  value={populationSize}
                  onChange={(e) => setPopulationSize(Math.max(1, Math.min(5000, Number(e.target.value) || 1)))}
                  disabled={busy}
                />
              </div>
            </label>
          </div>

          {theme === "high_fantasy_isekai" && (
            <div className="field">
              <span className="micro-label">SPECIES ALLOCATION MODE</span>
              <div className="mode-row">
                {(["balanced", "randomized", "custom"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    className={`btn btn-xs ${allocationMode === mode ? "btn-violet" : "btn-subtle"}`}
                    onClick={() => setAllocationMode(mode)}
                    disabled={busy}
                  >
                    {mode.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="species-preview-grid">
            {visibleSpecies.map((sp) => (
              <div key={sp.id} className="species-chip-card">
                <div className="species-chip-top">
                  <span className="species-dot" style={{ backgroundColor: sp.color }} />
                  <strong>{sp.name}</strong>
                  <span className="mono-value muted">~{sp.average_lifespan_years}y</span>
                </div>
                <span className="species-chip-desc">{sp.description}</span>
                {theme === "high_fantasy_isekai" && allocationMode === "custom" && (
                  <label className="weight-row mono-value">
                    <span>Weight</span>
                    <input
                      type="range"
                      min={0}
                      max={30}
                      value={weights[sp.id] ?? 10}
                      onChange={(e) =>
                        setWeights((prev) => ({ ...prev, [sp.id]: Number(e.target.value) }))
                      }
                    />
                    <span>{weights[sp.id] ?? 10}</span>
                  </label>
                )}
              </div>
            ))}
          </div>

          <label className="confirm-check">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              disabled={busy}
            />
            <span>
              I confirm awakening {populationSize} First Generation founders into{" "}
              <strong>{world.name}</strong>. This can only be performed once per world.
            </span>
          </label>

          <div className="modal-actions">
            <button type="button" className="btn btn-ghost" onClick={onCancel} disabled={busy}>
              Cancel
            </button>
            <button type="submit" className="btn btn-violet" disabled={busy || !confirmed}>
              <Users size={14} />
              <span>Awaken {populationSize} Souls</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
