# Project Prometheus — Known Issues & Technical Watchlist

**Document Scope**: Active defects, documented monitoring items, toolchain warnings, and measured hardware limitations tracked as of **Version 1.0.0: Worlds Without End (Finalized & Tagged `v1.0.0`)**.  
**Last Updated**: 2026-12-17

---

## 1. Open Verification & Operational Items

### KI-001: Live Dual-Server End-to-End & Browser UI Verification
- **Severity**: Medium (Verification)
- **Status**: Resolved (2026-12-16)
- **Details**: Live dual-server end-to-end verification (`127.0.0.1:8000` FastAPI + `127.0.0.1:5173` Vite proxy) completed cleanly. Automated API/WebSocket probing confirmed identical-seed determinism, live WebSocket clock ticks at `10x`, and SQLite save/reload fidelity. Interactive browser verification confirmed 64×64 Canvas rendering, tile click inspection, all 4 overlay layers, grid/zoom/reset controls, live playback controls, SQLite snapshot persistence across page reload, and 0 console errors / 0 failed network requests.

### KI-002: Initial Local Git Commit & Version Tagging
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-16)
- **Details**: Audited `.gitignore` to exclude temporary files, Python/Node dependencies, build outputs, and local SQLite databases (`data/`, `*.db*`) while preserving the user's local `Prometheus Prime` save file on disk. Created the initial local Git commit on `master` and tagged it `v0.1.0` (strictly local with no remote repository configured).

---

## 2. Toolchain & Dependency Warnings

### KI-003: Legacy `pip 23.0.1` TLS Reset on Windows Python 3.10
- **Severity**: Low (Setup Ergonomics)
- **Status**: Workaround Verified
- **Details**: Running `backend\.venv\Scripts\pip.exe install -r requirements.txt` under Python 3.10's default `pip 23.0.1` triggered `ConnectionResetError(10054)` against `files.pythonhosted.org`.
- **Workaround**: Installing via `uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt` succeeded cleanly in 5 seconds. Upgrading `pip` inside `.venv` or documenting `uv` in `README.md` is recommended in a future polish pass.

### KI-004: Third-Party Deprecation Warnings During `pytest`
- **Severity**: Low (Cosmetic / Upstream)
- **Status**: Monitored
- **Details**: Running `pytest` emits two upstream deprecation warnings from newly resolved packages (`fastapi==0.162.5` + `starlette==1.7.0`):
  1. `opentelemetry._logs` deprecation warning inside `fastapi.telemetry._api`.
  2. `StarletteDeprecationWarning` advising `httpx2` instead of `httpx` for `starlette.testclient`.
- **Impact**: Zero functional impact; all 12 tests pass. Consider pinning exact tested versions in `backend/requirements.txt` or adopting `httpx2` in v0.2.

### KI-005: `npm audit` Reports 3 Dev-Dependency Vulnerabilities & `esbuild` Postinstall Notice
- **Severity**: Low (Dev Toolchain Only)
- **Status**: Monitored
- **Details**: `npm install` reported 3 vulnerabilities (1 moderate, 2 critical) within dev dependencies and an `allowScripts` notice for `esbuild@0.25.12` postinstall. Vite `6.4.6` and Vitest `3.2.7` nevertheless built and passed offline without issue because the native Windows binary was resolved cleanly.
- **Impact**: None on offline localhost runtime; audit and bump Vite/Vitest dev packages before v1.0 release.

---

## 3. Architectural Limitations & Future Watchlist (By Design in v0.1)

### KI-006: Biome Guarantee Edge Case Across Extreme Seeds
- **Severity**: Low (Design Watchlist)
- **Status**: Verified Across 25 Seeds (Monitored)
- **Details**: Added a 25-seed automated property test (`test_multi_seed_biome_generation_diversity`) in v0.2 confirming `water`, `plains`, `forest`, and `mountain` appear on 100% of tested seeds and `desert` appears on the vast majority without breaking v0.1 hashes for existing worlds. Extreme outlier seeds remain theoretically possible without post-generation forcing, which is intentionally avoided to preserve v0.1 hash compatibility.

