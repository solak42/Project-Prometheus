"""Requests that read or change the live world must run between two days, never during one."""

import inspect

import pytest

from app.api.routes import router

ORDERS = {
    "/api/simulation/control",
    "/api/simulation/chronicle",
    "/api/simulation/chronicle/cancel",
    "/api/worlds/{world_id}/save",
    "/api/worlds/{world_id}/load",
    "/api/worlds/{world_id}/interventions",
    "/api/worlds/{world_id}/observer-mode",
    "/api/worlds/{world_id}/enable-otherworld",
}
DATABASE_ONLY = {"/api/worlds/active/events/search"}
LIVE = [r for r in router.routes if r.path in ORDERS or (r.path.startswith("/api/worlds/active") and r.path not in DATABASE_ONLY)]


def test_the_list_is_complete():
    assert ORDERS <= {r.path for r in LIVE}
    assert "/api/worlds/active/citizens/{citizen_id}" in {r.path for r in LIVE}


@pytest.mark.parametrize("route", LIVE, ids=lambda r: r.path)
def test_live_world_requests_wait_for_the_day_to_end(route):
    assert inspect.iscoroutinefunction(route.endpoint), f"{route.path} would run while a day is being simulated"
