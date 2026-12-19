import React, { useMemo } from "react";
import type { CitizenData } from "../types/simulation";

interface SoulPortraitProps {
  citizen: CitizenData;
  size?: number;
  className?: string;
  frameless?: boolean;
}

export type ProfessionArchetype =
  | "farmer"
  | "merchant"
  | "builder"
  | "mage"
  | "scholar"
  | "adventurer"
  | "gatherer";

/** Deterministic 32-bit FNV-1a hash so every soul keeps the exact same portrait across saves/reloads. */
function hashString(input: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

function seededPick<T>(items: readonly T[], seed: number, salt: number): T {
  const idx = hashString(`${seed}:${salt}`) % items.length;
  return items[idx];
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  const n = parseInt(clean, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function blendHex(a: string, b: string, weightB: number): string {
  const w = Math.max(0, Math.min(1, weightB));
  const [r1, g1, b1] = hexToRgb(a);
  const [r2, g2, b2] = hexToRgb(b);
  const r = Math.round(r1 * (1 - w) + r2 * w);
  const g = Math.round(g1 * (1 - w) + g2 * w);
  const bl = Math.round(b1 * (1 - w) + b2 * w);
  return `#${((1 << 24) | (r << 16) | (g << 8) | bl).toString(16).slice(1)}`;
}

const SPECIES_SKIN: Record<string, readonly string[]> = {
  human: ["#E8C3A5", "#D7A480", "#BA815C", "#8F5C3F", "#F0D2BA"],
  elf: ["#F2DFCE", "#EBD2BE", "#E3C9B4", "#D8BCA8"],
  dwarf: ["#DFAF8E", "#CE9977", "#C48D6B", "#E6BFA2"],
  beastfolk: ["#D6A77A", "#C48F60", "#B57E52", "#E0B992", "#9E6D47"],
  dragonkin: ["#8E5B52", "#5D7A72", "#6F6486", "#9E7854", "#556E84"],
  demon: ["#9C7A8E", "#7B6B8C", "#B08A92", "#6C5B7B", "#B89CA8"],
  mermaid: ["#A8D5D8", "#94C8D4", "#B8DDE0", "#89BCC8"],
  siren: ["#A9B8DC", "#9BA7D4", "#BCAFD8", "#8EA4CE"],
};

const SPECIES_HAIR: Record<string, readonly string[]> = {
  human: ["#2E211B", "#5A3A28", "#8C5E3C", "#B98D52", "#3B3230", "#733528"],
  elf: ["#E8D9B5", "#C7D8E0", "#A68C69", "#D7C29E", "#5A6E5C", "#E0C5A8"],
  dwarf: ["#7C3E24", "#4A2C1D", "#9B5B2C", "#362B28", "#B37A42"],
  beastfolk: ["#6B442A", "#9C6639", "#3E2A1E", "#C49562", "#543B2B"],
  dragonkin: ["#2B2326", "#6A2B2B", "#263B3A", "#4C324F", "#8A6230"],
  demon: ["#241B2B", "#4F223A", "#D7CEDE", "#332642", "#6E2336"],
  mermaid: ["#2F7B88", "#48A6A7", "#1F4F66", "#79C5C2"],
  siren: ["#3C3A7A", "#6A4E9C", "#2A4C7D", "#9A7EC8"],
};

const SPECIES_EYES: Record<string, readonly string[]> = {
  human: ["#4A6B82", "#5C4736", "#4B7355", "#6B5842"],
  elf: ["#5EEAD4", "#93C5FD", "#A7F3D0", "#C4B5FD"],
  dwarf: ["#D97706", "#785334", "#64748B", "#B45309"],
  beastfolk: ["#F59E0B", "#34D399", "#D97706", "#EAB308"],
  dragonkin: ["#F59E0B", "#EF4444", "#22D3EE", "#FB923C"],
  demon: ["#C084FC", "#F43F5E", "#FBBF24", "#A78BFA"],
  mermaid: ["#38BDF8", "#2DD4BF", "#67E8F9"],
  siren: ["#A78BFA", "#60A5FA", "#E879F9"],
};

const PROFESSION_PALETTE: Record<
  ProfessionArchetype,
  { primary: string; trim: string; bgGlow: string; label: string }
> = {
  farmer: { primary: "#5D6B3C", trim: "#D4A359", bgGlow: "#364526", label: "Farmer" },
  merchant: { primary: "#6D2E46", trim: "#E5B95C", bgGlow: "#3E1F2E", label: "Merchant" },
  builder: { primary: "#6B4E37", trim: "#C78D52", bgGlow: "#3D2D21", label: "Builder" },
  mage: { primary: "#392B63", trim: "#A78BFA", bgGlow: "#251E46", label: "Mage" },
  scholar: { primary: "#26465B", trim: "#67E8F9", bgGlow: "#193041", label: "Scholar" },
  adventurer: { primary: "#3F4856", trim: "#D9A44E", bgGlow: "#252C38", label: "Adventurer" },
  gatherer: { primary: "#2D5242", trim: "#84B59F", bgGlow: "#1C362C", label: "Gatherer" },
};

export function inferProfessionArchetype(citizen: CitizenData): ProfessionArchetype {
  const cls = `${citizen.class_designation || ""} ${citizen.occupation || ""}`.toLowerCase();
  const act = (citizen.current_action || "").toLowerCase();

  if (
    citizen.adventurer_rank ||
    cls.includes("knight") ||
    cls.includes("warrior") ||
    cls.includes("ranger") ||
    cls.includes("vanguard") ||
    cls.includes("blade") ||
    cls.includes("hunter") ||
    cls.includes("adventur")
  ) {
    return "adventurer";
  }
  if (
    citizen.magical_awakened ||
    cls.includes("mage") ||
    cls.includes("arcan") ||
    cls.includes("spell") ||
    cls.includes("enchanter") ||
    cls.includes("alchem")
  ) {
    return "mage";
  }
  if (cls.includes("merchant") || cls.includes("trader") || act.includes("trade") || act.includes("market")) {
    return "merchant";
  }
  if (cls.includes("scholar") || cls.includes("scribe") || cls.includes("sage") || act.includes("research")) {
    return "scholar";
  }
  if (
    cls.includes("smith") ||
    cls.includes("builder") ||
    cls.includes("mason") ||
    cls.includes("carpenter") ||
    cls.includes("craft") ||
    act.includes("build") ||
    act.includes("craft")
  ) {
    return "builder";
  }
  if (cls.includes("farm") || cls.includes("agr") || act.includes("farm") || act.includes("harvest")) {
    return "farmer";
  }

  // Fallback to highest earned skill category
  const topSkill = [...(citizen.skills ?? [])].sort((a, b) => b.xp - a.xp)[0];
  if (topSkill) {
    const sid = topSkill.skill_id.toLowerCase();
    if (sid.includes("magic") || sid.includes("mana") || sid.includes("arcane") || sid.includes("enchant")) return "mage";
    if (sid.includes("sword") || sid.includes("bow") || sid.includes("combat") || sid.includes("tactic")) return "adventurer";
    if (sid.includes("trade") || sid.includes("commerce") || sid.includes("bargain")) return "merchant";
    if (sid.includes("farm") || sid.includes("agri")) return "farmer";
    if (sid.includes("build") || sid.includes("smith") || sid.includes("craft") || sid.includes("mining")) return "builder";
    if (sid.includes("scholar") || sid.includes("lore") || sid.includes("research") || sid.includes("teach")) return "scholar";
  }
  return "gatherer";
}

export const SoulPortrait: React.FC<SoulPortraitProps> = ({
  citizen,
  size = 76,
  className = "",
  frameless = false,
}) => {
  const spec = useMemo(() => {
    const seed = hashString(`${citizen.id}:${citizen.species_id}`);
    const primarySp = citizen.species_id;
    const ancestry = citizen.progression.ancestry_composition ?? { [primarySp]: 1.0 };
    const sortedAnc = Object.entries(ancestry)
      .filter(([, w]) => w > 0.05)
      .sort((a, b) => b[1] - a[1]);
    const secondarySp = sortedAnc.length > 1 ? sortedAnc[1][0] : null;
    const secondaryWeight = sortedAnc.length > 1 ? sortedAnc[1][1] : 0;

    const baseSkin = seededPick(SPECIES_SKIN[primarySp] ?? SPECIES_SKIN.human, seed, 1);
    const skin =
      secondarySp && SPECIES_SKIN[secondarySp]
        ? blendHex(
            baseSkin,
            seededPick(SPECIES_SKIN[secondarySp], seed, 2),
            Math.min(0.48, secondaryWeight)
          )
        : baseSkin;

    const rawHair = seededPick(SPECIES_HAIR[primarySp] ?? SPECIES_HAIR.human, seed, 3);
    const isElder = citizen.life_stage === "elderhood";
    const isChild = citizen.life_stage === "infancy" || citizen.life_stage === "childhood";
    const hair = isElder ? blendHex(rawHair, "#D9DEE5", 0.72) : rawHair;

    const eyeBase = seededPick(SPECIES_EYES[primarySp] ?? SPECIES_EYES.human, seed, 4);
    const eyeColor = citizen.magical_awakened ? blendHex(eyeBase, "#A78BFA", 0.35) : eyeBase;
    const hairStyle = hashString(`${seed}:hairstyle`) % 4;
    const hasBeard =
      !isChild &&
      (primarySp === "dwarf" ||
        secondarySp === "dwarf" ||
        ((primarySp === "human" || primarySp === "elf") && (seed & 7) === 0 && !isChild));

    const speciesSet = new Set([primarySp, ...(secondarySp ? [secondarySp] : [])]);
    const profession = inferProfessionArchetype(citizen);
    const palette = PROFESSION_PALETTE[profession];

    return {
      seed,
      primarySp,
      secondarySp,
      speciesSet,
      skin,
      skinShade: blendHex(skin, "#2A1E1B", 0.24),
      hair,
      hairHighlight: blendHex(hair, "#FFFFFF", 0.22),
      eyeColor,
      hairStyle,
      hasBeard,
      isElder,
      isChild,
      profession,
      palette,
      isDeceased: citizen.life_status !== "alive",
      isOtherworlder: Boolean(citizen.origin_kind && citizen.origin_kind !== "native"),
      gradId: `sp-bg-${seed}`,
    };
  }, [citizen]);

  const headScale = spec.isChild ? 0.92 : 1.0;
  const headYOffset = spec.isChild ? 4 : 0;

  return (
    <div
      className={`soul-portrait-frame ${spec.isDeceased ? "soul-portrait-deceased" : ""} ${className}`}
      style={{ width: size, height: size }}
      title={`${citizen.name} • ${spec.palette.label}${spec.secondarySp ? " • Mixed Heritage" : ""}`}
    >
      <svg
        viewBox="0 0 96 108"
        width={size}
        height={Math.round(size * 1.125)}
        role="img"
        aria-label={`Portrait of ${citizen.name}, ${spec.palette.label}`}
      >
        <defs>
          <radialGradient id={spec.gradId} cx="50%" cy="38%" r="64%">
            <stop offset="0%" stopColor={spec.palette.bgGlow} />
            <stop offset="100%" stopColor="#0E0B09" />
          </radialGradient>
          <linearGradient id={`${spec.gradId}-gold`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#F7E3A4" />
            <stop offset="40%" stopColor="#C89B49" />
            <stop offset="75%" stopColor="#7A5722" />
            <stop offset="100%" stopColor="#E6C272" />
          </linearGradient>
          <linearGradient id={`${spec.gradId}-silver`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#DCE2EC" />
            <stop offset="50%" stopColor="#7C8594" />
            <stop offset="100%" stopColor="#B8C2D0" />
          </linearGradient>
          <clipPath id={`${spec.gradId}-arch`}>
            <path d="M9 94 L9 44 C9 20, 26 12, 48 12 C70 12, 87 20, 87 44 L87 94 Z" />
          </clipPath>
        </defs>

        {/* Outer sculpted dark iron & bronze backing plate (omitted when wrapped in portrait-arch.png) */}
        {!frameless && (
          <rect
            x="1.5"
            y="3"
            width="93"
            height="103"
            rx="8"
            fill="#120E0B"
            stroke={spec.isDeceased ? "#64748B" : `url(#${spec.gradId}-gold)`}
            strokeWidth="2.1"
          />
        )}

        {/* Arched portrait interior */}
        <g clipPath={frameless ? undefined : `url(#${spec.gradId}-arch)`}>
          <rect x="0" y="0" width="96" height="108" fill={`url(#${spec.gradId})`} />

          {/* Subtle Otherworlder astral veil ring */}
          {spec.isOtherworlder && (
            <circle
              cx="48"
              cy="46"
              r="34"
              fill="none"
              stroke="#67E8F9"
              strokeOpacity="0.4"
              strokeWidth="1.2"
              strokeDasharray="3 3"
            />
          )}

          {/* Subtle magical aura for awakened mages */}
          {citizen.magical_awakened && (
            <circle cx="48" cy="46" r="30" fill="#A78BFA" fillOpacity="0.14" />
          )}

          {/* Back hair layer for long / flowing styles */}
          {(spec.hairStyle === 1 || spec.hairStyle === 2) && (
            <path
              d="M27 38 C24 55, 25 72, 31 82 L65 82 C71 72, 72 55, 69 38 C66 23, 30 23, 27 38 Z"
              fill={spec.hair}
            />
          )}

          {/* Shoulders & Profession Attire */}
          <path
            d="M15 94 C17 73, 28 66, 48 66 C68 66, 79 73, 81 94 Z"
            fill={spec.palette.primary}
          />
          {/* Tunic collar / mantle trim */}
          <path
            d="M34 67 L48 79 L62 67 L58 65 L48 74 L38 65 Z"
            fill={spec.palette.trim}
          />

        {/* Profession-specific attire details */}
        {spec.profession === "adventurer" && (
          <g>
            <path d="M21 76 C25 70, 32 68, 37 70 L32 82 L19 84 Z" fill="#5B6472" stroke="#D9A44E" strokeWidth="1" />
            <path d="M75 76 C71 70, 64 68, 59 70 L64 82 L77 84 Z" fill="#5B6472" stroke="#D9A44E" strokeWidth="1" />
            <path d="M35 69 L60 92 L54 92 L31 71 Z" fill="#4A3525" />
          </g>
        )}
        {spec.profession === "mage" && (
          <g>
            <path d="M28 69 L36 62 L40 72 Z" fill="#4E3A85" stroke="#A78BFA" strokeWidth="0.9" />
            <path d="M68 69 L60 62 L56 72 Z" fill="#4E3A85" stroke="#A78BFA" strokeWidth="0.9" />
            <circle cx="48" cy="81" r="2.6" fill="#A78BFA" />
          </g>
        )}
        {spec.profession === "merchant" && (
          <g>
            <circle cx="48" cy="81" r="3.4" fill="#E5B95C" stroke="#7A5218" strokeWidth="0.9" />
            <path d="M26 73 Q48 85 70 73" fill="none" stroke="#E5B95C" strokeWidth="1.2" strokeOpacity="0.8" />
          </g>
        )}
        {spec.profession === "builder" && (
          <g>
            <rect x="36" y="74" width="4" height="18" fill="#4A3322" />
            <rect x="56" y="74" width="4" height="18" fill="#4A3322" />
            <rect x="34" y="81" width="28" height="11" fill="#593F2B" fillOpacity="0.85" />
          </g>
        )}
        {spec.profession === "scholar" && (
          <g>
            <path d="M36 68 L41 92 L46 92 L42 68 Z" fill="#1D3546" stroke="#67E8F9" strokeWidth="0.7" />
            <path d="M60 68 L55 92 L50 92 L54 68 Z" fill="#1D3546" stroke="#67E8F9" strokeWidth="0.7" />
          </g>
        )}
        {spec.profession === "farmer" && (
          <g>
            <path d="M48 79 L48 89 M48 82 L44 79 M48 82 L52 79 M48 85 L44 83 M48 85 L52 83" stroke="#E8C26A" strokeWidth="1.2" strokeLinecap="round" />
          </g>
        )}
        {spec.profession === "gatherer" && (
          <g>
            <path d="M22 76 C28 65, 36 64, 41 68 L36 78 Z" fill="#234134" />
            <path d="M74 76 C68 65, 60 64, 55 68 L60 78 Z" fill="#234134" />
            <ellipse cx="48" cy="80" rx="3.2" ry="2" fill="#84B59F" />
          </g>
        )}

        {/* Neck */}
        <rect x="42" y="56" width="12" height="14" rx="5" fill={spec.skinShade} />

        {/* Head group */}
        <g transform={`translate(48, ${44 + headYOffset}) scale(${headScale}) translate(-48, -44)`}>
          {/* Dragonkin / Demon Horns */}
          {spec.speciesSet.has("dragonkin") && (
            <g>
              <path d="M34 25 C28 16, 22 14, 19 10 C25 11, 32 13, 38 22 Z" fill="#52413C" stroke="#C8A27A" strokeWidth="0.8" />
              <path d="M62 25 C68 16, 74 14, 77 10 C71 11, 64 13, 58 22 Z" fill="#52413C" stroke="#C8A27A" strokeWidth="0.8" />
            </g>
          )}
          {spec.speciesSet.has("demon") && (
            <g>
              <path d="M35 25 C30 17, 29 10, 34 6 C34 12, 36 17, 40 22 Z" fill="#3A2236" stroke="#C084FC" strokeWidth="0.8" />
              <path d="M61 25 C66 17, 67 10, 62 6 C62 12, 60 17, 56 22 Z" fill="#3A2236" stroke="#C084FC" strokeWidth="0.8" />
            </g>
          )}

          {/* Beastfolk Animal Ears */}
          {spec.speciesSet.has("beastfolk") && (
            <g>
              <path d="M30 28 L25 11 L40 21 Z" fill={spec.hair} stroke={spec.skinShade} strokeWidth="0.8" />
              <path d="M31 24 L28 15 L36 21 Z" fill="#E3B199" fillOpacity="0.6" />
              <path d="M66 28 L71 11 L56 21 Z" fill={spec.hair} stroke={spec.skinShade} strokeWidth="0.8" />
              <path d="M65 24 L68 15 L60 21 Z" fill="#E3B199" fillOpacity="0.6" />
            </g>
          )}

          {/* Ears: Elven pointed, Aquatic finned, or standard */}
          {spec.speciesSet.has("elf") ? (
            <g>
              <path d="M31 41 L19 36 L30 47 Z" fill={spec.skin} stroke={spec.skinShade} strokeWidth="0.7" />
              <path d="M65 41 L77 36 L66 47 Z" fill={spec.skin} stroke={spec.skinShade} strokeWidth="0.7" />
            </g>
          ) : spec.speciesSet.has("mermaid") || spec.speciesSet.has("siren") ? (
            <g>
              <path d="M31 39 C22 36, 21 46, 30 49 Z" fill="#5EEAD4" fillOpacity="0.75" stroke="#67E8F9" strokeWidth="0.8" />
              <path d="M65 39 C74 36, 75 46, 66 49 Z" fill="#5EEAD4" fillOpacity="0.75" stroke="#67E8F9" strokeWidth="0.8" />
            </g>
          ) : (
            <g>
              <ellipse cx="31" cy="44" rx="3" ry="5" fill={spec.skin} />
              <ellipse cx="65" cy="44" rx="3" ry="5" fill={spec.skin} />
            </g>
          )}

          {/* Face oval */}
          <path
            d="M32 36 C32 23, 64 23, 64 36 C64 51, 57 61, 48 61 C39 61, 32 51, 32 36 Z"
            fill={spec.skin}
          />
          {/* Subtle chin shading */}
          <path
            d="M36 53 C41 60, 55 60, 60 53 C55 58, 41 58, 36 53 Z"
            fill={spec.skinShade}
            fillOpacity="0.45"
          />

          {/* Dragonkin cheek scale flecks */}
          {spec.speciesSet.has("dragonkin") && (
            <g fill={spec.skinShade} fillOpacity="0.55">
              <circle cx="36" cy="49" r="1.1" />
              <circle cx="39" cy="51" r="1.0" />
              <circle cx="60" cy="49" r="1.1" />
              <circle cx="57" cy="51" r="1.0" />
            </g>
          )}

          {/* Beastfolk subtle cheek stripes */}
          {spec.speciesSet.has("beastfolk") && (
            <g stroke={spec.skinShade} strokeWidth="1" strokeLinecap="round" strokeOpacity="0.6">
              <line x1="34" y1="47" x2="38" y2="48" />
              <line x1="62" y1="47" x2="58" y2="48" />
            </g>
          )}

          {/* Eyebrows */}
          <path d="M37 37 Q41 35 45 37" fill="none" stroke={spec.hair} strokeWidth="1.5" strokeLinecap="round" />
          <path d="M51 37 Q55 35 59 37" fill="none" stroke={spec.hair} strokeWidth="1.5" strokeLinecap="round" />

          {/* Eyes */}
          <ellipse cx="41" cy="42" rx="3.2" ry="2.2" fill="#F8FAFC" />
          <ellipse cx="55" cy="42" rx="3.2" ry="2.2" fill="#F8FAFC" />
          <circle cx="41" cy="42" r="1.8" fill={spec.eyeColor} />
          <circle cx="55" cy="42" r="1.8" fill={spec.eyeColor} />
          <circle cx="41.6" cy="41.3" r="0.6" fill="#FFFFFF" />
          <circle cx="55.6" cy="41.3" r="0.6" fill="#FFFFFF" />

          {/* Nose & Mouth */}
          <path d="M48 43 L47 48 L49 48" fill="none" stroke={spec.skinShade} strokeWidth="1" strokeLinecap="round" />
          <path d="M44 53 Q48 55 52 53" fill="none" stroke={spec.skinShade} strokeWidth="1.3" strokeLinecap="round" />

          {/* Dwarf / Elder beard */}
          {spec.hasBeard && (
            <path
              d="M34 49 C35 61, 41 68, 48 69 C55 68, 61 61, 62 49 C58 55, 53 57, 48 57 C43 57, 38 55, 34 49 Z"
              fill={spec.hair}
            />
          )}

          {/* Front hair crown */}
          {spec.hairStyle === 0 && (
            <path
              d="M30 37 C30 21, 66 21, 66 37 C61 29, 55 28, 48 29 C41 28, 35 29, 30 37 Z"
              fill={spec.hair}
            />
          )}
          {spec.hairStyle === 1 && (
            <path
              d="M29 40 C29 20, 67 20, 67 40 C62 30, 54 27, 47 30 C41 28, 34 32, 29 40 Z"
              fill={spec.hair}
            />
          )}
          {spec.hairStyle === 2 && (
            <path
              d="M30 38 C30 20, 66 20, 66 38 C60 32, 53 27, 48 26 C43 27, 36 32, 30 38 Z"
              fill={spec.hair}
            />
          )}
          {spec.hairStyle === 3 && (
            <path
              d="M31 35 C31 20, 65 20, 65 35 C58 27, 46 25, 31 35 Z"
              fill={spec.hair}
            />
          )}

          {/* Subtle hair sheen */}
          <path
            d="M38 25 Q48 22 58 25"
            fill="none"
            stroke={spec.hairHighlight}
            strokeWidth="1.2"
            strokeOpacity="0.45"
            strokeLinecap="round"
          />

          {/* Elven / Royal circlet accent */}
          {spec.primarySp === "elf" && (
            <path
              d="M34 30 Q48 33 62 30"
              fill="none"
              stroke="#E5B95C"
              strokeWidth="1.1"
              strokeOpacity="0.85"
            />
          )}
        </g>
        </g>

        {!frameless && (
          <>
            {/* Ornate arched metallic inner bezel */}
            <path
              d="M9 94 L9 44 C9 20, 26 12, 48 12 C70 12, 87 20, 87 44 L87 94 Z"
              fill="none"
              stroke={spec.isDeceased ? "#64748B" : `url(#${spec.gradId}-silver)`}
              strokeWidth="2.1"
            />
            <path
              d="M11.5 92 L11.5 44 C11.5 22.5, 27.5 14.5, 48 14.5 C68.5 14.5, 84.5 22.5, 84.5 44 L84.5 92 Z"
              fill="none"
              stroke={spec.isDeceased ? "#475569" : `url(#${spec.gradId}-gold)`}
              strokeWidth="0.9"
              strokeOpacity="0.82"
            />

            {/* Sculpted metallic winged crown crest at arch apex */}
            <path
              d="M16 18 C24 10, 34 8, 43 10 L48 5 L53 10 C62 8, 72 10, 80 18 C71 14, 61 13, 53 15 L48 18 L43 15 C35 13, 25 14, 16 18 Z"
              fill={spec.isDeceased ? "#475569" : `url(#${spec.gradId}-gold)`}
              stroke="#4E3512"
              strokeWidth="0.8"
            />
            {/* Central apex medallion jewel */}
            <polygon
              points="48,3 54,10 48,16.5 42,10"
              fill="#1B1510"
              stroke={spec.isDeceased ? "#94A3B8" : "#F7E3A4"}
              strokeWidth="1.1"
            />
            <polygon
              points="48,6 51.5,10 48,13.8 44.5,10"
              fill={spec.isDeceased ? "#64748B" : spec.palette.trim}
            />

            {/* Lower corner heart (vitality) & shield (rank) RPG pips */}
            <g transform="translate(8,87)">
              <path d="M5 1.8 C4 0.3, 1.5 0.5, 1.5 2.5 C1.5 4.4, 5 6.8, 5 6.8 C5 6.8, 8.5 4.4, 8.5 2.5 C8.5 0.5, 6 0.3, 5 1.8 Z" fill={spec.isDeceased ? "#475569" : "#C83246"} stroke="#F0CF80" strokeWidth="0.6" />
            </g>
            <g transform="translate(78,87)">
              <path d="M5 0.8 L8.8 2.2 L8.3 5.4 L5 7.4 L1.7 5.4 L1.2 2.2 Z" fill={spec.isDeceased ? "#475569" : "#2D6A62"} stroke="#F0CF80" strokeWidth="0.6" />
            </g>

            {/* Bottom beveled bronze nameplate bar */}
            <rect
              x="18"
              y="94.5"
              width="60"
              height="9"
              rx="2.5"
              fill="#1E1712"
              stroke={spec.isDeceased ? "#64748B" : `url(#${spec.gradId}-gold)`}
              strokeWidth="1"
            />
            <text
              x="48"
              y="101.2"
              textAnchor="middle"
              fontFamily="Georgia, serif"
              fontSize="6.6"
              fontWeight="700"
              letterSpacing="0.8"
              fill={spec.isDeceased ? "#94A3B8" : "#F5DF9E"}
            >
              LV.{citizen.level} · {spec.palette.label.toUpperCase()}
            </text>
          </>
        )}
      </svg>
    </div>
  );
};
