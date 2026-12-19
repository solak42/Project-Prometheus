"""Deterministic simulation clock for Project Prometheus with hemisphere seasons & MAX speed (v0.4)."""

from __future__ import annotations

from app.core.config import ALLOWED_SPEEDS, MAX_SPEED_SENTINEL
from app.models.schemas import ClockState
from app.simulation.climate import seasons_for_tick


class SimulationClock:
    """Tracks simulation ticks, hemisphere calendar dates, running status, and speed."""

    def __init__(self, tick: int = 0, running: bool = False, speed: int = 1) -> None:
        if tick < 0:
            raise ValueError("Tick must be non-negative.")
        if speed not in ALLOWED_SPEEDS:
            raise ValueError(f"Speed must be one of {ALLOWED_SPEEDS}.")
        self._tick = tick
        self._running = running
        self._speed = speed

    @property
    def tick(self) -> int:
        return self._tick

    @property
    def running(self) -> bool:
        return self._running

    @property
    def speed(self) -> int:
        return self._speed

    @property
    def interval_seconds(self) -> float:
        if self._speed >= MAX_SPEED_SENTINEL:
            return 0.0
        return 1.0 / float(self._speed)

    def pause(self) -> ClockState:
        self._running = False
        return self.snapshot()

    def resume(self) -> ClockState:
        self._running = True
        return self.snapshot()

    def set_speed(self, speed: int) -> ClockState:
        if speed not in ALLOWED_SPEEDS:
            raise ValueError(f"Unsupported simulation speed: {speed}. Allowed: {ALLOWED_SPEEDS}")
        self._speed = speed
        return self.snapshot()

    def step(self, count: int = 1) -> ClockState:
        if count < 1:
            raise ValueError("Step count must be >= 1.")
        self._tick += count
        return self.snapshot()

    def reset(self, tick: int = 0, running: bool = False) -> ClockState:
        if tick < 0:
            raise ValueError("Tick must be non-negative.")
        self._tick = tick
        self._running = running
        return self.snapshot()

    def snapshot(self) -> ClockState:
        year, north_season, south_season, day, day_of_year = seasons_for_tick(self._tick)
        return ClockState(
            tick=self._tick,
            year=year,
            season=north_season,
            north_season=north_season,
            south_season=south_season,
            day=day,
            day_of_year=day_of_year,
            running=self._running,
            speed=self._speed,
        )
