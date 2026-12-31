import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, connectSimulationSocket, unpackTiles } from "./api/client";
import { AwakeningModal } from "./components/AwakeningModal";
import { BottomStatusBar } from "./components/BottomStatusBar";
import { ChronicleModal } from "./components/ChronicleModal";
import { CityCommandPanel } from "./components/CityCommandPanel";
import { ConfirmDialog } from "./components/ConfirmDialog";
import { DiagnosticsModal } from "./components/DiagnosticsModal";
import { FollowCard } from "./components/FollowCard";
import { FantasyMusicPlayer } from "./components/FantasyMusicPlayer";
import { FamilyTreeModal } from "./components/FamilyTreeModal";
import { GoalsModal } from "./components/GoalsModal";
import { GuideCard, loadGuide, saveGuide, type GuideMemory } from "./components/GuideCard";
import { HallOfLegendsModal } from "./components/HallOfLegendsModal";
import { InspectorPanel, type RightTab } from "./components/InspectorPanel";
import { InterventionModal } from "./components/InterventionModal";
import { LeftNavRail } from "./components/LeftNavRail";
import { NarrationModal } from "./components/NarrationModal";
import { NotificationCenter } from "./components/NotificationCenter";
import { ObservatoryModal } from "./components/ObservatoryModal";
import { TopTelemetryBar } from "./components/TopTelemetryBar";
import { SystemSettingsModal } from "./components/ui/SystemPrimitives";
import { WorldCanvas } from "./components/WorldCanvas";
import { WorldGenesisModal } from "./components/WorldGenesisModal";
import { WorldManagerModal } from "./components/WorldManagerModal";
import { useCityBuilder } from "./city/useCityBuilder";
import {
  DEFAULT_LAYOUT,
  applyPreferencesToDocument,
  loadLayoutPreferences,
  loadUserPreferences,
  resetAllInterfaceSettings,
  saveLayoutPreferences,
  saveUserPreferences,
  type LayoutPreferences,
  type UserPreferences,
} from "./design/preferences";
import type {
  ArcanaSummary,
  AutosaveStatus,
  AwakenPopulationRequest,
  BuildingData,
  CaravanData,
  ChronicleStatus,
  ChronicleSummary,
  CitizenDetailResponse,
  CivicSummary,
  ClimateHistoryPoint,
  ClimateTelemetry,
  ClockState,
  CompactMarker,
  EconomySummary,
  FactionConflictData,
  FamilyTreeResponse,
  FarmPlotData,
  GuildData,
  LabyrinthMarker,
  LegendsSummary,
  MapFrameRevisions,
  MonsterMarker,
  OtherworldSummary,
  ArmyView,
  RivalryState,
  GoalState,
  PartyMarker,
  TowerShot,
  PerformanceTelemetry,
  PolityData,
  PopulationHistoryPoint,
  PopulationSummary,
  RoadSegmentData,
  SanctuaryWardData,
  SettlementData,
  SpeciesConfig,
  SystemNotification,
  TerritoryCell,
  TileData,
  TradeRouteData,
  UnclaimedEstateMarker,
  WildlifeMarker,
  WorldDisasterData,
  WorldEvent,
  WorldFullState,
  WorldMetadata,
  WorldThemeType,
} from "./types/simulation";

const INITIAL_CLOCK: ClockState = {
  tick: 0,
  year: 1,
  season: "Spring",
  north_season: "Spring",
  south_season: "Autumn",
  day: 1,
  day_of_year: 1,
  running: false,
  speed: 1,
};

const INITIAL_CLIMATE: ClimateTelemetry = {
  mean_temperature: 0.5,
  north_temperature: 0.5,
  equator_temperature: 0.7,
  south_temperature: 0.5,
  mean_moisture: 0.5,
  mean_aridity: 0.4,
  mean_fertility: 0.5,
  mean_mana: 0.4,
  freshwater_tiles: 0,
  freshwater_total: 0,
  freezing_tiles: 0,
  arid_tiles: 0,
  lush_tiles: 0,
  renewable_total: 0,
  renewable_capacity: 0,
  renewable_ratio: 1,
  nonrenewable_total: 0,
  nonrenewable_capacity: 0,
  nonrenewable_ratio: 1,
};

const INITIAL_POPULATION: PopulationSummary = {
  total: 0,
  living: 0,
  deceased: 0,
  awakened: false,
  total_births: 0,
  active_families: 0,
  max_generation: 0,
  average_level: 1.0,
  highest_level: 1,
  highest_skill_rank: "F",
  species_living: {},
  species_deceased: {},
  life_stage_counts: {},
  generation_counts: {},
  class_counts: {},
  skill_counts: {},
  deaths_by_cause: {},
  mean_health_ratio: 1,
  mean_mana_ratio: 1,
  mean_hunger: 1,
  mean_thirst: 1,
};

const INITIAL_AUTOSAVE: AutosaveStatus = {
  interval_ticks: 30,
  seasonal_interval_ticks: 90,
  last_saved_tick: 0,
  last_save_reason: "GENESIS",
  dirty: false,
};

const INITIAL_PERF: PerformanceTelemetry = {
  avg_tick_ms: 0,
  actual_tps: 0,
  target_speed: 1,
  warning: null,
  living_count: 0,
  archived_count: 0,
};

const INITIAL_CHRONICLE: ChronicleStatus = {
  active: false,
  start_tick: 0,
  target_tick: 0,
  current_tick: 0,
  years_requested: 0,
  progress_pct: 0,
  actual_tps: 0,
};

const INITIAL_CIVIC: CivicSummary = {
  active_settlements: 0,
  abandoned_settlements: 0,
  settled_population: 0,
  nomadic_population: 0,
  total_buildings: 0,
  under_construction: 0,
  total_farms: 0,
  total_polities: 0,
  active_guilds: 0,
  total_food_reserves: 0,
  total_water_reserves: 0,
  total_harvested: 0,
  tier_counts: {},
  governance_counts: {},
  polity_type_counts: {},
};

const INITIAL_ECONOMY: EconomySummary = {
  total_currency_copper: 0,
  currency_minted_total: 0,
  currency_retired_total: 0,
  issuing_settlements: 0,
  currency_accepting_settlements: 0,
  active_markets: 0,
  active_workshops: 0,
  active_smelteries: 0,
  active_smithies: 0,
  active_trade_routes: 0,
  trade_agreements: 0,
  active_caravans: 0,
  total_items: 0,
  rarity_counts: {},
  total_trade_transactions: 0,
  total_trade_volume_copper: 0,
  total_goods_crafted: 0,
  unclaimed_estates_count: 0,
  unclaimed_copper: 0,
};

const INITIAL_ARCANA: ArcanaSummary = {
  world_theme: "high_fantasy_isekai",
  awakened_living: 0,
  awakened_adults: 0,
  living_adults: 0,
  awakening_rate_pct: 0,
  discipline_counts: {},
  spells_discovered_count: 0,
  total_spells_known: 0,
  total_spells_cast: 0,
  unique_skills_count: 0,
  enchanted_items_count: 0,
  legendary_items_count: 0,
  mythic_items_count: 0,
  heirloom_items_count: 0,
  scientific_techs_discovered: 0,
  arcane_techs_discovered: 0,
  active_research_projects: 0,
  arcane_academies_count: 0,
  arcane_guilds_count: 0,
  magitech_devices_active: 0,
  magitech_devices_dormant: 0,
  total_mana_crystal_charge: 0,
  mean_tile_mana_reserve_ratio: 1,
  lost_discoveries_count: 0,
};

