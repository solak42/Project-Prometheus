# Project Prometheus — Project Constitution

**Document Scope**: Governing vision, philosophy, non-negotiable constraints, engineering principles, and milestone governance.  
**Status**: Active (Ratified for v0.1: Genesis and all subsequent milestones)  
**Workspace**: `c:\Projects\Prometheus`

---

## 1. Mission & Core Philosophy

> *We do not create civilizations. We create the conditions from which civilizations emerge. Every legend begins with a single soul.*

Project Prometheus is an emergent **High Fantasy & Isekai** artificial life and civilization simulator with Sword Art Online-inspired RPG foundations (plus a selectable **Natural Civilization** theme). Autonomous digital souls exist inside a procedurally generated, deterministic world—making independent decisions, surviving, aging, forming families and settlements, discovering magic and technology, and generating unscripted history.

The human user acts primarily as a **scientific observer** monitoring this independently evolving fantasy universe through a dark charcoal/navy science-fiction planetary research terminal (accented with cyan telemetry, restrained amber status indicators, and restrained violet mana highlights). All lore, species, characters, locations, and named systems are 100% original.

### Fundamental World Laws
- No predetermined heroes or storylines.
- Species never determine morality, personality, intelligence ceilings, professions, or political allegiances.
- Magic and mana follow measurable, deterministic natural laws.
- Citizens make autonomous decisions based on local awareness and survival needs.
- Survival, success, and technological progression are never guaranteed.
- Every simulation outcome must be reproducible and traceable.

---

## 2. Non-Negotiable Constraints

Every architecture decision, dependency, feature, and milestone must uphold these invariant rules without exception:

1. **Zero Paid APIs or Services**: Never integrate paid APIs, external AI APIs, billing services, cloud hosting, or subscription dependencies.
2. **Zero Required API Keys**: The application must operate fully out of the box with no API keys, external accounts, or cloud credentials.
3. **100% Local Processing**: All simulation computation, world generation, database persistence, and visualization execute locally on the user's Windows machine.
4. **100% Offline Execution**: After initial local dependency installation (`pip`/`uv` and `npm`), the finished application must run completely offline. Never load fonts, icons, stylesheets, or scripts from external CDNs.
5. **Localhost Binding Only**: Local development and runtime servers must bind strictly to `127.0.0.1` by default (`127.0.0.1:8000` for backend, `127.0.0.1:5173` for frontend).
6. **Free & Open-Source (FOSS) Stack Only**: Use free, open-source frameworks compatible with local Windows execution (Python, FastAPI, SQLite, React, TypeScript, Vite, HTML Canvas, Git, and optional future local Ollama).
7. **Workspace & Operational Safety**: Never modify files outside `c:\Projects\Prometheus` without explicit user permission. Require explicit user confirmation before any destructive operation, both in development workflows and in the application UI (e.g., deleting a saved world).

---

## 3. Core Engineering Principles

### 3.1 Determinism First
- Every procedural calculation and stochastic simulation decision must flow through `backend/app/simulation/rng.py` (`SeededRNG`).
- Global `random.*`, wall-clock timestamps (`time.time()`), and Python's salted `hash()` are strictly forbidden inside world generation and simulation tick logic.
- Sub-streams are derived via `hashlib.sha256(f"{master_seed}::{stream_name}")` so adding a new simulation subsystem never perturbs the deterministic output of existing subsystems.
- Identical seeds must always produce byte-for-byte identical worlds and identical SHA-256 `world_hash` fingerprints, verified continuously by automated tests.

### 3.2 Emergence Over Scripting
- History must arise organically from local rules, needs, traits, resource scarcity, geography, and social interactions—never from hardcoded storylines or scripted historical eras.
- Every major societal structure (families, settlements, markets, laws, technologies, alliances, wars) must emerge bottom-up from individual citizens and material conditions.

### 3.3 Modular Separation of Concerns
- **Simulation Core (`backend/app/simulation/`)**: Pure simulation mechanics, RNG, world generation, clock, and engine. Zero dependency on FastAPI or HTTP transport objects.
- **Persistence Layer (`backend/app/storage/`)**: Local SQLite connection management, WAL mode, versioned migrations, and repositories.
- **API Adapters (`backend/app/api/`)**: Thin REST and WebSocket endpoints translating between client requests and the simulation engine/repository.
- **Observation Terminal (`frontend/src/`)**: Visualization and telemetry UI only. Never duplicate simulation truth on the client.

### 3.4 Visual Identity Charter
Project Prometheus presents as a **premium science-fiction planetary research and civilization monitoring terminal**, not a conventional game:
- **Surfaces**: Dark charcoal (`#070B11`) and deep midnight navy (`#0D1420`, `#121C2C`) with crisp hairline borders (`#1D2B40`).
- **Accents**: Cyan (`#22D3EE` / `#38BDF8`) for primary telemetry and active instrumentation; restrained amber (`#F59E0B`) for paused states, unsaved indicators, and warnings.
- **Typography**: Clean local geometric sans-serif paired with tabular monospace (`font-variant-numeric: tabular-nums`) for ticks, coordinates, seeds, hashes, and metrics.

---

## 4. Development & Milestone Governance

1. **Incremental Versioned Delivery**: Develop strictly one authorized milestone at a time (`v0.1` -> `v0.2` -> ... -> `v1.0`). Never implement the entire project in one operation or skip ahead without authorization.
2. **Plan Before Build**: Before implementing any milestone, produce a written plan detailing architecture, dependencies, risks, and acceptance criteria for explicit approval.
3. **Living Documentation**: Keep `README.md`, `AGENTS.md`, `ROADMAP.md`, `CHANGELOG.md`, `docs/architecture.md`, `docs/simulation_design.md`, and `KnowledgeBase/` synchronized with each completed milestone.
4. **Automated Verification Gate**: No milestone closes until backend (`pytest`), frontend (`tsc --noEmit`, `vitest`, `npm run build`), determinism tests, and local runtime verification pass cleanly.
