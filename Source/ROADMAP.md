# Project Prometheus — Development Roadmap (Revised High Fantasy–Isekai Direction)

> *We do not create civilizations. We create the conditions from which civilizations emerge. Every legend begins with a single soul.*

Project Prometheus is developed incrementally in versioned milestones. Each milestone is planned, implemented, tested, documented, and approved before advancing.

## V0.1 Genesis — World Creation *(Completed & Tagged `v0.1.0`)*
- Deterministic 64×64 procedural world, 5 biomes, 8 resources, simulation clock, local SQLite persistence, and science-fiction observation terminal.

## V0.2 Evolution — Climate & Ecology *(Completed & Tagged `v0.2.0`)*
- Opposite Northern/Southern hemisphere seasons, stable equatorial climate, elevation cooling, Temperature & Aridity overlays, renewable regeneration vs. non-renewable stability, consistent pre-migration backups, and seasonal + periodic autosaving.

## V0.3 Awakening — The First Souls *(Completed & Tagged `v0.3.0`)*
- Configurable World Themes (`High Fantasy–Isekai` default & `Natural Civilization`)
- Data-driven Species Registry (Human, Elf, Dwarf, Beastfolk, Dragonkin, Demon)
- Deterministic Awakening interface, Level 1 founders, 8 RPG attributes, 6 aptitudes, 10 latent elemental affinities
- Utility-based autonomous AI (9 survival actions, local awareness, memory, decision explanations)
- Bounded freshwater model (saltwater ocean vs. lakes, springs, oases), aging, and permanent mortality
- Regional mana field, Mana & Population Density overlays, Citizen Directory, Follow Soul, and SAO-inspired Soul Status Window
- Modular Prometheus System Core & non-destructive SQLite Schema v3 migration preserving `Prometheus Prime`

## V0.4 Bloodlines — Generations, Families, Relationships, Skills & Level Progression *(Completed & Tagged `v0.4.0`)*
- Phase A performance optimizations (`SpatialIndex`, `FastRNG`, active vs. archived separation, pre-indexed ecology/freshwater, dirty-only SQLite saves, paginated directories, batched Canvas rendering, live `ms/tick` telemetry & safe hardware pacing)
- Advanced playback speeds (`25x`, `50x`, `100x`, `MAX`) and **Chronicle Mode** historical fast-forward (`1y`, `10y`, `50y`, `100y`, custom) with cancellation & Chronicle Summary reports
- Species-specific 5 life stages (`Infancy`, `Childhood`, `Adolescence`, `Adulthood`, `Elderhood`), 7-dimensional interpersonal relationships, close-relative reproduction blocking, partnerships, families, gestation, parental care, and interactive SVG Family Trees
- Deterministic genetic inheritance (attributes, aptitudes, elemental affinities, lifespan tendencies; zero learned-knowledge inheritance)
- Anti-exploit XP & bounded leveling, data-driven `F`–`SSS` skill proficiency registry, organic Class Awakening (7 starter classes), Mentorship knowledge transfer, achievement Titles (`First Generation` backfilled onto all existing Gen 1 founders), and SAO-inspired Prometheus System Notifications

## V0.5 Kingdoms — Settlements, Agriculture, Governance, Territories & Guilds *(Completed & Tagged `v0.5.0`)*
- Organic settlement formation (`Encampment`, `Hamlet`, `Village`, `Town`, `City`), natural decline, abandonment to historical ruins, permanent residency, voluntary joining, autonomous nomads, and family co-migration
- Data-driven 11 functional buildings (`buildings_registry.json`), real material/labor construction, Basic Workshop `-25%` effort/wear bonus, seasonal wear & repair, and strict audited `ResourceLedger` conservation accounting
- Opposite-hemisphere seasonal agriculture (seed grain cost, climate growth, frost withering), bounded moisture-dependent Wells, Granary `-65%` spoilage reduction, and vulnerable-first shortage rationing
- Emergent mortal leadership & succession (`Informal`, `Elders' Council`, `Clan Council`, `Elected`, `Hereditary`), non-combat polities (`Independent Settlement`, `Clan Territory`, `Confederation`, `City-State`, `Kingdom`), political Capital designation, and 4 distinct territorial influence layers (`resource_use`, `community`, `political`, `overlap`)
- Autonomous non-combat guilds (6 types), Learning Hall multi-student mentorship & Settlement Knowledge Archives, rebalanced `S/SS/SSS` skill thresholds (`4k`/`11k`/`30k`) with v0.4 `historical_highest_rank` preservation, Civic Observation Terminal UI, and Schema v5 migration