### KI-007: Active Tick State Persistence & Autosave
- **Severity**: Low (Resolved in v0.2)
- **Status**: Resolved (2026-12-16)
- **Details**: Implemented automatic 90-tick seasonal autosaving plus configurable periodic autosaving (`Off/Seasonal`, `15`, `30`, `45`, `90` ticks) with an autosave status badge in the Top Telemetry Bar and consistent pre-migration SQLite backups in `data/backups/`.

### KI-009: Full-Year (360-Tick) Backend Test Duration (~16s)
- **Severity**: Low (Performance Watchlist)
- **Status**: Open (Monitored)
- **Details**: Stepping two full 4,096-tile worlds through 360 ticks (`720` total ticks + 24 SQLite periodic/seasonal tile writes) takes ~16 seconds in pure Python (`~14–22ms/tick`). This easily meets `10x` live playback (`100ms/tick` budget), though when autonomous citizens arrive in v0.3 we should profile tick loops and batch SQLite tile diffs if needed.

### KI-010: Version 0.2.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-16)
- **Details**: Following user acceptance testing of Version 0.2, created a consistent WAL-safe SQLite release backup (`data/backups/prometheus_v0.2.0_release_20261216T201050Z.db`), committed all v0.2.0 changes locally on `master`, and created annotated tag `v0.2.0` while preserving the `v0.1.0` recovery checkpoint (`924b959`) with zero remote uploads.

### KI-011: First-Year Temperate Survival Balance (Approved & Retained)
- **Severity**: Info (Approved Balance)
- **Status**: Resolved / Retained by User Approval (2026-12-16)
- **Details**: Across 3 temperate seeds (`PROMETHEUS-001` 97%, `GENESIS-VERIFY-01` 94%, `MULTI-SEED-001` 98%) with 100 balanced founders over 360 ticks, measured survival exceeded the initial 65–90% estimate because autonomous souls reliably locate and revisit springs and food tiles while still incurring genuine natural dehydration and exposure mortality. Per user approval, this authentic survival balancing is **retained as-is** without artificially inflating mortality.

### KI-012: Population Scaling Ceiling & Hardware Pacing (Updated in v0.4)
- **Severity**: Low (Measured Hardware Limit)
- **Status**: Resolved / Lifted from 500 to 5,000 (2026-12-16)
- **Details**: Phase A optimizations (`SpatialIndex`, `FastRNG`, active-living vs. archived-deceased separation, pre-indexed ecology/freshwater, dirty-only SQLite saves, compact map frames, paginated directories, batched Canvas rendering) reduced 500-citizen tick time from `72.62 ms/tick` (v0.3) to `53.05 ms/tick` (v0.4) even with full bloodlines and RPG systems enabled. Measured uninstrumented linear scaling (`~0.082 ms/soul/tick`):
  - `500` souls: `53.05 ms/tick` (`18.9 tps`), dirty save `153.3 ms`, peak step alloc `2.1 MB`
  - `1,000` souls: `91.69 ms/tick` (`10.9 tps`), dirty save `290.1 ms`, peak step alloc `4.0 MB`
  - `2,500` souls: `211.44 ms/tick` (`4.7 tps`), dirty save `816.5 ms`, peak step alloc `9.7 MB`
  - `5,000` souls: `417.83 ms/tick` (`2.4 tps`), dirty save `1,664.6 ms`, peak step alloc `19.7 MB`
  On this local Windows hardware, `5,000` living souls approaches the `450 ms/tick` safe-pause threshold (so `10,000` citizens was intentionally not forced). The engine automatically steps down playback above `100 ms/tick` and pauses safely above `450 ms/tick` without ever culling citizens or suppressing births.

### KI-014: Low Spontaneous Birth Rates in Sparse Nomadic Worlds (Pre-Settlements)
- **Severity**: Low (Expected Ecological Emergent Behavior)
- **Status**: Resolved Organically in v0.5 (2026-12-17)
- **Details**: Permanent settlements, shelter exposure mitigation, communal reserves, balanced civic/social pacing, and rotating neighbor + partner social targeting organically resolved sparse-world birth rates without any artificial quotas: 10-year `AWAKENING-002` births doubled from `+6` (v0.4) to `+12` (v0.5) while deaths dropped from `10` to `3`, and 100-year runs organically produced 3-generation bloodlines (`+30` births, `26/27` deaths from natural old age).