export function App() {
  const [speciesList, setSpeciesList] = useState<SpeciesConfig[]>([]);
  const [worlds, setWorlds] = useState<WorldMetadata[]>([]);
  const [activeWorld, setActiveWorld] = useState<WorldMetadata | null>(null);
  const [tiles, setTiles] = useState<TileData[]>([]);
  const [markers, setMarkers] = useState<CompactMarker[]>([]);
  const [population, setPopulation] = useState<PopulationSummary>(INITIAL_POPULATION);
  const [populationHistory, setPopulationHistory] = useState<PopulationHistoryPoint[]>([]);
  const [civic, setCivic] = useState<CivicSummary>(INITIAL_CIVIC);
  const [economy, setEconomy] = useState<EconomySummary>(INITIAL_ECONOMY);
  const [arcana, setArcana] = useState<ArcanaSummary>(INITIAL_ARCANA);
  const [legends, setLegends] = useState<LegendsSummary>({
    ecosystems_initialized: false,
    wildlife_groups_alive: 0,
    wildlife_individuals_total: 0,
    monsters_alive: 0,
    monsters_defeated_total: 0,
    registered_adventurers: 0,
    retired_adventurers: 0,
    active_parties: 0,
    open_quests: 0,
    active_quests: 0,
    completed_quests: 0,
    total_escrow_copper: 0,
    labyrinth_discovered: false,
    labyrinth_deepest_cleared: 0,
    labyrinth_expeditions: 0,
    guardians_defeated: 0,
    combat_encounters_total: 0,
    combat_casualties_total: 0,
    divine_artifacts_count: 0,
    mythic_artifacts_count: 0,
    legendary_artifacts_count: 0,
    active_disasters: 0,
    diplomatic_alliances: 0,
    diplomatic_trade_pacts: 0,
    diplomatic_disputes: 0,
    adventurer_rank_counts: {},
  });
  const [wildlifeMarkers, setWildlifeMarkers] = useState<WildlifeMarker[]>([]);
  const [monsterMarkers, setMonsterMarkers] = useState<MonsterMarker[]>([]);
  const [partyMarkers, setPartyMarkers] = useState<PartyMarker[]>([]);
  const [armies, setArmies] = useState<ArmyView[]>([]);
  const [rivalry, setRivalry] = useState<RivalryState | null>(null);
  const [goal, setGoal] = useState<GoalState | null>(null);
  const [goalsOpen, setGoalsOpen] = useState(false);
  const [guide, setGuide] = useState<GuideMemory>(() => loadGuide());
  const [towerShots, setTowerShots] = useState<TowerShot[]>([]);
  const [threatGrid, setThreatGrid] = useState<number[] | null>(null);
  const [labyrinthMarker, setLabyrinthMarker] = useState<LabyrinthMarker | null>(null);
  const [disasters, setDisasters] = useState<WorldDisasterData[]>([]);
  const [otherworld, setOtherworld] = useState<OtherworldSummary | undefined>(undefined);
  const [sanctuaryWards, setSanctuaryWards] = useState<SanctuaryWardData[]>([]);
  const [unclaimedEstateMarkers, setUnclaimedEstateMarkers] = useState<UnclaimedEstateMarker[]>([]);
  const [settlements, setSettlements] = useState<SettlementData[]>([]);
  const [buildings, setBuildings] = useState<BuildingData[]>([]);
  const [farms, setFarms] = useState<FarmPlotData[]>([]);
  const [polities, setPolities] = useState<PolityData[]>([]);
  const [guilds, setGuilds] = useState<GuildData[]>([]);
  const [territoryCells, setTerritoryCells] = useState<TerritoryCell[]>([]);
  const [tradeRoutes, setTradeRoutes] = useState<TradeRouteData[]>([]);
  const [roads, setRoads] = useState<RoadSegmentData[]>([]);
  const [conflicts, setConflicts] = useState<FactionConflictData[]>([]);
  const [caravans, setCaravans] = useState<CaravanData[]>([]);
  const [selectedSettlementId, setSelectedSettlementId] = useState<string | null>(null);
  const [events, setEvents] = useState<WorldEvent[]>([]);
  const [notifications, setNotifications] = useState<SystemNotification[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [canvasFps, setCanvasFps] = useState(0);
  const [userPrefs, setUserPrefs] = useState<UserPreferences>(() => loadUserPreferences());
  const [layout, setLayout] = useState<LayoutPreferences>(() => loadLayoutPreferences());
  const [clock, setClock] = useState<ClockState>(INITIAL_CLOCK);
  const [climate, setClimate] = useState<ClimateTelemetry>(INITIAL_CLIMATE);
  const [climateHistory, setClimateHistory] = useState<ClimateHistoryPoint[]>([]);
  const [autosave, setAutosave] = useState<AutosaveStatus>(INITIAL_AUTOSAVE);
  const [performance, setPerformance] = useState<PerformanceTelemetry>(INITIAL_PERF);
  const [chronicle, setChronicle] = useState<ChronicleStatus>(INITIAL_CHRONICLE);
  const [chronicleSummary, setChronicleSummary] = useState<ChronicleSummary | null>(null);

  const [rightTab, setRightTab] = useState<RightTab>("sector");
  const [selectedCoord, setSelectedCoord] = useState<{ x: number; y: number } | null>(null);
  const [selectedCitizenId, setSelectedCitizenId] = useState<string | null>(null);
  const [selectedCitizenDetail, setSelectedCitizenDetail] = useState<CitizenDetailResponse | null>(null);
  const [followingCitizenId, setFollowingCitizenId] = useState<string | null>(null);
  const [followingFamilyId, setFollowingFamilyId] = useState<string | null>(null);
  const [focusRequest, setFocusRequest] = useState<{ x: number; y: number; nonce: number; close?: boolean } | null>(null);

  const [awakenOpen, setAwakenOpen] = useState(false);
  const [chronicleOpen, setChronicleOpen] = useState(false);
  const [genesisOpen, setGenesisOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [familyTreeOpen, setFamilyTreeOpen] = useState(false);
  const [familyTreeData, setFamilyTreeData] = useState<FamilyTreeResponse | null>(null);
  const [hallOpen, setHallOpen] = useState(false);
  const [narratorOpen, setNarratorOpen] = useState(false);
  const [observerOpen, setObserverOpen] = useState(false);
  const [observatoryOpen, setObservatoryOpen] = useState(false);
  const [worldMgrOpen, setWorldMgrOpen] = useState(false);
  const [diagnosticsOpen, setDiagnosticsOpen] = useState(false);

  const [wsConnected, setWsConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<WorldMetadata | null>(null);
  const [toast, setToast] = useState<{ text: string; isError?: boolean } | null>(null);

  const toastTimerRef = useRef<number | null>(null);
  const frameSyncInFlightRef = useRef(false);
  const lastFrameSyncTickRef = useRef<number>(-1);
  const revisionsRef = useRef<MapFrameRevisions>({
    civic: -1,
    economy: -1,
    history: -1,
    events: -1,
    threat: -1,
  });
  const wasDisconnectedRef = useRef(false);
  const activeWorldIdRef = useRef<string | null>(null);
  const selectedCitizenIdRef = useRef<string | null>(null);
  const followingCitizenIdRef = useRef<string | null>(null);
  const followingFamilyIdRef = useRef<string | null>(null);
  const rightResizeRef = useRef<{ startX: number; startWidth: number } | null>(null);

  useEffect(() => {
    applyPreferencesToDocument(userPrefs);
    saveUserPreferences(userPrefs);
  }, [userPrefs]);

  useEffect(() => {
    saveLayoutPreferences(layout);
  }, [layout]);

  const updateLayout = useCallback((patch: Partial<LayoutPreferences>) => {
    setLayout((prev) => ({ ...prev, ...patch }));
  }, []);

  const handleRightResizeStart = (e: React.MouseEvent) => {
    e.preventDefault();
    rightResizeRef.current = { startX: e.clientX, startWidth: layout.rightWidth };
    const onMove = (ev: MouseEvent) => {
      if (!rightResizeRef.current) return;
      const dx = rightResizeRef.current.startX - ev.clientX;
      const next = Math.max(300, Math.min(540, rightResizeRef.current.startWidth + dx));
      setLayout((prev) => ({ ...prev, rightWidth: next }));
    };
    const onUp = () => {
      rightResizeRef.current = null;
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  selectedCitizenIdRef.current = selectedCitizenId;
  followingCitizenIdRef.current = followingCitizenId;
  followingFamilyIdRef.current = followingFamilyId;

  const speciesMap = useMemo(() => {
    const map: Record<string, SpeciesConfig> = {};
    for (const s of speciesList) {
      map[s.id] = s;
    }
    return map;
  }, [speciesList]);

  const selectedTile = useMemo(() => {
    if (!selectedCoord || tiles.length === 0) return null;
    return tiles.find((t) => t.x === selectedCoord.x && t.y === selectedCoord.y) ?? null;
  }, [selectedCoord, tiles]);

  const showToast = useCallback((text: string, isError = false) => {
    setToast({ text, isError });
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => setToast(null), 3600);
  }, []);

  const loadCitizenDetail = useCallback(async (citizenId: string | null) => {
    if (!citizenId) {
      setSelectedCitizenDetail(null);
      return;
    }
    try {
      const detail = await api.getCitizenDetail(citizenId);
      setSelectedCitizenDetail(detail);
    } catch {
      // citizen may not exist in newly switched world
    }
  }, []);

  const applyFullState = useCallback(
    (state: WorldFullState | null) => {
      if (!state) {
        activeWorldIdRef.current = null;
        setActiveWorld(null);
        setTiles([]);
        setMarkers([]);
        setPopulation(INITIAL_POPULATION);
        setPopulationHistory([]);
        setCivic(INITIAL_CIVIC);
        setEconomy(INITIAL_ECONOMY);
        setArcana(INITIAL_ARCANA);
        setWildlifeMarkers([]);
        setMonsterMarkers([]);
        setPartyMarkers([]);
        setArmies([]);
        setRivalry(null);
        setGoal(null);
        setTowerShots([]);
        setThreatGrid(null);
        setLabyrinthMarker(null);
        setDisasters([]);
        setOtherworld(undefined);
        setSanctuaryWards([]);
        setUnclaimedEstateMarkers([]);
        setSettlements([]);
        setBuildings([]);
        setFarms([]);
        setPolities([]);
        setGuilds([]);
        setTerritoryCells([]);
        setTradeRoutes([]);
        setRoads([]);
        setConflicts([]);
        setCaravans([]);
        setSelectedSettlementId(null);
        setEvents([]);
        setNotifications([]);
        setUnreadNotifications(0);
        setClock(INITIAL_CLOCK);
        setClimate(INITIAL_CLIMATE);
        setClimateHistory([]);
        setAutosave(INITIAL_AUTOSAVE);
        setPerformance(INITIAL_PERF);
        setChronicle(INITIAL_CHRONICLE);
        setSelectedCoord(null);
        setSelectedCitizenId(null);
        setSelectedCitizenDetail(null);
        setFollowingCitizenId(null);
        setFollowingFamilyId(null);
        lastFrameSyncTickRef.current = -1;
        revisionsRef.current = { civic: -1, economy: -1, history: -1, events: -1, threat: -1 };
        return;
      }

      revisionsRef.current = { civic: -1, economy: -1, history: -1, events: -1, threat: -1 };
      // Reloading the same world (after an intervention, say) keeps what the player was looking at.
      const sameWorld = activeWorldIdRef.current === state.world.id;
      activeWorldIdRef.current = state.world.id;
      setActiveWorld(state.world);
      setTiles(state.tiles);
      const liveMarkers: CompactMarker[] = (state.citizens ?? [])
        .filter((c) => c.life_status === "alive")
        .map((c) => [c.id, c.x, c.y, c.species_id, c.life_stage, c.current_action, c.origin_kind ?? "native"]);
      setMarkers(liveMarkers);
      setPopulation(state.population ?? INITIAL_POPULATION);
      setPopulationHistory(state.population_history ?? []);
      setCivic(state.civic ?? INITIAL_CIVIC);
      setEconomy(state.economy ?? INITIAL_ECONOMY);
      setArcana(state.arcana ?? { ...INITIAL_ARCANA, world_theme: state.world.world_theme });
      if (state.legends) setLegends(state.legends);
      setWildlifeMarkers(
        (state.wildlife ?? [])
          .filter((w) => w.status === "alive" && w.group_size > 0)
          .map((w) => [w.id, w.x, w.y, w.species_id, w.diet, w.group_size, w.color])
      );
      setMonsterMarkers(
        (state.monsters ?? [])
          .filter((m) => m.status === "alive" && !m.dungeon_id)
          .map((m) => [m.id, m.x, m.y, m.species_id, m.threat_rank, m.name, m.color])
      );
      setArmies(state.armies ?? []);
      setRivalry(state.rivalry ?? null);
      setGoal(state.goal ?? null);
      setTowerShots([]);
      setPartyMarkers(
        (state.parties ?? [])
          .filter((p) => p.status !== "disbanded")
          .map((p) => [p.id, p.x, p.y, p.name, p.party_rank, p.status, p.member_ids.length])
      );
      setLabyrinthMarker(
        state.dungeon && state.dungeon.discovered
          ? [state.dungeon.id, state.dungeon.x, state.dungeon.y, state.dungeon.name, state.dungeon.deepest_floor_cleared]
          : null
      );
      setDisasters((state.disasters ?? []).filter((d) => d.status === "active"));
      setOtherworld(state.otherworld);
      setSanctuaryWards(state.sanctuary_wards ?? []);
      setUnclaimedEstateMarkers([]);
      setSettlements(state.settlements ?? []);
      setBuildings(state.buildings ?? []);
      setFarms(state.farms ?? []);
      setPolities(state.polities ?? []);
      setGuilds(state.guilds ?? []);
      setTerritoryCells(state.territory_cells ?? []);
      setTradeRoutes(state.trade_routes ?? []);
      setRoads(state.roads ?? []);
      setConflicts(state.conflicts ?? []);
      setCaravans(state.caravans ?? []);
      setSelectedSettlementId((id) => (sameWorld && state.settlements?.some((s) => s.id === id) ? id : null));
      setEvents(state.events);
      setNotifications(state.notifications ?? []);
      setClock(state.clock);
      setClimate(state.climate);
      setClimateHistory(state.climate_history);
      setAutosave(state.autosave);
      setPerformance(state.performance ?? INITIAL_PERF);
      setChronicle(state.chronicle ?? INITIAL_CHRONICLE);
      lastFrameSyncTickRef.current = state.clock.tick;

      const kept = sameWorld ? selectedCitizenIdRef.current : null;
      if (sameWorld && (!kept || state.citizens?.some((c) => c.id === kept))) {
        if (kept) void loadCitizenDetail(kept);
        return;
      }
      const cx = Math.floor(state.world.width / 2);
      const cy = Math.floor(state.world.height / 2);
      setSelectedCoord({ x: cx, y: cy });
      const firstId = state.citizens?.[0]?.id ?? null;
      setSelectedCitizenId(firstId);
      setFollowingCitizenId(null);
      setFollowingFamilyId(null);
      if (firstId) {
        void loadCitizenDetail(firstId);
      } else {
        setSelectedCitizenDetail(null);
      }
    },
    [loadCitizenDetail]
  );

  const refreshArchive = useCallback(async () => {
    const list = await api.listWorlds();
    setWorlds(list);
  }, []);

  const syncCompactFrame = useCallback(
    async (includeTiles = false, forceFullDelta = false) => {
      if (frameSyncInFlightRef.current) return;
      frameSyncInFlightRef.current = true;
      try {
        const reqRevs = forceFullDelta
          ? { civic: -1, economy: -1, history: -1, events: -1, threat: -1 }
          : revisionsRef.current;
        const frame = await api.getMapFrameDelta(reqRevs);
        if (!frame) return;
        lastFrameSyncTickRef.current = frame.tick;
        revisionsRef.current = frame.revisions;
        setMarkers(frame.markers);
        if (includeTiles) {
          try {
            const packed = await api.getPackedTiles();
            if (packed) setTiles(unpackTiles(packed));
          } catch {
            // keep last rendered tiles if packed refresh skipped
          }
        }
        setPopulation(frame.population ?? INITIAL_POPULATION);
        if (frame.population_history !== undefined) {
          setPopulationHistory(frame.population_history);
        }
        setCivic(frame.civic ?? INITIAL_CIVIC);
        if (frame.economy) setEconomy(frame.economy);
        if (frame.arcana) setArcana(frame.arcana);
        if (frame.legends) setLegends(frame.legends);
        if (frame.wildlife_markers) setWildlifeMarkers(frame.wildlife_markers);
        if (frame.monster_markers) setMonsterMarkers(frame.monster_markers);
        if (frame.party_markers) setPartyMarkers(frame.party_markers);
        // Most worlds have no armies: keep the same empty list so nothing redraws for it.
        const { armies: marching = [], tower_shots: shots = [] } = frame;
        setArmies((old) => (old.length === 0 && marching.length === 0 ? old : marching));
        if (frame.rivalry) setRivalry((old) => (JSON.stringify(old) === JSON.stringify(frame.rivalry) ? old : frame.rivalry!));
        if (frame.goal) setGoal((old) => (JSON.stringify(old) === JSON.stringify(frame.goal) ? old : frame.goal!));
        setTowerShots((old) => (old.length === 0 && shots.length === 0 ? old : shots));
        if (frame.threat_grid !== undefined) setThreatGrid(frame.threat_grid ?? null);
        if (frame.labyrinth_marker !== undefined) setLabyrinthMarker(frame.labyrinth_marker ?? null);
        if (frame.disasters) setDisasters(frame.disasters);
        if (frame.otherworld) setOtherworld(frame.otherworld);
        if (frame.sanctuary_wards) setSanctuaryWards(frame.sanctuary_wards);
        if (frame.unclaimed_estate_markers) setUnclaimedEstateMarkers(frame.unclaimed_estate_markers);
        if (frame.settlements !== undefined) setSettlements(frame.settlements);
        if (frame.buildings !== undefined) setBuildings(frame.buildings);
        if (frame.farms !== undefined) setFarms(frame.farms);
        if (frame.polities !== undefined) setPolities(frame.polities);
        if (frame.guilds !== undefined) setGuilds(frame.guilds);
        if (frame.territory_cells !== undefined) setTerritoryCells(frame.territory_cells);
        if (frame.trade_routes !== undefined) setTradeRoutes(frame.trade_routes);
        if (frame.roads !== undefined) setRoads(frame.roads);
        if (frame.conflicts !== undefined) setConflicts(frame.conflicts);
        if (frame.caravans) setCaravans(frame.caravans);
        setClock(frame.clock);
        setClimate(frame.climate);
        if (frame.events !== undefined) setEvents(frame.events);
        if (frame.climate_history !== undefined) setClimateHistory(frame.climate_history);
        setAutosave(frame.autosave);
        setPerformance(frame.performance ?? INITIAL_PERF);
        setChronicle(frame.chronicle ?? INITIAL_CHRONICLE);
        if (frame.notifications !== undefined) setNotifications(frame.notifications);
        setActiveWorld((prev) =>
          prev && prev.id === frame.world_id
            ? {
                ...prev,
                current_tick: frame.tick,
                summary: frame.summary,
                simulation_hash: frame.simulation_hash,
              }
            : prev
        );
        if (selectedCitizenIdRef.current) {
          void loadCitizenDetail(selectedCitizenIdRef.current);
        }
        // Cross-generational Follow Bloodline auto-handoff if currently followed soul passed away
        if (followingFamilyIdRef.current && followingCitizenIdRef.current) {
          const stillAlive = frame.markers.some((m) => m[0] === followingCitizenIdRef.current);
          if (!stillAlive) {
            void api
              .getBloodlineLineageSummary(followingFamilyIdRef.current)
              .then((lin) => {
                if (lin.recommended_follow_citizen_id) {
                  setFollowingCitizenId(lin.recommended_follow_citizen_id);
                  setSelectedCitizenId(lin.recommended_follow_citizen_id);
                  void loadCitizenDetail(lin.recommended_follow_citizen_id);
                }
              })
              .catch(() => {});
          }
        }
      } catch {
        // ignore transient sync error
      } finally {
        frameSyncInFlightRef.current = false;
      }
    },
    [loadCitizenDetail]
  );

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const [species, active, list] = await Promise.all([
          api.listSpecies(),
          api.getActiveWorld(),
          api.listWorlds(),
        ]);
        if (!mounted) return;
        setSpeciesList(species);
        setWorlds(list);
        applyFullState(active);
      } catch (err) {
        if (!mounted) return;
        showToast(err instanceof Error ? err.message : "Failed to connect to local backend", true);
      }
    })();

    return () => {
      mounted = false;
    };
  }, [applyFullState, showToast]);

  useEffect(() => {
    const disconnect = connectSimulationSocket(
      (message) => {
        setClock(message.clock);
        if (message.climate) setClimate(message.climate);
        if (message.population) setPopulation(message.population);
        if (message.civic) setCivic(message.civic);
        if (message.economy) setEconomy(message.economy);
        if (message.arcana) setArcana(message.arcana);
        if (message.legends) setLegends(message.legends);
        if (message.autosave) setAutosave(message.autosave);
        if (message.performance) setPerformance(message.performance);
        if (message.chronicle) setChronicle(message.chronicle);

        if (message.type === "world_changed") {
          void api
            .getActiveWorld()
            .then((state) => applyFullState(state))
            .catch(() => {});
          void refreshArchive().catch(() => {});
          return;
        }

        if (message.type === "chronicle_complete") {
          if (message.summary) {
            setChronicleSummary(message.summary);
          }
          void syncCompactFrame(true);
          void refreshArchive().catch(() => {});
          showToast(
            message.summary
              ? `Chronicle finished: Year ${message.summary.start_year}→${message.summary.end_year} (+${message.summary.births} births)`
              : "Chronicle Mode completed."
          );
          return;
        }

        if (message.type === "chronicle_progress") {
          return;
        }

        if (message.new_notifications && message.new_notifications.length > 0) {
          setNotifications((prev) => [...message.new_notifications!.slice().reverse(), ...prev].slice(0, 500));
        }

        const tickDelta = Math.abs(message.clock.tick - lastFrameSyncTickRef.current);
        const includeTiles = message.season_changed === true || tickDelta >= 5 || !message.clock.running;
        if ((message.season_changed || !message.clock.running || tickDelta >= 2) && message.world_id) {
          void syncCompactFrame(includeTiles);
          if (message.season_changed || (message.autosave && !message.autosave.dirty)) {
            void refreshArchive().catch(() => {});
          }
        }
      },
      (connected) => {
        setWsConnected(connected);
        if (!connected) {
          wasDisconnectedRef.current = true;
        } else if (wasDisconnectedRef.current) {
          wasDisconnectedRef.current = false;
          revisionsRef.current = { civic: -1, economy: -1, history: -1, events: -1, threat: -1 };
          void syncCompactFrame(true, true);
        }
      }
    );

    return disconnect;
  }, [applyFullState, refreshArchive, syncCompactFrame, showToast]);

  const handleInitializeEcosystems = async (worldId: string) => {
    setBusy(true);
    try {
      const updated = await api.initializeEcosystems(worldId, true);
      applyFullState(updated);
      await refreshArchive();
      showToast(`Legends ecosystems activated for '${updated.world.name}'!`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to initialize Legends ecosystems", true);
    } finally {
      setBusy(false);
    }
  };

  const handleCreateWorld = async (
    name: string,
    seed: string,
    worldTheme: WorldThemeType,
    otherworldEnabled?: boolean,
    worldSize = 64,
    confirmedLargeWorld = false
  ) => {
    setBusy(true);
    try {
      const created = await api.createWorld(
        name,
        seed,
        worldTheme,
        otherworldEnabled,
        worldSize,
        worldSize,
        confirmedLargeWorld
      );
      applyFullState(created);
      setRightTab("sector");
      await refreshArchive();
      showToast(
        `Initialized '${created.world.name}' (${created.world.width}×${created.world.height}) [seed: ${created.world.seed}]`
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "World generation failed", true);
    } finally {
      setBusy(false);
    }
  };

  const handleAwaken = async (payload: AwakenPopulationRequest) => {
    if (!activeWorld) return;
    setBusy(true);
    try {
      const awakened = await api.awakenWorld(activeWorld.id, payload);
      setAwakenOpen(false);
      applyFullState(awakened);
      setRightTab("bloodlines");
      await refreshArchive();
      showToast(`Awakened ${awakened.citizens.length} First Generation souls in '${awakened.world.name}'`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Awakening failed", true);
    } finally {
      setBusy(false);
    }
  };

  const handleLoadWorld = async (worldId: string) => {
    setBusy(true);
    try {
      const loaded = await api.loadWorld(worldId);
      applyFullState(loaded);
      await refreshArchive();
      showToast(`Restored '${loaded.world.name}' at tick ${loaded.clock.tick}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load world", true);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveWorld = async () => {
    if (!activeWorld) return;
    setBusy(true);
    try {
      const saved = await api.saveWorld(activeWorld.id);
      setActiveWorld(saved.world);
      setEvents(saved.events);
      setAutosave(saved.autosave);
      await refreshArchive();
      showToast(`Snapshot archived at tick ${saved.world.current_tick}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Save failed", true);
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeleteTarget(null);
    setBusy(true);
    try {
      const res = await api.deleteWorld(target.id);
      if (res.was_active) {
        applyFullState(null);
      }
      await refreshArchive();
      showToast(`Deleted world '${target.name}' from SQLite archive`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed", true);
    } finally {
      setBusy(false);
    }
  };

  const handleToggleRun = async () => {
    if (!activeWorld) return;
    try {
      const next = await api.controlSimulation(clock.running ? "pause" : "resume");
      setClock(next);
      if (!next.running) {
        await syncCompactFrame(true);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Clock control failed", true);
    }
  };

  const handleStep = async () => {
    if (!activeWorld) return;
    try {
      const next = await api.controlSimulation("step");
      setClock(next);
      await syncCompactFrame(true);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Step failed", true);
    }
  };

  const handleSetSpeed = async (speed: number) => {
    if (!activeWorld) return;
    try {
      const next = await api.controlSimulation("set_speed", { speed });
      setClock(next);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Speed change failed", true);
    }
  };

  const handleSetAutosaveInterval = async (interval: number) => {
    if (!activeWorld) return;
    try {
      await api.controlSimulation("set_autosave", { autosave_interval: interval });
      setAutosave((prev) => ({ ...prev, interval_ticks: interval }));
      showToast(
        interval === 0
          ? "Autosave set to seasonal only (every 90 ticks)"
          : `Autosave set to every ${interval} ticks (+ seasonal 90-tick backup)`
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Autosave setting failed", true);
    }
  };

  const handleStartChronicle = async (years: number) => {
    try {
      const st = await api.startChronicle(years);
      setChronicle(st);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Chronicle Mode failed to start", true);
    }
  };

  const handleCancelChronicle = async () => {
    try {
      const st = await api.cancelChronicle();
      setChronicle(st);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Cancel failed", true);
    }
  };

  const handleSelectCitizenId = useCallback(
    (citizenId: string, coords?: { x: number; y: number }) => {
      setSelectedCitizenId(citizenId);
      if (coords) {
        setSelectedCoord(coords);
      }
      setRightTab("status");
      void loadCitizenDetail(citizenId);
    },
    [loadCitizenDetail]
  );

  const handleOpenFamilyTree = useCallback(
    async (citizenId: string) => {
      try {
        const tree = await api.getFamilyTree(citizenId);
        setFamilyTreeData(tree);
        setFamilyTreeOpen(true);
      } catch (err) {
        showToast(err instanceof Error ? err.message : "Failed to load Family Tree", true);
      }
    },
    [showToast]
  );

  const handleSelectTile = (tile: TileData) => {
    setSelectedCoord({ x: tile.x, y: tile.y });
    setRightTab("sector");
  };

  const handleSelectSettlementFromMap = (settlementId: string) => {
    setSelectedSettlementId(settlementId);
    setRightTab("civic");
  };

  const followCitizen = (citizenId: string) => {
    setFollowingCitizenId(citizenId);
    setSelectedCitizenId(citizenId);
    void loadCitizenDetail(citizenId);
  };
  const stopFollowing = () => {
    setFollowingCitizenId(null);
    setFollowingFamilyId(null);
  };
  const handleToggleFollow = (citizenId: string) => (followingCitizenId === citizenId ? stopFollowing() : followCitizen(citizenId));
  /** Someone with a life ahead of them, if there is anyone. */
  const followSomeone = () => {
    const others = markers.filter((m) => m[0] !== followingCitizenId);
    const young = others.filter((m) => m[4] === "adulthood" || m[4] === "adolescence");
    const pool = young.length > 0 ? young : others;
    if (pool.length === 0) return;
    if (builder.active) builder.close();
    followCitizen(pool[Math.floor(Math.random() * pool.length)][0]);
  };

  const handleToggleFollowBloodline = useCallback(
    async (familyId: string) => {
      if (followingFamilyIdRef.current === familyId) {
        setFollowingFamilyId(null);
        showToast("Stopped following bloodline.");
        return;
      }
      try {
        const lin = await api.getBloodlineLineageSummary(familyId);
        setFollowingFamilyId(familyId);
        if (lin.recommended_follow_citizen_id) {
          setFollowingCitizenId(lin.recommended_follow_citizen_id);
          setSelectedCitizenId(lin.recommended_follow_citizen_id);
          setRightTab("status");
          void loadCitizenDetail(lin.recommended_follow_citizen_id);
          const heir = lin.members.find((m) => m.citizen_id === lin.recommended_follow_citizen_id);
          if (heir) {
            setFocusRequest({ x: heir.x, y: heir.y, nonce: Date.now() });
          }
          const houseLabel = lin.surname.startsWith("House ") ? lin.surname : `House ${lin.surname}`;
          showToast(
            `Following ${houseLabel} across generations (${lin.living_count} living, Gen ${lin.max_generation}).`
          );
        } else {
          const houseLabel = lin.surname.startsWith("House ") ? lin.surname : `House ${lin.surname}`;
          showToast(`${houseLabel} has no living descendants left to follow.`, true);
        }
      } catch (err) {
        showToast(err instanceof Error ? err.message : "Failed to follow bloodline", true);
      }
    },
    [loadCitizenDetail, showToast]
  );

  const handleObserverStateMutated = useCallback(async () => {
    const fresh = await api.getActiveWorld();
    applyFullState(fresh);
    await refreshArchive();
  }, [applyFullState, refreshArchive]);

  const anyModalOpen =
    settingsOpen ||
    goalsOpen ||
    genesisOpen ||
    diagnosticsOpen ||
    worldMgrOpen ||
    observatoryOpen ||
    observerOpen ||
    narratorOpen ||
    hallOpen ||
    familyTreeOpen ||
    chronicleOpen ||
    awakenOpen ||
    deleteTarget !== null;

  const focusMap = useCallback((x: number, y: number) => setFocusRequest({ x, y, nonce: Date.now() }), []);
  const focusCity = useCallback((x: number, y: number) => setFocusRequest({ x, y, nonce: Date.now(), close: true }), []);
  const builder = useCityBuilder({
    world: activeWorld,
    tiles,
    settlements,
    buildings,
    armies,
    rivalry,
    conflicts,
    selectedSettlementId,
    suspended: anyModalOpen,
    onSelectSettlement: handleSelectSettlementFromMap,
    onFocusMap: focusCity,
    sync: syncCompactFrame,
    reloadWorld: handleObserverStateMutated,
    toast: showToast,
  });
  const { open: openBuilder } = builder;
  const updateGuide = useCallback((next: GuideMemory) => {
    setGuide(next);
    saveGuide(next);
  }, []);

  // Global keyboard shortcuts (ignored when typing in inputs/textareas/selects)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select" || target?.isContentEditable) {
        return;
      }
      if (e.key === "Escape") {
        if (settingsOpen) setSettingsOpen(false);
        else if (goalsOpen) setGoalsOpen(false);
        else if (genesisOpen) setGenesisOpen(false);
        else if (diagnosticsOpen) setDiagnosticsOpen(false);
        else if (worldMgrOpen) setWorldMgrOpen(false);
        else if (observatoryOpen) setObservatoryOpen(false);
        else if (observerOpen) setObserverOpen(false);
        else if (narratorOpen) setNarratorOpen(false);
        else if (hallOpen) setHallOpen(false);
        else if (familyTreeOpen) setFamilyTreeOpen(false);
        else if (chronicleOpen) setChronicleOpen(false);
        else if (awakenOpen) setAwakenOpen(false);
        else if (layout.fullscreenMap) updateLayout({ fullscreenMap: false });
        return;
      }
      if (anyModalOpen) return;

      if (e.code === "Space" && activeWorld && !busy && !chronicle.active) {
        e.preventDefault();
        void handleToggleRun();
      } else if (e.key === "." && activeWorld && !busy && !chronicle.active) {
        e.preventDefault();
        void handleStep();
      } else if ((e.key === "b" || e.key === "B") && activeWorld && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        openBuilder();
      } else if (e.key === "f" || e.key === "F") {
        if (!e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          updateLayout({ fullscreenMap: !layout.fullscreenMap });
        }
      } else if (e.key === "n" || e.key === "N") {
        if (!e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          updateLayout({ notifCollapsed: !layout.notifCollapsed });
        }
      } else if (e.key === "i" || e.key === "I") {
        if (!e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          updateLayout({ rightCollapsed: !layout.rightCollapsed });
        }
      } else if (e.key === "t" || e.key === "T") {
        if (!e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          updateLayout({ telemetryOpen: !layout.telemetryOpen });
        }
      } else if (e.shiftKey && (e.key === "R" || e.key === "r")) {
        e.preventDefault();
        setLayout(DEFAULT_LAYOUT);
        showToast("Dashboard layout reset to defaults.");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    activeWorld,
    anyModalOpen,
    awakenOpen,
    busy,
    chronicle.active,
    chronicleOpen,
    openBuilder,
    diagnosticsOpen,
    familyTreeOpen,
    genesisOpen,
    hallOpen,
    handleStep,
    handleToggleRun,
    layout.fullscreenMap,
    layout.notifCollapsed,
    layout.rightCollapsed,
    layout.telemetryOpen,
    narratorOpen,
    observatoryOpen,
    observerOpen,
    settingsOpen,
    goalsOpen,
    showToast,
    updateLayout,
    worldMgrOpen,
  ]);

  const showRightInspector = !layout.fullscreenMap && !layout.rightCollapsed;

  return (
    <div className={`terminal-shell v101-shell ${layout.fullscreenMap ? "fullscreen-map" : ""}`}>
      <TopTelemetryBar
        world={activeWorld}
        worlds={worlds}
        clock={clock}
        population={population}
        civic={civic}
        autosave={autosave}
        chronicle={chronicle}
        busy={busy}
        onSelectWorld={handleLoadWorld}
        onToggleRun={handleToggleRun}
        onStep={handleStep}
        onSetSpeed={handleSetSpeed}
        onSetAutosaveInterval={handleSetAutosaveInterval}
        onSave={handleSaveWorld}
        onOpenChronicle={() => setChronicleOpen(true)}
        onOpenGenesis={() => setGenesisOpen(true)}
        onOpenWorldManager={() => setWorldMgrOpen(true)}
        onOpenHallOfLegends={() => setHallOpen(true)}
        onOpenNarrator={() => setNarratorOpen(true)}
        onOpenObserverConsole={() => setObserverOpen(true)}
        onOpenObservatory={() => setObservatoryOpen(true)}
        onOpenDiagnostics={() => setDiagnosticsOpen(true)}
        onOpenSettings={() => setSettingsOpen(true)}
        onResetInterface={() => {
          const reset = resetAllInterfaceSettings();
          setUserPrefs(reset.prefs);
          setLayout(reset.layout);
          showToast("Interface settings reset to Realm Awakening defaults (worlds untouched).");
        }}
      />

      <div className="v101-workspace">
        {!layout.fullscreenMap && (
          <LeftNavRail
            world={activeWorld}
            clock={clock}
            climate={climate}
            population={population}
            civic={civic}
            economy={economy}
            legends={legends}
            otherworld={
              otherworld ?? {
                otherworld_enabled: activeWorld?.otherworld_enabled ?? false,
                observer_mode: activeWorld?.observer_mode ?? "observe_only",
                intervention_count: 0,
                otherworlders_living: 0,
                otherworlders_total: 0,
                summoned_total: 0,
                reincarnated_total: 0,
                transmigrated_total: 0,
                active_sanctuaries: 0,
                unclaimed_expedition_estates: 0,
                hall_of_legends_count: 0,
                chronicles_count: 0,
                observer_resources_granted: 0,
                observer_mana_injected: 0,
                observer_mana_drained: 0,
                expedition_estates_recovered: 0,
              }
            }
            telemetryOpen={layout.telemetryOpen}
            fullscreenMap={layout.fullscreenMap}
            busy={busy}
            onToggleTelemetry={() => updateLayout({ telemetryOpen: !layout.telemetryOpen })}
            onToggleFullscreen={() => updateLayout({ fullscreenMap: !layout.fullscreenMap })}
            onOpenGenesis={() => setGenesisOpen(true)}
            onOpenWorldManager={() => setWorldMgrOpen(true)}
            onOpenAwakening={() => setAwakenOpen(true)}
            onInitializeLegends={() => activeWorld && void handleInitializeEcosystems(activeWorld.id)}
            onOpenObservatory={() => setObservatoryOpen(true)}
            onOpenHallOfLegends={() => setHallOpen(true)}
            onOpenGoals={() => setGoalsOpen(true)}
            onOpenNarrator={() => setNarratorOpen(true)}
            onOpenObserverConsole={() => setObserverOpen(true)}
            onOpenDiagnostics={() => setDiagnosticsOpen(true)}
            onOpenSettings={() => setSettingsOpen(true)}
          />
        )}

        <main className="v101-center-stage">
          <div className="v101-map-pane">
            <WorldCanvas
              world={activeWorld}
              tiles={tiles}
              markers={markers}
              wildlifeMarkers={wildlifeMarkers}
              monsterMarkers={monsterMarkers}
              partyMarkers={partyMarkers}
              armies={armies}
              towerShots={towerShots}
              threatGrid={threatGrid}
              labyrinthMarker={labyrinthMarker}
              disasters={disasters}
              sanctuaryWards={sanctuaryWards}
              unclaimedEstateMarkers={unclaimedEstateMarkers}
              settlements={settlements}
              buildings={buildings}
              farms={farms}
              polities={polities}
              territoryCells={territoryCells}
              tradeRoutes={tradeRoutes}
              roads={roads}
              conflicts={conflicts}
              caravans={caravans}
              speciesMap={speciesMap}
              selectedTile={selectedTile}
              selectedCitizenId={selectedCitizenId}
              selectedSettlementId={selectedSettlementId}
              followingCitizenId={followingCitizenId}
              focusRequest={focusRequest}
              builder={builder}
              onSelectTile={handleSelectTile}
              onSelectCitizenId={handleSelectCitizenId}
              onSelectSettlementId={handleSelectSettlementFromMap}
              onFpsSample={setCanvasFps}
              worldSounds={userPrefs.worldSounds}
              onFollowSomeone={() => (followingCitizenId ? stopFollowing() : followSomeone())}
              onToggleSounds={() => setUserPrefs((p) => ({ ...p, worldSounds: !p.worldSounds }))}
            />
            {followingCitizenId && !builder.active && (
              <FollowCard citizenId={followingCitizenId} tick={clock.tick} onFollow={followCitizen} onSomeoneElse={followSomeone} onStop={stopFollowing} />
            )}
            {activeWorld?.awakened && (
              <GuideCard
                key={activeWorld.id}
                worldId={activeWorld.id}
                builder={builder}
                buildings={buildings}
                armies={armies}
                goal={goal}
                running={clock.running}
                memory={guide}
                onMemory={updateGuide}
                onRun={() => void handleToggleRun()}
                onOpenGoals={() => setGoalsOpen(true)}
              />
            )}
          </div>

          {builder.active && (
            <CityCommandPanel
              builder={builder}
              running={clock.running}
              tick={clock.tick}
              onToggleRun={() => void handleToggleRun()}
              onSelectSettlement={handleSelectSettlementFromMap}
              onFocusMap={focusCity}
            />
          )}
          {!layout.fullscreenMap && !builder.active && (
            <div className="v11-bottom-dock">
              <div className="v11-bottom-chronicle">
                <NotificationCenter
                  worldId={activeWorld?.id ?? null}
                  notifications={notifications}
                  height={layout.notifHeight}
                  collapsed={layout.notifCollapsed}
                  soundEnabled={userPrefs.soundAlerts}
                  onResizeHeight={(nextHeight) => updateLayout({ notifHeight: nextHeight })}
                  onToggleCollapse={() => updateLayout({ notifCollapsed: !layout.notifCollapsed })}
                  onInspectCitizen={(cid) => handleSelectCitizenId(cid)}
                  onUnreadCountChange={setUnreadNotifications}
                />
              </div>
              {!layout.notifCollapsed && (
                <aside
                  className="v11-bottom-context"
                  style={{ height: layout.notifHeight }}
                  aria-label="Contextual World Telemetry Deck"
                >
                  <div className="v11-ctx-header">
                    <span className="micro-label">REALM TELEMETRY &amp; QUICK DECK</span>
                    <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                      <FantasyMusicPlayer currentBiome={selectedTile?.biome ?? null} />
                      <button
                        type="button"
                        className="btn btn-xs btn-subtle"
                        onClick={() => setObservatoryOpen(true)}
                      >
                        Population Observatory
                      </button>
                    </div>
                  </div>
                  <div className="v11-ctx-grid mono-value">
                    <div className="v11-ctx-cell">
                      <span className="muted">LIVING / ARCHIVED</span>
                      <strong>
                        {population.living} / {population.deceased}
                      </strong>
                    </div>
                    <div className="v11-ctx-cell">
                      <span className="muted">SETTLEMENTS / ROADS</span>
                      <strong>
                        {civic.active_settlements} / {roads.filter((r) => r.status !== "abandoned").length}
                      </strong>
                    </div>
                    <div className="v11-ctx-cell">
                      <span className="muted">ACTIVE CONFLICTS</span>
                      <strong className={conflicts.some((c) => c.status === "active") ? "text-amber" : ""}>
                        {conflicts.filter((c) => c.status === "active").length} ({conflicts.length} total)
                      </strong>
                    </div>
                    <div className="v11-ctx-cell">
                      <span className="muted">CLIMATE / FPS</span>
                      <strong>
                        {clock.season.toUpperCase()} · {canvasFps} FPS
                      </strong>
                    </div>
                  </div>
                </aside>
              )}
            </div>
          )}
        </main>

        {showRightInspector && (
          <>
            <div
              className="v101-right-resizer"
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize Inspector Panel"
              onMouseDown={handleRightResizeStart}
              title="Drag to resize Inspector"
            />
            <div
              className="v101-right-inspector-wrap"
              style={{ width: `${layout.rightWidth}px` }}
            >
              <InspectorPanel
                activeTab={rightTab}
                onSelectTab={setRightTab}
                world={activeWorld}
                tick={clock.tick}
                selectedTile={selectedTile}
                climate={climate}
                climateHistory={climateHistory}
                populationHistory={populationHistory}
                events={events}
                population={population}
                civic={civic}
                economy={economy}
                arcana={arcana}
                legends={legends}
                busy={busy}
                settlements={settlements}
                polities={polities}
                guilds={guilds}
                tradeRoutes={tradeRoutes}
                roads={roads}
                conflicts={conflicts}
                caravans={caravans}
                selectedSettlementId={selectedSettlementId}
                speciesList={speciesList}
                speciesMap={speciesMap}
                selectedCitizenId={selectedCitizenId}
                selectedCitizenDetail={selectedCitizenDetail}
                followingCitizenId={followingCitizenId}
                followingFamilyId={followingFamilyId}
                onSelectCitizenId={handleSelectCitizenId}
                onSelectSettlementId={setSelectedSettlementId}
                onToggleFollow={handleToggleFollow}
                onToggleFollowBloodline={handleToggleFollowBloodline}
                onFocusMap={focusMap}
                onManageCity={openBuilder}
                onOpenFamilyTree={handleOpenFamilyTree}
                onInitializeEcosystems={handleInitializeEcosystems}
              />
            </div>
          </>
        )}
      </div>

      <BottomStatusBar
        world={activeWorld}
        wsConnected={wsConnected}
        performance={performance}
        autosave={autosave}
        canvasFps={canvasFps}
        themeId={userPrefs.theme}
        notifCollapsed={layout.notifCollapsed}
        unreadNotifications={unreadNotifications}
        rightCollapsed={layout.rightCollapsed}
        fullscreenMap={layout.fullscreenMap}
        onToggleNotif={() => updateLayout({ notifCollapsed: !layout.notifCollapsed })}
        onToggleRight={() => updateLayout({ rightCollapsed: !layout.rightCollapsed })}
        onToggleFullscreen={() => updateLayout({ fullscreenMap: !layout.fullscreenMap })}
        onOpenSettings={() => setSettingsOpen(true)}
      />

      <WorldGenesisModal
        open={genesisOpen}
        busy={busy}
        onCreateWorld={handleCreateWorld}
        onClose={() => setGenesisOpen(false)}
      />

      <SystemSettingsModal
        open={settingsOpen}
        prefs={userPrefs}
        onChangePrefs={setUserPrefs}
        onResetLayout={() => {
          const reset = resetAllInterfaceSettings();
          setUserPrefs(reset.prefs);
          setLayout(reset.layout);
          showToast("Interface settings reset to Realm Awakening defaults (worlds untouched).");
        }}
        onClose={() => setSettingsOpen(false)}
      />

      <AwakeningModal
        open={awakenOpen}
        world={activeWorld}
        allSpecies={speciesList}
        busy={busy}
        onConfirm={handleAwaken}
        onCancel={() => setAwakenOpen(false)}
      />

      <ChronicleModal
        open={chronicleOpen}
        world={activeWorld}
        status={chronicle}
        summary={chronicleSummary}
        onStart={handleStartChronicle}
        onCancelRun={handleCancelChronicle}
        onClose={() => setChronicleOpen(false)}
      />

      <FamilyTreeModal
        open={familyTreeOpen}
        tree={familyTreeData}
        speciesMap={speciesMap}
        onSelectCitizenId={(cid) => handleSelectCitizenId(cid)}
        onClose={() => setFamilyTreeOpen(false)}
      />

      <HallOfLegendsModal
        open={hallOpen}
        onClose={() => setHallOpen(false)}
        onSelectCitizen={(cid) => handleSelectCitizenId(cid)}
        onOpenFamilyTree={(cid) => void handleOpenFamilyTree(cid)}
        onFollowBloodline={(fid) => void handleToggleFollowBloodline(fid)}
      />

      {activeWorld && (
        <NarrationModal
          open={narratorOpen}
          worldId={activeWorld.id}
          worldName={activeWorld.name}
          selectedCitizen={selectedCitizenDetail?.citizen ?? null}
          settlements={settlements}
          onClose={() => setNarratorOpen(false)}
        />
      )}

      {activeWorld && (
        <InterventionModal
          open={observerOpen}
          world={activeWorld}
          otherworldSummary={otherworld}
          selectedCitizen={selectedCitizenDetail?.citizen ?? null}
          settlements={settlements}
          selectedCoords={selectedCoord}
          onClose={() => setObserverOpen(false)}
          onStateMutated={handleObserverStateMutated}
        />
      )}

      <GoalsModal
        open={goalsOpen}
        builder={builder}
        goal={goal}
        onClose={() => setGoalsOpen(false)}
        onStartGuide={() => {
          setGoalsOpen(false);
          updateGuide({ ...guide, mode: "on", folded: false, done: { ...guide.done, [activeWorld?.id ?? ""]: [] } });
        }}
      />

      <ObservatoryModal
        open={observatoryOpen}
        world={activeWorld}
        onClose={() => setObservatoryOpen(false)}
      />

      <WorldManagerModal
        open={worldMgrOpen}
        worlds={worlds}
        activeWorld={activeWorld}
        onClose={() => setWorldMgrOpen(false)}
        onLoadWorld={handleLoadWorld}
        onWorldsChanged={async (newActiveState) => {
          if (newActiveState !== undefined) {
            applyFullState(newActiveState);
          } else {
            const fresh = await api.getActiveWorld();
            applyFullState(fresh);
          }
          await refreshArchive();
        }}
      />

      <DiagnosticsModal
        open={diagnosticsOpen}
        onClose={() => setDiagnosticsOpen(false)}
      />

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Confirm World Deletion"
        description={
          deleteTarget
            ? `Permanently delete '${deleteTarget.name}' (seed: ${deleteTarget.seed}) and all tiles, citizens, bloodlines, and history from local SQLite storage? This action cannot be undone.`
            : ""
        }
        confirmLabel="Delete World"
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />

      {toast && (
        <div className={`toast-banner ${toast.isError ? "error" : ""}`} role="status">
          {toast.text}
        </div>
      )}
    </div>
  );
}

export default App;
