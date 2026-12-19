# Project Prometheus — Development Log

**Document Scope**: Chronological engineering record of architectural decisions, implementation milestones, test runs, and environmental observations.  
**Repository**: `c:\Projects\Prometheus`

---

## 2026-12-16 — Milestone 0.1: Genesis

### Phase 1: Environment Audit & Implementation Plan
- **Verified Local Toolchain**:
  - OS: Windows (PowerShell 5.1)
  - Python: `3.10.11` (plus `uv.exe` installed at `C:\Users\starg\.local\bin\uv.exe`)
  - Node.js / npm: `v26.15.0` / `11.21.3`
  - Git: `2.56.0.windows.4` (clean `master` branch, zero commits)
- **Plan Ratification**: Authored and received explicit user approval for the **Version 0.1: Genesis** implementation plan prior to creating project files.

### Phase 2: Governance & Core Documentation
- Created root governance and project files:
  - `.gitignore` (excluding `.venv/`, `node_modules/`, `dist/`, `data/*.db*`, and Python/Vite caches)
  - `README.md`
  - `AGENTS.md`
  - `ROADMAP.md`
  - `CHANGELOG.md`
  - `docs/architecture.md`
  - `docs/simulation_design.md`

### Phase 3: Deterministic Python/FastAPI Backend (`backend/`)
- Implemented pure simulation core with zero HTTP/FastAPI coupling:
  - `app/simulation/rng.py`: `SeededRNG` using SHA-256 domain-separated stream derivation (`elevation`, `moisture`, `temperature`, `resources`).
  - `app/simulation/noise.py`: Pure-Python 2D Perlin-style gradient noise + multi-octave fBm (`Noise2D`).
  - `app/simulation/world_gen.py`: 64×64 (`4,096`-tile) generator producing `water`, `plains`, `forest`, `desert`, and `mountain` biomes, 8 biome-weighted natural resources, telemetry summary aggregation, and canonical SHA-256 `world_hash`.
  - `app/simulation/clock.py` & `app/simulation/engine.py`: `SimulationClock` (`1 tick = 1 day`, 90 days/season, 360 days/year, speeds `1x`/`2x`/`5x`/`10x`, `+1` step) and `SimulationEngine` with `asyncio` tick loop and WebSocket subscriber fan-out.
- Implemented local SQLite persistence (`app/storage/database.py`, `repository.py`) using WAL mode, foreign key cascades, `schema_migrations`, and bulk 4,096-tile transactions.
- Implemented REST endpoints (`/api/*`) and live WebSocket telemetry stream (`/ws/simulation`) bound to `127.0.0.1:8000`.
- **Dependency Installation Note**: Python 3.10's bundled `pip 23.0.1` encountered TLS `ConnectionResetError(10054)` against `files.pythonhosted.org`; switched installation to `uv pip install` targeting `backend\.venv`, which resolved and installed all 26 packages cleanly in ~5s (`fastapi==0.162.5`, `uvicorn==0.54.0`, `pydantic==2.14.4`, `websockets==15.0.1`, `pytest==8.4.2`, `httpx==0.29.0`).
- **Backend Automated Test Results (`pytest -v`)**: **12/12 PASSED** in `1.82s` inside the offline sandbox:
  - `test_determinism.py`: Sub-stream determinism, identical seeds -> identical tiles & SHA-256 hashes, distinct seeds -> distinct worlds.
  - `test_world_gen.py`: 64×64 geometry, all 5 biomes present, valid terrain ranges, biome-resource invariants, summary totals.
  - `test_clock.py`: Initial state, seasonal/annual rollover across 360 ticks, pause/resume/speed validation.
  - `test_storage.py`: Create, save progress, reopen fresh SQLite connection, verify tile & tick fidelity, cascade delete.
  - `test_api.py`: Full REST world lifecycle + determinism verification + live WebSocket clock step broadcast.

### Phase 4: React + TypeScript + HTML Canvas Observation Terminal (`frontend/`)
- Scaffolded Vite 6 + React 19 + TypeScript 5.8 app bound to `127.0.0.1:5173` with dev proxy to `127.0.0.1:8000` for `/api` and `/ws`.
- Implemented science-fiction planetary research UI:
  - `TopTelemetryBar.tsx`: Active planet metadata, seed, copyable SHA-256 fingerprint, live calendar/tick clock, Pause/Resume/`+1` Step, `1x`–`10x` speed toggles, and Save button with unsaved-tick indicator.
  - `WorldControlDock.tsx`: World Genesis form (name, seed input, randomizer) and SQLite Archive list (Load, active status badge, Delete trigger).
  - `WorldCanvas.tsx`: HiDPI `devicePixelRatio`-scaled HTML Canvas with `1024×1024` offscreen terrain cache, smooth cursor-anchored wheel zoom, click-and-drag pan, reset view, coordinate crosshair, tile selection reticle, Grid/Nodes toggles, and 4 overlays (`Biomes`, `Resources`, `Elevation`, `Moisture`).
  - `InspectorPanel.tsx`: Selected tile telemetry, planetary biome composition bars, resource deposit grid, and SQLite Genesis Log.
  - `ConfirmDialog.tsx`: Explicit confirmation modal gating destructive world deletion.
- Adjusted `frontend/package.json` build script from `tsc -b && vite build` to `tsc --noEmit && vite build` to align cleanly with single-config `tsconfig.json`.
- **Frontend Verification Results** (all executed offline inside sandbox after `npm install`):
  - `tsc --noEmit`: Passed with zero errors.
  - `vitest run` (`src/utils/mapColors.test.ts`): **3/3 PASSED** in `396ms`.
  - `npm run build`: Clean production bundle built in `1.42s` (`dist/assets/index-*.js` `262.71 kB`, `index-*.css` `14.91 kB`).
  - **Offline Audit**: Verified zero external `http://` or `https://` URLs in `frontend/index.html` and `frontend/src/**`.
  - **Git Ignore Audit**: Verified `backend/.venv`, `frontend/node_modules`, `frontend/dist`, `data/`, and caches are cleanly ignored by `.gitignore`.

