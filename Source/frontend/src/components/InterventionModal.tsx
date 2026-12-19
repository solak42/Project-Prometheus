import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  CitizenData,
  InterventionType,
  ObserverInterventionData,
  OtherworldBackgroundDef,
  OtherworldSummary,
  SettlementData,
  SettlementTierType,
  SpeciesConfig,
  WorldMetadata,
} from "../types/simulation";

interface InterventionModalProps {
  open: boolean;
  world: WorldMetadata;
  otherworldSummary?: OtherworldSummary;
  selectedCitizen: CitizenData | null;
  settlements: SettlementData[];
  selectedCoords: { x: number; y: number } | null;
  onClose: () => void;
  onStateMutated: () => Promise<void>;
}

export const InterventionModal: React.FC<InterventionModalProps> = ({
  open,
  world,
  otherworldSummary,
  selectedCitizen,
  settlements,
  selectedCoords,
  onClose,
  onStateMutated,
}) => {
  const [interventions, setInterventions] = useState<ObserverInterventionData[]>([]);
  const [backgrounds, setBackgrounds] = useState<OtherworldBackgroundDef[]>([]);
  const [speciesList, setSpeciesList] = useState<SpeciesConfig[]>([]);
  const [modeConfirmed, setModeConfirmed] = useState(false);
  const [owConfirmed, setOwConfirmed] = useState(false);
  const [actionType, setActionType] = useState<InterventionType>("found_settlement");
  const [actionConfirmed, setActionConfirmed] = useState(false);
  const [targetSettlementId, setTargetSettlementId] = useState("");
  const [backgroundId, setBackgroundId] = useState("");
  const [resourceType, setResourceType] = useState("food");
  const [amount, setAmount] = useState(40);
  const [manaDelta, setManaDelta] = useState(12);
  const [durationTicks, setDurationTicks] = useState(45);
  // Phase B (v1.1) — Sovereign World interventions
  const [populationCount, setPopulationCount] = useState(6);
  const [selectedSpecies, setSelectedSpecies] = useState("balanced");
  const [coordX, setCoordX] = useState<string>("");
  const [coordY, setCoordY] = useState<string>("");
  const [settlementName, setSettlementName] = useState("");
  const [settlementTier, setSettlementTier] = useState<SettlementTierType>("village");
  const [isCapital, setIsCapital] = useState(false);
  const [polityName, setPolityName] = useState("");
  const [initFounders, setInitFounders] = useState(0);
  const [targetSettlementBId, setTargetSettlementBId] = useState("");
  const [roadType, setRoadType] = useState<"dirt_road" | "stone_road">("stone_road");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const isFantasy = world.world_theme === "high_fantasy_isekai";
  const isUnlocked = world.observer_mode === "intervention_enabled";

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setError(null);
    setNotice(null);
    setModeConfirmed(false);
    setOwConfirmed(false);
    setActionConfirmed(false);
    if (settlements.length > 0 && !targetSettlementId) {
      setTargetSettlementId(settlements[0].id);
    }
    if (settlements.length > 1 && !targetSettlementBId) {
      setTargetSettlementBId(settlements[1].id);
    }
    if (selectedCoords) {
      setCoordX(String(selectedCoords.x));
      setCoordY(String(selectedCoords.y));
    }
    Promise.all([api.listInterventions(100), api.getRegistries()])
      .then(([log, regs]) => {
        if (cancelled) return;
        setInterventions(log);
        setBackgrounds(regs.otherworld_backgrounds ?? []);
        const rawSpecies: SpeciesConfig[] = Array.isArray(regs.species)
          ? regs.species
          : Object.values((regs.species ?? {}) as Record<string, SpeciesConfig>);
        const filteredSp =
          world.world_theme === "high_fantasy_isekai"
            ? rawSpecies
            : rawSpecies.filter((sp) => sp.id === "human");
        setSpeciesList(filteredSp);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load observer console.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, world.id]);

  if (!open) return null;

  const handleToggleObserverMode = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const nextMode = isUnlocked ? "observe_only" : "intervention_enabled";
      await api.setObserverMode(world.id, nextMode, modeConfirmed);
      setModeConfirmed(false);
      await onStateMutated();
      setNotice(
        nextMode === "intervention_enabled"
          ? "Intervention Mode unlocked. All actions will be permanently stamped and audited."
          : "Returned to Observe Only mode."
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update Observer Mode.");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleOtherworld = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const nextVal = !world.otherworld_enabled;
      await api.setOtherworldEnabled(world.id, nextVal, owConfirmed);
      setOwConfirmed(false);
      await onStateMutated();
      setNotice(
        nextVal
          ? "Otherworld arrivals enabled for this High Fantasy realm."
          : "New organic Otherworld arrivals disabled."
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update Otherworld setting.");
    } finally {
      setBusy(false);
    }
  };

  const handleExecute = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const parsedX = coordX.trim() !== "" ? Number(coordX) : selectedCoords?.x ?? null;
      const parsedY = coordY.trim() !== "" ? Number(coordY) : selectedCoords?.y ?? null;
      const rec = await api.executeIntervention(world.id, {
        intervention_type: actionType,
        target_citizen_id: actionType === "grant_blessing" ? selectedCitizen?.id ?? null : null,
        target_settlement_id:
          actionType === "resource_grant" ||
          actionType === "sanctuary_ward" ||
          actionType === "build_road" ||
          (actionType === "add_citizens" && targetSettlementId) ||
          (actionType === "grant_blessing" && !selectedCitizen)
            ? targetSettlementId || null
            : null,
        target_settlement_b_id: actionType === "build_road" ? targetSettlementBId || null : null,
        road_type: actionType === "build_road" ? roadType : null,
        x: Number.isFinite(parsedX as number) ? (parsedX as number) : null,
        y: Number.isFinite(parsedY as number) ? (parsedY as number) : null,
        species_id:
          actionType === "add_citizens" || (actionType === "found_settlement" && initFounders > 0)
            ? selectedSpecies
            : null,
        population_count:
          actionType === "add_citizens"
            ? populationCount
            : actionType === "found_settlement"
            ? initFounders
            : null,
        settlement_name:
          actionType === "found_settlement" && settlementName.trim()
            ? settlementName.trim()
            : null,
        settlement_tier: actionType === "found_settlement" ? settlementTier : null,
        is_capital: actionType === "found_settlement" ? isCapital : undefined,
        polity_name:
          actionType === "found_settlement" && isCapital && polityName.trim()
            ? polityName.trim()
            : null,
        background_id: actionType === "summon_otherworlder" && backgroundId ? backgroundId : null,
        resource_type: actionType === "resource_grant" ? resourceType : null,
        amount: actionType === "resource_grant" ? amount : null,
        mana_delta: actionType === "mana_disturbance" ? manaDelta : null,
        duration_ticks:
          actionType === "grant_blessing" || actionType === "sanctuary_ward"
            ? durationTicks
            : null,
        confirmed: actionConfirmed,
      });
      setInterventions((prev) => [rec, ...prev]);
      setActionConfirmed(false);
      await onStateMutated();
      setNotice(`Executed & audited: ${rec.effect_summary}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Intervention rejected.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Observer Intervention Console">
      <div className="modal-card modal-card-wide v09-archive-modal">
        <div className="modal-header">
          <div>
            <div className="modal-kicker">
              OBSERVER CONSOLE • {world.name} ({world.world_theme})
            </div>
            <h2 className="modal-title">
              MODE: {isUnlocked ? "INTERVENTION ENABLED" : "OBSERVE ONLY (DEFAULT)"}
            </h2>
          </div>
          <button type="button" className="btn-ghost" onClick={onClose}>
            Close
          </button>
        </div>

        {error && <div className="error-banner">{error}</div>}
        {notice && <div className="v09-notice-banner">{notice}</div>}

        <div className="v09-console-top">
          <div className="v09-detail-box">
            <div className="v09-mini-label">OBSERVER MODE LOCK</div>
            <p className="v09-muted-note">
              Observe Only is strictly enforced by default. Unlocking Intervention Mode enables bounded, audited interventions and permanently separates observer-influenced history from pure organic records.
            </p>
            <label className="v09-toggle-label">
              <input
                type="checkbox"
                checked={modeConfirmed}
                onChange={(e) => setModeConfirmed(e.target.checked)}
              />
              <span>
                I confirm switching to {isUnlocked ? "Observe Only" : "Intervention Enabled"} mode
              </span>
            </label>
            <button
              type="button"
              className={isUnlocked ? "btn-chip" : "btn-amber"}
              disabled={busy || !modeConfirmed}
              onClick={handleToggleObserverMode}
            >
              {isUnlocked ? "Lock Back to Observe Only" : "Unlock Intervention Mode"}
            </button>
          </div>

          <div className="v09-detail-box">
            <div className="v09-mini-label">OTHERWORLD VEIL ARRIVALS (OPT-IN)</div>
            <p className="v09-muted-note">
              {isFantasy
                ? `Current status: ${world.otherworld_enabled ? "ENABLED" : "DISABLED"}. Migrated worlds keep Otherworld arrivals disabled until explicitly opted in.`
                : "Unavailable: Natural Civilization worlds remain strictly non-magical with zero Otherworlders."}
            </p>
            {isFantasy && (
              <>
                <label className="v09-toggle-label">
                  <input
                    type="checkbox"
                    checked={owConfirmed}
                    onChange={(e) => setOwConfirmed(e.target.checked)}
                  />
                  <span>
                    I confirm {world.otherworld_enabled ? "disabling" : "enabling"} organic Otherworld arrivals
                  </span>
                </label>
                <button
                  type="button"
                  className="btn-chip"
                  disabled={busy || !owConfirmed}
                  onClick={handleToggleOtherworld}
                >
                  {world.otherworld_enabled ? "Disable Veil Arrivals" : "Enable Veil Arrivals"}
                </button>
              </>
            )}
          </div>
        </div>

        <div className="v09-ow-layout">
          <div className="v09-detail-box">
            <div className="v09-mini-label">BOUNDED INTERVENTIONS (AUDITED IN RESOURCE LEDGER)</div>
            {!isUnlocked ? (
              <div className="empty-state">
                World is currently in Observe Only mode. Unlock Intervention Mode above to authorize bounded actions.
              </div>
            ) : (
              <div className="v09-intv-form">
                <label className="field-label">Intervention Type</label>
                <select
                  className="select-input"
                  value={actionType}
                  onChange={(e) => setActionType(e.target.value as InterventionType)}
                >
                  <option value="found_settlement">Found Settlement / City / Capital (Pre-Awakening OK)</option>
                  <option value="add_citizens">Introduce Citizens to World (1–50 Souls)</option>
                  <option value="build_road">Construct Audited Road (Connect Two Settlements)</option>
                  <option value="resource_grant">Audited Resource Grant (Settlement Reserve)</option>
                  <option value="grant_blessing">Temporary Blessing / Morale Rally (15–60 ticks)</option>
                  {isFantasy && (
                    <>
                      <option value="summon_otherworlder">Authorized Summoning (Lv.1 Otherworlder)</option>
                      <option value="sanctuary_ward">Sanctuary Ward (Repels Wild Monsters, 30–120t)</option>
                      <option value="mana_disturbance">Mana Disturbance (±20 Tile Mana, Clamped)</option>
                    </>
                  )}
                </select>

                {actionType === "found_settlement" && (
                  <>
                    <label className="field-label">Settlement Name (Optional — Blank Auto-Generates)</label>
                    <input
                      type="text"
                      className="text-input"
                      placeholder="e.g., Aurelia Spire"
                      value={settlementName}
                      onChange={(e) => setSettlementName(e.target.value)}
                    />
                    <div className="v09-inline-pair">
                      <div>
                        <label className="field-label">Settlement Tier</label>
                        <select
                          className="select-input"
                          value={settlementTier}
                          onChange={(e) => setSettlementTier(e.target.value as SettlementTierType)}
                        >
                          <option value="encampment">Encampment (1 bld)</option>
                          <option value="hamlet">Hamlet (3 blds)</option>
                          <option value="village">Village (5 blds)</option>
                          <option value="town">Town (9 blds)</option>
                          <option value="city">City (13 blds)</option>
                        </select>
                      </div>
                      <div>
                        <label className="field-label">Initial Founders (0–40)</label>
                        <input
                          type="number"
                          className="text-input"
                          min={0}
                          max={40}
                          value={initFounders}
                          onChange={(e) => setInitFounders(Math.max(0, Math.min(40, Number(e.target.value))))}
                        />
                      </div>
                    </div>
                    <div className="v09-inline-pair">
                      <div>
                        <label className="field-label">Map X (0–{world.width - 1})</label>
                        <input
                          type="number"
                          className="text-input"
                          placeholder="Auto"
                          min={0}
                          max={world.width - 1}
                          value={coordX}
                          onChange={(e) => setCoordX(e.target.value)}
                        />
                      </div>
                      <div>
                        <label className="field-label">Map Y (0–{world.height - 1})</label>
                        <input
                          type="number"
                          className="text-input"
                          placeholder="Auto"
                          min={0}
                          max={world.height - 1}
                          value={coordY}
                          onChange={(e) => setCoordY(e.target.value)}
                        />
                      </div>
                    </div>
                    {initFounders > 0 && (
                      <>
                        <label className="field-label">Founder Species</label>
                        <select
                          className="select-input"
                          value={selectedSpecies}
                          onChange={(e) => setSelectedSpecies(e.target.value)}
                        >
                          <option value="balanced">Balanced Mix</option>
                          {speciesList.map((sp) => (
                            <option key={sp.id} value={sp.id}>
                              {sp.name}
                            </option>
                          ))}
                        </select>
                      </>
                    )}
                    <label className="v09-toggle-label">
                      <input
                        type="checkbox"
                        checked={isCapital}
                        onChange={(e) => setIsCapital(e.target.checked)}
                      />
                      <span>Designate as Polity Capital (creates sovereign realm &amp; territory)</span>
                    </label>
                    {isCapital && (
                      <>
                        <label className="field-label">Polity Name (Optional)</label>
                        <input
                          type="text"
                          className="text-input"
                          placeholder="e.g., Kingdom of Aurelia"
                          value={polityName}
                          onChange={(e) => setPolityName(e.target.value)}
                        />
                      </>
                    )}
                    <div className="v09-muted-note">
                      Can be placed on uninhabited worlds before awakening. Leave Initial Founders at 0 to prepare ruins-free cities for future souls.
                    </div>
                  </>
                )}

                {actionType === "build_road" && (
                  <>
                    <label className="field-label">Origin Settlement</label>
                    <select
                      className="select-input"
                      value={targetSettlementId}
                      onChange={(e) => setTargetSettlementId(e.target.value)}
                    >
                      {settlements.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({s.x}, {s.y})
                        </option>
                      ))}
                    </select>
                    <label className="field-label">Destination Settlement</label>
                    <select
                      className="select-input"
                      value={targetSettlementBId}
                      onChange={(e) => setTargetSettlementBId(e.target.value)}
                    >
                      {settlements.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({s.x}, {s.y})
                        </option>
                      ))}
                    </select>
                    <label className="field-label">Road Surface</label>
                    <select
                      className="select-input"
                      value={roadType}
                      onChange={(e) => setRoadType(e.target.value as "dirt_road" | "stone_road")}
                    >
                      <option value="stone_road">Stone Road (Fastest Caravan Efficiency)</option>
                      <option value="dirt_road">Dirt Road (Standard Packed-Earth Highway)</option>
                    </select>
                    <div className="v09-muted-note">
                      Computes a physical land route avoiding water and improves caravan travel efficiency along the corridor.
                    </div>
                  </>
                )}

                {actionType === "add_citizens" && (
                  <>
                    <div className="v09-inline-pair">
                      <div>
                        <label className="field-label">Citizens to Introduce (1–50)</label>
                        <input
                          type="number"
                          className="text-input"
                          min={1}
                          max={50}
                          value={populationCount}
                          onChange={(e) => setPopulationCount(Math.max(1, Math.min(50, Number(e.target.value))))}
                        />
                      </div>
                      <div>
                        <label className="field-label">Species</label>
                        <select
                          className="select-input"
                          value={selectedSpecies}
                          onChange={(e) => setSelectedSpecies(e.target.value)}
                        >
                          <option value="balanced">Balanced Mix</option>
                          {speciesList.map((sp) => (
                            <option key={sp.id} value={sp.id}>
                              {sp.name}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <label className="field-label">Target Settlement (Optional — Leave Blank for Map Coords)</label>
                    <select
                      className="select-input"
                      value={targetSettlementId}
                      onChange={(e) => setTargetSettlementId(e.target.value)}
                    >
                      <option value="">Use Map Coordinates Below</option>
                      {settlements.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({s.x}, {s.y}) — Pop {s.resident_count}
                        </option>
                      ))}
                    </select>
                    {!targetSettlementId && (
                      <div className="v09-inline-pair">
                        <div>
                          <label className="field-label">Map X (0–{world.width - 1})</label>
                          <input
                            type="number"
                            className="text-input"
                            placeholder="Auto"
                            min={0}
                            max={world.width - 1}
                            value={coordX}
                            onChange={(e) => setCoordX(e.target.value)}
                          />
                        </div>
                        <div>
                          <label className="field-label">Map Y (0–{world.height - 1})</label>
                          <input
                            type="number"
                            className="text-input"
                            placeholder="Auto"
                            min={0}
                            max={world.height - 1}
                            value={coordY}
                            onChange={(e) => setCoordY(e.target.value)}
                          />
                        </div>
                      </div>
                    )}
                    <div className="v09-muted-note">
                      All introduced citizens are permanently stamped as Observer-Introduced and enter the simulation with normal mortal survival needs.
                    </div>
                  </>
                )}

                {actionType === "summon_otherworlder" && (
                  <>
                    <label className="field-label">Former-World Background (Optional)</label>
                    <select
                      className="select-input"
                      value={backgroundId}
                      onChange={(e) => setBackgroundId(e.target.value)}
                    >
                      <option value="">Deterministic Random Background</option>
                      {backgrounds.map((bg) => (
                        <option key={bg.id} value={bg.id}>
                          {bg.name} ({bg.former_realm_label})
                        </option>
                      ))}
                    </select>
                    <div className="v09-muted-note">
                      Target tile: {selectedCoords ? `(${selectedCoords.x}, ${selectedCoords.y})` : "Auto-selected passable land"}. Summoned souls arrive at Level 1 with zero plot armor or immortality.
                    </div>
                  </>
                )}

                {actionType === "grant_blessing" && (
                  <>
                    <div className="v09-muted-note">
                      Target:{" "}
                      <strong>
                        {selectedCitizen
                          ? `Citizen ${selectedCitizen.name} (${selectedCitizen.id})`
                          : "Selected Settlement residents"}
                      </strong>
                    </div>
                    {!selectedCitizen && settlements.length > 0 && (
                      <select
                        className="select-input"
                        value={targetSettlementId}
                        onChange={(e) => setTargetSettlementId(e.target.value)}
                      >
                        {settlements.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    )}
                    <label className="field-label">Duration (15–60 ticks)</label>
                    <input
                      type="number"
                      className="text-input"
                      min={15}
                      max={60}
                      value={durationTicks}
                      onChange={(e) => setDurationTicks(Number(e.target.value))}
                    />
                  </>
                )}

                {actionType === "sanctuary_ward" && (
                  <>
                    <label className="field-label">Settlement or Selected Map Tile</label>
                    <select
                      className="select-input"
                      value={targetSettlementId}
                      onChange={(e) => setTargetSettlementId(e.target.value)}
                    >
                      <option value="">
                        Selected Map Tile {selectedCoords ? `(${selectedCoords.x}, ${selectedCoords.y})` : ""}
                      </option>
                      {settlements.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} ({s.x}, {s.y})
                        </option>
                      ))}
                    </select>
                    <label className="field-label">Duration (30–120 ticks)</label>
                    <input
                      type="number"
                      className="text-input"
                      min={30}
                      max={120}
                      value={durationTicks}
                      onChange={(e) => setDurationTicks(Number(e.target.value))}
                    />
                  </>
                )}

                {actionType === "mana_disturbance" && (
                  <>
                    <div className="v09-muted-note">
                      Center tile: {selectedCoords ? `(${selectedCoords.x}, ${selectedCoords.y})` : "Map center"}. Clamped strictly to [0, max_mana_reserve].
                    </div>
                    <label className="field-label">Mana Delta (-20 to +20)</label>
                    <input
                      type="number"
                      className="text-input"
                      min={-20}
                      max={20}
                      value={manaDelta}
                      onChange={(e) => setManaDelta(Number(e.target.value))}
                    />
                  </>
                )}

                {actionType === "resource_grant" && (
                  <>
                    <label className="field-label">Target Settlement</label>
                    <select
                      className="select-input"
                      value={targetSettlementId}
                      onChange={(e) => setTargetSettlementId(e.target.value)}
                    >
                      {settlements.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} (Food {s.reserves.food}, Water {s.reserves.water})
                        </option>
                      ))}
                    </select>
                    <label className="field-label">Resource &amp; Bounded Amount (1–150)</label>
                    <div className="v09-inline-pair">
                      <select
                        className="select-input"
                        value={resourceType}
                        onChange={(e) => setResourceType(e.target.value)}
                      >
                        <option value="food">Food</option>
                        <option value="water">Freshwater</option>
                        <option value="timber">Timber</option>
                        <option value="stone">Stone</option>
                      </select>
                      <input
                        type="number"
                        className="text-input"
                        min={1}
                        max={150}
                        value={amount}
                        onChange={(e) => setAmount(Number(e.target.value))}
                      />
                    </div>
                  </>
                )}

                <label className="v09-toggle-label">
                  <input
                    type="checkbox"
                    checked={actionConfirmed}
                    onChange={(e) => setActionConfirmed(e.target.checked)}
                  />
                  <span>I confirm this bounded, permanently audited intervention</span>
                </label>

                <button
                  type="button"
                  className="btn-amber"
                  disabled={busy || !actionConfirmed}
                  onClick={handleExecute}
                >
                  {busy ? "Executing..." : "Execute Audited Intervention"}
                </button>
              </div>
            )}
          </div>

          <div className="v09-detail-box">
            <div className="v09-mini-label">
              IMMUTABLE INTERVENTION AUDIT LOG ({interventions.length})
            </div>
            {otherworldSummary && (
              <div className="v09-audit-strip">
                <span>Grants: {otherworldSummary.observer_resources_granted}</span>
                <span>Mana+: {otherworldSummary.observer_mana_injected.toFixed(1)}</span>
                <span>Mana-: {otherworldSummary.observer_mana_drained.toFixed(1)}</span>
                <span>Wards: {otherworldSummary.active_sanctuaries}</span>
              </div>
            )}
            <div className="v09-milestone-scroll">
              {interventions.length === 0 ? (
                <div className="empty-state">Zero interventions recorded. This world remains 100% Pure Organic.</div>
              ) : (
                interventions.map((iv) => (
                  <div key={iv.id} className="v09-audit-row">
                    <div className="v09-audit-head">
                      <strong>T{iv.tick} • {iv.intervention_type}</strong>
                      <span>{iv.id}</span>
                    </div>
                    <div className="v09-audit-body">{iv.effect_summary}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
