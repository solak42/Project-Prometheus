# Project Prometheus v1.0.0 — Beginner-Friendly Release & Maintenance Guide

Welcome to **Project Prometheus Version 1.0.0 — Worlds Without End**.

This guide explains—in plain, step-by-step language—how to launch, use, back up, restore, and maintain Project Prometheus completely on your own Windows computer **without Antigravity, without Node.js, without Google AI Pro, without NotebookLM, without Ollama, and without an internet connection**.

---

## 1. How to Launch and Stop Project Prometheus

### Starting the Application (One Click)
1. Open File Explorer and go to `c:\Projects\Prometheus`.
2. Double-click **`START_PROMETHEUS.bat`**.
3. A dark console window will open, start the local simulation engine on **`http://127.0.0.1:8000`**, and automatically open Project Prometheus in a clean desktop window (using Microsoft Edge or Google Chrome in app mode, or your default browser).
4. If Project Prometheus is **already running**, double-clicking `START_PROMETHEUS.bat` again will simply reopen the window without disrupting your simulation.
5. If **another unrelated program** is already using port `8000`, the launcher will show a clear message and stop safely—it will **never** force-close unrelated programs on your computer.

### Stopping the Application Safely
1. Click on the **Project Prometheus** console window (the black window opened by `START_PROMETHEUS.bat`).
2. Press **`Ctrl+C`** once (or click the window's close button).
3. Wait a second for the message `[SHUTDOWN] Project Prometheus stopped cleanly. All worlds saved.`
4. Before exiting, Project Prometheus automatically pauses the simulation and flushes any unsaved changes to your local SQLite database.

---

## 2. Requirements: Daily Offline Use vs. One-Time Installation

### Running Project Prometheus Every Day (100% Offline)
Once installed, you **only** need:
- **Windows 10 / 11**
- **Python 3.10+** (already set up inside `c:\Projects\Prometheus\backend\.venv`)
- **Any local web browser** (Edge, Chrome, Firefox)
- The pre-built offline interface already saved in `c:\Projects\Prometheus\frontend\dist`

You do **NOT** need:
- Internet access
- Node.js or `npm`
- Antigravity
- Google AI Pro, NotebookLM, Ollama, or any AI service
- API keys, accounts, subscriptions, or cloud hosting

### One-Time Reinstallation (Only If Setting Up on a New PC)
1. Copy the `c:\Projects\Prometheus` folder (or your `.promworld.zip` world archives + `data/prometheus.db`) to the new PC.
2. Install **Python 3.10+**, open PowerShell in `c:\Projects\Prometheus\backend`, and run:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   *(Node.js 18+ and `npm run build` inside `frontend\` are only needed if you modify the frontend source code yourself.)*

---

## 3. World Sizes & Honest Hardware Recommendations

When generating a new world in **WORLD GENESIS** (left sidebar), you can pick one of three square planet sizes:

| World Size | Tiles | Measured Speed (Typical Local PC) | Memory (RAM) | Database Size | Recommended Playback Speed | Best Used For |
|---|---:|---:|---:|---:|---:|---|
| **`64×64` Standard** *(Default)* | 4,096 | ~39–44 ms/tick (~23–25 TPS) | ~100–125 MB | ~3–6 MB | `1x` – `50x` & 100-Year Chronicles | Multi-century civilizations, fast Chronicle Mode, everyday exploration |
| **`128×128` Regional** | 16,384 | ~74–81 ms/tick (~12–14 TPS) | ~195–240 MB | ~6–8 MB | `1x` – `25x` & 10–25 Year Chronicles | Sprawling continents, wide trade networks, large empires |
| **`256×256` Continental** *(Confirmation Required)* | 65,536 | ~194–211 ms/tick (~4.7–5.2 TPS) | ~520–750 MB | ~18 MB+ | `1x` – `10x` | Deep slow-paced observation of massive continents *(multi-decade Chronicle runs take much longer)* |

> **Important**: Project Prometheus **never** secretly deletes citizens or blocks births to hit a speed target. Existing saved worlds are never resized or altered automatically.

---

## 4. Everyday Observation Features

- **Cartographic Map (`Rich Map` / `Classic`)**: Click **`Rich Map`** / **`Classic`** in the top map toolbar to switch between topographic relief (coastal shelves, elevation hillshading, mountain ridges, styled trade roads, perimeter polity borders) and classic flat tiles. Switching is purely visual and never changes simulation state.
- **Map Search / Jump**: Type any settlement name, `"labyrinth"`, an active disaster name, or coordinates like `32,32` into the top search box and click the match (or press **Enter**) to jump directly there.
- **Awakening Souls**: Newly generated worlds start uninhabited. Click **Awaken First Generation** in the left dock (confirmation required) to introduce autonomous founders.
- **Observe Only vs. Interventions**: Every world defaults to **`OBSERVE`** (Observe Only). You may optionally unlock the **Observer Console** (with explicit confirmation) to run bounded, audited interventions; all observer-influenced records are permanently stamped separately from pure organic history.
- **Historical Observatory (`Observatory` button)**: View Population & Planetary Climate SVG charts, species/mortality/economy/arcana/bloodline breakdowns, search the entire SQLite event archive by keyword/category/tick range, and download **100% offline reports** (`.md` Markdown, standalone `.html`, or `.json`).
- **Offline Chronicle Narrator (`Annals` button)**: Generates reproducible written annals completely offline. *(Optional local loopback Ollama polishing is disabled by default and strictly read-only—the app works identically without Ollama.)*
- **System Diagnostics (`CPU` icon in the top bar)**: Check live SQLite integrity (`PRAGMA integrity_check`), Schema version (`v10`), RAM usage, database size, saved world/backup/checkpoint counts, and standalone offline status at any time.

---

## 5. Protecting Your Worlds: Backups, Checkpoints, Cloning & Archives

Click **`Archives`** in the top bar (or **`Manage`** in the SQLite Archive panel) to open the **World Archive, Checkpoints & Timeline Manager**:

### A. Rename & Clone Worlds
- **Rename**: Change any world's display name safely without altering its seed or history.
- **Clone**: Creates a completely independent branch of any world with a brand-new unique World ID, copying every citizen, bloodline, relationship, settlement, building, item provenance, chronicle, and Hall of Legends record. Ideal for "what-if" experiments while keeping your original timeline untouched.

### B. Named Manual Checkpoints & Confirmed Rollback
- Before a major event (such as enabling Legends ecosystems, unlocking Observer Mode, or running a 50-year Chronicle), go to **Checkpoints** and click **Record Checkpoint** with a memorable label.
- If you ever want to rewind that world to a checkpoint, click **Rollback** and confirm. Project Prometheus **automatically creates a verified pre-rollback SQLite backup** in `data\backups\` first, so even a rollback can always be undone.

### C. Portable `.promworld.zip` World Snapshot Archives
- Click **`.promworld.zip`** next to any world to export a single self-contained archive (`manifest.json` + vacuumed `world.db`) that you can copy to a USB drive or another PC.
- **Snapshot vs. Seed Replay**: A `.promworld.zip` archive is a **World Snapshot** preserving every living/deceased citizen, bloodline, artifact, and historical event at the moment of export—distinct from creating a fresh Tick-0 planet from a seed string.
- Importing a `.promworld.zip` archive verifies its SHA-256 checksum, schema compatibility, SQLite integrity, and foreign keys, and **always imports under a new unique World ID by default** so existing worlds are never silently overwritten.

### D. Creating & Verifying Full Database Backups
- All of your saved worlds live in one local file: **`c:\Projects\Prometheus\data\prometheus.db`**.
- Automatic backups (pre-migration, pre-rollback, and release snapshots) are stored in **`c:\Projects\Prometheus\data\backups\`**.
- Inside **Archives → Backups & `.promworld.zip`**, you can click **Create Verified Backup Now** at any time and click **Verify** on any backup to confirm `PRAGMA integrity_check = OK`.

---

## 6. How to Manually Restore Your Database From a Backup

If you ever want to restore your entire `prometheus.db` from a backup file in `c:\Projects\Prometheus\data\backups\` (for example, your `v1.0.0` release backup `prometheus_v1.0.0_release_20261217T194922Z.db`):

1. **Stop Project Prometheus completely** (`Ctrl+C` in the launcher window) so the database is closed.
2. Open `c:\Projects\Prometheus\data\`.
3. Copy your current `prometheus.db` somewhere safe (e.g., Desktop) just in case.
4. Delete `prometheus.db`, `prometheus.db-wal`, and `prometheus.db-shm` (if those `-wal`/`-shm` sidecar files exist).
5. Copy your chosen backup `.db` file from `c:\Projects\Prometheus\data\backups\` into `c:\Projects\Prometheus\data\` and rename the copy to **`prometheus.db`**.
6. Double-click **`START_PROMETHEUS.bat`**. Your restored worlds will load immediately in paused mode.

---

## 7. Quick Troubleshooting

- **"Port 8000 is already occupied by another program"**: Close whichever other local server or tool is using port `8000`, then run `START_PROMETHEUS.bat` again.
- **Browser shows an old UI after an update**: Press **`Ctrl+F5`** to hard-refresh the page.
- **Slow simulation ticks on a large population or `256×256` world**: Lower playback speed (`1x`–`10x`) or check the **Diagnostics** modal (`CPU` icon) for your live `ms/tick` and recommended max speed.
- **Want to verify your saved worlds are healthy?** Open **Diagnostics** (`CPU` icon) and check that **SQLite Integrity** reads **`OK (Schema v10)`**.

---

*Project Prometheus v1.0.0 — 100% Local · 100% Offline · Free & Open Source · Strictly `127.0.0.1`.*
