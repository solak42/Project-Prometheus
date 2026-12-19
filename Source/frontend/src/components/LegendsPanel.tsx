import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Award,
  Compass,
  Crown,
  Flame,
  Handshake,
  MapPin,
  ScrollText,
  Shield,
  Skull,
  Sparkles,
  Swords,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import type {
  AdventurerPartyData,
  BestiaryResponse,
  CitizenData,
  CombatRecordData,
  DiplomaticRelationData,
  DungeonStateResponse,
  ItemInstance,
  LegendsSummary,
  QuestData,
  WorldDisasterData,
  WorldMetadata,
} from "../types/simulation";
import { RARITY_COLORS, RARITY_LABELS, formatCopper } from "../utils/mapColors";

type LegendsSubTab = "bestiary" | "adventurers" | "quests" | "dungeon" | "combat" | "artifacts";

interface LegendsPanelProps {
  world: WorldMetadata | null;
  legends: LegendsSummary;
  tick: number;
  busy: boolean;
  onSelectCitizenId: (citizenId: string, coords?: { x: number; y: number }) => void;
  onFocusMap: (x: number, y: number) => void;
  onInitializeEcosystems: (worldId: string) => void;
}

export function LegendsPanel({
  world,
  legends,
  tick,
  busy,
  onSelectCitizenId,
  onFocusMap,
  onInitializeEcosystems,
}: LegendsPanelProps) {
  const [subTab, setSubTab] = useState<LegendsSubTab>("bestiary");
  const [bestiary, setBestiary] = useState<BestiaryResponse | null>(null);
  const [adventurers, setAdventurers] = useState<CitizenData[]>([]);
  const [parties, setParties] = useState<AdventurerPartyData[]>([]);
  const [quests, setQuests] = useState<QuestData[]>([]);
  const [dungeonState, setDungeonState] = useState<DungeonStateResponse | null>(null);
  const [combatRecords, setCombatRecords] = useState<CombatRecordData[]>([]);
  const [artifacts, setArtifacts] = useState<ItemInstance[]>([]);
  const [diplomacy, setDiplomacy] = useState<DiplomaticRelationData[]>([]);
  const [disasters, setDisasters] = useState<WorldDisasterData[]>([]);
  const [confirmEco, setConfirmEco] = useState(false);

  const isFantasy = world?.world_theme === "high_fantasy_isekai";
  const ecoReady = Boolean(world?.ecosystems_initialized || legends.ecosystems_initialized);

  useEffect(() => {
    if (!world) return;
    let alive = true;
    const load = async () => {
      try {
        if (subTab === "bestiary") {
          const [b, dis, dip] = await Promise.all([api.getBestiary(), api.listDisasters(), api.listDiplomacy()]);
          if (alive) {
            setBestiary(b);
            setDisasters(dis);
            setDiplomacy(dip);
          }
        } else if (subTab === "adventurers") {
          const [adv, pts] = await Promise.all([api.listAdventurers(true, true), api.listParties()]);
          if (alive) {
            setAdventurers(adv);
            setParties(pts);
          }
        } else if (subTab === "quests") {
          const qs = await api.listQuests();
          if (alive) setQuests(qs);
        } else if (subTab === "dungeon") {
          const dg = await api.getDungeon();
          if (alive) setDungeonState(dg);
        } else if (subTab === "combat") {
          const crs = await api.listCombatRecords(80);
          if (alive) setCombatRecords(crs);
        } else if (subTab === "artifacts") {
          const arts = await api.listArtifactArchive();
          if (alive) setArtifacts(arts);
        }
      } catch {
        // Ignore transient offline refresh errors
      }
    };
    void load();
    return () => {
      alive = false;
    };
  }, [world?.id, subTab, tick]);

  return (
    <div className="arcana-panel">
      {/* Opt-In Gate Banner for Migrated Worlds */}
      {world && !ecoReady && (
        <div className="info-note" style={{ borderColor: "rgba(245, 158, 11, 0.55)", color: "#fde68a" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 700, marginBottom: 4 }}>
            <AlertTriangle size={12} />
            <span>MIGRATED WORLD — ECOSYSTEMS PAUSED</span>
          </div>
          <p style={{ margin: "0 0 6px", fontSize: 10.5 }}>
            Existing saved worlds never auto-spawn wildlife, monsters, or The Celestial Labyrinth. Confirm below to
            initialize theme-appropriate v0.8 Legends ecosystems without altering terrain or citizens.
          </p>
          {!confirmEco ? (
            <button
              type="button"
              className="btn btn-xs btn-amber full-width"
              disabled={busy}
              onClick={() => setConfirmEco(true)}
            >
              <Sparkles size={11} />
              <span>Initialize Legends Ecosystem...</span>
            </button>
          ) : (
            <div style={{ display: "flex", gap: 6 }}>
              <button
                type="button"
                className="btn btn-xs btn-cyan"
                style={{ flex: 1 }}
                disabled={busy}
                onClick={() => {
                  setConfirmEco(false);
                  onInitializeEcosystems(world.id);
                }}
              >
                <span>Confirm Activate</span>
              </button>
              <button
                type="button"
                className="btn btn-xs btn-ghost"
                onClick={() => setConfirmEco(false)}
              >
                <span>Cancel</span>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Compact Legends KPI Grid */}
      <div className="civic-kpi-grid mono-value">
        <div className="civic-kpi">
          <span className="micro-label">FAUNA / MONSTERS</span>
          <span className="text-emerald">
            {legends.wildlife_groups_alive}W ·{" "}
            <span className="text-amber">{isFantasy ? `${legends.monsters_alive}M` : "0M"}</span>
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">ADVENTURERS</span>
          <span className="text-cyan">
            {legends.registered_adventurers}A · {legends.active_parties}P
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">QUESTS / ESCROW</span>
          <span className="text-gold">
            {legends.open_quests + legends.active_quests}Q · {formatCopper(legends.total_escrow_copper)}
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">LABYRINTH / RELICS</span>
          <span className="text-violet">
            {legends.labyrinth_discovered ? `F${legends.labyrinth_deepest_cleared}/5` : isFantasy ? "HIDDEN" : "N/A"} ·{" "}
            {legends.divine_artifacts_count}D/{legends.mythic_artifacts_count}M
          </span>
        </div>
      </div>

      {/* 6 Sub-Tabs */}
      <div className="civic-subtab-bar" style={{ flexWrap: "wrap" }}>
        {(
          [
            { id: "bestiary", label: "Bestiary", icon: Flame },
            { id: "adventurers", label: "Adventurers", icon: Users },
            { id: "quests", label: "Quests", icon: ScrollText },
            { id: "dungeon", label: "Labyrinth", icon: Compass },
            { id: "combat", label: "Combat", icon: Swords },
            { id: "artifacts", label: "Artifacts", icon: Crown },
          ] as const
        ).map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`btn btn-xs ${subTab === id ? "btn-cyan" : "btn-subtle"}`}
            onClick={() => setSubTab(id)}
          >
            <Icon size={11} />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* 1. BESTIARY + DIPLOMACY & DISASTERS */}
      {subTab === "bestiary" && (
        <div className="arcana-section">
          <div className="micro-label">OVERWORLD MONSTERS ({bestiary?.monsters.filter((m) => !m.dungeon_id && m.status === "alive").length ?? 0})</div>
          {!isFantasy ? (
            <div className="info-note">Natural Civilization theme: strictly natural wildlife only (0 monsters).</div>
          ) : (bestiary?.monsters.filter((m) => !m.dungeon_id) ?? []).length === 0 ? (
            <div className="empty-mini">No overworld monsters recorded yet.</div>
          ) : (
            (bestiary?.monsters.filter((m) => !m.dungeon_id) ?? []).slice(0, 14).map((m) => (
              <button
                key={m.id}
                type="button"
                className="civic-card-btn"
                onClick={() => onFocusMap(m.x, m.y)}
              >
                <div className="civic-card-top">
                  <span className="civic-card-name" style={{ color: m.status === "alive" ? m.color : "#64748b" }}>
                    {m.name} {m.is_unique_guardian ? "★" : ""}
                  </span>
                  <span className="mono-value" style={{ fontSize: 10 }}>
                    Rank {m.threat_rank} · Lv.{m.level} · {m.status.toUpperCase()}
                  </span>
                </div>
                <div className="civic-card-meta mono-value muted">
                  <span>HP {Math.round(m.health)}/{Math.round(m.max_health)}</span>
                  <span>·</span>
                  <span>{m.elemental_affinity.toUpperCase()}</span>
                  <span>·</span>
                  <span>({m.x},{m.y})</span>
                  {m.kills_count > 0 && <span className="text-danger">· {m.kills_count}†</span>}
                </div>
              </button>
            ))
          )}

          <div className="micro-label" style={{ marginTop: 6 }}>
            NATURAL WILDLIFE GROUPS ({bestiary?.wildlife.length ?? 0})
          </div>
          {(bestiary?.wildlife ?? []).slice(0, 12).map((w) => (
            <button
              key={w.id}
              type="button"
              className="civic-card-btn"
              onClick={() => onFocusMap(w.x, w.y)}
            >
              <div className="civic-card-top">
                <span className="civic-card-name" style={{ color: w.color }}>{w.name}</span>
                <span className="mono-value" style={{ fontSize: 10 }}>
                  ×{w.group_size} · {w.diet.toUpperCase()}
                </span>
              </div>
              <div className="civic-card-meta mono-value muted">
                <span>Rank {w.threat_rank}</span>
                <span>·</span>
                <span>Sector ({w.x},{w.y})</span>
              </div>
            </button>
          ))}

          {disasters.length > 0 && (
            <>
              <div className="micro-label" style={{ marginTop: 6 }}>WORLD HAZARDS &amp; DISASTERS ({disasters.length})</div>
              {disasters.slice(0, 6).map((d) => (
                <button key={d.id} type="button" className="civic-card-btn" onClick={() => onFocusMap(d.x, d.y)}>
                  <div className="civic-card-top">
                    <span className="civic-card-name text-amber">{d.name}</span>
                    <span className="mono-value" style={{ fontSize: 10 }}>{d.status.toUpperCase()} · T{d.started_tick}</span>
                  </div>
                  <div className="civic-card-meta muted" style={{ fontSize: 10 }}>{d.trigger_reason} {d.impact_summary}</div>
                </button>
              ))}
            </>
          )}

          {diplomacy.length > 0 && (
            <>
              <div className="micro-label" style={{ marginTop: 6 }}>
                <Handshake size={10} style={{ verticalAlign: "middle", marginRight: 4 }} />
                INTER-POLITY DIPLOMACY ({diplomacy.length})
              </div>
              {diplomacy.slice(0, 8).map((dr) => (
                <div key={dr.id} className="civic-card-btn" style={{ cursor: "default" }}>
                  <div className="civic-card-top">
                    <span className="civic-card-name">{dr.polity_a_name} ↔ {dr.polity_b_name}</span>
                    <span className="mono-value text-cyan" style={{ fontSize: 10 }}>{dr.state.replace("_", " ").toUpperCase()}</span>
                  </div>
                  <div className="civic-card-meta mono-value muted">
                    <span>Trust {(dr.trust * 100).toFixed(0)}%</span>
                    <span>·</span>
                    <span>Trades {dr.trade_volume}</span>
                    <span>·</span>
                    <span>Friction {(dr.border_friction * 100).toFixed(0)}%</span>
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      )}

      {/* 2. ADVENTURERS & ACTIVE PARTIES */}
      {subTab === "adventurers" && (
        <div className="arcana-section">
          <div className="micro-label">ACTIVE ADVENTURING PARTIES ({parties.length})</div>
          {parties.length === 0 ? (
            <div className="empty-mini">No active adventuring parties deployed right now.</div>
          ) : (
            parties.map((p) => (
              <button key={p.id} type="button" className="civic-card-btn" onClick={() => onFocusMap(p.x, p.y)}>
                <div className="civic-card-top">
                  <span className="civic-card-name text-cyan">{p.name}</span>
                  <span className="mono-value text-gold" style={{ fontSize: 10 }}>
                    Rank {p.party_rank} · {p.status.toUpperCase()}
                  </span>
                </div>
                <div className="civic-card-meta mono-value muted">
                  <span>{p.member_names.length} souls ({p.leader_name})</span>
                  <span>·</span>
                  <span>{p.provisions_food}f/{p.provisions_water}w</span>
                  <span>·</span>
                  <span>({p.x},{p.y})</span>
                </div>
                {p.retreat_reason && (
                  <div className="text-amber" style={{ fontSize: 9.5 }}>{p.retreat_reason}</div>
                )}
              </button>
            ))
          )}

          <div className="micro-label" style={{ marginTop: 6 }}>
            ADVENTURER REGISTRY &amp; FALLEN ({adventurers.length})
          </div>
          {adventurers.length === 0 ? (
            <div className="empty-mini">No citizens have registered as adventurers yet.</div>
          ) : (
            adventurers.slice(0, 24).map((c) => (
              <button
                key={c.id}
                type="button"
                className="civic-card-btn"
                onClick={() => onSelectCitizenId(c.id, { x: c.x, y: c.y })}
              >
                <div className="civic-card-top">
                  <span className="civic-card-name">
                    {c.life_status === "deceased" ? <Skull size={10} style={{ marginRight: 4 }} /> : null}
                    {c.name}
                  </span>
                  <span className="mono-value" style={{ fontSize: 10 }}>
                    Rank {c.adventurer_rank || "—"} · Lv.{c.level}
                    {c.adventurer_retired ? " (RETIRED)" : c.life_status === "deceased" ? " (FALLEN)" : ""}
                  </span>
                </div>
                <div className="civic-card-meta mono-value muted">
                  <span>{c.class_designation}</span>
                  <span>·</span>
                  <span>{c.quests_completed || 0}Q</span>
                  <span>·</span>
                  <span>{c.monsters_defeated || 0}M</span>
                  <span>·</span>
                  <span>Rep {(c.adventurer_reputation || 0).toFixed(1)}</span>
                </div>
              </button>
            ))
          )}
        </div>
      )}

      {/* 3. GUILD QUESTS */}
      {subTab === "quests" && (
        <div className="arcana-section">
          <div className="micro-label">CONDITION-DRIVEN QUEST BOARD ({quests.length})</div>
          {quests.length === 0 ? (
            <div className="empty-mini">No active or archived quests recorded yet.</div>
          ) : (
            quests.slice(0, 25).map((q) => (
              <button
                key={q.id}
                type="button"
                className="civic-card-btn"
                onClick={() => onFocusMap(q.target_x, q.target_y)}
              >
                <div className="civic-card-top">
                  <span className="civic-card-name">{q.title}</span>
                  <span className="mono-value text-gold" style={{ fontSize: 10 }}>
                    {q.rank} · {q.status.toUpperCase()}
                  </span>
                </div>
                <div className="civic-card-meta mono-value muted">
                  <span>Issuer: {q.issuer_name}</span>
                  <span>·</span>
                  <span>Escrow: {formatCopper(q.escrow_copper)}</span>
                  <span>·</span>
                  <span>({q.target_x},{q.target_y})</span>
                </div>
                {q.outcome_summary && (
                  <div style={{ fontSize: 10, color: "#94a3b8" }}>{q.outcome_summary}</div>
                )}
              </button>
            ))
          )}
        </div>
      )}

      {/* 4. THE CELESTIAL LABYRINTH */}
      {subTab === "dungeon" && (
        <div className="arcana-section">
          {!isFantasy ? (
            <div className="info-note">Natural Civilization worlds do not contain magical dungeons.</div>
          ) : !dungeonState?.dungeon ? (
            <div className="empty-mini">The Celestial Labyrinth has not been initialized in this world.</div>
          ) : !dungeonState.dungeon.discovered ? (
            <div className="info-note">
              <div style={{ fontWeight: 700, marginBottom: 4 }}>THE CELESTIAL LABYRINTH — UNDISCOVERED</div>
              An ancient 5-floor subterranean anomaly lies hidden somewhere in the high-mana frontier. Physical scouts
              or adventurers must locate its entrance organically.
            </div>
          ) : (
            <>
              <button
                type="button"
                className="civic-card-btn"
                onClick={() => onFocusMap(dungeonState.dungeon!.x, dungeonState.dungeon!.y)}
              >
                <div className="civic-card-top">
                  <span className="civic-card-name text-violet">{dungeonState.dungeon.name}</span>
                  <span className="mono-value text-gold" style={{ fontSize: 10 }}>
                    <MapPin size={10} style={{ verticalAlign: "middle" }} /> ({dungeonState.dungeon.x},{dungeonState.dungeon.y})
                  </span>
                </div>
                <div className="civic-card-meta mono-value muted">
                  <span>Discovered by {dungeonState.dungeon.discovered_by_name} (T{dungeonState.dungeon.discovered_tick})</span>
                  <span>·</span>
                  <span>Cleared {dungeonState.dungeon.deepest_floor_cleared}/5</span>
                  <span>·</span>
                  <span>{dungeonState.dungeon.total_expeditions} delves</span>
                </div>
              </button>

              {dungeonState.dungeon.floors.map((fl) => (
                <div key={fl.floor_number} className="civic-card-btn" style={{ cursor: "default" }}>
                  <div className="civic-card-top">
                    <span className="civic-card-name">
                      F{fl.floor_number}: {fl.name}
                    </span>
                    <span className="mono-value" style={{ fontSize: 10, color: fl.guardian_defeated ? "#34d399" : fl.unlocked ? "#22d3ee" : "#64748b" }}>
                      {fl.guardian_defeated ? "CLEARED" : fl.unlocked ? `OPEN (${fl.threat_rank})` : "LOCKED"}
                    </span>
                  </div>
                  <div className="civic-card-meta mono-value muted">
                    <span>Mapped {fl.explored_rooms}/{fl.total_rooms} ({fl.exploration_pct.toFixed(0)}%)</span>
                    <span>·</span>
                    <span>Guardian: {fl.guardian_name} ({fl.guardian_rank})</span>
                  </div>
                  <div style={{ fontSize: 9.5, color: "#94a3b8" }}>{fl.environmental_effect}</div>
                  {fl.guardian_defeated && (
                    <div className="text-emerald" style={{ fontSize: 9.5 }}>
                      Permanently vanquished T{fl.guardian_defeated_tick} by {fl.guardian_victors.join(", ")}
                    </div>
                  )}
                </div>
              ))}

              {dungeonState.expeditions.length > 0 && (
                <>
                  <div className="micro-label" style={{ marginTop: 6 }}>EXPEDITION LOG ({dungeonState.expeditions.length})</div>
                  {dungeonState.expeditions.slice(0, 10).map((ex) => (
                    <div key={ex.id} className="civic-card-btn" style={{ cursor: "default" }}>
                      <div className="civic-card-top">
                        <span className="civic-card-name">{ex.party_name} · F{ex.floor_number}</span>
                        <span className="mono-value" style={{ fontSize: 10 }}>{ex.outcome.toUpperCase()}</span>
                      </div>
                      <div className="civic-card-meta muted" style={{ fontSize: 10 }}>{ex.notes}</div>
                    </div>
                  ))}
                </>
              )}
            </>
          )}
        </div>
      )}

      {/* 5. COMBAT RECORDS */}
      {subTab === "combat" && (
        <div className="arcana-section">
          <div className="micro-label">RECENT COMBAT RECORDS ({combatRecords.length})</div>
          {combatRecords.length === 0 ? (
            <div className="empty-mini">No hunts, monster clashes, or dungeon encounters recorded yet.</div>
          ) : (
            combatRecords.slice(0, 30).map((cr) => (
              <button
                key={cr.id}
                type="button"
                className="civic-card-btn"
                onClick={() => onFocusMap(cr.x, cr.y)}
              >
                <div className="civic-card-top">
                  <span className="civic-card-name">
                    <Shield size={10} style={{ marginRight: 4, verticalAlign: "middle" }} />
                    {cr.defender_name} ({cr.defender_rank})
                  </span>
                  <span
                    className="mono-value"
                    style={{
                      fontSize: 10,
                      color: cr.outcome === "victory" ? "#34d399" : cr.outcome === "retreat" ? "#fbbf24" : "#f43f5e",
                    }}
                  >
                    {cr.outcome.toUpperCase()} · T{cr.tick}
                  </span>
                </div>
                <div className="civic-card-meta muted" style={{ fontSize: 10 }}>{cr.summary}</div>
                {cr.notable_spells.length > 0 && (
                  <div className="text-violet" style={{ fontSize: 9.5 }}>Spells: {cr.notable_spells.join(", ")}</div>
                )}
                {cr.casualties.length > 0 && (
                  <div className="text-danger" style={{ fontSize: 9.5 }}>Fallen: {cr.casualties.join(", ")}</div>
                )}
              </button>
            ))
          )}
        </div>
      )}

      {/* 6. ARTIFACT ARCHIVE (Common..Divine + Provenance) */}
      {subTab === "artifacts" && (
        <div className="arcana-section">
          <div className="micro-label">ARTIFACT &amp; RELIC ARCHIVE ({artifacts.length})</div>
          {artifacts.length === 0 ? (
            <div className="empty-mini">No Epic, Enchanted, Legendary, Mythic, or Divine artifacts forged yet.</div>
          ) : (
            artifacts.slice(0, 30).map((it) => (
              <div key={it.id} className="civic-card-btn" style={{ cursor: "default" }}>
                <div className="civic-card-top">
                  <span className="civic-card-name" style={{ color: RARITY_COLORS[it.rarity] }}>
                    <Award size={10} style={{ marginRight: 4, verticalAlign: "middle" }} />
                    {it.artifact_title || it.name}
                  </span>
                  <span className="mono-value" style={{ fontSize: 10, color: RARITY_COLORS[it.rarity] }}>
                    {RARITY_LABELS[it.rarity].toUpperCase()} · Q{it.quality}
                  </span>
                </div>
                <div className="civic-card-meta mono-value muted">
                  <span>Maker: {it.creator_name}</span>
                  <span>·</span>
                  <span>Dur {it.durability}/{it.max_durability}</span>
                  {it.enchantment_name && <span className="text-violet">· {it.enchantment_name}</span>}
                </div>
                {it.provenance.length > 0 && (
                  <div style={{ fontSize: 9.5, color: "#cbd5e1", marginTop: 2 }}>
                    {it.provenance[it.provenance.length - 1].event}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
