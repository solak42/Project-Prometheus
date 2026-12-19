import { useEffect, useState } from "react";
import { Activity, CheckCircle2, RefreshCw, ShieldAlert, X } from "lucide-react";
import { api } from "../api/client";
import type { SystemDiagnosticsResponse } from "../types/simulation";

interface DiagnosticsModalProps {
  open: boolean;
  onClose: () => void;
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

export function DiagnosticsModal({ open, onClose }: DiagnosticsModalProps) {
  const [diag, setDiag] = useState<SystemDiagnosticsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setDiag(await api.getSystemDiagnostics());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load diagnostics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) {
      void load();
    }
  }, [open]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="System Diagnostics"
      >
        <div className="modal-header">
          <div className="modal-title-group">
            <Activity size={16} className="text-cyan" />
            <h3>SYSTEM DIAGNOSTICS &amp; RUNTIME HEALTH</h3>
          </div>
          <div className="mgr-btn-row">
            <button
              type="button"
              className="icon-btn"
              onClick={() => void load()}
              title="Refresh Diagnostics"
            >
              <RefreshCw size={14} />
            </button>
            <button type="button" className="icon-btn" onClick={onClose} aria-label="Close Diagnostics">
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="modal-body">
          {error && <div className="alert-banner alert-error">{error}</div>}
          {loading && !diag && <p className="muted">Collecting local system telemetry...</p>}
          {diag && (
            <div className="obs-grid">
              <div className="obs-card">
                <div className="obs-card-title">APPLICATION &amp; RUNTIME</div>
                <div className="obs-kv-list mono-value">
                  <div className="obs-kv-row">
                    <span>Release</span>
                    <strong>
                      v{diag.version} — {diag.milestone}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Network Binding</span>
                    <strong className="text-cyan">{diag.host_binding} (Localhost Only)</strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Offline Operation</span>
                    <strong className="text-cyan">
                      {diag.offline_ready ? "100% Local & Offline" : "Degraded"}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Frontend Mode</span>
                    <strong>
                      {diag.static_frontend_served
                        ? "Standalone Offline Bundle (Zero Node.js)"
                        : "Vite Dev Server Proxy"}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Python / OS</span>
                    <span>
                      Python {diag.python_version} · {diag.platform_label}
                    </span>
                  </div>
                  <div className="obs-kv-row">
                    <span>Optional Local Ollama</span>
                    <span className="muted">{diag.ollama_enabled ? "Enabled (Read-Only)" : "Disabled (Default)"}</span>
                  </div>
                </div>
              </div>

              <div className="obs-card">
                <div className="obs-card-title">DATABASE &amp; PERFORMANCE</div>
                <div className="obs-kv-list mono-value">
                  <div className="obs-kv-row">
                    <span>SQLite Integrity</span>
                    <strong className={diag.db_integrity_ok ? "text-cyan" : "text-amber"}>
                      {diag.db_integrity_ok ? (
                        <>
                          <CheckCircle2 size={12} /> OK (Schema v{diag.schema_version})
                        </>
                      ) : (
                        <>
                          <ShieldAlert size={12} /> CHECK REQUIRED
                        </>
                      )}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Database Size</span>
                    <strong>{formatBytes(diag.db_size_bytes)}</strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Saved Worlds / Backups / Checkpoints</span>
                    <strong>
                      {diag.saved_worlds_count} / {diag.backups_count} / {diag.checkpoints_count}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Backend Process RAM</span>
                    <strong>{diag.process_memory_mb.toFixed(1)} MB</strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Active World Scale / Tick</span>
                    <strong>
                      {diag.active_world_size ?? "None"} · T{diag.active_tick}
                    </strong>
                  </div>
                  <div className="obs-kv-row">
                    <span>Avg Tick / Recommended Max Speed</span>
                    <strong>
                      {diag.avg_tick_ms.toFixed(1)} ms · {diag.recommended_max_speed}x
                    </strong>
                  </div>
                </div>
                <div className="muted small mono-value" style={{ marginTop: 8, wordBreak: "break-all" }}>
                  DB: {diag.db_path}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
