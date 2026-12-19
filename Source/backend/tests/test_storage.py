"""Tests for SQLite persistence fidelity, listing, saving, and deletion."""

from pathlib import Path

from app.simulation.world_gen import generate_world
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_sqlite_create_save_reload_and_delete(tmp_path: Path) -> None:
    db_file = tmp_path / "test_prometheus.db"
    db = Database(db_path=db_file)
    repo = WorldRepository(db=db)

    generated = generate_world(seed="PERSIST-SEED-77")
    metadata, events = repo.create_world(name="Kepler-442", generated=generated)

    assert metadata.name == "Kepler-442"
    assert metadata.seed == "PERSIST-SEED-77"
    assert metadata.world_hash == generated.world_hash
    assert len(events) == 1
    assert events[0].category == "GENESIS"

    # Update tick and save progress
    saved = repo.save_world_progress(metadata.id, current_tick=125, log_event=True)
    assert saved is not None
    saved_meta, saved_events = saved
    assert saved_meta.current_tick == 125
    assert len(saved_events) == 2

    # Reload via a brand-new Database instance to confirm disk durability
    db_reopened = Database(db_path=db_file)
    repo_reopened = WorldRepository(db=db_reopened)

    listed = repo_reopened.list_worlds()
    assert len(listed) == 1
    assert listed[0].id == metadata.id
    assert listed[0].current_tick == 125

    loaded = repo_reopened.get_world(metadata.id)
    assert loaded is not None
    loaded_meta, loaded_tiles, loaded_events = loaded
    assert loaded_meta.world_hash == generated.world_hash
    assert loaded_meta.current_tick == 125
    assert loaded_tiles == generated.tiles
    assert len(loaded_events) == 2

    # Delete world and confirm cascade removal
    assert repo_reopened.delete_world(metadata.id) is True
    assert repo_reopened.get_world(metadata.id) is None
    assert repo_reopened.list_worlds() == []
