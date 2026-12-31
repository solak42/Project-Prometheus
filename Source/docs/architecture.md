# Project Prometheus — System Architecture

## 1. Architectural Overview

Project Prometheus follows a clean **local client-server split** running entirely on `127.0.0.1` with zero external network dependencies:

- **Backend (`backend/`)**: Python 3.10+ and FastAPI. Owns the single source of truth for deterministic world generation, simulation state, clock progression, and SQLite persistence.
- **Database (`data/prometheus.db`)**: Embedded SQLite database running in Write-Ahead Logging (WAL) mode with explicit schema versioning.
- **Frontend (`frontend/`)**: React + TypeScript + Vite SPA rendering a science-fiction observation terminal and an interactive HTML Canvas planetary viewport.

```mermaid
flowchart TB
    subgraph Client["Observation Terminal (127.0.0.1:5173)"]
        TopBar["TopTelemetryBar\n(Clock, Speed, Seed/Hash, Save)"]
        Dock["WorldControlDock\n(World Generator & Archive)"]
        Viewport["WorldCanvas\n(64x64 HTML Canvas, Pan/Zoom, Overlays)"]
        Inspector["InspectorPanel\n(Tile Telemetry, Composition, Event Log)"]
        ApiClient["REST + WebSocket Client"]
        TopBar --> ApiClient
        Dock --> ApiClient
        Viewport --> Inspector
        Inspector --> ApiClient
    end

    subgraph Server["Simulation Backend (127.0.0.1:8000)"]
        Routes["REST API (/api/*)"]
        WS["WebSocket Hub (/ws/simulation)"]
        Engine["SimulationEngine & Clock"]
        Gen["WorldGenerator (SeededRNG + 2D fBm)"]
        Repo["WorldRepository"]
        Routes --> Engine
        Routes --> Repo
        WS <--> Engine
        Engine --> Gen
        Engine --> Repo
    end

    SQLite[("SQLite\ndata/prometheus.db")]
    ApiClient <-->|"HTTP JSON + WebSocket"| Routes
    ApiClient <-->|"Live Tick Stream"| WS
    Repo <--> SQLite
```

## 2. Backend Module Boundaries

| Module | Responsibility | Forbidden Dependencies |
| :--- | :--- | :--- |
| `app/core/config.py` | Local host/port, SQLite path, world dimensions, speed presets | None |
| `app/models/schemas.py` | Pydantic v2 DTOs shared across API & engine boundaries | Database connections |
| `app/simulation/rng.py` | Deterministic `SeededRNG` & SHA-256 stream derivation | Global `random`, `time` |
| `app/simulation/noise.py` | Pure-Python deterministic 2D fractal noise | Non-deterministic libs |
| `app/simulation/world_gen.py` | 64×64 terrain, biome classification, resource distribution, world hash | FastAPI, SQLite |
| `app/simulation/clock.py` | Tick/calendar arithmetic & speed state machine | FastAPI, SQLite |
| `app/simulation/engine.py` | Active world container, asyncio tick loop, WebSocket fan-out | Raw SQL |
| `app/storage/database.py` | SQLite connection setup, WAL pragmas, schema migrations | FastAPI |
| `app/storage/repository.py` | Transactional CRUD & bulk 4,096-tile persistence | FastAPI |
| `app/api/routes.py` & `ws.py` | HTTP REST endpoints and WebSocket tick stream | Direct SQL, raw RNG |

## 3. REST & WebSocket API Contract (v0.4)

### REST Endpoints
- `GET /api/health` — Returns service status, version (`0.4.0`), milestone (`Bloodlines`), and active world ID.
- `GET /api/species` — Returns the data-driven `SpeciesRegistry` definitions (`species_registry.json`), optionally filtered by `theme`.
- `GET /api/registries` — Returns the data-driven v0.4 registries (`skills_registry.json`, `classes_registry.json`, `titles_registry.json`, and `F`–`SSS` rank thresholds).
- `GET /api/worlds` — Lists saved worlds ordered by `updated_at DESC`.
- `POST /api/worlds` — Generates a new deterministic 64×64 world (`world_theme` defaults to `high_fantasy_isekai`), computes mana & freshwater fields, persists to SQLite, and activates it.
- `POST /api/worlds/{world_id}/awaken` — Explicitly awakens First Generation founders (`1..5,000`, default `100`, `confirmed: true`, duplicate-founder protected).
- `GET /api/worlds/active` — Returns full active world payload (metadata, tiles, citizens, population summary, population history, clock, climate telemetry, climate history, autosave status, notifications, performance telemetry, chronicle status, recent events).
- `GET /api/worlds/active/map-frame` — Compact v0.4 viewport frame carrying lightweight living citizen marker tuples `[id, x, y, species_id, life_stage, action]`, telemetry, and optional tile refresh (`include_tiles=true`).
- `GET /api/worlds/active/citizens/paged` — Server-side paginated historical & living citizen search (`page`, `limit`, `species_id`, `life_status`, `life_stage`, `generation`, `class_designation`, `family_id`, `search`).
- `GET /api/worlds/active/citizens/{citizen_id}` — Detailed `CitizenDetailResponse` including family surname, 7D relationships, clickable family members, and mentorship records.
- `GET /api/worlds/active/citizens/{citizen_id}/family-tree` — Multi-generation genealogy graph (`FamilyTreeResponse`) preserving both living and archived deceased ancestors/descendants.
- `GET /api/worlds/active/notifications` — Searchable, category-filterable Prometheus System Notification history.
- `POST /api/simulation/chronicle` & `/cancel` & `GET /status` & `/summary` — Deterministic **Chronicle Mode** historical fast-forward (`1–200` years) with throttled progress updates, safe cancellation, seasonal autosaves, and end-of-run `ChronicleSummary`.
- `POST /api/worlds/{world_id}/load` / `save` / `DELETE /api/worlds/{world_id}` / `POST /api/simulation/control` (supports `1x`, `2x`, `5x`, `10x`, `25x`, `50x`, `100x`, and `999` = `MAX`).

