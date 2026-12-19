import { useCallback, useEffect, useState } from "react";
import {
  Archive,
  CheckCircle2,
  Copy,
  Download,
  GitCompare,
  History,
  Pencil,
  RotateCcw,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import { api } from "../api/client";
import type {
  BackupInfoData,
  TimelineComparisonResponse,
  WorldCheckpointData,
  WorldFullState,
  WorldMetadata,
} from "../types/simulation";

interface WorldManagerModalProps {
  open: boolean;
  worlds: WorldMetadata[];
  activeWorld: WorldMetadata | null;
  onClose: () => void;
  onWorldsChanged: (newActiveState?: WorldFullState | null) => Promise<void> | void;
  onLoadWorld: (worldId: string) => Promise<void>;
}

type MgrTab = "worlds" | "checkpoints" | "compare" | "archives";

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

export function WorldManagerModal({
  open,
  worlds,
  activeWorld,
  onClose,
  onWorldsChanged,
  onLoadWorld,
}: WorldManagerModalProps) {
  const [tab, setTab] = useState<MgrTab>("worlds");
  const [selectedWorldId, setSelectedWorldId] = useState<string>(activeWorld?.id ?? "");
  const [checkpoints, setCheckpoints] = useState<WorldCheckpointData[]>([]);
  const [backups, setBackups] = useState<BackupInfoData[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Rename / Clone inputs
  const [renameTargetId, setRenameTargetId] = useState<string | null>(null);
  const [renameText, setRenameText] = useState("");
  const [cloneTargetId, setCloneTargetId] = useState<string | null>(null);
  const [cloneName, setCloneName] = useState("");

  // Checkpoint create & confirmed rollback
  const [cpLabel, setCpLabel] = useState("");
  const [cpNotes, setCpNotes] = useState("");
  const [rollbackCpId, setRollbackCpId] = useState<string | null>(null);
  const [rollbackConfirm, setRollbackConfirm] = useState(false);

  // Timeline Compare
  const [leftId, setLeftId] = useState<string>("");
  const [rightId, setRightId] = useState<string>("");
  const [comparison, setComparison] = useState<TimelineComparisonResponse | null>(null);

  // Archive Import
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importNewName, setImportNewName] = useState("");

  const effectiveWorldId = selectedWorldId || activeWorld?.id || worlds[0]?.id || "";

  const refreshData = useCallback(async () => {
    try {
      const [bks, cps] = await Promise.all([
        api.listBackups(false),
        effectiveWorldId ? api.listCheckpoints(effectiveWorldId) : Promise.resolve([]),
      ]);
      setBackups(bks);
      setCheckpoints(cps);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load world management data.");
    }
  }, [effectiveWorldId]);

  useEffect(() => {
    if (!open) return;
    setNotice(null);
    setError(null);
    if (activeWorld && !selectedWorldId) {
      setSelectedWorldId(activeWorld.id);
    }
    if (worlds.length >= 2 && !leftId && !rightId) {
      setLeftId(worlds[0].id);
      setRightId(worlds[1].id);
    }
    void refreshData();
  }, [open, activeWorld?.id, worlds, refreshData]);

  if (!open) return null;

  const handleRenameSubmit = async (worldId: string) => {
    if (!renameText.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.renameWorld(worldId, renameText.trim());
      setRenameTargetId(null);
      setRenameText("");
      setNotice(`World renamed to "${updated.name}".`);
      await onWorldsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rename failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCloneSubmit = async (worldId: string) => {
    if (!cloneName.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const cloned = await api.cloneWorld(worldId, cloneName.trim());
      setCloneTargetId(null);
      setCloneName("");
      setNotice(`Cloned world "${cloned.name}" with new unique ID ${cloned.id.slice(0, 8)}.`);
      await onWorldsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Clone failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateCheckpoint = async () => {
    if (!effectiveWorldId || !cpLabel.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const cp = await api.createCheckpoint(effectiveWorldId, cpLabel.trim(), cpNotes.trim());
      setCpLabel("");
      setCpNotes("");
      setNotice(`Checkpoint "${cp.label}" saved at Tick ${cp.tick} (${formatBytes(cp.size_bytes)}).`);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create checkpoint.");
    } finally {
      setBusy(false);
    }
  };

  const handleRollback = async (cpId: string) => {
    if (!effectiveWorldId || !rollbackConfirm) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.rollbackCheckpoint(effectiveWorldId, cpId, true);
      setRollbackCpId(null);
      setRollbackConfirm(false);
      setNotice(
        `World rolled back cleanly. Pre-rollback verified backup saved: ${res.pre_rollback_backup}.`
      );
      await onWorldsChanged(res.active_state);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rollback failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!leftId || !rightId) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.compareTimelines({
        left_kind: "world",
        left_id: leftId,
        right_kind: "world",
        right_id: rightId,
      });
      setComparison(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateBackup = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const b = await api.createBackup("manual");
      setNotice(`Verified SQLite backup created: ${b.filename} (${formatBytes(b.size_bytes)}).`);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backup failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyBackup = async (filename: string) => {
    setBusy(true);
    setError(null);
    try {
      const b = await api.verifyBackup(filename);
      setBackups((prev) => prev.map((item) => (item.filename === filename ? b : item)));
      setNotice(`Integrity check for ${filename}: ${b.integrity_ok ? "OK" : "FAILED"}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleImportArchive = async () => {
    if (!importFile) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.importArchive(importFile, {
        newName: importNewName.trim() || undefined,
      });
      setImportFile(null);
      setImportNewName("");
      setNotice(
        `Imported snapshot "${res.world.name}" as new unique world ID ${res.world.id.slice(0, 8)} (Tick ${res.world.current_tick}). Existing worlds untouched.`
      );
      await onWorldsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Archive import failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel modal-wide"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="World Manager and Archives"
      >
        <div className="modal-header">
          <div className="modal-title-group">
            <Archive size={16} className="text-cyan" />
            <h3>WORLD ARCHIVE, CHECKPOINTS &amp; TIMELINE MANAGER</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close World Manager">
            <X size={16} />
          </button>
        </div>

        <div className="modal-tabs">
          <button
            type="button"
            className={`modal-tab ${tab === "worlds" ? "active" : ""}`}
            onClick={() => setTab("worlds")}
          >
            Worlds ({worlds.length})
          </button>
          <button
            type="button"
            className={`modal-tab ${tab === "checkpoints" ? "active" : ""}`}
            onClick={() => setTab("checkpoints")}
          >
            <History size={12} /> Checkpoints ({checkpoints.length})
          </button>
          <button
            type="button"
            className={`modal-tab ${tab === "compare" ? "active" : ""}`}
            onClick={() => setTab("compare")}
          >
            <GitCompare size={12} /> Timeline Compare
          </button>
          <button
            type="button"
            className={`modal-tab ${tab === "archives" ? "active" : ""}`}
            onClick={() => setTab("archives")}
          >
            <ShieldCheck size={12} /> Backups &amp; .promworld.zip
          </button>
        </div>

        <div className="modal-body">
          {notice && <div className="alert-banner alert-ok">{notice}</div>}
          {error && <div className="alert-banner alert-error">{error}</div>}

          {tab === "worlds" && (
            <div className="mgr-list">
              {worlds.map((w) => {
                const isActive = activeWorld?.id === w.id;
                return (
                  <div key={w.id} className={`mgr-world-card ${isActive ? "is-active" : ""}`}>
                    <div className="mgr-world-head">
                      <div>
                        <strong>{w.name}</strong>{" "}
                        {isActive && <span className="mini-pill pill-cyan">ACTIVE</span>}
                        <div className="muted small mono-value">
                          ID {w.id.slice(0, 8)} · {w.width}×{w.height} · Tick {w.current_tick} · Seed{" "}
                          {w.seed} · {w.world_theme}
                        </div>
                      </div>
                      <div className="mgr-btn-row">
                        {!isActive && (
                          <button
                            type="button"
                            className="btn btn-primary btn-xs"
                            disabled={busy}
                            onClick={async () => {
                              await onLoadWorld(w.id);
                              onClose();
                            }}
                          >
                            Load
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-ghost btn-xs"
                          onClick={() => {
                            setRenameTargetId(w.id);
                            setRenameText(w.name);
                            setCloneTargetId(null);
                          }}
                        >
                          <Pencil size={12} /> Rename
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-xs"
                          onClick={() => {
                            setCloneTargetId(w.id);
                            setCloneName(`${w.name} (Clone)`);
                            setRenameTargetId(null);
                          }}
                        >
                          <Copy size={12} /> Clone
                        </button>
                        <a
                          className="btn btn-ghost btn-xs"
                          href={api.exportArchiveUrl(w.id)}
                          download
                        >
                          <Download size={12} /> .promworld.zip
                        </a>
                      </div>
                    </div>

                    {renameTargetId === w.id && (
                      <div className="mgr-inline-form">
                        <input
                          type="text"
                          className="text-input"
                          value={renameText}
                          onChange={(e) => setRenameText(e.target.value)}
                          maxLength={64}
                        />
                        <button
                          type="button"
                          className="btn btn-primary btn-xs"
                          disabled={busy}
                          onClick={() => void handleRenameSubmit(w.id)}
                        >
                          Save Name
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-xs"
                          onClick={() => setRenameTargetId(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    )}

                    {cloneTargetId === w.id && (
                      <div className="mgr-inline-form">
                        <input
                          type="text"
                          className="text-input"
                          value={cloneName}
                          onChange={(e) => setCloneName(e.target.value)}
                          placeholder="Name for cloned branch..."
                          maxLength={64}
                        />
                        <button
                          type="button"
                          className="btn btn-primary btn-xs"
                          disabled={busy}
                          onClick={() => void handleCloneSubmit(w.id)}
                        >
                          Create Clone (New ID)
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-xs"
                          onClick={() => setCloneTargetId(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {tab === "checkpoints" && (
            <div className="mgr-section">
              <div className="mgr-inline-form">
                <label className="small muted">World:</label>
                <select
                  className="select-input"
                  value={effectiveWorldId}
                  onChange={(e) => setSelectedWorldId(e.target.value)}
                >
                  {worlds.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} (Tick {w.current_tick})
                    </option>
                  ))}
                </select>
              </div>

              <div className="obs-card">
                <div className="obs-card-title">CREATE NAMED MANUAL CHECKPOINT</div>
                <div className="mgr-inline-form">
                  <input
                    type="text"
                    className="text-input"
                    placeholder="Checkpoint label (e.g. Before Dungeon Expedition)..."
                    value={cpLabel}
                    onChange={(e) => setCpLabel(e.target.value)}
                    maxLength={80}
                  />
                  <input
                    type="text"
                    className="text-input"
                    placeholder="Optional notes..."
                    value={cpNotes}
                    onChange={(e) => setCpNotes(e.target.value)}
                    maxLength={200}
                  />
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busy || !cpLabel.trim() || !effectiveWorldId}
                    onClick={() => void handleCreateCheckpoint()}
                  >
                    Record Checkpoint
                  </button>
                </div>
              </div>

              <div className="mgr-list">
                {checkpoints.map((cp) => (
                  <div key={cp.id} className="mgr-world-card">
                    <div className="mgr-world-head">
                      <div>
                        <strong>{cp.label}</strong>
                        <div className="muted small mono-value">
                          Year {cp.year} · Tick {cp.tick} · {formatBytes(cp.size_bytes)} · Hash{" "}
                          {cp.simulation_hash.slice(0, 12)}
                        </div>
                        {cp.notes && <div className="small">{cp.notes}</div>}
                      </div>
                      <button
                        type="button"
                        className="btn btn-amber btn-xs"
                        onClick={() => {
                          setRollbackCpId(cp.id);
                          setRollbackConfirm(false);
                        }}
                      >
                        <RotateCcw size={12} /> Rollback
                      </button>
                    </div>

                    {rollbackCpId === cp.id && (
                      <div className="confirm-box">
                        <p className="small">
                          Rolling back replaces this world&apos;s state with Tick {cp.tick}. An
                          integrity-verified <strong>pre-rollback backup</strong> is created
                          automatically first so recovery remains possible.
                        </p>
                        <label className="checkbox-row">
                          <input
                            type="checkbox"
                            checked={rollbackConfirm}
                            onChange={(e) => setRollbackConfirm(e.target.checked)}
                          />
                          <span>I confirm rolling back to &ldquo;{cp.label}&rdquo;</span>
                        </label>
                        <div className="mgr-btn-row">
                          <button
                            type="button"
                            className="btn btn-amber btn-xs"
                            disabled={!rollbackConfirm || busy}
                            onClick={() => void handleRollback(cp.id)}
                          >
                            Confirm Rollback
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-xs"
                            onClick={() => setRollbackCpId(null)}
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
                {checkpoints.length === 0 && (
                  <p className="muted small">No manual checkpoints recorded for this world yet.</p>
                )}
              </div>
            </div>
          )}

          {tab === "compare" && (
            <div className="mgr-section">
              <div className="mgr-inline-form">
                <select
                  className="select-input"
                  value={leftId}
                  onChange={(e) => setLeftId(e.target.value)}
                >
                  <option value="">Select Left World...</option>
                  {worlds.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} (T{w.current_tick})
                    </option>
                  ))}
                </select>
                <span className="muted">vs</span>
                <select
                  className="select-input"
                  value={rightId}
                  onChange={(e) => setRightId(e.target.value)}
                >
                  <option value="">Select Right World...</option>
                  {worlds.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} (T{w.current_tick})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busy || !leftId || !rightId}
                  onClick={() => void handleCompare()}
                >
                  Compare Timelines
                </button>
              </div>

              {comparison && (
                <table className="data-table mono-value">
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>{comparison.left.label}</th>
                      <th>{comparison.right.label}</th>
                      <th>Delta (R - L)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(
                      [
                        ["Tick", "tick"],
                        ["Year", "year"],
                        ["Living Souls", "living"],
                        ["Deceased Souls", "deceased"],
                        ["Families", "families"],
                        ["Max Generation", "max_generation"],
                        ["Active Settlements", "settlements_active"],
                        ["Completed Buildings", "buildings_complete"],
                        ["Polities", "polities"],
                        ["Guilds", "guilds"],
                        ["Awakened Mages", "awakened_mages"],
                        ["Otherworlders", "otherworlders_total"],
                        ["Completed Quests", "completed_quests"],
                        ["Total Copper", "total_currency_copper"],
                        ["Hall of Legends", "hall_entries"],
                        ["Observer Interventions", "interventions"],
                      ] as const
                    ).map(([label, key]) => {
                      const lv = comparison.left[key];
                      const rv = comparison.right[key];
                      const dv = comparison.deltas[key] ?? 0;
                      return (
                        <tr key={key}>
                          <td>{label}</td>
                          <td>{lv}</td>
                          <td>{rv}</td>
                          <td className={dv > 0 ? "text-cyan" : dv < 0 ? "text-amber" : "muted"}>
                            {dv > 0 ? `+${dv}` : dv}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "archives" && (
            <div className="mgr-section">
              <div className="obs-card">
                <div className="obs-card-title">IMPORT PORTABLE .PROMWORLD.ZIP SNAPSHOT</div>
                <p className="muted small">
                  A <strong>.promworld.zip World Snapshot Archive</strong> preserves complete world
                  state, citizens, bloodlines, artifacts, and history at export time (distinct from
                  a Tick-0 deterministic seed replay). Importing always validates SHA-256 checksums,
                  schema compatibility, and SQLite integrity, and assigns a brand-new unique World
                  ID without overwriting existing worlds.
                </p>
                <div className="mgr-inline-form">
                  <input
                    type="file"
                    accept=".zip,.promworld.zip"
                    onChange={(e) => setImportFile(e.target.files?.[0] ?? null)}
                  />
                  <input
                    type="text"
                    className="text-input"
                    placeholder="Optional name for imported world..."
                    value={importNewName}
                    onChange={(e) => setImportNewName(e.target.value)}
                    maxLength={64}
                  />
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busy || !importFile}
                    onClick={() => void handleImportArchive()}
                  >
                    <Upload size={13} /> Import Snapshot
                  </button>
                </div>
              </div>

              <div className="obs-card">
                <div className="obs-card-title-row">
                  <span className="obs-card-title">LOCAL SQLITE BACKUPS ({backups.length})</span>
                  <button
                    type="button"
                    className="btn btn-primary btn-xs"
                    disabled={busy}
                    onClick={() => void handleCreateBackup()}
                  >
                    Create Verified Backup Now
                  </button>
                </div>
                <div className="mgr-list">
                  {backups.slice(0, 14).map((b) => (
                    <div key={b.filename} className="obs-kv-row mono-value">
                      <span className="small">{b.filename}</span>
                      <span className="mgr-btn-row">
                        <span className="muted small">{formatBytes(b.size_bytes)}</span>
                        {b.integrity_ok === true && (
                          <span className="mini-pill pill-cyan">
                            <CheckCircle2 size={11} /> OK
                          </span>
                        )}
                        {b.integrity_ok === false && (
                          <span className="mini-pill pill-amber">FAILED</span>
                        )}
                        <button
                          type="button"
                          className="btn btn-ghost btn-xs"
                          disabled={busy}
                          onClick={() => void handleVerifyBackup(b.filename)}
                        >
                          Verify
                        </button>
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
