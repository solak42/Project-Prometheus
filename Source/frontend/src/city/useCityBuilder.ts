/** Player-directed city building: selection, build tool, hotkeys and orders. All rules live in the simulation. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api/client";
import type { BuildTool } from "../map3d/WorldScene";
import type {
  ArmyView, BuildingData, CityBuildOptions, ExecuteInterventionRequest, FactionConflictData, ObserverInterventionData, RivalryState, SettlementData, SettlementTierType, TileData, WorldMetadata,
} from "../types/simulation";
import { CITY_PAGES, buildSlotForKey, slotLabel, wallLine, whyNot, type CityPage } from "./catalog";

export type CityTool = { kind: "place"; type: string } | { kind: "found" } | { kind: "send" };

/** Waiting for the player to confirm an attack on another city. */
export interface SiegePlan {
  army: ArmyView;
  city: SettlementData;
}

const near = (a: { x: number; y: number }, x: number, y: number, reach = 1) => Math.max(Math.abs(a.x - x), Math.abs(a.y - y)) <= reach;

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
  armies: ArmyView[];
  rivalry: RivalryState | null;
  conflicts: FactionConflictData[];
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
  const { world, tiles, settlements, buildings, armies, rivalry, conflicts, selectedSettlementId, suspended } = p;
  const latest = useRef(p);
  latest.current = p;

  const [active, setActive] = useState(false);
  const [free, setFree] = useState(false);
  const [tool, setToolState] = useState<CityTool | null>(null);
  const [page, setPageState] = useState<CityPage>("town");
  const [wallStart, setWallStart] = useState<[number, number] | null>(null);
  const [wallEnd, setWallEnd] = useState<[number, number] | null>(null);
  const [selectedArmyId, setSelectedArmyId] = useState<string | null>(null);
  const [siege, setSiege] = useState<SiegePlan | null>(null);
  const setTool = useCallback((next: React.SetStateAction<CityTool | null>) => {
    setToolState(next);
    setWallStart(null);
    setWallEnd(null);
  }, []);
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

  const cityArmies = useMemo(() => armies.filter((a) => a.side === "city" && a.home_settlement_id === cityId), [armies, cityId]);
  const raiders = useMemo(() => armies.filter((a) => a.side === "raiders" && a.home_settlement_id === cityId), [armies, cityId]);
  // ── Rival kingdoms: once they act, the player leads one realm and the others lead themselves ──
  const realmId = rivalry && rivalry.level !== "off" ? rivalry.polity_id : null;
  const isRival = city !== null && realmId !== null && city.polity_id !== realmId;
  const invaders = useMemo(
    () => armies.filter((a) => a.foe && a.order !== "return" && city && (a.target_id === cityId || near(a, city.x, city.y, 8)) && a.home_settlement_id !== cityId),
    [armies, city, cityId]
  );
  /** The war between the player's realm and this one, if there is one. */
  const warWith = useCallback(
    (polityId: string | null | undefined) =>
      conflicts.find((c) => c.status === "active" && realmId && polityId && [c.polity_a_id, c.polity_b_id].includes(realmId) && [c.polity_a_id, c.polity_b_id].includes(polityId)) ?? null,
    [conflicts, realmId]
  );
  const selectedArmy = cityArmies.find((a) => a.id === selectedArmyId) ?? null;
  const setPage = useCallback(
    (next: CityPage) => {
      setPageState(next);
      setTool(null);
      setSiege(null);
      setSelectedBuildingId(null);
    },
    [setTool]
  );
  // With one army there is nothing to choose, so it takes orders straight away.
  useEffect(() => {
    if (page === "army" && !selectedArmy && cityArmies.length > 0) setSelectedArmyId(cityArmies[0].id);
  }, [page, selectedArmy, cityArmies]);

  // ── What can be built, refreshed as the city changes but never more than a few times a second ──
  const wanted = useRef("");
  wanted.current = active && unlocked && cityId && !isRival ? `${cityId}|${free}` : "";
  const lastFetch = useRef(0);
  useEffect(() => {
    if (!active || !unlocked || !cityId || isRival) {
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
  }, [active, unlocked, cityId, isRival, free, settlements, buildings, nonce]);
  const current = options?.settlement_id === cityId ? options : null;

  // ── Mode ──
  const close = useCallback(() => {
    setActive(false);
    setTool(null);
    setSiege(null);
    setSelectedBuildingId(null);
  }, [setTool]);
  const open = useCallback((settlementId?: string) => {
    const { settlements: all, selectedSettlementId: sel, onSelectSettlement, onFocusMap, rivalry: rv } = latest.current;
    const alive = all.filter((s) => s.status !== "abandoned");
    const target =
      alive.find((s) => s.id === (settlementId ?? sel)) ??
      // Without a choice: your own capital, else the biggest city.
      [...alive].sort((a, b) => Number(rv?.city_ids.includes(b.id) ?? 0) - Number(rv?.city_ids.includes(a.id) ?? 0) || b.resident_count - a.resident_count)[0];
    setActive(true);
    if (target) {
      onSelectSettlement(target.id);
      onFocusMap(target.x, target.y);
    } else {
      setTool({ kind: "found" });
    }
  }, [setTool]);
  const worldId = world?.id;
  useEffect(() => close(), [worldId, close]);
  useEffect(() => {
    setSelectedBuildingId(null);
    setSiege(null);
    setTool((t) => (t?.kind === "found" ? t : null));
  }, [cityId, setTool]);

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
  const wallTool = tool?.kind === "place" && (current?.options.find((o) => o.building_type === tool.type)?.is_wall ?? false);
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
    if (tool.kind === "send") return { model: null, highlight: [], canPlace: () => true };
    const spots = new Set((option?.tiles ?? []).map(([x, y]) => y * width + x));
    const payable = whyNot(option) === null;
    const line = wallTool && wallStart ? wallLine(...wallStart, ...(wallEnd ?? wallStart)) : undefined;
    return {
      model: tool.type,
      highlight: option?.tiles ?? [],
      line: line?.map(([x, y]) => [x, y, payable && spots.has(y * width + x)]),
      canPlace: (x, y) => payable && spots.has(y * width + x),
    };
  }, [active, unlocked, tool, option, foundable, wallTool, wallStart, wallEnd, world?.width]);

  /** The wall being drawn: sections that can stand, and what they cost together. */
  const wallPlan = useMemo(() => {
    if (!buildTool?.line || !option) return null;
    const sections = buildTool.line.filter(([, , ok]) => ok).length;
    return { sections, cost: Object.fromEntries(Object.entries(option.cost).map(([m, q]) => [m, q * sections])) };
  }, [buildTool, option]);

  // ── Army orders ──
  const command = useCallback(
    async (army: ArmyView, army_order: "go" | "stop" | "return", x?: number, y?: number, attack_city = false) => {
      setSiege(null);
      const rec = await order({ intervention_type: "command_army", target_settlement_id: army.home_settlement_id, army_id: army.id, army_order, x, y, attack_city });
      if (rec) latest.current.toast(rec.effect_summary);
    },
    [order]
  );
  /** Send an army somewhere. Marching on another city always asks first. */
  const sendArmy = useCallback(
    (army: ArmyView, x: number, y: number) => {
      const foe = latest.current.armies.some((a) => (a.side === "raiders" || a.foe) && near(a, x, y));
      const target = cities.find((c) => c.id !== army.home_settlement_id && near(c, x, y));
      if (target && !foe && !(target.polity_id && target.polity_id === city?.polity_id)) setSiege({ army, city: target });
      else void command(army, "go", x, y);
    },
    [cities, city?.polity_id, command]
  );

  const pickTool = useCallback(
    (type: string) => {
      const o = current?.options.find((it) => it.building_type === type);
      if (!current) return;
      const reason = whyNot(o);
      if (reason) {
        latest.current.toast(`${slotLabel(type)}: ${reason}`, true);
        return;
      }
      setSelectedBuildingId(null);
      setTool(tool?.kind === "place" && tool.type === type ? null : { kind: "place", type });
    },
    [current, tool, setTool]
  );

  /** Map click while building. Returns true when it was used up here. */
  const clickTile = useCallback(
    (x: number, y: number, keepTool: boolean): boolean => {
      if (!active || !unlocked) return false;
      if (tool?.kind === "send") {
        setTool(null);
        if (selectedArmy) sendArmy(selectedArmy, x, y);
        return true;
      }
      if (tool?.kind === "place" && wallTool && buildTool) {
        if (tool.type !== "gate" && !wallStart) {
          setWallStart([x, y]);
          setWallEnd([x, y]);
          return true;
        }
        const path = tool.type === "gate" ? [[x, y] as [number, number]] : wallLine(...wallStart!, x, y);
        if (!path.some(([px, py]) => buildTool.canPlace(px, py))) {
          latest.current.toast(whyNot(option) ?? "None of that land can hold a wall. Build on the green tiles.", true);
          return true;
        }
        // Shift carries on from the last corner, so a ring takes one click per side.
        setWallStart(keepTool && tool.type !== "gate" ? [x, y] : null);
        void order({ intervention_type: "place_walls", target_settlement_id: cityId, building_type: tool.type, path: path.slice(0, 64), free }).then((rec) => {
          if (rec?.parameters?.stopped) latest.current.toast(`The wall stops short. ${String(rec.parameters.stopped)}`, true);
        });
        return true;
      }
      if (tool && buildTool) {
        if (!buildTool.canPlace(x, y)) {
          const reason = tool.kind === "place" ? whyNot(option) : null;
          latest.current.toast(reason ?? (tool.kind === "found" ? "Choose free land for the new city." : "You can only build on the green tiles."), true);
          return true;
        }
        if (tool.kind === "place") {
          if (!keepTool) setTool(null);
          void order({ intervention_type: "place_building", target_settlement_id: cityId, building_type: tool.type, x, y, free });
        } else if (tool.kind === "found" && !founding) {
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
      if (page === "army") {
        const mine = cityArmies.find((a) => near(a, x, y, 0)) ?? cityArmies.find((a) => near(a, x, y));
        if (mine) setSelectedArmyId(mine.id);
        return Boolean(mine);
      }
      const hit = cityBuildings.find((b) => b.x === x && b.y === y);
      setSelectedBuildingId(hit?.id ?? null);
      return Boolean(hit);
    },
    [active, unlocked, tool, setTool, buildTool, option, wallTool, wallStart, order, cityId, free, founding, plan, cityBuildings, page, cityArmies, selectedArmy, sendArmy]
  );

  /** Right click: step back out of a tool, or give the selected army its order. */
  const rightClick = useCallback(
    (x: number, y: number) => {
      if (!active || !unlocked) return;
      if (wallStart) {
        setWallStart(null);
        setWallEnd(null);
      } else if (tool) setTool(null);
      else if (page === "army" && selectedArmy) sendArmy(selectedArmy, x, y);
    },
    [active, unlocked, wallStart, tool, setTool, page, selectedArmy, sendArmy]
  );

  const hoverTile = useCallback(
    (tile: { x: number; y: number } | null) => {
      if (wallStart && tile) setWallEnd([tile.x, tile.y]);
    },
    [wallStart]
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
        if (siege) setSiege(null);
        else if (wallStart) setWallStart(null);
        else if (tool) setTool(null);
        else if (selectedBuildingId) setSelectedBuildingId(null);
        else close();
      } else if (cityId && unlocked && !isRival && CITY_PAGES[Number(e.key) - 1]) {
        setPage(CITY_PAGES[Number(e.key) - 1].id);
      } else {
        const slot = buildSlotForKey(page, e.key);
        if (!slot || !cityId || !unlocked || isRival) return;
        if (!e.repeat) pickTool(slot.type);
      }
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [active, suspended, tool, setTool, siege, wallStart, page, setPage, selectedBuildingId, cityId, isRival, unlocked, close, pickTool]);

  return {
    active, open, close, unlocked, unlock,
    city, cities, cityBuildings, options: current,
    free, setFree,
    tool, setTool, pickTool, plan, setPlan, founding,
    selectedBuilding, setSelectedBuildingId,
    buildTool, clickTile, rightClick, hoverTile, order,
    page, setPage, wallTool, wallStart, wallPlan,
    armies: cityArmies, raiders, selectedArmy, setSelectedArmyId, command, sendArmy, siege, setSiege,
    rivalry, isRival, invaders, warWith,
  };
}

export type CityBuilder = ReturnType<typeof useCityBuilder>;
