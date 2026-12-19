"""Tests for simulation clock calendar progression and playback controls."""

import pytest

from app.simulation.clock import SimulationClock


def test_initial_clock_state() -> None:
    clock = SimulationClock()
    snap = clock.snapshot()
    assert snap.tick == 0
    assert snap.year == 1
    assert snap.season == "Spring"
    assert snap.day == 1
    assert snap.running is False
    assert snap.speed == 1


def test_calendar_rollover_across_seasons_and_years() -> None:
    clock = SimulationClock()
    clock.step(89)
    assert clock.snapshot().season == "Spring"
    assert clock.snapshot().day == 90

    clock.step(1)
    assert clock.snapshot().season == "Summer"
    assert clock.snapshot().day == 1

    clock.step(90)
    assert clock.snapshot().season == "Autumn"
    assert clock.snapshot().day == 1

    clock.step(90)
    assert clock.snapshot().season == "Winter"
    assert clock.snapshot().day == 1

    clock.step(90)
    snap = clock.snapshot()
    assert snap.tick == 360
    assert snap.year == 2
    assert snap.season == "Spring"
    assert snap.day == 1


def test_pause_resume_and_speed_validation() -> None:
    clock = SimulationClock()
    assert clock.resume().running is True
    assert clock.pause().running is False

    for speed in (1, 2, 5, 10):
        assert clock.set_speed(speed).speed == speed
        assert clock.interval_seconds == pytest.approx(1.0 / speed)

    with pytest.raises(ValueError):
        clock.set_speed(3)
