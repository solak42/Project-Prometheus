"""FastAPI REST endpoints for Project Prometheus v1.0: Worlds Without End."""

from __future__ import annotations

import platform
import sys
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import Response

from app.core.config import APP_NAME, APP_VERSION, HOST, MILESTONE_NAME, PORT
from app.models.schemas import (
    ActiveTilesSnapshot,
    AdventurerPartyData,
    ArcanaSummary,
    AwakenPopulationRequest,
    BackupInfoData,
    BloodlineLineageSummary,
    CaravanData,
    ChronicleEntryData,
    ChronicleRequest,
    ChronicleStatus,
    ChronicleSummary,
    CitizenData,
    CitizenDetailResponse,
    CivilizationAnalyticsResponse,
    ClockState,
    CloneWorldRequest,
    CombatRecordData,
    CompactMapFrame,
    CreateCheckpointRequest,
    CreateWorldRequest,
    DeathRecordsResponse,
    DeleteWorldResponse,
    DiplomaticRelationData,
    EconomySummary,
    EnableOtherworldRequest,
    EventSearchResponse,
    CityBuildOptions,
    GoalChoice,
    ExecuteInterventionRequest,
    FamilyTreeResponse,
    GenerateChronicleRequest,
    GuildData,
    HallOfLegendsEntryData,
    HealthResponse,
    HistoricalDiscoveryRecord,
    ImportArchiveResponse,
    InitializeEcosystemsRequest,
    ItemInstance,
    LegendsSummary,
    MagitechDeviceData,
    MarketTransactionData,
    ObserverInterventionData,
    OllamaConfigRequest,
    OllamaStatusResponse,
    OtherworldSummary,
    OtherworlderRecordData,
    PackedTilesResponse,
    PaginatedCitizensResponse,
    PolityData,
    QuestData,
    RenameWorldRequest,
    ResearchProjectData,
    RollbackCheckpointRequest,
    SaveWorldResponse,
    SetObserverModeRequest,
    SettlementData,
    SettlementDetailResponse,
    SimulationControlRequest,
    SpeciesConfig,
    SystemDiagnosticsResponse,
    SystemNotification,
    TerritoryCell,
    TimelineComparisonResponse,
    TradeRouteData,
    UnclaimedEstateData,
    WorldCheckpointData,
    WorldDisasterData,
    WorldFullState,
    WorldMetadata,
    WorldThemeType,
)
from app.simulation.engine import SimulationEngine, get_process_memory_mb
from app.storage.database import Database, SCHEMA_VERSION
from app.storage.repository import WorldRepository

router = APIRouter(prefix="/api", tags=["prometheus"])

# Routes that touch the live world are `async`, so they run on the same thread as the clock: between two days, never
# during one. Plain `def` routes run on other threads: use them for
# the database, files, the network and slow jobs such as creating a world.


def _engine(request: Request) -> SimulationEngine:
    return request.app.state.engine


def _repo(request: Request) -> WorldRepository:
    return request.app.state.repository


@router.get("/health", response_model=HealthResponse)
def health_check(request: Request) -> HealthResponse:
    engine = _engine(request)
    return HealthResponse(
        status="ok",
        app=APP_NAME,
        version=APP_VERSION,
        milestone=MILESTONE_NAME,
        active_world_id=engine.active_world_id,
        offline_ready=True,
    )


@router.get("/species", response_model=List[SpeciesConfig])
def list_species(
    request: Request,
    theme: Optional[WorldThemeType] = Query(default=None),
) -> List[SpeciesConfig]:
    return _engine(request).list_species(theme=theme)


@router.get("/registries")
def get_registries(request: Request) -> Dict[str, Any]:
    return _engine(request).get_registries()


@router.get("/worlds", response_model=List[WorldMetadata])
def list_worlds(request: Request) -> List[WorldMetadata]:
    return _repo(request).list_worlds()


@router.get("/worlds/active", response_model=Optional[WorldFullState])
async def get_active_world(request: Request) -> Optional[WorldFullState]:
    return _engine(request).get_active_state()


