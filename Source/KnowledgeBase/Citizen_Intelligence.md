# Project Prometheus — Citizen Intelligence

**Document Scope**: Data-driven species registry, RPG attributes/aptitudes/affinities, utility-based autonomous decision-making, biological needs, personality traits, bounded memory, aging, and mortality.  
**Implementation Status**: **v0.4 Bloodlines Implemented** (`species_registry.json`, `skills_registry.json`, `classes_registry.json`, `titles_registry.json`, `spatial.py`, `bloodlines.py`, `progression.py`, `citizens.py`); settlements, guilds, crafting, and active magic remain reserved for **v0.5–v0.7**.

---

## 0. Implemented v0.3 Species Registry & RPG Foundations

- **Data-Driven Species (`backend/app/simulation/data/species_registry.json`)**: Human (80y), Elf (800y), Dwarf (350y), Beastfolk (120y), Dragonkin (600y), Demon (1,000y) — each with ±15% individual lifespan variation, balanced physical/mana/climate tendencies, original phonetic naming tables, and zero morality or intelligence penalties.
- **RPG Foundations**: All First Generation founders (`generation = 1`) begin at **Level 1**, `0/100 XP`, `Unawakened` / `Wanderer` with **8 Base Attributes** (`STR`, `DEX`, `VIT`, `INT`, `AGI`, `WIS`, `CHA`, `LUK`), **6 Individual Aptitudes** (`physical`, `magical`, `crafting`, `learning`, `social`, `survival`), and **10 Latent Elemental Affinities** (`fire`, `water`, `earth`, `wind`, `lightning`, `ice`, `nature`, `light`, `shadow`, `arcane`).
- **Autonomous Actions Implemented (13 in v0.4)**: `idle`, `explore`, `move`, `gather_food`, `eat`, `find_water`, `drink`, `rest`, `seek_safer_terrain`, `socialize`, `care_for_child`, `teach`, `learn` — using deterministic 64-bit `FastRNG.mix(base_seed, tick, citizen_int_id)` for save/load equivalence, `SpatialIndex` O(1) proximity search, bounded local perception (`radius 4–6`), anti-loop backtracking penalties, and plain-English `decision_reason` traces.
- **v0.4 Bloodlines & Progression**: Species-specific 5 life stages (`Human/Beastfolk 18y`, `Dwarf 38y`, `Dragonkin 50y`, `Elf 65y`, `Demon 75y` adulthood), 7D relationships (`familiarity`, `trust`, `friendship`, `respect`, `affection`, `rivalry`, `family_bond`), close-relative blocking (parents, children, siblings, half-siblings, grandparents, aunts/uncles, first cousins), same-species organic reproduction (`240–360` tick gestation), deterministic genetic inheritance (zero learned-knowledge inheritance), escalating XP/leveling (`100 * L^1.65`, attribute cap `30`), 9 skills ranked `F`–`SSS`, 7 starter classes (`Wanderer`, `Forager`, `Gatherer`, `Pathfinder`, `Survivalist`, `Scholar`, `Mentor`), mentorship knowledge transfer capped below the mentor, and verified achievement titles.

---

## 1. Design Mandate

Autonomous citizens in Project Prometheus are **not** driven by external LLM APIs or scripted state machines. Every citizen makes independent, deterministic decisions locally using a **Utility-Based AI architecture** backed by isolated `SeededRNG` streams.

Core objectives:
- **Legible Causality**: Observers can click any citizen and inspect *why* they chose an action (exact need pressures, trait modifiers, and utility scores).
- **Zero Cloud Cost & High Throughput**: Pure Python/NumPy-free arithmetic scales cleanly to hundreds or thousands of citizens at `10x` simulation speed on a standard Windows PC.
- **Strict Determinism**: Citizens are processed in deterministic ID order using a dedicated `citizens` PRNG stream so identical seeds replay identical lives.

---

## 2. Biological Needs (v0.3)

Each citizen maintains five normalized survival/well-being meters in `[0.0, 1.0]` (`1.0` = fully satisfied, `0.0` = critical deprivation):

