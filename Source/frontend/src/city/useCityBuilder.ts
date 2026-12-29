/** Player-directed city building: selection, build tool, hotkeys and orders. All rules live in the simulation. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api/client";
import type { BuildTool } from "../map3d/WorldScene";
import type {
  BuildingData, CityBuildOptions, ExecuteInterventionRequest, ObserverInterventionData, SettlementData, SettlementTierType, TileData, WorldMetadata,
} from "../types/simulation";
import { BUILD_SLOTS, buildSlotForKey, whyNot } from "./catalog";

export type CityTool = { kind: "place"; type: string } | { kind: "found" };

export interface FoundPlan {
  name: string;
  tier: SettlementTierType;
  settlers: number;
}

interface Params {
  world: WorldMetadata | null;
  tiles: TileData[];
  settlements: SettlementData[];
  buildings: BuildingData[];
  selectedSettlementId: string | null;
  /** True while a dialog is open, so hotkeys stay out of its way. */
  suspended: boolean;
  onSelectSettlement: (id: string) => void;
  onFocusMap: (x: number, y: number) => void;
  sync: () => Promise<void>;
  reloadWorld: () => Promise<void>;
  toast: (text: string, isError?: boolean) => void;
}

export function useCityBuilder(p: Params) {
  const { world, tiles, settlements, buildings, selectedSettlementId, suspended } = p;
  const latest = useRef(p);
  latest.current = p;

  const [active, setActive] = useState(false);
  const [free, setFree] = useState(false);
  const [tool, setTool] = useState<CityTool | null>(null);
  const [plan, setPlan] = useState<FoundPlan>({ name: "", tier: "hamlet", settlers: 12 });
  const [selectedBuildingId, setSelectedBuildingId] = useState<string | null>(null);
  const [options, setOptions] = useState<CityBuildOptions | null>(null);
  const [nonce, setNonce] = useState(0);
  const [founding, setFounding] = useState(false);

  const unlocked = world?.observer_mode === "intervention_enabled";
  const cities = useMemo(
    () => settlements.filter((s) => s.status !== "abandoned").sort((a, b) => b.resident_count - a.resident_count),
    [settlements]
  );
  const city = cities.find((s) => s.id === selectedSettlementId) ?? null;
  const cityId = city?.id ?? null;
  const cityBuildings = useMemo(
    () => buildings.filter((b) => b.settlement_id === cityId && b.status !== "abandoned"),
    [buildings, cityId]
  );
  const selectedBuilding = cityBuildings.find((b) => b.id === selectedBuildingId) ?? null;

  // ── What can be built, refreshed as the city changes but never more than a few times a second ──
  const wanted = useRef("");
  wanted.current = active && unlocked && cityId ? `${cityId}|${free}` : "";
  const lastFetch = useRef(0);
  useEffect(() => {
    if (!active || !unlocked || !cityId) {
      setOptions(null);
      return;
    }
    const key = `${cityId}|${free}`;
    const timer = window.setTimeout(() => {
      lastFetch.current = Date.now();
      api
        .getCityBuildOptions(cityId, free)
        .then((o) => wanted.current === key && setOptions(o))
        .catch(() => {});
    }, Math.max(0, 400 - (Date.now() - lastFetch.current)));
    return () => window.clearTimeout(timer);
  }, [active, unlocked, cityId, free, settlements, buildings, nonce]);
  const current = options?.settlement_id === cityId ? options : null;

  // ── Mode ──
  const close = useCallback(() => {
    setActive(false);
    setTool(null);
    setSelectedBuildingId(null);
  }, []);
  const open = useCallback((settlementId?: string) => {
    const { settlements: all, selectedSettlementId: sel, onSelectSettlement, onFocusMap } = latest.current;
    const alive = all.filter((s) => s.status !== "abandoned");
    const target =
      alive.find((s) => s.id === (settlementId ?? sel)) ?? [...alive].sort((a, b) => b.resident_count - a.resident_count)[0];
    setActive(true);
    if (target) {
      onSelectSettlement(target.id);
      onFocusMap(target.x, target.y);
    } else {
      setTool({ kind: "found" });
    }
  }, []);
  const worldId = world?.id;
  useEffect(() => close(), [worldId, close]);
  useEffect(() => {
    setSelectedBuildingId(null);
    setTool((t) => (t?.kind === "place" ? null : t));
  }, [cityId]);

  // ── Orders ──
  const order = useCallback(async (payload: Omit<ExecuteInterventionRequest, "confirmed">): Promise<ObserverInterventionData | null> => {
    const { world: w, sync, toast } = latest.current;
    if (!w) return null;
    try {
      const record = await api.executeIntervention(w.id, { ...payload, confirmed: true });
      await sync();
      return record;
    } catch (err) {
      toast(err instanceof Error ? err.message : "That order could not be carried out.", true);
      return null;
    } finally {
      setNonce((n) => n + 1);
    }
  }, []);

  const unlock = useCallback(async () => {
    const { world: w, reloadWorld, toast } = latest.current;
    if (!w) return;
    try {
      await api.setObserverMode(w.id, "intervention_enabled", true);
      await reloadWorld();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not turn on city building.", true);
    }
  }, []);

  // ── Build tool ──
  const option = tool?.kind === "place" ? current?.options.find((o) => o.building_type === tool.type) : undefined;
  const foundable = useMemo(() => {
    if (tool?.kind !== "found") return null;
    const width = world?.width ?? 0;
    const taken = new Set([...cities, ...buildings.filter((b) => b.status !== "abandoned")].map((t) => t.y * width + t.x));
    return new Set(tiles.filter((t) => t.biome !== "water" && !taken.has(t.y * width + t.x)).map((t) => t.y * width + t.x));
  }, [tool?.kind, tiles, cities, buildings, world?.width]);

  const buildTool = useMemo<BuildTool | null>(() => {
    if (!active || !unlocked || !tool) return null;
    const width = world?.width ?? 0;
    if (tool.kind === "found") {
      return { model: "settlement", highlight: [], canPlace: (x, y) => foundable?.has(y * width + x) ?? false };
    }
    const spots = new Set((option?.tiles ?? []).map(([x, y]) => y * width + x));
    const payable = whyNot(option) === null;
    return { model: tool.type, highlight: option?.tiles ?? [], canPlace: (x, y) => payable && spots.has(y * width + x) };
  }, [active, unlocked, tool, option, foundable, world?.width]);

  const pickTool = useCallback(
    (type: string) => {
      const o = current?.options.find((it) => it.building_type === type);
      if (!current) return;
      const reason = whyNot(o);
      if (reason) {
        latest.current.toast(`${BUILD_SLOTS.find((s) => s.type === type)?.label}: ${reason}`, true);
        return;
      }
      setSelectedBuildingId(null);
      setTool((t) => (t?.kind === "place" && t.type === type ? null : { kind: "place", type }));
    },
    [current]
  );

  /** Map click while building. Returns true when it was used up here. */
  const clickTile = useCallback(
    (x: number, y: number, keepTool: boolean): boolean => {
      if (!active || !unlocked) return false;
      if (tool && buildTool) {
        if (!buildTool.canPlace(x, y)) {
          const reason = tool.kind === "place" ? whyNot(option) : null;
          latest.current.toast(reason ?? (tool.kind === "found" ? "Choose free land for the new city." : "You can only build on the green tiles."), true);
          return true;
        }
        if (tool.kind === "place") {
          if (!keepTool) setTool(null);
          void order({ intervention_type: "place_building", target_settlement_id: cityId, building_type: tool.type, x, y, free });
        } else if (!founding) {
          setFounding(true);
          void order({
            intervention_type: "found_settlement",
            x,
            y,
            settlement_name: plan.name.trim() || null,
            settlement_tier: plan.tier,
            population_count: plan.settlers,
          }).then(async (rec) => {
            setFounding(false);
            if (!rec?.target_id) return;
            setTool(null);
            setPlan((old) => ({ ...old, name: "" }));
            await latest.current.reloadWorld();
            latest.current.onSelectSettlement(rec.target_id);
            latest.current.onFocusMap(x, y);
          });
        }
        return true;
      }
      const hit = cityBuildings.find((b) => b.x === x && b.y === y);
      setSelectedBuildingId(hit?.id ?? null);
      return Boolean(hit);
    },
    [active, unlocked, tool, buildTool, option, order, cityId, free, founding, plan, cityBuildings]
  );

  // ── Hotkeys: the letter grid while a city is open, Esc steps back out ──
  useEffect(() => {
    if (!active || suspended) return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.ctrlKey || e.metaKey || e.altKey || el?.isContentEditable) return;
      // Typing fields keep their keys; a checkbox that was just clicked must not swallow the hotkeys.
      if (el?.matches?.("textarea, select, input:not([type=checkbox])")) return;
      if (e.key === "Escape") {
        if (tool) setTool(null);
        else if (selectedBuildingId) setSelectedBuildingId(null);
        else close();
      } else {
        const slot = buildSlotForKey(e.key);
        if (!slot || !cityId || !unlocked) return;
        if (!e.repeat) pickTool(slot.type);
      }
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [active, suspended, tool, selectedBuildingId, cityId, unlocked, close, pickTool]);

  return {
    active, open, close, unlocked, unlock,
    city, cities, cityBuildings, options: current,
    free, setFree,
    tool, setTool, pickTool, plan, setPlan, founding,
    selectedBuilding, setSelectedBuildingId,
    buildTool, clickTile, order,
  };
}

export type CityBuilder = ReturnType<typeof useCityBuilder>;
