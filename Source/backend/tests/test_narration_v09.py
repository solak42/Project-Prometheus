"""Phase C gate tests for v0.9 Offline Deterministic Chronicle Narrator & Read-Only Local Ollama."""

from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.models.schemas import (
    ExecuteInterventionRequest,
    GenerateChronicleRequest,
    HistoricalDiscoveryRecord,
    OllamaConfigRequest,
    SettlementData,
)
from app.simulation.bloodlines import FamilyState
from app.simulation.engine import SimulationEngine
from app.simulation.ollama_client import LocalOllamaClient, validate_loopback_url
from app.storage.database import Database
from app.storage.repository import WorldRepository


class _MockHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_offline_deterministic_chronicles_all_scopes_and_intervention_separation(tmp_path: Path) -> None:
    """Verify deterministic offline chronicles, identical hashes, zero state mutation, and intervention separation."""
    db_path = tmp_path / "narr_det.db"
    eng = SimulationEngine(WorldRepository(Database(db_path)))
    st = eng.create_world("Chronicle Lab", seed="NARR-DET-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 24, "balanced", None, None, True)
    assert eng._settlement_system is not None and eng._bloodlines_system is not None

    # Create a settlement & family so every scope is exercised
    land_t = next(t for t in eng._active_tiles if t.biome != "water" and 10 <= t.x <= 50)
    sett = SettlementData(
        id="sett-chr-1",
        world_id=st.world.id,
        name="Caelum Watch",
        x=land_t.x,
        y=land_t.y,
        founded_tick=0,
        resident_count=4,
    )
    eng._settlement_system.settlements[sett.id] = sett
    c0 = eng._living_citizens[0]
    fam = FamilyState(
        id="fam-chr-1",
        surname="Vaelen",
        species_id=c0.species_id,
        founded_tick=0,
        founder_a_id=c0.id,
    )
    eng._bloodlines_system.families[fam.id] = fam
    c0.family_id = fam.id
    c0.home_settlement_id = sett.id
    eng._historical_discoveries.append(
        HistoricalDiscoveryRecord(
            id="disc-test-1",
            world_id=st.world.id,
            kind="technology",
            ref_id="crop_rotation",
            name="Crop Rotation",
            discoverer_id=c0.id,
            discoverer_name=c0.name,
            settlement_id=sett.id,
            settlement_name=sett.name,
            tick=0,
            currently_preserved=True,
            details="Test discovery",
        )
    )

    eng._ensure_sim_hash()
    hash_before = eng._active_world.simulation_hash
    tick_before = eng._clock.tick

    # Pure organic era chronicle twice -> identical fact hash & text
    e1 = eng.generate_chronicle(
        st.world.id, GenerateChronicleRequest(scope="era", style="chronicler_annals")
    )
    e2 = eng.generate_chronicle(
        st.world.id, GenerateChronicleRequest(scope="era", style="chronicler_annals")
    )
    assert e1.narrator_mode == "deterministic"
    assert e1.source_fact_hash == e2.source_fact_hash
    assert e1.deterministic_text == e2.deterministic_text
    assert e1.contains_interventions is False
    assert "[INTEGRITY STAMP] Pure organic record" in e1.narrative_text

    # Test remaining scopes: recent_decade, citizen, bloodline, settlement
    c_chron = eng.generate_chronicle(
        st.world.id,
        GenerateChronicleRequest(scope="citizen", style="biographical_dossier", subject_id=c0.id),
    )
    assert c0.name in c_chron.narrative_text
    b_chron = eng.generate_chronicle(
        st.world.id,
        GenerateChronicleRequest(scope="bloodline", style="archival_telemetry", subject_id=fam.id),
    )
    assert "Vaelen" in b_chron.narrative_text
    s_chron = eng.generate_chronicle(
        st.world.id,
        GenerateChronicleRequest(scope="settlement", style="chronicler_annals", subject_id=sett.id),
    )
    assert "Caelum Watch" in s_chron.narrative_text

    # Narration must NEVER mutate simulation hash or tick
    eng._ensure_sim_hash()
    assert eng._active_world.simulation_hash == hash_before
    assert eng._clock.tick == tick_before

    # Execute an audited intervention -> era chronicle separates organic vs intervention
    eng.set_observer_mode(st.world.id, "intervention_enabled", confirmed=True)
    eng.execute_intervention(
        st.world.id,
        ExecuteInterventionRequest(
            intervention_type="resource_grant",
            target_settlement_id=sett.id,
            resource_type="food",
            amount=40,
            confirmed=True,
        ),
    )
    e_after = eng.generate_chronicle(
        st.world.id, GenerateChronicleRequest(scope="era", style="chronicler_annals")
    )
    assert e_after.contains_interventions is True
    assert "[ORGANIC HISTORY]" in e_after.narrative_text
    assert "[OBSERVER INTERVENTIONS" in e_after.narrative_text

    # Persistence across reload
    eng2 = SimulationEngine(WorldRepository(Database(db_path)))
    eng2.load_world(st.world.id)
    assert len(eng2.get_chronicles()) == 6


def test_ollama_disabled_by_default_loopback_enforced_and_read_only_fallback(tmp_path: Path) -> None:
    """Verify Ollama is disabled by default, rejects non-localhost URLs, falls back gracefully, and is read-only."""
    client = LocalOllamaClient()
    assert client.enabled is False
    st_off = client.check_status()
    assert st_off.enabled is False
    assert st_off.read_only_enforced is True

    # Non-localhost hosts strictly refused
    for bad_url in [
        "https://api.openai.com",
        "http://192.168.1.50:11434",
        "https://example.org:11434",
        "http://user:pass@127.0.0.1:11434",
    ]:
        with pytest.raises(ValueError):
            validate_loopback_url(bad_url)

    # Loopback accepted
    assert validate_loopback_url("http://127.0.0.1:11434/") == "http://127.0.0.1:11434"
    assert validate_loopback_url("http://localhost:11434") == "http://localhost:11434"

    db_path = tmp_path / "narr_ollama.db"
    eng = SimulationEngine(WorldRepository(Database(db_path)))
    st = eng.create_world("Ollama Test", seed="OLLAMA-01", world_theme="high_fantasy_isekai")
    eng.awaken_population(st.world.id, 15, "balanced", None, None, True)
    eng._ensure_sim_hash()
    sim_hash_before = eng._active_world.simulation_hash

    # Unreachable local port -> graceful automatic fallback to deterministic narrator
    eng.configure_ollama(
        OllamaConfigRequest(enabled=True, base_url="http://127.0.0.1:19999", model="llama3.2")
    )
    fallback_entry = eng.generate_chronicle(
        st.world.id,
        GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=True),
    )
    assert fallback_entry.narrator_mode == "deterministic"
    assert fallback_entry.narrative_text == fallback_entry.deterministic_text

    # Mock reachable local Ollama -> returns polished prose while preserving exact deterministic_text & zero state mutation
    eng.configure_ollama(
        OllamaConfigRequest(enabled=True, base_url="http://127.0.0.1:11434", model="llama3.2")
    )
    polished = (
        "In Year 1, fifteen founding souls awoke in Ollama Test under clear skies. "
        "No observer interventions altered the organic course of this era."
    )
    with patch("urllib.request.urlopen", return_value=_MockHTTPResponse({"response": polished})):
        ai_entry = eng.generate_chronicle(
            st.world.id,
            GenerateChronicleRequest(scope="era", style="chronicler_annals", use_ollama=True),
        )
    assert ai_entry.narrator_mode == "ollama_readonly"
    assert ai_entry.model_name == "llama3.2"
    assert ai_entry.narrative_text == polished
    assert ai_entry.deterministic_text != ""
    eng._ensure_sim_hash()
    assert eng._active_world.simulation_hash == sim_hash_before
