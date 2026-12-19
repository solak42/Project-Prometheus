# Project Prometheus — Technology Tree, Arcana & Early Magitech

**Document Scope**: Implemented organic Scientific & Arcane technology discovery mechanics, prerequisite graphs, local trade diffusion, knowledge loss with permanent historical records, and the 5 Early Magitech systems.  
**Implementation Status**: **Implemented in Version 0.7 — Arcana** (`technologies_registry.json`, `technology.py`, `magic.py`, `enchanting.py`).

---

## 1. Discovery Philosophy: Grounded, Local, Never Time-Gated

Technologies and spells in Project Prometheus **never unlock simply because a certain year has elapsed**, and **never grant instant global knowledge**:

1. **Strict World-Theme Separation**:
   - **`Natural Civilization`** worlds may independently discover all **10 non-magical Scientific & Practical technologies** while keeping magical awakening, spells, enchantments, Arcane Academies, Arcane Guilds, and Magitech strictly disabled.
   - **`High Fantasy–Isekai`** worlds may pursue **Scientific** technologies, **Arcane/Magitech** technologies, or both.
2. **Grounded Prerequisites**: Every settlement research project (`ResearchProjectData`) requires:
   - Discovered prerequisite technologies in that settlement.
   - Completed supporting buildings (e.g., `Storehouse`, `Farm Plot`, `Granary`, `Smeltery`, `Marketplace`, `Learning Hall`, `Basic Workshop`).
   - Real material availability in local reserves or resident inventories (`stone`, `ore`, `minerals`, `clay`, `timber`, `metal_ingot`, `food`).
   - Resident practitioners holding supporting skills (`masonry`, `farming`, `pottery`, `smithing`, `herbalism`, `trading`, `learning`, `mana_control`, `magic_*`, `enchanting`, `magitech_engineering`).
3. **Local Diffusion & Knowledge Loss**:
   - Technologies and archived spells spread strictly locally via **physical trade caravans** (`TechnologySystem.diffuse_knowledge_via_trade`), **Arcane Academies / Learning Halls**, and **co-located mentorship**.
   - When a settlement collapses/is abandoned, practical unarchived knowledge can be lost (`currently_preserved = False`), while the permanent `HistoricalDiscoveryRecord` remains preserved in world history.

---

## 2. Ten Non-Magical Scientific & Practical Technologies (Both Themes)

| ID | Technology | Tier | Prerequisites | Required Buildings / Materials / Skills | Implemented Effect |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `improved_masonry` | **Improved Masonry** | 1 | None | `storehouse`, `stone`, `masonry` | `-15%` stone construction effort & seasonal building wear |
| `crop_rotation` | **Seasonal Crop Rotation** | 1 | None | `farm_plot`, `food`, `farming` | `+18%` seasonal farm harvest yield |
| `salting_preservation` | **Salting & Dry Preservation** | 1 | None | `granary`, `minerals`, `pottery` | `-20%` additional settlement food spoilage (never `0%`) |
| `kiln_metallurgy` | **Kiln Metallurgy** | 2 | `improved_masonry` | `smeltery`, `ore`, `smithing` | `+15%` smelting & smithing craft quality |
| `herbal_pharmacopoeia` | **Herbal Pharmacopoeia** | 2 | `salting_preservation` | `basic_workshop`, `food`, `herbalism` | `+20%` bounded herbal salve restorative cap |
| `weights_and_ledgers` | **Standardized Weights & Ledgers** | 2 | None | `marketplace`, `timber`, `trading` | `+15%` caravan carrying capacity & smoother market pricing |
| `paved_trade_roads` | **Paved Trade Roads** | 2 | `improved_masonry`, `weights_and_ledgers` | `marketplace`, `stone`, `masonry`/`trading` | `-20%` regional caravan travel cost |
| `written_archives` | **Written Archives** | 2 | `weights_and_ledgers` | `learning_hall`, `clay`, `learning` | Protects archived knowledge on collapse & `+15%` mentorship XP |
| `architectural_engineering` | **Architectural Engineering** | 3 | `improved_masonry`, `kiln_metallurgy` | `administrative_hall`, `stone`+`metal_ingot`, `construction`/`masonry` | `+20%` settlement housing & storage capacities |
| `natural_philosophy` | **Natural Philosophy** | 3 | `written_archives` | `learning_hall`, `learning`/`environmental_awareness` | `+25%` settlement research project speed |

