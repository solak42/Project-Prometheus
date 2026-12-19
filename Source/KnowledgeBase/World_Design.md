# Project Prometheus — World Design

**Document Scope**: Deterministic procedural world generation, terrain noise mathematics, biome taxonomy, natural resource distribution, temporal calendar, and climate/ecological dynamics.  
**Implementation Status**: Sections 1–6 are implemented across v0.1 Genesis & v0.2 Evolution; Section 7 specifies v0.8 expansions.

---

## 1. Planetary Substrate & Scale

- **Grid Dimensions (v0.1)**: `64 × 64` square tiles (`4,096` total tiles), indexed in row-major order `(x, y)` where `0 <= x < 64` and `0 <= y < 64`.
- **Coordinate Convention**: `y = 0` represents the northern polar rim, `y = 31..32` represents the equatorial belt, and `y = 63` represents the southern polar rim.
- **Future Scaling (v1.0)**: The coordinate math and offscreen Canvas pipeline are parameterized by `world.width` and `world.height` to support `128×128` and `256×256` planets in later milestones.

---

## 2. Deterministic PRNG & World Fingerprinting

All world generation randomness flows exclusively through `backend/app/simulation/rng.py`:
1. **Seed Normalization**: User seeds are trimmed UTF-8 strings (e.g., `"PROMETHEUS-001"`). Blank submissions receive a backend-generated `PRM-XXXXXXXX` seed stored permanently with the world record.
2. **SHA-256 Sub-Streams**: `SeededRNG.derive(stream_name)` hashes `f"{master_seed}::{stream_name}"` with SHA-256 and extracts a 64-bit unsigned integer to initialize an isolated `random.Random` generator. Four independent streams drive v0.1 generation:
   - `elevation`
   - `moisture`
   - `temperature`
   - `resources`
3. **Canonical Quantization & Hash**: `elevation`, `moisture`, and `temperature` are rounded to 4 decimal places (`round(v, 4)`). `compute_world_hash()` feeds `prometheus-v0.1|64x64|` followed by every tile's `(x, y, biome, elevation, moisture, temperature, resource_type, resource_amount)` into SHA-256. Two worlds generated from the same seed produce an identical 64-character hex fingerprint.

---

## 3. Multi-Octave Terrain Generation (`noise.py` & `world_gen.py`)

Project Prometheus implements a pure-Python 2D Perlin-style gradient noise generator (`Noise2D`) using 8 unit gradient vectors, a deterministically shuffled 256-entry permutation table, quintic smoothstep fade ($6t^5 - 15t^4 + 10t^3$), and fractal Brownian motion (fBm) summation.

### Continuous Environmental Fields
1. **Elevation (`[0.0, 1.0]`)**:
   - 4-octave fBm (`frequency = 3.4`, `persistence = 0.52`, `lacunarity = 2.05`).
   - Subtle radial oceanic falloff `-0.16 * (radial_dist ** 2.2)` encourages organic continental landmasses and coastal shelves without forcing rigid circular islands.
   - Min-max normalized across all 4,096 tiles to `[0.0, 1.0]`.
2. **Moisture (`[0.0, 1.0]`)**:
   - Independent 4-octave fBm (`frequency = 3.8`, offset `(11.3, 7.1)`, `persistence = 0.5`, `lacunarity = 2.0`), min-max normalized to `[0.0, 1.0]`.
3. **Temperature (`[0.0, 1.0]`)**:
   - Latitude curve `latitude_warmth = 1.0 - abs((y / 63) * 2.0 - 1.0)` (warmest at equator, coldest at poles).
   - Combined with 3-octave regional thermal noise (`0.22 * tn`) and alpine lapse cooling (`-0.28 * elevation`), clamped to `[0.0, 1.0]`:
     `temperature = clamp(0.72 * latitude_warmth + 0.28 + 0.22 * tn - 0.28 * elevation, 0.0, 1.0)`

---

## 4. Biome Classification (v0.1 Implemented)