### KI-015: Non-Passive React Wheel Listener Console Warning on Canvas Zoom
- **Severity**: Low (Cosmetic Browser Console Notice)
- **Status**: Resolved in v1.0.0-rc (2026-12-17)
- **Details**: Replaced React's synthetic `onWheel` handler on `WorldCanvas.tsx` with a native `canvas.addEventListener("wheel", onWheel, { passive: false })` listener inside `useEffect`. Verified via live `1280×800` browser QA on `http://127.0.0.1:8000`: zero passive-listener console warnings during repeated wheel zooms.

### KI-016: Version 0.4.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-16)
- **Details**: Following personal user testing and approval of Version 0.4 — Bloodlines, created and integrity-verified WAL-safe SQLite release backup (`data/backups/prometheus_v0.4.0_release_20261216T224136Z.db`, `13,770,752` bytes, `PRAGMA integrity_check = ok`), preserved all three saved worlds (`Aethelgard — Bloodlines Experiment` at tick `3600`, `Aethelgard Prime` at tick `0`, and `Prometheus Prime` at tick `210`), created the local Git commit on `master`, and created annotated tag **`v0.4.0`** while keeping `v0.1.0` (`924b959`), `v0.2.0` (`ae1d68d`), and `v0.3.0` (`dc87db0`) recovery checkpoints intact with zero external uploads.

### KI-013: Version 0.3.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-16)
- **Details**: Following personal user testing and approval of Version 0.3, created consistent WAL-safe SQLite release backup (`data/backups/prometheus_v0.3.0_release_20261216T204100Z.db`), preserved all saved worlds (`Aethelgard Prime` with 500 souls & `Prometheus Prime` at tick 210), committed all v0.3.0 changes locally on `master`, and created annotated tag `v0.3.0` while keeping `v0.1.0` (`924b959`) and `v0.2.0` (`ae1d68d`) recovery checkpoints intact with zero external uploads.

### KI-008: Single-Process Simulation Engine Assumption
- **Severity**: Low (Expected Local Architecture)
- **Status**: By Design
- **Details**: `SimulationEngine` holds active world state in memory inside a single Uvicorn worker process (`--workers 1`). Running Uvicorn with multiple workers would desynchronize active simulation state and WebSocket broadcasts.
- **Mitigation**: Keep local runtime strictly single-worker (`uvicorn app.main:app --host 127.0.0.1 --port 8000`).

### KI-017: Version 0.5.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-16)
- **Details**: Following personal user testing and approval of Version 0.5 — Kingdoms, created and verified WAL-safe SQLite release backup (`data/backups/prometheus_v0.5.0_release_20261217T011112Z.db`, `16,191,488` bytes, `PRAGMA integrity_check = ok`), preserved all three saved worlds (including `Aethelgard — Bloodlines Experiment` at tick `7200` with `38` settlements, `320` buildings, `133` farms, `11` polities, and `41` guilds), committed all v0.5.0 changes locally on `master`, and created annotated tag **`v0.5.0`** while preserving `v0.1.0` (`924b959`), `v0.2.0` (`ae1d68d`), `v0.3.0` (`dc87db0`), and `v0.4.0` (`ba644ec`) with zero external uploads.

### KI-018: Large-Tier (`Town` / `City`) Growth Thresholds in Small Founder Worlds
- **Severity**: Low (Expected Emergent Scaling Behavior)
- **Status**: By Design (Monitored)
- **Details**: In small founder experiments (`60–100` initial souls split across `5–8` organic settlements), communities naturally stabilize as `Encampments`, `Hamlets`, and `Villages` rather than jumping immediately to `Town` (`60+` residents + full civic halls) or `City` (`140+` residents + `28` homes). Larger founder populations (`250–500+` souls) or multi-century runs naturally unlock `Town`/`City` tiers without artificial shortcuts.

### KI-019: Occasional Redundant Guild Type Naming Words
- **Severity**: Low (Cosmetic)
- **Status**: Open (Minor Polish)
- **Details**: Procedural guild name combinations from `guilds_registry.json` can occasionally pair similar prefix and suffix words (e.g., `Forager Foragers`). Non-blocking; can be deduplicated in a future polish pass.


### KI-019 Update (2026-12-17): Redundant Guild Type Naming Words — Resolved in v0.6
- **Status**: Resolved (2026-12-17)
- **Details**: Deduplicated overlapping words between guild name prefixes and suffix labels in `backend/app/simulation/guilds.py`.

