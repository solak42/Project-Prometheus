import React, { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCheck,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Layers,
  PauseCircle,
  PlayCircle,
  Search,
  User,
} from "lucide-react";
import type { NotificationCategoryType, SystemNotification } from "../types/simulation";
import { ChronicleCategoryGlyph, NotificationsGlyph } from "./ui/FantasyIcons";

export type NotifGroupId =
  | "all"
  | "system"
  | "population"
  | "rpg"
  | "settlements"
  | "economy"
  | "arcana"
  | "adventurers"
  | "dungeon"
  | "otherworld"
  | "diplomacy"
  | "combat"
  | "legendary";

export type ImportanceLevel = "info" | "notable" | "major" | "legendary";

interface NotificationCenterProps {
  worldId: string | null;
  notifications: SystemNotification[];
  height: number;
  collapsed: boolean;
  soundEnabled: boolean;
  onResizeHeight: (nextHeight: number) => void;
  onToggleCollapse: () => void;
  onInspectCitizen: (citizenId: string) => void;
  onUnreadCountChange?: (count: number) => void;
}

const GROUP_OPTIONS: Array<{ id: NotifGroupId; label: string }> = [
  { id: "all", label: "All" },
  { id: "legendary", label: "Legendary" },
  { id: "system", label: "System" },
  { id: "population", label: "Population" },
  { id: "rpg", label: "RPG" },
  { id: "settlements", label: "Kingdoms" },
  { id: "economy", label: "Economy" },
  { id: "arcana", label: "Arcana" },
  { id: "adventurers", label: "Quests" },
  { id: "dungeon", label: "Dungeon" },
  { id: "otherworld", label: "Otherworld" },
  { id: "diplomacy", label: "Diplomacy" },
  { id: "combat", label: "Combat" },
];

const IMPORTANCE_RANK: Record<ImportanceLevel, number> = {
  info: 0,
  notable: 1,
  major: 2,
  legendary: 3,
};

export function classifyNotification(cat: NotificationCategoryType): {
  group: Exclude<NotifGroupId, "all">;
  importance: ImportanceLevel;
} {
  switch (cat) {
    case "GUARDIAN_DEFEATED":
    case "ARTIFACT_ASCENDED":
    case "UNIQUE_SKILL_ACQUIRED":
      return { group: "legendary", importance: "legendary" };
    case "OTHERWORLDER_ARRIVAL":
      return { group: "otherworld", importance: "major" };
    case "OBSERVER_INTERVENTION":
      return { group: "system", importance: "major" };
    case "DUNGEON_DISCOVERED":
    case "FLOOR_CLEARED":
      return { group: "dungeon", importance: "major" };
    case "DISASTER_EVENT":
      return { group: "combat", importance: "major" };
    case "DIPLOMATIC_TREATY":
      return { group: "diplomacy", importance: "notable" };
    case "QUEST_COMPLETED":
      return { group: "adventurers", importance: "notable" };
    case "PARTY_FORMED":
      return { group: "adventurers", importance: "info" };
    case "MAGICAL_AWAKENING":
    case "SPELL_DISCOVERED":
    case "ENCHANTMENT_COMPLETED":
    case "TECHNOLOGY_DISCOVERED":
    case "MAGITECH_DEVELOPED":
      return { group: "arcana", importance: "major" };
    case "SPELL_LEARNED":
    case "MAGICAL_RANK_INCREASED":
      return { group: "arcana", importance: "notable" };
    case "CURRENCY_ADOPTED":
    case "MARKET_OPENED":
    case "MASTERWORK_CRAFTED":
    case "TRADE_ROUTE_ESTABLISHED":
      return { group: "economy", importance: "notable" };
    case "SETTLEMENT_FOUNDED":
    case "SETTLEMENT_UPGRADED":
    case "POLITY_FORMED":
    case "SETTLEMENT_ABANDONED":
      return { group: "settlements", importance: "major" };
    case "BUILDING_COMPLETED":
    case "LEADERSHIP_CHANGE":
    case "GUILD_FOUNDED":
      return { group: "settlements", importance: "notable" };
    case "GENERATIONAL_MILESTONE":
      return { group: "population", importance: "major" };
    case "FAMILY_FORMATION":
    case "INHERITANCE_TRANSFERRED":
      return { group: "population", importance: "notable" };
    case "NEW_LIFE":
      return { group: "population", importance: "info" };
    case "CLASS_AWAKENING":
    case "TITLE_ACQUIRED":
      return { group: "rpg", importance: "notable" };
    case "LEVEL_UP":
    case "SKILL_RANK_INCREASED":
    case "SKILL_ACQUIRED":
    default:
      return { group: "rpg", importance: "info" };
  }
}

