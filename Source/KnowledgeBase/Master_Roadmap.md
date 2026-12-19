# Project Prometheus — Master Roadmap

**Document Scope**: End-to-end versioned delivery plan (revised High Fantasy–Isekai direction) from v0.1 Genesis through v1.0 Prometheus.  
**Current Milestone**: Version 0.7.1 — Arcana: Stabilization *(Completed & Tagged locally as `v0.7.1`; `v0.1.0`–`v0.7.0` recovery checkpoints preserved)*

---

## 1. Revised Milestone Sequence (v0.1 – v1.0)

| Version | Title | Status | Core Scope |
| :---: | :--- | :--- | :--- |
| **v0.1** | **Genesis** | Completed (`v0.1.0`) | Deterministic 64×64 world, 5 biomes, 8 resources, clock, SQLite persistence, Observation Terminal |
| **v0.2** | **Evolution** | Completed (`v0.2.0`) | Opposite hemisphere seasons, stable equator, Temperature/Aridity overlays, renewable regeneration, backups & autosave |
| **v0.3** | **Awakening** | Completed (`v0.3.0`) | World themes, data-driven 6-species registry, Awakening UI (up to 500 citizens), autonomous citizens, 8 RPG attributes, 6 aptitudes, 10 latent affinities, bounded freshwater, mana field, Soul Status Window |
| **v0.4** | **Bloodlines** | Completed (`v0.4.0`) | Phase A optimizations (`SpatialIndex`, `FastRNG`, 5,000+ scaling), 25x/50x/100x/MAX + Chronicle Mode, 5 species life stages, 7D relationships, families, reproduction, genetic inheritance, anti-exploit XP/levels, `F`–`SSS` skills, Class Awakening, Mentorship, Titles, Family Trees & System Notifications |
| **v0.5** | **Kingdoms** | Completed (`v0.5.0`) | Organic 5-tier settlements, 11 functional buildings, audited ResourceLedger, seasonal agriculture, mortal governance, polities, territories, and non-combat guilds |
| **v0.6** | **Prosperity** | Completed (`v0.6.0`) | Resource-conserving crafting, integer Copper/Silver/Gold coinage, scarcity markets, physical trade caravans, equipment with provenance, and atomic inheritance |
| **v0.7** | **Arcana** | Completed (`v0.7.0`) | Consumable ambient mana, strict theme separation, 10 elemental disciplines, 20 non-combat spells, functional enchanting, 8 Unique Skills, 10 Scientific + 6 Arcane techs, and 5 Early Magitech systems |
| **v0.8** | **Legends** | Completed (`v0.8.0`) | Wildlife & monster ecology, deterministic RPG combat, `Common`–`Divine` artifacts, Adventurer Guilds, stabilized physical parties & expedition estates, 5-floor Celestial Labyrinth, diplomacy & traceable disasters |
| **v0.9** | **Otherworld** | Planned | Isekai arrivals, reincarnation, optional logged intervention, and local offline Ollama narration |
| **v1.0** | **Prometheus** | Planned | Integrated living fantasy universe, multi-century scaling, and replayable historical archives |

---

## 2. Milestone Breakdown

### Version 0.1 — Genesis *(Implemented)*
**Objective**: Smallest functional offline prototype proving deterministic world generation, live simulation clock control, local SQLite persistence, and the planetary observation terminal—explicitly without citizens or civilization mechanics.
- Local FastAPI (`127.0.0.1:8000`) + React/TypeScript/Vite (`127.0.0.1:5173`) architecture.
- Deterministic 64×64 tile world generator (`SeededRNG` + 2D fBm noise) with SHA-256 world fingerprinting.
- Five biomes (`water`, `plains`, `forest`, `desert`, `mountain`) and 8 biome-weighted natural resources (`fish`, `grain`, `clay`, `timber`, `forage`, `stone`, `minerals`, `ore`).
- Simulation clock (`1 tick = 1 day`, 90 days/season, 360 days/year) with pause, resume, `+1` step, and `1x`/`2x`/`5x`/`10x` speeds streamed via WebSocket.
- SQLite persistence (`data/prometheus.db`, WAL mode) with create, save, load, list, and confirmed delete.
- High-DPI HTML Canvas viewport with pan, zoom, tile selection, grid/node toggles, and 4 telemetry overlays (`Biomes`, `Resources`, `Elevation`, `Moisture`).

