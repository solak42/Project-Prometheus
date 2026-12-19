import { describe, expect, it } from "vitest";
import { IMPERIAL_FRAME_ASSETS } from "./ImperialFrames";

describe("Imperial Frame Kit offline assets", () => {
  it("registers all 6 illustrated RGBA PNG assets under /ui/imperial/frames/", () => {
    const entries = Object.entries(IMPERIAL_FRAME_ASSETS);
    expect(entries).toHaveLength(6);
    for (const [, path] of entries) {
      expect(path.startsWith("/ui/imperial/frames/")).toBe(true);
      expect(path.endsWith(".png")).toBe(true);
      expect(path).not.toMatch(/^https?:\/\//i);
    }
  });
});
