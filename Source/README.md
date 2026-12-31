# PROJECT PROMETHEUS

> *We do not create civilizations. We create the conditions from which civilizations emerge. Every legend begins with a single soul.*

**Project Prometheus** is a 100% local, offline-first, free and open-source artificial civilization simulator. Autonomous digital inhabitants emerge within a procedurally generated world—making independent decisions, surviving, forming families and multi-generational bloodlines, founding settlements and polities, discovering science and magic, establishing economies and physical trade routes, embarking on quests into the Celestial Labyrinth, and generating unscripted history while the user observes through a science-fiction planetary research terminal.

## Official Release: Version 1.1.0 — Sovereign Worlds

- **Build and rule**: found cities, place buildings and walls, train spearmen, archers, swordsmen and horsemen, and cross the sea from your harbours.
- **Rival kingdoms, raids, leagues and four goals** to play for, with a short guide for new players.
- **A living 3D world**: modelled buildings, people, animals and monsters, day and night, weather, and sounds that depend on where you look. The footprints button follows one person through their life.
- **Slower computer?** *3D Map Quality* in the settings adapts by itself, or can be set to *Light*. The 2D map is always there.

## Release Candidate: Version 1.0.1-rc — System Awakening *(Pending Personal Testing & Tagging)*

Version 1.0.1-rc evolves the observation interface and transport layer atop the finalized `v1.0.0` foundation (zero SQLite schema changes; Schema `v10` preserved; pre-v1.0.1 live backup saved at `data/backups/prometheus_pre_v101_live_20261218T060036Z.db`):

- **Realm Awakening Signature Fantasy Theme & 6 Offline Themes**: Handcrafted fantasy RPG observation interface featuring carved dark-stone surfaces, aged-bronze and antique-gold trim, serif section headings, original engraved SVG symbols (12 navigation/system glyphs, 6 species heraldic emblems, class emblems, and chronicle glyphs), compact `44px` top bar, `52px` left icon rail + optional `260px` Planetary Telemetry Drawer, dominant centerpiece World Map, resizable/collapsible right Inspector, fixed `26px` Bottom Status Bar (`TPS`, live Canvas `FPS`, `RAM`, `SQLite v10`), and **6 selectable offline themes** (`Realm Awakening` default, `System Awakening`, `Arcane System`, `Celestial Archive`, `Prometheus Classic`, `Light System`) with font scaling, density, opacity, reduced motion, and keyboard shortcuts (`Space`, `.`, `F`, `N`, `I`, `T`, `Shift+R`, `Esc`).
- **Permanently Docked Virtualized Notification Center**: Replaces all floating toasts with a drag-resizable, collapsible, windowed-virtualized feed beneath the map featuring 12 category filters, 4 importance tiers, search, repeated-event grouping (ON by default), pause auto-scroll, expandable details, click-to-inspect, and `localStorage` read-state (never mutating simulation history).
- **5-Tab RPG Soul Dossier & Map Polish**: Persistent Identity + HP/MP/SP/XP header with `Overview`, `Skills & Magic`, `Gear & Pack`, `Bloodline`, and `History` tabs; AABB settlement label collision decluttering on the Canvas.
- **Transport & Persistence Optimization**: Revision-gated `/api/worlds/active/map-frame-delta` (cutting real Year-91 `128×128` steady-state payloads from **`1,967.9 KB` → `38.5 KB`, `-98.04%`**), `27%–39%` faster SQLite saves (`PRAGMA temp_store = MEMORY`, `16 MB` cache), deterministic LRU pathfinding cache, and `100%` exact `simulation_hash` parity (`121/121` backend tests, `10/10` frontend tests).

## Official Release: Version 1.0.0 — Worlds Without End *(Finalized & Tagged `v1.0.0`)*

Version 1.0 transforms Project Prometheus into a polished, scalable, standalone local simulation application built atop the verified `v0.9.0` Otherworld baseline (preserving all ten prior local Git checkpoints **`v0.1.0`**–**`v0.9.0`**, pre-migration backup `data/backups/prometheus_pre_v10_from_v9_20261217T182223Z.db`, official release backup `data/backups/prometheus_v1.0.0_release_20261217T194922Z.db`, and all five existing saved worlds untouched — including **`Aethelgard — Reborn`** paused at Tick `7200` with `ecosystems_initialized = 0`, `otherworld_enabled = 0`, and `observer_mode = "observe_only"`):

