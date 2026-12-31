# Project Prometheus — Simulation Design Document

## 1. Design Philosophy

Project Prometheus models a world as a **deterministic dynamical system**. In Version 0.1 (Genesis), the simulation establishes the physical environment and temporal backbone from which autonomous life and civilization will later emerge.

## 2. Deterministic Randomness Architecture

To guarantee that identical seeds generate identical worlds across sessions, machines, and future feature additions:

1. **Seed Normalization**: User-provided seeds are stored as trimmed UTF-8 strings (e.g., `"PROMETHEUS-001"` or `"42"`). Empty seed requests generate a clean alphanumeric seed on the backend before world creation and display it transparently to the observer.
2. **Domain-Separated Sub-Streams**: `SeededRNG.derive(stream_name)` computes `int.from_bytes(SHA-256(f"{master_seed}::{stream_name}"), "big")` to instantiate isolated `random.Random` instances for:
   - `elevation`
   - `moisture`
   - `temperature`
   - `resources`
3. **Canonical Rounding & Fingerprinting**: Elevation, moisture, and temperature are quantized to 4 decimal places (`round(val, 4)`) prior to hashing and storage, preventing subtle floating-point drift. A canonical SHA-256 `world_hash` is calculated over all 4,096 tiles in row-major `(y, x)` order.

## 3. Procedural 64×64 World Generation

### 3.1 Multi-Octave 2D Fractal Noise
Each continuous field uses a pure-Python 2D gradient/value noise generator with quintic smoothstep interpolation ($6t^5 - 15t^4 + 10t^3$) and fractal Brownian motion (fBm) summation across 4 octaves (`persistence = 0.5`, `lacunarity = 2.0`).

- **Elevation** (`[0.0, 1.0]`): Combined base continental noise (`frequency = 3.2`) + detail ridge noise, gently modulated by a subtle radial island/oceanic framing curve so worlds feature recognizable coastlines, seas, and continental interiors while avoiding unnatural square cutoffs.
- **Moisture** (`[0.0, 1.0]`): Independent 4-octave fBm field (`frequency = 3.6`), normalized to `[0.0, 1.0]`.
- **Temperature** (`[0.0, 1.0]`): Combines a latitude gradient (warmer near the equatorial centerline `y = 32`, cooler toward the northern and southern poles `y = 0, 63`), elevation lapse cooling (`-0.32 * elevation`), and subtle regional noise.

### 3.2 Biome Classification Rules

To keep planetary geography rich and recognizable across arbitrary seeds, terrain fields are normalized via percentile/min-max scaling before biome assignment:

| Biome | Primary Condition | Ecological Role (v0.2+) |
| :--- | :--- | :--- |
| `water` | `elevation < 0.34` | Oceans, lakes, fishing, maritime barriers & trade |
| `mountain` | `elevation >= 0.76` | Mineral/ore deposits, natural borders, cold barriers |
| `desert` | `elevation >= 0.34` and `elevation < 0.76` and `moisture < 0.33` and `temperature >= 0.45` | Harsh arid frontier, scarce stone & minerals |
| `forest` | `elevation >= 0.34` and `elevation < 0.76` and `moisture >= 0.56` | Abundant timber & forage, shelter building |
| `plains` | All remaining land tiles | Fertile open grassland, grain & early settlements |

### 3.3 Natural Resource Distribution

Each tile's primary resource (`resource_type`) and yield (`resource_amount`, integer `0–100`) are rolled deterministically from the `resources` sub-stream using biome-specific probability tables:

| Biome | Resource Distribution | Abundance Range |
| :--- | :--- | :--- |
| `water` | `fish` (42%), `none` (58%) | 20 – 85 |
| `plains` | `grain` (48%), `clay` (14%), `none` (38%) | 25 – 95 |
| `forest` | `timber` (58%), `forage` (20%), `none` (22%) | 30 – 100 |
| `desert` | `stone` (18%), `minerals` (14%), `none` (68%) | 15 – 75 |
| `mountain` | `stone` (42%), `ore` (34%), `none` (24%) | 35 – 100 |

## 4. Simulation Clock & Temporal Cadence

