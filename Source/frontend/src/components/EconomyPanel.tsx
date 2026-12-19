import { useEffect, useMemo, useState } from "react";
import {
  ArrowRightLeft,
  Coins,
  Compass,
  Hammer,
  Package,
  ScrollText,
  Store,
  Truck,
} from "lucide-react";
import { api } from "../api/client";
import type {
  CaravanData,
  EconomySummary,
  ItemInstance,
  MarketTransactionData,
  SettlementData,
  TradeRouteData,
} from "../types/simulation";
import {
  COMMODITY_LABELS,
  RARITY_COLORS,
  RARITY_LABELS,
  formatCopper,
} from "../utils/mapColors";
import { ItemIcon } from "./ItemIcon";

interface EconomyPanelProps {
  economy: EconomySummary;
  settlements: SettlementData[];
  tradeRoutes: TradeRouteData[];
  caravans: CaravanData[];
  tick: number;
  onSelectSettlement: (settlementId: string) => void;
  onSelectCitizenId: (citizenId: string) => void;
  onFocusMap: (x: number, y: number) => void;
}

type EconSubTab = "markets" | "items" | "trade";

const KEY_PRICE_COMMODITIES = [
  "food",
  "preserved_food",
  "timber",
  "stone",
  "ore",
  "metal_ingot",
  "woven_cloth",
  "herbal_salve",
] as const;

