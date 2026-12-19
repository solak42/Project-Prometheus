# Project Prometheus — Technical Architecture

**Document Scope**: Full-stack system design, module boundaries, API/WebSocket contracts, SQLite schema, Canvas rendering pipeline, and scaling architecture.  
**Implementation Status**: **v0.9.0 Otherworld is finalized and tagged locally** (`v0.1.0`–`v0.9.0` recovery checkpoints preserved, SQLite Schema v9 with automatic pre-migration backups); Version 1.0 has not yet been started.

---

## 1. High-Level System Architecture

Project Prometheus uses a strictly local client-server architecture bound exclusively to `127.0.0.1`:

- **Simulation Backend**: Python `3.10.11`, FastAPI, Uvicorn, Pydantic v2, standard-library `sqlite3`. Runs on `127.0.0.1:8000`.
- **Persistence Store**: Embedded SQLite database at `c:\Projects\Prometheus\data\prometheus.db` configured in Write-Ahead Logging (WAL) mode with foreign key cascades enabled.
- **Observation Terminal Frontend**: React 19, TypeScript 5.8, Vite 6, HTML5 2D Canvas, locally bundled `lucide-react` icons, and custom CSS variables. Dev server runs on `127.0.0.1:5173` and proxies `/api` and `/ws` directly to `127.0.0.1:8000`.

```text
[Observation Terminal UI: 127.0.0.1:5173]
   ├── TopTelemetryBar (Clock, Playback, Seed/Hash, Save)
   ├── WorldControlDock (World Genesis & SQLite Archive)
   ├── WorldCanvas (HiDPI 64x64 HTML Canvas, Offscreen Buffer, Pan/Zoom/Overlays)
   └── InspectorPanel (Sector Inspector, Planetary Telemetry, Genesis Log)
            │
            │  HTTP JSON (/api/*) + WebSocket (/ws/simulation)
            ▼
[FastAPI Simulation Server: 127.0.0.1:8000]
   ├── app/api/routes.py & ws.py (Thin HTTP/WS Adapters)
   ├── app/simulation/engine.py (Active State, Asyncio Tick Loop, Subscriber Fan-out)
   ├── app/simulation/clock.py (Tick/Calendar Arithmetic, Playback Speeds)
   ├── app/simulation/world_gen.py + noise.py + rng.py (Deterministic 64x64 Generator)
   └── app/storage/repository.py + database.py (Transactional SQLite WAL Persistence)
            │
            ▼
[Local SQLite Database: c:\Projects\Prometheus\data\prometheus.db]
```

---

## 2. Repository Layout (v0.1 Actual)

```text
c:\Projects\Prometheus\
├── README.md, AGENTS.md, ROADMAP.md, CHANGELOG.md, .gitignore
├── docs/
│   ├── architecture.md
│   └── simulation_design.md
├── KnowledgeBase/               # Structured NotebookLM knowledge corpus
├── data/                        # Runtime SQLite storage (gitignored)
├── backend/
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py              # FastAPI factory, lifespan start/stop, CORS
│   │   ├── core/config.py       # Host/port, DB path, 64x64 dims, calendar constants
│   │   ├── models/schemas.py    # Pydantic v2 DTOs
│   │   ├── simulation/
│   │   │   ├── rng.py           # SeededRNG & SHA-256 stream derivation
│   │   │   ├── noise.py         # Pure-Python 2D Perlin-style gradient fBm noise
│   │   │   ├── world_gen.py     # 64x64 terrain, biomes, resources, SHA-256 world_hash
│   │   │   ├── clock.py         # SimulationClock (Year/Season/Day, speeds 1x-10x)
│   │   │   └── engine.py        # SimulationEngine & asyncio broadcast loop
│   │   ├── storage/
│   │   │   ├── database.py      # SQLite connection, WAL pragmas, schema_migrations
│   │   │   └── repository.py    # World CRUD, 4,096-tile bulk writes, event log
│   │   └── api/
│   │       ├── routes.py        # REST endpoints (/api/*)
│   │       └── ws.py            # WebSocket stream (/ws/simulation)
│   └── tests/                   # Pytest suites (determinism, world_gen, clock, storage, api)
└── frontend/
    ├── package.json, tsconfig.json, vite.config.ts, index.html
    └── src/
        ├── main.tsx, App.tsx
        ├── api/client.ts        # Typed REST client & auto-reconnecting WS client
        ├── types/simulation.ts  # TypeScript interfaces mirroring Pydantic DTOs
        ├── styles/terminal.css  # Dark charcoal/navy + cyan/amber terminal theme
        ├── utils/mapColors.ts   # Layer color pipelines & Vitest tests
        └── components/          # TopTelemetryBar, WorldControlDock, WorldCanvas, InspectorPanel, ConfirmDialog
```