### Phase 5: KnowledgeBase Documentation Suite
- Created `c:\Projects\Prometheus\KnowledgeBase\` containing 10 NotebookLM-ready Markdown files synthesizing governance, roadmap, architecture, world design, future simulation systems, development log, and known issues.

### Phase 6: Live E2E Verification, UI Polish, Launcher & v0.1.0 Release Tag
- **Live Dual-Server End-to-End Verification**:
  - Verified live local servers (`127.0.0.1:8000` FastAPI backend + `127.0.0.1:5173` Vite frontend proxy).
  - Automated probe confirmed `/api/health` (`offline_ready=True`), identical-seed determinism (`PROMETHEUS-E2E-001` -> matching 4,096-tile matrices and SHA-256 hash `da8777bab8c5...`), all 5 biomes populated, live WebSocket clock ticks at `10x`, and SQLite save/reload tick accuracy.
- **Interactive Browser Verification & Visual Polish**:
  - Verified live HTML Canvas rendering, tile selection inspection, all 4 overlay layers (`Biomes`, `Resources`, `Elevation`, `Moisture`), `Grid` toggle, zoom/reset controls, `+1` step, `5x` playback, SQLite snapshot save, and automatic state restoration across browser reload with **0 console errors** and **0 failed network requests** (`50/50` requests succeeded).
  - Applied minor responsive CSS polish in `frontend/src/styles/terminal.css` and `frontend/src/components/WorldCanvas.tsx` preventing seed text wrapping in the top telemetry bar and bottom HUD overlap on narrower viewports.
- **User Acceptance Testing & Launcher**:
  - Created `START_PROMETHEUS.bat` in the project root for one-click local Windows startup (`127.0.0.1:8000` + `127.0.0.1:5173` + browser launch).
  - User personally tested and confirmed all 8 v0.1 application functions, preserving saved world `Prometheus Prime` (`seed: PROMETHEUS-001`, tick `81`) in local `data/prometheus.db`.
- **Final v0.1.0 Automated Test Sign-Off**:
  - Backend `pytest -v`: **12/12 PASSED** in `1.27s`.
  - Frontend `tsc --noEmit`: Passed with **0 errors**.
  - Frontend `vitest run`: **3/3 PASSED** in `248ms`.
  - Frontend `npm run build`: Clean production bundle built in `933ms`.
- **Local Git Baseline**:
  - Audited `.gitignore` (excluding `.venv/`, `node_modules/`, `dist/`, `data/`, `*.db*`, caches, and temp files) and created the initial local Git commit (`924b959`) tagged `v0.1.0` (strictly local, zero remote uploads).

---

## 2026-12-16 — Milestone 0.2.0: Evolution (Climate, Seasons & Ecological Dynamics) *(Finalized & Tagged `v0.2.0`)*

### Phase 1: Authorized Plan & Non-Destructive World Preservation
- Updated and ratified the v0.2 implementation plan incorporating all user preferences: opposite Northern/Southern hemisphere seasons, stable equatorial climate with local elevation/terrain variance, seasonal autosaving every 90 ticks + configurable periodic autosave, renewable vs. non-renewable resource dynamics, consistent pre-migration SQLite backup, and preservation of `Prometheus Prime` (`seed: PROMETHEUS-001`, tick `81`) alongside the `v0.1.0` Git recovery checkpoint.

### Phase 2: Backend Climate, Ecology & Schema v2 Migration (`backend/`)
- Implemented `app/simulation/climate.py`:
  - Hemisphere-inverted seasons (`Spring ↔ Autumn`, `Summer ↔ Winter`) driven by a 45-day-lagged sinusoidal solar phase (`sin(2π * (day_of_year - 45) / 360)`).
  - Latitude damping (`abs(lat_signed) ** 1.15`) maintaining equatorial thermal stability while preserving elevation cooling, moisture oscillation, aridity index, and temporary seasonal condition labels distinct from permanent biomes.
  - Strictly clamped `[0.0, 1.0]` outputs with deterministic year-to-year variance via `SeededRNG(seed, "climate_year_<year>")`.
- Implemented `app/simulation/ecology.py`:
  - Environmental tile fertility calculation and deterministic renewable resource regeneration (`fish`, `grain`, `timber`, `forage`) bounded strictly within `[0, max_resource_amount]`.
  - Non-renewable geological resources (`stone`, `ore`, `minerals`, `clay`) remain constant on ordinary timescales.
  - Added internal `consume_tile_resource()` and `SimulationEngine.consume_resource()` hooks prepared for v0.3 autonomous citizens.
- Upgraded `app/storage/database.py`, `repository.py`, `engine.py`, `routes.py`, and `ws.py`:
  - Added WAL-safe online SQLite backup (`Database.create_consistent_backup()`) triggered automatically prior to Schema v1→v2 upgrades; created `data/backups/prometheus_pre_v2_migration_20261216T195838Z.db` (`1,216,512` bytes) before migrating `Prometheus Prime` non-destructively (preserving seed, hash `24b0e54cdbe9`, 4,096 tiles, and tick `81`).
  - Added `climate_history` table, 90-tick seasonal autosaving (`SEASON`, `ECOLOGY`, `AUTOSAVE` events), configurable periodic autosaving (`0`, `15`, `30`, `45`, `90` ticks), and `GET /api/worlds/active/tiles`.

### Phase 3: Observation Terminal Upgrades (`frontend/`)
- Updated `TopTelemetryBar.tsx`, `WorldCanvas.tsx`, `InspectorPanel.tsx`, `App.tsx`, `mapColors.ts`, `terminal.css`, and added offline inline SVG `ClimateChart.tsx`:
  - Added `N:` / `S:` hemisphere season badges, live autosave status badge, and periodic autosave interval selector.
  - Added **Temperature** and **Aridity** Canvas heatmaps with legends and an equatorial reference line.
  - Separated **Permanent Biome** from **Seasonal State**, added live vs. base seasonal deltas, Aridity & Fertility meters, Renewable vs. Non-Renewable stock telemetry, and multi-season offline SVG trend chart.
  - Refined responsive flex-wrap layout on the top telemetry bar and Canvas HUD bars so controls never overlap at `1280×800` or narrower widths.

### Phase 4: Verification Sign-Off, Backup & Local `v0.2.0` Release Tag
- **Backend `pytest -v`**: **22/22 PASSED** in `25.95s` (all 12 v0.1 tests + 10 new v0.2 tests covering opposite hemispheres, equatorial stability, elevation cooling, 360-tick full-year determinism, renewable regeneration & non-renewable stability, consumption bounds, 25-seed biome diversity, v1→v2 pre-migration backup & preservation, and seasonal/periodic autosave).
- **Frontend Verification**: `tsc --noEmit` (0 errors), `vitest run` (**5/5 PASSED**), `npm run build` (clean offline bundle), zero external URLs audited.
- **Live Browser QA**: Verified `Prometheus Prime` preserved cleanly, Temperature & Aridity overlays, live seasonal transition across tick `90` (`N:SUMMER` / `S:WINTER`) + `SEASONAL T90` & `PERIODIC T105` autosaves on a temporary test world, zero overlapping controls at `1280×800`, with **0 console errors** and **0 failed network requests**.
- **User Acceptance & Release Backup**:
  - User personally tested and approved Version 0.2 — Evolution (advancing and preserving `Prometheus Prime` at tick `210`).
  - Created consistent WAL-safe SQLite release backup at `data/backups/prometheus_v0.2.0_release_20261216T201050Z.db` (`1,671,168` bytes).
  - Created local-only Git commit (`ae1d68d`) and annotated tag **`v0.2.0`**, preserving the **`v0.1.0`** recovery checkpoint (`924b959`) with zero external uploads.

---

## 2026-12-16 — Milestone 0.3.0: Awakening — The First Souls *(Finalized & Tagged `v0.3.0`)*

### Phase 1: Architecture Review & Plan Ratification
- Audited v0.2.0 terrain water distribution (`PROMETHEUS-001` = 149 ocean tiles, 29 inland lakes, 1,110 food tiles) and saved `docs/v0.3_implementation_plan.md`.
- Incorporated all user-approved refinements: `High Fantasy–Isekai` default theme for new worlds, 6 data-driven species (`Human` 80y, `Elf` 800y, `Dwarf` 350y, `Beastfolk` 120y, `Dragonkin` 600y, `Demon` 1,000y) with zero intelligence/morality stereotyping, 8 base RPG attributes, 6 individual aptitudes, 10 latent elemental affinities, bounded freshwater (ocean saltwater vs. inland lakes, springs, desert oases), and strict preservation of `Prometheus Prime` uninhabited until explicit user confirmation.

### Phase 2: Modular Prometheus System Core & Schema v3 (`backend/`)
- Implemented `species_registry.json`, `species.py`, `mana.py`, `freshwater.py`, and `citizens.py` (Awakening generator, stateless tick-and-soul-indexed utility AI across 9 actions, precomputed O(W×H) perception access grids, anti-loop & contention safeguards, plain-English decision explanations, aging, and recorded mortality).
- Upgraded `database.py`, `repository.py`, `engine.py`, `routes.py`, and `ws.py` to Schema v3:
  - Automatically created consistent pre-migration SQLite backup `data/backups/prometheus_pre_v3_from_v2_20261216T202830Z.db` (`1,671,168` bytes) before upgrading `data/prometheus.db`.
  - Preserved `Prometheus Prime` (`seed: PROMETHEUS-001`, hash `24b0e54cdbe9`, tick `210`, `natural_civilization`, `awakened=False`, `0` citizens) while backfilling deterministic mana (`mean_mana=0.4562`) and `628` freshwater sources.

### Phase 3: Observation Terminal & SAO-Inspired Soul Status Window (`frontend/`)
- Added restrained violet mana accents, `AwakeningModal.tsx`, `CitizenDirectory.tsx`, `CitizenStatusWindow.tsx`, `Mana` & `Density` Canvas overlays, clickable species-colored `Souls` markers, and `Follow Soul` camera tracking.

### Phase 4: Verification, Multi-Seed Survival & Performance Benchmarks
- **Backend `pytest -v`**: **30/30 PASSED** in `38.89s` (all v0.1, v0.2, and v0.3 tests including save/load continuation determinism and v2→v3 migration).
- **Frontend Verification**: `tsc --noEmit` (**0 errors**), `vitest run` (**5/5 PASSED**), `npm run build` (**963ms**), and **0 external URLs**.
- **Multi-Seed 1-Year (360-Tick) Survival Benchmark (`100` balanced founders, `tests/benchmark_v03.py`)**:
  - `PROMETHEUS-001`: `97/100` living (`3` dehydration deaths), `38.58ms/tick`.
  - `GENESIS-VERIFY-01`: `94/100` living (`5` dehydration, `1` exposure), `37.69ms/tick`.
  - `MULTI-SEED-001`: `98/100` living (`2` dehydration deaths), `38.91ms/tick`.
- **Performance Benchmark (`90` ticks uninstrumented + SQLite save)**:
  - `100` citizens: `38.51ms/tick` (`26.0 ticks/s`), SQLite save `21.59ms`, peak step alloc `0.48 MB`.
  - `250` citizens: `50.72ms/tick` (`19.7 ticks/s`), SQLite save `27.34ms`, peak step alloc `1.05 MB`.
  - `500` citizens: `72.62ms/tick` (`13.8 ticks/s`), SQLite save `41.01ms`, peak step alloc `1.95 MB`.
- **Live Browser QA (`1280×800`)**: Verified `Prometheus Prime` preserved uninhabited at tick `210`, Awakening of 100 souls on a temporary world, Mana & Density overlays, Species filtering, SAO-inspired Soul Status Window, `Follow Soul` live tracking, clean deletion & restore back to `Prometheus Prime`, **0 console errors**, **0 failed requests**, and **zero UI overlaps**.
- **User Acceptance, Release Backup & Local `v0.3.0` Tag**:
  - User personally tested and approved Version 0.3 — Awakening, explicitly retaining the authentic survival balancing (`94%–98%` temperate 1-year survival with natural mortality) and the documented `500`-citizen limit for v0.3.0.
  - Created consistent WAL-safe SQLite release backup `data/backups/prometheus_v0.3.0_release_20261216T204100Z.db` (`2,924,544` bytes), preserving both `Aethelgard Prime` (`seed: AWAKENING-002`, `500` living souls) and `Prometheus Prime` (`seed: PROMETHEUS-001`, tick `210`, uninhabited).
  - Created local-only Git commit and annotated tag **`v0.3.0`**, preserving **`v0.1.0`** (`924b959`) and **`v0.2.0`** (`ae1d68d`) recovery checkpoints with zero external uploads.


---

## 2026-12-16 — Milestone 0.4.0: Bloodlines — The Legacy of Souls *(Finalized & Tagged `v0.4.0`)*

### Phase A: Performance Optimization & Scaling Foundation
- Implemented `SpatialIndex` (`spatial.py`), deterministic 64-bit `FastRNG` (`rng.py`), precomputed latitude seasonal tables (`climate.py`), pre-indexed renewable & freshwater tile subsets (`ecology.py`, `freshwater.py`), active-living vs. archived-deceased partitioning, lazy `simulation_hash`, batched high-speed SQLite event/notification commits, dirty-only incremental autosaving, compact `/api/worlds/active/map-frame` marker payloads, server-side paginated citizen directories, and batched Canvas rendering.
- Lifted the v0.3 hard 500-citizen Awakening cap to `5,000`, replacing fixed population blocking with live `avg_tick_ms`/`actual_tps` telemetry, automatic speed stepdown (`>100 ms/tick`), and safe pausing (`>450 ms/tick`).

### Phase B & C: Bloodlines, Progression, Chronicle Mode & Schema v4 Migration
- Added data-driven registries (`skills_registry.json`, `classes_registry.json`, `titles_registry.json`) and updated `species_registry.json` with approved maturation ages (`Human/Beastfolk 18y`, `Dwarf 38y`, `Dragonkin 50y`, `Elf 65y`, `Demon 75y`), `240–360` tick gestations, and species cooldowns.
- Implemented `bloodlines.py` (5 life stages, 7D relationships, adult-only partnerships, 2-generation close-relative blocking through first cousins, parental care, deterministic genetic inheritance without learned-knowledge inheritance, mentorship, and Family Tree graphs) and `progression.py` (escalating XP/levels capped at attribute `30`, `F`–`SSS` skills, 7 starter classes, verified titles, consolidated notifications).
- Added `25x`/`50x`/`100x`/`MAX` speeds and deterministic **Chronicle Mode** historical fast-forward (`1y`, `10y`, `50y`, `100y`, custom) with cancellation and `ChronicleSummary`.
- Added `PRAGMA integrity_check` verification to `Database.create_consistent_backup()` and migrated live `data/prometheus.db` non-destructively to Schema v4:
  - Verified pre-migration backup: `data/backups/prometheus_pre_v4_from_v3_20261216T211705Z.db` (`integrity_check = ok`).
  - Preserved `Aethelgard Prime` (`AWAKENING-002`, tick `0`, all `500` founders intact, `500/500` granted the permanent `First Generation` title) and `Prometheus Prime` (`PROMETHEUS-001`, tick `210`, uninhabited Natural Civilization).

### Phase D: Verification, Scaling & Multi-Year Generational Benchmarks
- **Backend `pytest -v`**: **39/39 PASSED** (all v0.1–v0.3 tests + new `test_bloodlines_v04.py`, `test_progression_v04.py`, `test_migration_v4.py`). Caught and eliminated a subtle save/load determinism edge case by replacing an in-memory gathering XP cooldown dict with a stateless `(tick + cid_int) % 3 == 0` cadence and sorted `SpatialIndex` rebuilds.
- **Frontend Verification**: `tsc --noEmit` (**0 errors**), `vitest run` (**6/6 PASSED**), `vite build` (**974ms**, zero external CDN URLs).
- **Live Browser QA (`1280×800`)**: Passed all 10 checks (`v0.4 BLOODLINES` UI, `Aethelgard Prime` 500 founders + `[First Generation]` title, temporary world `QA-V04-001` Awakening + 10-year Chronicle fast-forward, Bloodlines tab charts, paginated Souls directory + Generation/Life Stage filters, Soul Status Window skills/titles/bonds, interactive SVG Family Tree modal, filterable Notifications drawer, clean deletion & restoration of `Aethelgard Prime`) with **0 failed requests** and **0 layout overlaps**. Fixed duplicate `House House` surname prefix spotted during QA.
- **Measured Scaling Benchmarks (`backend/tests/benchmark_v04.py`, uninstrumented)**:
  - `500` citizens: `53.05 ms/tick` (`18.9 tps`), dirty save `153.3 ms`, peak step alloc `2.1 MB`, DB `3.9 MB` (`+37%` faster than v0.3 even with full bloodlines & RPG systems).
  - `1,000` citizens: `91.69 ms/tick` (`10.9 tps`), dirty save `290.1 ms`, peak step alloc `4.0 MB`, DB `7.2 MB`.
  - `2,500` citizens: `211.44 ms/tick` (`4.7 tps`), dirty save `816.5 ms`, peak step alloc `9.7 MB`, DB `17.3 MB`.
  - `5,000` citizens: `417.83 ms/tick` (`2.4 tps`), dirty save `1,664.6 ms`, peak step alloc `19.7 MB`, DB `30.6 MB` (`10,000` probe safely skipped by `250 ms` guard; near-perfect O(N) scaling at `~0.082 ms/soul/tick`).
- **Measured Multi-Year Generational Benchmarks**:
  - `1y Normal` (3 seeds, `100` founders): `42–43 tps`, `98–100` living, `4–9` families, `19–26` `Wanderer` awakenings, top skill rank `C`, DB `1.24 -> 1.85 MB`.
  - `10y Normal` (`AWAKENING-002` & `BLOODLINES-A`, `100` founders): `41–42 tps`, `96` & `102` living, `+6` & `+8` births, `13` & `19` families, `Gen 2`, `avgLv 5.8`, `maxLv 7`, top rank `A`, DB `1.24 -> 2.26 MB`.
  - `50y Normal` (`BLOODLINES-A`, `60` founders, `18,000` ticks in `380.6s` = `47 tps`): `55` living, `12` deaths (`6` dehydration, `3` exposure, `2` old age, `1` starvation), `+7` births, `12` families, `Gen 2`, `avgLv 10.16`, `maxLv 12`, top rank `SSS`, classes (`23 Forager`, `12 Gatherer`, `10 Scholar`, `7 Mentor`, `1 Survivalist`, `2 Unawakened`), food steady at `72.6%`, DB `1.12 -> 2.06 MB`.
  - `10y Controlled Long-Lived Fixture` (40 clustered `Elf`/`Dwarf`/`Dragonkin`/`Demon` adults): `8` families formed, `+1` Gen 2 birth maturing to `childhood`, `Mentor` awakened, honest single-tile resource scarcity (`40 -> 19` living).
- **User Acceptance, Release Backup & Local `v0.4.0` Tag**:
  - User personally tested and approved Version 0.4 — Bloodlines, retaining the authentic survival, reproduction, and RPG progression balancing.
  - Created and verified consistent WAL-safe SQLite release backup `data/backups/prometheus_v0.4.0_release_20261216T224136Z.db` (`13,770,752` bytes, `PRAGMA integrity_check = ok`).
  - Preserved all three saved worlds intact: **`Aethelgard — Bloodlines Experiment`** (`AWAKENING-002`, tick `3600`, `430` living + `105` archived deceased souls, `138` families, `14,704` relationships, `3,096` skills, `60` mentorships), **`Aethelgard Prime`** (`AWAKENING-002`, tick `0`, `500` First Generation founders), and **`Prometheus Prime`** (`PROMETHEUS-001`, tick `210`, uninhabited Natural Civilization).
  - Created local-only Git commit and annotated tag **`v0.4.0`**, preserving **`v0.1.0`** (`924b959`), **`v0.2.0`** (`ae1d68d`), and **`v0.3.0`** (`dc87db0`) recovery checkpoints with zero external uploads.


---

## 2026-12-16 — Milestone 0.5: Kingdoms: The Birth of Nations *(Finalized & Tagged `v0.5.0`)*

### Implementation Summary
- **Data-Driven Registries**: Added `buildings_registry.json` (`11` functional buildings), `guilds_registry.json` (`6` autonomous non-combat associations), and expanded `skills_registry.json` (`14` skills with revised high-rank curve `S: 4,000 / SS: 11,000 / SSS: 30,000`), `classes_registry.json` (`12` classes), and `titles_registry.json` (`12` titles).
- **Simulation Core (`agriculture.py`, `settlements.py`, `governance.py`, `guilds.py`, `progression.py`, `citizens.py`, `bloodlines.py`, `engine.py`)**:
  - Organic settlement founding from persisted `recent_positions` (100% save/load deterministic), flexible spacing (`7` preferred, `>= 4` rich corridors, zero overlap), 5 tiers (`Encampment` → `City`), abandonment to historical ruins, voluntary residency, autonomous nomads, and family co-migration.
  - Strict integer conservation ledger (`ResourceLedger`), seasonal hemisphere-aware agriculture, bounded moisture-dependent Wells, Granary `-65%` spoilage reduction, Basic Workshop `-25%` construction effort & wear bonus, and vulnerable-first shortage rationing.
  - Mortal leadership across 5 governance forms with `leadership_history`, non-combat polities (`Independent Settlement`, `Clan Territory`, `Confederation`, `City-State`, `Kingdom`), political `is_capital` designation, 4 territorial influence layers (`resource_use`, `community`, `political`, `overlap`), autonomous non-combat guilds, Learning Hall group mentorship, and Settlement Knowledge Archives.
- **Tuning Fixes Caught by Automated & Long-Term Testing**:
  1. Strong nomads (`nomadic_preference >= 0.72`) now preserve nomadic autonomy unless drawn in by a partner or family already residing in a settlement.
  2. Initial 10-year benchmark revealed a civic-chore reproductive deadlock (`farm_work`/`build` continuously outscoring `socialize`, plus fixed `nearby_ids[:2]` slicing preventing crowded-settlement partners from interacting). Resolved via periodic civic shifts, community hearth social bonuses, and rotating neighbor + partner targeting—doubling 10-year organic births (`+6` → `+12`) and cutting 10-year mortality by `70%` (`10` → `3` deaths).
  3. 100-year benchmark caught collapsed `farm_plot` buildings leaving behind stale `FarmPlotData` entries; patched `SettlementSystem` to retire collapsed farm plots cleanly and reuse coordinates on rebuild.
- **SQLite Schema v5, Personal Testing & Release Finalization**:
  - Pre-migration backup verified: `data/backups/prometheus_pre_v5_from_v4_20261216T232350Z.db` (`13,770,752` bytes, `PRAGMA integrity_check = ok`).
  - Following personal user testing and approval (during which the user organically evolved `Aethelgard — Bloodlines Experiment` from tick `3600` to tick `7200`), created and verified the consistent release backup `data/backups/prometheus_v0.5.0_release_20261217T011112Z.db` (`16,191,488` bytes, `PRAGMA integrity_check = ok`).
  - All 3 saved worlds preserved intact: `Aethelgard — Bloodlines Experiment` (`tick 7200`, `445` living / `117` deceased, `150` families, `38` settlements, `320` buildings, `133` farms, `11` polities, `41` guilds), `Aethelgard Prime` (`tick 0`, `500` founders), and `Prometheus Prime` (`tick 210`, uninhabited).
  - Finalized local Git commit and annotated tag **`v0.5.0`** while preserving all previous recovery checkpoints (`v0.1.0`, `v0.2.0`, `v0.3.0`, `v0.4.0`).
- **Automated Verification & Live Browser QA**:
  - Backend: **52/52 `pytest` tests passed** (`67.5s`), including bit-for-bit save/load determinism across settlements/farms/governance/guilds and Schema v4→v5 migration.
  - Frontend: `tsc --noEmit` (`0` errors), **7/7 `vitest` tests passed**, clean offline `vite build`, zero external URLs in bundle.
  - Live Browser QA (`1280×800`, temporary world `QA Kingdoms Temp` deleted after QA): `0` console errors, `0` failed network requests (`50` total), verified `v0.5 KINGDOMS`, `Settlements` & `Territory` overlays, `Infra` toggle, `Civic` inspector (Settlements, Polities, Guilds), Soul Status Window Home/Guild links, and expanded Chronicle Reports.
- **Benchmarks (`backend/tests/benchmark_v05.py`)**:
  - Scaling: `100` = `23.97 ms/tick` (`41.7 tps`), `500` = `58.26 ms/tick` (`17.2 tps`, `15` setts), `1,000` = `109.19 ms/tick` (`9.2 tps`, `42` setts), `2,500` = `251.74 ms/tick` (`4.0 tps`, `30,641` rels).
  - Multi-seed `1y`/`10y`/`25y`/`50y`/`100y`: `10y AWAKENING-002` grew to `109` living (`+12` births, `3` deaths, `8` setts, `26` blds, `1` confederation, `8` guilds); `50y BLOODLINES-A` grew to `65` living (`+7` births, `2` deaths, `topRank S`, `0` SSS); `100y KINGDOMS-CENTURY` reached `Gen 3` (`+30` births, `26/27` deaths from natural `old_age`, `20.6%` nomadic, `4` leadership successions, `topRank SS`, `0` SSS, `2.87 MB` DB).


---

## 2026-12-17 — Milestone 0.6: Prosperity — The Age of Commerce *(Finalized & Tagged `v0.6.0`)*

### Implementation Summary
- **Data-Driven Registries**: Created `recipes_registry.json` (`13` commodities, `23` grounded recipes, `17` item templates, zero animal leather) and expanded `buildings_registry.json` (`14` buildings: added `marketplace`, `smeltery`, `smithy`), `skills_registry.json` (`21` skills), `classes_registry.json` (`18` classes), `titles_registry.json` (`18` titles), and `guilds_registry.json` (`8` guild types: added `merchant_guild` & `artisan_guild`).
- **Simulation Engines (`crafting.py`, `wealth.py`, `economy.py`, `trade.py`, `agriculture.py`, `settlements.py`, `citizens.py`, `engine.py`)**:
  - Strict input/output/waste conservation via `EconomicLedger`, plant-based `woven_cloth` food-vs-textile tradeoff, slow bounded `preserved_food` spoilage (~85% slower than raw food), bounded `herbal_salve` healing (`+18 HP`, `15`-tick cooldown), justified `Common`–`Epic` rarity (`Legendary`/`Mythic`/`Divine` gated), provenance, durability wear/repair, and clear v0.8 combat stat separation.
  - Canonical integer copper (`100c = 1s`, `100s = 1g`) strictly conserved across all containers; distinct lawful currency issuance (Market + Smeltery + leader + real ore/minerals + seasonal cap) vs. trade/polity currency acceptance; permanent barter; EMA-smoothed bounded `[0.35×, 3.20×]` scarcity pricing; emergency communal food/water floor shielding; strictly physical tile-by-tile trade caravans & persistent trade routes/agreements; guild treasuries; and strictly idempotent atomic inheritance with persistent `UnclaimedEstateData`.
- **Real Bottlenecks Caught & Resolved During Benchmarking**:
  1. Single-slot construction queue in `plan_settlement_construction` deadlocked settlements missing `clay` for a `Granary` from building `Basic Workshops` or `Market Squares` → converted to an ordered candidate priority list so the highest-priority affordable building starts cleanly.
  2. `has_surplus` in `citizens.py` omitted `inv_ore`/`inv_minerals`, and valley settlements couldn't reach mountain `stone`/`ore` deposits `5–14` tiles away → added `ore`/`minerals` deposit triggers, adjacent ridge harvesting, O(1)-cached regional deposit prospecting within `14` tiles, and a timber alternate cost for open `Market Squares`.
  3. Lowered workshop/market/smeltery/smithy/issuance resident gates to `5+` (keeping all material, ore, leader, and building prerequisites intact) so medium settlements sitting on mined ore organically build Smelteries, Forges, and mint lawful coinage.
- **SQLite Schema v6, Personal Acceptance & Release Finalization**:
  - Pre-migration backup verified: `data/backups/prometheus_pre_v6_from_v5_20261217T013943Z.db` (`16,191,488` bytes, `PRAGMA integrity_check = ok`).
  - Following personal user testing and approval (retaining the tested economic, crafting, survival, and RPG progression balancing), paused the simulation cleanly, created and verified the consistent WAL-safe release backup `data/backups/prometheus_v0.6.0_release_20261217T023451Z.db` (`19,128,320` bytes, `PRAGMA integrity_check = ok`), and audited accounting integrity across all 3 saved worlds (**0 anomalies** — zero negative balances, inventories, reserves, tiles, durabilities, or unsettled deceased wallets).
  - **Final Preserved State of All 3 Worlds (Zero Auto-Granted Wealth, Items, or Routes)**:
    - **`Aethelgard — Bloodlines Experiment`** (`AWAKENING-002`): **Tick `7200`** (Year 21, Day 1), `445` living / `117` archived deceased citizens, `150` families, `18,130` relationships, `3,956` skills, `1,370` titles, `60` mentorships, `38` active settlements (`0` ruins), `320` buildings, `133` farms, `11` active polities, `41` guilds, `0c`, `0` items, `0` trade routes.
    - **`Aethelgard Prime`** (`AWAKENING-002`): **Tick `0`**, `500` living First Generation founders (`500` titles, `0` settlements, `0c`, `0` items).
    - **`Prometheus Prime`** (`PROMETHEUS-001`): **Tick `210`**, uninhabited Natural Civilization (`0` citizens).
- **Verification & Benchmarks**:
  - **Backend `pytest`**: **64/64 PASSED** (`105.75s`), covering exact currency conservation, issuance vs. trade acceptance, crafting/spoilage/salve/rarity, physical caravans, atomic inheritance/unclaimed estates, authentic Schema v5→v6 migration, and bit-for-bit save/load determinism.
  - **Frontend**: `tsc --noEmit` (`0` errors), **8/8 `vitest` tests passed**, offline `vite build` (`1.01s`), zero external URLs.
  - **Live Browser QA (`1280×800`, temporary world `QA Prosperity Temp` deleted cleanly afterward)**: `0` console errors, `0/50` failed requests; `+10y` Chronicle produced `+13` markets, `+3` currencies, `3s 0c` minted, `13` items, `110` refined goods, `225` trades, `141` caravans, and `16` trade routes (`10` agreements). Fixed native light button contrast on disabled equipment slots caught by QA and rebuilt cleanly.
  - **Verified Scaling & Multi-Seed Economic Benchmarks (`backend/tests/benchmark_v06.py`)**:
    - Scaling (`60` ticks after `30`-tick warmup): `100` = `23.87 ms/tick` (`41.9 tps`, save `12.9 ms`), `500` = `59.99 ms/tick` (`16.7 tps`, save `12.7 ms`), `1,000` = `114.43 ms/tick` (`8.7 tps`, save `13.3 ms`), `2,500` = `244.95 ms/tick` (`4.1 tps`, save `15.8 ms`).
    - Multi-seed `1y`/`10y`/`25y` runs (`PROSP-BENCH-01`, `PROSP-BENCH-02`, `AWAKENING-002`, `100` founders): `0` price saturation (`0/0`), `0` forbidden `Legendary+` rolls, exact copper conservation, `1–5` routes (`1–3` agreements), `21–51` crafted items, `111–256` refined goods, compact DB growth (`1.98 → 2.52 MB` over `25y`).
    - 250-soul `5y` run (`PROSP-DIAG-250`): `10` active settlements, `5` Market Squares, `1` Smeltery, `1` Forge, `300c` lawfully minted coinage (`conserved=True`), `228` refined goods, `25` items, `17` trade routes, `10` formal trade agreements.
  - **Outstanding Long-Horizon Economic Tests (`KI-022`)**: Dedicated **50-year (`18,000` ticks)** and **100-year (`36,000` ticks)** multi-seed economic simulations were **not** executed during v0.6.0 benchmarking (capped at `25y` for practical local runtime) and remain tracked as open item `KI-022` to evaluate multi-century wealth concentration, Rare/Epic artisan output, and non-renewable ore exhaustion.
- **Release Finalization**: Created local-only Git commit and annotated tag **`v0.6.0`**, preserving all five previous recovery checkpoints (`v0.1.0`, `v0.2.0`, `v0.3.0`, `v0.4.0`, `v0.5.0`) with zero external uploads.


---

## 2026-12-17 — Milestone 0.7: Arcana — The Awakening of Magic *(Finalized & Tagged `v0.7.0`)*

### Implementation Summary
- **Data-Driven Registries**: Created `disciplines_registry.json` (`10` elemental disciplines), `spells_registry.json` (`5` Complexity Tiers I–V + `20` grounded non-combat spells), `unique_skills_registry.json` (`8` achievement-gated Unique Skills), `enchantments_registry.json` (`7` non-combat enchantments, `max_enchantments_per_item = 1`), and `technologies_registry.json` (`10` Scientific + `6` Arcane/Magitech technologies + `4` civic Magitech devices). Expanded `skills_registry.json` (`34`), `classes_registry.json` (`26`), `titles_registry.json` (`26`), `buildings_registry.json` (`15`, `+arcane_academy`), and `guilds_registry.json` (`9`, `+arcane_guild`).
- **Simulation Engines (`mana.py`, `magic.py`, `enchanting.py`, `technology.py`, `agriculture.py`, `citizens.py`, `settlements.py`, `guilds.py`, `crafting.py`, `wealth.py`, `trade.py`, `engine.py`)**:
  - Upgraded `mana.py` with consumable per-tile `mana_reserve` (`O(D)` depleted-tile regen), conserved `meditate_mana`, `mana_fatigue` build-up/decay & hard limit (`0.85`), and explicit mana ledger accounting.
  - Implemented organic regional awakening, strict `Natural Civilization` vs. `High Fantasy–Isekai` theme separation, local-only spell transmission (archives & co-located mentors), zero-XP miscast anti-exploit, single-enchantment cap with provenance, earned `Legendary`/`Mythic` vs. mundane `cultural_significance` heirlooms, physical trade-caravan knowledge diffusion, knowledge loss with permanent `HistoricalDiscoveryRecord` logs, and 5 Early Magitech systems (`Mana Crystal` + 4 civic devices enforcing strict dormancy and zero self-recharge).
- **SQLite Schema v7, Personal Testing, Release Backup & Accounting Audit**:
  - Pre-migration backup verified: `data/backups/prometheus_pre_v7_from_v6_20261217T041023Z.db` (`19,128,320` bytes, `PRAGMA integrity_check = ok`).
  - Following personal user testing and approval (retaining all current magical awakening, spell progression, survival, and economic balancing untouched), paused the active simulation cleanly, created and integrity-verified the consistent WAL-safe release backup **`data/backups/prometheus_v0.7.0_release_20261217T050055Z.db`** (`19,128,320` bytes, `PRAGMA integrity_check = ok`), and ran a full global integrity audit across mana, resources, items, and currency (**`0` accounting anomalies**).
  - **Final Preserved State of All 3 Local Saved Worlds**:
    - **`Aethelgard — Bloodlines Experiment`** (`AWAKENING-002`, `high_fantasy_isekai`, hash `1eac3dc26622`): **Tick `16200` (Year 46)** *(organically advanced +25 simulated years during personal v0.7 testing)* — `108` living / `460` archived deceased citizens, `150` families, `19,253` relationships, `4,906` skills, `1,640` titles, `69` mentorships, `28` active settlements (`11` abandoned historical ruins), `29` buildings, `179` farms, `11` active polities, `39` active guilds, `3,500c` (`35s 0c`) exact conserved copper, `296` items (`0` enchanted), `105` trade routes, `150` stored transactions, `10` living awakened mages (`22` awakened all-time), `4` known spells, `46` spells cast, `0` unique skills, `9` distinct Scientific technologies (`9` sci / `0` arc), `3` active research projects, `0` Magitech devices (`0.0` crystal charge), and `12` permanent historical discovery records.
    - **`Aethelgard Prime`** (`AWAKENING-002`, `high_fantasy_isekai`, hash `1eac3dc26622`): **Tick `0` (Year 1)** — `500` living First Generation founders (`500` titles, `0` settlements, `0` economy/magic/tech).
    - **`Prometheus Prime`** (`PROMETHEUS-001`, `natural_civilization`, hash `24b0e54cdbe9`): **Tick `210` (Year 1)** — uninhabited (`0` citizens, `0` magic/tech).
- **Automated Verification & Live Browser QA**:
  - **Backend `pytest`**: **74/74 PASSED** (`64` legacy + `10` new v0.7 tests across `test_mana_awakening_v07.py`, `test_spells_progression_v07.py`, `test_enchanting_tech_magitech_v07.py`, `test_migration_v7.py`, including authentic v6→v7 migration and bit-for-bit save/load determinism).
  - **Frontend**: `tsc --noEmit` (`0` errors), **9/9 `vitest` tests passed**, offline `vite build` (`1.21s`), zero external URLs in built HTML/CSS.
  - **Live Browser QA (`1280×800`, temporary world `QA Arcana Temp` deleted cleanly afterward)**: `11/11` checks passed, `0` console errors, `0/50` failed requests; verified `v0.7 ARCANA`, `Arcana` tab (`Mages`, `Research & Tech`, `Artifacts`), live-reserve `Mana` overlay & Sector Inspector `MANA RESERVE` bar, awakened mage Soul Status Window (`ARCANA & MAGICAL RESONANCE`, `Magical Fatigue`, `KNOWN SPELLS`), `8` new notification categories, and expanded Chronicle Report.
- **Measured Scaling & Long-Horizon Benchmarks**:
  - **v0.7 Scaling (`backend/tests/benchmark_v07.py` → `v07_benchmark_results.json`)**: `100` = `22.22 ms/tick` (`45.0 TPS`), `500` = `54.49 ms/tick` (`18.4 TPS`), `1,000` = `98.07 ms/tick` (`10.2 TPS`), `2,500` = `217.58 ms/tick` (`4.6 TPS`).
  - **v0.7 `NAT-25Y` (`NATURAL-BENCH-01`, `100` founders, `25y`)**: `0.0%` awakening / `0` spells / `0` arcane tech / `0` Magitech; organically reached `Gen 3`, `11` settlements, `2` Scientific techs, `300c` coin, `14` items, `9` trade routes, `3` mundane cultural heirlooms (`0` magical rarity), `21.20 ms/tick`.
  - **v0.7 `FAN-50Y-S2` (`ARCANA-BENCH-02`, `100` founders, `50y`)**: Y25 `20.8%` adult awakening (`10` mages, `7` disciplines) → Y50 `41.9%` (`18` mages across `9` disciplines), `4` spells discovered, `71` spells cast, `439.0` tile mana drawn, `635.2` personal MP spent, `4` Scientific techs, `31` items, `100c`, `0` negative mana, `0` Divine, `21.17 ms/tick`.
  - **v0.7 `FAN-100Y-S1` (`ARCANA-BENCH-01`, `100` founders, `100y`)**: Y25 `17.8%` adult awakening → Y50 `27.0%` (`4` Scientific + `1` Arcane tech `Mana Crystallization` + `25.0` charged Mana Crystal) → Y100 `52.0%` (`13` mages across `7` disciplines, `highest_skill_rank SS`, `0` SSS, `1` lost discovery preserved in historical log, `7` buildings retained, `0` negative mana, `18.83 ms/tick`).
  - **Isolated Pure `v0.6.0` `KI-022` Single-Seed Benchmark (`PROSP-KI022-01`, `100` founders, `50y` & `100y`, run in temporary detached worktree at tag `v0.6.0` → `ki022_v06_benchmark_results.json`)**: Exact currency conservation (`100c == 100 minted - 0 retired`, `currency_conserved = true`) at Y10, Y25, Y50 (`72` living, `11` buildings, `76` tx, `4,481c` vol, `22.11 ms/tick`) and Y100 (`46` living, `0` anomalies, `20.82 ms/tick`). Note: this was a **single-seed** isolated v0.6.0 validation (`PROSP-KI022-01`), distinct from broader multi-seed century economic validation.
- **Verification Provenance (Organically Observed vs. Controlled Automated Tests)**:
  - *Organically Observed in Long-Horizon Simulations & User's `Aethelgard — Bloodlines Experiment` (Y46)*: Organic adult awakening (`17.8%–20.8%` at Y25; `10` living / `22` all-time in Aethelgard Bloodlines), broad multi-discipline emergence (`6–9` disciplines), spell discovery & non-combat casting (`46–71` casts) with real ambient tile mana draw & `O(D)` regen, `9` Scientific technologies + `Mana Crystallization` Arcane tech + `+25.0` Mana Crystal charging, mundane cultural heirlooms (`3` in `NAT-25Y`), collapse knowledge loss with permanent historical logs (`1` lost discovery in `FAN-100Y-S1`), strict `Natural Civilization` zero-magic separation, and `0` Mythic `SSS` skills / `0` Divine items across 100 years.
  - *Verified via Controlled Automated Unit/Integration Tests (`74/74` pytest)*: `Runic Enchanting` (`7` enchantments, `max 1/item` cap, provenance), earned `Legendary` & `Mythic` artifact promotion, achievement-gated `Unique Skills` (all `8` registered, `Earthshaper's Harmony` directly integration-tested), all `4` civic Magitech devices (`Mana Lamps`, `Mana-Assisted Irrigation`, `Arcane Furnace`, `Enchanted Preservation Vault`) including upkeep drain & strict `dormant` transition on charge exhaustion, `Arcane Academy` construction & `Arcane Guild` founding, and physical trade-caravan knowledge diffusion (`KI-023` retained open for continued balancing observation).