function notifKey(n: SystemNotification): string {
  return n.id !== undefined ? `id:${n.id}` : `t:${n.tick}:${n.category}:${n.title}:${n.citizen_id ?? ""}`;
}

function loadReadSet(worldId: string | null): Set<string> {
  if (!worldId) return new Set();
  try {
    const raw = window.localStorage.getItem(`prometheus.v101.read.${worldId}`);
    if (!raw) return new Set();
    return new Set(JSON.parse(raw) as string[]);
  } catch {
    return new Set();
  }
}

function saveReadSet(worldId: string | null, set: Set<string>): void {
  if (!worldId) return;
  try {
    const arr = Array.from(set).slice(-1500);
    window.localStorage.setItem(`prometheus.v101.read.${worldId}`, JSON.stringify(arr));
  } catch {
    // ignore quota errors
  }
}

function playSoftLocalChime(): void {
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(660, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.09);
    gain.gain.setValueAtTime(0.035, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.22);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.23);
    window.setTimeout(() => void ctx.close(), 300);
  } catch {
    // ignore audio block
  }
}

interface DisplayRow {
  key: string;
  primary: SystemNotification;
  items: SystemNotification[];
  group: Exclude<NotifGroupId, "all">;
  importance: ImportanceLevel;
  unread: boolean;
}

const ROW_HEIGHT = 34;

