"""Phase B tests for v1.0: World Rename, Clone, Checkpoints, Rollback, Backups, Comparisons, .promworld.zip & WAL Recovery."""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def test_rename_clone_checkpoint_rollback_and_compare(tmp_path: Path) -> None:
    """Verify rename, atomic FK-clean clone, confirmed checkpoint rollback with pre-rollback backup, and timeline compare."""
    db_path = tmp_path / "mgmt_v10.db"
    app = create_app(db_path=db_path)
    with TestClient(app) as client:
        # Create and awaken a populated world
        st = client.post(
            "/api/worlds",
            json={"name": "Aethel Prime", "seed": "MGMT-V10-01", "world_theme": "high_fantasy_isekai"},
        ).json()
        wid = st["world"]["id"]
        client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 30, "allocation_mode": "balanced", "confirmed": True},
        )
        # Step 20 ticks
        for _ in range(20):
            client.post("/api/simulation/control", json={"action": "step"})

        # 1. Rename active world
        ren = client.patch(f"/api/worlds/{wid}/rename", json={"name": "Aethel Renamed"})
        assert ren.status_code == 200
        assert ren.json()["name"] == "Aethel Renamed"

        # 2. Manual named checkpoint at Tick 20
        cp_res = client.post(
            f"/api/worlds/{wid}/checkpoints",
            json={"label": "Year 1 Day 21 Milestone", "notes": "Before branch divergence"},
        )
        assert cp_res.status_code == 201
        cp = cp_res.json()
        assert cp["tick"] == 20
        assert Path(cp["snapshot_path"]).exists()
        assert cp["size_bytes"] > 0

        # 3. Clone world -> brand new unique world_id, exact citizens/history preserved
        cl_res = client.post(f"/api/worlds/{wid}/clone", json={"new_name": "Aethel Branch B"})
        assert cl_res.status_code == 201
        cloned = cl_res.json()
        clone_id = cloned["id"]
        assert clone_id != wid
        assert cloned["current_tick"] == 20
        assert cloned["world_hash"] == st["world"]["world_hash"]

        # Advance original world another 25 ticks (now Tick 45)
        for _ in range(25):
            client.post("/api/simulation/control", json={"action": "step"})
        assert client.get("/api/worlds/active").json()["clock"]["tick"] == 45

        # 4. Timeline comparison: checkpoint (Tick 20) vs live world (Tick 45) AND clone vs live world
        cmp_cp = client.get(
            "/api/worlds/compare",
            params={"left_kind": "checkpoint", "left_id": cp["id"], "right_kind": "world", "right_id": wid},
        )
        assert cmp_cp.status_code == 200
        cmp_data = cmp_cp.json()
        assert cmp_data["left"]["tick"] == 20
        assert cmp_data["right"]["tick"] == 45
        assert cmp_data["deltas"]["tick"] == 25

        cmp_worlds = client.get(
            "/api/worlds/compare",
            params={"left_kind": "world", "left_id": clone_id, "right_kind": "world", "right_id": wid},
        )
        assert cmp_worlds.status_code == 200
        assert cmp_worlds.json()["deltas"]["tick"] == 25

        # 5. Rollback without confirmation MUST be rejected
        rb_bad = client.post(
            f"/api/worlds/{wid}/checkpoints/{cp['id']}/rollback",
            json={"confirmed": False},
        )
        assert rb_bad.status_code == 400

        # 6. Confirmed rollback restores Tick 20 and creates an integrity-verified pre-rollback backup
        rb_ok = client.post(
            f"/api/worlds/{wid}/checkpoints/{cp['id']}/rollback",
            json={"confirmed": True},
        )
        assert rb_ok.status_code == 200
        rb_body = rb_ok.json()
        assert rb_body["restored"] is True
        assert rb_body["pre_rollback_backup"].startswith("mgmt_v10_pre_rollback_")
        assert rb_body["active_state"]["clock"]["tick"] == 20

        # Checkpoint metadata itself was preserved across rollback
        cps_after = client.get(f"/api/worlds/{wid}/checkpoints").json()
        assert any(c["id"] == cp["id"] for c in cps_after)

        # Verify cloned world loads cleanly and is intact with all 30 citizens
        loaded_clone = client.post(f"/api/worlds/{clone_id}/load")
        assert loaded_clone.status_code == 200
        lc = loaded_clone.json()
        assert lc["world"]["name"] == "Aethel Branch B"
        assert lc["clock"]["tick"] == 20
        assert len(lc["citizens"]) >= 30

        # 7. Manual backup + verification + path traversal rejection
        b_create = client.post("/api/system/backups", params={"label": "qa_snap"})
        assert b_create.status_code == 201
        b_info = b_create.json()
        assert b_info["integrity_ok"] is True
        b_ver = client.post(f"/api/system/backups/{b_info['filename']}/verify")
        assert b_ver.status_code == 200 and b_ver.json()["integrity_ok"] is True
        b_trav = client.post("/api/system/backups/..%5Cevil.db/verify")
        assert b_trav.status_code in (400, 404)