export function EconomyPanel({
  economy,
  settlements,
  tradeRoutes,
  caravans,
  tick,
  onSelectSettlement,
  onSelectCitizenId,
  onFocusMap,
}: EconomyPanelProps) {
  const [subTab, setSubTab] = useState<EconSubTab>("markets");
  const [items, setItems] = useState<ItemInstance[]>([]);
  const [transactions, setTransactions] = useState<MarketTransactionData[]>([]);
  const [rarityFilter, setRarityFilter] = useState<string>("");
  const [expandedItemId, setExpandedItemId] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    if (subTab === "items") {
      api
        .listItems({ rarity: rarityFilter || undefined, limit: 80 })
        .then((res) => {
          if (alive) setItems(res);
        })
        .catch(() => {});
    } else if (subTab === "trade") {
      api
        .listTransactions(80)
        .then((res) => {
          if (alive) setTransactions(res);
        })
        .catch(() => {});
    }
    return () => {
      alive = false;
    };
  }, [subTab, rarityFilter, tick]);

  const activeSettlements = useMemo(
    () =>
      settlements
        .filter((s) => s.status !== "abandoned")
        .sort((a, b) => b.treasury_copper - a.treasury_copper || b.resident_count - a.resident_count),
    [settlements]
  );

  const liveCaravans = useMemo(
    () => caravans.filter((cv) => cv.status === "outbound" || cv.status === "returning"),
    [caravans]
  );

  return (
    <div className="civic-panel">
      {/* Compact Economy Overview KPIs */}
      <div className="civic-kpi-grid mono-value">
        <div className="civic-kpi">
          <span className="micro-label">CIRCULATION</span>
          <span className="text-gold">{formatCopper(economy.total_currency_copper)}</span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">ISSUE / ACCEPT</span>
          <span className="text-cyan">
            {economy.issuing_settlements}M · {economy.currency_accepting_settlements}A
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">MKTS / INDUSTRY</span>
          <span className="text-emerald">
            {economy.active_markets}M · {economy.active_workshops + economy.active_smelteries + economy.active_smithies}W
          </span>
        </div>
        <div className="civic-kpi">
          <span className="micro-label">ITEMS / ROUTES</span>
          <span className="text-violet">
            {economy.total_items}I · {economy.active_trade_routes}R
          </span>
        </div>
      </div>

      {/* Sub-navigation bar */}
      <div className="civic-subtab-bar">
        <button
          type="button"
          className={`btn btn-xs ${subTab === "markets" ? "btn-gold" : "btn-subtle"}`}
          onClick={() => setSubTab("markets")}
        >
          <Store size={11} />
          <span>Markets ({activeSettlements.length})</span>
        </button>
        <button
          type="button"
          className={`btn btn-xs ${subTab === "items" ? "btn-violet" : "btn-subtle"}`}
          onClick={() => setSubTab("items")}
        >
          <Hammer size={11} />
          <span>Items ({economy.total_items})</span>
        </button>
        <button
          type="button"
          className={`btn btn-xs ${subTab === "trade" ? "btn-cyan" : "btn-subtle"}`}
          onClick={() => setSubTab("trade")}
        >
          <Truck size={11} />
          <span>Trade ({tradeRoutes.length})</span>
        </button>
      </div>

      {/* MARKETS SUB-TAB */}
      {subTab === "markets" && (
        <div className="civic-section">
          <div className="civic-detail-card mono-value" style={{ fontSize: 10 }}>
            <div className="civic-item-top">
              <span className="muted">MINTED / RETIRED</span>
              <span className="text-gold">
                +{formatCopper(economy.currency_minted_total)} / -{formatCopper(economy.currency_retired_total)}
              </span>
            </div>
            <div className="civic-item-top" style={{ marginTop: 3 }}>
              <span className="muted">GOODS REFINED / CRAFTED</span>
              <span className="text-emerald">{economy.total_goods_crafted} units</span>
            </div>
            <div className="civic-item-top" style={{ marginTop: 3 }}>
              <span className="muted">UNCLAIMED ESTATES</span>
              <span className="text-amber">
                {economy.unclaimed_estates_count} ({formatCopper(economy.unclaimed_copper)})
              </span>
            </div>
          </div>

          {activeSettlements.length === 0 ? (
            <div className="empty-box">
              No active settlements or markets yet. Once settlements grow and build workshops and
              Market Squares, dynamic scarcity pricing, barter, and ore-backed coinage will appear here.
            </div>
          ) : (
            <div className="civic-card-list">
              {activeSettlements.map((s) => (
                <div key={s.id} className="civic-detail-card">
                  <div className="civic-item-top">
                    <button
                      type="button"
                      className="econ-link-btn"
                      onClick={() => {
                        onSelectSettlement(s.id);
                        onFocusMap(s.x, s.y);
                      }}
                    >
                      <Store size={11} className="text-gold" />
                      <span>{s.name}</span>
                    </button>
                    <span className="mono-value text-gold" style={{ fontSize: 11 }}>
                      <Coins size={10} style={{ verticalAlign: "middle", marginRight: 3 }} />
                      {formatCopper(s.treasury_copper)}
                    </span>
                  </div>

                  <div className="civic-item-meta mono-value" style={{ marginTop: 4, fontSize: 10 }}>
                    {s.currency_issuing ? (
                      <span className="text-gold">MINTING: {s.currency_name ?? "Coinage"}</span>
                    ) : s.currency_accepted ? (
                      <span className="text-cyan">ACCEPTS: {s.currency_name ?? "Regional Coin"}</span>
                    ) : (
                      <span className="muted">BARTER ECONOMY</span>
                    )}
                    <span>·</span>
                    <span className="muted">{s.resident_count} pop</span>
                  </div>

                  {Object.keys(s.market_prices ?? {}).length > 0 && (
                    <div className="econ-price-grid mono-value">
                      {KEY_PRICE_COMMODITIES.map((cid) => {
                        const price = s.market_prices[cid];
                        if (price === undefined) return null;
                        const stock = Number((s.reserves as unknown as Record<string, number>)[cid] ?? 0);
                        return (
                          <div key={cid} className="econ-price-chip">
                            <span className="muted">{COMMODITY_LABELS[cid]?.split(" ")[0] ?? cid}</span>
                            <span className={stock <= 2 ? "text-amber" : "text-cyan"}>{price}c</span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ITEMS & CRAFTING SUB-TAB */}
      {subTab === "items" && (
        <div className="civic-section">
          <div className="civic-chip-row" style={{ marginBottom: 6 }}>
            {(["", "epic", "rare", "uncommon", "common"] as const).map((r) => (
              <button
                key={r || "all"}
                type="button"
                className={`btn btn-xs mono-value ${rarityFilter === r ? "btn-violet" : "btn-subtle"}`}
                onClick={() => setRarityFilter(r)}
              >
                {r ? `${RARITY_LABELS[r]} (${economy.rarity_counts[r] ?? 0})` : `All (${economy.total_items})`}
              </button>
            ))}
          </div>

          <div className="muted mono-value" style={{ fontSize: 9.5, marginBottom: 6 }}>
            v0.6 crafts Common–Epic items via real skill &amp; workshops. Legendary/Mythic/Divine &amp;
            enchantments are reserved for v0.7+. Weapons/Armor combat stats activate in v0.8.
          </div>

          {items.length === 0 ? (
            <div className="empty-box">
              No persistent equipment crafted yet. Citizens craft tools, woven-cloth garments, boots,
              packs, and forged arms once Basic Workshops and Blacksmith Forges are completed.
            </div>
          ) : (
            <div className="civic-card-list">
              {items.map((it) => {
                const rColor = RARITY_COLORS[it.rarity] ?? "#94A3B8";
                const durPct = Math.round((it.durability / Math.max(1, it.max_durability)) * 100);
                const expanded = expandedItemId === it.id;
                return (
                  <div
                    key={it.id}
                    className="civic-detail-card item-card"
                    style={{ borderColor: `${rColor}55` }}
                  >
                    <button
                      type="button"
                      className="item-card-head"
                      onClick={() => setExpandedItemId(expanded ? null : it.id)}
                    >
                      <ItemIcon icon={it.icon} rarity={it.rarity} size={17} />
                      <div style={{ flex: 1, minWidth: 0, textAlign: "left" }}>
                        <div className="item-name-row">
                          <span style={{ color: rColor, fontWeight: 600 }}>{it.name}</span>
                          {it.is_heirloom && (
                            <span className="heirloom-tag mono-value">HEIRLOOM</span>
                          )}
                        </div>
                        <div className="mono-value muted" style={{ fontSize: 9.5 }}>
                          {RARITY_LABELS[it.rarity].toUpperCase()} · Q{it.quality} · {formatCopper(it.value_copper)} · DUR {durPct}%
                        </div>
                      </div>
                    </button>

                    {expanded && (
                      <div className="item-provenance-box mono-value">
                        <div>
                          <span className="muted">CREATOR:</span> {it.creator_name || "Unknown"} @{" "}
                          {it.created_settlement_name || "Frontier"} (T{it.created_tick})
                        </div>
                        <div>
                          <span className="muted">MATERIALS:</span> {it.materials.join(", ")} ·{" "}
                          <span className="muted">REPAIRS:</span> {it.repairs_count}
                        </div>
                        {Object.keys(it.functional_bonuses).length > 0 && (
                          <div className="text-emerald">
                            ACTIVE:{" "}
                            {Object.entries(it.functional_bonuses)
                              .map(([k, v]) => `${k.replace(/_/g, " ")} +${v < 1 ? `${Math.round(v * 100)}%` : v}`)
                              .join(" · ")}
                          </div>
                        )}
                        {Object.keys(it.reserved_combat_stats).length > 0 && (
                          <div className="text-amber">
                            v0.8 COMBAT (RESERVED):{" "}
                            {Object.entries(it.reserved_combat_stats)
                              .map(([k, v]) => `${k.replace(/_/g, " ")} ${v}`)
                              .join(" · ")}
                          </div>
                        )}
                        {it.owner_type === "citizen" && (
                          <button
                            type="button"
                            className="btn btn-xs btn-subtle"
                            style={{ marginTop: 4 }}
                            onClick={() => onSelectCitizenId(it.owner_id)}
                          >
                            Inspect Owner ({it.owner_id})
                          </button>
                        )}
                        {it.provenance.length > 0 && (
                          <div className="civic-mini-log" style={{ marginTop: 4 }}>
                            {it.provenance.slice(0, 4).map((p, idx) => (
                              <div key={idx} className="civic-mini-log-row">
                                <span className="text-cyan">T{p.tick}</span>
                                <span>{p.event}</span>
                              </div>
                            ))}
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

      {/* TRADE ROUTES, CARAVANS & LEDGER SUB-TAB */}
      {subTab === "trade" && (
        <div className="civic-section">
          {/* Active Caravans */}
          <div className="sub-section-title">
            <Truck size={11} className="text-gold" />
            <span>ACTIVE CARAVANS IN TRANSIT ({liveCaravans.length})</span>
          </div>
          {liveCaravans.length === 0 ? (
            <div className="muted" style={{ fontSize: 11, marginBottom: 8 }}>
              No merchants currently on the road. Caravans depart physically when neighboring
              settlements have profitable price gaps and exportable surpluses.
            </div>
          ) : (
            <div className="civic-card-list" style={{ marginBottom: 10 }}>
              {liveCaravans.map((cv) => (
                <div key={cv.id} className="civic-detail-card">
                  <div className="civic-item-top">
                    <span className="text-gold" style={{ fontWeight: 600, fontSize: 11 }}>
                      {cv.origin_name} → {cv.destination_name}
                    </span>
                    <span className="civic-tier-pill mono-value" style={{ color: "#FBBF24", borderColor: "#FBBF2477" }}>
                      {cv.status.toUpperCase()}
                    </span>
                  </div>
                  <div className="mono-value muted" style={{ fontSize: 10, marginTop: 3 }}>
                    Merchant: {cv.merchant_name} · Pos ({cv.x},{cv.y}) · Purse {formatCopper(cv.purse_copper)}
                  </div>
                  <div className="mono-value text-cyan" style={{ fontSize: 10, marginTop: 2 }}>
                    <Package size={10} style={{ verticalAlign: "middle", marginRight: 3 }} />
                    Cargo:{" "}
                    {Object.entries(cv.cargo)
                      .filter(([, q]) => q > 0)
                      .map(([k, q]) => `${q} ${k}`)
                      .join(", ") || "Empty (returning)"}
                  </div>
                  <div className="civic-chip-row" style={{ marginTop: 5 }}>
                    <button
                      type="button"
                      className="btn btn-xs btn-subtle"
                      onClick={() => onFocusMap(cv.x, cv.y)}
                    >
                      <Compass size={10} /> Locate
                    </button>
                    <button
                      type="button"
                      className="btn btn-xs btn-subtle"
                      onClick={() => onSelectCitizenId(cv.merchant_id)}
                    >
                      Inspect Merchant
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Persistent Trade Routes */}
          <div className="sub-section-title">
            <ArrowRightLeft size={11} className="text-cyan" />
            <span>
              TRADE ROUTES ({tradeRoutes.length} · {economy.trade_agreements} AGREEMENTS)
            </span>
          </div>
          {tradeRoutes.length === 0 ? (
            <div className="muted" style={{ fontSize: 11, marginBottom: 10 }}>
              No established trade routes yet. Routes form automatically after physical caravans
              complete deliveries between settlements.
            </div>
          ) : (
            <div className="civic-card-list" style={{ marginBottom: 10 }}>
              {tradeRoutes.map((r) => (
                <div key={r.id} className="civic-detail-card">
                  <div className="civic-item-top">
                    <span style={{ fontWeight: 600, fontSize: 11 }}>
                      {r.settlement_a_name} ↔ {r.settlement_b_name}
                    </span>
                    {r.agreement_active ? (
                      <span className="civic-tier-pill mono-value" style={{ color: "#FBBF24", borderColor: "#FBBF2488" }}>
                        AGREEMENT
                      </span>
                    ) : (
                      <span className="civic-tier-pill mono-value" style={{ color: "#22D3EE", borderColor: "#22D3EE66" }}>
                        ACTIVE
                      </span>
                    )}
                  </div>
                  <div className="mono-value muted" style={{ fontSize: 10, marginTop: 3 }}>
                    {r.trips_completed} trips · {r.total_goods_moved} goods · {formatCopper(r.total_copper_volume)} · {r.distance}t dist
                  </div>
                  {r.primary_goods.length > 0 && (
                    <div className="mono-value text-emerald" style={{ fontSize: 9.5, marginTop: 2 }}>
                      Primary: {r.primary_goods.join(", ")}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Rolling Transaction Ledger */}
          <div className="sub-section-title">
            <ScrollText size={11} className="text-violet" />
            <span>RECENT MARKET LEDGER ({transactions.length})</span>
          </div>
          {transactions.length === 0 ? (
            <div className="muted" style={{ fontSize: 11 }}>
              No recorded market or barter transactions yet.
            </div>
          ) : (
            <div className="civic-mini-log">
              {transactions.slice(0, 35).map((tx, idx) => (
                <div key={tx.id ?? `${tx.tick}-${idx}`} className="civic-mini-log-row">
                  <span className="mono-value text-cyan">T{tx.tick}</span>
                  <span className="mono-value text-gold" style={{ minWidth: 38 }}>
                    {tx.kind.toUpperCase()}
                  </span>
                  <span>{tx.summary}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