- **Atomic Unit**: `1 tick = 1 simulated day`.
- **Calendar Decomposition**:
  - `days_per_season = 90`
  - `seasons = ["Spring", "Summer", "Autumn", "Winter"]`
  - `days_per_year = 360`
  - Given `tick >= 0`:
    - `year = (tick // 360) + 1`
    - `day_of_year = tick % 360`
    - `season = seasons[day_of_year // 90]`
    - `day = (day_of_year % 90) + 1`
- **Speed Presets**: `1x` (1 tick/sec), `2x` (2 ticks/sec), `5x` (5 ticks/sec), `10x` (10 ticks/sec).
- **Deterministic Stepping**: Calling `step()` advances `tick` by exactly `+1` regardless of pause state, enabling repeatable regression tests and frame-by-frame observation.

## 5. Climate, Hemisphere Seasons & Ecological Dynamics (v0.2 Implemented)

- **Opposite Hemisphere Seasons**: Northern (`y < 32`) and Southern (`y >= 32`) hemispheres run opposite seasons (`Spring ↔ Autumn`, `Summer ↔ Winter`) using a 45-day-lagged sinusoidal solar phase (`sin(2π * (day_of_year - 45) / 360)`).
- **Equatorial Stability & Elevation Cooling**: Seasonal swing scales by `abs(signed_latitude) ** 1.15`, keeping equatorial temperatures steady year-round while preserving local elevation lapse cooling and terrain differences. All climate metrics (`temperature`, `moisture`, `aridity`, `fertility`) are strictly clamped to `[0.0, 1.0]`.
- **Permanent Biomes vs. Temporary Seasonal Conditions**: Permanent `biome` never changes; each tile computes a live `seasonal_condition` (`freezing`, `frost`, `arid`, `arid_heat`, `lush`, `temperate`, `marine`, `marine_ice`).
- **Renewable Regeneration & Future Consumption Hooks**:
  - `fish`, `grain`, `timber`, and `forage` regenerate deterministically (`ecology_tick_<tick>` `SeededRNG` stream) toward environmentally modulated seasonal carrying capacities (`0 <= resource_amount <= max_resource_amount`).
  - `stone`, `ore`, `minerals`, and `clay` are non-renewable on ordinary simulation timescales.
  - Internal `consume_tile_resource()` and `SimulationEngine.consume_resource()` hooks enforce non-negative depletion bounds in preparation for v0.3 autonomous citizens.

## 6. Awakening, Species, Mana, Freshwater & Autonomous Souls (v0.3.0 Implemented)

- **Data-Driven Species Registry (`species_registry.json`)**: Six original species (`Human` 80y, `Elf` 800y, `Dwarf` 350y, `Beastfolk` 120y, `Dragonkin` 600y, `Demon` 1,000y) with ±15% individual lifespan variation and zero morality/intelligence/profession stereotyping.
- **Mana & Freshwater**: Reproducible 2D fBm `mana_concentration` field; border flood-fill classifying undrinkable `saltwater` oceans vs. drinkable inland `lake` bodies, plus deterministic terrain `spring` (`22%` moist land) and rare desert `oasis` (`7%`) sources with seasonal recharge. Original `world_hash` stays immutable alongside a separate versioned `simulation_hash`.
- **Utility AI & Survival (Retained Balance)**: Nine autonomous actions (`idle`, `explore`, `move`, `gather_food`, `eat`, `find_water`, `drink`, `rest`, `seek_safer_terrain`) using stateless tick-and-soul-indexed `SeededRNG` streams for save/load equivalence, bounded local perception (`radius 4–6`), anti-loop safeguards, and genuine mortality (`starvation`, `dehydration`, `exposure`, `old_age`). Measured temperate 1-year survival (`94%–98%` across 3 seeds) is retained as approved balancing with zero artificial mortality overrides. Current v0.3.0 limit: **`500` citizens per world**.

## 7. Bloodlines, Life Stages, Relationships, Inheritance & RPG Progression (v0.4 Implemented)

