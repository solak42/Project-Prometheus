"""Phase D verification tests for Project Prometheus v0.8: Legends (Celestial Labyrinth, Diplomacy, Disasters & REST APIs)."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import APP_VERSION
from app.main import create_app
from app.models.schemas import (
    AdventurerPartyData,
    PolityData,
    QuestData,
    SettlementData,
    TradeRouteData,
)
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_celestial_labyrinth_5_floors_discovery_and_permanent_guardian_defeat(tmp_path: Path) -> None:
    """
    Verify all 5 named floors, physical discovery, persistent room mapping, finite caches,
    permanent non-respawning Floor Guardian defeat unlocking Floor 2, and zero Labyrinth in Natural Civilization.
    """
    db_nat = Database(tmp_path / "nat_dgn.db")
    eng_nat = SimulationEngine(WorldRepository(db_nat))
    st_nat = eng_nat.create_world("Natural Earth", seed="NAT-NO-LAB-01", world_theme="natural_civilization")
    assert st_nat.dungeon is None

    db = Database(tmp_path / "fan_dgn.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Labyrinth World", seed="LABYRINTH-TEST-01", world_theme="high_fantasy_isekai")
    assert st.dungeon is not None
    assert st.dungeon.discovered is False
    assert [f.name for f in st.dungeon.floors] == [
        "The Verdant Threshold",
        "The Hollow Depths",
        "The Forsaken Sanctum",
        "The Astral Rift",
        "The Sovereign's Gate",
    ]
    assert st.dungeon.floors[0].unlocked is True
    assert st.dungeon.floors[1].unlocked is False

    eng.awaken_population(st.world.id, 12, "balanced", None, None, True)
    # Move a scout next to the undiscovered Labyrinth entrance -> physical discovery on tick 5!
    scout = eng._living_citizens[0]
    scout.x, scout.y = st.dungeon.x, st.dungeon.y
    for _ in range(5):
        eng._advance_single_tick(in_chronicle=True)

    st_disc = eng.get_active_state()
    assert st_disc is not None and st_disc.dungeon is not None
    assert st_disc.dungeon.discovered is True
    assert st_disc.world.labyrinth_discovered is True
    assert any(t.title_id == "labyrinth_discoverer" for t in scout.titles_earned)

    # Prepare a strong expedition party to map & defeat Floor 1 Guardian (Sylvan Briarwarden)
    party_members = eng._living_citizens[:4]
    for m in party_members:
        m.level = 12
        m.attributes.STR = 20
        m.attributes.VIT = 18
        m.health = 160.0
        m.max_health = 160.0
        m.stamina = 140.0
        m.max_stamina = 140.0
        m.adventurer_rank = "C"

    party = AdventurerPartyData(
        id="pty-dgn-1",
        world_id=st.world.id,
        name="Dawn Seekers",
        leader_id=party_members[0].id,
        leader_name=party_members[0].name,
        member_ids=[m.id for m in party_members],
        member_names=[m.name for m in party_members],
        x=st_disc.dungeon.x,
        y=st_disc.dungeon.y,
        status="delving",
        party_rank="C",
        formed_tick=5,
    )
    quest = QuestData(
        id="qst-delve-f1",
        world_id=st.world.id,
        quest_type="dungeon_delve",
        title="Delve Floor 1",
        rank="D",
        issuer_type="settlement",
        issuer_id="none",
        target_x=st_disc.dungeon.x,
        target_y=st_disc.dungeon.y,
        target_floor=1,
        status="accepted",
        created_tick=5,
        expires_tick=250,
    )

    # Run sequential delves until Floor 1 is mapped and Sylvan Briarwarden is defeated
    for step_t in (10, 20, 30, 40):
        eng._handle_party_dungeon_delve(party, party_members, quest, step_t)
        if eng._dungeon.floors[0].guardian_defeated:
            break

    fl1 = eng._dungeon.floors[0]
    fl2 = eng._dungeon.floors[1]
    assert fl1.guardian_defeated is True
    assert fl1.guardian_defeated_tick is not None
    assert len(fl1.guardian_victors) >= 1
    assert fl2.unlocked is True
    assert eng._dungeon.deepest_floor_cleared >= 1
    assert len(eng._expeditions) >= 1

    # Dormancy replenishment after 360 ticks MUST NEVER respawn the defeated Floor 1 Guardian!
    eng._dungeon_system.step_dormancy_replenishment(
        tick=450,
        dungeon=eng._dungeon,
        tiles=eng._active_tiles,
        width=64,
        mana_system=eng._mana_system,
        ledger=eng._settlement_system.ledger,
        dirty_tiles=eng._dirty_tiles,
    )
    assert fl1.guardian_defeated is True
    assert eng._monsters[fl1.guardian_id].status == "defeated"

    # Save & reload confirms full Labyrinth & Expedition persistence
    eng.save_world(st.world.id)
    eng2 = SimulationEngine(WorldRepository(db))
    reloaded = eng2.load_world(st.world.id)
    assert reloaded is not None and reloaded.dungeon is not None
    assert reloaded.dungeon.discovered is True
    assert reloaded.dungeon.floors[0].guardian_defeated is True
    assert reloaded.dungeon.floors[1].unlocked is True
    assert len(reloaded.expeditions) == len(eng._expeditions)


def test_diplomacy_and_traceable_disasters(tmp_path: Path) -> None:
    """Inter-polity trade builds trade pacts/alliances; disasters stay bounded and non-magical in Natural worlds."""
    db = Database(tmp_path / "dip_dis.db")
    eng = SimulationEngine(WorldRepository(db))
    st = eng.create_world("Diplomatic Realm", seed="DIPLO-TEST-01", world_theme="natural_civilization")
    assert eng._settlement_system is not None and eng._governance_system is not None

    s1 = SettlementData(id="s1", world_id=st.world.id, name="Northhold", x=15, y=15, founded_tick=0, polity_id="p1")
    s2 = SettlementData(id="s2", world_id=st.world.id, name="Southport", x=30, y=30, founded_tick=0, polity_id="p2")
    p1 = PolityData(id="p1", world_id=st.world.id, name="Northhold Compact", capital_settlement_id="s1", founded_tick=0, member_settlement_ids=["s1"])
    p2 = PolityData(id="p2", world_id=st.world.id, name="Southport League", capital_settlement_id="s2", founded_tick=0, member_settlement_ids=["s2"])
    route = TradeRouteData(
        id="rt-1",
        world_id=st.world.id,
        settlement_a_id="s1",
        settlement_a_name="Northhold",
        settlement_b_id="s2",
        settlement_b_name="Southport",
        ax=15,
        ay=15,
        bx=30,
        by=30,
        distance=30,
        trips_completed=6,
    )
    notifs = []
    evs = []
    for t in range(30, 360, 30):
        eng._diplomacy_system.step_diplomacy(
            t, st.world.id, st.world.seed, {"p1": p1, "p2": p2}, {"s1": s1, "s2": s2},
            {"rt-1": route}, eng._diplomacy, eng._dirty_diplomacy, notifs, evs
        )
    rel = next(iter(eng._diplomacy.values()))
    assert rel.state == "alliance"
    assert rel.trust >= 0.80

    # Natural Civilization disasters must NEVER include leyline_mana_surge
    for t in range(90, 9000, 90):
        eng._diplomacy_system.step_disasters(
            t, st.world.id, st.world.seed, "natural_civilization", eng._active_tiles, 64, 64,
            {"s1": s1, "s2": s2}, {}, eng._disasters, eng._dirty_disasters, eng._deleted_disasters,
            eng._dirty_tiles, set(), notifs, evs
        )
    assert all(d.disaster_type != "leyline_mana_surge" for d in eng._disasters.values())


def test_v08_legends_rest_api_endpoints_and_registries(tmp_path: Path) -> None:
    """All v0.8 REST endpoints (/legends, /bestiary, /adventurers, /parties, /quests, /dungeon, /combat, /artifacts/archive, /diplomacy, /disasters, /initialize-ecosystems) work cleanly."""
    app = create_app(db_path=tmp_path / "v08_api.db")
    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["version"] == APP_VERSION
        assert h["milestone"] == "Sovereign Worlds — Imperial Edition"

        reg = client.get("/api/registries").json()
        assert len(reg["wildlife"]) == 7
        assert len(reg["monsters"]) == 8
        assert len(reg["quests"]) >= 10
        assert len(reg["labyrinth_floors"]) == 5
        assert len(reg["disasters"]) == 5

        created = client.post(
            "/api/worlds",
            json={"name": "Legends API World", "seed": "LEGENDS-API-01", "world_theme": "high_fantasy_isekai"},
        )
        assert created.status_code == 201
        wid = created.json()["world"]["id"]
        assert created.json()["world"]["ecosystems_initialized"] is True

        # Calling initialize-ecosystems on an already-initialized world returns 409 Conflict
        dup = client.post(f"/api/worlds/{wid}/initialize-ecosystems", json={"confirmed": True})
        assert dup.status_code == 409

        aw = client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 45, "allocation_mode": "balanced", "confirmed": True},
        )
        assert aw.status_code == 200

        ch = client.post("/api/simulation/chronicle", json={"years": 1})
        assert ch.status_code == 200
        for _ in range(160):
            if not client.get("/api/simulation/chronicle/status").json()["active"]:
                break
            time.sleep(0.05)

        summary = client.get("/api/simulation/chronicle/summary").json()
        assert summary["completed"] is True
        assert "combat_encounters" in summary
        assert "quests_completed" in summary
        assert "dungeon_floors_cleared" in summary

        for ep in (
            "/api/worlds/active/legends",
            "/api/worlds/active/bestiary",
            "/api/worlds/active/adventurers",
            "/api/worlds/active/parties",
            "/api/worlds/active/quests",
            "/api/worlds/active/dungeon",
            "/api/worlds/active/combat",
            "/api/worlds/active/artifacts/archive",
            "/api/worlds/active/diplomacy",
            "/api/worlds/active/disasters",
        ):
            r = client.get(ep)
            assert r.status_code == 200, f"Endpoint {ep} failed with {r.status_code}"
