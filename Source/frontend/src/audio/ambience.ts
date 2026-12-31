/**
 * The sounds of the world, made on the spot with Web Audio: no recordings, no files, nothing from the internet.
 * What is heard depends on what the map is showing. Strictly for the ear; the simulation never knows.
 */

/** What the map is looking at. Shares and strengths run 0–1. */
export interface Surroundings {
  /** 1 with the camera on the ground, 0 with the whole world in view. */
  near: number;
  night: number;
  forest: number;
  water: number;
  cold: number;
  /** Inhabited buildings close by, as a share of a busy town. */
  town: number;
  /** Building sites and forges close by. */
  work: number;
  battle: number;
  rain: number;
  snow: number;
  wind: number;
  /** Goes up by one with every flash of lightning. */
  flashes: number;
  dawnOrDusk: boolean;
}

export type SoundGroup = "nature" | "weather" | "town" | "battle";
export const SOUND_GROUPS: SoundGroup[] = ["nature", "weather", "town", "battle"];
export type Volumes = Record<SoundGroup, number>;

/** Steady sounds (loudness) and single ones (how many a second). */
export interface Mix {
  steady: Record<"wind" | "rain" | "waves" | "crickets" | "voices", number>;
  often: Record<"bird" | "owl" | "hammer" | "saw" | "clash" | "shout", number>;
}

const clamp = (v: number) => Math.max(0, Math.min(1, v));

export function mixFor(s: Surroundings): Mix {
  const near = clamp(s.near);
  const close = near * near;
  const day = 1 - clamp(s.night);
  const calm = (1 - clamp(s.rain) * 0.85) * (1 - clamp(s.wind - 0.4) * 0.8);
  const life = calm * (1 - clamp(s.cold) * 0.8);
  return {
    steady: {
      // High above the land there is mostly wind.
      wind: 0.1 + 0.55 * clamp(s.wind) + 0.12 * (1 - near) + 0.12 * clamp(s.cold),
      rain: clamp(s.rain) * (0.35 + 0.65 * near),
      waves: clamp(s.water) * (0.15 + 0.85 * near),
      crickets: clamp(s.night - 0.4) * 1.6 * life * close * (1 - 0.7 * clamp(s.water)),
      voices: clamp(s.town) * close * (0.25 + 0.75 * day) * (1 - 0.5 * clamp(s.rain)),
    },
    often: {
      bird: day * life * near * (0.12 + 0.75 * clamp(s.forest)),
      owl: clamp(s.night - 0.5) * clamp(s.forest) * life * near * 0.12,
      hammer: clamp(s.work) * close * (0.15 + 0.85 * day) * 0.8,
      saw: clamp(s.work) * close * day * 0.16,
      clash: clamp(s.battle) * near * 3.2,
      shout: clamp(s.battle) * close * 0.55,
    },
  };
}

/** Reads "0.6,0.5,0.5,0.6" (the order of SOUND_GROUPS). Null means silence. */
export function parseVolumes(text: string | null): Volumes | null {
  if (!text || text === "off") return null;
  const v = text.split(",").map(Number);
  if (v.length !== SOUND_GROUPS.length || v.some((n) => !Number.isFinite(n))) return null;
  return Object.fromEntries(SOUND_GROUPS.map((g, i) => [g, clamp(v[i])])) as Volumes;
}

const between = (a: number, b: number) => a + Math.random() * (b - a);

export class Ambience {
  private ctx: AudioContext | null = null;
  private readonly groups = {} as Record<SoundGroup, GainNode>;
  private readonly steady = {} as Record<keyof Mix["steady"], GainNode>;
  private noise!: AudioBuffer;
  private volumes: Volumes | null = null;
  private mix: Mix | null = null;
  private flashes = -1;
  private bellAt = 0;
  private wasTwilight = false;
  private timer = 0;

  constructor() {
    window.addEventListener("pointerdown", this.wake);
    window.addEventListener("keydown", this.wake);
    document.addEventListener("visibilitychange", this.applyVolumes);
  }