- **Phase A Optimization & Hardware Pacing**:
  - `SpatialIndex` (`spatial.py`) replaces O(N²) pairwise scans with O(1) 2D tile bucket neighborhood lookups; `FastRNG` (SplitMix64) replaces per-citizen Mersenne Twister allocation while preserving `SeededRNG` for immutable terrain genesis (`world_hash`).
  - Living citizens are stepped in ascending ID order while deceased citizens remain archived in `_deceased_citizens` / SQLite for full historical & genealogical preservation.
  - Pre-indexed renewable/freshwater tile lists, precomputed latitude seasonal curves, lazy `simulation_hash` (`prometheus-v0.4-sim`), dirty-only SQLite autosaving, and live `avg_tick_ms` telemetry with transparent speed stepdown (`>100 ms/tick`) and safe pausing (`>450 ms/tick`) — never culling souls or artificially blocking births.
- **Species-Specific 5 Life Stages & Maturation (`species_registry.json`)**:
  - `Infancy`, `Childhood`, `Adolescence`, `Adulthood`, `Elderhood` configured per species (`Human 18y`, `Beastfolk 18y`, `Dwarf 38y`, `Dragonkin 50y`, `Elf 65y`, `Demon 75y` adulthood; `240–360` tick gestations; longer cooldowns for long-lived species; same-species default with `compatible_species` hook for future hybrids).
- **7-Dimensional Relationships & Close-Relative Safeguards (`bloodlines.py`)**:
  - `familiarity`, `trust`, `friendship`, `respect`, `affection`, `rivalry`, and `family_bond` emerge from spatial proximity and individual personality compatibility.
  - Romantic partnerships and conception are strictly restricted to mature eligible adults, and 2-generation ancestor intersection blocks parents, children, siblings, half-siblings, grandparents, aunts/uncles, nieces/nephews, and first cousins.
- **Genetic Inheritance**:
  - Deterministic parental blend plus bounded individual mutations for 8 attributes, 6 aptitudes, 10 latent elemental affinities, and natural lifespan tendencies.
  - Children NEVER inherit XP, levels, learned skills, classes, titles, morality, or political beliefs.
- **Anti-Exploit RPG Progression & Mentorship (`progression.py`, `skills_registry.json`, `classes_registry.json`, `titles_registry.json`)**:
  - Escalating level thresholds (`100 * L^1.65`), diminishing XP returns with level, bounded attribute growth (+1 every 2 levels capped at `30`), and 1-in-3 tick deterministic gathering XP cadence prevent trivial grinding and long-lived power inflation.
  - 9 grounded skills ranked `F` (Novice) through `SSS` (Mythic), 7 starter classes (`Wanderer`, `Forager`, `Gatherer`, `Pathfinder`, `Survivalist`, `Scholar`, `Mentor`) awakened strictly from earned skills/level, mentorship knowledge transfer capped strictly below the mentor's proficiency, verified achievement titles, and consolidated SAO-inspired Prometheus System Notifications.

## 8. Future Milestone Extension Hooks (Post-v0.4)

- **v0.5+ Kingdoms / Prosperity / Arcana / Legends / Otherworld**: Settlements, parties/guilds, economy/crafting/equipment, magic discovery & Magitech, dungeons/quests, and optional local Ollama narration.


---

## Version 0.5 Simulation Design — Kingdoms: The Birth of Nations

### Organic Settlement Founding & Lifecycle
- **Founding Criteria**: At least `4` cooperative unsettled living souls (with `>= 1` established family or partnership), sustained local presence (`>= 3` recent positions within radius `5` at `tick >= 20`), nearby food and drinkable freshwater, spacing (`7` Manhattan tiles preferred; `>= 4` allowed in rich fertile corridors with `>= 6` souls; zero overlap), and real timber commitment (`8` timber deducted cleanly from founder inventories or adjacent timber tiles) to initiate a `Temporary Shelter` construction site.
- **5-Tier Progression**: Advancing from `Encampment` → `Hamlet` → `Village` → `Town` → `City` requires BOTH resident population AND completed infrastructure (e.g., Homes, Storehouse, Granary, Well, Farms, Communal/Learning/Guild/Administrative Halls, Basic Workshop). Empty settlements become preserved `abandoned` ruins after `30` zero-population ticks, retaining founding records and history.
- **Residency, Autonomy & Migration**: Every citizen holds an emergent `nomadic_preference` derived from independent traits (`curiosity`, `1 - caution`, `ambition`). Strong nomads (`>= 0.72`) remain nomadic unless drawn by a partner or family. Under sustained overcrowding, shortages, or low legitimacy, families migrate together keeping dependent children connected to caregivers.