@router.get("/worlds/active/tiles", response_model=Optional[ActiveTilesSnapshot])
async def get_active_world_tiles(request: Request) -> Optional[ActiveTilesSnapshot]:
    return _engine(request).get_active_tiles_snapshot()


@router.get("/worlds/active/tiles-packed", response_model=Optional[PackedTilesResponse])
async def get_active_world_tiles_packed(request: Request) -> Optional[PackedTilesResponse]:
    return _engine(request).get_packed_tiles()


@router.get("/worlds/active/map-frame", response_model=Optional[CompactMapFrame])
async def get_active_map_frame(
    request: Request,
    include_tiles: bool = Query(default=False),
) -> Optional[CompactMapFrame]:
    return _engine(request).get_compact_map_frame(include_tiles=include_tiles)


@router.get("/worlds/active/map-frame-delta")
async def get_active_map_frame_delta(
    request: Request,
    since_civic_rev: int = Query(default=-1),
    since_economy_rev: int = Query(default=-1),
    since_history_rev: int = Query(default=-1),
    since_events_rev: int = Query(default=-1),
    since_threat_rev: int = Query(default=-1),
) -> Optional[Dict[str, Any]]:
    return _engine(request).get_compact_map_frame_delta(
        since_civic_rev=since_civic_rev,
        since_economy_rev=since_economy_rev,
        since_history_rev=since_history_rev,
        since_events_rev=since_events_rev,
        since_threat_rev=since_threat_rev,
    )