### Version 0.2 — Climate, Seasons & Ecological Dynamics *(Next Planned)*
**Objective**: Transform the static planetary substrate into a dynamic living biosphere.
- Seasonal temperature and moisture oscillation across `Spring`, `Summer`, `Autumn`, and `Winter`.
- Tile-level resource depletion, seasonal yield multipliers, and deterministic ecological regeneration.
- Dynamic thermal/aridity map overlays and historical environmental telemetry charts.

### Version 0.3 — Spark of Life (Autonomous Citizens)
**Objective**: Introduce the first autonomous digital inhabitants driven by deterministic utility-based AI.
- Citizen entity model with biological needs (`hunger`, `thirst`, `rest`, `shelter`, `health`) and stable personality traits (`curiosity`, `sociability`, `diligence`, `caution`, `ambition`).
- Spatial pathfinding, foraging, water-seeking, resting, and survival loops operating on the 64×64 tile grid.
- Real-time citizen Canvas layer and individual Citizen Inspector panel (needs, traits, current action utility scores, memory trace).

### Version 0.4 — Generations, Relationships & Skills
**Objective**: Enable demographic continuity, social bonds, and emergent specialization.
- Lifecycle stages (infancy, youth, adulthood, elderhood), natural mortality, courtship, reproduction, and heritable/environmental trait variation.
- Family trees and interpersonal affinity graphs (kinship, friendship, mentorship, rivalry).
- Practice-driven skill progression (`foraging`, `woodcutting`, `mining`, `crafting`, `building`, `farming`, `healing`, `research`) and emergent professions.

### Version 0.5 — Settlements & Material Infrastructure
**Objective**: Observe nomadic bands coalesce into durable settlements.
- Emergent settlement founding driven by resource density, freshwater proximity, and social cohesion.
- Constructible structures: shelters, granaries/depots, hearths, workshops, farms, wells, and inter-tile paths/roads.
- Settlement boundaries, population telemetry, housing capacity, and shared storage ledgers.

### Version 0.6 — Economics & Trade
**Objective**: Emergent production chains, scarcity pricing, and inter-settlement commerce.
- Local surplus/shortage valuation, barter exchange, and emergent proto-currencies.
- Craft goods and tool tiers feeding back into labor productivity.
- Trade routes, merchant caravans, and economic telemetry overlays on the Canvas.

### Version 0.7 — Governance, Technology & Culture
**Objective**: Institutional emergence, cumulative knowledge, and shared identity.
- Emergent governance models (band consensus, elder council, chieftaincy, republic, autocracy) shaped by settlement size, crises, and leadership traits.
- Non-scripted Technology Tree unlocked through citizen curiosity, profession practice, resource availability, and knowledge diffusion across settlements.
- Cultural norms, naming traditions, rituals, and emergent belief systems responding to planetary conditions.

### Version 0.8 — Diplomacy, Conflict & Environmental Disasters
**Objective**: Macro-scale historical inflection points and full chronicle observability.
- Inter-settlement diplomacy (trade pacts, alliances, territorial disputes, border skirmishes, peace treaties).
- Deterministic environmental disasters (droughts, blizzards, wildfires, floods, blights, earthquakes) testing civilization resilience.
- Full searchable Historical Chronicle with causality links, era timelines, and filterable event feeds.

### Version 0.9 — Optional Intervention & Local LLM Narration
**Objective**: Advanced observer capabilities while maintaining strict 100% local, offline compliance.
- Opt-in Observer Intervention Mode (gentle environmental or demographic nudges, explicitly stamped as `[INTERVENTION]` in historical logs).
- Optional local **Ollama** integration for offline historical chronicle synthesis and era summaries (strictly disabled unless user runs a local Ollama server; zero cloud fallback).

### Version 1.0 — Prometheus Release
**Objective**: Long-horizon stability, scaling, and archival completeness.
- Multi-century determinism & performance benchmarks (profiling tick throughput at scale).
- Configurable larger world dimensions (`64×64`, `128×128`, `256×256`).
- Exportable offline historical reports, world archive snapshots, and deterministic replay verification.


---

