import { useMemo, useState } from "react";
import { Award, Bell, Search, Sparkles, X } from "lucide-react";
import type { NotificationCategoryType, SystemNotification } from "../types/simulation";

interface NotificationsDrawerProps {
  open: boolean;
  notifications: SystemNotification[];
  onClose: () => void;
  onInspectCitizen: (citizenId: string) => void;
}

const CATEGORIES: Array<{ id: "ALL" | NotificationCategoryType; label: string }> = [
  { id: "ALL", label: "All" },
  { id: "OTHERWORLDER_ARRIVAL", label: "Otherworld" },
  { id: "OBSERVER_INTERVENTION", label: "Interventions" },
  { id: "GUARDIAN_DEFEATED", label: "Guardians" },
  { id: "ARTIFACT_ASCENDED", label: "Artifacts" },
  { id: "DUNGEON_DISCOVERED", label: "Labyrinth" },
  { id: "FLOOR_CLEARED", label: "Floors" },
  { id: "QUEST_COMPLETED", label: "Quests" },
  { id: "PARTY_FORMED", label: "Parties" },
  { id: "DIPLOMATIC_TREATY", label: "Diplomacy" },
  { id: "DISASTER_EVENT", label: "Disasters" },
  { id: "MAGICAL_AWAKENING", label: "Awakening" },
  { id: "SPELL_DISCOVERED", label: "Spells" },
  { id: "SPELL_LEARNED", label: "Learned" },
  { id: "MAGICAL_RANK_INCREASED", label: "Magic Rank" },
  { id: "UNIQUE_SKILL_ACQUIRED", label: "Unique" },
  { id: "ENCHANTMENT_COMPLETED", label: "Enchant" },
  { id: "TECHNOLOGY_DISCOVERED", label: "Tech" },
  { id: "MAGITECH_DEVELOPED", label: "Magitech" },
  { id: "CURRENCY_ADOPTED", label: "Currency" },
  { id: "MARKET_OPENED", label: "Markets" },
  { id: "MASTERWORK_CRAFTED", label: "Masterwork" },
  { id: "TRADE_ROUTE_ESTABLISHED", label: "Trade" },
  { id: "INHERITANCE_TRANSFERRED", label: "Inheritance" },
  { id: "SETTLEMENT_FOUNDED", label: "Settlements" },
  { id: "SETTLEMENT_UPGRADED", label: "Growth" },
  { id: "BUILDING_COMPLETED", label: "Buildings" },
  { id: "LEADERSHIP_CHANGE", label: "Leadership" },
  { id: "POLITY_FORMED", label: "Polities" },
  { id: "GUILD_FOUNDED", label: "Guilds" },
  { id: "SETTLEMENT_ABANDONED", label: "Ruins" },
  { id: "GENERATIONAL_MILESTONE", label: "Generations" },
  { id: "CLASS_AWAKENING", label: "Classes" },
  { id: "TITLE_ACQUIRED", label: "Titles" },
  { id: "NEW_LIFE", label: "Births" },
  { id: "FAMILY_FORMATION", label: "Families" },
  { id: "LEVEL_UP", label: "Level Up" },
  { id: "SKILL_RANK_INCREASED", label: "Skill Rank" },
  { id: "SKILL_ACQUIRED", label: "Skills" },
];

export function NotificationsDrawer({
  open,
  notifications,
  onClose,
  onInspectCitizen,
}: NotificationsDrawerProps) {
  const [category, setCategory] = useState<"ALL" | NotificationCategoryType>("ALL");
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return notifications.filter((n) => {
      if (category !== "ALL" && n.category !== category) return false;
      if (q && !n.title.toLowerCase().includes(q) && !n.message.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [notifications, category, search]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="System Notifications">
      <div className="modal-card modal-wide notif-drawer-card">
        <div className="modal-header">
          <Bell size={17} className="text-gold" />
          <h3>PROMETHEUS SYSTEM NOTIFICATIONS</h3>
          <span className="panel-tag mono-value" style={{ marginLeft: "auto" }}>
            {filtered.length} SHOWN
          </span>
          <button type="button" className="hud-icon-btn" onClick={onClose} aria-label="Close">
            <X size={14} />
          </button>
        </div>

        <div className="search-box">
          <Search size={13} className="muted" />
          <input
            type="text"
            className="search-input"
            placeholder="Search level ups, classes, titles, births..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="notif-cat-bar">
          {CATEGORIES.map((c) => (
            <button
              key={c.id}
              type="button"
              className={`btn btn-xs ${category === c.id ? "btn-gold" : "btn-subtle"}`}
              onClick={() => setCategory(c.id)}
            >
              {c.label}
            </button>
          ))}
        </div>

        <div className="notif-history-list">
          {filtered.length === 0 ? (
            <div className="empty-box">No system notifications match the selected filters.</div>
          ) : (
            filtered.map((n, idx) => (
              <div
                key={n.id ?? `${n.tick}-${idx}`}
                className={`notif-row cat-${n.category.toLowerCase()}`}
              >
                <div className="notif-row-top mono-value">
                  <span className="notif-title">
                    <Award size={11} className="text-gold" />
                    {n.title}
                  </span>
                  <span className="muted">T{String(n.tick).padStart(4, "0")}</span>
                </div>
                <p className="notif-msg">{n.message}</p>
                {n.citizen_id && (
                  <button
                    type="button"
                    className="btn btn-xs btn-subtle"
                    onClick={() => {
                      onInspectCitizen(n.citizen_id!);
                      onClose();
                    }}
                  >
                    Inspect Soul ({n.citizen_id})
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

export function SystemNotificationToasts({
  toasts,
  onDismiss,
  onInspectCitizen,
}: {
  toasts: SystemNotification[];
  onDismiss: (index: number) => void;
  onInspectCitizen: (citizenId: string) => void;
}) {
  if (toasts.length === 0) return null;

  return (
    <div className="sys-toast-stack" aria-live="polite">
      {toasts.map((n, idx) => (
        <div key={n.id ?? `${n.tick}-${idx}`} className="sys-toast-card">
          <div className="sys-toast-head mono-value">
            <Sparkles size={12} className="text-gold" />
            <span className="text-gold">{n.title}</span>
            <button
              type="button"
              className="sys-toast-close"
              onClick={() => onDismiss(idx)}
              aria-label="Dismiss notification"
            >
              <X size={11} />
            </button>
          </div>
          <div className="sys-toast-body">{n.message}</div>
          {n.citizen_id && (
            <button
              type="button"
              className="sys-toast-link mono-value"
              onClick={() => onInspectCitizen(n.citizen_id!)}
            >
              Inspect {n.citizen_id} →
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
