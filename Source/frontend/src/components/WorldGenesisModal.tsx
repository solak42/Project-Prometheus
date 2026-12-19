import { useState } from "react";
import { Dices, PlusCircle, X } from "lucide-react";
import type { WorldThemeType } from "../types/simulation";
import { generateClientSeed } from "../utils/mapColors";

interface WorldGenesisModalProps {
  open: boolean;
  busy: boolean;
  onCreateWorld: (
    name: string,
    seed: string,
    worldTheme: WorldThemeType,
    otherworldEnabled?: boolean,
    worldSize?: number,
    confirmedLargeWorld?: boolean
  ) => Promise<void>;
  onClose: () => void;
}

export function WorldGenesisModal({
  open,
  busy,
  onCreateWorld,
  onClose,
}: WorldGenesisModalProps) {
  const [name, setName] = useState("Aethelgard Prime");
  const [seed, setSeed] = useState("AWAKENING-001");
  const [worldTheme, setWorldTheme] = useState<WorldThemeType>("high_fantasy_isekai");
  const [otherworldEnabled, setOtherworldEnabled] = useState(true);
  const [worldSize, setWorldSize] = useState<64 | 128 | 256>(64);
  const [confirmLarge256, setConfirmLarge256] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (worldSize === 256 && !confirmLarge256) return;
    const cleanedName = name.trim() || "Aethelgard Prime";
    const effOtherworld = worldTheme === "high_fantasy_isekai" ? otherworldEnabled : false;
    await onCreateWorld(
      cleanedName,
      seed.trim(),
      worldTheme,
      effOtherworld,
      worldSize,
      worldSize === 256 ? confirmLarge256 : false
    );
    onClose();
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="World Genesis"
      >
        <div className="modal-header">
          <div className="modal-title-group">
            <PlusCircle size={16} className="text-cyan" />
            <h3>WORLD GENESIS — INITIALIZE PLANETARY SUBSTRATE</h3>
            <span className="badge badge-cyan mono-value">
              {worldSize}×{worldSize}
            </span>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close Genesis">
            <X size={16} />
          </button>
        </div>

        <form className="modal-body" onSubmit={handleSubmit}>
          <label className="field">
            <span className="micro-label">PLANET DESIGNATION</span>
            <input
              type="text"
              className="terminal-input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={64}
              placeholder="e.g. Aethelgard Prime"
              disabled={busy}
            />
          </label>

          <div className="obs-grid">
            <label className="field">
              <span className="micro-label">WORLD THEME</span>
              <select
                className="terminal-input"
                value={worldTheme}
                onChange={(e) => {
                  const next = e.target.value as WorldThemeType;
                  setWorldTheme(next);
                  setOtherworldEnabled(next === "high_fantasy_isekai");
                }}
                disabled={busy}
              >
                <option value="high_fantasy_isekai">High Fantasy–Isekai (Default)</option>
                <option value="natural_civilization">Natural Civilization</option>
              </select>
            </label>

            <label className="field">
              <span className="micro-label">WORLD SCALE</span>
              <select
                className="terminal-input mono-value"
                value={worldSize}
                onChange={(e) => {
                  const sz = Number(e.target.value) as 64 | 128 | 256;
                  setWorldSize(sz);
                  if (sz !== 256) setConfirmLarge256(false);
                }}
                disabled={busy}
              >
                <option value={64}>64×64 — Standard (4,096 tiles · Fast)</option>
                <option value={128}>128×128 — Regional (16,384 tiles · Medium)</option>
                <option value={256}>256×256 — Continental (65,536 tiles · Heavy)</option>
              </select>
            </label>
          </div>

          {worldSize === 128 && (
            <div className="scale-guidance-note">
              Regional 128×128: ~75 ms/tick · ~195–240 MB RAM · recommended max speed 10x–25x.
            </div>
          )}

          {worldSize === 256 && (
            <div className="scale-guidance-note scale-warn">
              <div>
                <strong>Continental 256×256 Hardware Notice:</strong> 65,536 tiles (~195 ms/tick,
                ~520–750 MB RAM, ~18 MB DB). Recommended speed 1x–10x.
              </div>
              <label className="checkbox-row" style={{ marginTop: 6 }}>
                <input
                  type="checkbox"
                  checked={confirmLarge256}
                  onChange={(e) => setConfirmLarge256(e.target.checked)}
                  disabled={busy}
                />
                <span>Confirm generating a 256×256 Continental world</span>
              </label>
            </div>
          )}

          {worldTheme === "high_fantasy_isekai" && (
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={otherworldEnabled}
                onChange={(e) => setOtherworldEnabled(e.target.checked)}
                disabled={busy}
              />
              <span>Enable Rare Otherworlders (Beyond the Veil)</span>
            </label>
          )}

          <label className="field">
            <span className="micro-label">DETERMINISTIC SEED</span>
            <div className="seed-row">
              <input
                type="text"
                className="terminal-input mono-value"
                value={seed}
                onChange={(e) => setSeed(e.target.value)}
                maxLength={128}
                placeholder="Any seed string or number"
                disabled={busy}
              />
              <button
                type="button"
                className="btn btn-subtle icon-only"
                onClick={() => setSeed(generateClientSeed())}
                title="Generate random seed"
                disabled={busy}
              >
                <Dices size={15} />
              </button>
            </div>
          </label>

          <div className="mgr-btn-row" style={{ justifyContent: "flex-end", marginTop: 4 }}>
            <button type="button" className="btn btn-ghost" onClick={onClose} disabled={busy}>
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={busy || (worldSize === 256 && !confirmLarge256)}
            >
              <PlusCircle size={14} /> Initialize New World
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