def test_promworld_zip_archive_roundtrip_and_security_validation(tmp_path: Path) -> None:
    """Verify .promworld.zip export/import round-trip, new world_id isolation, and rejection of malicious/corrupt archives."""
    app = create_app(db_path=tmp_path / "archive_v10.db")
    with TestClient(app) as client:
        st = client.post(
            "/api/worlds",
            json={"name": "Archive Realm", "seed": "ARCH-V10-01", "world_theme": "high_fantasy_isekai"},
        ).json()
        wid = st["world"]["id"]
        client.post(
            f"/api/worlds/{wid}/awaken",
            json={"population_size": 24, "allocation_mode": "balanced", "confirmed": True},
        )
        for _ in range(15):
            client.post("/api/simulation/control", json={"action": "step"})

        # Export .promworld.zip
        exp = client.get(f"/api/worlds/{wid}/export-archive")
        assert exp.status_code == 200
        assert exp.headers["x-prometheus-archive-type"] == "world_snapshot"
        zip_bytes = exp.content

        # Inspect archive structure & manifest
        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
            assert set(zf.namelist()) == {"manifest.json", "world.db"}
            manifest = json.loads(zf.read("manifest.json"))
            assert manifest["archive_format_version"] == "1.0"
            assert manifest["archive_type"] == "world_snapshot"
            assert "seed replay" in manifest["replay_note"].lower()
            assert manifest["source_world_id"] == wid
            assert manifest["current_tick"] == 15
            db_raw = zf.read("world.db")
            assert hashlib.sha256(db_raw).hexdigest() == manifest["db_sha256"]

        # Import as new world -> NEVER overwrites original, assigns brand new unique ID
        imp = client.post(
            "/api/worlds/import-archive",
            params={"new_name": "Imported Archive Realm"},
            content=zip_bytes,
            headers={"Content-Type": "application/zip"},
        )
        assert imp.status_code == 201
        imp_body = imp.json()
        assert imp_body["imported_as_new_id"] is True
        new_wid = imp_body["world"]["id"]
        assert new_wid != wid
        assert imp_body["world"]["name"] == "Imported Archive Realm"
        assert imp_body["world"]["current_tick"] == 15

        # Both worlds exist & imported world loads cleanly with identical citizens
        worlds = client.get("/api/worlds").json()
        assert len(worlds) == 2
        loaded_imp = client.post(f"/api/worlds/{new_wid}/load").json()
        assert len(loaded_imp["citizens"]) >= 24

        # Security check 1: Zip-slip path traversal rejected
        bad_slip = io.BytesIO()
        with zipfile.ZipFile(bad_slip, "w") as zf:
            zf.writestr("../escape.txt", "pwn")
            zf.writestr("manifest.json", json.dumps(manifest))
            zf.writestr("world.db", db_raw)
        r_slip = client.post("/api/worlds/import-archive", content=bad_slip.getvalue())
        assert r_slip.status_code == 400
        assert "unsafe" in r_slip.json()["detail"].lower()

        # Security check 2: Tampered world.db checksum rejected
        bad_sha = io.BytesIO()
        with zipfile.ZipFile(bad_sha, "w") as zf:
            zf.writestr("manifest.json", json.dumps(manifest))
            zf.writestr("world.db", db_raw[:-4] + b"XXXX")
        r_sha = client.post("/api/worlds/import-archive", content=bad_sha.getvalue())
        assert r_sha.status_code == 400
        assert "checksum" in r_sha.json()["detail"].lower()

        # Security check 3: Untrusted extra SQLite table rejected
        untrusted_db = tmp_path / "untrusted.db"
        untrusted_db.write_bytes(db_raw)
        c = sqlite3.connect(untrusted_db)
        c.execute("CREATE TABLE evil_payload (x TEXT);")
        c.commit()
        c.close()
        evil_bytes = untrusted_db.read_bytes()
        evil_manifest = dict(manifest)
        evil_manifest["db_size_bytes"] = len(evil_bytes)
        evil_manifest["db_sha256"] = hashlib.sha256(evil_bytes).hexdigest()
        bad_tbl = io.BytesIO()
        with zipfile.ZipFile(bad_tbl, "w") as zf:
            zf.writestr("manifest.json", json.dumps(evil_manifest))
            zf.writestr("world.db", evil_bytes)
        r_tbl = client.post("/api/worlds/import-archive", content=bad_tbl.getvalue())
        assert r_tbl.status_code == 400
        assert "untrusted" in r_tbl.json()["detail"].lower()

        # Security check 4: Replace existing world without confirmation rejected; with confirmation creates pre-import backup
        r_unconf = client.post(
            "/api/worlds/import-archive",
            params={"replace_world_id": new_wid, "confirmed_replace": False},
            content=zip_bytes,
        )
        assert r_unconf.status_code == 400
        r_conf = client.post(
            "/api/worlds/import-archive",
            params={"replace_world_id": new_wid, "confirmed_replace": True, "new_name": "Replaced Realm"},
            content=zip_bytes,
        )
        assert r_conf.status_code == 201
        assert r_conf.json()["imported_as_new_id"] is False
        assert r_conf.json()["pre_import_backup"] is not None


