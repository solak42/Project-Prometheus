/**
 * Project Prometheus v1.0.1 — Handcrafted Original Fantasy RPG Vector Glyphs
 * 100% original geometric & engraved inline SVG symbols (zero copyrighted assets,
 * zero external icon fonts or CDNs). Designed for aged-bronze, antique-gold,
 * brushed-silver, and restrained arcane accents.
 */

interface GlyphProps {
  size?: number;
  className?: string;
}

const baseProps = (size: number, className?: string) => ({
  width: size,
  height: size,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.55,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  className: className ? `fantasy-glyph ${className}` : "fantasy-glyph",
  "aria-hidden": true as const,
});

/* ---- Core Navigation & Observation Symbols (12) ---- */

/** World: Engraved armillary sphere & cardinal meridian */
export function WorldGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <circle cx="12" cy="12" r="8.5" />
      <ellipse cx="12" cy="12" rx="4.2" ry="8.5" />
      <path d="M3.8 12h16.4" />
      <path d="M5.5 7.5c2 1.1 4.2 1.6 6.5 1.6s4.5-.5 6.5-1.6" opacity="0.7" />
      <path d="M5.5 16.5c2-1.1 4.2-1.6 6.5-1.6s4.5.5 6.5 1.6" opacity="0.7" />
      <circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Character / Soul: Diamond soul crystal set in an engraved crest */
export function CharacterGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M12 2.5 18.5 9 12 21.5 5.5 9Z" />
      <path d="M12 6.2 15.2 9.4 12 16.8 8.8 9.4Z" opacity="0.6" />
      <circle cx="12" cy="9.5" r="1.3" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Skills: Crossed sword & quill over a diamond seal */
export function SkillsGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M5 19 18.5 5.5" />
      <path d="M15.5 5.5h3v3" />
      <path d="M7.5 13.5 10.5 16.5" />
      <path d="M19 19 12.5 12.5" />
      <path d="M5.5 5.5c2.2 0 4.5 1.2 5.8 3.2" opacity="0.75" />
      <circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Civilization: Turreted citadel crest with arched gate */
export function CivilizationGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M4 20h16" />
      <path d="M6 20V9h12v11" />
      <path d="M5 9V5.5h2.5V7.5h2.5V5.5h4V7.5h2.5V5.5H19V9" />
      <path d="M10 20v-4.5a2 2 0 0 1 4 0V20" />
      <path d="M12 2.5v2" opacity="0.75" />
    </svg>
  );
}

/** Economy: Balanced merchant scales with coin emblem */
export function EconomyGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M12 4v16" />
      <path d="M7 20h10" />
      <path d="M5 8h14" />
      <path d="M5 8 3 13.5h4L5 8Z" />
      <path d="M19 8 17 13.5h4L19 8Z" />
      <circle cx="12" cy="4.2" r="1.4" />
    </svg>
  );
}

/** Arcana: Eight-pointed arcane star inside a runic ring */
export function ArcanaGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <circle cx="12" cy="12" r="8.5" opacity="0.65" />
      <path d="M12 3.5 14 10 20.5 12 14 14 12 20.5 10 14 3.5 12 10 10Z" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Legends: Laurel-framed heirloom crown & spearhead */
export function LegendsGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M4.5 16.5 6.5 8l4 3.5L12 5.5l1.5 6 4-3.5 2 8.5Z" />
      <path d="M5.5 19.5h13" />
      <circle cx="12" cy="4" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Bloodlines: Interlinked heraldic lineage tree */
export function BloodlinesGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <circle cx="12" cy="5.5" r="2.2" />
      <circle cx="6.5" cy="17.5" r="2.2" />
      <circle cx="17.5" cy="17.5" r="2.2" />
      <path d="M12 7.7v4.3" />
      <path d="M6.5 15.3V12h11v3.3" />
    </svg>
  );
}

/** Otherworld: Dimensional veil gate with twin astral chevrons */
export function OtherworldGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M6.5 20V9.5a5.5 5.5 0 0 1 11 0V20" />
      <path d="M4 20h16" />
      <path d="M12 7.5 14.5 12 12 16.5 9.5 12Z" />
      <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Chronicle: Bound parchment scroll with ribbon seal */
export function ChronicleGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M6.5 4h11a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-11" />
      <path d="M6.5 4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10" />
      <path d="M9.5 8.5h6" />
      <path d="M9.5 12h6" />
      <path d="M9.5 15.5h3.5" />
    </svg>
  );
}

/** Notifications: Engraved heraldic bell & chime seal */
export function NotificationsGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <path d="M12 3.5v1.5" />
      <path d="M6.5 15.5c1-1.4 1.5-3.2 1.5-5.2a4 4 0 0 1 8 0c0 2 .5 3.8 1.5 5.2H6.5Z" />
      <path d="M10 18.5a2 2 0 0 0 4 0" />
    </svg>
  );
}