## V0.6 Prosperity — Economy, Crafting, Equipment & Artifacts *(Completed & Tagged `v0.6.0`)*
- Resource-conserving crafting (`13` commodities, `23` recipes, `17` item templates; plant-based `Woven Cloth`, zero animal leather), 3 new production buildings (`Market Square`, `Smeltery`, `Blacksmith Forge`), regional quarry/mine prospecting, slow `Preserved Rations` spoilage, and bounded `Herbal Salve` healing
- Canonical integer `Copper / Silver / Gold` currency (`100c = 1s`, `100s = 1g`), strict `EconomicLedger` conservation, distinct lawful currency issuance vs. trade-based acceptance, permanent barter, bounded scarcity pricing (`0.35×`–`3.20×`), and emergency food/water reserve shielding
- Strictly physical tile-by-tile trade caravans (`CaravanData`), persistent `TradeRouteData` & formal agreements, expanded professions (`21` skills, `18` classes, `18` titles, `Merchant Guild` & `Artisan Guild` treasuries)
- Persistent Equipment (`7` slots, durability wear/repair, full provenance, justified `Common`–`Epic` rarity, `v0.8 Combat` tags), atomic idempotent inheritance with persistent `UnclaimedEstateData`, Schema v6 migration, `Econ` inspector tab, and `Trade` Canvas overlay

## V0.7 Arcana — Magic Discovery, Unique Skills, Technology & Magitech *(Completed & Tagged `v0.7.0`)*
- **Mana Dynamics & Conservation**: Separate permanent ambient `mana_concentration` from consumable per-tile `mana_reserve` (`O(D)` depleted-tile regeneration), strictly conserved `meditate_mana` transfers, `mana_fatigue` build-up/decay & hard casting limit, and explicit mana ledger accounting.
- **Strict World-Theme Separation**: `Natural Civilization` worlds discover all 10 non-magical Scientific technologies independently while keeping all supernatural magic, spells, enchantments, Arcane Academies/Guilds, and Magitech strictly disabled; `High Fantasy–Isekai` worlds may pursue science, magic, or both.
- **10 Elemental Disciplines & 20 Practical Non-Combat Spells**: Separate Spell Complexity Tiers I–V from `F–SSS` proficiency ranks, organic regional magical awakening (`~15–35%` adult balancing target over 10–25y, zero species exclusion), local-only spell transmission (settlement archives & co-located mentors), failure risk with zero-XP miscast anti-exploit, and genuine non-combat effects across all 20 spells (offensive battle magic reserved for v0.8).
- **Enchanting, Earned Artifacts & Unique Skills**: 7 functional non-combat enchantments (`max 1/item`), real material + personal/tile mana cost, permanent provenance, earned `Legendary` & `Mythic` promotion (`Divine` reserved) clearly separated from non-magical `cultural_significance` heirlooms, and 8 achievement-gated `Unique Skills`.
- **10 Scientific + 6 Arcane/Magitech Technologies & 5 Early Magitech Systems**: Organic settlement research projects grounded in real materials/buildings/skills (never time-gated), local trade-caravan diffusion, knowledge loss on collapse with permanent `HistoricalDiscoveryRecord` logs, and 5 powered Magitech systems (`Mana Crystal`, `Mana Lamps`, `Mana-Assisted Irrigation`, `Arcane Furnace`, `Enchanted Preservation Vault`) enforcing strict dormancy on charge depletion and zero self-recharge.
- **Schema v7 & Arcana Observation Terminal**: Non-destructive Schema v7 migration preserving all 3 saved worlds with zero auto-granted magic/tech, new `Arcana` inspector tab, upgraded live-reserve `Mana` Canvas overlay, expanded Soul Status Window, 8 new notification categories, and expanded Chronicle reports.

## V0.7.1 Stabilization — Civilization Stability Fixes *(Completed & Tagged `v0.7.1`)*
- Route-aware caravan provisioning, destination resupply, en-route freshwater & rest, safe emergency survival aborts, and full cargo/copper conservation.
- Elapsed-time seasonal building wear (`0.032`/90 ticks) and non-deadlocking affordable maintenance prioritization.
- Atomic SQLite deletion of retired/collapsed `farm_plots`, duplicate guards, and non-destructive load-time reconciliation preserving historical settlement data.
- Widowhood clearing (`family_bond = "widowed"` preserved), distinct household branching for new marriages, and modest voluntary isolation consolidation.

