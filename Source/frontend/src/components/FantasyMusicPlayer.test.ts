import { describe, expect, it } from "vitest";
import {
  BARDS_SANCTUARY_URL,
  BUILTIN_TRACKS,
  DEFAULT_AUDIO_STATE,
  DEFAULT_TRACK_ID,
  ISEKAI_FANTASY_URL,
} from "./FantasyMusicPlayer";

describe("FantasyMusicPlayer soundtrack configuration", () => {
  it("sets Bard's Sanctuary as the default bundled offline track and includes Isekai Fantasy", () => {
    const defaultTrack = BUILTIN_TRACKS[DEFAULT_AUDIO_STATE.trackIndex];
    expect(defaultTrack).toBeDefined();
    expect(defaultTrack.id).toBe(DEFAULT_TRACK_ID);
    expect(defaultTrack.title).toBe("Bard's Sanctuary");
    expect(defaultTrack.kind).toBe("bundled");
    expect(defaultTrack.url).toBe(BARDS_SANCTUARY_URL);
    expect(defaultTrack.url).toBe("/audio/bard_ambient_loop.wav");

    const isekai = BUILTIN_TRACKS.find((t) => t.id === "isekai_fantasy");
    expect(isekai).toBeDefined();
    expect(isekai?.title).toBe("Isekai Fantasy");
    expect(isekai?.kind).toBe("bundled");
    expect(isekai?.url).toBe(ISEKAI_FANTASY_URL);
    expect(isekai?.url).toBe("/audio/fantasy_isekai_loop.wav");
  });

  it("keeps music disabled by default with seamless repeat enabled", () => {
    expect(DEFAULT_AUDIO_STATE.playing).toBe(false);
    expect(DEFAULT_AUDIO_STATE.repeat).toBe(true);
    expect(DEFAULT_AUDIO_STATE.muted).toBe(false);
    expect(DEFAULT_AUDIO_STATE.volume).toBeGreaterThan(0);
    expect(DEFAULT_AUDIO_STATE.volume).toBeLessThanOrEqual(1);
  });

  it("preserves all four synthesized ambience tracks as offline alternatives", () => {
    const synthTracks = BUILTIN_TRACKS.filter((t) => t.kind === "synth");
    expect(synthTracks).toHaveLength(4);
    expect(synthTracks.map((t) => t.id)).toEqual([
      "verdant_plains",
      "arcane_sanctum",
      "coastal_tides",
      "highland_citadel",
    ]);
    for (const track of BUILTIN_TRACKS) {
      if (track.url) {
        expect(track.url.startsWith("/")).toBe(true);
        expect(track.url).not.toMatch(/^https?:\/\//i);
      }
    }
  });
});
