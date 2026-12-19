import type { ItemRarityType } from "../types/simulation";
import { RARITY_COLORS } from "../utils/mapColors";

interface ItemIconProps {
  icon: string;
  rarity: ItemRarityType;
  size?: number;
}

/**
 * Original locally rendered SVG RPG item icons (zero external images or CDNs).
 */
export function ItemIcon({ icon, rarity, size = 18 }: ItemIconProps) {
  const stroke = RARITY_COLORS[rarity] ?? "#94A3B8";

  const renderGlyph = () => {
    switch (icon) {
      case "axe":
        return (
          <>
            <path d="M5 19L15 9" stroke={stroke} strokeWidth="2" strokeLinecap="round" />
            <path
              d="M11 5C14 4 17 5 19 8C16 10 14 10 12 9L11 5Z"
              fill={`${stroke}33`}
              stroke={stroke}
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          </>
        );
      case "pickaxe":
        return (
          <>
            <path d="M5 19L14 10" stroke={stroke} strokeWidth="2" strokeLinecap="round" />
            <path
              d="M8 6C12 5 16 7 19 11L17 12C15 9 12 8 9 8L8 6Z"
              fill={`${stroke}33`}
              stroke={stroke}
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          </>
        );
      case "hoe":
        return (
          <>
            <path d="M5 19L15 9" stroke={stroke} strokeWidth="2" strokeLinecap="round" />
            <path
              d="M13 6L19 9L16 12L12 9Z"
              fill={`${stroke}33`}
              stroke={stroke}
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          </>
        );
      case "hammer":
        return (
          <>
            <path d="M6 19L13 12" stroke={stroke} strokeWidth="2" strokeLinecap="round" />
            <rect
              x="11"
              y="5"
              width="7"
              height="5"
              rx="1"
              transform="rotate(40 14.5 7.5)"
              fill={`${stroke}33`}
              stroke={stroke}
              strokeWidth="1.6"
            />
          </>
        );
      case "cloak":
      case "coat":
        return (
          <path
            d="M8 4L12 6L16 4L19 8L17 10V19H7V10L5 8L8 4Z"
            fill={`${stroke}33`}
            stroke={stroke}
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
        );
      case "boots":
        return (
          <path
            d="M7 5H12V13L17 14.5V18H7V5Z"
            fill={`${stroke}33`}
            stroke={stroke}
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
        );
      case "pack":
        return (
          <>
            <rect
              x="6"
              y="7"
              width="12"
              height="12"
              rx="2.5"
              fill={`${stroke}33`}
              stroke={stroke}
              strokeWidth="1.6"
            />
            <path d="M9 7V5.5C9 4.5 15 4.5 15 5.5V7" stroke={stroke} strokeWidth="1.6" />
            <path d="M6 12H18" stroke={stroke} strokeWidth="1.4" />
          </>
        );
      case "talisman":
        return (
          <>
            <polygon
              points="12,4 18,12 12,20 6,12"
              fill={`${stroke}33`}
              stroke={stroke}
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
            <circle cx="12" cy="12" r="2.2" fill={stroke} />
          </>
        );
      case "spear":
        return (
          <>
            <path d="M5 19L16 8" stroke={stroke} strokeWidth="1.8" strokeLinecap="round" />
            <polygon
              points="19,5 13,7 17,11"
              fill={`${stroke}44`}
              stroke={stroke}
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
          </>
        );
      case "sword":
        return (
          <>
            <path d="M6 18L9 15" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" />
            <path d="M7.5 12.5L11.5 16.5" stroke={stroke} strokeWidth="1.8" strokeLinecap="round" />
            <path
              d="M9.5 14.5L18.5 5.5L19 5L14.5 9.5"
              stroke={stroke}
              strokeWidth="2.1"
              strokeLinecap="round"
            />
          </>
        );
      case "shield":
        return (
          <path
            d="M12 4L18 6.5V12C18 15.8 15.3 18.4 12 20C8.7 18.4 6 15.8 6 12V6.5L12 4Z"
            fill={`${stroke}33`}
            stroke={stroke}
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
        );
      case "armor":
        return (
          <path
            d="M7 5L10 7H14L17 5L19 9L16 11V19H8V11L5 9L7 5Z"
            fill={`${stroke}33`}
            stroke={stroke}
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
        );
      default:
        return (
          <circle cx="12" cy="12" r="6" fill={`${stroke}33`} stroke={stroke} strokeWidth="1.6" />
        );
    }
  };

  return (
    <span
      className="item-icon-frame"
      style={{
        width: size + 8,
        height: size + 8,
        borderColor: `${stroke}88`,
        background: `${stroke}16`,
      }}
      aria-hidden="true"
    >
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none">
        {renderGlyph()}
      </svg>
    </span>
  );
}