- **Release Finalization**: Created local-only Git commit and annotated tag **`v0.7.0`** (`62ddbe4`), preserving all six previous recovery checkpoints (`v0.1.0`, `v0.2.0`, `v0.3.0`, `v0.4.0`, `v0.5.0`, `v0.6.0`) with zero external uploads.

---

## 2026-12-17 — Milestone 0.7.1: Arcana — Stabilization *(Finalized & Tagged `v0.7.1`)*

### Phase Zero Investigation & Root Causes Confirmed
- Investigated the Year 21 → Year 46 decline in `Aethelgard — Bloodlines Experiment` (`445 → 108` living, `320 → 29` active buildings, `133 → 179` recorded farms, `150 → 150` families) via read-only backup forensics and an isolated 3-way 5-year comparison (`v0.5.0` vs. `v0.6.0` vs. `v0.7.0` on temporary copies of Tick `7200`):
  1. **v0.6.0 Caravan Dehydration/Starvation Death Trap**: `332/343` (`96.8%`) post-Year-21 deaths were caravan merchants (`302/303` aborted caravans died mid-trip). Under `v0.5.0` the exact same world grew `445 → 453` (`2` deaths in 5y), whereas both `v0.6.0` (`289` deaths, `285` caravan merchants) and `v0.7.0` (`304` deaths, `298` caravan merchants) crashed immediately.
  2. **Building Wear & Maintenance Deadlock**: `maintain` was outscored by other tasks and picked only the first worn building, deadlocking repairs whenever one material (`stone`/`clay`) was absent (`517/546` buildings collapsed).
  3. **SQLite Zombie & Duplicate `farm_plots`**: Collapsed/abandoned farm plots were popped in memory but never deleted from SQLite (`156/179` rows sat on abandoned buildings; `64` duplicate coordinates).
  4. **Permanent Widowhood Lockout, Household Reuse & Micro-Village Isolation**: Deceased partners left `28/36` (`78%`) partnered living citizens permanently locked to a dead `partner_id`; Gen-2 marriages reused parent `family_id`; `12/28` settlements stranded `1–2` adults alone.

