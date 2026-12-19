import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  HallCategoryType,
  HallOfLegendsEntryData,
  OtherworlderRecordData,
} from "../types/simulation";

interface HallOfLegendsModalProps {
  open: boolean;
  initialTab?: "hall" | "otherworlders";
  onClose: () => void;
  onSelectCitizen: (citizenId: string) => void;
  onOpenFamilyTree: (citizenId: string) => void;
  onFollowBloodline?: (familyId: string) => void;
}

const HALL_CATEGORIES: Array<{ id: "all" | HallCategoryType; label: string }> = [
  { id: "all", label: "All Records" },
  { id: "notable_citizens", label: "Notable Citizens" },
  { id: "rulers_and_founders", label: "Rulers & Founders" },
  { id: "great_bloodlines", label: "Great Bloodlines" },
  { id: "renowned_adventurers", label: "Adventurers" },
  { id: "archmages_and_scholars", label: "Archmages & Scholars" },
  { id: "historic_artifacts", label: "Historic Artifacts" },
  { id: "labyrinth_conquerors", label: "Labyrinth Conquerors" },
  { id: "fallen_heroes_and_otherworlders", label: "Fallen & Otherworlders" },
];

export const HallOfLegendsModal: React.FC<HallOfLegendsModalProps> = ({
  open,
  initialTab = "hall",
  onClose,
  onSelectCitizen,
  onOpenFamilyTree,
  onFollowBloodline,
}) => {
  const [activeTab, setActiveTab] = useState<"hall" | "otherworlders">(initialTab);
  const [category, setCategory] = useState<"all" | HallCategoryType>("all");
  const [organicOnly, setOrganicOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [entries, setEntries] = useState<HallOfLegendsEntryData[]>([]);
  const [otherworlders, setOtherworlders] = useState<OtherworlderRecordData[]>([]);
  const [selectedOwId, setSelectedOwId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setActiveTab(initialTab);
    }
  }, [open, initialTab]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([
      api.listHallOfLegends({
        category: category === "all" ? undefined : category,
        organic_only: organicOnly,
        search: search.trim() || undefined,
      }),
      api.listOtherworlders(),
    ])
      .then(([hallList, owList]) => {
        if (cancelled) return;
        setEntries(hallList);
        setOtherworlders(owList);
        if (owList.length > 0 && !selectedOwId) {
          setSelectedOwId(owList[0].citizen_id);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load archive.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, category, organicOnly, search]);

  if (!open) return null;

  const filteredOw = otherworlders.filter((o) => {
    if (organicOnly && o.observer_influenced) return false;
    if (!search.trim()) return true;
    const q = search.trim().toLowerCase();
    return (
      o.name.toLowerCase().includes(q) ||
      o.background_name.toLowerCase().includes(q) ||
      o.species_id.toLowerCase().includes(q) ||
      o.origin_kind.toLowerCase().includes(q)
    );
  });

  const selectedOw =
    filteredOw.find((o) => o.citizen_id === selectedOwId) ?? filteredOw[0] ?? null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Hall of Legends and Otherworlder Registry">
      <div className="modal-card modal-card-wide v09-archive-modal">
        <div className="modal-header">
          <div>
            <div className="modal-kicker">PROMETHEUS HISTORICAL ARCHIVE</div>
            <h2 className="modal-title">
              {activeTab === "hall" ? "HALL OF LEGENDS" : "OTHERWORLDER REGISTRY"}
            </h2>
          </div>
          <div className="modal-header-actions">
            <button
              type="button"
              className={`btn-chip ${activeTab === "hall" ? "btn-chip-active" : ""}`}
              onClick={() => setActiveTab("hall")}
            >
              Hall of Legends ({entries.length})
            </button>
            <button
              type="button"
              className={`btn-chip ${activeTab === "otherworlders" ? "btn-chip-active" : ""}`}
              onClick={() => setActiveTab("otherworlders")}
            >
              Otherworlder Registry ({otherworlders.length})
            </button>
            <button type="button" className="btn-ghost" onClick={onClose}>
              Close
            </button>
          </div>
        </div>

        <div className="v09-filter-bar">
          <input
            type="text"
            className="text-input v09-search-input"
            placeholder="Search souls, bloodlines, artifacts, backgrounds..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <label className="v09-toggle-label">
            <input
              type="checkbox"
              checked={organicOnly}
              onChange={(e) => setOrganicOnly(e.target.checked)}
            />
            <span>Pure Organic Only (exclude observer-influenced)</span>
          </label>
        </div>

        {error && <div className="error-banner">{error}</div>}

        {activeTab === "hall" ? (
          <div className="v09-hall-body">
            <div className="v09-cat-pills">
              {HALL_CATEGORIES.map((cat) => (
                <button
                  key={cat.id}
                  type="button"
                  className={`btn-chip ${category === cat.id ? "btn-chip-active" : ""}`}
                  onClick={() => setCategory(cat.id)}
                >
                  {cat.label}
                </button>
              ))}
            </div>

            {loading ? (
              <div className="empty-state">Indexing earned historical records...</div>
            ) : entries.length === 0 ? (
              <div className="empty-state">
                No earned records match this filter yet. Recognition in the Hall of Legends originates strictly from genuine recorded deeds.
              </div>
            ) : (
              <div className="v09-hall-grid">
                {entries.map((entry) => {
                  const prov = Array.isArray(entry.details?.provenance)
                    ? (entry.details.provenance as string[])
                    : [];
                  const famId =
                    entry.entity_type === "family"
                      ? entry.entity_id
                      : typeof entry.details?.family_id === "string"
                        ? entry.details.family_id
                        : null;
                  return (
                    <div key={entry.id} className="v09-hall-card">
                      <div className="v09-hall-card-head">
                        <div>
                          <div className="v09-hall-name">{entry.name}</div>
                          <div className="v09-hall-sub">{entry.subtitle}</div>
                        </div>
                        <div className="v09-hall-badges">
                          <span
                            className={`v09-purity-pill ${
                              entry.origin_purity === "organic" ? "purity-organic" : "purity-intv"
                            }`}
                          >
                            {entry.origin_purity === "organic" ? "ORGANIC" : "OBSERVER-INFLUENCED"}
                          </span>
                          <span className="v09-score-pill">T{entry.achieved_tick}</span>
                        </div>
                      </div>
                      <p className="v09-hall-summary">{entry.summary}</p>
                      {prov.length > 0 && (
                        <div className="v09-provenance-box">
                          <div className="v09-mini-label">PROVENANCE TRAIL</div>
                          {prov.map((line, i) => (
                            <div key={i} className="v09-prov-line">
                              {line}
                            </div>
                          ))}
                        </div>
                      )}
                      <div className="v09-card-actions">
                        {entry.entity_type === "citizen" && (
                          <>
                            <button
                              type="button"
                              className="btn-chip"
                              onClick={() => {
                                onSelectCitizen(entry.entity_id);
                                onClose();
                              }}
                            >
                              Inspect Soul
                            </button>
                            <button
                              type="button"
                              className="btn-chip"
                              onClick={() => {
                                onOpenFamilyTree(entry.entity_id);
                                onClose();
                              }}
                            >
                              Family Tree
                            </button>
                          </>
                        )}
                        {famId && onFollowBloodline && (
                          <button
                            type="button"
                            className="btn-chip"
                            onClick={() => {
                              onFollowBloodline(famId);
                              onClose();
                            }}
                          >
                            Follow Bloodline
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ) : (
          <div className="v09-ow-layout">
            <div className="v09-ow-list">
              {filteredOw.length === 0 ? (
                <div className="empty-state">
                  No Otherworlder souls recorded yet. Arrivals beyond the Veil are rare and restricted to High Fantasy–Isekai worlds with Otherworld enabled.
                </div>
              ) : (
                filteredOw.map((ow) => (
                  <button
                    key={ow.citizen_id}
                    type="button"
                    className={`v09-ow-row ${
                      selectedOw?.citizen_id === ow.citizen_id ? "v09-ow-row-active" : ""
                    }`}
                    onClick={() => setSelectedOwId(ow.citizen_id)}
                  >
                    <div className="v09-ow-row-top">
                      <span className="v09-ow-name">{ow.name}</span>
                      <span className="v09-origin-pill">{ow.origin_kind.toUpperCase()}</span>
                    </div>
                    <div className="v09-ow-row-meta">
                      {ow.species_id} • Lv.{ow.level} {ow.class_designation} • {ow.life_status}
                    </div>
                    <div className="v09-ow-row-bg">{ow.background_name}</div>
                  </button>
                ))
              )}
            </div>

            <div className="v09-ow-detail">
              {selectedOw ? (
                <>
                  <div className="v09-hall-card-head">
                    <div>
                      <div className="v09-ow-detail-title">{selectedOw.name}</div>
                      <div className="v09-hall-sub">
                        {selectedOw.origin_kind.toUpperCase()} OTHERWORLDER • {selectedOw.species_id.toUpperCase()} • Lv.{selectedOw.level} {selectedOw.class_designation}
                      </div>
                    </div>
                    <span
                      className={`v09-purity-pill ${
                        selectedOw.observer_influenced ? "purity-intv" : "purity-organic"
                      }`}
                    >
                      {selectedOw.observer_influenced ? "OBSERVER-SUMMONED" : "ORGANIC VEIL ARRIVAL"}
                    </span>
                  </div>

                  <div className="v09-kv-grid">
                    <div><span>Former Background</span><strong>{selectedOw.background_name}</strong></div>
                    <div><span>Former Realm</span><strong>{selectedOw.former_realm_label}</strong></div>
                    <div><span>Arrival Tick</span><strong>T{selectedOw.arrival_tick}</strong></div>
                    <div><span>Status / Age</span><strong>{selectedOw.life_status} ({selectedOw.age_years}y)</strong></div>
                    <div><span>Home</span><strong>{selectedOw.home_settlement_name ?? "Nomadic"}</strong></div>
                    <div><span>Lineage</span><strong>{selectedOw.family_surname ? `House ${selectedOw.family_surname}` : "No House"}</strong></div>
                    <div><span>Ancestry / Kin</span><strong>{selectedOw.parent_names.length ? selectedOw.parent_names.join(" & ") : "Beyond the Veil"}</strong></div>
                    <div><span>Partner / Descendants</span><strong>{selectedOw.partner_name ?? "None"} • {selectedOw.children_count} child / {selectedOw.descendants_count} desc.</strong></div>
                    <div><span>Deeds</span><strong>{selectedOw.quests_completed} quests • {selectedOw.monsters_defeated} monsters</strong></div>
                    <div><span>Otherworld Trait</span><strong>{selectedOw.trait_name || "None"}</strong></div>
                  </div>

                  {selectedOw.trait_description && (
                    <div className="v09-detail-box">
                      <div className="v09-mini-label">SUBTLE VEIL TRAIT</div>
                      <p>{selectedOw.trait_description}</p>
                    </div>
                  )}

                  {selectedOw.memories.length > 0 && (
                    <div className="v09-detail-box">
                      <div className="v09-mini-label">FRAGMENTED MEMORIES</div>
                      <ul className="v09-mem-list">
                        {selectedOw.memories.map((m, idx) => (
                          <li key={idx}>{m}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {(selectedOw.titles.length > 0 || selectedOw.unique_skills.length > 0) && (
                    <div className="v09-detail-box">
                      <div className="v09-mini-label">TITLES &amp; UNIQUE ABILITIES</div>
                      <div className="tag-list">
                        {selectedOw.titles.map((t, i) => (
                          <span key={`t-${i}`} className="tag-pill">{t}</span>
                        ))}
                        {selectedOw.unique_skills.map((u, i) => (
                          <span key={`u-${i}`} className="tag-pill tag-pill-amber">{u}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  {selectedOw.milestones.length > 0 && (
                    <div className="v09-detail-box">
                      <div className="v09-mini-label">LIFETIME HISTORY</div>
                      <div className="v09-milestone-scroll">
                        {selectedOw.milestones.map((ms, idx) => (
                          <div key={idx} className="v09-prov-line">
                            <strong>T{ms.tick}:</strong> {ms.message}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="v09-card-actions">
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => {
                        onSelectCitizen(selectedOw.citizen_id);
                        onClose();
                      }}
                    >
                      Open Soul Dossier
                    </button>
                    <button
                      type="button"
                      className="btn-chip"
                      onClick={() => {
                        onOpenFamilyTree(selectedOw.citizen_id);
                        onClose();
                      }}
                    >
                      View Family Tree
                    </button>
                    {selectedOw.family_id && onFollowBloodline && (
                      <button
                        type="button"
                        className="btn-chip"
                        onClick={() => {
                          onFollowBloodline(selectedOw.family_id!);
                          onClose();
                        }}
                      >
                        Follow Bloodline
                      </button>
                    )}
                  </div>
                </>
              ) : (
                <div className="empty-state">Select an Otherworlder soul to inspect their complete lineage and history.</div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