  setVolumes(v: Volumes | null): void {
    this.volumes = v;
    this.applyVolumes();
  }

  /** Browsers only allow sound after the first click or key. */
  private readonly wake = () => {
    if (!this.volumes) return;
    if (!this.ctx) this.build();
    if (this.ctx?.state === "suspended") void this.ctx.resume().catch(() => undefined);
    this.applyVolumes();
  };

  private readonly applyVolumes = () => {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    for (const g of SOUND_GROUPS) this.groups[g].gain.setTargetAtTime(document.hidden ? 0 : (this.volumes?.[g] ?? 0), t, 0.15);
  };

  private build(): void {
    try {
      this.ctx = new AudioContext();
    } catch {
      return; // No sound card, no sounds.
    }
    const ctx = this.ctx;
    const out = ctx.createDynamicsCompressor();
    out.threshold.value = -12;
    out.ratio.value = 12;
    out.connect(ctx.destination);
    for (const g of SOUND_GROUPS) {
      this.groups[g] = ctx.createGain();
      this.groups[g].gain.value = 0;
      this.groups[g].connect(out);
    }
    // Pink noise: the raw material of wind, rain and surf. Its end is blended into its start.
    const len = ctx.sampleRate * 7;
    const seam = ctx.sampleRate;
    const raw = new Float32Array(len + seam);
    let [b0, b1, b2] = [0, 0, 0];
    for (let i = 0; i < raw.length; i += 1) {
      const w = Math.random() * 2 - 1;
      b0 = 0.99765 * b0 + w * 0.099046;
      b1 = 0.963 * b1 + w * 0.2965164;
      b2 = 0.57 * b2 + w * 1.0526913;
      raw[i] = (b0 + b1 + b2 + w * 0.1848) * 0.16;
    }
    this.noise = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = this.noise.getChannelData(0);
    for (let i = 0; i < len; i += 1) {
      const k = i < seam ? i / seam : 1;
      data[i] = raw[i] * Math.sqrt(k) + (i < seam ? raw[len + i] * Math.sqrt(1 - k) : 0);
    }

    const layer = (name: keyof Mix["steady"], group: SoundGroup, level: number): GainNode => {
      const on = ctx.createGain();
      on.gain.value = 0;
      const trim = ctx.createGain();
      trim.gain.value = level;
      trim.connect(on).connect(this.groups[group]);
      this.steady[name] = on;
      return trim;
    };
    const hiss = (type: BiquadFilterType, freq: number, q: number, rate: number, to: AudioNode): BiquadFilterNode => {
      const src = ctx.createBufferSource();
      src.buffer = this.noise;
      src.loop = true;
      src.playbackRate.value = rate;
      const f = ctx.createBiquadFilter();
      f.type = type;
      f.frequency.value = freq;
      f.Q.value = q;
      src.connect(f).connect(to);
      src.start(0, Math.random() * 6);
      return f;
    };
    const sway = (rate: number, depth: number, param: AudioParam) => {
      const o = ctx.createOscillator();
      o.frequency.value = rate;
      const g = ctx.createGain();
      g.gain.value = depth;
      o.connect(g).connect(param);
      o.start();
    };
    const wind = layer("wind", "weather", 0.65);
    sway(0.11, 170, hiss("bandpass", 420, 0.8, 0.8, wind).frequency);
    sway(0.07, 0.35, wind.gain);
    const whistle = ctx.createGain();
    whistle.gain.value = 0.35;
    whistle.connect(wind);
    sway(0.17, 220, hiss("bandpass", 1050, 6, 1, whistle).frequency);
    const rain = layer("rain", "weather", 0.5);
    hiss("highpass", 1400, 0.3, 1.25, rain);
    hiss("lowpass", 380, 0.4, 0.9, rain);
    const waves = layer("waves", "nature", 1);
    hiss("lowpass", 620, 0.5, 0.7, waves);
    sway(0.13, 0.5, waves.gain);
    sway(0.083, 0.28, waves.gain);

    // Two crickets that are never quite in step.
    const crickets = layer("crickets", "nature", 0.05);
    for (const [pitch, pulse, rest] of [[4350, 31, 1.35], [4720, 27, 0.9]]) {
      const o = ctx.createOscillator();
      o.frequency.value = pitch;
      const trill = ctx.createGain();
      trill.gain.value = 0;
      sway(pulse, 0.5, trill.gain);
      const phrase = ctx.createGain();
      phrase.gain.value = 0.45;
      sway(rest, 0.45, phrase.gain);
      o.connect(trill).connect(phrase).connect(crickets);
      o.start();
    }

    // A crowd is noise with the shape of vowels, coming and going.
    const voices = layer("voices", "town", 0.9);
    for (const [freq, rate] of [[330, 2.3], [560, 3.1], [820, 1.7], [1250, 3.7]]) {
      const one = ctx.createGain();
      one.gain.value = 0.5;
      sway(rate, 0.3, one.gain);
      sway(rate * 0.23, 0.2, one.gain);
      one.connect(voices);
      hiss("bandpass", freq, 5, 0.6 + rate * 0.12, one);
    }
    this.timer = window.setInterval(this.play, 250);
  }