### WebSocket Stream
- `WS /ws/simulation` — Streams compact `clock_update` (`clock`, `climate`, `population`, `autosave`, `performance`, `chronicle`, `new_notifications`), `chronicle_progress`, `chronicle_complete`, and `world_changed` frames in real time.

## 4. SQLite Schema (v4 — Non-Destructive Upgrade with Integrity-Verified Backups)

Before upgrading any existing database version, `Database.create_consistent_backup()` creates a WAL-safe backup via SQLite's online `backup()` API under `data/backups/` and verifies it immediately with `PRAGMA integrity_check;`. Schema v4 adds life-stage, family/genealogy, pregnancy, class-history, and milestone columns to `citizens`, creates `families`, `relationships`, `citizen_skills`, `citizen_titles`, `mentorships`, `notifications` (bounded to `500`/world), and `population_history`, and backfills the permanent **`First Generation`** title onto all existing Gen 1 founders (including all `500` inhabitants of `Aethelgard Prime`) while keeping `Prometheus Prime` uninhabited. Periodic and seasonal autosaves persist only dirty tiles, citizens, families, relationships, and mentorships.

```sql
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS worlds (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    seed TEXT NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    current_tick INTEGER NOT NULL DEFAULT 0,
    world_hash TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tiles (
    world_id TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    biome TEXT NOT NULL,
    elevation REAL NOT NULL,
    moisture REAL NOT NULL,
    temperature REAL NOT NULL,
    resource_type TEXT NOT NULL,
    resource_amount INTEGER NOT NULL,
    PRIMARY KEY (world_id, x, y),
    FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS world_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    world_id TEXT NOT NULL,
    tick INTEGER NOT NULL,
    category TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
);
```

## 5. Offline & Security Boundaries

- **Zero External Network Calls**: Vite bundles all JavaScript, CSS, and SVG icons (`lucide-react`) locally. Typography relies on crisp local system sans-serif and monospace stacks.
- **Localhost Only**: FastAPI binds to `127.0.0.1:8000` with CORS strictly restricted to `http://127.0.0.1:5173` and `http://localhost:5173`.
- **Future Extensibility**: New subsystems (citizens, settlements, trade, diplomacy) will append versioned SQLite tables via `schema_migrations` and plug into `SimulationEngine.step()` without altering the v0.1 terrain substrate.


---

## Version 0.5 Architecture Additions — Kingdoms: The Birth of Nations

### New Simulation Subsystems (`backend/app/simulation/`)
- `agriculture.py`: `ResourceLedger` strict integer conservation accounting, `deposit_resource()`, `withdraw_resource()` (with vulnerable-first shortage priority for infants, children, expecting mothers, and critically starving/dehydrated residents), `spend_settlement_materials()`, hemisphere-aware `step_farms()`, `perform_farm_work()`, and `step_wells_and_spoilage()`.
- `settlements.py`: `BuildingRegistry` (`data/buildings_registry.json` — 11 functional buildings) and `SettlementSystem` coordinating deterministic organic founding (evaluating persisted `citizen.recent_positions` for 100% save/load reproducibility), flexible spacing (`7` preferred, `>= 4` in rich corridors, zero overlap), construction planning & labor, `Basic Workshop` `-25%` effort/wear bonus, seasonal wear/repair/collapse, 5-tier lifecycle (`Encampment` → `City`), abandonment to historical ruins, voluntary residency, autonomous nomads, and family co-migration.
- `governance.py`: `GovernanceSystem` managing 5 governance structures, mortal leadership selection & succession with recorded `leadership_history`, non-combat polities (`Independent Settlement`, `Clan Territory`, `Confederation`, `City-State`, `Kingdom`), political `is_capital` designation independent of size tier, and 4 territorial influence layers (`resource_use`, `community`, `political`, `overlap`).
- `guilds.py`: `GuildRegistry` (`data/guilds_registry.json` — 6 non-combat associations) and `GuildSystem` managing autonomous guild founding, voluntary joining, Guildmaster succession, recorded activities, and per-settlement Knowledge Archives.

