import { useEffect, useState } from "react";
import {
  Award,
  BookOpen,
  Coins,
  Compass,
  Eye,
  GitBranch,
  Maximize2,
  Package,
  ScrollText,
  Sparkles,
  Swords,
  Users,
  X,
} from "lucide-react";
import type {
  CitizenData,
  CitizenDetailResponse,
  EquipSlotType,
  ItemInstance,
  SpeciesConfig,
} from "../types/simulation";
import {
  ACTION_LABELS,
  CULTURAL_SIGNIFICANCE_LABELS,
  DISCIPLINE_COLORS,
  LIFE_STAGE_LABELS,
  RARITY_COLORS,
  RARITY_LABELS,
  SKILL_RANK_COLORS,
  formatAgeYears,
  formatCopper,
} from "../utils/mapColors";
import { ItemIcon } from "./ItemIcon";
import { SoulPortrait } from "./SoulPortrait";
import { ClassEmblem, SpeciesEmblem } from "./ui/FantasyIcons";
import { ImperialInventorySocket, ImperialPortraitArch } from "./ui/ImperialFrames";
import { StatBar } from "./ui/SystemPrimitives";
import { resolveCharacterArtwork } from "../utils/characterArtwork";

type SoulTab = "overview" | "skills_magic" | "gear_pack" | "bloodline" | "quests_history";

interface CitizenStatusWindowProps {
  detail: CitizenDetailResponse | null;
  speciesMap: Record<string, SpeciesConfig>;
  isFollowing: boolean;
  isFollowingBloodline?: boolean;
  onToggleFollow: (citizenId: string) => void;
  onToggleFollowBloodline?: (familyId: string) => void;
  onFocusMap: (x: number, y: number) => void;
  onSelectCitizenId: (citizenId: string) => void;
  onSelectSettlementId?: (settlementId: string) => void;
  onOpenFamilyTree: (citizenId: string) => void;
}

const ATTR_ORDER = ["STR", "DEX", "VIT", "INT", "AGI", "WIS", "CHA", "LUK"] as const;
const APT_ORDER: Array<{ key: keyof CitizenData["aptitudes"]; label: string }> = [
  { key: "physical", label: "Physical" },
  { key: "magical", label: "Magical" },
  { key: "crafting", label: "Crafting" },
  { key: "learning", label: "Learning" },
  { key: "social", label: "Social" },
  { key: "survival", label: "Survival" },
];
const TRAIT_ORDER: Array<{ key: keyof CitizenData["traits"]; label: string }> = [
  { key: "curiosity", label: "Curiosity" },
  { key: "sociability", label: "Sociability" },
  { key: "diligence", label: "Diligence" },
  { key: "caution", label: "Caution" },
  { key: "ambition", label: "Ambition" },
];

const EQUIP_SLOTS: Array<{ slot: EquipSlotType; label: string }> = [
  { slot: "weapon", label: "WEAPON" },
  { slot: "shield", label: "SHIELD" },
  { slot: "armor", label: "ARMOR" },
  { slot: "tool", label: "TOOL" },
  { slot: "clothing", label: "CLOTHING" },
  { slot: "boots", label: "BOOTS" },
  { slot: "accessory", label: "PACK / ACC" },
];

const DOSSIER_TABS: Array<{ id: SoulTab; label: string; title?: string }> = [
  { id: "overview", label: "Overview" },
  { id: "skills_magic", label: "Skills & Magic" },
  { id: "gear_pack", label: "Gear & Pack" },
  { id: "bloodline", label: "Bloodline" },
  { id: "quests_history", label: "History", title: "Quests & History" },
];

