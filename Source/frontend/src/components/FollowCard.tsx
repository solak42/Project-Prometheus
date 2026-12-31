import { useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp, Eye, Shuffle, X } from "lucide-react";
import { api } from "../api/client";
import type { CitizenDetailResponse } from "../types/simulation";
import { ACTION_LABELS, LIFE_STAGE_LABELS } from "../utils/mapColors";
import { resolveCharacterArtwork } from "../utils/characterArtwork";
import { lifeStory, nextToFollow } from "../utils/lifeStory";
import { SoulPortrait } from "./SoulPortrait";

interface FollowCardProps {
  citizenId: string;
  tick: number;
  onFollow: (citizenId: string) => void;
  onSomeoneElse: () => void;
  onStop: () => void;
}

const NEEDS = [["hunger", "Fed"], ["thirst", "Watered"], ["fatigue", "Rested"], ["safety", "Safe"]] as const;
const REFRESH_MS = 1500;

/** Sits on the map while the camera travels with someone: what they are doing, who they love and what they have lived through. */
export function FollowCard({ citizenId, tick, onFollow, onSomeoneElse, onStop }: FollowCardProps) {
  const [detail, setDetail] = useState<CitizenDetailResponse | null>(null);
  const [lost, setLost] = useState(false);
  const [folded, setFolded] = useState(false);
  const [whole, setWhole] = useState(false);

  useEffect(() => {
    setWhole(false);
  }, [citizenId]);

  // Days may pass many times a second; the card asks every second and a half, and only when a day has passed.
  const now = useRef(tick);
  now.current = tick;
  useEffect(() => {
    let gone = false;
    let asked = -1;
    const ask = () => {
      if (asked === now.current) return;
      asked = now.current;
      void api
        .getCitizenDetail(citizenId)
        .then((d) => {
          if (gone) return;
          setDetail(d);
          setLost(false);
        })
        .catch(() => !gone && setLost(true));
    };
    ask();
    const timer = window.setInterval(ask, REFRESH_MS);
    return () => {
      gone = true;
      window.clearInterval(timer);
    };
  }, [citizenId]);

  if (lost && detail?.citizen.id !== citizenId) {
    return (
      <aside className="follow-card" aria-label="Following">
        <p>This person can no longer be found.</p>
        <div className="guide-actions">
          <button type="button" className="btn btn-xs btn-gold" onClick={onSomeoneElse}>Someone else</button>
          <button type="button" className="btn btn-xs btn-subtle" onClick={onStop}>Stop</button>
        </div>
      </aside>
    );
  }
  if (!detail || detail.citizen.id !== citizenId) return null;

  const c = detail.citizen;
  const alive = c.life_status === "alive";
  const art = resolveCharacterArtwork(c);
  const story = lifeStory(detail, tick);
  const family = nextToFollow(detail);
  const lostFamily = detail.family_members.length - family.length;
  const friend = [...detail.relationships].filter((r) => r.other_life_status === "alive" && !family.some((f) => f.id === r.other_id)).sort((a, b) => b.friendship - a.friendship)[0];
  const work = c.occupation && c.occupation !== "Unemployed" ? c.occupation : LIFE_STAGE_LABELS[c.life_stage];

  return (
    <aside className="follow-card" aria-label={`Following ${c.name}`}>
      <header>
        <span className="follow-face">
          {art ? <img src={art.headshotUrl} alt="" style={{ objectPosition: art.headshotPosition }} className={alive ? "" : "is-deceased"} /> : <SoulPortrait citizen={c} size={44} frameless />}
        </span>
        <span className="follow-who">
          <strong>{c.name}</strong>
          <span>
            {alive ? `${Math.floor(c.age_days / 360)} years` : `Lived ${Math.floor(c.age_days / 360)} years`} · {work}
          </span>
          <span>{detail.home_settlement_name ? `From ${detail.home_settlement_name}` : "Has no fixed home"}</span>
        </span>
        <button type="button" className="guide-icon" onClick={() => setFolded(!folded)} title={folded ? "Show" : "Fold"} aria-label={folded ? "Show the card" : "Fold the card"} aria-expanded={!folded}>
          {folded ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
        </button>
        <button type="button" className="guide-icon" onClick={onStop} title="Stop following" aria-label="Stop following">
          <X size={14} />
        </button>
      </header>
      {!folded && (
        <div className="follow-body">
          {alive ? (
            <>
              <p className="follow-now">
                <Eye size={12} /> <strong>{ACTION_LABELS[c.current_action] ?? c.current_action}</strong>
                <span>{c.decision_reason}</span>
              </p>
              <div className="follow-needs">
                {NEEDS.map(([key, label]) => {
                  const v = Math.max(0, Math.min(1, c.needs[key]));
                  return (
                    <div key={key} title={`${label}: ${Math.round(v * 100)}%`}>
                      <span>{label}</span>
                      <i className={v < 0.3 ? "is-low" : ""}>
                        <b style={{ width: `${v * 100}%` }} />
                      </i>
                    </div>
                  );
                })}
              </div>
            </>
          ) : (
            <p className="follow-now">
              <strong>{c.name}&rsquo;s life has ended.</strong>
              <span>{family.length > 0 ? "The family goes on. Follow one of them?" : "No close family is left."}</span>
            </p>
          )}

          {(family.length > 0 || lostFamily > 0 || friend) && (
            <section>
              <h4>Family and friends</h4>
              <div className="follow-family">
                {family.slice(0, 8).map((f) => (
                  <button key={f.id} type="button" onClick={() => onFollow(f.id)} title={`Follow ${f.name} instead`}>
                    {f.name} <small>{f.relation.toLowerCase()}</small>
                  </button>
                ))}
                {friend && friend.friendship > 0.2 && (
                  <button type="button" onClick={() => onFollow(friend.other_id)} title={`Follow ${friend.other_name} instead`}>
                    {friend.other_name} <small>friend</small>
                  </button>
                )}
              </div>
              {lostFamily > 0 && <small className="follow-lost">{lostFamily === 1 ? "One relative has" : `${lostFamily} relatives have`} died.</small>}
            </section>
          )}

          <section>
            <h4>Life so far</h4>
            {story.length === 0 && <p>Nothing much yet. Give it time.</p>}
            <ol className="follow-story">
              {story.slice(0, whole ? 60 : 5).map((s) => (
                <li key={`${s.tick}${s.text}`}>
                  <small>{s.age === null ? "" : s.age === 0 ? "born" : `at ${s.age}`}</small>
                  <span>{s.text}</span>
                </li>
              ))}
            </ol>
            {story.length > 5 && (
              <button type="button" className="follow-more" onClick={() => setWhole(!whole)}>
                {whole ? "Show less" : `Whole story (${story.length})`}
              </button>
            )}
          </section>
          <div className="guide-actions">
            <button type="button" className="btn btn-xs btn-subtle" onClick={onSomeoneElse} title="Follow someone else, picked at random">
              <Shuffle size={12} /> <span>Someone else</span>
            </button>
          </div>
        </div>
      )}
    </aside>
  );
}