---

## 3. Six Arcane & Magitech Technologies (`High Fantasy–Isekai` Only)

| ID | Technology | Track | Tier | Prerequisites | Implemented Unlock |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `mana_crystallization` | **Mana Crystallization** | Arcane | 1 | None | Unlocks crafting & charging **Mana Crystals** (`1` mineral + `18` personal MP + `12` tile MP → `+25` charge; strict thermal loss) |
| `runic_enchanting` | **Runic Enchanting** | Arcane | 2 | `mana_crystallization` | Unlocks binding **max 1 functional non-combat enchantment** onto crafted gear (`7` enchantments) |
| `arcane_academics` | **Arcane Academics** | Arcane | 2 | `written_archives`, `mana_crystallization` | Unlocks constructing **Arcane Academies** & structured spell archives |
| `aetheric_illumination` | **Aetheric Illumination** | Magitech | 2 | `mana_crystallization` | Unlocks **Mana Lamps** (`+12%` study & craft efficiency while powered) |
| `ley_assisted_irrigation` | **Ley-Assisted Irrigation** | Magitech | 3 | `mana_crystallization`, `crop_rotation` | Unlocks **Mana-Assisted Irrigation** (`+35%` drought protection using real local freshwater) |
| `arcane_metallurgy` | **Arcane Metallurgy** | Magitech | 3 | `kiln_metallurgy`, `runic_enchanting` | Unlocks **Arcane Furnace** (`+18%` forging quality) & **Enchanted Preservation Vault** (`-30%` spoilage, never `0%`) |

---

## 4. Five Early Magitech Systems & Strict Conservation Laws

All five Early Magitech systems operate exclusively in `High Fantasy–Isekai` worlds and obey strict energy conservation:

1. **Mana Crystal** (Settlement Energy Storage): Requires `mana_crystallization`, a `Basic Workshop` or `Arcane Academy`, `1` real `minerals`, `18.0` personal MP, and `12.0` ambient `tile.mana_reserve` (`30.0` total real mana) to add `+25.0` charge to `settlement.mana_crystal_charge` (`5.0` thermal loss). Can also be charged via the Lightning Tier II spell `Arc Conduit` (`18.0` MP → `+14.0` charge).
2. **Mana Lamps** (`2.0` MP/season): Built at a `Learning Hall` (`2` ingots, `2` minerals); grants `+12%` research & crafting efficiency while powered.
3. **Mana-Assisted Irrigation** (`4.0` MP/season): Built at a `Well` (`4` stone, `2` minerals); boosts farm hydration **only when real local freshwater or well reserves exist**.
4. **Arcane Furnace** (`4.0` MP/season): Built at a `Smeltery` (`4` stone, `2` ingots, `3` minerals); boosts smelting/smithing quality while still consuming real ore & timber.
5. **Enchanted Preservation Vault** (`3.0` MP/season): Built at a `Granary` (`4` planks, `2` minerals); reduces food spoilage by an additional `30%` (clamped so spoilage never drops to zero).

**Non-Negotiable Invariants**:
- **Strict Dormancy**: Whenever `settlement.mana_crystal_charge` falls below a device's upkeep slice, the device transitions immediately to `status = "dormant"` and provides zero bonuses until externally recharged.
- **Zero Self-Recharge**: No Magitech device or Mana Crystal can ever recharge itself or generate net mana.
- **Future Horizons (v0.8–v1.0)**: Battle magic, dungeon relics, maritime navigation, and advanced civilizational Magitech remain cleanly reserved for later milestones.