  /** Call about twice a second with what the map shows now. */
  hear(s: Surroundings): void {
    this.mix = mixFor(s);
    const thunder = this.flashes >= 0 && s.flashes > this.flashes;
    this.flashes = s.flashes;
    if (!this.ctx || this.ctx.state !== "running") return;
    const now = this.ctx.currentTime;
    for (const [name, level] of Object.entries(this.mix.steady)) this.steady[name as keyof Mix["steady"]].gain.setTargetAtTime(level, now, 1.1);
    if (thunder) this.thunder(now + between(0.5, 2.2));
    // A town rings its bell at first and last light.
    if (s.dawnOrDusk && !this.wasTwilight && s.town > 0.35 && s.near > 0.35 && now > this.bellAt) {
      for (let i = 0; i < 3; i += 1) this.bell(now + 0.3 + i * 2.1, 0.13 * s.town * s.near);
      this.bellAt = now + 60;
    }
    this.wasTwilight = s.dawnOrDusk;
  }

  private readonly play = () => {
    if (!this.ctx || this.ctx.state !== "running" || document.hidden || !this.mix || !this.volumes) return;
    const now = this.ctx.currentTime;
    const o = this.mix.often;
    const due = (perSecond: number) => Math.random() < perSecond * 0.25;
    const at = () => now + Math.random() * 0.25;
    if (due(o.bird)) this.bird(at());
    if (due(o.owl)) this.owl(at());
    if (due(o.hammer)) this.hammer(at());
    if (due(o.saw)) this.saw(at());
    if (due(o.clash)) this.metal(at(), "battle", between(0.05, 0.13), between(1500, 3100), 0.28);
    if (due(o.shout)) this.shout(at());
  };

  private send(group: SoundGroup): AudioNode {
    const pan = this.ctx!.createStereoPanner();
    pan.pan.value = between(-0.7, 0.7);
    pan.connect(this.groups[group]);
    return pan;
  }

  private tone(to: AudioNode, at: number, type: OscillatorType, from: number, till: number, peak: number, attack: number, length: number): void {
    const ctx = this.ctx!;
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(from, at);
    o.frequency.exponentialRampToValueAtTime(till, at + length);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(peak, at + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, at + length);
    o.connect(g).connect(to);
    o.start(at);
    o.stop(at + length + 0.02);
  }

  private burst(to: AudioNode, at: number, type: BiquadFilterType, freq: number, q: number, peak: number, attack: number, length: number): BiquadFilterNode {
    const ctx = this.ctx!;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    src.loop = true;
    const f = ctx.createBiquadFilter();
    f.type = type;
    f.frequency.setValueAtTime(freq, at);
    f.Q.value = q;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(peak, at + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, at + length);
    src.connect(f).connect(g).connect(to);
    src.start(at, Math.random() * 5);
    src.stop(at + length + 0.05);
    return f;
  }