---

## 3. REST & WebSocket Interface Contract (v0.1)

### REST Endpoints
| Method | Endpoint | Behavior |
| :---: | :--- | :--- |
| `GET` | `/api/health` | Service status, version (`0.1.0`), milestone (`Genesis`), active world ID, `offline_ready: true` |
| `GET` | `/api/worlds` | List all saved worlds ordered by `updated_at DESC` |
| `POST` | `/api/worlds` | Generate new deterministic 64×64 world from `{ name, seed? }`, persist to SQLite, activate paused at tick 0 |
| `GET` | `/api/worlds/active` | Return full active world payload (`world`, 4,096 `tiles`, `clock`, `events`) or `null` |
| `POST` | `/api/worlds/{world_id}/load` | Restore saved world from SQLite, log `LOAD` event, activate paused at saved tick |
| `POST` | `/api/worlds/{world_id}/save` | Persist current tick to SQLite and append `SNAPSHOT` event |
| `DELETE` | `/api/worlds/{world_id}` | Cascade-delete world, tiles, and events from SQLite; clear active state if deleted world was active |
| `POST` | `/api/simulation/control` | Control simulation clock: `{ action: "pause" \| "resume" \| "step" \| "set_speed", speed?: 1\|2\|5\|10 }` |

### WebSocket Telemetry Stream (`/ws/simulation`)
- On connect, immediately sends the current `clock_update` frame.
- Streams real-time JSON frames whenever the tick advances, playback state changes, or the active world switches:
  - `type: "clock_update"` — carries `world_id` and updated `clock` (`tick`, `year`, `season`, `day`, `running`, `speed`).
  - `type: "world_changed"` — notifies connected terminal views to refresh active world state and archive metadata.
- Uses bounded per-subscriber `asyncio.Queue(maxsize=64)` dropping oldest frames under backpressure so slow clients never stall the simulation loop.

---

## 4. SQLite Persistence Architecture

### Connection & Durability Settings (`database.py`)
- `PRAGMA foreign_keys = ON;`
- `PRAGMA journal_mode = WAL;`
- `PRAGMA synchronous = NORMAL;`
- Thread-safe write serialization via `threading.RLock()`.
- Automatic startup restore: on server boot, `SimulationEngine.start()` loads the most recently updated saved world (paused at its last saved tick). On graceful shutdown, `SimulationEngine.stop()` persists the active tick cleanly.

### Schema Version 2 (Implemented in v0.2)
- `schema_migrations(version PK, applied_at)` — tracks versions `1` and `2`. Before applying Migration v2 on any existing v1 database, `Database.create_consistent_backup()` uses SQLite's online `backup()` API to save a WAL-safe snapshot under `data/backups/prometheus_pre_v2_migration_<timestamp>.db`.
- `worlds(..., autosave_interval INTEGER DEFAULT 30, last_autosave_tick INTEGER DEFAULT 0)` — adds configurable periodic autosave alongside mandatory 90-tick seasonal autosave.
- `tiles(..., base_moisture REAL, base_temperature REAL, aridity REAL, fertility REAL, seasonal_condition TEXT, max_resource_amount INTEGER)` — preserves original v0.1 terrain baselines and carrying capacities non-destructively.
- `climate_history(id AUTOINCREMENT PK, world_id, tick, year, north_season, south_season, mean_temperature, north_temperature, equator_temperature, south_temperature, mean_moisture, mean_aridity, mean_fertility, renewable_total, nonrenewable_total, created_at, FK -> worlds ON DELETE CASCADE)`.
- New REST sync endpoint `GET /api/worlds/active/tiles` and `POST /api/simulation/control` action `set_autosave`.

### Planned Schema Evolution (v0.2–v0.8)
Future milestones will apply monotonic migrations (`version = 2, 3, ...`) adding normalized tables (`citizens`, `relationships`, `skills`, `settlements`, `structures`, `inventories`, `trade_routes`, `polities`, `technologies`, `cultures`, `diplomatic_relations`) without breaking v0.1 worlds.

---

## 5. HTML Canvas Rendering Pipeline (`WorldCanvas.tsx`)