## Version 0.5 Milestone Status Update (2026-12-16)
- **V0.5 Kingdoms: The Birth of Nations (`v0.5.0`)**: Completed, personally tested and approved, verified (`52/52` backend tests, `7/7` frontend tests, live browser QA, `100`–`2,500` scaling & `1y`–`100y` multi-seed benchmarks), migrated non-destructively to SQLite Schema v5, backed up (`prometheus_v0.5.0_release_20261217T011112Z.db`), and committed/tagged locally as **`v0.5.0`**.
- **Implemented Scope**: Organic 5-tier settlements & ruins, permanent residence & autonomous nomads, 11 functional buildings with audited conservation accounting (`ResourceLedger`), opposite-hemisphere seasonal agriculture, bounded Wells & Granaries, mortal leadership & succession across 5 governance forms, non-combat polities & 4 territorial influence layers, 6 autonomous non-combat guild types, Learning Hall multi-student mentorship & Knowledge Archives, rebalanced `S/SS/SSS` skill thresholds (`4k`/`11k`/`30k`) with v0.4 historical peak preservation, and the Civic Observation Terminal UI.


## Version 0.6 Milestone Status Update (2026-12-17)
- **V0.6 Prosperity: The Age of Commerce (`v0.6.0`)**: Completed, personally tested and approved, verified (`64/64` backend tests, `8/8` frontend tests, live `1280×800` browser QA with `0` console errors / `0` failed requests, `100`–`2,500` scaling & `1y`/`5y`/`10y`/`25y` multi-seed economic benchmarks; dedicated `50y`/`100y` economic runs tracked as open item `KI-022`), migrated non-destructively to SQLite Schema v6 (`prometheus_pre_v6_from_v5_20261217T013943Z.db`), backed up for release (`prometheus_v0.6.0_release_20261217T023451Z.db`, `19,128,320` bytes, `PRAGMA integrity_check = ok`), preserving all three saved worlds with zero accounting anomalies, and committed/tagged locally as **`v0.6.0`**.
- **Implemented Scope**: Resource-conserving crafting (`13` commodities, `23` recipes, `17` item templates, plant-based `woven_cloth`, zero leather), 3 new production buildings (`Market Square`, `Smeltery`, `Blacksmith Forge`), regional quarry/mine prospecting, integer `Copper/Silver/Gold` coinage (`EconomicLedger` exact conservation), distinct lawful issuance vs. trade-based acceptance, permanent barter, bounded `[0.35×, 3.20×]` scarcity pricing, emergency ration shielding, physical tile-by-tile trade caravans & trade agreements, `Common`–`Epic` justified equipment with provenance & durability, expanded professions/guilds (`21` skills, `18` classes, `18` titles, `8` guild types), atomic idempotent inheritance with persistent `UnclaimedEstateData`, `Econ` dock tab, local SVG `ItemIcon`, and `Trade` Canvas overlay.


## Version 0.7 Milestone Status Update (2026-12-17)
- **V0.7 Arcana: The Awakening of Magic (`v0.7.0`)**: Completed, personally tested and approved, verified (`74/74` backend tests, `9/9` frontend Vitest tests, `tsc --noEmit`, `vite build`, offline zero-external-URL audit, live `1280×800` browser QA with `0` console errors / `0` failed requests, `100`–`2,500` scaling, `NAT-25Y`/`FAN-50Y-S2`/`FAN-100Y-S1` long-horizon runs, and single-seed isolated `v0.6.0` `KI-022` horizon check), migrated non-destructively to SQLite Schema v7 (`prometheus_pre_v7_from_v6_20261217T041023Z.db`), backed up for release (`prometheus_v0.7.0_release_20261217T050055Z.db`, `19,128,320` bytes, `PRAGMA integrity_check = ok`), preserving all three saved worlds with zero accounting anomalies, and committed/tagged locally as **`v0.7.0`**.
- **Implemented Scope**: Consumable per-tile `mana_reserve` (`O(D)` regen) & `mana_fatigue` conservation, strict `Natural Civilization` vs. `High Fantasy–Isekai` theme separation, `10` elemental disciplines, `5` Spell Complexity Tiers (`I–V`), `20` grounded non-combat spells, organic regional awakening & local-only spell spread, `7` non-combat enchantments (`max 1/item`) with permanent provenance, earned `Legendary`/`Mythic` promotion separated from mundane `cultural_significance` heirlooms, `8` achievement-gated Unique Skills, `10` Scientific + `6` Arcane/Magitech technologies with trade-caravan diffusion & preserved collapse history, `5` Early Magitech systems enforcing strict dormancy & zero self-recharge, `Arcana` Observation Terminal tab, live-reserve `Mana` overlay, expanded Soul Status Window, and `8` new notification categories.