| Need | Decay Driver | Satisfaction Mechanism | Critical Consequence |
| :--- | :--- | :--- | :--- |
| **Hunger** | Daily metabolic tick + labor exertion | Consuming `forage`, `fish`, `grain`, or prepared food | Starvation health drain below `0.15` |
| **Thirst** | Daily tick amplified by high tile `temperature` | Drinking at adjacent `water` tiles or settlement wells | Rapid dehydration drain below `0.15` |
| **Rest** | Active movement, gathering, building | Sleeping at shelter or camp tile | Severe action efficiency penalty |
| **Shelter** | Exposure amplified by `Winter` cold or extreme heat | Resting inside built shelter or warm hearth radius | Hypothermia/heat stress health drain |
| **Health** | Starvation, dehydration, exposure, aging, conflict | Rest, nutrition, medicinal herbs / healer care | Death when `health <= 0.0` |

---

## 3. Personality Traits (v0.3)

Assigned at birth via heritable midpoint inheritance from parents plus bounded deterministic mutation (`[0.0, 1.0]`):

- **Curiosity**: Weights exploration of unseen tiles, experimentation, and technological discovery chance.
- **Sociability**: Weights grouping near other citizens, relationship formation, trade, and settlement cohesion.
- **Diligence**: Weights sustained resource harvesting, crafting, building, and surplus stockpiling.
- **Caution**: Weights risk aversion, early food hoarding before winter, avoiding conflict, and retreating when injured.
- **Ambition**: Weights leadership bids, settlement founding, status-seeking, and political activism.

---

## 4. Utility-Based Decision Loop (v0.3)

On each decision tick, a citizen evaluates all currently feasible candidate actions $A = \{a_1, a_2, \dots, a_n\}$ (e.g., `forage_here`, `move_to_water`, `harvest_timber`, `rest`, `socialize`, `build_shelter`, `craft_tool`, `explore`, `trade`, `research`).

Each candidate action computes a deterministic scalar utility score:

$$U(a) = \left( \sum_{k} w_{k}(a) \cdot \text{Urgency}(\text{need}_k) + \text{TraitBias}(a) + \text{SkillBonus}(a) \right) \cdot \text{DistanceDecay}(d) \cdot \text{SafetyFactor}(a)$$

Where:
- **Non-Linear Urgency Curve**: $\text{Urgency}(n) = (1 - n)^2$ ensures urgent survival deficits (hunger/thirst near zero) smoothly dominate secondary pursuits like socializing or research without brittle hardcoded `if/else` cliffs.
- **Hysteresis / Commitment Bonus**: The citizen's currently active action receives a small persistence bonus (`+0.08`) to prevent erratic tick-to-tick oscillation between near-tied actions.
- **Deterministic Tie-Breaking**: Near-equal top actions resolve via the citizen's deterministic PRNG micro-jitter (`<= 0.02`) rather than arbitrary iteration order.

---

## 5. Spatial Perception & Memory (v0.3–v0.4)

Citizens do **not** possess omniscient knowledge of the 64×64 world:
- **Perception Radius**: Citizens observe tiles within a local vision radius (e.g., 4–6 tiles, modulated by terrain elevation and forest density).
- **Resource Memory**: Fixed-size spatial memory cache storing last-seen coordinates of freshwater, rich `grain`/`timber`/`ore` deposits, shelters, and hazards.
- **Social Memory**: Directed relationship map storing `affinity` (`-1.0` to `+1.0`), `trust` (`0.0` to `1.0`), `kinship` tag (`parent`, `child`, `sibling`, `partner`), and last-interaction tick.

---

## 6. Aging, Reproduction & Lifecycles (v0.4)

Aligned with the v0.1 calendar (`360 ticks = 1 year`):
- **Life Stages**:
  - `Infancy / Childhood` (Years 0–12): Dependent on parents/settlement food sharing; acquires early observational traits.
  - `Youth` (Years 13–17): Apprentice labor, rapid skill learning, high curiosity.
  - `Adulthood` (Years 18–54): Full productivity, courtship, reproduction, leadership, and discovery.
  - `Elderhood` (Years 55+): Declining physical stamina offset by high accumulated skill and mentorship/council influence; rising age-based mortality probability.
