import React, { useEffect, useRef, useState } from "react";
import { Music, Pause, Play, Repeat, SkipForward, Upload, Volume2, VolumeX } from "lucide-react";

export interface BuiltinTrack {
  id: string;
  title: string;
  kind: "bundled" | "synth";
  biome: "plains" | "forest" | "water" | "mountain";
  url?: string;
  notes?: number[]; // Hz for Web Audio synth tracks
}

interface LocalTrack {
  id: string;
  title: string;
  url: string;
  biome: string;
}

export const BARDS_SANCTUARY_URL = "/audio/bard_ambient_loop.wav";
export const ISEKAI_FANTASY_URL = "/audio/fantasy_isekai_loop.wav";
export const DEFAULT_TRACK_ID = "bards_sanctuary";

export const BUILTIN_TRACKS: BuiltinTrack[] = [
  {
    id: DEFAULT_TRACK_ID,
    title: "Bard's Sanctuary",
    kind: "bundled",
    biome: "plains",
    url: BARDS_SANCTUARY_URL,
  },
  {
    id: "isekai_fantasy",
    title: "Isekai Fantasy",
    kind: "bundled",
    biome: "forest",
    url: ISEKAI_FANTASY_URL,
  },
  {
    id: "verdant_plains",
    title: "Verdant Horizon (Synth)",
    kind: "synth",
    biome: "plains",
    notes: [220, 261.63, 329.63, 392.0, 440],
  },
  {
    id: "arcane_sanctum",
    title: "Arcane Sanctum (Synth)",
    kind: "synth",
    biome: "forest",
    notes: [196, 246.94, 293.66, 369.99, 440],
  },
  {
    id: "coastal_tides",
    title: "Pelagic Tides (Synth)",
    kind: "synth",
    biome: "water",
    notes: [174.61, 220, 261.63, 329.63, 392],
  },
  {
    id: "highland_citadel",
    title: "Highland Citadel (Synth)",
    kind: "synth",
    biome: "mountain",
    notes: [146.83, 220, 261.63, 293.66, 329.63],
  },
];

export const DEFAULT_AUDIO_STATE = {
  playing: false,
  muted: false,
  volume: 0.35,
  repeat: true,
  biomeSync: false,
  trackIndex: 0,
} as const;

interface FantasyMusicPlayerProps {
  currentBiome?: string | null;
}

/**
 * Phase K (v1.1): 100% Offline, Opt-In Fantasy Music Player.
 * Off by default until the observer presses Play / enables Music.
 * Features the official bundled ambient soundtrack ("Bard's Sanctuary") with
 * gapless Web Audio looping (plus HTML5 Audio fallback), a Repeat toggle,
 * built-in Web Audio ambient synthesis alternatives, and local audio imports
 * (.mp3/.wav/.ogg/.flac).
 */