## Version 0.7.1 Stabilization Status Update & Recorded Version 0.8 Design Decisions (2026-12-17)
- **V0.7.1 Stabilization (`v0.7.1`)**: Completed, personally tested and approved, verified across `81/81` backend tests, `9/9` frontend tests, live `1280×800` browser QA (`7/7` checks, `0/50` failed requests), isolated 5y & 25y `Aethelgard` Year 21 replays (`445 → 470` living, `5,885` caravans with `0` merchant caravan deaths, `425` active buildings, `104/104` farms, `0` anomalies), and multi-seed 50y/100y horizons (confirming organic emergence of `10/10` Scientific + `6/6` Arcane techs, enchanted items, `6` Unique Skills, and `5` Magitech devices over 100y; long-horizon magical awakening rates monitored under `KI-023` without altering current balance). Backed up (`prometheus_v0.7.1_release_20261217T062753Z.db` & `prometheus_v0.7.1_with_reborn_20261217T062830Z.db`), cloned separate Year 21 recovery branch **`Aethelgard — Reborn`** (`d86190d8-0bdb-4832-b36f-0b30582f3b71`, `445` living, paused at Tick `7200`), and committed/tagged locally as **`v0.7.1`**.
- **Recorded Version 0.8 — Legends Approved Design Preferences (For Future Development Only; Not Yet Started)**:
  - **The Celestial Labyrinth** begins as an original **5-floor** procedural dungeon.
  - **Diplomacy & Conflict** focuses on alliances, pacts, trade treaties, negotiation, and limited defensive conflicts (full siege warfare and large-scale wars deferred).
  - **World Initialization**: New worlds may initialize wildlife/monster/dungeon ecosystems automatically; existing worlds require explicit observer confirmation before initializing ecosystems.
  - **Theme Separation**: `Natural Civilization` worlds support ordinary wildlife, hunting, leather, and non-magical disputes only—never supernatural monsters, magical dungeons, or battle magic.