@router.get("/worlds/active/citizens", response_model=List[CitizenData])
async def get_active_citizens(
    request: Request,
    species_id: Optional[str] = Query(default=None),
    life_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> List[CitizenData]:
    return _engine(request).get_active_citizens(
        species_id=species_id,
        life_status=life_status,
        search=search,
    )


@router.get("/worlds/active/citizens/paged", response_model=PaginatedCitizensResponse)
async def get_active_citizens_paged(
    request: Request,
    species_id: Optional[str] = Query(default=None),
    life_status: Optional[str] = Query(default=None),
    life_stage: Optional[str] = Query(default=None),
    generation: Optional[int] = Query(default=None),
    class_designation: Optional[str] = Query(default=None),
    family_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> PaginatedCitizensResponse:
    return _engine(request).get_paginated_citizens(
        species_id=species_id,
        life_status=life_status,
        life_stage=life_stage,
        generation=generation,
        class_designation=class_designation,
        family_id=family_id,
        search=search,
        page=page,
        limit=limit,
    )


@router.get("/worlds/active/citizens/{citizen_id}", response_model=CitizenDetailResponse)
async def get_citizen_detail(citizen_id: str, request: Request) -> CitizenDetailResponse:
    detail = _engine(request).get_citizen_detail(citizen_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Citizen '{citizen_id}' was not found in the active world.",
        )
    return detail


@router.get("/worlds/active/citizens/{citizen_id}/family-tree", response_model=FamilyTreeResponse)
async def get_citizen_family_tree(citizen_id: str, request: Request) -> FamilyTreeResponse:
    tree = _engine(request).get_family_tree(citizen_id)
    if tree is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Family tree for citizen '{citizen_id}' was not found.",
        )
    return tree


@router.get("/worlds/active/settlements", response_model=List[SettlementData])
async def get_active_settlements(request: Request) -> List[SettlementData]:
    return _engine(request).get_settlements()


@router.get("/worlds/active/settlements/{settlement_id}", response_model=SettlementDetailResponse)
async def get_settlement_detail(settlement_id: str, request: Request) -> SettlementDetailResponse:
    detail = _engine(request).get_settlement_detail(settlement_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Settlement '{settlement_id}' was not found in the active world.",
        )
    return detail


@router.get("/worlds/active/settlements/{settlement_id}/build-options", response_model=CityBuildOptions)
async def get_city_build_options(settlement_id: str, request: Request, free: bool = False) -> CityBuildOptions:
    options = _engine(request).get_city_build_options(settlement_id, free)
    if options is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That city no longer exists.")
    return options


@router.get("/worlds/active/settlements/{settlement_id}/goals", response_model=List[GoalChoice])
async def get_goal_choices(settlement_id: str, request: Request) -> List[GoalChoice]:
    choices = _engine(request).get_goal_choices(settlement_id)
    if choices is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That city no longer exists.")
    return choices


@router.get("/worlds/active/polities", response_model=List[PolityData])
async def get_active_polities(request: Request) -> List[PolityData]:
    return _engine(request).get_polities()


@router.get("/worlds/active/guilds", response_model=List[GuildData])
async def get_active_guilds(request: Request) -> List[GuildData]:
    return _engine(request).get_guilds()


@router.get("/worlds/active/territory", response_model=List[TerritoryCell])
async def get_active_territory(request: Request) -> List[TerritoryCell]:
    return _engine(request).get_territory_cells()


@router.get("/worlds/active/economy", response_model=EconomySummary)
async def get_active_economy(request: Request) -> EconomySummary:
    return _engine(request).get_economy_summary()


@router.get("/worlds/active/trade-routes", response_model=List[TradeRouteData])
async def get_active_trade_routes(request: Request) -> List[TradeRouteData]:
    return _engine(request).get_trade_routes()


@router.get("/worlds/active/caravans", response_model=List[CaravanData])
async def get_active_caravans(request: Request) -> List[CaravanData]:
    return _engine(request).get_caravans()


@router.get("/worlds/active/items", response_model=List[ItemInstance])
async def get_active_items(
    request: Request,
    rarity: Optional[str] = Query(default=None),
    owner_type: Optional[str] = Query(default=None),
    limit: int = Query(default=120, ge=1, le=500),
) -> List[ItemInstance]:
    return _engine(request).get_items(rarity=rarity, owner_type=owner_type, limit=limit)


@router.get("/worlds/active/transactions", response_model=List[MarketTransactionData])
async def get_active_transactions(
    request: Request,
    limit: int = Query(default=120, ge=1, le=250),
) -> List[MarketTransactionData]:
    return _engine(request).get_market_transactions(limit=limit)


@router.get("/worlds/active/unclaimed-estates", response_model=List[UnclaimedEstateData])
async def get_active_unclaimed_estates(request: Request) -> List[UnclaimedEstateData]:
    return _engine(request).get_unclaimed_estates()


@router.get("/worlds/active/arcana", response_model=ArcanaSummary)
async def get_active_arcana(request: Request) -> ArcanaSummary:
    return _engine(request).get_arcana_summary()


@router.get("/worlds/active/mages", response_model=List[CitizenData])
async def get_active_mages(
    request: Request,
    discipline: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
) -> List[CitizenData]:
    return _engine(request).get_awakened_citizens(discipline=discipline, limit=limit)


@router.get("/worlds/active/research", response_model=List[ResearchProjectData])
async def get_active_research(
    request: Request,
    status_filter: Optional[str] = Query(default=None, alias="status"),
) -> List[ResearchProjectData]:
    return _engine(request).get_research_projects(status=status_filter)


@router.get("/worlds/active/magitech", response_model=List[MagitechDeviceData])
async def get_active_magitech(request: Request) -> List[MagitechDeviceData]:
    return _engine(request).get_magitech_devices()


@router.get("/worlds/active/artifacts", response_model=List[ItemInstance])
async def get_active_artifacts(
    request: Request,
    limit: int = Query(default=80, ge=1, le=250),
) -> List[ItemInstance]:
    return _engine(request).get_artifacts(limit=limit)


@router.get("/worlds/active/discoveries", response_model=List[HistoricalDiscoveryRecord])
async def get_active_discoveries(
    request: Request,
    kind: Optional[str] = Query(default=None),
) -> List[HistoricalDiscoveryRecord]:
    return _engine(request).get_historical_discoveries(kind=kind)


@router.get("/worlds/active/notifications", response_model=List[SystemNotification])
async def get_world_notifications(
    request: Request,
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=120, ge=1, le=500),
) -> List[SystemNotification]:
    return _engine(request).get_notifications(category=category, search=search, limit=limit)


