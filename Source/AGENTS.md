# AGENTS.md — Project Prometheus Engineering & Agent Guidelines

This file defines the governing engineering standards, architectural boundaries, and non-negotiable rules for any developer or autonomous coding agent working on Project Prometheus.

## Non-Negotiable Constraints

1. **Zero Paid or External Services**: Never integrate paid APIs, external AI APIs, API keys, cloud hosting, telemetry beacons, or subscription dependencies.
2. **100% Offline Execution**: After local dependency installation, the application must function completely offline. Do not load fonts, icons, scripts, or stylesheets from external CDNs.
3. **Localhost Binding**: Bind all local development servers strictly to `127.0.0.1` by default.
4. **FOSS Stack Only**: Use free and open-source libraries compatible with Windows local execution.
5. **Workspace Safety**: Never modify files outside `c:\Projects\Prometheus` without explicit user permission. Require explicit user confirmation before any destructive operation (both in development workflows and in the application UI).

## Core Architectural Principles

### Determinism First
- All randomness must flow through `backend/app/simulation/rng.py` (`SeededRNG`).
- Never call global `random.*`, `time.time()`, or Python's salted `hash()` inside simulation generation or tick logic.
- Always derive sub-stream seeds via `hashlib.sha256` over explicit domain names so subsystem additions do not break reproducibility of earlier subsystems.
- Every simulation milestone must include automated determinism tests verifying identical seeds produce identical world hashes and state snapshots.

### Modular Separation of Concerns
- `backend/app/simulation/`: Pure simulation mechanics, deterministic RNG, world generation, clock, and engine. Must not depend on FastAPI or HTTP objects.
- `backend/app/storage/`: SQLite connection management, schema migrations, and repositories.
- `backend/app/api/`: Thin FastAPI REST and WebSocket adapters translating between HTTP/WS and the simulation engine/repository.
- `frontend/src/`: Observation terminal UI and HTML Canvas renderer. Visual state only—never duplicate simulation truth on the client.

### Visual Identity
- Maintain the **planetary research and civilization monitoring terminal** aesthetic: dark charcoal and midnight navy surfaces, hairline grid borders, cyan primary telemetry accents, restrained amber status/warning indicators, and tabular monospace numeric readouts.
- Avoid cartoonish game tropes or cluttered chrome.

## Milestone Workflow

1. Present a written plan covering architecture, dependencies, risks, and acceptance criteria before implementing any milestone.
2. Implement only the authorized milestone scope—do not skip ahead into future milestones.
3. Update `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `docs/architecture.md`, and `docs/simulation_design.md` with every milestone.
4. Run and pass all backend (`pytest`), frontend (`tsc --noEmit`, `vitest`, `npm run build`), and end-to-end local verification checks before closing a milestone.