### Stabilization Implementation & Verification
- **Backup & Preservation**: Created verified pre-stabilization backup `data/backups/prometheus_pre_v071_stabilization_20261217T052556Z.db` (`19,128,320` bytes, `PRAGMA integrity_check = ok`). Preserved all 3 saved worlds untouched (`Aethelgard — Bloodlines Experiment` at Tick `16200` / Year 46, `Aethelgard Prime` at Tick `0`, `Prometheus Prime` at Tick `210`).
- **Four Fixes Implemented (`trade.py`, `settlements.py`, `bloodlines.py`, `citizens.py`, `repository.py`, `engine.py`, `config.py`, `TopTelemetryBar.tsx`)**:
  1. Route-aware caravan food/water provisioning, carry-cap checks, emergency-floor dispatch refusal, destination resupply, en-route freshwater drinking & road rest, safe emergency survival aborts returning `False` to survival AI, and full cargo/copper conservation on abort & death.
  2. Elapsed-time seasonal wear (`BUILDING_WEAR_PER_SEASON = 0.032` per 90 ticks) + `select_best_maintenance_target()` choosing the highest-priority currently affordable repair without overriding critical survival.
  3. Atomic `DELETE FROM farm_plots` (`deleted_farms`), duplicate guards, and non-destructive load-time farm reconciliation preserving historical settlement data.
  4. `handle_partner_death()` + load-time `reconcile_dangling_partners()` preserving historical relationships as `"widowed"`, distinct household branching on new marriages, and modest voluntary isolation consolidation for `<= 2`-resident villages.