/** Settings: Octagonal astrolabe gear dial */
export function SettingsGlyph({ size = 18, className }: GlyphProps) {
  return (
    <svg {...baseProps(size, className)}>
      <polygon points="9,3.5 15,3.5 20.5,9 20.5,15 15,20.5 9,20.5 3.5,15 3.5,9" />
      <circle cx="12" cy="12" r="3.2" />
      <path d="M12 6.5v2.3M12 15.2v2.3M6.5 12h2.3M15.2 12h2.3" opacity="0.7" />
    </svg>
  );
}

/* ---- Original Species Heraldic Emblems (6) ---- */

export function SpeciesEmblem({
  speciesId,
  color = "#d8b36a",
  size = 24,
}: {
  speciesId: string;
  color?: string;
  size?: number;
}) {
  const id = speciesId.toLowerCase();
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke={color}
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="species-emblem-svg"
    >
      {/* Subtle outer octagon frame */}
      <polygon
        points="8,2 16,2 22,8 22,16 16,22 8,22 2,16 2,8"
        strokeOpacity="0.45"
        fill="rgba(12, 16, 24, 0.72)"
      />
      {id === "human" && (
        <>
          <circle cx="12" cy="12" r="4.5" />
          <path d="M12 5.2v2.2M12 16.6v2.2M5.2 12h2.2M16.6 12h2.2" />
        </>
      )}
      {id === "elf" && (
        <>
          <path d="M12 5.5c3.5 2.5 5 6 5 9-2.8-.6-5-2.2-5-2.2s-2.2 1.6-5 2.2c0-3 1.5-6.5 5-9Z" />
          <path d="M12 5.5v12.5" opacity="0.75" />
        </>
      )}
      {id === "dwarf" && (
        <>
          <path d="M7.5 8.5h9v3l-2.5 2v4.5h-4v-4.5l-2.5-2Z" />
          <path d="M10 11h4" />
        </>
      )}
      {id === "beastfolk" && (
        <>
          <path d="M7 16.5 9.5 7.5M12 17.5V6.5M17 16.5 14.5 7.5" />
        </>
      )}
      {id === "dragonkin" && (
        <>
          <path d="M12 5 17 11 14.5 18 12 15.5 9.5 18 7 11Z" />
          <path d="M12 8.5v4.5" />
        </>
      )}
      {id === "demon" && (
        <>
          <path d="M6.5 7c0 3 2.2 5 5.5 5s5.5-2 5.5-5" />
          <path d="M12 12 15 17.5 12 16 9 17.5Z" />
        </>
      )}
      {!["human", "elf", "dwarf", "beastfolk", "dragonkin", "demon"].includes(id) && (
        <polygon points="12,6 17,12 12,18 7,12" />
      )}
    </svg>
  );
}

/* ---- Original Class / Archetype Emblem ---- */

export function ClassEmblem({
  classNameText,
  size = 15,
}: {
  classNameText: string;
  size?: number;
}) {
  const c = classNameText.toLowerCase();
  const isMage =
    c.includes("mage") ||
    c.includes("arc") ||
    c.includes("sage") ||
    c.includes("elem") ||
    c.includes("witch") ||
    c.includes("druid") ||
    c.includes("scholar");
  const isMartial =
    c.includes("knight") ||
    c.includes("blade") ||
    c.includes("guard") ||
    c.includes("warrior") ||
    c.includes("vanguard") ||
    c.includes("slayer") ||
    c.includes("hunter") ||
    c.includes("ranger") ||
    c.includes("champion");
  const isCraft =
    c.includes("smith") ||
    c.includes("artisan") ||
    c.includes("builder") ||
    c.includes("merchant") ||
    c.includes("alchem") ||
    c.includes("craft");

  if (isMage) return <ArcanaGlyph size={size} className="text-violet" />;
  if (isMartial) return <SkillsGlyph size={size} className="text-gold" />;
  if (isCraft) return <EconomyGlyph size={size} className="text-cyan" />;
  return <CharacterGlyph size={size} className="text-silver" />;
}

/* ---- Small Event Chronicle Glyphs ---- */

export function ChronicleCategoryGlyph({
  group,
  size = 12,
}: {
  group: string;
  size?: number;
}) {
  switch (group) {
    case "arcana":
      return <ArcanaGlyph size={size} className="text-violet" />;
    case "otherworld":
      return <OtherworldGlyph size={size} className="text-violet" />;
    case "legendary":
    case "dungeon":
      return <LegendsGlyph size={size} className="text-gold" />;
    case "combat":
    case "adventurers":
      return <SkillsGlyph size={size} className="text-amber" />;
    case "economy":
      return <EconomyGlyph size={size} className="text-gold" />;
    case "settlements":
    case "diplomacy":
      return <CivilizationGlyph size={size} className="text-cyan" />;
    case "population":
      return <BloodlinesGlyph size={size} className="text-emerald" />;
    case "rpg":
      return <CharacterGlyph size={size} className="text-cyan" />;
    default:
      return <ChronicleGlyph size={size} className="muted" />;
  }
}