### Staggered Macro Cadence & Save/Load Determinism
- Every `5` ticks: farm crop growth, well draw, spoilage, and shortage tracking.
- Every `15` ticks: organic settlement founding, voluntary residency/migration, and settlement construction planning.
- Every `30` ticks: seasonal building wear & tier evaluation, mortal governance & succession, polity formation/dissolution, territorial layer recomputation, autonomous guilds, and Knowledge Archives.
- `simulation_hash` versioned to `prometheus-v0.5-sim`, incorporating living citizens, active/abandoned settlements, buildings, farms, polities, and guilds. Immutable terrain `world_hash` remains preserved from v0.1–v0.4.

### SQLite Schema v5 (`database.py`, `repository.py`)
- Non-destructive migration backed up automatically via `sqlite3.Connection.backup()` + `PRAGMA integrity_check` (`prometheus_pre_v5_from_v4_*.db`).
- Additive columns on `citizens` (`home_settlement_id`, `home_x`, `home_y`, `nomadic_preference`, `guild_id`) and `citizen_skills` (`historical_highest_rank`, backfilled from existing v0.4 ranks).
- New tables: `settlements`, `buildings`, `farm_plots`, `polities`, `guilds`, persisted via dirty-only incremental upserts.

### New REST Endpoints & Frontend Components
- `GET /api/worlds/active/settlements`, `GET /api/worlds/active/settlements/{settlement_id}`, `GET /api/worlds/active/polities`, `GET /api/worlds/active/guilds`, `GET /api/worlds/active/territory`, and expanded `/api/registries` (`11` buildings, `6` guild types, `14` skills, `12` classes, `12` titles) + expanded `CompactMapFrame`, `ChronicleSummary`, and WebSocket `civic` payloads.
- Frontend: `CivicPanel.tsx` (Settlement Directory, Settlement Inspector, Polities, Guilds), upgraded `WorldCanvas.tsx` (distinct geometric icons per tier + Capital crown + Abandoned Ruins, `Settlements`/`Territory` overlays, `Infra` toggle), clickable Home/Guild/Peak-Rank badges in `CitizenStatusWindow.tsx`, and expanded v0.5 `ChronicleModal.tsx`.


---

## Version 0.6 Architecture Additions — Prosperity: The Age of Commerce

### New Simulation Subsystems (`backend/app/simulation/`)
- `crafting.py`: `RecipeRegistry` (`data/recipes_registry.json` — `13` commodities, `23` recipes, `17` item templates, zero leather), `classify_rarity()` (`Common`–`Epic` strictly justified; `Legendary`/`Mythic`/`Divine` gated), and `CraftingSystem` coordinating input/output/waste conservation, equipment bonuses, durability wear/repair/breakage, and full provenance logs.
- `wealth.py`: `format_copper()` (`100c = 1s`, `100s = 1g`) and `WealthSystem` coordinating atomic integer copper transfers, lawful minting/retirement, exact world currency conservation auditing (`total_currency_in_world()`), strictly idempotent `settle_inheritance()`, and persistent `UnclaimedEstateData` records for unaffiliated estates.
- `economy.py`: `EconomySystem` driving EMA-smoothed bounded `[0.35×, 3.20×]` local scarcity pricing, distinct `currency_issuing` (Marketplace + Smeltery + leader + real ore/minerals + seasonal cap) vs. `currency_accepted` (trade/polity spread without requiring a Smeltery), emergency communal food/water floor shielding, autonomous market buy/sell/barter, and guild voluntary dues/stipends.
- `trade.py`: `TradeSystem` driving bounded O(S × 6) neighbor trade discovery within `28` tiles, terrain-weighted route cost estimation, strictly physical tile-by-tile `CaravanData` movement with travel rations and boot wear, delivery settlement, persistent `TradeRouteData` & formal trade agreements (`>= 3` trips), and safe abort/merchant-death handling.

### Staggered Economic Cadence & Save/Load Determinism
- Every `1` tick: active caravan physical movement inside `CitizenSystem.step_citizens()`.
- Every `15` ticks: `EconomySystem.step_prices()` updating local scarcity prices.
- Every `30` ticks: `EconomySystem.step_currency_and_minting()`, `EconomySystem.step_guild_economics()`, and `TradeSystem.dispatch_caravans()`.
- `simulation_hash` versioned to `prometheus-v0.6-sim`, incorporating items, trade routes, caravans, unclaimed estates, citizen wallets, and guild/settlement treasuries while keeping immutable genesis `world_hash` intact.

### SQLite Schema v6 (`database.py`, `repository.py`)
- Non-destructive migration backed up automatically via `sqlite3.Connection.backup()` + `PRAGMA integrity_check` (`prometheus_pre_v6_from_v5_*.db`).
- Additive columns on `citizens`, `families`, `settlements`, `buildings`, and `guilds` (all initialized to `0`/`false`/`empty` on existing worlds — zero auto-granted wealth, items, or markets).
- Five new tables: `items`, `trade_routes`, `caravans`, `market_transactions`, and `unclaimed_estates`, persisted via dirty-only incremental upserts.