  private bird(at: number): void {
    const to = this.send("nature");
    const base = between(2300, 4300);
    const loud = between(0.012, 0.045);
    const kind = Math.random();
    const notes = Math.round(between(2, 6));
    for (let i = 0; i < notes; i += 1) {
      const t = at + i * (kind < 0.5 ? 0.13 : 0.21);
      if (kind < 0.35) this.tone(to, t, "sine", base * 1.25, base * 0.85, loud, 0.015, 0.09);
      else if (kind < 0.7) this.tone(to, t, "sine", base * (0.8 + 0.1 * (i % 3)), base * (0.95 + 0.12 * (i % 2)), loud, 0.03, 0.16);
      else this.tone(to, t, "triangle", base * (i % 2 ? 0.75 : 1), base * (i % 2 ? 0.72 : 1.04), loud * 0.8, 0.02, 0.18);
    }
  }

  private owl(at: number): void {
    const to = this.send("nature");
    [0, 0.42, 0.62].forEach((d, i) => this.tone(to, at + d, "sine", 395, i === 2 ? 330 : 372, 0.05, 0.05, i === 2 ? 0.6 : 0.2));
  }

  private metal(at: number, group: SoundGroup, loud: number, pitch: number, length: number): void {
    const to = this.send(group);
    for (const [k, v] of [[1, 1], [1.51, 0.6], [2.27, 0.4], [3.13, 0.2]]) this.tone(to, at, "triangle", pitch * k, pitch * k * 0.995, loud * v, 0.002, length * (1.3 - k * 0.2));
    this.burst(to, at, "highpass", 3000, 0.5, loud * 0.8, 0.001, 0.05);
  }

  private hammer(at: number): void {
    const iron = Math.random() < 0.55;
    const pitch = between(1050, 1350);
    const beat = between(0.42, 0.55);
    const to = iron ? null : this.send("town");
    for (let i = 0; i < Math.round(between(2, 5)); i += 1) {
      if (to) {
        this.burst(to, at + i * beat, "bandpass", 620, 2.5, 0.16, 0.002, 0.09);
        this.tone(to, at + i * beat, "sine", 210, 120, 0.09, 0.002, 0.08);
      } else this.metal(at + i * beat, "town", 0.03, pitch, 0.42);
    }
  }

  private saw(at: number): void {
    const to = this.send("town");
    for (let i = 0; i < 4; i += 1) this.burst(to, at + i * 0.42, "bandpass", i % 2 ? 1500 : 2100, 2, 0.045, 0.12, 0.36);
  }

  private shout(at: number): void {
    const f = this.burst(this.send("battle"), at, "bandpass", between(420, 620), 7, 0.24, 0.06, between(0.35, 0.8));
    f.frequency.linearRampToValueAtTime(between(650, 950), at + 0.15);
  }

  private bell(at: number, loud: number): void {
    const to = this.groups.town;
    for (const [k, v, l] of [[0.5, 0.5, 4], [1, 1, 3.4], [1.19, 0.5, 2.4], [1.5, 0.35, 2], [2, 0.4, 1.6], [2.74, 0.2, 0.9]]) this.tone(to, at, "sine", 392 * k, 391 * k, loud * v, 0.004, l);
  }

  private thunder(at: number): void {
    const to = this.groups.weather;
    this.burst(to, at, "lowpass", 900, 0.4, between(0.14, 0.3), 0.03, 0.7).frequency.exponentialRampToValueAtTime(120, at + 0.6);
    this.burst(to, at + 0.15, "lowpass", 150, 0.6, between(0.35, 0.6), 0.35, between(3, 5));
  }

  dispose(): void {
    window.removeEventListener("pointerdown", this.wake);
    window.removeEventListener("keydown", this.wake);
    document.removeEventListener("visibilitychange", this.applyVolumes);
    window.clearInterval(this.timer);
    void this.ctx?.close().catch(() => undefined);
    this.ctx = null;
  }
}
