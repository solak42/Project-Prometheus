"""WebSocket live telemetry stream for clock, climate, population, civic, economy, arcana, performance, chronicle & notifications (v0.7)."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.simulation.engine import SimulationEngine

ws_router = APIRouter()


async def _send_or_disconnect(websocket: WebSocket, message: Dict[str, Any]) -> None:
    """Send a telemetry frame, raising WebSocketDisconnect if the socket is already closed.

    When a client misses a keepalive ping (frozen window, PC asleep), uvicorn closes the socket
    itself and rejects further sends with RuntimeError before the app receives a disconnect event.
    """
    # Serialize outside the try so a genuine payload error is never mistaken for a disconnect.
    text = json.dumps(message, separators=(",", ":"), ensure_ascii=False)
    try:
        await websocket.send_text(text)
    except RuntimeError as exc:
        raise WebSocketDisconnect(code=1006) from exc


@ws_router.websocket("/ws/simulation")
async def simulation_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    engine: SimulationEngine = websocket.app.state.engine
    queue = engine.subscribe()

    await websocket.send_json(
        {
            "type": "clock_update",
            "world_id": engine.active_world_id,
            "clock": engine.get_clock_state().model_dump(),
            "climate": engine.get_climate_telemetry().model_dump(),
            "population": engine.get_population_summary().model_dump(),
            "civic": engine.get_civic_summary().model_dump(),
            "economy": engine.get_economy_summary().model_dump(),
            "arcana": engine.get_arcana_summary().model_dump(),
            "autosave": engine.get_autosave_status().model_dump(),
            "performance": engine.get_performance_telemetry().model_dump(),
            "chronicle": engine.get_chronicle_status().model_dump(),
            "season_changed": False,
            "new_notifications": [],
        }
    )

    async def _receiver() -> None:
        while True:
            await websocket.receive_text()

    recv_task = asyncio.create_task(_receiver())
    try:
        while True:
            queue_task = asyncio.create_task(queue.get())
            done, _ = await asyncio.wait(
                {queue_task, recv_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if recv_task in done:
                queue_task.cancel()
                break
            if queue_task in done:
                message = queue_task.result()
                await _send_or_disconnect(websocket, message)
    except WebSocketDisconnect:
        pass
    finally:
        recv_task.cancel()
        engine.unsubscribe(queue)