@router.post("/worlds", response_model=WorldFullState, status_code=status.HTTP_201_CREATED)
def create_world(payload: CreateWorldRequest, request: Request) -> WorldFullState:
    try:
        return _engine(request).create_world(
            name=payload.name,
            seed=payload.seed,
            world_theme=payload.world_theme,
            otherworld_enabled=payload.otherworld_enabled,
            width=payload.width,
            height=payload.height,
            confirmed_large_world=payload.confirmed_large_world,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/worlds/{world_id}/awaken", response_model=WorldFullState)
def awaken_world(
    world_id: str,
    payload: AwakenPopulationRequest,
    request: Request,
) -> WorldFullState:
    try:
        return _engine(request).awaken_population(
            world_id=world_id,
            population_size=payload.population_size,
            allocation_mode=payload.allocation_mode,
            species_weights=payload.species_weights,
            world_theme=payload.world_theme,
            confirmed=payload.confirmed,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/worlds/{world_id}/initialize-ecosystems", response_model=WorldFullState)
def initialize_ecosystems(
    world_id: str,
    payload: InitializeEcosystemsRequest,
    request: Request,
) -> WorldFullState:
    try:
        return _engine(request).initialize_legends_ecosystems(
            world_id=world_id,
            confirmed=payload.confirmed,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/worlds/active/legends", response_model=LegendsSummary)
async def get_active_legends(request: Request) -> LegendsSummary:
    return _engine(request).get_legends_summary()


@router.get("/worlds/active/bestiary")
async def get_active_bestiary(request: Request) -> Dict[str, Any]:
    return _engine(request).get_bestiary()


@router.get("/worlds/active/adventurers", response_model=List[CitizenData])
async def get_active_adventurers(
    request: Request,
    include_retired: bool = Query(default=True),
    include_fallen: bool = Query(default=True),
) -> List[CitizenData]:
    return _engine(request).get_adventurers(include_retired=include_retired, include_fallen=include_fallen)


@router.get("/worlds/active/parties", response_model=List[AdventurerPartyData])
async def get_active_parties(request: Request) -> List[AdventurerPartyData]:
    return _engine(request).get_parties()


@router.get("/worlds/active/quests", response_model=List[QuestData])
async def get_active_quests(
    request: Request,
    status_filter: Optional[str] = Query(default=None, alias="status"),
) -> List[QuestData]:
    return _engine(request).get_quests(status=status_filter)


@router.get("/worlds/active/dungeon")
async def get_active_dungeon(request: Request) -> Dict[str, Any]:
    return _engine(request).get_dungeon_state()


@router.get("/worlds/active/combat", response_model=List[CombatRecordData])
async def get_active_combat(
    request: Request,
    limit: int = Query(default=80, ge=1, le=150),
) -> List[CombatRecordData]:
    return _engine(request).get_combat_records(limit=limit)


@router.get("/worlds/active/artifacts/archive", response_model=List[ItemInstance])
async def get_active_artifact_archive(request: Request) -> List[ItemInstance]:
    return _engine(request).get_artifact_archive()


@router.get("/worlds/active/diplomacy", response_model=List[DiplomaticRelationData])
async def get_active_diplomacy(request: Request) -> List[DiplomaticRelationData]:
    return _engine(request).get_diplomacy()


@router.get("/worlds/active/disasters", response_model=List[WorldDisasterData])
async def get_active_disasters(request: Request) -> List[WorldDisasterData]:
    return _engine(request).get_disasters()


@router.post("/worlds/{world_id}/load", response_model=WorldFullState)
async def load_world(world_id: str, request: Request) -> WorldFullState:
    loaded = _engine(request).load_world(world_id)
    if loaded is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"World '{world_id}' was not found.",
        )
    return loaded


@router.post("/worlds/{world_id}/save", response_model=SaveWorldResponse)
async def save_world(world_id: str, request: Request) -> SaveWorldResponse:
    saved = _engine(request).save_world(world_id)
    if saved is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"World '{world_id}' was not found.",
        )
    metadata, events, autosave = saved
    return SaveWorldResponse(world=metadata, events=events, autosave=autosave)


@router.delete("/worlds/{world_id}", response_model=DeleteWorldResponse)
def delete_world(world_id: str, request: Request) -> DeleteWorldResponse:
    deleted, was_active = _engine(request).delete_world(world_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"World '{world_id}' was not found.",
        )
    return DeleteWorldResponse(deleted=True, world_id=world_id, was_active=was_active)


@router.post("/simulation/control", response_model=ClockState)
async def control_simulation(payload: SimulationControlRequest, request: Request) -> ClockState:
    try:
        return _engine(request).control(
            action=payload.action,
            speed=payload.speed,
            autosave_interval=payload.autosave_interval,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/simulation/chronicle", response_model=ChronicleStatus)
async def start_chronicle(payload: ChronicleRequest, request: Request) -> ChronicleStatus:
    try:
        return _engine(request).start_chronicle(years=payload.years)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/simulation/chronicle/cancel", response_model=ChronicleStatus)
async def cancel_chronicle(request: Request) -> ChronicleStatus:
    return _engine(request).cancel_chronicle()


@router.get("/simulation/chronicle/status", response_model=ChronicleStatus)
def get_chronicle_status(request: Request) -> ChronicleStatus:
    return _engine(request).get_chronicle_status()


@router.get("/simulation/chronicle/summary", response_model=Optional[ChronicleSummary])
def get_chronicle_summary(request: Request) -> Optional[ChronicleSummary]:
    return _engine(request).get_last_chronicle_summary()


# ---- v0.9 Otherworld, Observer Intervention, Hall of Legends, Lineage & Narration Routes ----


@router.get("/worlds/active/otherworld", response_model=OtherworldSummary)
async def get_active_otherworld_summary(request: Request) -> OtherworldSummary:
    return _engine(request)._compute_otherworld_summary()


@router.get("/worlds/active/otherworlders", response_model=List[OtherworlderRecordData])
async def get_active_otherworlders(request: Request) -> List[OtherworlderRecordData]:
    return _engine(request).get_otherworlder_registry()


@router.post("/worlds/{world_id}/enable-otherworld", response_model=WorldMetadata)
async def enable_world_otherworld(
    world_id: str, payload: EnableOtherworldRequest, request: Request
) -> WorldMetadata:
    try:
        return _engine(request).set_otherworld_enabled(
            world_id=world_id, enabled=payload.enabled, confirmed=payload.confirmed
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/worlds/{world_id}/observer-mode", response_model=WorldMetadata)
async def set_world_observer_mode(
    world_id: str, payload: SetObserverModeRequest, request: Request
) -> WorldMetadata:
    try:
        return _engine(request).set_observer_mode(
            world_id=world_id, mode=payload.observer_mode, confirmed=payload.confirmed
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/worlds/active/interventions", response_model=List[ObserverInterventionData])
async def get_active_interventions(
    request: Request,
    limit: int = Query(default=100, ge=1, le=250),
) -> List[ObserverInterventionData]:
    return _engine(request).get_interventions(limit=limit)


@router.post("/worlds/{world_id}/interventions", response_model=ObserverInterventionData)
async def execute_world_intervention(  # async: runs between ticks, never during one
   
    world_id: str, payload: ExecuteInterventionRequest, request: Request
) -> ObserverInterventionData:
    try:
        return _engine(request).execute_intervention(world_id=world_id, req=payload)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/worlds/active/hall-of-legends", response_model=List[HallOfLegendsEntryData])
async def get_active_hall_of_legends(
    request: Request,
    category: Optional[str] = Query(default=None),
    organic_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
) -> List[HallOfLegendsEntryData]:
    return _engine(request).get_hall_of_legends(
        category=category, organic_only=organic_only, search=search
    )


@router.get(
    "/worlds/active/bloodlines/{family_id}/lineage-summary",
    response_model=BloodlineLineageSummary,
)
async def get_bloodline_lineage_summary(family_id: str, request: Request) -> BloodlineLineageSummary:
    summary = _engine(request).get_bloodline_lineage_summary(family_id)
    if summary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bloodline '{family_id}' was not found in the active world.",
        )
    return summary


@router.get("/worlds/active/chronicles", response_model=List[ChronicleEntryData])
async def get_active_chronicles(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
) -> List[ChronicleEntryData]:
    return _engine(request).get_chronicles(limit=limit)


@router.post("/worlds/{world_id}/chronicles/generate", response_model=ChronicleEntryData)
def generate_world_chronicle(
    world_id: str, payload: GenerateChronicleRequest, request: Request
) -> ChronicleEntryData:
    try:
        return _engine(request).generate_chronicle(world_id=world_id, req=payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/narration/ollama/status", response_model=OllamaStatusResponse)
def get_ollama_status(request: Request) -> OllamaStatusResponse:
    return _engine(request).get_ollama_status()


@router.post("/narration/ollama/config", response_model=OllamaStatusResponse)
def configure_ollama(payload: OllamaConfigRequest, request: Request) -> OllamaStatusResponse:
    try:
        return _engine(request).configure_ollama(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# ---- v1.0 Worlds Without End: World Management, Checkpoints, Backups, Archives, Observatory & Diagnostics ----


@router.get("/worlds/compare", response_model=TimelineComparisonResponse)
def compare_timelines(
    request: Request,
    left_kind: str = Query(default="world"),
    left_id: str = Query(...),
    right_kind: str = Query(default="world"),
    right_id: str = Query(...),
) -> TimelineComparisonResponse:
    try:
        return _engine(request).compare_timelines(left_kind, left_id, right_kind, right_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/worlds/{world_id}/rename", response_model=WorldMetadata)
def rename_world(world_id: str, payload: RenameWorldRequest, request: Request) -> WorldMetadata:
    try:
        return _engine(request).rename_world(world_id, payload.name)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/worlds/{world_id}/clone", response_model=WorldMetadata, status_code=status.HTTP_201_CREATED)
def clone_world(world_id: str, payload: CloneWorldRequest, request: Request) -> WorldMetadata:
    try:
        return _engine(request).clone_world(world_id, payload.new_name)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/worlds/{world_id}/checkpoints", response_model=List[WorldCheckpointData])
def list_world_checkpoints(world_id: str, request: Request) -> List[WorldCheckpointData]:
    return _engine(request).list_checkpoints(world_id)


@router.post(
    "/worlds/{world_id}/checkpoints",
    response_model=WorldCheckpointData,
    status_code=status.HTTP_201_CREATED,
)
def create_world_checkpoint(
    world_id: str, payload: CreateCheckpointRequest, request: Request
) -> WorldCheckpointData:
    try:
        return _engine(request).create_checkpoint(world_id, label=payload.label, notes=payload.notes)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/worlds/{world_id}/checkpoints/{checkpoint_id}/rollback")
def rollback_world_checkpoint(
    world_id: str,
    checkpoint_id: str,
    payload: RollbackCheckpointRequest,
    request: Request,
) -> Dict[str, Any]:
    try:
        state, pre_backup = _engine(request).rollback_checkpoint(
            world_id, checkpoint_id, confirmed=payload.confirmed
        )
        return {
            "restored": True,
            "world_id": world_id,
            "checkpoint_id": checkpoint_id,
            "pre_rollback_backup": pre_backup,
            "active_state": state.model_dump() if state is not None else None,
        }
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/worlds/{world_id}/export-archive")
def export_world_archive(world_id: str, request: Request) -> Response:
    try:
        filename, zip_bytes, manifest = _engine(request).export_world_archive(world_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Prometheus-Archive-Sha256": manifest.db_sha256,
            "X-Prometheus-Archive-Type": manifest.archive_type,
        },
    )


@router.post("/worlds/import-archive", response_model=ImportArchiveResponse, status_code=status.HTTP_201_CREATED)
async def import_world_archive(
    request: Request,
    new_name: Optional[str] = Query(default=None),
    replace_world_id: Optional[str] = Query(default=None),
    confirmed_replace: bool = Query(default=False),
) -> ImportArchiveResponse:
    zip_bytes = await request.body()
    try:
        return _engine(request).import_world_archive(
            zip_bytes=zip_bytes,
            new_name=new_name,
            replace_world_id=replace_world_id,
            confirmed_replace=confirmed_replace,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/system/backups", response_model=List[BackupInfoData])
def list_system_backups(
    request: Request,
    verify: bool = Query(default=False),
) -> List[BackupInfoData]:
    return _engine(request).list_backups(verify_all=verify)


@router.post("/system/backups", response_model=BackupInfoData, status_code=status.HTTP_201_CREATED)
def create_system_backup(
    request: Request,
    label: str = Query(default="manual"),
) -> BackupInfoData:
    return _engine(request).create_manual_backup(label=label)


@router.post("/system/backups/{filename}/verify", response_model=BackupInfoData)
def verify_system_backup(filename: str, request: Request) -> BackupInfoData:
    try:
        return _engine(request).verify_backup(filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/worlds/active/events/search", response_model=EventSearchResponse)
def search_active_world_events(
    request: Request,
    query: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    source_kind: Optional[str] = Query(default=None),
    min_tick: Optional[int] = Query(default=None, ge=0),
    max_tick: Optional[int] = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> EventSearchResponse:
    return _engine(request).search_events(
        query=query,
        category=category,
        source_kind=source_kind,
        min_tick=min_tick,
        max_tick=max_tick,
        page=page,
        limit=limit,
    )


@router.get("/worlds/active/analytics", response_model=Optional[CivilizationAnalyticsResponse])
async def get_active_world_analytics(request: Request) -> Optional[CivilizationAnalyticsResponse]:
    return _engine(request).get_civilization_analytics()


@router.get("/worlds/active/deaths", response_model=DeathRecordsResponse)
async def search_active_world_deaths(
    request: Request,
    query: Optional[str] = None,
    cause: Optional[str] = None,
    species_id: Optional[str] = None,
    min_year: Optional[int] = None,
    max_year: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=40, ge=1, le=100),
) -> DeathRecordsResponse:
    return _engine(request).search_death_records(
        query=query,
        cause=cause,
        species_id=species_id,
        min_year=min_year,
        max_year=max_year,
        page=page,
        limit=limit,
    )


@router.get("/system/diagnostics", response_model=SystemDiagnosticsResponse)
def get_system_diagnostics(request: Request) -> SystemDiagnosticsResponse:
    eng = _engine(request)
    repo = _repo(request)
    db = repo.db
    db_size = db.db_path.stat().st_size if db.db_path.exists() else 0
    integrity_ok = Database.verify_integrity(db.db_path) if db.db_path.exists() else True
    perf = eng._get_performance_telemetry()
    ollama = eng.get_ollama_status()
    active_w = eng._active_world
    static_served = bool(getattr(request.app.state, "static_frontend_served", False))
    return SystemDiagnosticsResponse(
        app_name=APP_NAME,
        version=APP_VERSION,
        milestone=MILESTONE_NAME,
        python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        platform_label=f"{platform.system()} {platform.release()} ({platform.machine()})",
        host_binding=f"{HOST}:{PORT}",
        offline_ready=True,
        static_frontend_served=static_served,
        db_path=str(db.db_path),
        db_size_bytes=db_size,
        db_integrity_ok=integrity_ok,
        schema_version=SCHEMA_VERSION,
        saved_worlds_count=len(repo.list_worlds()),
        backups_count=len(eng.list_backups(verify_all=False)),
        checkpoints_count=eng.world_mgmt.count_all_checkpoints(),
        process_memory_mb=get_process_memory_mb(),
        active_world_id=active_w.id if active_w else None,
        active_world_size=f"{active_w.width}x{active_w.height}" if active_w else None,
        active_tick=active_w.current_tick if active_w else 0,
        avg_tick_ms=perf.avg_tick_ms,
        recommended_max_speed=perf.recommended_max_speed,
        ollama_enabled=ollama.enabled,
        ollama_status=ollama.status_message,
    )