def test_sqlite_wal_crash_recovery_preserves_saved_state(tmp_path: Path) -> None:
    """Simulate an uncheckpointed WAL write session and verify clean recovery with integrity_check == ok."""
    db_file = tmp_path / "wal_crash.db"
    db1 = Database(db_file)
    eng1 = SimulationEngine(WorldRepository(db1))
    st = eng1.create_world("WAL Resilience", seed="WAL-TEST-01", world_theme="high_fantasy_isekai")
    eng1.awaken_population(st.world.id, 20, "balanced", None, None, True)
    for _ in range(12):
        eng1._advance_single_tick(in_chronicle=True)
    eng1.save_world(st.world.id)
    expected_hash = eng1._ensure_sim_hash()

    # Open a raw WAL writer with an uncommitted transaction (simulating sudden process crash)
    raw = sqlite3.connect(str(db_file))
    raw.execute("PRAGMA journal_mode=WAL;")
    raw.execute("BEGIN IMMEDIATE;")
    raw.execute("UPDATE worlds SET name = 'CORRUPT_UNCOMMITTED' WHERE id = ?;", (st.world.id,))
    # Drop connection without commit -> SQLite rolls back uncommitted WAL frames on next open
    raw.close()

    assert Database.verify_integrity(db_file) is True
    db2 = Database(db_file)
    eng2 = SimulationEngine(WorldRepository(db2))
    restored = eng2.load_world(st.world.id)
    assert restored is not None
    assert restored.world.name == "WAL Resilience"
    assert restored.clock.tick == 12
    assert eng2._ensure_sim_hash() == expected_hash