- **Configurable World Scale (`64×64`, `128×128`, `256×256`)**:
  - Preserves bit-for-bit legacy `64×64` terrain generation and world hashes (`1.0×` noise scale) while adding continental noise scaling (`1.35×` for `128×128` Regional / `16,384` tiles; `1.85×` for `256×256` Continental / `65,536` tiles).
  - Scales wildlife/monster carrying capacities and physical trade distances smoothly with world area (exact `1.0×` on `64×64`).
  - Displays measured hardware guidance and enforces explicit confirmation (`confirmed_large_world = True`) for `256×256` worlds without ever deleting citizens or suppressing births.
- **Large-World Performance & Compact Packed Tiles (`/api/worlds/active/tiles-packed`)**:
  - Columnar quantized tile payloads cut network transfer by **10×–15×** (`64×64`: `183 KB` vs `2.7 MB`; `128×128`: `739 KB` vs `8.5 MB`; `256×256`: `2.9 MB` vs `30.2 MB`).
  - Live Windows RSS memory (`memory_mb`), world dimensions, and measured recommended max playback speed telemetry.
- **3D World Map (`WorldMap3D.tsx`, `src/map3d/`)**: Default map view with terrain, water, forests, settlements and souls. Drag to pan, right-drag to rotate, scroll to zoom; switch to the 2D map with the `3D / 2D` buttons. Runs fully offline.
- **City Building**: Press `B` or **Build** on the map (turn it on once per world). Pick a building or press its key, then click a green tile; `Shift` places several, right-click cancels. Assign villagers, add more for food, and repair or demolish by clicking a building. **Free build** skips costs and labour.
- **Walls, Towers & Armies**: In the Build deck, press `2` for Defence: click where a wall starts and ends (`Shift` carries on around corners), then add gates, watchtowers and a barracks. Press `3` for Army: train soldiers, then right-click the map to send them to a place, a monster, raiders or another city. Raiders only come to cities where you allow them.
- **Chunked Cartographic Canvas & Zoom LOD (`WorldCanvas.tsx`)**:
  - `64×64`-tile chunked offscreen buffers with viewport frustum culling (`1` chunk for `64×64`, `4` for `128×128`, `16` for `256×256`).
  - Purely visual **`Rich Map` / `Classic`** cartographic toggle (`Rich` default, zero simulation mutation) featuring coastal bathymetry & shoreline shelves, directional elevation hillshading, deterministic micro-geography textures, styled trade roads, clean outer-perimeter territory borders, 3-tier zoom-dependent LOD, a floating **Jump / Search** HUD (settlements, Labyrinth, active disasters, `x,y` coordinates), and a native non-passive wheel listener (resolving `KI-015`).
- **World Management, Checkpoints, Backups, Timeline Compare & Portable `.promworld.zip` Archives (`world_management.py`, `WorldManagerModal.tsx`)**:
  - Atomic world **Rename**, FK-verified **Clone** (assigning fresh unique `world_id` while preserving all citizen IDs, ancestry, relationships, item provenance, and history), **Named Manual Checkpoints** with confirmed **Rollback** (always creating an automatic integrity-verified `pre_rollback_*` SQLite backup first), **Backup Manager** with on-demand `PRAGMA integrity_check`, and side-by-side **Timeline Comparison**.
  - Versioned **`.promworld.zip` World Snapshot Archives** (`manifest.json` + vacuumed single-world `world.db`) with strict SHA-256 checksum, schema version, size-limit, zip-slip, SQLite integrity, foreign-key, and untrusted-table validation; always imports under a fresh unique `world_id` by default (never silently overwrites existing worlds) and clearly distinguishes full state snapshots from Tick-0 deterministic seed replays.
- **Historical Observatory, Global SQLite Search & 100% Offline Exports (`ObservatoryModal.tsx`)**:
  - Multi-series inline SVG Population & Planetary Climate trend charts, species/mortality/settlement/economy/arcana/legends/bloodline breakdowns, full persisted SQLite event search (`/api/worlds/active/events/search`) with keyword/category/organic-vs-intervention/tick-range filters, and client-side offline `.md`, standalone `.html`, and `.json` report downloads.
- **Standalone Windows Desktop Experience (`launcher.py`, `START_PROMETHEUS.bat`, `DiagnosticsModal.tsx`)**:
  - FastAPI serves the pre-built offline frontend (`frontend/dist`) directly on **`http://127.0.0.1:8000`**.
  - Single-click launch via **`START_PROMETHEUS.bat`** with existing-instance detection, non-destructive port-8000 conflict detection (never kills unrelated processes), `/api/health` readiness polling, standalone Edge/Chrome `--app` window (with browser fallback), graceful `Ctrl+C` autosave flush, and live System Diagnostics (`/api/system/diagnostics`).