## V0.8 Legends — Monsters, Dungeons, Bosses, Dynamic Quests & Conflicts *(Completed & Tagged `v0.8.0`)*
- **Wildlife & Fantasy Monster Ecology**: `7` natural wildlife species (both themes) and `8` original fantasy monsters (`High Fantasy–Isekai` only) with bounded carrying capacities, `>= 5`-tile settlement buffers, and real `tile.mana_reserve` upkeep.
- **Deterministic Combat & `Common`–`Divine` Artifacts**: Active weapon/shield/armor combat, offensive spells, combat enchantments (`max 1/item`), grounded leather & monster-part crafting, bounded injuries, survival-first retreat, and strict **Divine** ascension requiring an equipped Mythic masterwork artifact with a recorded meaningful combat contribution during a Floor 5 Sovereign or Ancient Ley Guardian defeat.
- **Adventurer Guilds, Physical Parties, Stabilized Logistics & Expedition Estate Conservation**: Voluntary registration (`F–SSS`), organic retirement/mentorship, `10` condition-driven quest types with 100% upfront copper escrow conservation, terrain/distance-aware round-trip provisioning (refusing under-provisioned/over-capacity routes), resource-conserving en-route foraging, returning emergency disband, stateless bounded coastal BFS, and SQLite-persisted `UnclaimedEstateData` (`materials_json`) preservation on total party wipes (with future expedition-recovery quests documented as `KI-029` for v0.9+).
- **The Celestial Labyrinth**: Original 5-floor procedural dungeon (*The Verdant Threshold*, *The Hollow Depths*, *The Forsaken Sanctum*, *The Astral Rift*, *The Sovereign's Gate*) with organic discovery, persistent room mapping, finite caches, and permanent non-respawning Floor Guardians.
- **Diplomacy, Disasters & Legends Terminal UI**: Pairwise inter-polity treaties/disputes/limited skirmishes, `5` traceable regional disasters, `Legends` inspector dock (6 sub-tabs), `Threat` Canvas overlay, opt-in Ecosystem gate for migrated worlds, and `KI-025` `1280×800` responsive fixes.

## V0.9 Otherworld — Beyond the Veil, Hall of Legends, Observer Console & Local Narration *(Completed & Tagged `v0.9.0`)*
- Rare organic `summoned`, `reincarnated`, and `transmigrated` Otherworlders (`10` backgrounds, `6` bounded Veil traits, zero plot armor) strictly in opted-in/new `High Fantasy–Isekai` worlds, with an inspectable **Otherworlder Registry**.
- Expanded Prometheus System Soul Dossier & cross-generational **Follow Bloodline** living-heir tracking.
- Strictly **Observe Only** by default with opt-in, confirmed, immutably audited bounded Observer Interventions (`summon_otherworlder`, `grant_blessing`, `sanctuary_ward`, `mana_disturbance`, `resource_grant`) and `KI-029` physical **Expedition Recovery Quests**.
- Inspectable 8-category earned-only **Hall of Legends** with `All` vs. `Pure Organic Only` filtering and full artifact provenance.
- 100% offline deterministic **Chronicle Narrator** with SHA-256 fact hashes and optional, disabled-by-default, loopback-only, read-only local Ollama polishing.

## V1.0 Worlds Without End — Standalone Scalable Simulation Application *(Completed & Tagged `v1.0.0`)*
- **Configurable World Scale (`64×64`, `128×128`, `256×256`)**: Legacy-compatible `64×64` hashes, continental noise scaling (`1.35×`/`1.85×`), area-scaled fauna carrying capacities & trade distances, measured hardware guidance, and explicit `256×256` confirmation gate.
- **Large-World Performance & Packed Tiles**: `10×–15×` smaller columnar `/api/worlds/active/tiles-packed` payloads, staggered large-world climate/ecology sweeps (`64×64` bit-for-bit preserved), live Windows RSS RAM & recommended speed telemetry, and Schema v10 composite indexes.
- **Chunked Cartographic Canvas & Zoom LOD**: `64×64`-tile offscreen chunks with viewport frustum culling, purely visual `Rich Map` / `Classic` toggle (coastlines, bathymetry, elevation hillshading, micro-geography, styled trade roads, perimeter territory borders), 3-tier zoom LOD, floating Map Jump/Search HUD, and `KI-015` non-passive wheel fix.
- **World Management, Checkpoints, Backups, Comparisons & `.promworld.zip` Archives**: Atomic rename & FK-verified cloning (fresh unique `world_id`), named manual checkpoints with automatic pre-rollback backups, backup integrity manager, side-by-side timeline comparison, and SHA-256/schema/integrity/zip-slip-validated portable world snapshot archives.
- **Historical Observatory & Offline Exports**: Multi-series SVG Population & Climate charts, full SQLite event archive search, civilization analytics, and 100% offline `.md`/`.html`/`.json` report exports.
- **Standalone Windows Desktop Experience**: FastAPI serving pre-built `frontend/dist` directly on `http://127.0.0.1:8000` via `launcher.py` + `START_PROMETHEUS.bat` with zero runtime Node.js/AI/internet dependency, safe port-conflict handling, graceful autosave shutdown, and System Diagnostics.

## V1.1 Sovereign Worlds *(Completed & Tagged `v1.1.0`)*
- **3D World Map** and a rebalanced map workspace.
- **Player City Building**: found and manage cities, place buildings, assign villagers, and grow through the city ranks.
- **Walls, Towers & Armies**: draw walls, build gates, watchtowers and barracks, command armies of residents, face optional raids, hunt monsters and capture cities.
- **Rival kingdoms**: realms that fortify, raise armies and go to war by themselves, against each other and the player.
- **Goals & Guided Start**: four goals to play for and a seven-step guide for new players.
- **Day, Night, Weather & World Sounds**, **Follow a Person**, **Cavalry & Ships**, and a **Map Quality** setting for slower computers.