| Biome | Classification Rule | Map Color Base | Ecological & Civilization Role |
| :--- | :--- | :---: | :--- |
| **Water** | `elevation < 0.34` | `#0E2D4C` | Oceans, inland seas, fishing, maritime barriers, future shipping |
| **Mountain** | `elevation >= 0.76` | `#5B6878` | Ore and stone corridors, natural defense borders, cold barriers |
| **Desert** | `0.34 <= elevation < 0.76`, `moisture < 0.35`, `temperature >= 0.44` | `#9A7D4D` | Arid frontiers, sparse minerals/stone, high thirst pressure |
| **Forest** | `0.34 <= elevation < 0.76`, `moisture >= 0.55` | `#1E4A3B` | Rich timber and forage, early shelter construction, slower travel |
| **Plains** | Remaining land tiles | `#4A6B4E` | High mobility, wild grain, prime agricultural heartlands |

---

## 5. Natural Resource Distribution (v0.1 Implemented)

Each tile deterministically rolls a primary `resource_type` and integer abundance (`resource_amount` in `0..100`) from the `resources` sub-stream:

| Biome | Resource Probabilities | Abundance Range | Future Utility (v0.3–v0.7) |
| :--- | :--- | :---: | :--- |
| **Water** | `fish` 42%, `none` 58% | 20–85 | Coastal food supply, fishing boats |
| **Plains** | `grain` 48%, `clay` 14%, `none` 38% | 25–95 | Staple agriculture, pottery, brick construction |
| **Forest** | `timber` 58%, `forage` 20%, `none` 22% | 25–100 | Fuel, shelters, tools, early foraging nutrition |
| **Desert** | `stone` 18%, `minerals` 14%, `none` 68% | 15–75 | Masonry, salt/glass/rare trade goods |
| **Mountain** | `stone` 42%, `ore` 34%, `none` 24% | 35–100 | Monumental masonry, metallurgy, advanced tools |

---

## 6. Temporal Calendar & Seasonal Dynamics

### Implemented Calendar Backbone (v0.1)
- **Tick Unit**: `1 tick = 1 simulated day`.
- **Seasons**: `90 days` per season (`Spring`, `Summer`, `Autumn`, `Winter`).
- **Year**: `360 days` (`tick = 0` is `Year 1, Spring, Day 1`).
- **Playback Speeds**: `1x`, `2x`, `5x`, `10x` ticks/second plus `+1` deterministic single-step.

### Implemented Climate & Ecology Layer (v0.2 Evolution)
- **Opposite Hemisphere Seasons**: Northern (`y = 0..31`) and Southern (`y = 32..63`) hemispheres experience inverted seasons (`Spring ↔ Autumn`, `Summer ↔ Winter`) governed by `solar_phase = sin(2π * (day_of_year - 45) / 360)`.
- **Stable Equatorial Climate & Elevation Effects**: Equatorial damping (`abs(lat_signed) ** 1.15`) keeps equatorial temperatures stable year-round while preserving elevation cooling and local moisture/terrain variance.
- **Permanent Biomes vs. Seasonal Conditions**: Permanent `biome` never changes; dynamic `seasonal_condition` (`freezing`, `frost`, `arid`, `arid_heat`, `lush`, `temperate`, `marine`, `marine_ice`) and `aridity` update each tick strictly clamped to `[0.0, 1.0]`.
- **Renewable vs. Non-Renewable Dynamics**: `fish`, `grain`, `timber`, and `forage` regenerate deterministically (`ecology_tick_<tick>` `SeededRNG` stream) toward environmentally modulated seasonal carrying capacity (`0 <= resource_amount <= max_resource_amount`); `stone`, `ore`, `minerals`, and `clay` remain non-renewable on ordinary timescales. Internal `consume_tile_resource()` hooks are ready for v0.3 citizens.

---

## 7. Planned Environmental Disasters (v0.8)

Driven by an isolated `disasters` deterministic sub-stream rather than arbitrary randomness:
- **Droughts**: Multi-season moisture suppression across arid/plains bands, reducing grain yields and triggering migration or trade dependency.
- **Harsh Winters / Blizzards**: Severe thermal drops spiking fuel/shelter consumption.
- **Wildfires**: Triggered in dry high-timber forest clusters, burning timber while leaving fertile ash soils.
- **Blights & Seismic Events**: Localized shocks recorded in `world_events` that test institutional and technological adaptability.