### KI-020: Rare/Epic Equipment Emergence Requires Long-Horizon Skilled Artisans
- **Severity**: Low (Expected Balancing Behavior)
- **Status**: By Design (Monitored)
- **Details**: Because `Rare` and `Epic` rarities strictly require `Rank C+` / `Rank B+` crafting skill, Tier-2+ metal/refined materials, and completed `Blacksmith Forge` / `Smeltery` infrastructure (never random rolls), short 1–10 year runs predominantly produce `Common` and early `Uncommon` gear while `Rare` and `Epic` masterworks emerge organically in longer multi-decade worlds once specialist smiths, carpenters, and tailors mature.

### KI-021: Version 0.6.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-17)
- **Details**: Following personal user testing and approval of Version 0.6 — Prosperity, created and verified WAL-safe SQLite release backup (`data/backups/prometheus_v0.6.0_release_20261217T023451Z.db`, `19,128,320` bytes, `PRAGMA integrity_check = ok`), audited all three saved worlds with zero accounting anomalies, committed all v0.6.0 changes locally on `master`, and created annotated tag **`v0.6.0`** while preserving `v0.1.0` (`924b959`), `v0.2.0` (`ae1d68d`), `v0.3.0` (`dc87db0`), `v0.4.0` (`ba644ec`), and `v0.5.0` (`d2017d0`) with zero external uploads.

### KI-022: Outstanding 50-Year and 100-Year Economic Horizon Tests
- **Severity**: Low (Long-Horizon Benchmark Coverage)
- **Status**: Resolved — Single-Seed Isolated v0.6.0 Check Completed (2026-12-17)
- **Details**: Executed dedicated **50-year (`18,000` ticks)** and **100-year (`36,000` ticks)** isolated pure **`v0.6.0`** economic simulations (`PROSP-KI022-01`, `100` founders) in a clean temporary detached worktree at tag `v0.6.0` (`50d269d`, removed afterward; saved database untouched), alongside separate v0.7 `50y`/`100y` runs (`ARCANA-BENCH-02`, `ARCANA-BENCH-01`). Confirmed **100% exact currency conservation** (`100c == 100 minted - 0 retired`), zero accounting anomalies, `3` routes (`2` agreements), `76` transactions (`4,481c` volume), and steady `22.11 ms/tick` (Y50) / `20.82 ms/tick` (Y100).
- **Validation Scope Caveat**: The pure `v0.6.0` horizon check was a **single-seed** validation (`PROSP-KI022-01`) rather than a broad multi-seed v0.6.0 century sweep; broader multi-seed century economic validation remains a useful optional benchmark for future releases.

### KI-023: Multi-Century Building Decay & Rare Tier-2/3 Arcane/Unique-Skill Emergence
- **Severity**: Low (Observed Long-Horizon Balancing Behavior — Significantly Improved in v0.7.1)
- **Status**: Open — Retained for Continued Observation into v0.8
- **Details**:
  - **v0.7.0 Baseline**: In 100-founder v0.7.0 benchmark runs and Year 46 `Aethelgard — Bloodlines Experiment`, severe building decay and the caravan bug destroyed workshops, smelteries, and learning halls, keeping Tier-2/3 `Runic Enchanting`, `Arcane Academies`, civic Magitech devices, and `Unique Skills` at `0` organically.
  - **v0.7.1 Stabilization Improvement**: Once building decay was normalized to elapsed time (`0.032`/season) with non-deadlocking maintenance and safe caravan logistics:
    - `FAN-100Y-S1` (`100` founders, 100y) retained **`109` active buildings** (vs. `7` in v0.7.0) and organically produced **`10/10` Scientific + `6/6` Arcane techs**, **`1` enchanted item**, **`6` Unique Skills**, and **`5` Magitech devices (`1` active / `4` dormant)**!
    - `FAN-50Y-S2` (`100` founders, 50y) retained **`76` active buildings** and organically produced **`8` Scientific + `6/6` Arcane techs**, **`1` enchanted item**, and **`1` active Magitech device**.
    - Isolated 25y `Aethelgard` replay retained **`425` active buildings** (only `3` collapses in 25y) and organically produced **`9` Scientific + `5` Arcane techs**, **`16` spells (`1,590` casts)**, and **`3` Magitech devices (`1` active / `2` dormant)**.
  - **Long-Horizon Awakening Rate Monitoring (Balance Retained)**: Across stabilized v0.7.1 and post-fix v0.8.0-rc runs, adult magical awakening landed squarely inside the initial `15–35%` target at Year 25 (`20.5%` in `Aethelgard — Reborn` 25y v0.8 opt-in, `21.1%` in v0.7.1) and near the upper bound at Year 50 (`36.0%` in `FAN-50Y-S2` v0.8 vs. `42.4%` in v0.7.1) before rising naturally over century timescales among long-lived species (`62.7%` at Y100 in `FAN-100Y-S1` v0.8 vs. `66.3%` in v0.7.1). Per user instructions, current awakening balancing remains **retained unchanged** while continuing observation.

