/** Turns what the simulation remembers about a person into a short life story in plain words. Pure and read-only. */
import type { CitizenDetailResponse } from "../types/simulation";

export interface StoryLine {
  tick: number;
  /** Age in years when it happened; null before birth or when unknown. */
  age: number | null;
  text: string;
}

const YEAR = 360;

/** Age in whole years at a moment. The age of the dead stopped at their death. */
export function ageAt(ageDays: number, tick: number, now: number): number | null {
  const days = ageDays - (now - tick);
  return days < 0 ? null : Math.floor(days / YEAR);
}

const RULES: Array<[RegExp, (m: RegExpMatchArray) => string | null]> = [
  [/^Completed trade caravan to (.+?)\.?$/, (m) => `Led a caravan to ${m[1]}`],
  [/^Aborted caravan to (.+?) \(/, (m) => `Turned back on the road to ${m[1]}`],
  [/^Welcomed newborn child (.+?)\.?$/, (m) => `Had a child, ${m[1]}`],
  [/^Awakened class \[(.+?)\]/, (m) => `Became ${/^[AEIOU]/.test(m[1]) ? "an" : "a"} ${m[1]}`],
  [/^Awakened (\w+) discipline/, (m) => `Discovered a gift for ${m[1].toLowerCase()} magic`],
  [/^Awakened at sector/, () => "Was among the first people of this world"],
  [/^Earned title \[(.+?)\]/, (m) => `Earned the title ${m[1]}`],
  [/^(.+?) advanced from Rank \S+ to Rank (\S+) \((.+?)\)/, (m) => (/^(A|S)/.test(m[2]) ? `Reached ${m[3].toLowerCase()} level in ${m[1]}` : null)],
  [/^Acquired skill/, () => null],
  // Every fifth level is worth a mention.
  [/^Reached Level (\d+)/, (m) => (Number(m[1]) % 5 === 0 ? `Reached level ${m[1]}` : null)],
  [/^Born in Year/, () => null],
  [/^Born .*?to (.+?) at \(/, (m) => `Born to ${m[1]}`],
  [/^(.+?) and (.+?) formed a partnership/, (m) => `${m[1]} and ${m[2]} became partners`],
  [/^Entered (\w+)/, (m) => `Entered ${m[1].toLowerCase()}`],
];

export function plain(message: string): string | null {
  for (const [rule, say] of RULES) {
    const m = message.match(rule);
    if (m) return say(m);
  }
  return message.replace(/\s*\(Rank [^)]*\)/g, "").replace(/\.$/, "");
}

/** Newest first. The same thing done again and again becomes one line with a count. */
export function lifeStory(detail: CitizenDetailResponse, now: number): StoryLine[] {
  const c = detail.citizen;
  const end = c.death_tick ?? now;
  const raw = [
    ...c.milestones,
    ...c.recent_events,
    ...c.titles_earned.map((t) => ({ tick: t.earned_tick, message: `Earned title [${t.name}]` })),
    ...c.class_history.map((k) => ({ tick: k.earned_tick, message: `Awakened class [${k.class_name}]` })),
  ];
  const seen = new Set<string>();
  const lines: Array<{ tick: number; text: string }> = [];
  for (const e of raw) {
    const text = plain(e.message);
    const id = `${e.tick}|${text}`;
    if (text === null || seen.has(id)) continue;
    seen.add(id);
    lines.push({ tick: e.tick, text });
  }
  lines.sort((a, b) => b.tick - a.tick);
  const count = new Map<string, number>();
  for (const l of lines) count.set(l.text, (count.get(l.text) ?? 0) + 1);
  const told = new Set<string>();
  const story: StoryLine[] = [];
  if (c.life_status !== "alive" && c.death_tick !== null) {
    story.push({ tick: c.death_tick, age: Math.floor(c.age_days / YEAR), text: `Died${c.cause_of_death ? ` (${c.cause_of_death.replace(/_/g, " ").toLowerCase()})` : ""}` });
  }
  for (const l of lines) {
    if (told.has(l.text)) continue;
    told.add(l.text);
    const n = count.get(l.text)!;
    story.push({ tick: l.tick, age: ageAt(c.age_days, l.tick, end), text: n > 1 ? `${l.text}, ${n} times` : l.text });
  }
  return story;
}

/** Who to follow next when a life has ended: children first, then the partner, then brothers and sisters. */
export function nextToFollow(detail: CitizenDetailResponse): CitizenDetailResponse["family_members"] {
  const order = ["child", "partner", "sibling", "mother", "father"];
  const rank = (r: string) => {
    const i = order.indexOf(r.toLowerCase());
    return i < 0 ? order.length : i;
  };
  return detail.family_members.filter((f) => f.life_status === "alive").sort((a, b) => rank(a.relation) - rank(b.relation));
}
