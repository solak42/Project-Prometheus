import React from "react";

export const IMPERIAL_FRAME_ASSETS = {
  windowFrame: "/ui/imperial/frames/window-frame.png",
  portraitArch: "/ui/imperial/frames/portrait-arch.png",
  buttonFrame: "/ui/imperial/frames/button-frame.png",
  inventorySocket: "/ui/imperial/frames/inventory-socket.png",
  chronicleFrame: "/ui/imperial/frames/chronicle-frame.png",
  compassRose: "/ui/imperial/frames/compass-rose.png",
} as const;

/**
 * Reusable ornate metallic window frame wrapper (uses window-frame.png in Imperial Edition).
 * Keeps all child content interactive, keyboard-accessible, and cleanly layered.
 */
export const ImperialWindowFrame: React.FC<{
  className?: string;
  children: React.ReactNode;
}> = ({ className = "", children }) => (
  <div className={`imperial-window-frame ${className}`.trim()}>{children}</div>
);

/**
 * Reusable sculpted arched character portrait container (portrait-arch.png).
 * Positions the live SoulPortrait artwork directly behind the transparent arched cutout
 * and scales smoothly when the inspector column widens.
 */
export const ImperialPortraitArch: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = "" }) => (
  <div className={`imperial-portrait-arch-wrap ${className}`.trim()}>
    <div className="imperial-portrait-arch-inner">{children}</div>
    <img
      src={IMPERIAL_FRAME_ASSETS.portraitArch}
      alt=""
      aria-hidden="true"
      className="imperial-portrait-arch-overlay"
      draggable={false}
    />
  </div>
);

/**
 * Reusable recessed metallic equipment slot (inventory-socket.png).
 * Centers the item icon inside the sculpted obsidian-leather socket.
 */
export const ImperialInventorySocket: React.FC<{
  children: React.ReactNode;
  equipped?: boolean;
  rarityColor?: string;
}> = ({ children, equipped = false, rarityColor }) => (
  <span
    className={`imperial-inv-socket ${equipped ? "is-equipped" : ""}`}
    style={rarityColor ? { boxShadow: `0 0 0 1px ${rarityColor}88` } : undefined}
  >
    <img
      src={IMPERIAL_FRAME_ASSETS.inventorySocket}
      alt=""
      aria-hidden="true"
      className="imperial-inv-socket-bg"
      draggable={false}
    />
    <span className="imperial-inv-socket-icon">{children}</span>
  </span>
);

/**
 * Reusable decorative fantasy compass rose overlay (compass-rose.png).
 * Strictly decorative (pointer-events: none) and positioned clear of map controls.
 */
export const ImperialCompassRose: React.FC<{ className?: string }> = ({ className = "" }) => (
  <img
    src={IMPERIAL_FRAME_ASSETS.compassRose}
    alt=""
    aria-hidden="true"
    className={`imperial-compass-img ${className}`.trim()}
    draggable={false}
  />
);
