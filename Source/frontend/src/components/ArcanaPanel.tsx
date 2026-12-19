import { useEffect, useState } from "react";
import { Award, BookOpen, Cpu, FlaskConical, Sparkles, Wand2 } from "lucide-react";
import { api } from "../api/client";
import type {
  ArcanaSummary,
  CitizenData,
  HistoricalDiscoveryRecord,
  ItemInstance,
  MagitechDeviceData,
  ResearchProjectData,
} from "../types/simulation";
import {
  CULTURAL_SIGNIFICANCE_LABELS,
  DISCIPLINE_COLORS,
  RARITY_COLORS,
  RARITY_LABELS,
  formatCopper,
} from "../utils/mapColors";
import { ItemIcon } from "./ItemIcon";

interface ArcanaPanelProps {
  arcana: ArcanaSummary;
  tick: number;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
  onSelectSettlementId: (settlementId: string) => void;
}

type ArcanaSubTab = "mages" | "research" | "artifacts";

export function ArcanaPanel({
  arcana,
  tick,
  onSelectCitizenId,
  onSelectSettlementId,
}: ArcanaPanelProps) {
  const isFantasy = arcana.world_theme === "high_fantasy_isekai";
  const [subTab, setSubTab] = useState<ArcanaSubTab>(isFantasy ? "mages" : "research");
  const [disciplineFilter, setDisciplineFilter] = useState<string>("");
  const [mages, setMages] = useState<CitizenData[]>([]);
  const [projects, setProjects] = useState<ResearchProjectData[]>([]);
  const [devices, setDevices] = useState<MagitechDeviceData[]>([]);
  const [discoveries, setDiscoveries] = useState<HistoricalDiscoveryRecord[]>([]);
  const [artifacts, setArtifacts] = useState<ItemInstance[]>([]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        if (subTab === "mages" && isFantasy) {
          const m = await api.listMages(disciplineFilter || undefined, 80);
          if (active) setMages(m);
        } else if (subTab === "research") {
          const [p, d, h] = await Promise.all([
            api.listResearchProjects(),
            api.listMagitechDevices(),
            api.listDiscoveries(),
          ]);
          if (active) {
            setProjects(p);
            setDevices(d);
            setDiscoveries(h);
          }
        } else if (subTab === "artifacts") {
          const a = await api.listArtifacts(80);
          if (active) setArtifacts(a);
        }
      } catch {
        // ignore transient refresh error
      }
    })();
    return () => {
      active = false;
    };
  }, [subTab, disciplineFilter, tick, isFantasy]);

  const discEntries = Object.entries(arcana.discipline_counts).sort((a, b) => b[1] - a[1]);

  return (
    <div className="arcana-panel">
      {/* Top KPI Grid */}
      <div className="civic-kpi-grid mono-value">
        {isFantasy ? (
          <>
            <div className="civic-kpi">
              <span className="micro-label">AWAKENED</span>
              <span className="text-violet">
                {arcana.awakened_living} ({arcana.awakening_rate_pct.toFixed(1)}%)
              </span>
            </div>
            <div className="civic-kpi">
              <span className="micro-label">SPELLS / CASTS</span>
              <span className="text-cyan">
                {arcana.spells_discovered_count}/20 · {arcana.total_spells_cast}
              </span>
            </div>
            <div className="civic-kpi">
              <span className="micro-label">TECHS (SCI/ARC)</span>
              <span className="text-emerald">
                {arcana.scientific_techs_discovered}S · {arcana.arcane_techs_discovered}A
              </span>
            </div>
            <div className="civic-kpi">
              <span className="micro-label">MAGITECH / MP</span>
              <span className="text-gold">
                {arcana.magitech_devices_active}A/{arcana.magitech_devices_dormant}D ·{" "}
                {Math.round(arcana.total_mana_crystal_charge)}c
              </span>
            </div>
          </>
        ) : (
          <>
            <div className="civic-kpi">
              <span className="micro-label">WORLD THEME</span>
              <span className="text-cyan">NATURAL</span>
            </div>
            <div className="civic-kpi">
              <span className="micro-label">SCIENTIFIC TECH</span>
              <span className="text-emerald">{arcana.scientific_techs_discovered} / 10</span>
            </div>
            <div className="civic-kpi">
              <span className="micro-label">ACTIVE RESEARCH</span>
              <span className="text-gold">{arcana.active_research_projects}</span>
            </div>
            <div className="civic-kpi">
              <span className="micro-label">HEIRLOOMS</span>
              <span className="text-violet">{arcana.heirloom_items_count}</span>
            </div>
          </>
        )}
      </div>

      {!isFantasy && (
        <div className="info-note mono-value" style={{ marginBottom: 8 }}>
          Natural Civilization world: scientific &amp; practical research operates independently while supernatural magic and Magitech remain disabled.
        </div>
      )}

      {/* Sub-navigation */}
      <div className="civic-subtabs">
        {isFantasy && (
          <button
            type="button"
            className={`btn btn-xs ${subTab === "mages" ? "btn-violet" : "btn-subtle"}`}
            onClick={() => setSubTab("mages")}
          >
            <Wand2 size={11} />
            <span>Mages ({arcana.awakened_living})</span>
          </button>
        )}
        <button
          type="button"
          className={`btn btn-xs ${subTab === "research" ? "btn-cyan" : "btn-subtle"}`}
          onClick={() => setSubTab("research")}
        >
          <FlaskConical size={11} />
          <span>Research &amp; Tech</span>
        </button>
        <button
          type="button"
          className={`btn btn-xs ${subTab === "artifacts" ? "btn-gold" : "btn-subtle"}`}
          onClick={() => setSubTab("artifacts")}
        >
          <Award size={11} />
          <span>Artifacts ({arcana.enchanted_items_count + arcana.heirloom_items_count})</span>
        </button>
      </div>

      {/* MAGES & SPELLS */}
      {subTab === "mages" && isFantasy && (
        <div className="arcana-section">
          <div className="sub-section-title">
            <Sparkles size={11} className="text-violet" />
            <span>ELEMENTAL DISCIPLINES &amp; AMBIENT RESERVE ({Math.round(arcana.mean_tile_mana_reserve_ratio * 100)}%)</span>
          </div>

          <div className="chip-row" style={{ marginBottom: 8 }}>
            <button
              type="button"
              className={`btn btn-xs ${disciplineFilter === "" ? "btn-violet" : "btn-subtle"}`}
              onClick={() => setDisciplineFilter("")}
            >
              All ({arcana.awakened_living})
            </button>
            {discEntries.map(([disc, cnt]) => (
              <button
                key={disc}
                type="button"
                className={`btn btn-xs ${disciplineFilter === disc ? "btn-violet" : "btn-subtle"}`}
                style={{ borderColor: DISCIPLINE_COLORS[disc] ?? "#A78BFA" }}
                onClick={() => setDisciplineFilter(disciplineFilter === disc ? "" : disc)}
              >
                <span style={{ color: DISCIPLINE_COLORS[disc] ?? "#A78BFA" }}>{disc}</span> ({cnt})
              </button>
            ))}
          </div>

          <div className="mono-value muted" style={{ fontSize: 10, marginBottom: 6 }}>
            Unique Skills Awakened: <strong className="text-gold">{arcana.unique_skills_count}</strong> · Academies:{" "}
            <strong className="text-violet">{arcana.arcane_academies_count}</strong> · Arcane Guilds:{" "}
            <strong className="text-cyan">{arcana.arcane_guilds_count}</strong>
          </div>

          {mages.length === 0 ? (
            <div className="empty-box">
              No living souls have awakened to magic yet. Awakening emerges organically from affinity, aptitude, ambient mana, and study.
            </div>
          ) : (
            <div className="civic-list">
              {mages.map((m) => {
                const dc = DISCIPLINE_COLORS[m.primary_discipline ?? "arcane"] ?? "#A78BFA";
                return (
                  <button
                    key={m.id}
                    type="button"
                    className="civic-card-btn"
                    onClick={() => onSelectCitizenId(m.id, { x: m.x, y: m.y })}
                  >
                    <div className="civic-card-top">
                      <span className="civic-card-name">{m.name}</span>
                      <span className="mono-value" style={{ color: dc, fontSize: 10 }}>
                        {(m.primary_discipline ?? "arcane").toUpperCase()} · LV.{m.level}
                      </span>
                    </div>
                    <div className="civic-card-meta mono-value muted">
                      <span>{m.class_designation}</span>
                      <span>·</span>
                      <span>{m.known_spells?.length ?? 0} spells</span>
                      <span>·</span>
                      <span>{m.spells_cast_count ?? 0} casts</span>
                      {(m.unique_skills_earned?.length ?? 0) > 0 && (
                        <span className="text-gold">★ {m.unique_skills_earned!.length} Unique</span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* RESEARCH, TECH & MAGITECH */}
      {subTab === "research" && (
        <div className="arcana-section">
          <div className="sub-section-title">
            <FlaskConical size={11} className="text-cyan" />
            <span>ACTIVE RESEARCH PROJECTS ({projects.filter((p) => p.status === "active").length})</span>
          </div>
          {projects.filter((p) => p.status === "active").length === 0 ? (
            <div className="muted" style={{ fontSize: 11, marginBottom: 10 }}>
              No active settlement research projects right now. Settlements begin research when required buildings, materials, and skills align.
            </div>
          ) : (
            <div className="civic-list" style={{ marginBottom: 10 }}>
              {projects
                .filter((p) => p.status === "active")
                .slice(0, 8)
                .map((p) => {
                  const pct = Math.min(100, (p.progress / Math.max(1, p.required_progress)) * 100);
                  return (
                    <div key={p.id} className="civic-card-btn" onClick={() => onSelectSettlementId(p.settlement_id)}>
                      <div className="civic-card-top">
                        <span className="civic-card-name">{p.target_name}</span>
                        <span className={`mono-value ${p.track === "scientific" ? "text-emerald" : "text-violet"}`} style={{ fontSize: 10 }}>
                          {p.track.toUpperCase()} · {Math.round(pct)}%
                        </span>
                      </div>
                      <div className="meter-track" style={{ margin: "4px 0" }}>
                        <div
                          className="meter-fill"
                          style={{
                            width: `${pct}%`,
                            backgroundColor: p.track === "scientific" ? "#34D399" : "#A78BFA",
                          }}
                        />
                      </div>
                      <div className="civic-card-meta mono-value muted">
                        <span>{p.settlement_name}</span>
                        {p.lead_citizen_name && <span>· Lead: {p.lead_citizen_name}</span>}
                      </div>
                    </div>
                  );
                })}
            </div>
          )}

          {isFantasy && (
            <>
              <div className="sub-section-title">
                <Cpu size={11} className="text-gold" />
                <span>EARLY MAGITECH SYSTEMS ({devices.length})</span>
              </div>
              {devices.length === 0 ? (
                <div className="muted" style={{ fontSize: 11, marginBottom: 10 }}>
                  No Magitech installations constructed yet. Requires Mana Crystallization + supporting infrastructure and stored crystal charge.
                </div>
              ) : (
                <div className="civic-list" style={{ marginBottom: 10 }}>
                  {devices.map((d) => (
                    <div key={d.id} className="civic-card-btn" onClick={() => onSelectSettlementId(d.settlement_id)}>
                      <div className="civic-card-top">
                        <span className="civic-card-name">{d.name}</span>
                        <span className={`mono-value ${d.status === "active" ? "text-emerald" : "text-amber"}`} style={{ fontSize: 10 }}>
                          {d.status.toUpperCase()}
                        </span>
                      </div>
                      <div className="civic-card-meta mono-value muted">
                        <span>{d.settlement_name}</span>
                        <span>· {d.mana_upkeep_season} MP/season</span>
                        <span>· {d.cycles_operated} cycles</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

          <div className="sub-section-title">
            <BookOpen size={11} className="text-violet" />
            <span>HISTORICAL DISCOVERY LOG ({discoveries.length})</span>
            {arcana.lost_discoveries_count > 0 && (
              <span className="mono-value text-amber" style={{ marginLeft: "auto", fontSize: 10 }}>
                {arcana.lost_discoveries_count} LOST
              </span>
            )}
          </div>
          {discoveries.length === 0 ? (
            <div className="muted" style={{ fontSize: 11 }}>
              No spells, technologies, or unique skills recorded in planetary history yet.
            </div>
          ) : (
            <div className="civic-mini-log">
              {discoveries.slice(0, 25).map((d) => (
                <div key={d.id} className="civic-mini-log-row">
                  <span className="mono-value text-cyan">T{d.tick}</span>
                  <span className={d.currently_preserved ? "text-violet mono-value" : "text-amber mono-value"}>
                    [{d.kind.toUpperCase()}{d.currently_preserved ? "" : " · LOST"}]
                  </span>
                  <span>
                    <strong>{d.name}</strong> — {d.discoverer_name || "Unknown"}
                    {d.settlement_name ? ` (${d.settlement_name})` : ""}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ARTIFACTS, ENCHANTMENTS & CULTURAL HEIRLOOMS */}
      {subTab === "artifacts" && (
        <div className="arcana-section">
          <div className="mono-value muted" style={{ fontSize: 10, marginBottom: 6 }}>
            Enchanted: <strong className="text-violet">{arcana.enchanted_items_count}</strong> · Legendary:{" "}
            <strong className="text-gold">{arcana.legendary_items_count}</strong> · Mythic:{" "}
            <strong className="text-amber">{arcana.mythic_items_count}</strong> · Cultural Heirlooms:{" "}
            <strong className="text-cyan">{arcana.heirloom_items_count}</strong>
          </div>
          {artifacts.length === 0 ? (
            <div className="empty-box">
              No enchanted items, earned artifacts, or multi-generation family heirlooms recorded yet.
            </div>
          ) : (
            <div className="civic-list">
              {artifacts.map((it) => {
                const rc = RARITY_COLORS[it.rarity] ?? "#94A3B8";
                const cult = CULTURAL_SIGNIFICANCE_LABELS[it.cultural_significance ?? "ordinary"] ?? "Ordinary";
                return (
                  <div
                    key={it.id}
                    className="civic-card-btn"
                    onClick={() => {
                      if (it.owner_type === "citizen" && it.owner_id) {
                        onSelectCitizenId(it.owner_id);
                      } else if (it.owner_type === "settlement" && it.owner_id) {
                        onSelectSettlementId(it.owner_id);
                      }
                    }}
                  >
                    <div className="civic-card-top">
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                        <ItemIcon icon={it.icon} rarity={it.rarity} size={14} />
                        <span className="civic-card-name" style={{ color: rc }}>
                          {it.artifact_title || it.name}
                        </span>
                      </span>
                      <span className="mono-value" style={{ color: rc, fontSize: 10 }}>
                        {RARITY_LABELS[it.rarity].toUpperCase()} Q{it.quality}
                      </span>
                    </div>
                    <div className="civic-card-meta mono-value muted">
                      {it.enchantment_name ? (
                        <span className="text-violet">✦ {it.enchantment_name}</span>
                      ) : (
                        <span>Non-magical</span>
                      )}
                      <span>· {cult}</span>
                      <span>· {formatCopper(it.value_copper)}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