export const FantasyMusicPlayer: React.FC<FantasyMusicPlayerProps> = ({ currentBiome }) => {
  const [playing, setPlaying] = useState<boolean>(DEFAULT_AUDIO_STATE.playing);
  const [muted, setMuted] = useState<boolean>(DEFAULT_AUDIO_STATE.muted);
  const [volume, setVolume] = useState<number>(DEFAULT_AUDIO_STATE.volume);
  const [repeat, setRepeat] = useState<boolean>(DEFAULT_AUDIO_STATE.repeat);
  const [biomeSync, setBiomeSync] = useState<boolean>(DEFAULT_AUDIO_STATE.biomeSync);
  const [trackIndex, setTrackIndex] = useState<number>(DEFAULT_AUDIO_STATE.trackIndex);
  const [localTracks, setLocalTracks] = useState<LocalTrack[]>([]);
  const [open, setOpen] = useState(false);
  const [loadingTrack, setLoadingTrack] = useState(false);

  const audioCtxRef = useRef<AudioContext | null>(null);
  const synthGainRef = useRef<GainNode | null>(null);
  const fileGainRef = useRef<GainNode | null>(null);
  const bufferSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const decodedBuffersRef = useRef<Map<string, AudioBuffer>>(new Map());
  const timerRef = useRef<number | null>(null);
  const htmlAudioRef = useRef<HTMLAudioElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const repeatRef = useRef<boolean>(repeat);
  repeatRef.current = repeat;

  const allTracks: Array<{
    id: string;
    title: string;
    kind: "bundled" | "synth" | "local";
    biome: string;
    url?: string;
    notes?: number[];
  }> = [
    ...BUILTIN_TRACKS,
    ...localTracks.map((t) => ({ ...t, kind: "local" as const })),
  ];
  const safeIndex = trackIndex % Math.max(1, allTracks.length);
  const activeTrack = allTracks[safeIndex];

  // Optional biome-sync track switching when enabled
  useEffect(() => {
    if (!biomeSync || !currentBiome) return;
    const matchIdx = allTracks.findIndex((t) => t.biome === currentBiome);
    if (matchIdx >= 0 && matchIdx !== safeIndex) {
      setTrackIndex(matchIdx);
    }
  }, [biomeSync, currentBiome]);

  const stopActivePlayback = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (bufferSourceRef.current) {
      try {
        bufferSourceRef.current.onended = null;
        bufferSourceRef.current.stop();
        bufferSourceRef.current.disconnect();
      } catch {
        // Already stopped
      }
      bufferSourceRef.current = null;
    }
    if (htmlAudioRef.current) {
      htmlAudioRef.current.onended = null;
      htmlAudioRef.current.pause();
    }
  };

  // Start / stop playback on play state or track change
  useEffect(() => {
    let cancelled = false;
    stopActivePlayback();
    setLoadingTrack(false);

    if (!playing || !activeTrack) return;

    const effVol = muted ? 0 : volume;

    const startHtmlAudio = (url: string) => {
      const el = htmlAudioRef.current ?? new Audio();
      htmlAudioRef.current = el;
      if (el.src !== new URL(url, window.location.origin).href) {
        el.src = url;
      }
      el.loop = repeatRef.current;
      el.volume = effVol;
      el.onended = () => {
        if (!repeatRef.current) {
          setTrackIndex((i) => (i + 1) % Math.max(1, allTracks.length));
        }
      };
      el.play().catch(() => {
        if (!cancelled) setPlaying(false);
      });
    };

    if (activeTrack.kind === "local" && activeTrack.url) {
      startHtmlAudio(activeTrack.url);
      return () => {
        cancelled = true;
        stopActivePlayback();
      };
    }

    if (activeTrack.kind === "bundled" && activeTrack.url) {
      // Prefer Web Audio AudioBufferSourceNode for sample-accurate gapless WAV looping,
      // with automatic HTML5 <audio> fallback.
      const playBundledGapless = async (url: string) => {
        try {
          const Ctx =
            window.AudioContext ||
            (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
          if (!Ctx) {
            startHtmlAudio(url);
            return;
          }
          const ctx = audioCtxRef.current ?? new Ctx();
          audioCtxRef.current = ctx;
          if (ctx.state === "suspended") {
            await ctx.resume();
          }

          let buffer = decodedBuffersRef.current.get(url);
          if (!buffer) {
            setLoadingTrack(true);
            const resp = await fetch(url);
            if (!resp.ok) throw new Error(`Audio HTTP ${resp.status}`);
            const arrayBuf = await resp.arrayBuffer();
            buffer = await ctx.decodeAudioData(arrayBuf);
            decodedBuffersRef.current.set(url, buffer);
            if (!cancelled) setLoadingTrack(false);
          }

          if (cancelled) return;

          const gain = fileGainRef.current ?? ctx.createGain();
          if (!fileGainRef.current) {
            gain.connect(ctx.destination);
            fileGainRef.current = gain;
          }
          gain.gain.value = muted ? 0 : volume;

          const source = ctx.createBufferSource();
          source.buffer = buffer;
          source.loop = repeatRef.current;
          source.connect(gain);
          source.onended = () => {
            if (!cancelled && !repeatRef.current && bufferSourceRef.current === source) {
              setTrackIndex((i) => (i + 1) % Math.max(1, allTracks.length));
            }
          };
          bufferSourceRef.current = source;
          source.start(0);
        } catch {
          if (!cancelled) {
            setLoadingTrack(false);
            startHtmlAudio(url);
          }
        }
      };

      void playBundledGapless(activeTrack.url);
      return () => {
        cancelled = true;
        stopActivePlayback();
      };
    }

    // Built-in offline Web Audio ambient harp/pad synthesizer
    try {
      const Ctx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = audioCtxRef.current ?? new Ctx();
      audioCtxRef.current = ctx;
      if (ctx.state === "suspended") {
        ctx.resume().catch(() => {});
      }
      const master = synthGainRef.current ?? ctx.createGain();
      if (!synthGainRef.current) {
        master.connect(ctx.destination);
        synthGainRef.current = master;
      }
      master.gain.value = effVol * 0.18;

      const notes = activeTrack.notes ?? BUILTIN_TRACKS[1].notes ?? [220, 261.63, 329.63, 392.0, 440];
      let step = 0;

      const triggerNote = () => {
        if (!audioCtxRef.current || !synthGainRef.current) return;
        const now = audioCtxRef.current.currentTime;
        const osc = audioCtxRef.current.createOscillator();
        const env = audioCtxRef.current.createGain();
        const freq = notes[step % notes.length];
        step += 1;
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now);
        env.gain.setValueAtTime(0.0001, now);
        env.gain.exponentialRampToValueAtTime(0.6, now + 0.45);
        env.gain.exponentialRampToValueAtTime(0.0001, now + 2.6);
        osc.connect(env);
        env.connect(synthGainRef.current);
        osc.start(now);
        osc.stop(now + 2.7);
      };

      triggerNote();
      timerRef.current = window.setInterval(triggerNote, 2400);
    } catch {
      setPlaying(false);
    }

    return () => {
      cancelled = true;
      stopActivePlayback();
    };
  }, [playing, safeIndex, activeTrack?.id, localTracks.length]);

  // Live volume & mute updates without interrupting playback
  useEffect(() => {
    const effVol = muted ? 0 : volume;
    if (synthGainRef.current) synthGainRef.current.gain.value = effVol * 0.18;
    if (fileGainRef.current) fileGainRef.current.gain.value = effVol;
    if (htmlAudioRef.current) htmlAudioRef.current.volume = effVol;
  }, [volume, muted]);

  // Live repeat toggle update without interrupting playback
  useEffect(() => {
    if (bufferSourceRef.current) bufferSourceRef.current.loop = repeat;
    if (htmlAudioRef.current) htmlAudioRef.current.loop = repeat;
  }, [repeat]);

  const handleImportLocal = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    const added: LocalTrack[] = [];
    for (let i = 0; i < files.length; i += 1) {
      const f = files[i];
      added.push({
        id: `local-${Date.now()}-${i}`,
        title: f.name.replace(/\.[^/.]+$/, ""),
        url: URL.createObjectURL(f),
        biome: currentBiome || "plains",
      });
    }
    setLocalTracks((prev) => [...prev, ...added]);
    setTrackIndex(BUILTIN_TRACKS.length + localTracks.length);
    e.target.value = "";
  };

  return (
    <div style={{ position: "relative", display: "inline-flex", alignItems: "center", gap: 4 }}>
      <button
        type="button"
        className={`btn btn-xs ${playing ? "btn-cyan" : "btn-subtle"}`}
        onClick={() => setOpen((v) => !v)}
        title="Optional Offline Fantasy Music (Off by Default)"
      >
        <Music size={11} />
        <span>{playing ? "Audio On" : "Audio Off"}</span>
      </button>

      {open && (
        <div
          style={{
            position: "fixed",
            bottom: 42,
            right: 18,
            width: 320,
            zIndex: 80,
            background: "var(--bg-panel)",
            border: "1px solid var(--border-strong)",
            borderRadius: 8,
            padding: 10,
            boxShadow: "0 10px 28px rgba(0,0,0,0.55)",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <span className="micro-label">OFFLINE FANTASY AUDIO</span>
            <button type="button" className="btn btn-xs btn-subtle" onClick={() => setOpen(false)}>
              Close
            </button>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 8 }}>
            <select
              className="input-select"
              aria-label="Select Soundtrack"
              value={safeIndex}
              onChange={(e) => setTrackIndex(Number(e.target.value))}
              style={{ flex: 1, fontSize: 11, padding: "4px 6px" }}
            >
              {allTracks.map((t, idx) => (
                <option key={t.id} value={idx}>
                  {t.title}
                </option>
              ))}
            </select>
            {loadingTrack && (
              <span className="micro-label" style={{ color: "var(--accent-cyan)" }}>
                Loading…
              </span>
            )}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 8 }}>
            <button
              type="button"
              className="btn btn-xs btn-cyan"
              onClick={() => setPlaying((p) => !p)}
              aria-label={playing ? "Pause Audio" : "Play Audio"}
              title={playing ? "Pause Music" : "Play Music"}
            >
              {playing ? <Pause size={12} /> : <Play size={12} />}
            </button>
            <button
              type="button"
              className="btn btn-xs btn-subtle"
              onClick={() => setTrackIndex((i) => (i + 1) % allTracks.length)}
              aria-label="Next Track"
              title="Next Track"
            >
              <SkipForward size={12} />
            </button>
            <button
              type="button"
              className={`btn btn-xs ${repeat ? "btn-cyan" : "btn-subtle"}`}
              onClick={() => setRepeat((r) => !r)}
              aria-label={repeat ? "Disable Repeat" : "Enable Repeat"}
              aria-pressed={repeat}
              title={repeat ? "Repeat: ON (Seamless Loop)" : "Repeat: OFF (Advance to Next)"}
            >
              <Repeat size={12} />
            </button>
            <button
              type="button"
              className="btn btn-xs btn-subtle"
              onClick={() => setMuted((m) => !m)}
              aria-label={muted ? "Unmute" : "Mute"}
              title={muted ? "Unmute" : "Mute"}
            >
              {muted ? <VolumeX size={12} /> : <Volume2 size={12} />}
            </button>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              style={{ flex: 1 }}
              aria-label="Music Volume"
            />
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
            <label className="civic-toggle-label" style={{ fontSize: 10.5 }}>
              <input
                type="checkbox"
                checked={biomeSync}
                onChange={(e) => setBiomeSync(e.target.checked)}
              />
              <span>Biome Playlist Sync</span>
            </label>
            <button
              type="button"
              className="btn btn-xs btn-subtle"
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={11} /> Import Local
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="audio/*"
              multiple
              style={{ display: "none" }}
              onChange={handleImportLocal}
            />
          </div>
        </div>
      )}
    </div>
  );
};