- **Tests & Live Browser QA**:
  - Backend: **`81/81` `pytest` tests PASSED** (`74` legacy + `7` new `test_stabilization_v071.py` regression tests including save/load determinism).
  - Frontend: `tsc --noEmit` (`0` errors), **`9/9` `vitest`**, offline `vite build` (`1.21s`, `0` external URLs).
  - Live Browser QA (`1280×800`, temporary world `QA Stabilization Temp` deleted cleanly afterward): **`7/7` checks PASSED**, `0/50` failed requests, `0` app errors; confirmed `v0.7.1 ARCANA`, `Aethelgard — Bloodlines Experiment` cleanly reconciled to `7` active farms matching active farm buildings (preserving `28` active settlements & `11` ruins at Tick `16200`), and healthy `+10y` Chronicle run (`94` living, `4` settlements, `51` buildings, `11` active farms, `7` mages). Logged minor responsive layout items (`KI-025`).
- **Isolated Comparative & Long-Horizon Benchmarks (`backend/tests/benchmark_v071.py`)**:
  - **5y Aethelgard Year 21 Replay (`T7200→T9000`)**: `445 → 456` living (`+13b/-2d`), `1,087` completed / `9` aborted caravans (**`0` merchant caravan deaths** vs. `285` in `v0.6.0` and `298` in `v0.7.0`), `359` active buildings (`0` new collapses), `94/94` farms (`0` errors), `164` families (`+14`), `0` anomalies (`67.83 ms/tick`).
  - **25y Aethelgard Year 21 Replay (`T7200→T16200`)**: `445 → 470` living (`+60b/-35d`: `18` old age, `9` dehydration, `4` starvation, `4` exposure), `5,885` completed / `41` aborted caravans (**`0` aborted-caravan merchant deaths** vs. `302` in `v0.7.0`), `38/38` active settlements, `425` active buildings (`4,671` maintenance materials spent, only `3` new collapses in 25y), `104/104` farms (`0` orphans/duplicates), `180` families (`+30`), `0` dangling widows, `85` living mages (`21.1%`), `16` spells (`1,590` casts), `9` Scientific + `5` Arcane techs, `3` Magitech devices (`1` active / `2` dormant), `0` anomalies (`77.17 ms/tick`).
  - **Multi-Seed 50y & 100y Horizons (`100` founders each)**:
    - `NAT-50Y` (`NATURAL-BENCH-01`, 50y): `131` living (`+95b/-64d`, `Gen 4`), `14` setts, `107` active buildings, `29/29` farms, `1,380` completed caravans (`0` deaths), `9` Scientific techs, **`0` magic/Arcane/Magitech**, `0` anomalies (`31.19 ms/tick`).
    - `FAN-50Y-S2` (`ARCANA-BENCH-02`, 50y): `123` living (`+42b/-19d`), `9` setts, `76` active buildings, `20/20` farms, `531` completed / `10` aborted (`1` legitimate frontier death), `42` mages, `8` Sci + `6` Arcane techs, **`1` enchanted item**, `1` active Magitech device, `0` anomalies (`27.13 ms/tick`).
    - `FAN-100Y-S1` (`ARCANA-BENCH-01`, 100y): `126` living (`+63b/-37d`, `36/37` old age), `7` setts, `109` active buildings (`4,313` maintenance spent), `27/27` farms, `66` mages, **`10/10` Scientific + `6/6` Arcane techs**, `18` spells (`8,365` casts), **`1` enchanted item**, **`6` organically earned Unique Skills**, `5` Magitech devices (`1` active / `4` dormant), `highest_skill_rank SS` (`0` SSS), `0` anomalies (`29.89 ms/tick`).