export function CitizenStatusWindow({
  detail,
  speciesMap,
  isFollowing,
  isFollowingBloodline = false,
  onToggleFollow,
  onToggleFollowBloodline,
  onFocusMap,
  onSelectCitizenId,
  onSelectSettlementId,
  onOpenFamilyTree,
}: CitizenStatusWindowProps) {
  const [activeTab, setActiveTab] = useState<SoulTab>("overview");
  const [expandedItemId, setExpandedItemId] = useState<string | null>(null);
  const [portraitMode, setPortraitMode] = useState<"fullbody" | "headshot">("fullbody");
  const [enlargedArtOpen, setEnlargedArtOpen] = useState(false);
  const [artLoadFailed, setArtLoadFailed] = useState(false);

  const citizenId = detail?.citizen.id ?? null;
  useEffect(() => {
    setArtLoadFailed(false);
    setEnlargedArtOpen(false);
  }, [citizenId]);

  useEffect(() => {
    if (!enlargedArtOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setEnlargedArtOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enlargedArtOpen]);

  if (!detail) {
    return (
      <div className="empty-box">
        Select any soul marker on the map or choose an inhabitant from the{" "}
        <strong>Souls</strong> directory to inspect their RPG Soul Dossier, Skills, Gear &amp; Bloodline.
      </div>
    );
  }

  const {
    citizen,
    family_surname,
    home_settlement_name,
    guild_name,
    relationships,
    family_members,
    mentorships,
    owned_items = [],
    household_copper = 0,
    party_name = null,
    active_quest_title = null,
    combat_rating = 0,
    combat_records = [],
  } = detail;

  const itemById: Record<string, ItemInstance> = {};
  for (const it of owned_items) itemById[it.id] = it;

  const sp = speciesMap[citizen.species_id];
  const spColor = sp?.color ?? "#A78BFA";
  const spName = sp?.name ?? citizen.species_id;
  const isAlive = citizen.life_status === "alive";
  const isOtherworlder = Boolean(citizen.origin_kind && citizen.origin_kind !== "native");
  const charArt = !artLoadFailed ? resolveCharacterArtwork(citizen) : null;

  const sortedAffinities = Object.entries(citizen.progression.elemental_affinities).sort(
    (a, b) => b[1] - a[1]
  );

  return (
    <div className="soul-dossier">
      {/* Persistent Identity & Vitals Header */}
      <div className="sd-header">
        {/* Prominent Full-Body Showcase when Full Body mode is active & illustration is available */}
        {charArt && portraitMode === "fullbody" && (
          <div className="sd-fullbody-showcase">
            <button
              type="button"
              className="sd-fullbody-stage"
              onClick={() => setEnlargedArtOpen(true)}
              title="Click to enlarge full-body species illustration"
              aria-label={`Enlarge full-body illustration of ${citizen.name}`}
            >
              <img
                src={charArt.url}
                alt={`${citizen.name} — ${charArt.label}`}
                className={`sd-fullbody-img ${!isAlive ? "is-deceased" : ""}`}
                loading="lazy"
                decoding="async"
                onError={() => setArtLoadFailed(true)}
              />
              <span className="sd-enlarge-badge mono-value" aria-hidden="true">
                <Maximize2 size={10} /> Enlarge
              </span>
            </button>
            <div className="sd-portrait-mode-bar">
              <span className="micro-label muted" style={{ fontSize: 9.5 }}>
                {spName.toUpperCase()} ARTWORK · {citizen.occupation.toUpperCase()}
              </span>
              <div className="sd-portrait-toggle" role="group" aria-label="Portrait view mode">
                <button
                  type="button"
                  className="btn btn-xs btn-cyan"
                  aria-pressed={true}
                  onClick={() => setPortraitMode("fullbody")}
                >
                  Full Body
                </button>
                <button
                  type="button"
                  className="btn btn-xs btn-subtle"
                  aria-pressed={false}
                  onClick={() => setPortraitMode("headshot")}
                >
                  Headshot
                </button>
              </div>
            </div>
          </div>
        )}

        <div className={`sd-identity-row ${!charArt || portraitMode === "headshot" ? "has-headshot" : "no-headshot"}`}>
          <div className="sd-identity-left">
            {(!charArt || portraitMode === "headshot") && (
              <div className="sd-headshot-col">
                <button
                  type="button"
                  className="sd-arch-click-btn"
                  onClick={() => charArt && setEnlargedArtOpen(true)}
                  disabled={!charArt}
                  title={charArt ? "Click to enlarge illustration" : undefined}
                  aria-label={charArt ? `Enlarge portrait of ${citizen.name}` : `Portrait of ${citizen.name}`}
                >
                  <ImperialPortraitArch>
                    {charArt ? (
                      <img
                        src={charArt.headshotUrl}
                        alt={`${citizen.name} — ${charArt.label}`}
                        className={`sd-headshot-img ${!isAlive ? "is-deceased" : ""}`}
                        style={{ objectPosition: charArt.headshotPosition }}
                        loading="lazy"
                        decoding="async"
                        onError={() => setArtLoadFailed(true)}
                      />
                    ) : (
                      <SoulPortrait citizen={citizen} size={104} frameless />
                    )}
                  </ImperialPortraitArch>
                </button>
                {charArt && (
                  <div className="sd-portrait-toggle compact" role="group" aria-label="Portrait view mode">
                    <button
                      type="button"
                      className="btn btn-xs btn-subtle"
                      aria-pressed={false}
                      onClick={() => setPortraitMode("fullbody")}
                    >
                      Full
                    </button>
                    <button
                      type="button"
                      className="btn btn-xs btn-cyan"
                      aria-pressed={true}
                      onClick={() => setPortraitMode("headshot")}
                    >
                      Head
                    </button>
                  </div>
                )}
              </div>
            )}
            <div className="sd-identity-meta">
              <div className="sd-name-line">
                <SpeciesEmblem speciesId={citizen.species_id} color={spColor} size={18} />
                <span className="sd-name">{citizen.name}</span>
                {family_surname && (
                  <span className="sd-house mono-value">
                    {family_surname.startsWith("House ") ? family_surname : `House ${family_surname}`}
                  </span>
                )}
              </div>
              <div className="sd-sub-line mono-value">
                <span>
                  {citizen.progression.heritage_label
                    ? citizen.progression.heritage_label.toUpperCase()
                    : spName.toUpperCase()}
                </span>
                <span>·</span>
                <span>{LIFE_STAGE_LABELS[citizen.life_stage].toUpperCase()}</span>
                <span>·</span>
                <span className="text-gold">G{citizen.progression.generation}</span>
                <span>·</span>
                <span>{formatAgeYears(citizen.age_days)}</span>
                {citizen.adventurer_rank && (
                  <>
                    <span>·</span>
                    <span className="text-cyan">
                      ADV {citizen.adventurer_rank}
                      {citizen.adventurer_retired ? " (RET)" : ""}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>

          <span className={`sd-life-pill mono-value ${isAlive ? "alive" : "deceased"}`}>
            {isAlive ? "ALIVE" : "ARCHIVED"}
          </span>
        </div>

        {/* Engraved Class & Allegiance Banner */}
        <div className="sd-class-banner mono-value">
          <span className="sd-class-badge">
            <ClassEmblem classNameText={citizen.class_designation} size={14} />
            <span className={citizen.class_designation !== "Unawakened" ? "sd-class-title text-gold" : "sd-class-title"}>
              LV.{citizen.level} {citizen.class_designation.toUpperCase()}
            </span>
          </span>
          <span className="muted">·</span>
          <span>{citizen.occupation.toUpperCase()}</span>
          {citizen.home_settlement_id && home_settlement_name ? (
            <>
              <span className="muted">·</span>
              <button
                type="button"
                className="sd-link-btn"
                onClick={() => onSelectSettlementId?.(citizen.home_settlement_id!)}
              >
                {home_settlement_name}
              </button>
            </>
          ) : (
            <>
              <span className="muted">·</span>
              <span className="muted">NOMADIC</span>
            </>
          )}
          {guild_name && (
            <>
              <span className="muted">·</span>
              <span className="text-violet">{guild_name}</span>
            </>
          )}
          {isOtherworlder && (
            <>
              <span className="muted">·</span>
              <span className="text-violet">{(citizen.origin_kind ?? "otherworlder").toUpperCase()}</span>
            </>
          )}
          {citizen.observer_influenced && (
            <>
              <span className="muted">·</span>
              <span className="text-amber">OBSERVER-INFLUENCED</span>
            </>
          )}
        </div>

        {!isAlive && citizen.cause_of_death && (
          <div className="sd-banner sd-banner-danger mono-value">
            DECEASED · {citizen.cause_of_death.replace(/_/g, " ").toUpperCase()} (TICK{" "}
            {citizen.death_tick ?? "?"})
          </div>
        )}

        {citizen.pregnancy_ticks_remaining > 0 && isAlive && (
          <div className="sd-banner sd-banner-gold mono-value">
            EXPECTING OFFSPRING — {citizen.pregnancy_ticks_remaining} DAYS REMAINING
          </div>
        )}

        {/* RPG Vital Bars */}
        <div className="sd-vitals-grid">
          <StatBar
            label="HP"
            value={citizen.health}
            max={citizen.max_health}
            tone={citizen.health / Math.max(1, citizen.max_health) < 0.35 ? "danger" : "vital"}
          />
          <StatBar
            label="MP"
            value={citizen.mana}
            max={citizen.max_mana}
            tone="mana"
          />
          <StatBar
            label="SP"
            value={citizen.stamina}
            max={citizen.max_stamina}
            tone="stamina"
          />
          <StatBar
            label={`XP (LV.${citizen.level})`}
            value={citizen.experience}
            max={citizen.experience_to_next}
            tone="xp"
          />
        </div>

        {/* Action Strip */}
        <div className="sd-actions">
          <button
            type="button"
            className={`btn btn-xs imperial-action-btn ${isFollowing ? "btn-violet" : "btn-cyan-outline"}`}
            onClick={() => onToggleFollow(citizen.id)}
            disabled={!isAlive}
            title="Track this soul automatically on the map"
          >
            <Eye size={12} />
            <span>{isFollowing ? "Following" : "Follow Soul"}</span>
          </button>
          <button
            type="button"
            className="btn btn-xs btn-subtle"
            onClick={() => onFocusMap(citizen.x, citizen.y)}
          >
            <Compass size={12} />
            <span>
              ({citizen.x},{citizen.y})
            </span>
          </button>
          <button
            type="button"
            className="btn btn-xs imperial-action-btn btn-gold-outline"
            onClick={() => onOpenFamilyTree(citizen.id)}
          >
            <GitBranch size={12} />
            <span>Tree</span>
          </button>
          {citizen.family_id && onToggleFollowBloodline && (
            <button
              type="button"
              className={`btn btn-xs imperial-action-btn ${isFollowingBloodline ? "btn-violet" : "btn-subtle"}`}
              onClick={() => onToggleFollowBloodline(citizen.family_id!)}
              title="Follow this bloodline across generations"
            >
              <Users size={12} />
              <span>{isFollowingBloodline ? "Lineage On" : "Bloodline"}</span>
            </button>
          )}
        </div>
      </div>

      {/* 5-Tab RPG Dossier Navigation */}
      <div className="sd-tabs" role="tablist" aria-label="Soul Dossier Sections">
        {DOSSIER_TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={activeTab === t.id}
            className={`sd-tab ${activeTab === t.id ? "active" : ""}`}
            onClick={() => setActiveTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="sd-body">
        {activeTab === "overview" && (
          <div className="sd-panel">
            {/* Autonomous Decision Trace */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>CURRENT ACTIVITY</span>
                <span className="action-pill mono-value">
                  {(ACTION_LABELS[citizen.current_action] ?? citizen.current_action).toUpperCase()}
                </span>
              </div>
              <p className="sd-reason">{citizen.decision_reason}</p>
            </div>

            {/* Otherworlder Origin Dossier (when applicable) */}
            {isOtherworlder && (
              <div className="sd-block sd-block-violet">
                <div className="sd-block-head">
                  <span className="text-violet">OTHERWORLDER ORIGIN</span>
                  {citizen.otherworld_arrival_tick != null && (
                    <span className="mono-value muted">T{citizen.otherworld_arrival_tick}</span>
                  )}
                </div>
                <div className="mono-value" style={{ fontSize: 11 }}>
                  BACKGROUND:{" "}
                  {(citizen.otherworld_background_id ?? "unknown").replace(/_/g, " ").toUpperCase()}
                  {citizen.otherworld_trait_id && (
                    <>
                      {" "}
                      · TRAIT: {citizen.otherworld_trait_id.replace(/_/g, " ").toUpperCase()}
                    </>
                  )}
                </div>
                {citizen.otherworld_memories && citizen.otherworld_memories.length > 0 && (
                  <ul className="sd-mem-list">
                    {citizen.otherworld_memories.map((mem, idx) => (
                      <li key={idx}>{mem}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {/* Survival Needs */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>SURVIVAL NEEDS</span>
                {(citizen.injury_severity ?? 0) > 0 && (
                  <span className="text-danger mono-value">
                    INJURY {Math.round((citizen.injury_severity ?? 0) * 100)}%
                  </span>
                )}
              </div>
              <div className="needs-grid">
                <NeedMini label="Hunger" val={citizen.needs.hunger} color="#EAB308" />
                <NeedMini label="Thirst" val={citizen.needs.thirst} color="#38BDF8" />
                <NeedMini label="Rested" val={citizen.needs.fatigue} color="#34D399" />
                <NeedMini label="Climate" val={citizen.needs.safety} color="#A78BFA" />
              </div>
            </div>

            {/* 8 Base RPG Attributes */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>CORE ATTRIBUTES</span>
                {combat_rating > 0 && (
                  <span className="mono-value text-gold">CR {combat_rating.toFixed(1)}</span>
                )}
              </div>
              <div className="attr-grid mono-value">
                {ATTR_ORDER.map((key) => (
                  <div key={key} className="attr-cell">
                    <span className="attr-key">{key}</span>
                    <span className="attr-val">{citizen.attributes[key]}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* 6 Individual Aptitudes */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>HERITABLE APTITUDES</span>
              </div>
              <div className="apt-grid">
                {APT_ORDER.map(({ key, label }) => (
                  <NeedMini key={key} label={label} val={citizen.aptitudes[key]} color="#A78BFA" />
                ))}
              </div>
            </div>

            {/* 5 Personality Traits */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>INDIVIDUAL PERSONALITY</span>
              </div>
              <div className="apt-grid">
                {TRAIT_ORDER.map(({ key, label }) => (
                  <NeedMini key={key} label={label} val={citizen.traits[key]} color="#22D3EE" />
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === "skills_magic" && (
          <div className="sd-panel">
            {/* Arcana & Magical Resonance */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <Sparkles size={11} className="text-violet" /> ARCANA &amp; SPELLS
                </span>
                <span className={`mono-value ${citizen.magical_awakened ? "text-violet" : "muted"}`}>
                  {citizen.magical_awakened
                    ? `${(citizen.primary_discipline ?? "arcane").toUpperCase()} AWAKENED`
                    : "LATENT ONLY"}
                </span>
              </div>

              {citizen.magical_awakened ? (
                <>
                  {citizen.awakening_reason && (
                    <div className="muted" style={{ fontSize: 11, marginBottom: 6 }}>
                      {citizen.awakening_reason}
                    </div>
                  )}
                  <NeedMini
                    label={`Magical Fatigue (${citizen.spells_cast_count ?? 0} cast)`}
                    val={citizen.mana_fatigue ?? 0}
                    color={(citizen.mana_fatigue ?? 0) >= 0.7 ? "#EF4444" : "#C084FC"}
                  />
                  {(citizen.active_buffs?.length ?? 0) > 0 && (
                    <div className="chip-row" style={{ marginTop: 6 }}>
                      {citizen.active_buffs!.map((b, i) => (
                        <span key={`${b.spell_id}-${i}`} className="title-chip mono-value">
                          <span className="text-cyan">✦ {b.name}</span>
                        </span>
                      ))}
                    </div>
                  )}
                  {(citizen.known_spells?.length ?? 0) > 0 ? (
                    <div className="civic-mini-log" style={{ marginTop: 8 }}>
                      <div className="micro-label" style={{ marginBottom: 4 }}>
                        KNOWN SPELLS ({citizen.known_spells!.length})
                      </div>
                      {citizen.known_spells!.map((spell) => (
                        <div key={spell.spell_id} className="civic-mini-log-row mono-value">
                          <span style={{ color: DISCIPLINE_COLORS[spell.discipline] ?? "#A78BFA" }}>
                            T{spell.complexity_tier}
                          </span>
                          <span>
                            <strong>{spell.name}</strong> ({spell.discipline}) · {spell.mastery_rank} ·{" "}
                            {spell.times_cast}×
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="muted" style={{ fontSize: 11, marginTop: 6 }}>
                      Awakened, but no spells learned yet.
                    </div>
                  )}
                </>
              ) : (
                <div className="muted" style={{ fontSize: 11 }}>
                  No magical awakening recorded yet. Latent affinities reflect dormant potential.
                </div>
              )}

              {(citizen.unique_skills_earned?.length ?? 0) > 0 && (
                <div className="civic-mini-log" style={{ marginTop: 8 }}>
                  <div className="micro-label text-gold" style={{ marginBottom: 4 }}>
                    UNIQUE SKILLS ({citizen.unique_skills_earned!.length})
                  </div>
                  {citizen.unique_skills_earned!.map((u) => (
                    <div key={u.skill_id} className="title-chip">
                      <span className="text-gold mono-value">★ {u.name}</span>
                      <span className="muted">
                        {" "}
                        — {u.reason} (T{u.earned_tick})
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Learned Skill Proficiencies */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <BookOpen size={11} className="text-cyan" /> SKILL PROFICIENCIES (
                  {citizen.skills.length})
                </span>
              </div>
              {citizen.skills.length === 0 ? (
                <div className="muted" style={{ fontSize: 11 }}>
                  No practiced skills acquired yet.
                </div>
              ) : (
                <div className="skills-list">
                  {citizen.skills.map((s) => {
                    const rankColor = SKILL_RANK_COLORS[s.rank] ?? "#94A3B8";
                    const pct =
                      s.next_rank_xp && s.next_rank_xp > 0
                        ? Math.min(100, (s.xp / s.next_rank_xp) * 100)
                        : 100;
                    return (
                      <div key={s.skill_id} className="skill-row">
                        <div className="skill-row-top">
                          <span
                            className="skill-rank-badge mono-value"
                            style={{ borderColor: rankColor, color: rankColor }}
                          >
                            {s.rank}
                          </span>
                          <span className="skill-name">{s.name}</span>
                          {s.historical_highest_rank && s.historical_highest_rank !== s.rank && (
                            <span
                              className="skill-peak-pill mono-value"
                              title="Historical highest rank earned under earlier v0.4 rules"
                            >
                              PEAK {s.historical_highest_rank}
                            </span>
                          )}
                          <span className="mono-value muted" style={{ marginLeft: "auto", fontSize: 10 }}>
                            {Math.round(s.xp)}
                            {s.next_rank_xp ? `/${s.next_rank_xp}` : " MAX"}
                          </span>
                        </div>
                        <div className="meter-track">
                          <div
                            className="meter-fill"
                            style={{ width: `${pct}%`, backgroundColor: rankColor }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Elemental Affinities */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>ELEMENTAL AFFINITIES</span>
              </div>
              <div className="affinity-chips mono-value">
                {sortedAffinities.map(([elem, val], idx) => (
                  <span key={elem} className={`affinity-chip ${idx < 3 ? "top" : ""}`}>
                    {elem.toUpperCase()} {Math.round(val * 100)}
                  </span>
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === "gear_pack" && (
          <div className="sd-panel">
            {/* Wallet & Pack */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <Coins size={11} className="text-gold" /> TREASURY &amp; PROVISIONS
                </span>
                <span className="mono-value text-gold">
                  {formatCopper(citizen.copper_balance ?? 0)}
                </span>
              </div>
              <div className="wallet-meta-strip mono-value muted">
                <span>+{formatCopper(citizen.lifetime_earnings ?? 0)} earned</span>
                <span>·</span>
                <span>-{formatCopper(citizen.lifetime_spending ?? 0)} spent</span>
                {household_copper > 0 && (
                  <>
                    <span>·</span>
                    <span className="text-cyan">House {formatCopper(household_copper)}</span>
                  </>
                )}
              </div>
              <div className="inventory-strip mono-value" style={{ marginTop: 6 }}>
                <Package size={12} className="text-cyan" />
                <span>FOOD: {citizen.inventory.food ?? 0}</span>
                <span>·</span>
                <span>WATER: {citizen.inventory.water ?? 0}</span>
                <span>·</span>
                <span className="muted">SECTORS: {citizen.visited_sectors_count}</span>
              </div>
            </div>

            {/* Equipment Slots */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>EQUIPMENT SLOTS ({owned_items.length} OWNED)</span>
              </div>
              <div className="equip-slot-grid">
                {EQUIP_SLOTS.map(({ slot, label }) => {
                  const eqId = citizen.equipped_items?.[slot];
                  const item = eqId ? itemById[eqId] : undefined;
                  const rColor = item ? RARITY_COLORS[item.rarity] : undefined;
                  const durPct = item
                    ? Math.round((item.durability / Math.max(1, item.max_durability)) * 100)
                    : 0;
                  return (
                    <button
                      key={slot}
                      type="button"
                      className={`equip-slot-card ${item ? "equipped" : "empty"}`}
                      style={{ borderColor: rColor ? `${rColor}77` : undefined }}
                      onClick={() =>
                        item && setExpandedItemId(expandedItemId === item.id ? null : item.id)
                      }
                      disabled={!item}
                    >
                      <div className="equip-slot-head mono-value">
                        <span className="muted">{label}</span>
                      </div>
                      {item ? (
                        <div className="equip-slot-body">
                          <ImperialInventorySocket equipped rarityColor={rColor}>
                            <ItemIcon icon={item.icon} rarity={item.rarity} size={18} />
                          </ImperialInventorySocket>
                          <div style={{ minWidth: 0, flex: 1, textAlign: "left" }}>
                            <div className="equip-item-name" style={{ color: rColor }}>
                              {item.name}
                            </div>
                            <div className="mono-value muted" style={{ fontSize: 9.5 }}>
                              {RARITY_LABELS[item.rarity]} Q{item.quality} · {durPct}%
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="equip-slot-body">
                          <ImperialInventorySocket equipped={false}>
                            <span className="muted mono-value" style={{ fontSize: 9 }}>—</span>
                          </ImperialInventorySocket>
                          <div className="mono-value muted" style={{ fontSize: 10 }}>
                            Empty
                          </div>
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>

              {expandedItemId && itemById[expandedItemId] && (
                <div className="item-provenance-box mono-value" style={{ marginTop: 8 }}>
                  {(() => {
                    const it = itemById[expandedItemId];
                    return (
                      <>
                        <div style={{ color: RARITY_COLORS[it.rarity], fontWeight: 600 }}>
                          {it.name} ({RARITY_LABELS[it.rarity]} · Q{it.quality} ·{" "}
                          {formatCopper(it.value_copper)})
                        </div>
                        <div className="muted">
                          Crafted by {it.creator_name || "Unknown"} @{" "}
                          {it.created_settlement_name || "Frontier"} (T{it.created_tick})
                        </div>
                        <div className="muted">
                          Materials: {it.materials.join(", ")} · Durability: {it.durability}/
                          {it.max_durability} · Repairs: {it.repairs_count}
                        </div>
                        <div className="text-cyan">
                          Significance:{" "}
                          {CULTURAL_SIGNIFICANCE_LABELS[it.cultural_significance ?? "ordinary"] ??
                            "Ordinary"}
                          {(it.generations_held ?? 1) > 1
                            ? ` · Held ${it.generations_held} generations`
                            : ""}
                        </div>
                        {it.enchantment_name && (
                          <div className="text-violet">
                            Enchantment: ✦ {it.enchantment_name}
                            {it.enchantment_bonuses &&
                            Object.keys(it.enchantment_bonuses).length > 0
                              ? ` (${Object.entries(it.enchantment_bonuses)
                                  .map(
                                    ([k, v]) =>
                                      `${k.replace(/_/g, " ")} +${
                                        v < 1 ? `${Math.round(v * 100)}%` : v
                                      }`
                                  )
                                  .join(" · ")})`
                              : ""}
                          </div>
                        )}
                        {Object.keys(it.functional_bonuses).length > 0 && (
                          <div className="text-emerald">
                            Bonuses:{" "}
                            {Object.entries(it.functional_bonuses)
                              .map(
                                ([k, v]) =>
                                  `${k.replace(/_/g, " ")} +${
                                    v < 1 ? `${Math.round(v * 100)}%` : v
                                  }`
                              )
                              .join(" · ")}
                          </div>
                        )}
                        {it.provenance.slice(0, 4).map((p, idx) => (
                          <div key={idx} className="civic-mini-log-row">
                            <span className="text-cyan">T{p.tick}</span>
                            <span>{p.event}</span>
                          </div>
                        ))}
                      </>
                    );
                  })()}
                </div>
              )}
            </div>

            {/* Recent Transactions */}
            {citizen.recent_transactions && citizen.recent_transactions.length > 0 && (
              <div className="sd-block">
                <div className="sd-block-head">
                  <span>RECENT LEDGER ({citizen.recent_transactions.length})</span>
                </div>
                <div className="civic-mini-log">
                  {citizen.recent_transactions.slice(0, 8).map((tx, idx) => (
                    <div key={idx} className="civic-mini-log-row">
                      <span className="mono-value text-cyan">T{tx.tick}</span>
                      <span
                        className={
                          tx.copper_delta >= 0
                            ? "text-emerald mono-value"
                            : "text-amber mono-value"
                        }
                      >
                        {tx.copper_delta >= 0 ? `+${tx.copper_delta}c` : `${tx.copper_delta}c`}
                      </span>
                      <span>{tx.summary}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === "bloodline" && (
          <div className="sd-panel">
            {/* Ancestry & Heritage Composition (when mixed) */}
            {citizen.progression.ancestry_composition &&
              Object.keys(citizen.progression.ancestry_composition).length > 1 && (
                <div className="sd-block">
                  <div className="sd-block-head">
                    <span>ANCESTRY &amp; HERITAGE</span>
                    {citizen.progression.heritage_label && (
                      <span className="mono-value text-gold">
                        {citizen.progression.heritage_label.toUpperCase()}
                      </span>
                    )}
                  </div>
                  <div className="affinity-chips mono-value">
                    {Object.entries(citizen.progression.ancestry_composition)
                      .sort((a, b) => b[1] - a[1])
                      .map(([spKey, share]) => (
                        <span key={spKey} className="affinity-chip top">
                          {(speciesMap[spKey]?.name ?? spKey).toUpperCase()}{" "}
                          {Math.round(share * 100)}%
                        </span>
                      ))}
                  </div>
                </div>
              )}

            {/* Family Members */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <Users size={11} className="text-violet" /> FAMILY LINEAGE ({family_members.length})
                </span>
                <button
                  type="button"
                  className="sd-link-btn mono-value"
                  onClick={() => onOpenFamilyTree(citizen.id)}
                >
                  Open Tree →
                </button>
              </div>
              {family_members.length > 0 ? (
                <div className="family-chips">
                  {family_members.map((fm) => (
                    <button
                      key={fm.id}
                      type="button"
                      className={`family-chip-btn mono-value ${fm.life_status}`}
                      onClick={() => onSelectCitizenId(fm.id)}
                    >
                      <span className="text-cyan">{fm.relation}:</span> {fm.name}
                      {fm.life_status === "deceased" ? " †" : ""}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="muted" style={{ fontSize: 11 }}>
                  No recorded family relatives yet.
                </div>
              )}
            </div>

            {/* Interpersonal Relationships */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>INTERPERSONAL BONDS ({relationships.length})</span>
              </div>
              {relationships.length > 0 ? (
                <div className="rel-list">
                  {relationships.slice(0, 12).map((r) => (
                    <button
                      key={r.other_id}
                      type="button"
                      className="rel-row"
                      onClick={() => onSelectCitizenId(r.other_id)}
                    >
                      <div className="rel-row-top">
                        <span>
                          {r.other_name}
                          {r.other_life_status === "deceased" ? " †" : ""}
                        </span>
                        {r.family_bond !== "none" && (
                          <span className="bond-tag mono-value">
                            {r.family_bond.replace("_", " ")}
                          </span>
                        )}
                      </div>
                      <div className="rel-metrics mono-value muted">
                        <span>FAM {Math.round(r.familiarity * 100)}</span>
                        <span>TRS {Math.round(r.trust * 100)}</span>
                        <span>FRD {Math.round(r.friendship * 100)}</span>
                        {r.affection > 0.05 && (
                          <span className="text-gold">AFF {Math.round(r.affection * 100)}</span>
                        )}
                        {r.rivalry > 0.1 && (
                          <span className="text-amber">RIV {Math.round(r.rivalry * 100)}</span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="muted" style={{ fontSize: 11 }}>
                  No close interpersonal bonds recorded yet.
                </div>
              )}
            </div>

            {/* Mentorship Lineage */}
            {mentorships.length > 0 && (
              <div className="sd-block">
                <div className="sd-block-head">
                  <span>MENTORSHIP LINEAGE ({mentorships.length})</span>
                </div>
                <div className="personal-events">
                  {mentorships.map((m, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className="rel-row"
                      onClick={() => onSelectCitizenId(m.other_id)}
                    >
                      <span className="mono-value text-gold">
                        {m.role === "mentor" ? "MENTOR →" : "STUDENT OF"} {m.other_name}
                      </span>
                      <span className="mono-value muted" style={{ fontSize: 10 }}>
                        {m.skill_name} · {m.sessions_count} sessions (T{m.started_tick})
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === "quests_history" && (
          <div className="sd-panel">
            {/* Adventurer & Combat Record */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <Swords size={11} className="text-gold" /> ADVENTURER &amp; COMBAT RECORD
                </span>
                {combat_rating > 0 && (
                  <span className="mono-value text-gold">CR {combat_rating.toFixed(1)}</span>
                )}
              </div>
              <div className="td-stat-grid mono-value">
                <div className="td-stat">
                  <span className="td-stat-k">Guild Rank</span>
                  <span className="td-stat-v text-cyan">
                    {citizen.adventurer_rank ?? "Unregistered"}
                  </span>
                </div>
                <div className="td-stat">
                  <span className="td-stat-k">Quests Done</span>
                  <span className="td-stat-v">{citizen.quests_completed ?? 0}</span>
                </div>
                <div className="td-stat">
                  <span className="td-stat-k">Monsters Slain</span>
                  <span className="td-stat-v text-emerald">{citizen.monsters_defeated ?? 0}</span>
                </div>
                <div className="td-stat">
                  <span className="td-stat-k">Active Party</span>
                  <span className="td-stat-v">{party_name ?? "Solo"}</span>
                </div>
              </div>
              {active_quest_title && (
                <div className="mono-value text-amber" style={{ fontSize: 11, marginTop: 6 }}>
                  ACTIVE QUEST: {active_quest_title}
                </div>
              )}
              {combat_records.length > 0 && (
                <div className="civic-mini-log" style={{ marginTop: 8 }}>
                  <div className="micro-label" style={{ marginBottom: 4 }}>
                    RECENT ENCOUNTERS ({combat_records.length})
                  </div>
                  {combat_records.slice(0, 6).map((cr) => (
                    <div key={cr.id} className="civic-mini-log-row">
                      <span className="mono-value text-gold">T{cr.tick}</span>
                      <span>
                        {cr.attacker_names.join(", ")} vs {cr.defender_name} — {cr.outcome}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Titles & Class History */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <Award size={11} className="text-gold" /> TITLES &amp; CLASS AWAKENINGS
                </span>
              </div>
              {citizen.titles_earned.length > 0 ? (
                <div className="title-badges">
                  {citizen.titles_earned.map((t) => (
                    <div key={t.title_id} className="title-chip" title={`${t.reason} (T${t.earned_tick})`}>
                      <span className="text-gold mono-value">[{t.name}]</span>
                      <span className="muted">
                        {" "}
                        {t.reason} (T{t.earned_tick})
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="muted" style={{ fontSize: 11 }}>
                  No titles earned yet.
                </div>
              )}
              {citizen.class_history.length > 0 && (
                <div className="class-history-list mono-value" style={{ marginTop: 6 }}>
                  {citizen.class_history.map((ch, idx) => (
                    <div key={idx} className="personal-event-row">
                      <span className="text-violet">T{String(ch.earned_tick).padStart(4, "0")}</span>
                      <span>
                        Awakened <strong>{ch.class_name}</strong> — {ch.reason}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Life Milestones */}
            {citizen.milestones.length > 0 && (
              <div className="sd-block">
                <div className="sd-block-head">
                  <span>LIFE MILESTONES ({citizen.milestones.length})</span>
                </div>
                <div className="personal-events">
                  {citizen.milestones.map((ev, i) => (
                    <div key={`${ev.tick}-${i}`} className="personal-event-row">
                      <span className="mono-value text-gold">
                        T{String(ev.tick).padStart(4, "0")}
                      </span>
                      <span>{ev.message}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Recent Activity */}
            <div className="sd-block">
              <div className="sd-block-head">
                <span>
                  <ScrollText size={11} className="text-cyan" /> RECENT ACTIVITY (
                  {citizen.recent_events.length})
                </span>
              </div>
              <div className="personal-events">
                {citizen.recent_events.map((ev, i) => (
                  <div key={`${ev.tick}-${i}`} className="personal-event-row">
                    <span className="mono-value text-cyan">
                      T{String(ev.tick).padStart(4, "0")}
                    </span>
                    <span>{ev.message}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Click-to-Enlarge Full-Body Character Artwork Lightbox */}
      {enlargedArtOpen && charArt && (
        <div
          className="modal-backdrop sd-lightbox-backdrop"
          onClick={() => setEnlargedArtOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label={`Full-body illustration of ${citizen.name}`}
        >
          <div className="modal-panel sd-lightbox-panel" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title-group">
                <SpeciesEmblem speciesId={citizen.species_id} color={spColor} size={18} />
                <h3>
                  {citizen.name}
                  {family_surname
                    ? ` · ${family_surname.startsWith("House ") ? family_surname : `House ${family_surname}`}`
                    : ""}
                </h3>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setEnlargedArtOpen(false)}
                aria-label="Close Enlarged Portrait"
              >
                <X size={16} />
              </button>
            </div>
            <div className="sd-lightbox-body">
              <img
                src={charArt.url}
                alt={`${citizen.name} — ${charArt.label}`}
                className={`sd-lightbox-img ${!isAlive ? "is-deceased" : ""}`}
              />
              <div className="sd-lightbox-caption mono-value">
                <span>
                  {citizen.progression.heritage_label
                    ? citizen.progression.heritage_label.toUpperCase()
                    : spName.toUpperCase()}
                </span>
                <span>·</span>
                <span className="text-gold">LV.{citizen.level} {citizen.class_designation.toUpperCase()}</span>
                <span>·</span>
                <span>PROFESSION: {citizen.occupation.toUpperCase()}</span>
                <span>·</span>
                <span>{formatAgeYears(citizen.age_days)}</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function NeedMini({ label, val, color }: { label: string; val: number; color: string }) {
  const pct = Math.max(0, Math.min(100, val * 100));
  return (
    <div className="need-mini">
      <div className="need-mini-top">
        <span>{label}</span>
        <span className="mono-value">{Math.round(pct)}%</span>
      </div>
      <div className="meter-track">
        <div className="meter-fill" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}