### KI-024: Version 0.7.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-17)
- **Details**: Finalized local Git commit `62ddbe4` and annotated tag **`v0.7.0`** on `master`, preserving all six previous checkpoints (`v0.1.0`–`v0.6.0`) and release backup `data/backups/prometheus_v0.7.0_release_20261217T050055Z.db`.

### KI-025: Minor Responsive UI Polish Items at 1280×800 (Observed During v0.7.1 Browser QA)
- **Severity**: Low (Cosmetic UI Polish)
- **Status**: Resolved in v0.8.0-rc (2026-12-17)
- **Details**: All three `1280×800` CSS layout issues were fixed in Phase E (`frontend/src/styles/terminal.css`) and confirmed via live `1280×800` browser QA:
  1. `.hud-pill-group` now wraps cleanly (`flex-wrap: wrap; max-width: 100%`) so all 12 map layer pills including `Threat` and `Moisture` display with zero right-edge clipping.
  2. `.econ-price-grid` now uses a 2-column grid (`repeat(2, minmax(0, 1fr))`) so `Econ -> Markets` commodity price chips render cleanly with zero overlapping text.
  3. `.side-dock` sets `overflow-x: hidden` and `.dock-tab-bar` uses `repeat(4, minmax(0, 1fr))` across 8 symmetrical tabs (`2×4` grid) with zero horizontal scroll overflow.

### KI-026: Version 0.7.1 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-17)
- **Details**: Following personal user testing and approval of Version 0.7.1 — Stabilization, created integrity-verified release backup (`data/backups/prometheus_v0.7.1_release_20261217T062753Z.db`, `20,570,112` bytes) and post-recovery backup (`data/backups/prometheus_v0.7.1_with_reborn_20261217T062830Z.db`, `31,920,128` bytes), cloned and reconciled separate Year 21 recovery world **`Aethelgard — Reborn`** (`d86190d8-0bdb-4832-b36f-0b30582f3b71`) while leaving all existing worlds untouched, committed all `v0.7.1` changes locally on `master`, and created annotated tag **`v0.7.1`** preserving all seven previous checkpoints (`v0.1.0`–`v0.7.0`) with zero external uploads.

### KI-027: Deep Labyrinth (Floors 4–5) & Rare Multi-Century Divine Artifact Progression
- **Severity**: Low (Observed Long-Horizon Balancing Behavior — Significantly Improved Post-Fix)
- **Status**: Open — Retained Under Observation
- **Details**: Following the v0.8 pre-release party survival fix (`Fix #1`), healthy provisioned parties organically progressed much further without altering combat or dungeon difficulty: isolated 25-year `Aethelgard — Reborn` cleared **Floors 1–3** (*The Verdant Threshold*, *The Hollow Depths*, *The Forsaken Sanctum* — `3` permanent Guardians defeated, `84` delves, `3` organic combat casualties) and `FAN-50Y-S2` cleared **Floor 1** (`3` organic combat casualties). Floors 4–5 clears and organic `Divine` artifact ascension remain rare multi-century generational milestones (verified via controlled tests, not yet triggered organically within 25–100 years). Retained under observation without artificial quotas.