### New REST Endpoints & Frontend Components
- `GET /api/worlds/active/economy`, `/trade-routes`, `/caravans`, `/items`, `/transactions`, `/unclaimed-estates`, plus expanded `/api/registries`, `CompactMapFrame`, `ChronicleSummary`, and WebSocket `economy` payloads.
- Frontend: `EconomyPanel.tsx` (`Markets`, `Items`, `Trade` sub-tabs), local inline-SVG `ItemIcon.tsx`, `Trade` Canvas overlay in `WorldCanvas.tsx`, expanded `CitizenStatusWindow.tsx` (`Wallet`, `7` Equipment Slots, provenance, transactions), Civic treasury/currency indicators, and 5 new notification category filters.


---

## Version 0.7 Architecture Additions — Arcana: The Awakening of Magic

### New Simulation Subsystems (`backend/app/simulation/`)
- `mana.py` (upgraded): Separates immutable ambient `tile.mana_concentration` (`[0.08, 1.0]`) from consumable `tile.mana_reserve` (`[0.0, max_mana_reserve]`, `max_mana_reserve = round(20 + 80 * mana_concentration, 1)`), implements `O(D)` depleted-tile regeneration (`depleted_tiles`), strictly conserved `draw_tile_mana()`, `meditate_mana()`, and `mana_fatigue` decay.
- `magic.py`: `MagicRegistry` (`data/disciplines_registry.json` — 10 disciplines; `data/spells_registry.json` — 5 Complexity Tiers I–V + 20 practical non-combat spells) and `MagicSystem` coordinating organic regional magical awakening (`~15–35%` adult balancing target over 10–25y, zero species exclusion, strict `high_fantasy_isekai` guard), local-only spell discovery & archive/mentor transmission, failure risk with zero-XP miscast anti-exploit, and all 20 non-combat spell effects.
- `enchanting.py`: `EnchantmentRegistry` (`data/enchantments_registry.json` — 7 non-combat enchantments, `max_enchantments_per_item = 1`; `data/unique_skills_registry.json` — 8 achievement-gated Unique Skills) and `EnchantmentSystem` enforcing single-enchantment caps, real material + personal/tile mana deduction, permanent provenance, earned `Legendary` & `Mythic` artifact promotion (`Divine` reserved), and separate mundane `cultural_significance` (`ordinary`, `notable`, `cherished_heirloom`, `historic_relic`).
- `technology.py`: `TechnologyRegistry` (`data/technologies_registry.json` — 10 Scientific + 6 Arcane/Magitech technologies + 4 civic Magitech devices) and `TechnologySystem` managing organic settlement research projects (Scientific track active in BOTH themes; Arcane/Magitech strictly `high_fantasy_isekai`), physical trade-caravan diffusion, collapse knowledge loss with permanent `HistoricalDiscoveryRecord` logs, and all 5 Early Magitech systems (`Mana Crystal`, `Mana Lamps`, `Mana-Assisted Irrigation`, `Arcane Furnace`, `Enchanted Preservation Vault`) with strict dormancy on charge exhaustion and zero self-recharge.

### Staggered Arcana & Research Cadence & Save/Load Determinism
- Every `1` tick: `ManaSystem.step_tile_mana_regeneration()` (`O(D)` depleted tiles only) + periodic citizen shifts (`cast_spell`, `meditate_mana`, `study_magic`, `enchant_item`, `research_tech`).
- Every `15` ticks: `TechnologySystem.step_research_and_magitech()` (research projects, Mana Crystal charging, Magitech device installation & upkeep/dormancy).
- Every `30` ticks: `MagicSystem.evaluate_awakening()`, `EnchantmentSystem.evaluate_unique_skills()`, and `TechnologySystem.refresh_knowledge_preservation()`.
- `simulation_hash` versioned to `prometheus-v0.7-sim`, incorporating tile `mana_reserve`, citizen awakening/fatigue/spells/unique skills, item enchantments/cultural significance, settlement crystal charge/technologies, research projects, and Magitech devices while keeping immutable genesis `world_hash` intact.

### SQLite Schema v7 (`database.py`, `repository.py`)
- Non-destructive migration backed up automatically via `sqlite3.Connection.backup()` + `PRAGMA integrity_check` (`prometheus_pre_v7_from_v6_*.db`).
- Additive columns on `tiles`, `citizens`, `items`, and `settlements` (zero auto-granted awakenings, spells, enchantments, technologies, or Magitech on existing worlds).
- Six new tables: `citizen_spells`, `citizen_unique_skills`, `settlement_technologies`, `research_projects`, `magitech_devices`, and `historical_discoveries`, persisted via dirty-only incremental upserts.