- **Courtship & Reproduction**: Emerges organically when two compatible adult citizens with high mutual affinity, adequate nutrition (`hunger > 0.65`), and shelter stability interact.

---

## 7. Skills & Emergent Professions (v0.4)

Citizens are never assigned hardcoded classes. Professions emerge from practice:
- **Core Skills (`0.0`–`100.0`)**: `foraging`, `fishing`, `farming`, `woodcutting`, `mining`, `building`, `crafting`, `trading`, `healing`, `scholarship`.
- **Learning-by-Doing**: Performing an action increments its corresponding skill logarithmically (fast early gains, slow mastery) and raises yield efficiency.
- **Emergent Profession Label**: The Observation Terminal dynamically classifies a citizen's displayed profession (e.g., *Woodcutter*, *Miner*, *Farmer*, *Artisan*, *Scholar*) based on their dominant skill and recent 30-day labor history.


---

## Version 0.5 Autonomous Intelligence & Progression Updates (`v0.5.0`)
- **10 New Grounded Actions**: Added `gather_timber`, `gather_stone`, `gather_clay`, `build`, `maintain`, `farm_work`, `deposit_reserves`, `migrate`, `guild_work`, and `govern` to the deterministic utility engine alongside existing survival, social, and mentorship actions.
- **Balanced Civic vs. Social Pacing**: Civic chores (`farm_work`, `govern`, `guild_work`) use periodic shifts while settled neighborhoods (`Family Home`, `Communal Hall`) grant hearth social bonuses and rotating neighbor + partner interaction targeting, preventing workaholic reproductive deadlocks.
- **Emergent Autonomy**: Citizens derive an individual `nomadic_preference` from curiosity, caution, and ambition; strong nomads (`>= 0.72`) remain nomadic unless drawn by family/partner. Emergent occupations (`Farmer`, `Builder`, `Woodworker`, `Stone Gatherer`, `Caregiver`, `Educator`, `Administrator`, `Scout`, `Coordinator`, etc.) arise from demonstrated skills & roles, never species.
- **Rebalanced High-Rank Skill Curve**: Raised thresholds to `S: 4,000 XP`, `SS: 11,000 XP`, `SSS: 30,000 XP` with steeper dampening above Rank `A`, while preserving all v0.4 earned XP and `historical_highest_rank` records. Confirmed `0` Mythic (`SSS`) skills even after 100 simulated years.


---

## Version 0.7 Citizen Intelligence Update — Arcana, Spells, Research & Unique Skills
- **Five New Periodic Autonomous Actions**: `cast_spell`, `meditate_mana`, `study_magic`, `enchant_item` (strictly `high_fantasy_isekai` awakened citizens only), and `research_tech` (settled adolescents/adults/elders in BOTH `natural_civilization` and `high_fantasy_isekai` worlds). All run on balanced staggered shifts (`% 4` to `% 8`) so survival, farming, crafting, and social life are never starved.
- **Organic Awakening & Zero Species Favoritism**: Evaluated every `30` ticks from latent affinity, magical & learning aptitudes, ambient mana, curiosity, and local `Learning Hall` / `Arcane Academy` / `Arcane Guild` presence, recording an explicit `awakening_reason` for every awakened soul.
- **Spell Selection, Fatigue & Anti-Exploit**: Awakened casters score known spells by genuine immediate need (cold/heat exposure, thirst, farm irrigation, bounded `+14 HP` healing, granary rime, crystal charging, etc.), respect cooldowns and `mana_fatigue < 0.85`, and receive **zero XP** on miscasts to prevent grinding exploits.
- **Achievement-Gated Unique Skills**: `8` original Unique Skills (`Leyline Sensitivity`, `Archivist's Insight`, `Soulforger's Touch`, `Lifebinder's Grace`, `Earthshaper's Harmony`, `Verdant Sovereign`, `Aether Weaver`, `Arcane Architect`) granted strictly via documented rare accomplishments with real implemented simulation effects.