*(All Version 0.1–0.9.0 Genesis, Evolution, Awakening, Bloodlines, Kingdoms, Prosperity, Arcana, Stabilization, Legends, and Otherworld capabilities remain intact.)*

---

## Installation Prerequisites vs. Offline Runtime Requirements

| Phase | Required Software | Not Required |
|---|---|---|
| **Offline Daily Runtime (Running Project Prometheus)** | **Python 3.10+** (using the local `backend\.venv`) + any local Windows browser (Edge, Chrome, Firefox) + pre-built `frontend\dist\` | **No Node.js**, **no internet**, **no Antigravity**, **no Google AI Pro**, **no NotebookLM**, **no Ollama**, **no paid APIs**, **no API keys**, **no cloud services** |
| **One-Time Developer Setup / Rebuilding Frontend** | Python 3.10+ (`pip` / `uv`), Node.js 18+ & `npm` (only needed to edit and rebuild `frontend\dist`) | Paid APIs, external hosting, cloud databases |

---

## Quick Start (Windows — Standalone Mode)

1. Double-click **`START_PROMETHEUS.bat`** inside `c:\Projects\Prometheus`.
2. Project Prometheus launches a single local server on **`http://127.0.0.1:8000`** and opens the Observation Terminal automatically (no Node.js required!).
3. **To Stop Safely**: Focus the Project Prometheus launcher console window and press **`Ctrl+C`** (or close the window). The engine pauses the simulation and flushes SQLite autosave cleanly before exiting.

---

## Developer Setup & Local Running (Windows PowerShell)

### 1. Backend Setup (Required Once)

```powershell
cd c:\Projects\Prometheus\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(If Python 3.10's legacy `pip` encounters TLS resets on Windows, install cleanly with `uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt`.)*

### 2. Frontend Build (Required Only After Editing Frontend Source)

```powershell
cd c:\Projects\Prometheus\frontend
npm install
npm run build
```

### 3. Run Standalone (Recommended — Single Process, `127.0.0.1:8000`)

```powershell
cd c:\Projects\Prometheus
.\START_PROMETHEUS.bat
```

### 4. Optional Developer Hot-Reload Mode (`127.0.0.1:8000` + `127.0.0.1:5173`)

Terminal 1 (Backend):
```powershell
cd c:\Projects\Prometheus\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 (Vite Frontend Dev Server):
```powershell
cd c:\Projects\Prometheus\frontend
npm run dev
```

---

## Running Automated Tests

### Backend (`pytest`)
```powershell
cd c:\Projects\Prometheus\backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend (`tsc`, `vitest`, `build`)
```powershell
cd c:\Projects\Prometheus\frontend
npx tsc --noEmit
npm test
npm run build
```

## Hardware Recommendations (Measured Local Windows Benchmarks)

| World Size | Tiles | Measured Speed | Memory (RAM) | DB Size | Recommended Speed |
|---|---:|---:|---:|---:|---|
| `64×64` Standard | 4,096 | ~39–44 ms/t (~23–25 TPS) | ~100–125 MB | ~3–6 MB | `1x–50x` & 100y Chronicles |
| `128×128` Regional | 16,384 | ~74–81 ms/t (~12–14 TPS) | ~195–240 MB | ~6–8 MB | `1x–25x` & 10–25y Chronicles |
| `256×256` Continental *(Confirmed)* | 65,536 | ~194–211 ms/t (~4.7–5.2 TPS) | ~520–750 MB | ~18 MB+ | `1x–10x` *(multi-decade Chronicles slow)* |

---

## Documentation

- [RELEASE_GUIDE.md](RELEASE_GUIDE.md) — Beginner-friendly standalone launch, backup, restore, and maintenance guide (no Antigravity required)
- [AGENTS.md](AGENTS.md) — Engineering standards, non-negotiable constraints, and contributor/agent rules
- [ROADMAP.md](ROADMAP.md) — Phased milestone plan across v0.1 through v1.1
- [CHANGELOG.md](CHANGELOG.md) — Versioned release history & measured benchmarks
- [docs/architecture.md](docs/architecture.md) — System architecture, API/WebSocket contracts, archive format, and SQLite Schema v15
- [docs/simulation_design.md](docs/simulation_design.md) — Deterministic RNG, procedural world scaling, biome/climate/ecology/magic/combat/Otherworld rules
- `KnowledgeBase/` — Full project documentation corpus (Constitution, Roadmap, Architecture, World/Citizen/Civilization/Economic Design, Tech Tree, Development Log, Known Issues)
