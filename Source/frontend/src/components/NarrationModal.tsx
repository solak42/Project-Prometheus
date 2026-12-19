import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  ChronicleEntryData,
  ChronicleScopeType,
  ChronicleStyleType,
  CitizenData,
  OllamaStatusResponse,
  SettlementData,
} from "../types/simulation";

interface NarrationModalProps {
  open: boolean;
  worldId: string;
  worldName: string;
  selectedCitizen: CitizenData | null;
  settlements: SettlementData[];
  onClose: () => void;
}

export const NarrationModal: React.FC<NarrationModalProps> = ({
  open,
  worldId,
  worldName,
  selectedCitizen,
  settlements,
  onClose,
}) => {
  const [scope, setScope] = useState<ChronicleScopeType>("era");
  const [style, setStyle] = useState<ChronicleStyleType>("chronicler_annals");
  const [subjectId, setSubjectId] = useState<string>("");
  const [useOllama, setUseOllama] = useState(false);
  const [chronicles, setChronicles] = useState<ChronicleEntryData[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [ollamaStatus, setOllamaStatus] = useState<OllamaStatusResponse | null>(null);
  const [showOllamaDrawer, setShowOllamaDrawer] = useState(false);
  const [ollEnabled, setOllEnabled] = useState(false);
  const [ollUrl, setOllUrl] = useState("http://127.0.0.1:11434");
  const [ollModel, setOllModel] = useState("llama3.2");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setError(null);
    Promise.all([api.listChronicles(50), api.getOllamaStatus()])
      .then(([list, st]) => {
        if (cancelled) return;
        setChronicles(list);
        if (list.length > 0) setSelectedId(list[0].id);
        setOllamaStatus(st);
        setOllEnabled(st.enabled);
        setOllUrl(st.base_url);
        setOllModel(st.model);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load chronicle archives.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, worldId]);

  useEffect(() => {
    if (scope === "citizen" && selectedCitizen) {
      setSubjectId(selectedCitizen.id);
    } else if (scope === "bloodline" && selectedCitizen?.family_id) {
      setSubjectId(selectedCitizen.family_id);
    } else if (scope === "settlement" && settlements.length > 0) {
      setSubjectId(settlements[0].id);
    } else if (scope === "era" || scope === "recent_decade") {
      setSubjectId("");
    }
  }, [scope, selectedCitizen, settlements]);

  if (!open) return null;

  const activeEntry = chronicles.find((c) => c.id === selectedId) ?? chronicles[0] ?? null;

  const handleGenerate = async () => {
    setBusy(true);
    setError(null);
    try {
      const entry = await api.generateChronicle(worldId, {
        scope,
        style,
        subject_id: subjectId.trim() || null,
        use_ollama: useOllama && Boolean(ollamaStatus?.enabled),
      });
      setChronicles((prev) => [entry, ...prev]);
      setSelectedId(entry.id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to generate chronicle.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveOllama = async () => {
    setBusy(true);
    setError(null);
    try {
      const st = await api.configureOllama({
        enabled: ollEnabled,
        base_url: ollUrl,
        model: ollModel,
      });
      setOllamaStatus(st);
      if (!st.enabled) setUseOllama(false);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Invalid Ollama configuration.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Historical Chronicle Narrator">
      <div className="modal-card modal-card-wide v09-archive-modal">
        <div className="modal-header">
          <div>
            <div className="modal-kicker">100% OFFLINE DETERMINISTIC CHRONICLER • {worldName}</div>
            <h2 className="modal-title">CHRONICLE NARRATOR</h2>
          </div>
          <div className="modal-header-actions">
            <button
              type="button"
              className={`btn-chip ${showOllamaDrawer ? "btn-chip-active" : ""}`}
              onClick={() => setShowOllamaDrawer((v) => !v)}
            >
              Local Ollama (Optional • {ollamaStatus?.enabled ? "ON" : "OFF"})
            </button>
            <button type="button" className="btn-ghost" onClick={onClose}>
              Close
            </button>
          </div>
        </div>

        {error && <div className="error-banner">{error}</div>}

        {showOllamaDrawer && (
          <div className="v09-ollama-drawer">
            <div className="v09-mini-label">
              OPTIONAL READ-ONLY LOCAL OLLAMA ADAPTER (LOOPBACK 127.0.0.1 ONLY — ZERO EXTERNAL APIS)
            </div>
            <p className="v09-muted-note">
              Disabled by default. When enabled, Ollama receives ONLY an immutable fact sheet to polish narrative prose. It cannot alter simulation state, invent facts, or connect outside localhost. If unavailable, Prometheus falls back seamlessly to its built-in deterministic offline narrator.
            </p>
            <div className="v09-ollama-grid">
              <label className="v09-toggle-label">
                <input
                  type="checkbox"
                  checked={ollEnabled}
                  onChange={(e) => setOllEnabled(e.target.checked)}
                />
                <span>Enable Local Read-Only Ollama</span>
              </label>
              <input
                type="text"
                className="text-input"
                value={ollUrl}
                onChange={(e) => setOllUrl(e.target.value)}
                placeholder="http://127.0.0.1:11434"
              />
              <input
                type="text"
                className="text-input"
                value={ollModel}
                onChange={(e) => setOllModel(e.target.value)}
                placeholder="llama3.2"
              />
              <button type="button" className="btn-primary" disabled={busy} onClick={handleSaveOllama}>
                Save &amp; Test Local Connection
              </button>
            </div>
            {ollamaStatus && (
              <div className="v09-status-line">
                Status: <strong>{ollamaStatus.status_message}</strong>
              </div>
            )}
          </div>
        )}

        <div className="v09-narr-controls">
          <select
            className="select-input"
            value={scope}
            onChange={(e) => setScope(e.target.value as ChronicleScopeType)}
          >
            <option value="era">Era Chronicle (Full History)</option>
            <option value="recent_decade">Recent Decade Survey</option>
            <option value="citizen">Citizen Biography</option>
            <option value="bloodline">Bloodline Annals</option>
            <option value="settlement">Settlement Civic Record</option>
          </select>

          <select
            className="select-input"
            value={style}
            onChange={(e) => setStyle(e.target.value as ChronicleStyleType)}
          >
            <option value="chronicler_annals">Chronicler Annals</option>
            <option value="archival_telemetry">Archival Telemetry Briefing</option>
            <option value="biographical_dossier">Biographical Dossier</option>
          </select>

          {scope === "settlement" && (
            <select
              className="select-input"
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
            >
              {settlements.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.tier})
                </option>
              ))}
            </select>
          )}

          {(scope === "citizen" || scope === "bloodline") && (
            <input
              type="text"
              className="text-input"
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              placeholder={scope === "citizen" ? "Citizen ID (select a soul first)" : "Family ID"}
            />
          )}

          {ollamaStatus?.enabled && (
            <label className="v09-toggle-label">
              <input
                type="checkbox"
                checked={useOllama}
                onChange={(e) => setUseOllama(e.target.checked)}
              />
              <span>Polish via Local Ollama</span>
            </label>
          )}

          <button type="button" className="btn-primary" disabled={busy} onClick={handleGenerate}>
            {busy ? "Compiling..." : "Compile Chronicle"}
          </button>
        </div>

        <div className="v09-ow-layout">
          <div className="v09-ow-list">
            {chronicles.length === 0 ? (
              <div className="empty-state">
                No chronicles compiled yet. Click &ldquo;Compile Chronicle&rdquo; to generate a grounded offline historical narrative.
              </div>
            ) : (
              chronicles.map((ch) => (
                <button
                  key={ch.id}
                  type="button"
                  className={`v09-ow-row ${activeEntry?.id === ch.id ? "v09-ow-row-active" : ""}`}
                  onClick={() => setSelectedId(ch.id)}
                >
                  <div className="v09-ow-row-top">
                    <span className="v09-ow-name">{ch.title}</span>
                  </div>
                  <div className="v09-ow-row-meta">
                    {ch.narrator_mode === "ollama_readonly"
                      ? `LOCAL OLLAMA (${ch.model_name})`
                      : "OFFLINE DETERMINISTIC"}{" "}
                    • Hash {ch.source_fact_hash}
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="v09-ow-detail">
            {activeEntry ? (
              <>
                <div className="v09-hall-card-head">
                  <div>
                    <div className="v09-ow-detail-title">{activeEntry.title}</div>
                    <div className="v09-hall-sub">
                      Ticks {activeEntry.start_tick}–{activeEntry.end_tick} • Style: {activeEntry.style.replace("_", " ")} • Digest: {activeEntry.source_fact_hash}
                    </div>
                  </div>
                  <span
                    className={`v09-purity-pill ${
                      activeEntry.contains_interventions ? "purity-intv" : "purity-organic"
                    }`}
                  >
                    {activeEntry.contains_interventions ? "INCLUDES INTERVENTIONS" : "PURE ORGANIC"}
                  </span>
                </div>
                <div className="v09-chronicle-prose">
                  {activeEntry.narrative_text.split("\n\n").map((para, i) => (
                    <p key={i}>{para}</p>
                  ))}
                </div>
              </>
            ) : (
              <div className="empty-state">Compile or select a chronicle to inspect the full grounded record.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