To deliver crisp 60fps interaction on Windows HiDPI displays:
1. **Offscreen Terrain Cache**: Renders the `64 × 64` grid at `16px` per tile (`1024 × 1024` offscreen canvas) whenever `tiles`, active `layer` (`biome`, `resources`, `elevation`, `moisture`), `showGrid`, or `showResourceNodes` changes.
2. **HiDPI Live Compositing**: Scales the visible canvas backing store by `window.devicePixelRatio` using `ResizeObserver`, blits the cached offscreen bitmap under the current pan/zoom transform, and draws lightweight vector overlays (planetary frame glow, sector crosshairs every 16 tiles, hover highlight, cyan selected-tile reticle).
3. **Future Entity Layering (v0.3+)**: Citizens, settlements, trade routes, and disaster fronts will render as separate composited vector passes above the static terrain cache so terrain never re-rasterizes on every tick.

---

## 6. Offline & Security Guarantees

- **Zero External Requests**: Verified zero `http://` or `https://` URLs in `frontend/index.html` and `frontend/src/**`. Icons come from locally bundled `lucide-react`; typography uses local Windows system stacks (`Segoe UI Variable`, `Cascadia Code`, `Consolas`).
- **Strict CORS**: Restricted exclusively to `http://127.0.0.1:5173` and `http://localhost:5173`.
- **Optional Local Ollama Boundary (v0.9)**: When introduced, Ollama calls will target `http://127.0.0.1:11434` strictly behind an explicit opt-in toggle and will never affect deterministic simulation state.


---

## Version 0.5 Technical Architecture Update (`v0.5.0`)
- **New Backend Modules**: `agriculture.py`, `settlements.py`, `governance.py`, `guilds.py`, plus `buildings_registry.json` and `guilds_registry.json`.
- **SQLite Schema v5**: Non-destructive upgrade adding `settlements`, `buildings`, `farm_plots`, `polities`, and `guilds` tables plus additive citizen/skill columns (`home_settlement_id`, `home_x`, `home_y`, `nomadic_preference`, `guild_id`, `historical_highest_rank`) with automatic integrity-checked backup (`prometheus_pre_v5_from_v4_*.db`).
- **Staggered Macro Cadence & Save/Load Determinism**: `5`-tick agriculture/well/spoilage cadence, `15`-tick founding/residency/construction cadence, `30`-tick governance/polity/territory/guild/maintenance cadence, and `prometheus-v0.5-sim` simulation hashing verified bit-for-bit deterministic across save/reload.
- **Measured Scaling (`benchmark_v05.py`)**: `100` souls = `23.97 ms/tick` (`41.7 tps`), `500` = `58.26 ms/tick` (`17.2 tps`), `1,000` = `109.19 ms/tick` (`9.2 tps`), `2,500` = `251.74 ms/tick` (`4.0 tps`); 100-year SQLite archive size = `2.87 MB`.
- **Frontend Upgrades**: `CivicPanel.tsx`, distinct Canvas icons for all 5 tiers + Capital crown + Abandoned Ruins, `Settlements` & `Territory` overlays, `Infra` toggle, expanded `ChronicleModal.tsx`, and 7 new System Notification categories.


---

## Version 0.6 Technical Architecture Delta (Prosperity)
- Added `crafting.py`, `wealth.py`, `economy.py`, `trade.py`, and `data/recipes_registry.json` (`13` commodities, `23` recipes, `17` item templates).
- Upgraded SQLite storage to **Schema v6** (`items`, `trade_routes`, `caravans`, `market_transactions`, `unclaimed_estates` + additive economy/wallet columns on existing tables), backed up automatically to `prometheus_pre_v6_from_v5_*.db` with `PRAGMA integrity_check = ok`.
- Added 6 REST endpoints (`/economy`, `/trade-routes`, `/caravans`, `/items`, `/transactions`, `/unclaimed-estates`), `EconomyPanel.tsx`, local SVG `ItemIcon.tsx`, and the `Trade` Canvas overlay.


---

## Version 0.7 Technical Architecture Delta (`v0.7.0` — Arcana)
- Upgraded `mana.py` with consumable per-tile `mana_reserve` (`O(D)` depleted-tile regeneration), strictly conserved `meditate_mana`, and `mana_fatigue` dynamics; added `magic.py`, `enchanting.py`, `technology.py`, plus 5 new registries (`disciplines_registry.json`, `spells_registry.json`, `unique_skills_registry.json`, `enchantments_registry.json`, `technologies_registry.json`) and expanded `skills_registry.json` (`34`), `classes_registry.json` (`26`), `titles_registry.json` (`26`), `buildings_registry.json` (`15`, `+arcane_academy`), and `guilds_registry.json` (`9`, `+arcane_guild`).
- Upgraded SQLite storage non-destructively to **Schema v7** (`citizen_spells`, `citizen_unique_skills`, `settlement_technologies`, `research_projects`, `magitech_devices`, `historical_discoveries` + additive columns on `tiles`, `citizens`, `items`, `settlements`), backed up automatically before migration (`prometheus_pre_v7_from_v6_20261217T041023Z.db`) and verified for release (`prometheus_v0.7.0_release_20261217T050055Z.db`, `19,128,320` bytes, `PRAGMA integrity_check = ok`).
- Measured v0.7 scaling (`benchmark_v07.py`): `100` pop = `22.22 ms/tick` (`45.0 TPS`), `500` pop = `54.49 ms/tick` (`18.4 TPS`), `1,000` pop = `98.07 ms/tick` (`10.2 TPS`), `2,500` pop = `217.58 ms/tick` (`4.6 TPS`) — matching or improving on v0.6 throughput.
- Added 6 REST endpoints (`/arcana`, `/mages`, `/research`, `/magitech`, `/artifacts`, `/discoveries`), `ArcanaPanel.tsx`, live-reserve `Mana` Canvas shading, expanded `CitizenStatusWindow.tsx`, and 8 new System Notification categories.