### Resource Conservation, Agriculture & Construction
- **Zero-Duplication Accounting (`ResourceLedger`)**: Every unit deposited, withdrawn, spent on seeds (`2` food per planting), spent on construction/maintenance, harvested from tiles/farms, drawn from wells, or spoiled is strictly tracked in integer transfers.
- **Seasonal Agriculture**: Respects opposite Northern/Southern hemisphere seasons (and equatorial year-round moisture windows). Crops wither under freezing winter cold or arid drought without water. Granaries reduce storage spoilage by ~`65%`. Wells draw bounded groundwater proportional to base/live moisture and dry up completely during `arid_heat`.
- **Shortage Priority**: When settlement food or water falls below emergency resident buffers, withdrawals prioritize infants, children, expecting mothers, and critically starving/dehydrated residents before healthy adults.

### Governance, Polities, Territories, Guilds & Rebalanced Skills
- **Mortal Leadership**: Leaders emerge from genuine neighbor respect, trust, bonds, CHA/WIS, level, and Administration/Social skill—never species. Leaders age, die, depart, or lose mandate on low legitimacy (`< 28%`), triggering transparent succession logged in `leadership_history`.
- **Non-Combat Polities & Territories**: Isolated cities become `City-States` rather than auto-becoming `Kingdoms`. Multi-settlement polities (`Clan Territory`, `Confederation`, `Kingdom`) form peacefully through inter-settlement trust/kinship and Administrative Halls, with `is_capital` designated politically. Four territorial layers are rendered distinctly: `resource_use`, `community`, `political`, and contested/shared `overlap` (leaving uninhabited lands as neutral frontier).
- **Skill Rank Rebalance**: High-rank thresholds raised to `S: 4,000 XP`, `SS: 11,000 XP`, `SSS: 30,000 XP` with steeper dampening above Rank `A`. Migrated v0.4 skills preserve their earned XP and original `historical_highest_rank` (displayed transparently in the Soul Status Window).
- **Social vs. Civic Pacing**: Civic chores (`farm_work`, `build`, `govern`, `guild_work`) use periodic shifts and hearth social bonuses with rotating neighbor + partner targeting so settled communities maintain healthy social and generational life alongside infrastructure work.


---

## Version 0.6 Simulation Mechanics — Prosperity: The Age of Commerce

### Crafting, Textiles & Conservation
- All 23 recipes consume exact real inputs from personal bags and settlement reserves, recording inputs, outputs, and production waste in `EconomicLedger` (`ResourceLedger`).
- **Food vs. Textile Tradeoff**: `Woven Cloth` derives strictly from renewable plant fibers (`3 food -> 2 woven_cloth`, `1` waste), competing organically with food storage while shielding emergency communal food floors (`max(14, pop * 2)`). Animal leather, hides, and wool remain reserved for v0.8 wildlife.
- **Preservation & Herbalism**: `Preserved Rations` reduce spoilage by ~85% relative to raw food (still subject to slow bounded spoilage, never infinite). `Herbal Salve` restores bounded `+18 HP` (clamped to `max_health`) with a `15`-tick cooldown.
- **Regional Deposit Prospecting**: Settled miners/quarriers use O(1)-cached settlement lookups of real unexhausted `stone`, `ore`, `clay`, and `minerals` deposits within `14` tiles, trekking physically to mine mountain veins and returning materials to communal reserves.

### Currency, Markets, Physical Caravans & Atomic Inheritance
- **Integer Copper Standard**: `100 Copper = 1 Silver`, `100 Silver = 1 Gold` (`10,000c`). Total copper across citizens, households, settlements, guilds, active caravans, and unclaimed estates strictly equals `currency_minted - currency_retired`.
- **Issuance vs. Acceptance**: Lawful coinage issuance requires a completed `Market Square`, completed `Smeltery`, active legitimate leader (`legitimacy >= 0.40`), `>= 5` residents, and real mined `ore`/`minerals` within seasonal cap (`15c/resident/season`). Non-minting settlements may adopt and circulate regional currency via physical trade or polity membership without building a `Smeltery`.
- **Physical Trade**: Merchants physically load conserved cargo and travel rations, walk tile-by-tile across terrain (zero teleportation), settle coin or barter exchanges on arrival, and establish persistent `TradeRouteData` upgrading to formal trade agreements after `>= 3` trips.
- **Atomic Inheritance**: On citizen death, `settle_inheritance()` executes once (`inheritance_settled = True`) transferring exact integer copper, items (marked `is_heirloom = True`), and owned workshops down the priority chain: Partner → Living Children → Parents/Siblings → Home Settlement / Guild escheat → persistent `UnclaimedEstateData` (zero silent asset deletion).


