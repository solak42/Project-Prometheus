# Project Prometheus — Economic Design

**Document Scope**: Resource extraction, production chains, inventory accounting, local scarcity pricing, barter and proto-currency, labor specialization, and inter-settlement trade.  
**Implementation Status**: **Implemented & Released in v0.6.0 (Prosperity: The Age of Commerce)** — built directly atop v0.1's 8 natural resource types and v0.5's settlement storage infrastructure, with strict integer copper conservation (`100 Copper = 1 Silver`, `100 Silver = 1 Gold`), distinct lawful currency issuance vs. trade-based acceptance, 23 grounded recipes (zero animal leather; plant-based `woven_cloth`), 17 persistent item templates (`Common`–`Epic` justified rarity), physical tile-by-tile caravans, and atomic inheritance with persistent `UnclaimedEstateData`.

---

## 1. Material Foundation (Anchored in v0.1 Resources)

Every economic good traces back to the 8 natural resources already distributed across the 64×64 world in v0.1:

| Raw Resource | Source Biome (v0.1) | Primary Role | Refined / Downstream Goods (v0.6) |
| :--- | :--- | :--- | :--- |
| `fish` | Water | Perishable food | Preserved/salted fish (requires `minerals`) |
| `grain` | Plains | Staple food & seed stock | Bread, winter rations, fermented provisions |
| `forage` | Forest | Immediate wild nutrition | Herbal remedies (healing) |
| `timber` | Forest | Fuel, basic shelter, handles | Planks, charcoal, wooden tools, carts, boats |
| `clay` | Plains | Early building & vessels | Pottery (reduces food spoilage), fired bricks |
| `stone` | Mountain, Desert | Durable masonry & basic tools | Cut stone, stone tools, paved roads, walls |
| `minerals` | Desert | Salt, fluxes, rare pigments | Food preservation, glass, luxury trade goods |
| `ore` | Mountain | Metallic feedstock | Smelted ingots, metal tools, hardware, weapons |

---

## 2. Conservation of Matter & Stockpile Ledgers

To keep economies grounded and prevent phantom inflation:
- **No Conjured Goods**: Every unit of food, timber, stone, or ore entering an inventory must be harvested from a tile (decrementing that tile's `resource_amount` in v0.2+) or crafted from explicit input materials.
- **Storage & Spoilage**:
  - Raw `fish` and `forage` spoil quickly without pottery (`clay`) or salt (`minerals`).
  - `grain` stores well across `Winter` inside granaries, creating an organic economic incentive for agriculture and storage infrastructure.
  - `stone`, `minerals`, and `ore` do not spoil, enabling long-distance trade and wealth accumulation.

---

## 3. Emergent Local Valuation (Scarcity Pricing)

Project Prometheus avoids hardcoded global price tables. Each settlement computes a dynamic internal valuation $V_s(g)$ for every good $g$ based on local stock relative to seasonal consumption demand:

$$V_s(g) = V_{\text{base}}(g) \cdot \left( \frac{\text{TargetReserve}_s(g) + \epsilon}{\text{CurrentStock}_s(g) + \epsilon} \right)^{\alpha}$$

Where:
- $\text{TargetReserve}_s(g)$ scales with settlement population, upcoming season (`Winter` raises fuel and food target reserves), and active construction needs.
- $\alpha \in [0.6, 1.2]$ controls price elasticity (steeper for essential survival goods like `grain` and `timber` fuel; gentler for luxury `minerals`).
- **Emergent Outcome**: A mountain village rich in `ore` and `stone` naturally values `grain` highly, while a plains farming village rich in `grain` and `clay` values `ore` and `timber` highly—creating immediate, organic comparative advantage without scripted trade rules.

---

## 4. Exchange Stages: Sharing -> Barter -> Proto-Currency

1. **Kinship & Camp Sharing (v0.4–v0.5)**: Small early settlements pool food and timber communally based on affinity and survival need.
2. **Direct Barter (v0.6 Early)**: Citizens and households exchange surpluses using local relative valuations $V_s(g_1) / V_s(g_2)$.
3. **Commodity / Token Currency (v0.6–v0.7)**: Once a settlement unlocks `Accounting & Standardized Weights` (or reaches Town tier with regular external trade), durable scarce items (`minerals` or stamped `ore` tokens) emerge as a unit of account, reducing transaction friction and enabling taxation, wages, and credit.

---

## 5. Inter-Settlement Trade Routes & Logistics (v0.6)

- **Route Discovery**: When two settlements know of each other and hold complementary price differentials ($V_B(g) > V_A(g) \cdot (1 + \text{TransportCost})$), citizens with trading/diligence traits form deterministic trade caravans.
- **Geography Matters**:
  - `plains` tiles offer low movement cost (`1.0x`).
  - `forest` (`1.6x`) and `desert` (`1.8x`, high thirst drain) raise transport overhead.
  - `mountain` tiles (`2.8x`) act as natural chokepoints; valleys and passes become strategic trade corridors.
  - `water` tiles act as barriers until `Rafting / Coastal Sailing` is discovered, turning coastal settlements into maritime hubs.
- **Road Feedback Loop**: Frequently traversed tiles organically wear into paths and become priority candidates for paved roads (`stone`), lowering transport costs and accelerating regional integration.

---

## 6. Observer Economic Telemetry (Planned UI)

The Observation Terminal will expose:
- Settlement stockpile ledgers, surplus/deficit indicators, and seasonal food-days-remaining gauges.
- Canvas **Trade Flow Overlay** rendering active caravan arteries scaled by volume.
- Comparative price-index charts highlighting how droughts, wars, or new technologies ripple across regional economies.


---

## Version 0.7 Economic & Arcane Integration Update (Arcana)
- **Resource & Mana Conservation Ledger**: Extended `ResourceLedger` (`EconomicLedger`) with explicit mana conservation counters (`mana_drawn_from_tiles`, `mana_spent_casting`, `mana_spent_enchanting`, `mana_spent_magitech`, `mana_charged_crystals`, `spells_cast`, `spells_failed`, `enchantments_applied`, `magitech_cycles`).
- **Enchantments & Cultural vs. Magical Rarity**: All `7` non-combat enchantments consume real settlement/personal materials (`minerals`, `woven_cloth`, `metal_ingot`, `stone`) plus real personal and tile mana, capped strictly at **1 active enchantment per item** (`max_enchantments_per_item = 1`) and permanently logged in `item.provenance`. Earned `Legendary` & `Mythic` promotions (`Divine` reserved) are separated cleanly from mundane `cultural_significance` (`ordinary`, `notable`, `cherished_heirloom`, `historic_relic`) so multi-generation family heirlooms gain historical value without gaining supernatural power.
- **Trade Caravan Knowledge Diffusion**: Physical caravans arriving at destination settlements (`TradeSystem.on_trade_arrival`) organically diffuse eligible Scientific technologies (`22%` chance) and archived High Fantasy spells (`16%` chance where a Learning Hall or Arcane Academy exists) — zero instant global knowledge unlocks.
- **Technology & Magitech Economic Effects**: `Standardized Weights & Ledgers` (`+15%` caravan carry capacity), `Paved Trade Roads` (`-20%` route cost), `Kiln Metallurgy` & `Arcane Furnace` (higher forging quality while still consuming real ore & timber), `Salting & Dry Preservation` & `Enchanted Preservation Vault` (lower spoilage, never zero), and `Mana Crystal` crafting (strictly consuming `1` mineral + `30` total real mana for `+25` crystal charge; zero self-recharge).