---

## Version 0.7.1 Stabilization Architecture Delta (`v0.7.1`)
- **Trade Caravan Survival (`trade.py`, `citizens.py`)**: Route-aware food/water provisioning, carry-cap & emergency-floor dispatch refusal, destination resupply, en-route freshwater drinking & road rest, emergency survival abort returning `False` directly to citizen survival AI, and full cargo + copper conservation on abort and merchant death.
- **Elapsed-Time Wear & Affordable Maintenance (`settlements.py`, `citizens.py`)**: Seasonal wear scaled strictly by `elapsed_ticks / 90.0` (`0.032`/season) and non-deadlocking `select_best_maintenance_target()` choosing the highest-priority affordable repair.
- **SQLite Farm Deletion & Non-Destructive Load Reconciliation (`settlements.py`, `bloodlines.py`, `repository.py`, `engine.py`)**: `deleted_farms` → `DELETE FROM farm_plots`, duplicate guards, and load-time reconciliation for stale/duplicate farms and dangling `partner_id` references (`family_bond = "widowed"` preserved). Verified backups: `prometheus_v0.7.1_release_20261217T062753Z.db` (`20,570,112` bytes) and `prometheus_v0.7.1_with_reborn_20261217T062830Z.db` (`31,920,128` bytes, `PRAGMA integrity_check = ok`).


---

## Version 1.0.0 Final Architecture Summary (2026-12-17, Schema v10)
- **World Scale & Packed Tiles (`world_gen.py`, `ecology.py`, `ecology_fauna.py`, `trade.py`, `engine.py`)**: Supports `64×64` (`1.0×` legacy noise), `128×128` (`1.35×` noise), and confirmed `256×256` (`1.85×` noise) worlds; area-scaled fauna carrying capacities & physical trade ranges; staggered large-world (`> 4,096` tiles) 5-tick climate/ecology sweeps; quantized columnar `/api/worlds/active/tiles-packed` (`10.3×–15.0×` smaller); live Windows RSS memory via `ctypes` `GetProcessMemoryInfo`.
- **World Management & `.promworld.zip` Archives (`world_management.py`, `database.py`)**: Schema v10 (`world_checkpoints` + 4 composite query indexes; automatic pre-migration backup `prometheus_pre_v10_from_v9_20261217T182223Z.db`); dynamic `sqlite_master` table introspection for FK-verified world cloning (fresh UUID `world_id`); named checkpoints + confirmed rollback with mandatory verified `pre_rollback_*` backup; SHA-256, schema, size-cap, zip-slip, SQLite integrity, FK, and untrusted-table validated `.promworld.zip` snapshot archives.
- **Standalone Offline Windows Runtime (`main.py`, `launcher.py`, `START_PROMETHEUS.bat`)**: FastAPI serves `frontend/dist` directly on `http://127.0.0.1:8000` (`static_frontend_served = True`) with zero Node.js, internet, Antigravity, Google AI Pro, NotebookLM, or Ollama required at runtime; `launcher.py` performs safe port-8000 detection without killing unrelated processes, waits on `/api/health`, opens Edge/Chrome `--app` mode, and flushes SQLite autosave cleanly on `Ctrl+C`.
- **Frontend Upgrades (`WorldCanvas.tsx`, `ObservatoryModal.tsx`, `WorldManagerModal.tsx`, `DiagnosticsModal.tsx`)**: Chunked `64×64`-tile offscreen rendering with viewport frustum culling, `Rich Map` / `Classic` toggle, 3-tier zoom LOD, floating Map Search/Jump bar, non-passive wheel fix (`KI-015`), inline SVG analytics charts, full SQLite event search, and offline `.md`/`.html`/`.json` report exports.
