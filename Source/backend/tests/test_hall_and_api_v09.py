"""Phase D gate tests for v0.9 Hall of Legends, Cross-Generational Lineage Follow & REST APIs."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import APP_VERSION
from app.main import create_app
from app.models.schemas import (
    ItemInstance,
    ItemProvenanceEntry,
    LeadershipHistoryEntry,
    PolityData,
    SettlementData,
)
from app.simulation.bloodlines import FamilyState


def test_hall_of_legends_earned_only_purity_provenance_and_bloodline_lineage(tmp_path: Path) -> None:
    """Verify earned-only Hall of Legends entries, organic_only filter, artifact provenance & bloodline follow."""
    app = create_app(db_path=tmp_path / "hall_api.db")
    with TestClient(app) as client:
        # Health & registries check
        h = client.get("/api/health").json()
        assert h["version"] == APP_VERSION
        assert h["milestone"] == "Sovereign Worlds — Imperial Edition"
        regs = client.get("/api/registries").json()
        assert len(regs["otherworld_backgrounds"]) == 10
        assert len(regs["otherworld_traits"]) == 6

        # Create High Fantasy world (otherworld_enabled defaults True) & awaken 20 citizens
        created = client.post(
            "/api/worlds",
            json={"name": "Hall Test Realm", "seed": "HALL-V09-01", "world_theme": "high_fantasy_isekai"},
        )
        assert created.status_code == 201
        w = created.json()["world"]
        wid = w["id"]
        assert w["otherworld_enabled"] is True
        assert w["observer_mode"] == "observe_only"

        aw = client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 20, "allocation_mode": "balanced", "confirmed": True},
        )
        assert aw.status_code == 200

        # Fresh Lv.1 world has zero Labyrinth conquerors and zero fabricated adventurers
        hall_empty_lab = client.get("/api/worlds/active/hall-of-legends?category=labyrinth_conquerors").json()
        assert hall_empty_lab == []

        # Observe Only MUST return HTTP 403 on intervention attempt
        r403 = client.post(
            f"/api/worlds/{wid}/interventions",
            json={"intervention_type": "summon_otherworlder", "confirmed": True},
        )
        assert r403.status_code == 403

        # Seed genuine multi-generational family, organic distinguished citizen, and historic artifact with provenance
        eng = app.state.engine
        c0 = eng._living_citizens[0]
        c1 = eng._living_citizens[1]
        c0.level = 6
        c0.quests_completed = 3
        c0.monsters_defeated = 5
        c0.adventurer_rank = "C"
        c0.magical_awakened = True
        c0.primary_discipline = "arcane"
        c0.spells_cast_count = 14
        c0.progression.titles.extend(["Trailblazer", "Arcane Scholar"])

        fam = FamilyState(
            id="fam-hall-1",
            surname="Aurelius",
            species_id=c0.species_id,
            founded_tick=0,
            founder_a_id=c0.id,
        )
        eng._bloodlines_system.families[fam.id] = fam
        c0.family_id = fam.id
        c1.family_id = fam.id
        c1.progression.generation = 2
        c1.mother_id = c0.id
        c1.level = 3

        sett = SettlementData(
            id="sett-hall-1",
            world_id=wid,
            name="Solstice Keep",
            x=c0.x,
            y=c0.y,
            founded_tick=0,
            leader_id=c0.id,
            founder_ids=[c0.id],
            resident_count=8,
            leadership_history=[
                LeadershipHistoryEntry(
                    tick=0,
                    leader_id=c0.id,
                    leader_name=c0.name,
                    governance_type="informal_leadership",
                    reason="Founding stewardship",
                )
            ],
        )
        eng._settlement_system.settlements[sett.id] = sett
        eng._governance_system.polities["pol-hall-1"] = PolityData(
            id="pol-hall-1",
            world_id=wid,
            name="Kingdom of Solstice",
            polity_type="kingdom",
            capital_settlement_id=sett.id,
            leader_id=c0.id,
            leader_name=c0.name,
            founded_tick=0,
            member_settlement_ids=[sett.id],
            total_population=8,
        )

        relic = ItemInstance(
            id="item-relic-1",
            world_id=wid,
            template_id="iron_sword",
            name="Dawnblade of Solstice",
            category="weapon",
            equip_slot="weapon",
            icon="⚔",
            rarity="legendary",
            quality=98,
            durability=95.0,
            max_durability=100.0,
            creator_id=c0.id,
            creator_name=c0.name,
            owner_type="citizen",
            owner_id=c1.id,
            created_tick=10,
            cultural_significance="historic_relic",
            provenance=[
                ItemProvenanceEntry(tick=10, event=f"Forged by {c0.name} at Solstice Keep."),
                ItemProvenanceEntry(tick=50, event=f"Bequeathed to heir {c1.name}."),
            ],
        )
        eng._crafting_system.items[relic.id] = relic

        # Unlock Intervention Mode and summon an Observer-Influenced Otherworlder
        unlock = client.post(
            f"/api/worlds/{wid}/observer-mode",
            json={"observer_mode": "intervention_enabled", "confirmed": True},
        )
        assert unlock.status_code == 200
        assert unlock.json()["observer_mode"] == "intervention_enabled"

        summ = client.post(
            f"/api/worlds/{wid}/interventions",
            json={
                "intervention_type": "summon_otherworlder",
                "x": c0.x,
                "y": c0.y,
                "background_id": "civil_surveyor",
                "confirmed": True,
            },
        )
        assert summ.status_code == 200
        summoned_id = summ.json()["target_id"]
        assert summoned_id is not None

        # Otherworlder Registry API check
        ow_list = client.get("/api/worlds/active/otherworlders").json()
        assert len(ow_list) == 1
        assert ow_list[0]["citizen_id"] == summoned_id
        assert ow_list[0]["observer_influenced"] is True
        assert ow_list[0]["background_name"] == "Civil Surveyor"

        # Hall of Legends: All vs. Pure Organic Only
        hall_all = client.get("/api/worlds/active/hall-of-legends").json()
        cats = {e["category"] for e in hall_all}
        assert "notable_citizens" in cats
        assert "rulers_and_founders" in cats
        assert "great_bloodlines" in cats
        assert "renowned_adventurers" in cats
        assert "archmages_and_scholars" in cats
        assert "historic_artifacts" in cats
        assert "fallen_heroes_and_otherworlders" in cats

        # Artifact provenance preserved verbatim
        art_entry = next(e for e in hall_all if e["entity_id"] == relic.id)
        assert len(art_entry["details"]["provenance"]) == 2
        assert "Dawnblade" in art_entry["name"]

        # Pure Organic filter excludes the observer-summoned Otherworlder while preserving organic heroes
        hall_org = client.get("/api/worlds/active/hall-of-legends?organic_only=true").json()
        assert all(e["origin_purity"] == "organic" for e in hall_org)
        assert not any(e["entity_id"] == summoned_id for e in hall_org)
        assert any(e["entity_id"] == c0.id for e in hall_org)

        # Bloodline Lineage Summary & Cross-Generational Follow recommendation
        lin = client.get(f"/api/worlds/active/bloodlines/{fam.id}/lineage-summary").json()
        assert lin["surname"] == "Aurelius"
        assert lin["max_generation"] == 2
        assert lin["living_count"] == 2
        assert lin["recommended_follow_citizen_id"] == c1.id  # Gen 2 living heir prioritized!
        assert any("Dawnblade" in h for h in lin["heirlooms"])

        # Chronicle generation + Ollama endpoints
        chr_resp = client.post(
            f"/api/worlds/{wid}/chronicles/generate",
            json={"scope": "era", "style": "chronicler_annals", "use_ollama": False},
        )
        assert chr_resp.status_code == 200
        assert chr_resp.json()["contains_interventions"] is True
        assert len(client.get("/api/worlds/active/chronicles").json()) == 1

        oll_st = client.get("/api/narration/ollama/status").json()
        assert oll_st["enabled"] is False
        assert oll_st["read_only_enforced"] is True

        # Non-localhost Ollama rejected with HTTP 400
        bad_oll = client.post(
            "/api/narration/ollama/config",
            json={"enabled": True, "base_url": "https://api.external.example", "model": "llama3.2"},
        )
        assert bad_oll.status_code == 400