export const NotificationCenter = memo(function NotificationCenter({
  worldId,
  notifications,
  height,
  collapsed,
  soundEnabled,
  onResizeHeight,
  onToggleCollapse,
  onInspectCitizen,
  onUnreadCountChange,
}: NotificationCenterProps) {
  const [groupFilter, setGroupFilter] = useState<NotifGroupId>("all");
  const [minImportance, setMinImportance] = useState<ImportanceLevel>("info");
  const [search, setSearch] = useState("");
  const [groupRepeated, setGroupRepeated] = useState(true);
  const [pauseAutoScroll, setPauseAutoScroll] = useState(false);
  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [readSet, setReadSet] = useState<Set<string>>(() => loadReadSet(worldId));
  const [scrollTop, setScrollTop] = useState(0);

  const listRef = useRef<HTMLDivElement | null>(null);
  const lastTopKeyRef = useRef<string | null>(null);

  useEffect(() => {
    setReadSet(loadReadSet(worldId));
    setExpandedKey(null);
  }, [worldId]);

  // Optional local sound chime when enabled & a new major/legendary item arrives
  useEffect(() => {
    if (notifications.length === 0) return;
    const newest = notifications[0];
    const k = notifKey(newest);
    if (lastTopKeyRef.current !== null && lastTopKeyRef.current !== k) {
      if (soundEnabled) {
        const meta = classifyNotification(newest.category);
        if (meta.importance === "major" || meta.importance === "legendary") {
          playSoftLocalChime();
        }
      }
      if (!pauseAutoScroll && listRef.current) {
        listRef.current.scrollTop = 0;
        setScrollTop(0);
      }
    }
    lastTopKeyRef.current = k;
  }, [notifications, soundEnabled, pauseAutoScroll]);

  const unreadTotal = useMemo(() => {
    let cnt = 0;
    for (const n of notifications) {
      if (!readSet.has(notifKey(n))) cnt += 1;
    }
    return cnt;
  }, [notifications, readSet]);

  useEffect(() => {
    onUnreadCountChange?.(unreadTotal);
  }, [unreadTotal, onUnreadCountChange]);

  const rows: DisplayRow[] = useMemo(() => {
    const q = search.trim().toLowerCase();
    const minRank = IMPORTANCE_RANK[minImportance];
    const filtered: Array<{ n: SystemNotification; group: Exclude<NotifGroupId, "all">; importance: ImportanceLevel }> = [];

    for (const n of notifications) {
      const meta = classifyNotification(n.category);
      if (groupFilter !== "all" && meta.group !== groupFilter) continue;
      if (IMPORTANCE_RANK[meta.importance] < minRank) continue;
      if (
        q &&
        !n.title.toLowerCase().includes(q) &&
        !n.message.toLowerCase().includes(q) &&
        !n.category.toLowerCase().includes(q) &&
        !(n.citizen_id && n.citizen_id.toLowerCase().includes(q))
      ) {
        continue;
      }
      filtered.push({ n, ...meta });
    }

    if (!groupRepeated) {
      return filtered.map(({ n, group, importance }) => {
        const k = notifKey(n);
        return { key: k, primary: n, items: [n], group, importance, unread: !readSet.has(k) };
      });
    }

    // Group repeated consecutive or same-category+title bursts cleanly
    const grouped: DisplayRow[] = [];
    for (const item of filtered) {
      const k = notifKey(item.n);
      const isUnread = !readSet.has(k);
      const prev = grouped[grouped.length - 1];
      if (
        prev &&
        prev.primary.category === item.n.category &&
        prev.primary.title === item.n.title &&
        Math.abs(prev.primary.tick - item.n.tick) <= 90
      ) {
        prev.items.push(item.n);
        if (isUnread) prev.unread = true;
      } else {
        grouped.push({
          key: k,
          primary: item.n,
          items: [item.n],
          group: item.group,
          importance: item.importance,
          unread: isUnread,
        });
      }
    }
    return grouped;
  }, [notifications, groupFilter, minImportance, search, groupRepeated, readSet]);

  const markRowRead = useCallback(
    (row: DisplayRow) => {
      setReadSet((prev) => {
        const next = new Set(prev);
        for (const it of row.items) next.add(notifKey(it));
        saveReadSet(worldId, next);
        return next;
      });
    },
    [worldId]
  );

  const markAllRead = useCallback(() => {
    setReadSet((prev) => {
      const next = new Set(prev);
      for (const n of notifications) next.add(notifKey(n));
      saveReadSet(worldId, next);
      return next;
    });
  }, [worldId, notifications]);

  const startResize = (e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = height;
    const onMove = (ev: MouseEvent) => {
      const delta = startY - ev.clientY;
      onResizeHeight(Math.max(110, Math.min(340, startH + delta)));
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  // Virtual window calculation for burst-proof rendering
  const visibleHeight = Math.max(60, height - 40);
  const overscan = 4;
  const startIndex = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - overscan);
  const visibleCount = Math.ceil(visibleHeight / ROW_HEIGHT) + overscan * 2;
  const endIndex = Math.min(rows.length, startIndex + visibleCount);
  const visibleRows = rows.slice(startIndex, endIndex);
  const topSpacer = startIndex * ROW_HEIGHT;
  const bottomSpacer = Math.max(0, (rows.length - endIndex) * ROW_HEIGHT);

  return (
    <section
      className={`notif-dock ${collapsed ? "is-collapsed" : ""}`}
      style={collapsed ? undefined : { height: `${height}px` }}
      aria-label="System Notification Center"
    >
      {!collapsed && (
        <div
          className="notif-resize-handle"
          onMouseDown={startResize}
          title="Drag to resize Notification Center"
          role="separator"
          aria-orientation="horizontal"
        />
      )}

      <div className="notif-dock-header">
        <button
          type="button"
          className="notif-collapse-btn"
          onClick={onToggleCollapse}
          title={collapsed ? "Expand Notification Center (N)" : "Collapse Notification Center (N)"}
        >
          {collapsed ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
          <NotificationsGlyph size={13} className="text-gold" />
          <span className="notif-dock-title">SYSTEM CHRONICLE</span>
          {unreadTotal > 0 && (
            <span className="notif-unread-pill mono-value" aria-live="polite">
              {unreadTotal > 999 ? "999+" : unreadTotal}
            </span>
          )}
        </button>

        {!collapsed && (
          <div className="notif-dock-controls">
            <select
              className="notif-select"
              value={groupFilter}
              onChange={(e) => setGroupFilter(e.target.value as NotifGroupId)}
              aria-label="Filter notification category"
            >
              {GROUP_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              className="notif-select"
              value={minImportance}
              onChange={(e) => setMinImportance(e.target.value as ImportanceLevel)}
              aria-label="Filter notification importance"
            >
              <option value="info">All Tiers</option>
              <option value="notable">Notable+</option>
              <option value="major">Major+</option>
              <option value="legendary">Legendary</option>
            </select>

            <div className="notif-search-box">
              <Search size={11} className="muted" />
              <input
                type="text"
                className="notif-search-input"
                placeholder="Filter notifications..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Search notifications"
              />
            </div>

            <button
              type="button"
              className={`notif-tool-btn ${groupRepeated ? "active" : ""}`}
              onClick={() => setGroupRepeated((v) => !v)}
              title="Group repeated notifications (preserves all underlying records)"
            >
              <Layers size={11} />
              <span>Group</span>
            </button>

            <button
              type="button"
              className={`notif-tool-btn ${pauseAutoScroll ? "active-amber" : ""}`}
              onClick={() => setPauseAutoScroll((v) => !v)}
              title={pauseAutoScroll ? "Resume auto-scroll to newest" : "Pause auto-scroll"}
            >
              {pauseAutoScroll ? <PlayCircle size={11} /> : <PauseCircle size={11} />}
              <span>{pauseAutoScroll ? "Paused" : "Live"}</span>
            </button>

            <button
              type="button"
              className="notif-tool-btn"
              onClick={markAllRead}
              disabled={unreadTotal === 0}
              title="Mark all visible notifications as read (client-side only)"
            >
              <CheckCheck size={11} />
              <span>Read All</span>
            </button>
          </div>
        )}
      </div>

      {!collapsed && (
        <div
          ref={listRef}
          className="notif-dock-body"
          onScroll={(e) => {
            const st = e.currentTarget.scrollTop;
            setScrollTop(st);
            if (st > 24 && !pauseAutoScroll) setPauseAutoScroll(true);
          }}
        >
          {rows.length === 0 ? (
            <div className="notif-empty muted small">
              No system notifications match the current filters.
            </div>
          ) : (
            <div style={{ paddingTop: `${topSpacer}px`, paddingBottom: `${bottomSpacer}px` }}>
              {visibleRows.map((row) => {
                const isExpanded = expandedKey === row.key;
                const n = row.primary;
                return (
                  <div
                    key={row.key}
                    className={`notif-line imp-${row.importance} ${row.unread ? "is-unread" : ""}`}
                  >
                    <div
                      className="notif-line-main"
                      onClick={() => {
                        markRowRead(row);
                        setExpandedKey(isExpanded ? null : row.key);
                      }}
                    >
                      <span className="notif-chevron">
                        {isExpanded ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                      </span>
                      {row.unread && <span className="notif-unread-dot" aria-label="Unread" />}
                      <span className="notif-tick mono-value">T{String(n.tick).padStart(4, "0")}</span>
                      <span className={`notif-glyph-badge grp-${row.group}`}>
                        <ChronicleCategoryGlyph group={row.group} size={12} />
                      </span>
                      <span className={`notif-cat-tag grp-${row.group}`}>{row.group.toUpperCase()}</span>
                      <span className="notif-line-title">{n.title}</span>
                      {row.items.length > 1 && (
                        <span className="notif-count-chip mono-value">×{row.items.length}</span>
                      )}
                      <span className="notif-line-preview">{n.message}</span>
                      {n.citizen_id && (
                        <button
                          type="button"
                          className="notif-inspect-btn"
                          onClick={(e) => {
                            e.stopPropagation();
                            markRowRead(row);
                            onInspectCitizen(n.citizen_id!);
                          }}
                          title={`Inspect ${n.citizen_id}`}
                        >
                          <User size={10} /> Inspect
                        </button>
                      )}
                    </div>

                    {isExpanded && (
                      <div className="notif-line-details">
                        <div className="small">{n.message}</div>
                        {row.items.length > 1 && (
                          <div className="notif-group-items">
                            {row.items.slice(0, 12).map((sub, idx) => (
                              <div key={notifKey(sub) + idx} className="notif-sub-row mono-value">
                                <span className="muted">T{sub.tick}</span>
                                <span>{sub.message}</span>
                                {sub.citizen_id && (
                                  <button
                                    type="button"
                                    className="notif-inspect-btn"
                                    onClick={() => onInspectCitizen(sub.citizen_id!)}
                                  >
                                    Inspect
                                  </button>
                                )}
                              </div>
                            ))}
                            {row.items.length > 12 && (
                              <div className="muted small">
                                +{row.items.length - 12} additional grouped events preserved in history.
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
});
