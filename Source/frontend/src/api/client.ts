import type {
  AdventurerPartyData,
  ArcanaSummary,
  AwakenPopulationRequest,
  BackupInfoData,
  BestiaryResponse,
  BiomeType,
  BloodlineLineageSummary,
  CaravanData,
  ChronicleEntryData,
  ChronicleStatus,
  ChronicleSummary,
  CitizenData,
  CityBuildOptions,
  GoalChoice,
  CitizenDetailResponse,
  CivilizationAnalyticsResponse,
  ClockState,
  CombatRecordData,
  CompactMapFrame,
  DeathRecordsResponse,
  DiplomaticRelationData,
  DungeonStateResponse,
  EconomySummary,
  EventSearchResponse,
  ExecuteInterventionRequest,
  FamilyTreeResponse,
  GenerateChronicleRequest,
  GuildData,
  HallOfLegendsEntryData,
  HistoricalDiscoveryRecord,
  ImportArchiveResponse,
  ItemInstance,
  LegendsSummary,
  MagitechDeviceData,
  MapFrameDeltaResponse,
  MapFrameRevisions,
  MarketTransactionData,
  ObserverInterventionData,
  ObserverModeType,
  OllamaStatusResponse,
  OtherworldBackgroundDef,
  OtherworldSummary,
  OtherworldTraitDef,
  OtherworlderRecordData,
  PackedTilesResponse,
  PaginatedCitizensResponse,
  PolityData,
  QuestData,
  ResearchProjectData,
  ResourceType,
  SaveWorldResponse,
  SeasonalConditionType,
  SettlementData,
  SettlementDetailResponse,
  SpeciesConfig,
  SystemDiagnosticsResponse,
  SystemNotification,
  TerritoryCell,
  TileData,
  TimelineComparisonResponse,
  TradeRouteData,
  UnclaimedEstateData,
  WaterKindType,
  WorldCheckpointData,
  WorldDisasterData,
  WorldFullState,
  WorldMetadata,
  WorldThemeType,
  WsMessage,
} from "../types/simulation";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const err = (await response.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export const api = {
  listSpecies(theme?: WorldThemeType): Promise<SpeciesConfig[]> {
    const query = theme ? `?theme=${encodeURIComponent(theme)}` : "";
    return requestJson<SpeciesConfig[]>(`/api/species${query}`);
  },

  listWorlds(): Promise<WorldMetadata[]> {
    return requestJson<WorldMetadata[]>("/api/worlds");
  },

  getActiveWorld(): Promise<WorldFullState | null> {
    return requestJson<WorldFullState | null>("/api/worlds/active");
  },

  getCompactMapFrame(includeTiles = false): Promise<CompactMapFrame | null> {
    return requestJson<CompactMapFrame | null>(
      `/api/worlds/active/map-frame?include_tiles=${includeTiles ? "true" : "false"}`
    );
  },

  getMapFrameDelta(revs?: Partial<MapFrameRevisions>): Promise<MapFrameDeltaResponse | null> {
    const sp = new URLSearchParams();
    sp.set("since_civic_rev", String(revs?.civic ?? -1));
    sp.set("since_economy_rev", String(revs?.economy ?? -1));
    sp.set("since_history_rev", String(revs?.history ?? -1));
    sp.set("since_events_rev", String(revs?.events ?? -1));
    sp.set("since_threat_rev", String(revs?.threat ?? -1));
    return requestJson<MapFrameDeltaResponse | null>(
      `/api/worlds/active/map-frame-delta?${sp.toString()}`
    );
  },

  listCitizensPaged(params: {
    species_id?: string;
    life_status?: string;
    life_stage?: string;
    generation?: number;
    class_designation?: string;
    family_id?: string;
    search?: string;
    page?: number;
    limit?: number;
  }): Promise<PaginatedCitizensResponse> {
    const sp = new URLSearchParams();
    if (params.species_id) sp.set("species_id", params.species_id);
    if (params.life_status) sp.set("life_status", params.life_status);
    if (params.life_stage) sp.set("life_stage", params.life_stage);
    if (params.generation !== undefined) sp.set("generation", String(params.generation));
    if (params.class_designation) sp.set("class_designation", params.class_designation);
    if (params.family_id) sp.set("family_id", params.family_id);
    if (params.search) sp.set("search", params.search);
    if (params.page) sp.set("page", String(params.page));
    if (params.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return requestJson<PaginatedCitizensResponse>(
      `/api/worlds/active/citizens/paged${qs ? `?${qs}` : ""}`
    );
  },

  listCitizens(params?: {
    species_id?: string;
    life_status?: string;
    search?: string;
  }): Promise<CitizenData[]> {
    const sp = new URLSearchParams();
    if (params?.species_id) sp.set("species_id", params.species_id);
    if (params?.life_status) sp.set("life_status", params.life_status);
    if (params?.search) sp.set("search", params.search);
    const qs = sp.toString();
    return requestJson<CitizenData[]>(`/api/worlds/active/citizens${qs ? `?${qs}` : ""}`);
  },

  getCitizenDetail(citizenId: string): Promise<CitizenDetailResponse> {
    return requestJson<CitizenDetailResponse>(
      `/api/worlds/active/citizens/${encodeURIComponent(citizenId)}`
    );
  },

  getFamilyTree(citizenId: string): Promise<FamilyTreeResponse> {
    return requestJson<FamilyTreeResponse>(
      `/api/worlds/active/citizens/${encodeURIComponent(citizenId)}/family-tree`
    );
  },

  listNotifications(params?: {
    category?: string;
    search?: string;
    limit?: number;
  }): Promise<SystemNotification[]> {
    const sp = new URLSearchParams();
    if (params?.category) sp.set("category", params.category);
    if (params?.search) sp.set("search", params.search);
    if (params?.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return requestJson<SystemNotification[]>(
      `/api/worlds/active/notifications${qs ? `?${qs}` : ""}`
    );
  },

  createWorld(
    name: string,
    seed?: string,
    worldTheme: WorldThemeType = "high_fantasy_isekai",
    otherworldEnabled?: boolean,
    width = 64,
    height = 64,
    confirmedLargeWorld = false
  ): Promise<WorldFullState> {
    return requestJson<WorldFullState>("/api/worlds", {
      method: "POST",
      body: JSON.stringify({
        name,
        seed: seed && seed.trim().length > 0 ? seed.trim() : null,
        world_theme: worldTheme,
        otherworld_enabled: otherworldEnabled ?? null,
        width,
        height,
        confirmed_large_world: confirmedLargeWorld,
      }),
    });
  },

  getPackedTiles(): Promise<PackedTilesResponse | null> {
    return requestJson<PackedTilesResponse | null>("/api/worlds/active/tiles-packed");
  },

  awakenWorld(worldId: string, payload: AwakenPopulationRequest): Promise<WorldFullState> {
    return requestJson<WorldFullState>(`/api/worlds/${encodeURIComponent(worldId)}/awaken`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  loadWorld(worldId: string): Promise<WorldFullState> {
    return requestJson<WorldFullState>(`/api/worlds/${encodeURIComponent(worldId)}/load`, {
      method: "POST",
    });
  },

  saveWorld(worldId: string): Promise<SaveWorldResponse> {
    return requestJson<SaveWorldResponse>(`/api/worlds/${encodeURIComponent(worldId)}/save`, {
      method: "POST",
    });
  },

  deleteWorld(worldId: string): Promise<{ deleted: boolean; world_id: string; was_active: boolean }> {
    return requestJson(`/api/worlds/${encodeURIComponent(worldId)}`, {
      method: "DELETE",
    });
  },

  controlSimulation(
    action: "pause" | "resume" | "step" | "set_speed" | "set_autosave",
    options?: { speed?: number; autosave_interval?: number }
  ): Promise<ClockState> {
    return requestJson<ClockState>("/api/simulation/control", {
      method: "POST",
      body: JSON.stringify({
        action,
        speed: options?.speed,
        autosave_interval: options?.autosave_interval,
      }),
    });
  },

  startChronicle(years: number): Promise<ChronicleStatus> {
    return requestJson<ChronicleStatus>("/api/simulation/chronicle", {
      method: "POST",
      body: JSON.stringify({ years }),
    });
  },

  cancelChronicle(): Promise<ChronicleStatus> {
    return requestJson<ChronicleStatus>("/api/simulation/chronicle/cancel", {
      method: "POST",
    });
  },

  getChronicleSummary(): Promise<ChronicleSummary | null> {
    return requestJson<ChronicleSummary | null>("/api/simulation/chronicle/summary");
  },

  listSettlements(includeAbandoned = true): Promise<SettlementData[]> {
    return requestJson<SettlementData[]>(
      `/api/worlds/active/settlements?include_abandoned=${includeAbandoned ? "true" : "false"}`
    );
  },

  getSettlementDetail(settlementId: string): Promise<SettlementDetailResponse> {
    return requestJson<SettlementDetailResponse>(
      `/api/worlds/active/settlements/${encodeURIComponent(settlementId)}`
    );
  },

  getCityBuildOptions(settlementId: string, free: boolean): Promise<CityBuildOptions> {
    return requestJson<CityBuildOptions>(
      `/api/worlds/active/settlements/${encodeURIComponent(settlementId)}/build-options?free=${free}`
    );
  },

  getGoalChoices(settlementId: string): Promise<GoalChoice[]> {
    return requestJson<GoalChoice[]>(`/api/worlds/active/settlements/${encodeURIComponent(settlementId)}/goals`);
  },

  listPolities(): Promise<PolityData[]> {
    return requestJson<PolityData[]>("/api/worlds/active/polities");
  },

  listGuilds(): Promise<GuildData[]> {
    return requestJson<GuildData[]>("/api/worlds/active/guilds");
  },

  getTerritoryCells(): Promise<TerritoryCell[]> {
    return requestJson<TerritoryCell[]>("/api/worlds/active/territory");
  },

  getEconomySummary(): Promise<EconomySummary> {
    return requestJson<EconomySummary>("/api/worlds/active/economy");
  },

  listTradeRoutes(): Promise<TradeRouteData[]> {
    return requestJson<TradeRouteData[]>("/api/worlds/active/trade-routes");
  },

  listCaravans(): Promise<CaravanData[]> {
    return requestJson<CaravanData[]>("/api/worlds/active/caravans");
  },

  listItems(params?: { rarity?: string; owner_type?: string; limit?: number }): Promise<ItemInstance[]> {
    const sp = new URLSearchParams();
    if (params?.rarity) sp.set("rarity", params.rarity);
    if (params?.owner_type) sp.set("owner_type", params.owner_type);
    if (params?.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return requestJson<ItemInstance[]>(`/api/worlds/active/items${qs ? `?${qs}` : ""}`);
  },

  listTransactions(limit = 120): Promise<MarketTransactionData[]> {
    return requestJson<MarketTransactionData[]>(`/api/worlds/active/transactions?limit=${limit}`);
  },

  listUnclaimedEstates(): Promise<UnclaimedEstateData[]> {
    return requestJson<UnclaimedEstateData[]>("/api/worlds/active/unclaimed-estates");
  },

  getArcanaSummary(): Promise<ArcanaSummary> {
    return requestJson<ArcanaSummary>("/api/worlds/active/arcana");
  },

  listMages(discipline?: string, limit = 100): Promise<CitizenData[]> {
    const sp = new URLSearchParams();
    if (discipline) sp.set("discipline", discipline);
    sp.set("limit", String(limit));
    return requestJson<CitizenData[]>(`/api/worlds/active/mages?${sp.toString()}`);
  },

  listResearchProjects(status?: string): Promise<ResearchProjectData[]> {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return requestJson<ResearchProjectData[]>(`/api/worlds/active/research${qs}`);
  },

  listMagitechDevices(): Promise<MagitechDeviceData[]> {
    return requestJson<MagitechDeviceData[]>("/api/worlds/active/magitech");
  },

  listArtifacts(limit = 80): Promise<ItemInstance[]> {
    return requestJson<ItemInstance[]>(`/api/worlds/active/artifacts?limit=${limit}`);
  },

  listDiscoveries(kind?: string): Promise<HistoricalDiscoveryRecord[]> {
    const qs = kind ? `?kind=${encodeURIComponent(kind)}` : "";
    return requestJson<HistoricalDiscoveryRecord[]>(`/api/worlds/active/discoveries${qs}`);
  },

  initializeEcosystems(worldId: string, confirmed: boolean): Promise<WorldFullState> {
    return requestJson<WorldFullState>(`/api/worlds/${encodeURIComponent(worldId)}/initialize-ecosystems`, {
      method: "POST",
      body: JSON.stringify({ confirmed }),
    });
  },

  getLegendsSummary(): Promise<LegendsSummary> {
    return requestJson<LegendsSummary>("/api/worlds/active/legends");
  },

  getBestiary(): Promise<BestiaryResponse> {
    return requestJson<BestiaryResponse>("/api/worlds/active/bestiary");
  },

  listAdventurers(includeRetired = true, includeFallen = true): Promise<CitizenData[]> {
    return requestJson<CitizenData[]>(
      `/api/worlds/active/adventurers?include_retired=${includeRetired}&include_fallen=${includeFallen}`
    );
  },

  listParties(): Promise<AdventurerPartyData[]> {
    return requestJson<AdventurerPartyData[]>("/api/worlds/active/parties");
  },

  listQuests(status?: string): Promise<QuestData[]> {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return requestJson<QuestData[]>(`/api/worlds/active/quests${qs}`);
  },

  getDungeon(): Promise<DungeonStateResponse> {
    return requestJson<DungeonStateResponse>("/api/worlds/active/dungeon");
  },

  listCombatRecords(limit = 80): Promise<CombatRecordData[]> {
    return requestJson<CombatRecordData[]>(`/api/worlds/active/combat?limit=${limit}`);
  },

  listArtifactArchive(): Promise<ItemInstance[]> {
    return requestJson<ItemInstance[]>("/api/worlds/active/artifacts/archive");
  },

  listDiplomacy(): Promise<DiplomaticRelationData[]> {
    return requestJson<DiplomaticRelationData[]>("/api/worlds/active/diplomacy");
  },

  listDisasters(): Promise<WorldDisasterData[]> {
    return requestJson<WorldDisasterData[]>("/api/worlds/active/disasters");
  },

  // ---- v0.9 Otherworld, Interventions, Hall of Legends, Lineage & Narration ----

  getRegistries(): Promise<{
    otherworld_backgrounds?: OtherworldBackgroundDef[];
    otherworld_traits?: OtherworldTraitDef[];
    [key: string]: unknown;
  }> {
    return requestJson("/api/registries");
  },

  getOtherworldSummary(): Promise<OtherworldSummary> {
    return requestJson<OtherworldSummary>("/api/worlds/active/otherworld");
  },

  listOtherworlders(): Promise<OtherworlderRecordData[]> {
    return requestJson<OtherworlderRecordData[]>("/api/worlds/active/otherworlders");
  },

  setOtherworldEnabled(
    worldId: string,
    enabled: boolean,
    confirmed: boolean
  ): Promise<WorldMetadata> {
    return requestJson<WorldMetadata>(
      `/api/worlds/${encodeURIComponent(worldId)}/enable-otherworld`,
      {
        method: "POST",
        body: JSON.stringify({ enabled, confirmed }),
      }
    );
  },

  setObserverMode(
    worldId: string,
    observerMode: ObserverModeType,
    confirmed: boolean
  ): Promise<WorldMetadata> {
    return requestJson<WorldMetadata>(
      `/api/worlds/${encodeURIComponent(worldId)}/observer-mode`,
      {
        method: "POST",
        body: JSON.stringify({ observer_mode: observerMode, confirmed }),
      }
    );
  },

  listInterventions(limit = 100): Promise<ObserverInterventionData[]> {
    return requestJson<ObserverInterventionData[]>(
      `/api/worlds/active/interventions?limit=${limit}`
    );
  },

  executeIntervention(
    worldId: string,
    payload: ExecuteInterventionRequest
  ): Promise<ObserverInterventionData> {
    return requestJson<ObserverInterventionData>(
      `/api/worlds/${encodeURIComponent(worldId)}/interventions`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  listHallOfLegends(params?: {
    category?: string;
    organic_only?: boolean;
    search?: string;
  }): Promise<HallOfLegendsEntryData[]> {
    const sp = new URLSearchParams();
    if (params?.category && params.category !== "all") sp.set("category", params.category);
    if (params?.organic_only) sp.set("organic_only", "true");
    if (params?.search) sp.set("search", params.search);
    const qs = sp.toString();
    return requestJson<HallOfLegendsEntryData[]>(
      `/api/worlds/active/hall-of-legends${qs ? `?${qs}` : ""}`
    );
  },

  getBloodlineLineageSummary(familyId: string): Promise<BloodlineLineageSummary> {
    return requestJson<BloodlineLineageSummary>(
      `/api/worlds/active/bloodlines/${encodeURIComponent(familyId)}/lineage-summary`
    );
  },

  listChronicles(limit = 50): Promise<ChronicleEntryData[]> {
    return requestJson<ChronicleEntryData[]>(
      `/api/worlds/active/chronicles?limit=${limit}`
    );
  },

  generateChronicle(
    worldId: string,
    payload: GenerateChronicleRequest
  ): Promise<ChronicleEntryData> {
    return requestJson<ChronicleEntryData>(
      `/api/worlds/${encodeURIComponent(worldId)}/chronicles/generate`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  getOllamaStatus(): Promise<OllamaStatusResponse> {
    return requestJson<OllamaStatusResponse>("/api/narration/ollama/status");
  },

  configureOllama(payload: {
    enabled: boolean;
    base_url: string;
    model: string;
  }): Promise<OllamaStatusResponse> {
    return requestJson<OllamaStatusResponse>("/api/narration/ollama/config", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // ---- v1.0 World Management, Checkpoints, Backups, Comparisons, Archives, Observatory & Diagnostics ----

  renameWorld(worldId: string, name: string): Promise<WorldMetadata> {
    return requestJson<WorldMetadata>(`/api/worlds/${encodeURIComponent(worldId)}/rename`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    });
  },

  cloneWorld(worldId: string, newName: string): Promise<WorldMetadata> {
    return requestJson<WorldMetadata>(`/api/worlds/${encodeURIComponent(worldId)}/clone`, {
      method: "POST",
      body: JSON.stringify({ new_name: newName }),
    });
  },

  listCheckpoints(worldId: string): Promise<WorldCheckpointData[]> {
    return requestJson<WorldCheckpointData[]>(
      `/api/worlds/${encodeURIComponent(worldId)}/checkpoints`
    );
  },

  createCheckpoint(worldId: string, label: string, notes = ""): Promise<WorldCheckpointData> {
    return requestJson<WorldCheckpointData>(
      `/api/worlds/${encodeURIComponent(worldId)}/checkpoints`,
      {
        method: "POST",
        body: JSON.stringify({ label, notes }),
      }
    );
  },

  rollbackCheckpoint(
    worldId: string,
    checkpointId: string,
    confirmed: boolean
  ): Promise<{
    restored: boolean;
    world_id: string;
    checkpoint_id: string;
    pre_rollback_backup: string;
    active_state: WorldFullState | null;
  }> {
    return requestJson(
      `/api/worlds/${encodeURIComponent(worldId)}/checkpoints/${encodeURIComponent(checkpointId)}/rollback`,
      {
        method: "POST",
        body: JSON.stringify({ confirmed }),
      }
    );
  },

  listBackups(verify = false): Promise<BackupInfoData[]> {
    return requestJson<BackupInfoData[]>(`/api/system/backups?verify=${verify ? "true" : "false"}`);
  },

  createBackup(label = "manual"): Promise<BackupInfoData> {
    return requestJson<BackupInfoData>(
      `/api/system/backups?label=${encodeURIComponent(label)}`,
      { method: "POST" }
    );
  },

  verifyBackup(filename: string): Promise<BackupInfoData> {
    return requestJson<BackupInfoData>(
      `/api/system/backups/${encodeURIComponent(filename)}/verify`,
      { method: "POST" }
    );
  },

  compareTimelines(params: {
    left_kind: "world" | "checkpoint";
    left_id: string;
    right_kind: "world" | "checkpoint";
    right_id: string;
  }): Promise<TimelineComparisonResponse> {
    const sp = new URLSearchParams(params);
    return requestJson<TimelineComparisonResponse>(`/api/worlds/compare?${sp.toString()}`);
  },

  exportArchiveUrl(worldId: string): string {
    return `/api/worlds/${encodeURIComponent(worldId)}/export-archive`;
  },

  async importArchive(
    file: File,
    opts?: { newName?: string; replaceWorldId?: string; confirmedReplace?: boolean }
  ): Promise<ImportArchiveResponse> {
    const sp = new URLSearchParams();
    if (opts?.newName && opts.newName.trim()) sp.set("new_name", opts.newName.trim());
    if (opts?.replaceWorldId) {
      sp.set("replace_world_id", opts.replaceWorldId);
      sp.set("confirmed_replace", opts.confirmedReplace ? "true" : "false");
    }
    const qs = sp.toString();
    const response = await fetch(`/api/worlds/import-archive${qs ? `?${qs}` : ""}`, {
      method: "POST",
      headers: { "Content-Type": "application/zip" },
      body: await file.arrayBuffer(),
    });
    if (!response.ok) {
      let detail = `Archive import failed (${response.status})`;
      try {
        const err = (await response.json()) as { detail?: string };
        if (err.detail) detail = err.detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    return (await response.json()) as ImportArchiveResponse;
  },

  searchEvents(params: {
    query?: string;
    category?: string;
    source_kind?: string;
    min_tick?: number;
    max_tick?: number;
    page?: number;
    limit?: number;
  }): Promise<EventSearchResponse> {
    const sp = new URLSearchParams();
    if (params.query) sp.set("query", params.query);
    if (params.category && params.category !== "ALL") sp.set("category", params.category);
    if (params.source_kind && params.source_kind !== "all") sp.set("source_kind", params.source_kind);
    if (params.min_tick !== undefined) sp.set("min_tick", String(params.min_tick));
    if (params.max_tick !== undefined) sp.set("max_tick", String(params.max_tick));
    if (params.page) sp.set("page", String(params.page));
    if (params.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return requestJson<EventSearchResponse>(`/api/worlds/active/events/search${qs ? `?${qs}` : ""}`);
  },

  getCivilizationAnalytics(): Promise<CivilizationAnalyticsResponse | null> {
    return requestJson<CivilizationAnalyticsResponse | null>("/api/worlds/active/analytics");
  },

  searchDeaths(params: {
    query?: string;
    cause?: string;
    species_id?: string;
    min_year?: number;
    max_year?: number;
    page?: number;
    limit?: number;
  }): Promise<DeathRecordsResponse> {
    const sp = new URLSearchParams();
    if (params.query) sp.set("query", params.query);
    if (params.cause && params.cause !== "ALL") sp.set("cause", params.cause);
    if (params.species_id && params.species_id !== "ALL") sp.set("species_id", params.species_id);
    if (params.min_year !== undefined) sp.set("min_year", String(params.min_year));
    if (params.max_year !== undefined) sp.set("max_year", String(params.max_year));
    if (params.page) sp.set("page", String(params.page));
    if (params.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return requestJson<DeathRecordsResponse>(`/api/worlds/active/deaths${qs ? `?${qs}` : ""}`);
  },

  getSystemDiagnostics(): Promise<SystemDiagnosticsResponse> {
    return requestJson<SystemDiagnosticsResponse>("/api/system/diagnostics");
  },
};

export function unpackTiles(packed: PackedTilesResponse): TileData[] {
  const n = packed.biome.length;
  const out: TileData[] = new Array(n);
  const w = packed.width;
  for (let i = 0; i < n; i += 1) {
    const y = Math.floor(i / w);
    const x = i - y * w;
    const resType = (packed.resource_lut[packed.resource_type[i]] ?? "none") as ResourceType;
    out[i] = {
      x,
      y,
      biome: (packed.biome_lut[packed.biome[i]] ?? "plains") as BiomeType,
      water_kind: (packed.water_kind_lut[packed.water_kind[i]] ?? "land") as WaterKindType,
      resource_type: resType,
      resource_renewable:
        resType === "fish" || resType === "grain" || resType === "timber" || resType === "forage",
      seasonal_condition: (packed.condition_lut[packed.seasonal_condition[i]] ?? "normal") as SeasonalConditionType,
      elevation: (packed.elevation[i] ?? 0) / 1000,
      moisture: (packed.moisture[i] ?? 0) / 1000,
      temperature: (packed.temperature[i] ?? 0) / 1000,
      aridity: (packed.aridity[i] ?? 0) / 1000,
      fertility: (packed.fertility[i] ?? 0) / 1000,
      mana_concentration: (packed.mana_conc[i] ?? 0) / 1000,
      mana_reserve: packed.mana_reserve[i] ?? 0,
      max_mana_reserve: packed.max_mana_reserve[i] ?? 0,
      freshwater_amount: packed.freshwater[i] ?? 0,
      max_freshwater_amount: packed.freshwater[i] ?? 0,
      resource_amount: packed.resource_amount[i] ?? 0,
      max_resource_amount: packed.max_resource_amount[i] ?? 0,
      base_moisture: (packed.moisture[i] ?? 0) / 1000,
      base_temperature: (packed.temperature[i] ?? 0) / 1000,
    };
  }
  return out;
}

export function connectSimulationSocket(
  onMessage: (message: WsMessage) => void,
  onStatusChange: (connected: boolean) => void
): () => void {
  let socket: WebSocket | null = null;
  let reconnectTimer: number | null = null;
  let disposed = false;

  const connect = () => {
    if (disposed) return;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws/simulation`;
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      if (!disposed) onStatusChange(true);
    };

    socket.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data as string) as WsMessage;
        onMessage(parsed);
      } catch {
        // ignore malformed telemetry frames
      }
    };

    socket.onclose = () => {
      if (disposed) return;
      onStatusChange(false);
      reconnectTimer = window.setTimeout(connect, 1800);
    };

    socket.onerror = () => {
      socket?.close();
    };
  };

  connect();

  return () => {
    disposed = true;
    if (reconnectTimer !== null) {
      window.clearTimeout(reconnectTimer);
    }
    socket?.close();
  };
}