### New REST Endpoints & Frontend Components
- `GET /api/worlds/active/arcana`, `/mages`, `/research`, `/magitech`, `/artifacts`, `/discoveries`, plus expanded `/api/registries` (`34` skills, `26` classes, `26` titles, `15` buildings, `9` guild types, `10` disciplines, `20` spells, `8` unique skills, `7` enchantments, `16` technologies, `4` Magitech devices), `CompactMapFrame`, `ChronicleSummary`, and WebSocket `arcana` payloads.
- Frontend: `ArcanaPanel.tsx` (`Mages`, `Research & Tech`, `Artifacts` sub-tabs), upgraded `Mana` overlay reflecting live `mana_reserve / max_mana_reserve`, Sector Inspector `MANA RESERVE` bar, expanded `CitizenStatusWindow.tsx` (`ARCANA & MAGICAL RESONANCE`, `Magical Fatigue`, active buffs, known spells, Unique Skills, enchantment & cultural significance provenance), and 8 new notification category filters.

---

## Version 0.7.1 Stabilization Architecture Updates (`v0.7.1`)
- **Caravan Survival Pipeline (`trade.py`, `citizens.py`)**: `TradeSystem.dispatch_caravans()` enforces route-aware food/water requirements (`_estimate_leg_provisions`), carrying capacity (`_merchant_provision_cap`), and emergency communal reserve protection before dispatch; `_arrive_at_destination()` resupplies provisions for the return leg; `step_caravan_for_merchant()` supports en-route freshwater drinking (`consume_tile_freshwater`), travel rest, and emergency survival abort returning `False` so `CitizenSystem.step_citizens()` invokes standard survival AI on the same tick while conserving all cargo and copper.
- **Elapsed-Time Wear & Affordable Maintenance (`settlements.py`, `citizens.py`, `engine.py`)**: `step_seasonal_maintenance_and_tiers(..., elapsed_ticks=90)` scales decay strictly by `elapsed_ticks / 90.0`; `select_best_maintenance_target()` scans all worn buildings (`condition < 0.72`) for the highest-priority currently affordable repair.
- **SQLite Farm Synchronization & Load Reconciliation (`settlements.py`, `repository.py`, `engine.py`)**: `SettlementSystem.deleted_farms` propagates to `WorldRepository.save_world_progress(..., deleted_farm_ids=...)` for atomic `DELETE FROM farm_plots`; `_activate_systems()` runs non-destructive load-time reconciliation for stale/duplicate `farm_plots` and dangling `partner_id` pointers (`BloodlinesSystem.reconcile_dangling_partners()`).

---

## Version 0.8 Legends Architecture Updates (`v0.8.0`, Schema v8)
- **Modular v0.8 Simulation Engines (`backend/app/simulation/`)**:
  - `ecology_fauna.py`: `WildlifeRegistry` (`7` species), `MonsterRegistry` (`8` original High Fantasy monsters), `FaunaEcologySystem` (bounded carrying capacities, `>= 5`-tile settlement threat buffers, real `ManaSystem.draw_tile_mana` upkeep, `ResourceLedger` harvesting, and `compute_threat_grid()`).
  - `combat.py`: `CombatSystem` deterministic melee/ranged/magical encounter resolution activating equipment combat stats & durability wear, bounded injuries & `recover_injury`, survival-first tactical retreat (`< 40%` HP), permanent mortality cleanup, and exact per-item contribution tracking enforcing the **Divine** artifact gate.
  - `adventurers.py`: `QuestRegistry` (`10` condition-driven quest templates), `AdventurerSystem` managing voluntary registration/retirement, `F–SSS` ranks, 100% upfront copper escrow (`WealthSystem.total_currency_in_world()` audited), atomic escrow refunds, terrain/distance-aware round-trip provisioning (`_estimate_route_cost`, `_estimate_party_provisions`, `_party_carry_capacity`) with strict over-capacity and emergency-floor refusal, conserved en-route food/water foraging, critical-survival rest override, emergency disbanding in all phases including `returning` (`_disband_party_safely`), stateless deterministic bounded coastal BFS (`_next_land_step`), and total-wipe estate conservation (`_handle_total_party_wipe` into SQLite-persisted `UnclaimedEstateData`).
  - `dungeons.py`: `DungeonRegistry` & `DungeonSystem` managing the 5-floor **Celestial Labyrinth** (High Fantasy only), physical discovery, persistent room mapping, finite caches, dormancy mana replenishment, and permanent non-respawning Floor Guardians.
  - `diplomacy.py`: `DisasterRegistry` & `DiplomacyAndDisastersSystem` managing pairwise inter-polity treaties/disputes/limited defensive skirmishes and `5` traceable regional hazards (`4` natural + `Leyline Mana Surge`).
- **SQLite Schema v8 (`database.py`, `repository.py`)**: Automatic verified `pre_v8_from_v7` backup, additive `worlds` (`ecosystems_initialized`, `labyrinth_discovered`, `labyrinth_x`, `labyrinth_y`), `citizens` combat/adventurer columns, and `unclaimed_estates.materials_json` (for total-wipe expedition estate conservation), `10` composite-keyed tables (`wildlife_entities`, `monsters`, `adventurer_parties`, `quests`, `dungeons`, `dungeon_floors`, `expeditions`, `combat_records`, `diplomatic_relations`, `world_disasters`), dirty-only upserts, and atomic `DELETE` sweeps (`deleted_wildlife`, `deleted_monsters`, `deleted_parties`, `deleted_quests`, `deleted_disasters`). Existing migrated worlds default to `ecosystems_initialized = 0` until explicit observer confirmation.
- **API & Legends Observation Terminal (`routes.py`, `LegendsPanel.tsx`, `WorldCanvas.tsx`, `terminal.css`)**: `11` new REST routes (`/initialize-ecosystems`, `/legends`, `/bestiary`, `/adventurers`, `/parties`, `/quests`, `/dungeon`, `/combat`, `/artifacts/archive`, `/diplomacy`, `/disasters`), expanded `/registries` & `CompactMapFrame`, `Legends` dock tab (6 sub-tabs), `Threat` Canvas overlay + markers, expanded Soul Status Window & Chronicle Report, and full `KI-025` `1280×800` responsive fixes.