- **User Approval, Release Backups, `"Aethelgard — Reborn"` Recovery & Local `v0.7.1` Tag**:
  - Following personal user testing and approval, created and verified consistent WAL-safe release backup `data/backups/prometheus_v0.7.1_release_20261217T062753Z.db` (`20,570,112` bytes, `PRAGMA integrity_check = ok`).
  - Created separate Year 21 recovery world **`Aethelgard — Reborn`** (unique UUID `d86190d8-0bdb-4832-b36f-0b30582f3b71`) cloned from `data/backups/prometheus_v0.6.0_release_20261217T023451Z.db` (migrated to Schema v7 in isolation, copied cleanly across all `27` world-scoped tables, and reconciled with `v0.7.1` stabilization rules without advancing Tick `7200`: `445` living / `117` deceased, `150` families, `38` active settlements, `320` buildings, `77` clean active farms after retiring `56` stale/duplicate rows, `44` widowed bonds preserved, `0` dangling partners, `0` FK violations, `PRAGMA integrity_check = ok`).
  - Verified all existing saved worlds remained 100% unchanged (`Aethelgard — Bloodlines Experiment` at Tick `16200` / `108` living, `Aethelgard Prime` at Tick `0` / `500` living, `Prometheus Prime` at Tick `210` / uninhabited, plus user's v0.7.1 test world at Tick `3600`), created post-recovery backup `data/backups/prometheus_v0.7.1_with_reborn_20261217T062830Z.db` (`31,920,128` bytes, `PRAGMA integrity_check = ok`), and loaded **`Aethelgard — Reborn`** paused at Tick `7200` (Year 21).
  - Retained current magical awakening rates unchanged while continuing to monitor long-horizon awakening trajectories (`17.3%–21.2%` at Year 25; `42.4%–66.3%` across 50y–100y horizons) under `KI-023`.
  - Created local-only Git commit and annotated tag **`v0.7.1`** on `master`, preserving all seven prior recovery checkpoints (`v0.1.0`–`v0.7.0`) with zero external uploads. Version 0.8 has not been started.

---

## 2026-12-17 — Milestone 0.8: Legends — The Age of Adventurers *(Finalized & Tagged `v0.8.0`)*

### Sequential Phased Implementation (Phases A–E)
- **Phase A — Schema v8, Opt-In Gate & Fauna Ecology (`ecology_fauna.py`, `wildlife_registry.json`, `monsters_registry.json`, `database.py`, `repository.py`)**:
  - Upgraded SQLite schema non-destructively to v8 (`10` composite-keyed tables + additive columns), automatically generating integrity-verified pre-migration backup `data/backups/prometheus_pre_v8_from_v7_20261217T065015Z.db` (`31,920,128` bytes, `PRAGMA integrity_check = ok`).
  - Preserved all **5** existing saved worlds untouched with `ecosystems_initialized = 0` (`Aethelgard — Reborn` paused at Tick `7200` / `445` living, `Aethelgard — Bloodlines Experiment` at Tick `16200` / `108` living, both `Aethelgard Prime` worlds at Tick `0` & Tick `3600`, and `Prometheus Prime` at Tick `210`).
  - Verified Phase A 25-year uninhabited ecology stability (`high_fantasy_isekai`: `42` wildlife groups / `20` monsters, `0` negative food/mana; `natural_civilization`: `42` wildlife groups / `0` monsters). Fixed save/load determinism by routing monster mana upkeep exclusively through `ManaSystem.draw_tile_mana` to synchronize `depleted_tiles`.
- **Phase B — Deterministic Combat, Expanded Progression & Divine Artifact Gate (`combat.py`, expanded registries)**:
  - Activated weapon/shield/armor combat stats, durability wear, stamina/MP costs, bounded injuries & `recover_injury`, survival-first tactical retreat (`< 40%` HP), permanent combat mortality with widowhood/inheritance settlement, and strict **Divine** artifact ascension requiring an actively equipped Mythic enchanted masterwork item with a recorded meaningful combat contribution (`>= 15%` damage dealt, `>= 15%` damage mitigated, or `>= 2` decisive spells) during a Floor 5 Sovereign or Ancient Ley Guardian defeat.
  - Expanded registries: `44` skills, `37` classes, `30` spells (`+10` offensive/tactical), `12` enchantments (`+5` combat, `max 1/item`), `19` commodities (`+6` wildlife/monster), `33` recipes (`+10`), `26` item templates (`+9`), and `34` titles (`+8`).
- **Phase C — Adventurer Guilds, Physical Parties & Escrowed Quests (`adventurers.py`, `quests_registry.json`, `wealth.py`)**:
  - Implemented voluntary adventurer registration (`F–SSS`), organic elderhood/injury retirement (`veteran_mentor`), `10` condition-driven quest templates with **100% upfront escrowed copper** audited inside `WealthSystem.total_currency_in_world()`, atomic refund on expiry/retreat, and `2–5` member physical parties enforcing `v0.7.1` caravan-grade survival logistics and emergency-floor protection.
- **Phase D — The Celestial Labyrinth, Diplomacy, Disasters & REST APIs (`dungeons.py`, `dungeons_registry.json`, `diplomacy.py`, `disasters_registry.json`, `routes.py`)**:
  - Built the 5-floor **Celestial Labyrinth** (*The Verdant Threshold*, *The Hollow Depths*, *The Forsaken Sanctum*, *The Astral Rift*, *The Sovereign's Gate*) strictly for `High Fantasy–Isekai` worlds with physical discovery, persistent room mapping, finite caches, slow mana-backed dormancy replenishment, and permanent non-respawning Floor Guardians.
  - Added pairwise inter-polity diplomacy (`neutral`, `trade_pact`, `non_aggression`, `alliance`, `dispute`, `defensive_skirmish`) and `5` traceable regional disasters (`4` natural + High Fantasy `Leyline Mana Surge`), plus `11` REST endpoints and expanded `/api/registries`.
- **Phase E — Legends Observation Terminal & `KI-025` Responsive Polish**:
  - Added `LegendsPanel.tsx` (6 sub-tabs: *Bestiary*, *Adventurers*, *Quests*, *Labyrinth*, *Combat*, *Artifacts* + Diplomacy/Disasters + Opt-In Ecosystem confirmation banner), `Threat` Canvas overlay + markers, expanded Soul Status Window & Chronicle Report, `8` new notification categories, and resolved all 3 **`KI-025`** `1280×800` responsive CSS issues.

### Verification, Benchmarks & Live QA Results
- **Automated Tests**: **`94/94` backend `pytest` PASSED**, **`10/10` frontend `vitest` PASSED**, `tsc --noEmit` (`0` errors), offline `vite build` (`3.48s`, `0` external asset URLs).
- **Scaling Benchmarks (`backend/tests/benchmark_v08.py` → `v08_benchmark_results.json`)**: `100` = `22.72 ms/t` (`44.0 tps`), `500` = `56.38 ms/t` (`17.7 tps`), `1,000` = `100.75 ms/t` (`9.9 tps`), `2,500` = `218.06 ms/t` (`4.6 tps`).
- **Civilization Stability Comparisons vs. `v0.7.1` Baselines (`currency_conservation_exact: true`, `0` negative tiles/settlements across all runs)**:
  - `NAT-50Y` (`NATURAL-BENCH-01`, 50y): `109` living (`G4`, vs. `131` in v0.7.1), `14` setts (`0` ruins), `116` blds (vs. `107`), `10/10` Sci techs, `0` mages/monsters/dungeons, `39` quests, `3` alliances, `9` disasters, `30.69 ms/t`.
  - `FAN-50Y-S2` (`ARCANA-BENCH-02`, 50y): `96` living (vs. `123`), `9` setts (`0` ruins), `72` blds (vs. `76`), `29` mages (`33.7%` vs. `42.4%`), `24` monsters defeated, `21` quests, **Labyrinth Floor 1 cleared (`4` delves)**, `27.14 ms/t`.
  - `FAN-100Y-S1` (`ARCANA-BENCH-01`, 100y): `96` living (`G3`, vs. `126`), `9` setts (`0` ruins, vs. `7`), `68` blds (vs. `109`), `48` mages (`60.3%` vs. `66.3%`), `8` Sci + `6` Arc techs, `5` Magitech (`2` active / `3` dormant), `3` Unique Skills, `38` monsters defeated, `31` quests, **Labyrinth Floor 1 cleared (`5` delves)**, `1` alliance, `22` disasters, `29.29 ms/t`.
  - Isolated `Aethelgard — Reborn` 25y Opt-In (`T7200→T16200`): `445 → 443` living (`+123` births, vs. `470` in v0.7.1), `38/38` setts, **`440` active blds** (vs. `425`), `75` mages (`19.7%` vs. `21.1%`), `27` active + `19` retired adventurers, `33` quests, `15` monsters defeated, **Labyrinth Floors 1 & 2 permanently cleared (`11` delves, `2` Guardians defeated)**, `14` alliances, `7` disasters, `83.08 ms/t`.
- **Live `1280×800` Browser QA**: `10/10` checks PASSED on temporary world `QA Legends Temp` (`0/50` failed requests, `0` app errors on load/interaction; all 3 `KI-025` fixes confirmed resolved; temporary world deleted and `Aethelgard — Reborn` restored paused at Tick `7200`).

### Pre-Release Verification Audit & Stabilization Fixes (#1 & #2)
- **Audit Discovery**: Forensic comparison of isolated 25y `Aethelgard — Reborn` (`T7200→T16200`) runs confirmed that `v0.8.0-rc` with `eco_init=False` matched `v0.7.1` **bit-for-bit** (`470` living, `+60` births delta, `35` deaths delta), whereas `eco_init=True` had `+28` excess deaths (`63` vs. `35` period delta, NOT `125` — earlier logs reported cumulative totals `123` births / `180` deceased which included `62` births / `117` deaths from Years 1–20). `28/28` excess deaths were `returning` party members starving due to silent `max_carry // 2` food clamping (`4` units/member), lack of en-route food foraging, rest-camping while starving, and no emergency disband during `returning`. A second probe caught silent loss of `party.loot_copper`/`loot_materials` when all members of a party perished (`_handle_total_party_wipe` missing).
- **Approved Fixes Applied (`adventurers.py`, `schemas.py`, `database.py`, `repository.py`, `test_party_survival_conservation_v08.py`)**:
  1. **Fix #1 (Party Survival Logistics)**: Terrain/distance-aware round-trip provisioning with strict carry-cap & emergency-floor dispatch refusal (zero silent clamping), resource-conserving en-route foraging (`consume_tile_resource`) & personal-bag fallback, critical survival overriding routine rests, emergency disbanding in every phase (including `returning`) immediately restoring citizen survival AI, and stateless deterministic bounded BFS (`_next_land_step`) eliminating coastline oscillation & island traps.
  2. **Fix #2 (Total Party Wipe Conservation)**: Idempotent `_handle_total_party_wipe` preserving `100%` of remaining `loot_copper`, `loot_materials`, and unused provisions in a SQLite-persisted `UnclaimedEstateData` (`est-party-<pid>`, additive `materials_json` column) at the exact `(x, y)` fall coordinates, logging an `EXPEDITION` historical record, with zero double inheritance and zero double escrow refunds.
- **Post-Fix Verification Results**:
  - **Tests**: **`99/99` backend `pytest` PASSED** (`5` new regression tests + full suite), **`10/10` frontend `vitest`**, `tsc --noEmit` (`0` errors), offline `vite build` (`1.32s`).
  - **Apples-to-Apples Scaling (`v0.7.1` vs. `v0.8.0-rc` post-fix)**: `100`: `22.57` vs `22.68 ms/t`; `500`: `58.76` vs `57.48 ms/t`; `1,000`: `99.62` vs `104.05 ms/t`; `2,500`: `225.97` vs `224.64 ms/t`.
  - **25y `Aethelgard — Reborn` Control (`eco_init=False`)**: `445 → 470` living (`+60` births delta / `122` cumulative, `35` deaths delta / `152` cumulative) — **bit-for-bit `v0.7.1` parity**.
  - **25y `Aethelgard — Reborn` Legends Opt-In (`eco_init=True`)**: `445 → 480` living (`+67` births delta / `129` cumulative, `32` deaths delta / `149` cumulative: `11` old age, `8` exposure, `7` dehydration, `3` starvation, **`3` organic combat deaths**), **`0` in-party starvation deaths** across `812` parties (`133` emergency disbands, `0` stuck, `0` wipes), `40` completed quests, **Labyrinth Floors 1–3 cleared (`3` permanent Guardians, `84` delves)**, `86` mages (`20.5%`), `currency_diff = 0`, `quest_escrow_diff = 0`.
  - **Multi-Seed Horizons**: `NAT-50Y` (`124` living, `0` in-party deaths / `1,261` parties), `FAN-50Y-S2` (`122` living, `3` organic combat deaths / `0` in-party starvation / `704` parties, `F1/5` cleared), `FAN-100Y-S1` (`97` living, `0` in-party deaths / `1,906` parties, `39` quests, `42` monsters slain) — **`currency_diff = 0` and `quest_escrow_diff = 0` across all runs**.
- **User Acceptance, Release Backup & Local `v0.8.0` Tag**:
  - Following personal user testing and approval, confirmed live simulation paused on **`Aethelgard — Reborn`** (`d86190d8-0bdb-4832-b36f-0b30582f3b71`, Tick `7200`, `445` living / `117` deceased, `ecosystems_initialized = 0`), created and verified WAL-safe SQLite release backup `data/backups/prometheus_v0.8.0_release_20261217T142323Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), verified all 5 saved worlds & historical records intact, retained `KI-023`, `KI-027`, and `KI-029` for ongoing monitoring/future scope, and created the local-only Git commit and annotated tag **`v0.8.0`** preserving all eight prior checkpoints (`v0.1.0`–`v0.7.1`) with zero external uploads. Version 0.9 has not been started.


---

## Entry 11 — Version 0.9.0: Otherworld: Beyond the Veil (Finalized & Tagged `v0.9.0` — 2026-12-17)

- **Status**: Personal user testing completed and approved; finalized locally on `master` and tagged **`v0.9.0`** (all nine prior local checkpoints `v0.1.0`–`v0.8.0` preserved; zero external uploads).
- **Release Backup & Live Data Protection**:
  - Pre-migration backup: `data/backups/prometheus_pre_v9_from_v8_20261217T151346Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`).
  - Final WAL-safe release backup: **`data/backups/prometheus_v0.9.0_release_20261217T175918Z.db`** (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations).
  - Live `data/prometheus.db` (`SCHEMA_VERSION = 9`, `integrity = ok`, `0` FK violations) preserves all **5** existing saved worlds untouched, with **`Aethelgard — Reborn`** active and paused at Tick `7200` (`445` living / `117` deceased, `150` families, `38` settlements, `ecosystems_initialized = 0`, `otherworld_enabled = 0`, `observer_mode = "observe_only"`, `intervention_count = 0`).
- **Pre-Release Bugs Caught & Fixed During Verification**:
  1. `otherworld.py`: Fixed falsy tick-0 `otherworld_arrival_tick or c.birth_tick` fallback in `build_otherworlder_registry`.
  2. `hall_of_legends.py`: Fixed `PolityData.member_settlement_ids` and `LeadershipHistoryEntry.tick` field lookups caught by multi-polity horizon runs; added regression coverage in `test_hall_and_api_v09.py`.
  3. `narration.py`: Fixed `HistoricalDiscoveryRecord.tick` lookup caught by multi-decade discovery runs; added regression coverage in `test_narration_v09.py` and verified against an isolated Year 46 world copy (`150` Hall entries, `12` discoveries).
- **Automated Verification**:
  - Backend: **`108/108` `pytest` tests PASSED** (including `test_otherworld_v09.py`, `test_interventions_ki029_v09.py`, `test_narration_v09.py`, `test_hall_and_api_v09.py`).
  - Frontend: `tsc --noEmit` (`0` errors), **`10/10` `vitest` tests PASSED**, offline `vite build` (`1.28s`, `0` external CDN/font/script links).
- **Isolated Stability, Parity & Scaling Benchmarks (`backend/tests/v09_benchmark_results.json`)**:
  - Scaling (`100` / `500` / `1,000` / `2,500` citizens): `23.97` / `59.71` / `108.46` / `237.65 ms/tick` (`41.7` / `16.7` / `9.2` / `4.2 tps` — parity with `v0.8.0`).
  - Isolated 25y `Aethelgard — Reborn` **Control** (`eco_init=False, otherworld_enabled=False`): `445 → 470` living (`+60` births, `35` deaths, `0` Otherworlders, `150` Hall entries, `currency_diff = 0`, `quest_escrow_diff = 0`) — exact `v0.7.1`/`v0.8.0` parity.
  - Isolated 25y `Aethelgard — Reborn` **Legends + Otherworld Opt-In**: `445 → 483` living (`+72` births, `36` deaths, Gen 4, `38/38` setts, `88` living mages, `26` quests, `21` monsters, Floors 1–3 / `3` Guardians cleared, `3` organic Otherworlders [`1` Reincarnated + `2` Transmigrated], `179` Hall entries, `currency_diff = 0`, `quest_escrow_diff = 0`).
  - `NAT-50Y` (`NATURAL-BENCH-01`, 50y): `100 → 124` living (`+95b/-71d`, `0` magic/monsters/Labyrinth/Otherworlders, `169` Hall entries, `curr_diff = 0`, `esc_diff = 0`).
  - `FAN-50Y-S2` (`ARCANA-BENCH-02`, 50y): `100 → 119` living (`+37b/-22d`, `10` combat deaths, `36` mages, `4` organic Transmigrated Otherworlders [`2` living, `2` deceased organically — zero plot armor], `151` Hall entries, `curr_diff = 0`, `esc_diff = 0`).
- **Live `1280×800` Browser QA**: `7/7` checklist items PASSED on temporary world `QA Veil Check` (`0` console errors, `0/50` failed network requests); temporary world deleted cleanly and `Aethelgard — Reborn` restored and paused at Tick `7200`.

- **Additional 100-Year Pre-Release Audit (`FAN-100Y-S1` / `ARCANA-BENCH-01`, `backend/tests/v09_fan100y_results.json`)**:
  - **Bug Caught & Fixed**: Initial 100-year audit caught `create_adult_otherworlder` passing `lifespan_years` outside `CitizenProgression.natural_lifespan_years`, causing long-lived Demon/Elf Otherworlders to default to 80-year Human lifespans. Fixed in `otherworld.py`, added Demon/Elf lifespan regression assertions in `test_otherworld_v09.py`, restarted live backend, and re-verified **`108/108` backend `pytest` tests PASSED**.
  - **Post-Fix 100-Year Results (`36,000` ticks, `38.25 ms/t`, `26.1 tps`)**: `100` founders + `61` births + `2` external Transmigrated Otherworlders (`Aranor` Elf at T540 & `Soraa` Beastfolk at T3420, both alive at Y100) − `46` deaths (`36` old age, `6` dehydration, `4` exposure) = **`117` living** (`population_accounting_exact = True`).
  - **Governance, Logistics & Conservation**: `0` cap violations (`max_concurrent_living = 2`), `0` cooldown violations (`min_inter_arrival = 2,880t >= 360t`), `0` in-party deaths across `1,818` parties, `0` caravan deaths across `1,576` caravans, `currency_diff = 0` (`17,100c`), `quest_escrow_diff = 0` (`144,879c` deposited), `0` negative tiles/settlements/inventories/estates, `171` Hall entries, and `100%` narrator + Ollama state independence verified on the Tick-36000 `simulation_hash`.
  - **`KI-023` & `KI-027` Observation**: `57` living mages (`58.9%` adult awakening vs. `62.7%` in `v0.8.0`), `9` Sci + `6` Arcane techs, `3` enchanted items, `2` active / `1` dormant Magitech, `8` unique skills; Labyrinth discovered, `59` monsters defeated, `37` completed quests, `0` Labyrinth floor clears on this 100-founder seed (consistent with `v0.8.0`).

- **Cap Discrepancy Clarification, Summoning Cap Guard & Post-Fix Re-Verification (`v09_benchmark_results.json`, 2026-12-17)**:
  - Confirmed `OtherworldSystem.max_living_otherworlders` in `otherworld.py` always implemented the exact approved formula **`min(6, max(2, living // 120))`** (`min(6, max(1, living // 60))` was solely a prose misquote in `docs/simulation_design.md` and the earlier report, now corrected).
  - Added the same concurrent cap guard (`min(6, max(2, living // 120))`) to authorized observer summoning (`summon_otherworlder` in `interventions.py`), verified all 4 cap channels (population tiers/shrinkage, reincarnations, organic external arrivals, authorized summoning) in `test_otherworld_v09.py`, and confirmed **`109/109` backend `pytest` tests PASSED**.
  - Re-ran the two benchmarks originally executed before the lifespan fix (`reverify_v09_affected.py`):
    - **`FAN-50Y-S2` (Post-Fix)**: `100` start + `40` births + `3` external Transmigrated arrivals − `20` deaths = **`123` living** (`exact = True`, `0` cap/cooldown violations, `curr_diff = 0`, `esc_diff = 0`). Confirmed that `1` of the `2` deaths in the earlier pre-fix run was indeed premature old age from the lifespan bug; post-fix has `3` Otherworlders (`Serin` Human 72y alive, `Lyraeion` Elf 727y alive, and `Noris` Dwarf 329y — partner `Stonarur`, `1` native child — who fell organically in **combat** at tick `6883`).
    - **`Aethelgard — Reborn` 25y Opt-In (Post-Fix)**: `445` start + `72` births (`1` Reincarnated Beastfolk `Okayn`, parents `Kaelak` & `Naior`, 114y) + `2` external Transmigrated arrivals (`Talaaak` Beastfolk 111y, partner `Kaelel`; `Ignira` Dragonkin 628y, partner `Syror`) − `36` deaths = **`483` living** (`exact = True`, `0` cap/cooldown violations, `curr_diff = 0`, `esc_diff = 0`).


---

## 2026-12-17 — Milestone 1.0: Worlds Without End *(Finalized & Tagged `v1.0.0`)*

### Implementation Summary (Phases A–F)
- **Phase A — World Scale & Performance**: Added configurable `64×64` Standard (exact legacy `1.0×` noise & bit-for-bit hash parity), `128×128` Regional (`1.35×` noise scale, `16,384` tiles), and confirmed `256×256` Continental (`1.85×` noise scale, `65,536` tiles) worlds; area-scaled fauna carrying capacities and trade route ranges; staggered large-world (`> 4,096` tiles) climate/ecology sweeps; columnar `/api/worlds/active/tiles-packed` (**10.3×–15.0× smaller payloads**); live Windows RSS RAM (`ctypes` `GetProcessMemoryInfo`) and hardware speed recommendations; non-destructive Schema v10 migration (`world_checkpoints` + 4 composite indexes, automatic verified backup `data/backups/prometheus_pre_v10_from_v9_20261217T182223Z.db`).
- **Phase B — World Management & Portable `.promworld.zip` Archives (`world_management.py`)**: Atomic rename, FK-verified dynamic-schema world cloning (brand-new UUID `world_id` preserving all citizen, bloodline, settlement, item provenance, chronicle, and Hall records), named manual checkpoints with confirmed rollback + automatic verified `pre_rollback_*` backups, SQLite backup manager with integrity checks, side-by-side timeline comparisons, and strictly validated `.promworld.zip` world snapshot export/import (SHA-256, size limits, zip-slip defense, SQLite integrity + FK + untrusted-table allowlist, fresh-ID import by default, explicit Snapshot vs. Deterministic Seed Replay distinction).
- **Phase C — Chunked Cartographic Canvas & Zoom LOD (`WorldCanvas.tsx`)**: `64×64`-tile chunked offscreen canvases (`1`/`4`/`16` chunks) with viewport frustum culling, purely visual `Rich Map` / `Classic` toggle (coastlines, bathymetry, NW-SE hillshading, micro-geography, perimeter territory borders, styled trade roads), 3-tier zoom LOD, floating Map Search/Jump HUD, and native non-passive wheel listener (resolving `KI-015`).
- **Phase D — Historical Observatory & Offline Exports (`ObservatoryModal.tsx`)**: Multi-series inline SVG Population & Climate charts, full SQLite event archive search (`/api/worlds/active/events/search`), civilization analytics (`/api/worlds/active/analytics`), and 100% client-side offline `.md`, standalone `.html`, and `.json` exports.
- **Phase E — Standalone Windows Desktop Experience (`main.py`, `launcher.py`, `START_PROMETHEUS.bat`, `WorldManagerModal.tsx`, `DiagnosticsModal.tsx`)**: FastAPI serves pre-built offline `frontend/dist` directly on `http://127.0.0.1:8000` with zero runtime Node.js/AI/internet dependency; `launcher.py` + `START_PROMETHEUS.bat` handle existing-instance detection, non-destructive port-8000 conflict reporting, `/api/health` wait, Edge/Chrome `--app` launch, and graceful `Ctrl+C` autosave shutdown.
- **Phase F — Verification, Multi-Scale Benchmarks & Standalone Live QA**:
  - **Automated Suites**: **`118/118` backend `pytest` PASSED**, **`10/10` frontend `vitest` PASSED**, `tsc --noEmit` (`0` errors), offline `vite build` (`1.85s`, `0` external URLs).
  - **Benchmarks (`v10_profile_optimized.json` & `v10_benchmark_results.json`, `currency_drift = 0` across all runs)**:
    - `Reborn-64-25Y-Control`: `445 → 470` living (`+60b` delta, `35d` delta, `38` setts, `425` blds, `51,300c`) — **100% exact `v0.7.1`/`v0.8.0`/`v0.9.0` parity**.
    - `V10-64-25Y-S1`: `120 → 126` living (`43.2 ms/t`, `23.2 TPS`, `3.88 MB` DB, `101.1 MB` RSS, `11,100c`, `31.0%` awakening, Floor 1 cleared).
    - `V10-64-50Y-S2`: `120 → 137` living (`43.8 ms/t`, `22.8 TPS`, `5.66 MB` DB, `118.3 MB` RSS, `28,400c`, `47.7%` awakening, Floors 1–3 cleared).
    - `V10-64-100Y-S3`: `120 → 112` living (`39.1 ms/t`, `25.6 TPS`, `6.27 MB` DB, `120.8 MB` RSS, `40,800c`, `68.5%` awakening, Floors 1–3 cleared, Otherworlder cap enforced).
    - `V10-128-10Y-S1`: `200 → 195` living (`73.5 ms/t`, `13.6 TPS`, `7.41 MB` DB, `195.0 MB` RSS, `19` setts, `169` blds, `6` trade routes, `7,900c`, Labyrinth discovered).
    - `V10-256-2Y-S1`: `250 → 238` living (`194.1 ms/t`, `5.2 TPS`, `18.04 MB` DB, `523.5 MB` RSS, `3` setts, `17` families, Labyrinth discovered).
  - **Live `1280×800` Standalone Browser QA (`http://127.0.0.1:8000`) & Official Release Finalization**: Fixed top-bar overflow and map-search `pointer-events: auto` discovered during QA, rebuilt `frontend/dist` (`0` external URLs), verified `launcher.py` live startup/duplicate detection/clean shutdown, and confirmed **100% PASS** (`0` console errors, `0` failed requests, `0` `KI-015` warnings). Following personal user testing and approval, restored & verified all 5 original saved worlds cleanly in Schema v10 (`Aethelgard — Reborn` paused at Tick `7200`, `eco=0, ow=0, observe_only`), created integrity-verified SQLite release backup `data/backups/prometheus_v1.0.0_release_20261217T194922Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), published beginner-friendly `RELEASE_GUIDE.md`, retained `KI-023`, `KI-027`, and `KI-031` as documented monitoring/limitation items, and created the local-only Git commit and annotated tag **`v1.0.0`** preserving all ten prior recovery checkpoints (`v0.1.0`–`v0.9.0`).


---

## 2026-12-18 — Milestone 1.0.1-rc: System Awakening *(Pending Personal Testing & Tagging)*

- **Pre-Flight Live Backup**: Verified backup `data/backups/prometheus_pre_v101_live_20261218T060036Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations, Schema `v10`, preserving live `128×128 Aethelgard Prime` at Tick `32760`).
- **Phase A & B Optimization (`backend/tests/v101_profile_baseline.json` vs `v101_profile_optimized.json`)**:
  - Implemented revision-gated `GET /api/worlds/active/map-frame-delta` (filtering caravans to active `outbound`/`returning` journeys and omitting unchanged heavyweight arrays), reducing steady-state payload on the real Year-91 `128×128 Aethelgard Prime` world from **`1,967.9 KB` (`9.64 ms`)** to **`38.5 KB` (`1.39 ms`)** (**`-98.04%`**, `6.9×` faster).
  - Enabled SQLite `PRAGMA temp_store = MEMORY` + `PRAGMA cache_size = -16000` (zero schema migration), cutting dirty/full save latency by **`27.3%–39.4%`** across `64×64`, `128×128`, and `256×256`.
  - Added deterministic bounded LRU pathfinding cache (`4,096` entries) and deferred UI-only Chronicle summary updates to seasonal boundaries; confirmed **100% exact `simulation_hash` determinism** across all 3 world scales and 5-year Chronicle.
- **Phases C–G Interface Redesign**:
  - Shipped `System Awakening` (default) + 4 additional offline themes (`Arcane System`, `Celestial Archive`, `Prometheus Classic`, `Light System`), compact `44px` top bar, `52px` left navigation rail + collapsible `260px` Planetary Telemetry Drawer, permanently docked drag-resizable virtualized `NotificationCenter` (zero floating toasts), 5-tab RPG Soul Dossier, AABB settlement label decluttering, and `26px` Bottom Status Bar.
- **Phase H Verification**:
  - `121/121` backend `pytest` passed (`0` failures), `10/10` frontend `vitest` passed, `tsc --noEmit` (`0` errors), offline `vite build` (`0` external URLs).
  - Isolated 5-resolution live browser QA (`1280×800`, `1920×1080`, `2560×1440`, `3840×2160`, `3440×1440`) confirmed `0` horizontal overflow, `0` panel overlaps, `0` floating toasts, and `0` console/network errors.