---

## Version 0.7 Simulation Mechanics — Arcana: The Awakening of Magic

### Mana Conservation, Fatigue & Theme Separation
- **Consumable Ambient Reserves**: Each tile retains its deterministic permanent `mana_concentration` while tracking a live consumable `mana_reserve` (`0.0 <= mana_reserve <= max_mana_reserve`). Meditation (`meditate_mana`) and awakened passive recovery draw real mana from `tile.mana_reserve`; depleted tiles regenerate in `O(D)` time proportional to `mana_concentration`.
- **Magical Fatigue & Anti-Exploit**: Every cast adds complexity-scaled `mana_fatigue`; casting is blocked at `>= 0.85` fatigue. Miscasts spend `40%` mana, add fatigue, set cooldown, and award **zero XP**, preventing trivial grinding.
- **Strict World-Theme Separation**: `Natural Civilization` worlds execute the full 10-technology Scientific research system while keeping awakening, spells, enchantments, Arcane Academies, Arcane Guilds, and Magitech strictly disabled (`0` supernatural events).

### Awakening, 20 Non-Combat Spells, Enchanting, Unique Skills & Early Magitech
- **Organic Awakening**: Evaluated every `30` ticks for adolescents/adults/elders from elemental affinity, magical & learning aptitudes, local ambient mana, curiosity, and local `Learning Hall` / `Arcane Academy` / `Arcane Guild` presence — zero species exclusion or forced quotas.
- **Local-Only Knowledge Spread**: Spells are learned strictly via personal experimentation, local settlement `spell_archive`, or a co-located mentor within `2` tiles; technologies and archived spells diffuse across settlements exclusively via physical trade caravans. Settlement abandonment can mark knowledge lost (`currently_preserved = False`) while keeping permanent `HistoricalDiscoveryRecord` logs.
- **Single-Enchantment Cap & Cultural vs. Magical Rarity**: Items hold at most `1` active enchantment (`7` functional non-combat enchantments consuming real materials, personal MP, and tile MP). Earned `Legendary` & `Mythic` promotions require exceptional quality, enchantment, and master craft/Unique Skill (`Divine` reserved). Ordinary multi-generation family heirlooms gain `cherished_heirloom` / `historic_relic` `cultural_significance` without receiving supernatural rarity.
- **Five Early Magitech Systems**: `Mana Crystal` charging (`1` mineral + `18` personal MP + `12` tile MP → `+25` charge; strict `5.0` thermal loss) powers `Mana Lamps`, `Mana-Assisted Irrigation` (requires real local water), `Arcane Furnace`, and `Enchanted Preservation Vault` (spoilage never `0%`). Devices transition immediately to `dormant` when settlement crystal charge runs dry and can never recharge themselves.

---

## Version 0.7.1 Stabilization Rules (`v0.7.1`)
- **Caravan Survival & Logistics**: Travel rations scale with route distance/terrain and require full round-trip reserves if the destination lacks exportable supplies/freshwater; routes exceeding merchant carrying capacity or origin exportable stock (above emergency floors) are refused. En route, merchants drink/refill at accessible freshwater tiles, rest when `fatigue < 0.28` or `stamina < 20%`, and abort safely back to survival AI when `thirst < 0.30` (0 water), `hunger < 0.28` (0 food), or `health < 50%`, conserving `100%` of cargo and copper on abort and death without guaranteeing survival.
- **Elapsed-Time Building Decay & Maintenance**: Seasonal wear (`BUILDING_WEAR_PER_SEASON = 0.032` per 90-tick season, scaled by `elapsed_ticks / 90.0` × climate × workshop/masonry mitigation) depends solely on elapsed simulation ticks. Residents prioritize damaged/critical affordable repairs (`condition < 0.72`) without overriding critical survival needs or deadlocking on one missing material.
- **Farm & Widowhood Consistency**: Retired/collapsed/abandoned farm plots are deleted from both memory and SQLite while retaining settlement history; spouse death clears active `partner_id` and records `family_bond = "widowed"` preserving full genealogy; new adult marriages form distinct household branches; isolated `<= 2`-resident settlements receive modest voluntary consolidation migration pressure while preserving nomadic autonomy.