---

## Version 0.9.0 Architecture — Otherworld: Beyond the Veil

### New Backend Modules
- `backend/app/simulation/otherworld.py` & `data/otherworld_registry.json`: Data-driven registry of `10` original former-world backgrounds (`3` fragmented memories each) and `6` bounded subtle Veil traits; deterministic organic arrivals (`reincarnated` on High Fantasy births, rare `transmigrated` / `summoned` convergence arrivals) and full **Otherworlder Registry** builder (`build_otherworlder_registry`).
- `backend/app/simulation/interventions.py`: `ObserverInterventionSystem` enforcing strict `observe_only` guard (`PermissionError` → `HTTP 403`), explicit confirmation (`confirmed=True`), Natural Civilization supernatural prohibition, and exact `ResourceLedger` audit deltas (`observer_resources_granted`, `observer_mana_injected`, `observer_mana_drained`).
- `backend/app/simulation/narration.py` & `ollama_client.py`: 100% offline deterministic `ChronicleNarrator` (SHA-256 `source_fact_hash`, `5` scopes, `3` styles, explicit `[ORGANIC HISTORY]` vs. `[OBSERVER INTERVENTIONS]` sections) plus strictly loopback-only (`127.0.0.1`/`localhost`), disabled-by-default, read-only `LocalOllamaClient` with automatic offline fallback.
- `backend/app/simulation/hall_of_legends.py`: `HallOfLegendsSystem` indexing genuinely earned achievements across `8` categories with `origin_purity` stamping, preserved artifact provenance, and cross-generational `BloodlineLineageSummary` (`recommended_follow_citizen_id`).

### Schema v9 (Non-Destructive Upgrade)
- Automatic pre-migration backup (`data/backups/prometheus_pre_v9_from_v8_20261217T151346Z.db`, `33,558,528` bytes, `PRAGMA integrity_check = ok`).
- Additive columns on `worlds` (`otherworld_enabled`, `observer_mode`, `intervention_count`), `citizens` (`origin_kind`, `otherworld_background_id`, `otherworld_arrival_tick`, `otherworld_memories_json`, `otherworld_trait_id`, `observer_influenced`), and `world_events` (`source_kind`).
- New composite-keyed tables: `observer_interventions`, `chronicle_entries`, `hall_of_legends_entries`, and `sanctuary_wards`.
- All 5 existing worlds retain `otherworld_enabled = 0`, `ecosystems_initialized = 0`, and `observer_mode = 'observe_only'`.

### New v0.9 REST Endpoints & Frontend Components
- **REST (`routes.py`)**: `GET /api/worlds/active/otherworld`, `/otherworlders`, `/interventions`, `/hall-of-legends`, `/bloodlines/{family_id}/lineage-summary`, `/chronicles`, `/narration/ollama/status`; `POST /api/worlds/{world_id}/enable-otherworld`, `/observer-mode`, `/interventions`, `/chronicles/generate`, `/narration/ollama/config`.
- **Frontend**: `HallOfLegendsModal.tsx` (Hall + Otherworlder Registry), `NarrationModal.tsx` (Offline Chronicler + Optional Local Ollama drawer), `InterventionModal.tsx` (Observer Console + Audit Log), expanded `CitizenStatusWindow.tsx` (Origin Dossier + Follow Bloodline), `WorldCanvas.tsx` (Veil halos, Sanctuary Wards, `KI-029` estate markers).


---

## Version 1.0.0 Architecture — Worlds Without End (Schema v10)

### World Scale & Large-World Performance
- **Continental Noise Scaling (`world_gen.py`, `config.py`)**: `ALLOWED_WORLD_SIZES = (64, 128, 256)` with `CONTINENTAL_NOISE_SCALE = {64: 1.0, 128: 1.35, 256: 1.85}` preserving bit-for-bit legacy `64×64` `world_hash` and `simulation_hash` compatibility.
- **Area-Scaled Ecology & Trade (`ecology_fauna.py`, `trade.py`)**: Smooth area scaling (`1.0×` exact on `64×64`; `min(2.5, sqrt(area / 4096))` for wildlife/monster caps; `28 * (area / 4096)^0.35` for physical trade route range).
- **Large-World Cadence & Columnar Packed Tiles (`ecology.py`, `engine.py`, `routes.py`)**: Staggered 5-tick climate & renewable-tile sweeps and 15-tick grid-telemetry refreshes strictly gated on `len(tiles) > 4096` (keeping `64×64` 100% identical). `/api/worlds/active/tiles-packed` delivers quantized columnar arrays (`10×–15×` smaller than `TileData[]` JSON). Live Windows RSS memory via `ctypes` `GetProcessMemoryInfo` (`get_process_memory_mb()`).