## Version 0.8 Legends Milestone Status Update (2026-12-17)
- **V0.8 Legends: The Age of Adventurers (`v0.8.0`)**: Completed across Phases A–E plus pre-release stabilization Fixes #1 & #2, personally tested and approved, verified across **`99/99` backend `pytest` tests** (including 5 dedicated Fix 1/Fix 2 regression tests), **`10/10` frontend `vitest` tests**, `tsc --noEmit`, offline `vite build` (`1.32s`), live `1280×800` browser QA (`10/10` checks including `KI-025` fixes), direct apples-to-apples scaling vs. `v0.7.1` (`100`–`2,500` citizens), isolated 25y `Aethelgard — Reborn` Control (bit-for-bit `v0.7.1` parity: `470` living, `+60` births, `35` deaths) & Legends Opt-In (`480` living, `+67` births, `32` deaths including `3` organic combat fatalities, `0` in-party starvation across `812` parties, `40` completed quests, **Floors 1–3 permanently cleared**, `3` Guardians defeated, `currency_diff = 0`, `quest_escrow_diff = 0`), and multi-seed 50y/100y horizons (`NAT-50Y` `124` living, `FAN-50Y-S2` `122` living, `FAN-100Y-S1` `97` living — `0` in-party starvation/dehydration deaths across all `4,683` parties and `225` simulated years).
- **Release Packaging & Data Protection**: Created integrity-verified WAL-safe release backup `data/backups/prometheus_v0.8.0_release_20261217T142323Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), preserved all 5 saved worlds untouched (`Aethelgard — Reborn` paused at Tick `7200` with `ecosystems_initialized = 0`), retained `KI-023`, `KI-027`, and `KI-029` (future expedition-recovery quest mechanic) for ongoing monitoring/future scope, and committed/tagged locally as **`v0.8.0`** preserving all eight previous recovery checkpoints (`v0.1.0`–`v0.7.1`). Version 0.9 has not been started.


## Version 0.9 Otherworld Milestone Status Update (2026-12-17)
- **V0.9 Otherworld: Beyond the Veil (`v0.9.0`)**: Completed across Phases A–E plus post-audit species-lifespan and authorized-summoning cap-guard fixes, personally tested and approved, verified across **`109/109` backend `pytest` tests**, **`10/10` frontend `vitest` tests**, `tsc --noEmit`, offline `vite build` (`1.28s`, `0` external URLs), live `1280×800` browser QA (`7/7` checks, `0` console errors, `0/50` failed requests), apples-to-apples scaling vs. `v0.8.0` (`100`–`2,500` citizens), isolated 25y `Aethelgard — Reborn` Control (exact `v0.7.1`/`v0.8.0` parity) & Legends+Otherworld Opt-In (`483` living, `1` Reincarnated + `2` Transmigrated, Floors 1–3 / `3` Guardians cleared), `NAT-50Y` (`0` magic/monsters/Labyrinth/Otherworlders), `FAN-50Y-S2` (`123` living, `3` Transmigrated with `1` organic combat death confirming zero plot armor), and `FAN-100Y-S1` (`117` living, `0` cap/cooldown violations, `0` in-party deaths across `1,818` parties, `0` caravan deaths across `1,576` caravans, `currency_diff = 0`, `quest_escrow_diff = 0`, `100%` narrator & Ollama state independence).
- **Implemented Scope & Data Protection**: Rare organic `summoned`, `reincarnated`, and `transmigrated` Otherworlders (`10` backgrounds, `6` subtle Veil traits, species-appropriate `natural_lifespan_years`, exact `min(6, max(2, living // 120))` cap enforced across all channels, **Otherworlder Registry**), expanded Prometheus System Soul Dossier & cross-generational **Follow Bloodline**, strict **Observe Only** default + 5 bounded confirmed audited interventions (`observer_interventions`, `ResourceLedger` audit fields), resolved **`KI-029`** physical **Expedition Recovery Quests**, 8-category earned-only **Hall of Legends** (`All` vs. `Pure Organic Only`), and 100% offline deterministic **Chronicle Narrator** with optional disabled-by-default loopback-only read-only local Ollama adapter. Created verified WAL-safe release backup `data/backups/prometheus_v0.9.0_release_20261217T175918Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), preserved all 5 saved worlds untouched (`Aethelgard — Reborn` paused at Tick `7200` with `ecosystems_initialized = 0`, `otherworld_enabled = 0`, `observer_mode = "observe_only"`), retained `KI-023` and `KI-027` under observation, and committed/tagged locally as **`v0.9.0`** preserving all nine previous checkpoints (`v0.1.0`–`v0.8.0`). Version 1.0 has not been started.


## Version 1.0 Worlds Without End Status Update (`v1.0.0`, 2026-12-17)
- **V1.0 Worlds Without End (`v1.0.0` — Finalized & Tagged `v1.0.0`)**: Completed across all six approved phases (A–F), personally tested and approved, verified across **`118/118` backend `pytest` tests**, **`10/10` frontend `vitest` tests**, `tsc --noEmit`, offline `vite build` (`0` external URLs), live standalone `http://127.0.0.1:8000` `1280×800` browser QA (`0` console errors, `0` failed requests, `KI-015` resolved), `launcher.py` startup/duplicate/shutdown verification, `64×64` bit-for-bit control parity (`Aethelgard — Reborn` 25y: `445 → 470` living, `51,300c`, `0` drift), `64×64` multi-seed `25y`/`50y`/`100y` horizons, populated `128×128` 10y (`73.5 ms/t`, `195 MB` RSS), and populated `256×256` 2y (`194.1 ms/t`, `523.5 MB` RSS).
- **Implemented Scope & Final Release Packaging**: Configurable `64×64` / `128×128` / confirmed `256×256` worlds, `10×–15×` smaller `/tiles-packed` payloads, chunked `64×64` `Rich Map` / `Classic` cartographic Canvas with zoom LOD and floating Jump/Search bar, atomic world rename/clone, named checkpoints with automatic pre-rollback backups, backup manager, timeline comparison, validated `.promworld.zip` world snapshot archives, Historical Observatory with SVG trend charts, full SQLite event search & offline `.md`/`.html`/`.json` exports, standalone zero-Node.js Windows launcher (`launcher.py` + `START_PROMETHEUS.bat` + `DiagnosticsModal.tsx`), and beginner-friendly `RELEASE_GUIDE.md`. Created verified release backup `data/backups/prometheus_v1.0.0_release_20261217T194922Z.db` (`33,558,528` bytes, `PRAGMA integrity_check = ok`, `0` FK violations), preserved all 5 saved worlds untouched (`Aethelgard — Reborn` paused at Tick `7200`, `eco=0, ow=0, observe_only`), retained `KI-023`, `KI-027`, and `KI-031` as documented monitoring/limitation items, and committed/tagged locally as **`v1.0.0`** preserving all ten previous checkpoints (`v0.1.0`–`v0.9.0`).