---

## Version 0.8 Legends Simulation Design (`v0.8.0`)
- **Theme-Separated Fauna & Monster Ecology**: Both themes simulate bounded natural wildlife (`7` species, max `42` groups) feeding gently on surplus forage/prey and supplying conserved meat and `raw_hide` → `leather`. `High Fantasy–Isekai` worlds additionally simulate `8` original overworld fantasy monsters (max `22`, `>= 5`-tile settlement buffer) drawing real upkeep from `tile.mana_reserve` via `ManaSystem.draw_tile_mana`. `Natural Civilization` worlds strictly maintain `0` monsters, `0` combat magic, `0` magical dungeons, and `0` Leyline Mana Surges.
- **Deterministic Combat & Meaningful-Contribution Divine Gate**: Encounters resolve deterministically from attributes, combat/lore skills, active equipment (`weapon`/`shield`/`armor`), enchantments (`max 1/item`), and combat spells (`10` offensive/tactical spells, excluded from non-combat auto-cast). Survival-first tactical retreat triggers below `40%` HP or `15%` stamina; heavy hits inflict bounded injuries healed via `recover_injury`. An already-`Mythic`, enchanted, masterwork (`Q>=85`) item ascends to **Divine** rarity ONLY when **actively equipped AND recording a meaningful combat contribution** (`>= 15%` damage dealt, `>= 15%` incoming damage mitigated, or `>= 2` decisive spells) during a verified victory over The Sovereign's Gate (Floor 5) Guardian or an Ancient Ley Guardian.
- **Adventurers, Physical Parties, Stabilized Logistics & Expedition Estate Conservation**: Citizens voluntarily register (`F–SSS` separate rank) while retaining families, homes, and organic retirement/mentorship (`veteran_mentor`). Quests emerge from real local conditions (`10` types) with `100%` upfront escrowed copper refunded automatically on expiry/retreat. Physical `2–5` member parties enforce terrain- and distance-aware round-trip provisioning (refusing unsafe over-capacity or emergency-floor dispatches without silent clamping), conserved en-route food foraging & freshwater refilling, personal backpack fallback, critical-survival rest overrides, emergency disbanding across all phases (including `returning`) with immediate return to citizen survival AI, and stateless bounded coastal BFS pathfinding (eliminating shoreline loops and trapped parties). On a total party wipe, `100%` of remaining `loot_copper`, `loot_materials`, and unused provisions are preserved inside an auditable, SQLite-persisted `UnclaimedEstateData` (`est-party-<party_id>`, `materials_json`) at exact `(x, y)` fall coordinates with idempotent single-pass personal inheritance and zero double escrow refunds.
- **The Celestial Labyrinth, Diplomacy & Disasters**: Five named floors (*The Verdant Threshold*, *The Hollow Depths*, *The Forsaken Sanctum*, *The Astral Rift*, *The Sovereign's Gate*) start undiscovered until located physically by a scout, persist explored rooms and finite caches, never respawn defeated Floor Guardians, and replenish minor creatures slowly only after `>= 180` dormant ticks using real tile mana. Pairwise diplomacy (`neutral` through `alliance` / `defensive_skirmish`) evolves from real trade volume and border proximity; `5` regional disasters trigger from traceable climate/mana extremes.


---

## Version 0.9.0 Simulation Design — Otherworld: Beyond the Veil

### Otherworlder Mechanics & Theme Isolation
- **Strict Theme Separation**: `Natural Civilization` worlds strictly prohibit Otherworlders (`otherworld_enabled = False`), supernatural interventions, and Veil arrivals (`0` Otherworlders verified across 50-year `NAT-50Y`).
- **Rarity, Cooldowns & Caps**: Newly created `High Fantasy–Isekai` worlds default `otherworld_enabled = True` (configurable toggle); migrated worlds remain `False` until explicit confirmation. Organic arrivals check every `180` ticks (`360`-tick cooldown, `2%` reincarnation chance on High Fantasy births, `12%` convergence roll when below the concurrent living cap **`min(6, max(2, living // 120))`**). The same `min(6, max(2, living // 120))` cap is enforced across organic external arrivals, reincarnated births, and authorized observer summoning (`summon_otherworlder`); population shrinkage never culls existing Otherworlders, while blocking further additions until `living_otherworlders < cap`.
- **Zero Plot Armor**: All Otherworlders start at Level 1 (or newborn infant for reincarnated souls) with species-appropriate `natural_lifespan_years`, bounded aptitude nudges, and one subtle trait (`+6%`–`+10%`), face full hunger/thirst/exposure/combat mortality (confirmed post-fix in `FAN-50Y-S2` where Dwarf transmigrant `Noris`, partner `Stonarur` with `1` native child, fell organically in combat at tick `6883`), and integrate freely into families, settlements, guilds, and bloodlines.

### Observer Mode Purity & `KI-029` Conservation
- **Observe Only Default**: Every world defaults to `observer_mode = "observe_only"`. Unlocking `intervention_enabled` requires explicit confirmation. Every intervention requires explicit confirmation, obeys hard numeric caps (e.g., `1–150` capacity-clamped resources, `±20` clamped tile mana, `15–60t` blessings, `30–120t` Sanctuary Wards), stamps `observer_influenced = True` on affected citizens, logs `[INTERVENTION]` events, and updates `ResourceLedger` audit totals.
- **`KI-029` Expedition Recovery**: Settlements within `16` tiles of an unclaimed fallen-expedition estate (`est-party-*`) may post `expedition_recovery` quests; provisioned parties physically travel to the exact death tile, claim the estate atomically (`status = "claimed"`), and transfer `100%` of preserved copper and materials with `currency_diff = 0` and `quest_escrow_diff = 0`.


---

## Version 1.0 Simulation Design Notes — World Scale, Continuity & Archive Semantics

- **Legacy Parity on `64×64`**: Every `64×64` simulation rule, RNG sub-stream, noise frequency (`1.0×`), fauna carrying capacity (`42` wildlife groups / `22` overworld monsters), trade range (`28` tiles), and per-tick climate/ecology evaluation remains **100% identical** to `v0.9.0`.
- **Continental Scaling (`128×128` & `256×256`)**:
  - Terrain noise frequencies scale cleanly (`1.35×` on `128×128`, `1.85×` on `256×256`) so larger planets generate realistic multi-continent archipelagos and mountain chains instead of stretched micro-blobs.
  - Wildlife/monster carrying capacities scale with `min(2.5, sqrt(area / 4096))` (`2.0×` on `128×128`, `2.5×` on `256×256`), and inter-settlement trade distance scales gently (`28 → 45 → 74` tiles) while still enforcing all v0.7.1/v0.8 caravan & party round-trip provisioning, carrying capacity, and emergency-floor rules.
  - On worlds larger than `4,096` tiles, smooth sinusoidal climate updates run every 5 ticks (and on season boundaries) and renewable tile regeneration staggers across 5 deterministic deterministic tile stripes per tick, maintaining exact determinism without artificial population caps or citizen deletion.
- **Visual-Only Cartographic Relief**: Switching between `Rich Map` (coastal bathymetry, elevation hillshading, micro-geography, perimeter territory borders, styled trade roads) and `Classic` is strictly client-side rendering and never modifies any authoritative tile, citizen, or `simulation_hash`.
- **World Snapshot Archives vs. Deterministic Seed Replays**: Portable `.promworld.zip` archives are **complete state snapshots** preserving exact citizens, bloodlines, settlements, artifacts, provenance, chronicles, and events at the exported tick. A **deterministic seed replay** instead regenerates a planet from Tick 0 using its original seed, size, theme, and initial founder settings. Both are clearly distinguished in the manifest (`archive_type = "world_snapshot"`, `replay_note`) and UI.

---

## Version 1.1 Simulation Design Notes — Player City Building

- **Same rules for player and residents**: ordered buildings use the registry costs, suitable terrain and resident labour. Materials are paid when the foundation is laid. Cancelling a site returns everything; demolishing a finished building returns half; free buildings return nothing.
- **Reach**: cities build within 4 tiles (Encampment, Hamlet), 5 (Village), 6 (Town) or 7 (City) of the centre, with at most 8 open sites.
- **Jobs**: assigned villagers prefer their job, but hunger, thirst and exhaustion still come first. Unassigned villagers decide for themselves.
- **Ranks**: `SettlementSystem.tier_gaps` is the single source for the seasonal review and the goal shown to the player.
- **Parity**: with no city orders, simulation hashes match the previous version tick for tick.

## Version 1.1 Simulation Design Notes — Walls, Towers & Armies

- **Walls**: may stand two tiles further out than other buildings, wear slowly, and do not count as buildings for city rank or the limit on open sites. The city's own people pass freely. Residents repair them, but not a section that is under attack.
- **Paths of enemies**: raiders and besiegers take the cheapest route, where a wall section costs a detour that grows with its strength and condition. They use a gap when it is near enough, then a gate, then wood, then stone.
- **Soldiers**: up to 3 armies per city and 40 soldiers per army; two adults always stay home. Attack and defence come from each person's own combat profile, multiplied by unit type. Being near the city's own walls or towers softens blows and helps archers.
- **Supplies**: armies leave with up to 8 food and 12 water each, never more than half the city's stock, and forage on the way, further afield when they halt or besiege a city. They turn back when starving or below 30% health.
- **Raids**: at least 90 ticks after being allowed or after the last raid, then a 40% chance every 30 ticks. Size is `3 + residents / 6 + raids already faced`. Raiders flee below 30% of their number, drop what they stole, and leave after four days of plunder.
- **Sieges**: progress depends on relative strength. Defending residents fight back at half strength, and losses among them are bounded to a sixth of the city. Nothing happens when the attackers are far too weak.

## Version 1.1 Simulation Design Notes — Rival Kingdoms

- **Order of building**: barracks, one watchtower, a palisade ring four tiles out with gates where roads pass (from 12 residents), then more watchtowers. Cities keep 16 timber for homes and farms and build nothing when food is short.
- **Soldiers**: 20% (cautious) or 35% (bold) of the able adults. A starving city sends its guard home.
- **War**: a realm attacks only when its rested armies outweigh the target's guards, militia and towers by 1.3 (cautious) or 0.95 (bold), the target is within 22 tiles and a route exists. Allies and pact partners are never attacked. After peace, the same pair waits 240 ticks and each realm rests 90.
- **Peace**: a realm refuses while it besieges the player, or during the first 90 ticks of a war it believes it is winning.
- **Losing**: a captured city joins the winner and its former army disbands. A realm that dissolves without conquest stays with the player under a new name.

## Version 1.1 Simulation Design Notes — Goals & Leagues

- **Goals**: *grow* asks for two ranks above the current one, *raids* for 5 beaten raids, *survive* for 1,800 days with bold rivals (other days do not count), *unite* for 10 cities, or all of them in smaller worlds.
- **Leagues** (bold only): at most once every 360 days, and only while the player is at peace, two to five realms within 32 tiles agree on the largest city they can take together. Each army leaves in time to arrive on the same day, at least ten days after the announcement.
- **Treaties**: trade and non-aggression pacts keep a realm out of leagues for two years, alliances for three. Joining one ends the treaty.
- **Shared sieges**: the strength of all armies in front of a city counts together, and its militia's blows are divided among them.

## Version 1.1 Simulation Design Notes — Cavalry & Ships

- **Horsemen** cost 12 food and 8 timber and need a stable. Attack 1.5, defence 1.2. They hit archers up to 40% harder, spearmen hit them up to 45% harder, and they fight at 60% in sieges and at 50% at sea.
- **Harbours** need a shore with at least six tiles of water around. Going by land costs a sailing army twice as much in planning, so it takes ship when that is a real short cut.
- **Going aboard** counts as three days of detour. Soldiers released at sea are put ashore on the nearest land. Raiders never sail.
- **Rivals** build a stable and, on the coast, a harbour once 16 people live in the city and its walls stand. They keep one band of up to eight riders beside the main army.
- **Parity**: worlds without stables and harbours simulate exactly as before.