### World Management, Checkpoints & Portable `.promworld.zip` Archives (`world_management.py`)
- **Dynamic Schema Introspection**: Discovers all `world_id`-scoped tables via `sqlite_master` + `PRAGMA table_info` to perform atomic, FK-verified world cloning (fresh UUID `world_id`, omitting `AUTOINCREMENT` `id` on the 5 log tables to avoid PK collisions while preserving all citizen, family, settlement, item, provenance, chronicle, and Hall IDs).
- **Schema v10 (`database.py`)**: Automatic verified `pre_v10_from_v9` backup; adds `world_checkpoints` table plus composite indexes (`idx_checkpoints_world_tick`, `idx_world_events_world_tick_cat`, `idx_citizens_world_status_family`, `idx_market_tx_world_tick`).
- **Manual Checkpoints & Confirmed Rollback**: Exports vacuumed standalone single-world SQLite files into `data/checkpoints/`; confirmed rollback (`confirmed=True`) ALWAYS creates a verified `pre_rollback_*` backup before atomically restoring while preserving checkpoint metadata.
- **Portable `.promworld.zip` Snapshot Format**: Flat zip containing `manifest.json` (`WorldArchiveManifest`, `archive_format_version="1.0"`, `archive_type="world_snapshot"`, explicit `replay_note`) and vacuumed `world.db`. Import enforces `<= 128 MB` compressed / `<= 256 MB` uncompressed limits, strict path-traversal/zip-slip & member allowlist rejection, SHA-256 verification, SQLite magic + `PRAGMA integrity_check` + `PRAGMA foreign_key_check` + untrusted-table allowlist, and fresh unique `world_id` assignment by default.

### Standalone Offline Desktop Runtime (`main.py`, `launcher.py`, `START_PROMETHEUS.bat`)
- `create_app()` detects `frontend/dist/index.html`, mounts `/assets`, and serves the SPA on `http://127.0.0.1:8000` without shadowing `/api/*` or `/ws/*` (`app.state.static_frontend_served = True`), eliminating Node.js at runtime while preserving Vite `127.0.0.1:5173` dev mode.
- `launcher.py` performs localhost-only port-8000 checks (reopening browser if Prometheus is already running; refusing with a clear message without killing unrelated processes if occupied by another app), waits on `/api/health`, opens Edge/Chrome `--app` mode with browser fallback, and traps `Ctrl+C` for graceful autosave shutdown.

### New v1.0 REST Endpoints & Frontend Components
- **REST (`routes.py`)**: `GET /api/worlds/active/tiles-packed`, `/events/search`, `/analytics`; `GET /api/worlds/compare`; `PATCH /api/worlds/{id}/rename`; `POST /api/worlds/{id}/clone`; `GET/POST /api/worlds/{id}/checkpoints`; `POST /api/worlds/{id}/checkpoints/{cid}/rollback`; `GET /api/worlds/{id}/export-archive`; `POST /api/worlds/import-archive`; `GET/POST /api/system/backups`; `POST /api/system/backups/{filename}/verify`; `GET /api/system/diagnostics`.
- **Frontend**: Chunked `64×64`-tile `WorldCanvas.tsx` with `Rich Map` / `Classic` toggle, 3-tier zoom LOD, floating Map Search/Jump bar, and non-passive wheel listener (`KI-015` resolved); `ObservatoryModal.tsx` (SVG charts, global SQLite event search, offline `.md`/`.html`/`.json` exports); `WorldManagerModal.tsx`; `DiagnosticsModal.tsx`; World Scale selector with `256×256` confirmation in `WorldControlDock.tsx`.

## v1.1 — 3D World Map

- `WorldCanvas.tsx` owns map state (layer, toggles, search, HUD) and renders either the 2D canvas or the lazily loaded `WorldMap3D.tsx`.
- `src/map3d/terrain.ts`: pure, unit-tested math (height field, tile picking by ray-marching, deterministic scenery placement). No three.js or DOM.
- `src/map3d/colors.ts`: tile colours; data layers reuse the 2D ramps so both views share one legend.
- `src/map3d/overlay.ts`: paints territory, farms, roads, trade routes, zones and grid onto a canvas draped over the terrain.
- `src/map3d/WorldScene.ts`: three.js scene. Geometry is rebuilt only when elevation changes; seasonal updates refresh one small texture; people, trees and buildings are instanced. Frames are capped when idle to leave CPU for the simulation. `people.ts` and `creatures.ts` draw and move people, animals and monsters; their wandering is decoration and never reaches the simulation.
- Strictly visual: scenery placement uses a coordinate hash, never the simulation RNG, and nothing is written back.

## v1.1 — Player City Building

