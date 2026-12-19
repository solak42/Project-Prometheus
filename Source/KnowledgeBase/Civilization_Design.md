# Project Prometheus — Civilization Design

**Document Scope**: Bottom-up emergence of settlements, infrastructure, governance, politics, culture, belief systems, diplomacy, conflict, and historical chronicles.  
**Implementation Status**: Design Specification — Scheduled across **v0.5 (Settlements)**, **v0.7 (Governance & Culture)**, and **v0.8 (Diplomacy & Conflict)**. *Foundation event log table (`world_events`) is implemented in v0.1.*

---

## 1. Bottom-Up Emergence Hierarchy

Civilization in Project Prometheus is strictly an emergent macroscopic property of microscopic citizen interactions on the 64×64 planetary substrate:

```text
Terrain & Resources (v0.1)
  └── Seasonal Carrying Capacity (v0.2)
        └── Surviving Autonomous Citizens (v0.3)
              └── Families, Kinship & Specialized Labor (v0.4)
                    └── Settlements & Shared Infrastructure (v0.5)
                          └── Trade Networks & Surplus Wealth (v0.6)
                                └── Governance, Laws, Culture & Technology (v0.7)
                                      └── Diplomacy, Alliances, Wars & History (v0.8)
```

---

## 2. Settlements & Infrastructure (v0.5)

### Emergent Founding Conditions
A settlement is never spawned by fiat. One forms automatically when:
- A threshold cluster of citizens (e.g., `>= 6` individuals with positive average affinity) co-locate around a resource-rich region (typically adjacent to `water` and `plains`/`forest` tiles) for a sustained period (`>= 30 ticks`), and
- At least one durable shelter or shared hearth/depot is constructed.

### Settlement Tiers & Infrastructure
Settlements expand organically across neighboring tiles as population and stockpiles grow:
- **Camp** (6–15 citizens): Lean-to shelters, communal fire hearth, basic food cache.
- **Village** (16–50 citizens): Timber/clay houses, granary, well, tilled grain fields, dirt paths connecting work tiles.
- **Town** (51–150 citizens): Masonry structures (`stone`), specialized workshops (`ore` smelting, toolmaking), market square, paved roads, watchposts.
- **City** (151+ citizens): Multi-tile districts, archive/academy halls, fortifications, regional capital status.

---

## 3. Governance & Political Evolution (v0.7)

Governance emerges to resolve coordination problems (food allocation, infrastructure labor, dispute mediation, defense):

| Polity Form | Typical Emergence Conditions | Decision Dynamics |
| :--- | :--- | :--- |
| **Band Consensus** | Small camps (`< 18` citizens), high kinship | Informal collective norms; minimal overhead |
| **Elder Council** | Stable villages with respected high-skill elders | Conservative policies, strong food hoarding, high stability |
| **Chieftaincy** | High-ambition leader during scarcity or external threat | Fast mobilization, higher conflict propensity, succession risk |
| **Civic Republic** | Prosperous trade towns with diverse guilds/professions | Balanced tax/infrastructure spending, strong trade pacts |
| **Autocracy / Hegemony** | Multi-settlement consolidation or wartime centralization | High resource extraction, expansionist ambition, unrest risk |

Political legitimacy tracks citizen satisfaction (food security, safety, tax fairness). Sustained low legitimacy can trigger peaceful reform, schism (splinter settlers departing to found a new village), or leadership turnover.

---

## 4. Culture & Belief Systems (v0.7)

Culture emerges from lived environmental experience rather than static cosmetic tags:
- **Cultural Ethos Axes**: Formed dynamically from collective history and local geography:
  - *Maritime vs. Terrestrial* (coastal `fish` reliance vs. inland `grain`/`mountain` economies)
  - *Communal vs. Individualist* (shared granaries vs. household trade)
  - *Scholarly vs. Pragmatic* (research output vs. survival focus)
  - *Pacifist vs. Martial* (history of peaceful trade vs. border conflict)
- **Belief Systems & Rituals**: Arise organically around planetary forces (harvest festivals tied to `Autumn`, winter endurance rites tied to `Winter`, sacred mountain/forest reverence after surviving environmental disasters). Shared beliefs strengthen internal cohesion and diplomatic affinity; sharp ideological or resource clashes increase friction.
- **Procedural Naming**: Settlement names, family surnames, and cultural eras derive deterministically from the world's `SeededRNG` phonetic syllables so every planet develops an organic linguistic texture.

---

## 5. Diplomacy & Conflict (v0.8)

Once two or more settlements establish contact via explorers or trade caravans, pairwise diplomatic relations track `trust`, `trade_volume`, `border_friction`, and `cultural_affinity`:
- **Cooperative States**: Open Borders, Trade Pact, Mutual Defense Alliance, Cultural Exchange, Federation.
- **Competitive / Hostile States**: Resource Rivalry, Embargo, Border Skirmish, Open War, Truce / Peace Treaty.
- **Causality of Conflict**: Wars arise from material pressures—competing claims over scarce `ore` ridges or fertile `plains` during a multi-year drought, or ambitious leaders seeking tribute—not random dice rolls.

---

## 6. Historical Event Recording (v0.1 Foundation -> v0.8 Chronicle)

The `world_events` SQLite table introduced in v0.1 (`world_id`, `tick`, `category`, `message`, `created_at`) is the permanent spine of the Historical Chronicle:
- **v0.1**: Records `GENESIS`, `SNAPSHOT`, and `LOAD` telemetry events.
- **v0.3–v0.8**: Expands with structured causal metadata (`actor_ids`, `settlement_id`, `tile_x`, `tile_y`, `severity`) capturing births of notable figures, settlement foundings, breakthroughs, treaties, disasters, and regime changes—making every simulation run an inspectable living history book.


---

## Version 0.5 Implemented Civilization Mechanics (`v0.5.0`)
- **Settlement Formation**: Requires `>= 4` cooperative unsettled living souls, `>= 1` family/partnership, sustained local presence (`recent_positions`), food & freshwater access, preferred `7`-tile spacing (`>= 4` in rich corridors), and `8` real timber to begin a `Temporary Shelter`.
- **Infrastructure & Economy Accounting**: 11 functional buildings (`buildings_registry.json`) built from harvested `timber`, `stone`, and `clay` via strict zero-duplication `ResourceLedger` accounting, with `Basic Workshop` `-25%` construction effort & seasonal wear reduction, hemisphere-aware seasonal `Farm Plots` (`-2` seed food), moisture-bounded `Wells`, `Granary` `-65%` spoilage reduction, and vulnerable-first shortage rationing.
- **Mortal Governance, Polities & Territories**: Five governance structures (`Informal`, `Elders' Council`, `Clan Council`, `Elected`, `Hereditary`) with mortal leaders, transparent succession history, non-combat polities (`Independent Settlement`, `Clan Territory`, `Confederation`, `City-State`, `Kingdom`), political `Capital` designation independent of size tier, and 4 territorial influence layers (`resource_use`, `community`, `political`, `overlap`).
- **Guilds & Community Education**: Six original non-combat guild types (`Explorer`, `Gatherer`, `Builder`, `Learning Society`, `Community Support`, `Adventurer Foundation`), Learning Hall multi-student mentorship, and per-settlement Knowledge Archives.
