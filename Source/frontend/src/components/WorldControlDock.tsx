import { useState } from "react";
import { Archive, Database, Dices, FolderOpen, PlusCircle, Sparkles, Trash2, Users } from "lucide-react";
import type { PopulationSummary, WorldMetadata, WorldThemeType } from "../types/simulation";
import { generateClientSeed } from "../utils/mapColors";

interface WorldControlDockProps {
  worlds: WorldMetadata[];
  activeWorld: WorldMetadata | null;
  population: PopulationSummary;
  busy: boolean;
  onCreateWorld: (
    name: string,
    seed: string,
    worldTheme: WorldThemeType,
    otherworldEnabled?: boolean,
    worldSize?: number,
    confirmedLargeWorld?: boolean
  ) => Promise<void>;
  onLoadWorld: (worldId: string) => Promise<void>;
  onOpenAwakening: () => void;
  onOpenWorldManager?: () => void;
  onRequestDeleteWorld: (world: WorldMetadata) => void;
}

export function WorldControlDock({
  worlds,
  activeWorld,
  population,
  busy,
  onCreateWorld,
  onLoadWorld,
  onOpenAwakening,
  onOpenWorldManager,
  onRequestDeleteWorld,
}: WorldControlDockProps) {
  const [name, setName] = useState("Aethelgard Prime");
  const [seed, setSeed] = useState("AWAKENING-001");
  const [worldTheme, setWorldTheme] = useState<WorldThemeType>("high_fantasy_isekai");
  const [otherworldEnabled, setOtherworldEnabled] = useState(true);
  const [worldSize, setWorldSize] = useState<64 | 128 | 256>(64);
  const [confirmLarge256, setConfirmLarge256] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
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
  };

  return (
    <aside className="side-dock left-dock">
      {activeWorld && (
        <section className="panel awakening-panel">
          <div className="panel-header">
            <Sparkles size={14} className="text-violet" />
            <h2>AWAKENING CORE</h2>
            <span className="panel-tag mono-value">
              {activeWorld.awakened ? "ACTIVE" : "DORMANT"}
            </span>
          </div>

          <div className="awakening-body">
            {activeWorld.awakened ? (
              <div className="awakened-summary">
                <div className="awakened-counts mono-value">
                  <span className="text-emerald">ALIVE: {population.living}</span>
                  <span className="text-amber">DECEASED: {population.deceased}</span>
                </div>
                <p className="field-hint">
                  First Generation awakened at tick {activeWorld.awakening_tick ?? 0}. Souls act
                  autonomously—select any soul on the map or in the right directory to observe.
                </p>
              </div>
            ) : (
              <>
                <p className="field-hint">
                  <strong>{activeWorld.name}</strong> is uninhabited. Introduce the First Generation
                  of autonomous souls when you are ready (requires confirmation).
                </p>
                <button
                  type="button"
                  className="btn btn-violet full-width"
                  onClick={onOpenAwakening}
                  disabled={busy}
                >
                  <Users size={14} />
                  <span>Awaken First Generation</span>
                </button>
              </>
            )}
          </div>
        </section>
      )}

      <section className="panel">
        <div className="panel-header">
          <PlusCircle size={14} className="text-cyan" />
          <h2>WORLD GENESIS</h2>
          <span className="panel-tag mono-value">{worldSize}×{worldSize}</span>
        </div>

        <form className="genesis-form" onSubmit={handleSubmit}>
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

          {worldTheme === "high_fantasy_isekai" && (
            <label className="v09-dock-checkbox">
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

          {worldSize === 128 && (
            <div className="scale-guidance-note">
              Regional 128×128: ~80 ms/tick · ~240 MB RAM · recommended max speed 10x–25x.
            </div>
          )}

          {worldSize === 256 && (
            <div className="scale-guidance-note scale-warn">
              <div>
                <strong>Continental 256×256 Hardware Notice:</strong> 65,536 tiles (~210 ms/tick,
                ~400–750 MB RAM, ~18 MB DB). Recommended speed 2x–10x.
              </div>
              <label className="v09-dock-checkbox" style={{ marginTop: 6 }}>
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

          <button
            type="submit"
            className="btn btn-cyan full-width"
            disabled={busy || (worldSize === 256 && !confirmLarge256)}
          >
            <PlusCircle size={14} />
            <span>Initialize New World</span>
          </button>
        </form>
      </section>

      <section className="panel archive-panel">
        <div className="panel-header">
          <Database size={14} className="text-cyan" />
          <h2>SQLITE ARCHIVE</h2>
          <div className="mgr-btn-row">
            {onOpenWorldManager && (
              <button
                type="button"
                className="btn btn-ghost btn-xs"
                onClick={onOpenWorldManager}
                title="Manage worlds, checkpoints, backups & .promworld.zip archives"
              >
                <Archive size={11} /> Manage
              </button>
            )}
            <span className="panel-tag mono-value">{worlds.length}</span>
          </div>
        </div>

        <div className="archive-list">
          {worlds.length === 0 ? (
            <div className="empty-box">
              No archived worlds in local SQLite database yet. Initialize a world above to begin observation.
            </div>
          ) : (
            worlds.map((item) => {
              const isActive = item.id === activeWorld?.id;
              return (
                <div
                  key={item.id}
                  className={`archive-card ${isActive ? "active" : ""}`}
                >
                  <div className="archive-top">
                    <span className="archive-name" title={item.name}>
                      {item.name}
                    </span>
                    <div className="archive-badges">
                      {item.awakened && <span className="soul-chip">SOULS</span>}
                      {isActive && <span className="active-chip">ACTIVE</span>}
                    </div>
                  </div>

                  <div className="archive-meta mono-value">
                    <span>SEED: {item.seed}</span>
                    <span>TICK: {item.current_tick}</span>
                  </div>

                  <div className="archive-hash mono-value" title={item.world_hash}>
                    {item.width}×{item.height} ·{" "}
                    {item.world_theme === "high_fantasy_isekai" ? "FANTASY" : "NATURAL"} ·{" "}
                    {item.world_hash.slice(0, 10)}
                  </div>

                  <div className="archive-actions">
                    <button
                      type="button"
                      className={`btn btn-xs ${isActive ? "btn-subtle" : "btn-cyan-outline"}`}
                      onClick={() => onLoadWorld(item.id)}
                      disabled={busy || isActive}
                    >
                      <FolderOpen size={12} />
                      <span>{isActive ? "Loaded" : "Load"}</span>
                    </button>

                    <button
                      type="button"
                      className="btn btn-xs btn-ghost-danger"
                      onClick={() => onRequestDeleteWorld(item)}
                      disabled={busy}
                      title={`Delete ${item.name}`}
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </section>
    </aside>
  );
}