- `simulation/city_management.py` holds every rule (reach, terrain, cost, limits, refunds, jobs). `build_options` and the actions share the same checks, so the menu and the outcome cannot disagree.
- Orders use the existing audited route, `POST /api/worlds/{id}/interventions`, with eight more types: `place_building`, `demolish_building`, `repair_building`, `prioritize_building`, `assign_workers`, `recruit_settlers`, `rename_settlement`, `set_auto_build`. The route is async, so an order runs between ticks and never during one.
- `GET /api/worlds/active/settlements/{id}/build-options?free=` returns allowed buildings, valid tiles, costs, refunds and the rank goal.
- Schema v12 adds `settlements.management_json`, `buildings.player_ordered` and `buildings.materials_paid_json`.
- Frontend: `src/city/useCityBuilder.ts` (selection, hotkeys, orders), `CityCommandPanel.tsx` (deck), `map3d/buildingModels.ts` (models). It displays server decisions and holds no rules of its own.

## v1.1 — Walls, Towers & Armies

- `simulation/military.py`: `MilitarySystem` holds armies and raiders and advances them once per tick from `SimulationEngine`. `WarContext` hands it the state it may change; it never imports the engine. With no armies and no raids allowed, its step returns at once without drawing random numbers.
- Randomness comes only from the `military_v11:{tick}` stream. Armies enter `simulation_hash` only when there are any.
- Soldiers are ordinary citizens whose `party_id` is the army id, so the citizen, migration and trade systems leave them alone while they serve.
- Orders use `POST /api/worlds/{id}/interventions` with `place_walls`, `train_soldiers`, `command_army`, `disband_army` and `set_raids`. `build-options` also returns `units` and `recruits`; map frames carry `armies` and `tower_shots`.
- `SimulationEngine._bury_fallen` is the single path for deaths in war, used by armies and by realm conflicts.
- Schema v13 adds the `armies` table and keys `road_segments` and `faction_conflicts` by `(world_id, id)`.
- Frontend: walls are drawn as posts plus arms towards neighbouring walls (`WALL_ARMS`); armies, banners and tower shots are drawn by `WorldScene.setArmies`.

## v1.1 — Rival Kingdoms

- `simulation/kingdoms.py`: `KingdomsSystem` decides for every realm the player does not lead. It acts only through the rules the player uses (`city_management.place_building`, `MilitarySystem.train` and `command`, `ConflictSystem.declare`) and draws only from the `kingdoms_v11:{tick}` stream.
- Work is spread out: each city thinks every 10 ticks, realms command their armies every 10 and consider war every 30.
- While rivals are on, the abstract realm wars in `conflicts.py` no longer kill, displace or transfer cities; real armies do that (`battles`).
- Orders `set_rivals` and `offer_peace` use the audited intervention route. Frames and the full state carry `rivalry`; army views carry `ai` and `foe`.
- Schema v14 adds `worlds.rivalry_json`. The state enters `simulation_hash` only when rivals are in use.

## v1.1 — Goals & Guided Start

- `simulation/goals.py`: `GoalsSystem` holds one goal per world and measures it once per tick, after the day's fighting. It only reads the world and is not part of `simulation_hash`; choosing a goal may turn on raids or rivals through the same switches the player has.
- The order `set_goal` uses the audited intervention route; without a goal it gives the current one up. `GET /api/worlds/active/settlements/{id}/goals` lists the choices for a city. Frames and the full state carry `goal`.
- `src/city/guide.ts` derives finished guide steps from the world. Only the guide's own memory (on or off, finished steps) is kept in the browser.
- Schema v15 adds `worlds.goal_json`. Leagues live in `worlds.rivalry_json`; `SettlementManagement.raids_beaten` counts beaten raids.

## v1.1 — Sky, Weather, Sounds & Map Quality

- `src/map3d/sky.ts` and `weather.ts` are pure: they turn the time since the map opened, the tile and the season into light and weather. `WorldScene` applies them through shared uniforms (`uNight`, `uSnow`, `uWet`, `uClouds`, `uDaylight`). Data layers keep plain daylight.
- `src/audio/ambience.ts` synthesizes every sound with Web Audio. `WorldScene.surroundings()` tells it what is in view.
- `src/map3d/quality.ts` holds the levels of the map and `Pace`, which steps down one level when most pictures of the last seconds took longer than 50 ms. It never steps back up by itself.
- Preferences reach the map as attributes of the document (`data-day`, `data-weather`, `data-world-sounds`, `data-map-quality`). Nothing here reaches the simulation.

## v1.1 — Following, Cavalry & Ships

- `src/utils/lifeStory.ts` turns recorded events of a citizen into a short story; `FollowCard.tsx` shows it and `WorldScene.setFollow` moves the camera.
- `military.py`: an army of riders only, or one at sea, takes two strides a day. `_route(..., sails=True)` allows open water for armies whose city has a harbour or whose ships are with them (`ArmyData.ships`). Armies are stored as JSON, so the schema stays v15.
- `Crowd` lets a figure keep a place beside a leader (`beside`, `lift`), and `Herd` lets a horse or ship follow one (`follows`), so riders, crews and mounts never drift apart. Models: `art/buildings/riders.py`.