### KI-028: Version 0.8.0 Local Git Commit & Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-17)
- **Details**: Following personal user testing and approval of Version 0.8 — Legends (including pre-release stabilization Fixes #1 & #2), paused the simulation, created and integrity-verified WAL-safe SQLite release backup `data/backups/prometheus_v0.8.0_release_20261217T142323Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), verified all 5 saved worlds untouched (`Aethelgard — Reborn` paused at Tick `7200` with `ecosystems_initialized = 0`), committed all v0.8.0 changes locally on `master`, and created annotated tag **`v0.8.0`** preserving all eight prior checkpoints (`v0.1.0`–`v0.7.1`) with zero external uploads.

### KI-029: Physical Expedition Recovery Quest Mechanic
- **Severity**: Low (Resolved Feature Opportunity)
- **Status**: Resolved in v0.9.0 (2026-12-17)
- **Details**: Implemented the 11th quest template (`expedition_recovery` in `quests_registry.json` & `adventurers.py`). Settlements within `16` tiles of an unclaimed fallen-expedition estate (`est-party-*`) can post physical recovery quests; provisioned parties travel to the exact death coordinates, atomically mark the estate `claimed`, and transfer `100%` of preserved copper and materials with exact `ResourceLedger` (`expedition_estates_recovered`) and currency conservation.

### KI-030: Version 0.9.0 Local Git Commit & Release Tag
- **Severity**: Low (Workflow)
- **Status**: Resolved (2026-12-17)
- **Details**: Following personal user testing and approval of Version 0.9.0 — Otherworld: Beyond the Veil (including corrected Otherworlder species lifespans and `min(6, max(2, living // 120))` cap enforcement across organic arrivals, reincarnations, and authorized summoning), paused the simulation, created and integrity-verified WAL-safe SQLite release backup `data/backups/prometheus_v0.9.0_release_20261217T175918Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), verified all 5 saved worlds untouched (`Aethelgard — Reborn` paused at Tick `7200` with `ecosystems_initialized = 0`, `otherworld_enabled = 0`, `observer_mode = "observe_only"`), retained `KI-023` and `KI-027` under ongoing observation, committed all v0.9.0 changes locally on `master`, and created annotated tag **`v0.9.0`** preserving all nine previous recovery checkpoints (`v0.1.0`–`v0.8.0`) with zero external uploads.

### KI-031: Measured `256×256` Continental Hardware Ceiling & Deferred PyInstaller Executable
- **Severity**: Info (Documented Measured Hardware Limitation & Scope Note)
- **Status**: Open — Retained as Documented Limitation (`v1.0.0` Released 2026-12-17)
- **Details**:
  - **Honest `256×256` Continental Scaling Note**: At `256×256` (`65,536` tiles, `250–400` living citizens), measured local Windows throughput is `~194–211 ms/tick` (`~4.7–5.2 TPS`), `~520–750 MB` RSS RAM, and `~18 MB` SQLite size. Because a 50-year (`18,000` ticks) `256×256` Chronicle run would require `~60` minutes of single-process CPU time on this hardware, v1.0.0 verified a populated **2-year (`720` ticks)** `256×256` run (`V10-256-2Y-S1`) and a populated **10-year (`3,600` ticks)** `128×128` run (`V10-128-10Y-S1`, `73.5 ms/t` / `13.6 TPS`), alongside full **25y/50y/100y** `64×64` horizons. `256×256` worlds remain gated behind an explicit hardware confirmation checkbox and recommended `1x–10x` playback speeds.
  - **Deferred Optional PyInstaller `.exe`**: Per approved Decision #3, the optional PyInstaller single-file executable remains deferred in favor of the verified zero-Node.js standalone Python launcher (`launcher.py` + `START_PROMETHEUS.bat`).
  - **Retained Monitoring**: `KI-023` (long-horizon adult magical awakening trend: `31.0%` at Y25, `47.7%` at Y50, `68.5%` at Y100) and `KI-027` (Floors 1–3 cleared organically in `V10-64-50Y-S2` & `V10-64-100Y-S3`; Floors 4–5 & Divine ascension remain rare multi-century milestones) remain under transparent observation with balancing untouched.
  - **Release Finalization Recorded**: Following personal user testing and approval, created integrity-verified WAL-safe SQLite release backup `data/backups/prometheus_v1.0.0_release_20261217T194922Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), verified all 5 saved worlds intact (`Aethelgard — Reborn` paused at Tick `7200` with `ecosystems_initialized = 0`, `otherworld_enabled = 0`, `observer_mode = "observe_only"`), authored `RELEASE_GUIDE.md`, and created the local-only Git commit and annotated **`v1.0.0`** tag preserving all ten prior recovery checkpoints (`v0.1.0`–`v0.9.0`).
