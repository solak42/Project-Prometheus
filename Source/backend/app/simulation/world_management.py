"""World management, cloning, checkpoints, backups, timeline comparison & portable .promworld.zip archives (v1.0)."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import sqlite3
import tempfile
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.config import (
    ALLOWED_WORLD_SIZES,
    APP_VERSION,
    ARCHIVE_FORMAT_VERSION,
    ARCHIVE_MAX_BYTES,
    DAYS_PER_YEAR,
)
from app.models.schemas import (
    BackupInfoData,
    ImportArchiveResponse,
    TimelineComparisonResponse,
    TimelineComparisonSnapshot,
    WorldArchiveManifest,
    WorldCheckpointData,
    WorldMetadata,
)
from app.storage.database import Database, SCHEMA_VERSION, utc_now_iso
from app.storage.repository import WorldRepository

# Tables with AUTOINCREMENT integer `id` PKs (omit `id` when inserting into a shared multi-world DB)
_AUTOINC_ID_TABLES: Set[str] = {
    "world_events",
    "climate_history",
    "notifications",
    "population_history",
    "market_transactions",
}

# Local-instance metadata tables excluded from world clones and portable snapshots
_EXCLUDED_TABLES: Set[str] = {
    "schema_migrations",
    "sqlite_sequence",
    "world_checkpoints",
}


class WorldManagementService:
    """Atomic, FK-verified world operations: rename, clone, checkpoints, rollback, backups, compare, archives."""

    def __init__(self, db: Database, repo: WorldRepository) -> None:
        self._db = db
        self._repo = repo
        self._checkpoints_dir = self._db.db_path.parent / "checkpoints"
        self._backups_dir = self._db.db_path.parent / "backups"
        self._checkpoints_dir.mkdir(parents=True, exist_ok=True)
        self._backups_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Internal Schema Introspection & Atomic Single-World Copy Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _discover_world_child_tables(conn: sqlite3.Connection) -> List[Tuple[str, List[str]]]:
        """Discover every table that carries a `world_id` column (excluding local-only checkpoint/meta tables)."""
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
        ).fetchall()
        result: List[Tuple[str, List[str]]] = []
        for r in rows:
            tname = str(r["name"])
            if tname == "worlds" or tname in _EXCLUDED_TABLES or tname.startswith("sqlite_"):
                continue
            cols = [str(c["name"]) for c in conn.execute(f"PRAGMA table_info({tname});").fetchall()]
            if "world_id" in cols:
                result.append((tname, cols))
        return result

    @staticmethod
    def _allowed_schema_tables(conn: sqlite3.Connection) -> Set[str]:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()
        return {str(r["name"]) for r in rows}

    def _compute_world_snapshot_metrics(
        self, conn: sqlite3.Connection, world_id: str, kind: str = "world", label_override: Optional[str] = None, ref_id: Optional[str] = None
    ) -> TimelineComparisonSnapshot:
        w = conn.execute("SELECT * FROM worlds WHERE id = ?;", (world_id,)).fetchone()
        if w is None:
            raise KeyError(f"World '{world_id}' not found.")

        def _scalar(sql: str, params: Tuple[Any, ...]) -> int:
            try:
                row = conn.execute(sql, params).fetchone()
                return int(row[0]) if row and row[0] is not None else 0
            except sqlite3.OperationalError:
                return 0

        tick = int(w["current_tick"])
        year = (tick // DAYS_PER_YEAR) + 1
        living = _scalar("SELECT COUNT(*) FROM citizens WHERE world_id = ? AND life_status = 'alive';", (world_id,))
        deceased = _scalar("SELECT COUNT(*) FROM citizens WHERE world_id = ? AND life_status != 'alive';", (world_id,))
        families = _scalar("SELECT COUNT(*) FROM families WHERE world_id = ?;", (world_id,))

        # Compute max generation from progression_json safely
        max_gen = 0
        try:
            for crow in conn.execute("SELECT progression_json FROM citizens WHERE world_id = ?;", (world_id,)).fetchall():
                try:
                    p = json.loads(crow["progression_json"])
                    g = int(p.get("generation", 1))
                    if g > max_gen:
                        max_gen = g
                except Exception:
                    pass
        except sqlite3.OperationalError:
            pass

        setts_active = _scalar("SELECT COUNT(*) FROM settlements WHERE world_id = ? AND status != 'abandoned';", (world_id,))
        blds_complete = _scalar("SELECT COUNT(*) FROM buildings WHERE world_id = ? AND status IN ('complete', 'damaged');", (world_id,))
        polities = _scalar("SELECT COUNT(*) FROM polities WHERE world_id = ? AND status = 'active';", (world_id,))
        guilds = _scalar("SELECT COUNT(*) FROM guilds WHERE world_id = ? AND member_count > 0;", (world_id,))
        awakened_mages = _scalar(
            "SELECT COUNT(*) FROM citizens WHERE world_id = ? AND life_status = 'alive' AND magical_awakened = 1;",
            (world_id,),
        )
        otherworlders_total = _scalar(
            "SELECT COUNT(*) FROM citizens WHERE world_id = ? AND origin_kind != 'native';",
            (world_id,),
        )
        completed_quests = _scalar(
            "SELECT COUNT(*) FROM quests WHERE world_id = ? AND status = 'completed';",
            (world_id,),
        )
        total_copper = (
            _scalar("SELECT COALESCE(SUM(copper_balance), 0) FROM citizens WHERE world_id = ?;", (world_id,))
            + _scalar("SELECT COALESCE(SUM(treasury_copper), 0) FROM families WHERE world_id = ?;", (world_id,))
            + _scalar("SELECT COALESCE(SUM(treasury_copper), 0) FROM settlements WHERE world_id = ?;", (world_id,))
            + _scalar("SELECT COALESCE(SUM(treasury_copper), 0) FROM guilds WHERE world_id = ?;", (world_id,))
            + _scalar("SELECT COALESCE(SUM(purse_copper), 0) FROM caravans WHERE world_id = ? AND status IN ('outbound', 'returning');", (world_id,))
            + _scalar("SELECT COALESCE(SUM(copper_balance), 0) FROM unclaimed_estates WHERE world_id = ? AND status = 'unclaimed';", (world_id,))
            + _scalar("SELECT COALESCE(SUM(escrow_copper), 0) FROM quests WHERE world_id = ? AND status IN ('open', 'accepted');", (world_id,))
            + _scalar("SELECT COALESCE(SUM(loot_copper), 0) FROM adventurer_parties WHERE world_id = ? AND status != 'disbanded';", (world_id,))
        )
        hall_entries = _scalar("SELECT COUNT(*) FROM hall_of_legends_entries WHERE world_id = ?;", (world_id,))
        interventions = _scalar("SELECT COUNT(*) FROM observer_interventions WHERE world_id = ?;", (world_id,))

        return TimelineComparisonSnapshot(
            ref_id=ref_id or world_id,
            label=label_override or str(w["name"]),
            kind=kind,  # type: ignore[arg-type]
            tick=tick,
            year=year,
            width=int(w["width"]),
            height=int(w["height"]),
            world_theme=str(w["world_theme"]),
            living=living,
            deceased=deceased,
            families=families,
            max_generation=max_gen,
            settlements_active=setts_active,
            buildings_complete=blds_complete,
            polities=polities,
            guilds=guilds,
            awakened_mages=awakened_mages,
            otherworlders_total=otherworlders_total,
            completed_quests=completed_quests,
            total_currency_copper=total_copper,
            hall_entries=hall_entries,
            interventions=interventions,
            simulation_hash=str(w["simulation_hash"] or ""),
        )

    def _export_single_world_db(self, world_id: str, dest_path: Path) -> Tuple[Dict[str, Any], Dict[str, int]]:
        """
        Extract a single world cleanly into a brand-new standalone Schema v10 SQLite file,
        vacuum it, and verify integrity + 0 FK violations.
        Returns (world_row_dict, table_counts).
        """
        if dest_path.exists():
            dest_path.unlink()
        dest_db = Database(dest_path)
        table_counts: Dict[str, int] = {}

        with self._db.lock:
            src = self._db.connect()
            dst = dest_db.connect()
            try:
                world_row = src.execute("SELECT * FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                if world_row is None:
                    raise KeyError(f"World '{world_id}' not found.")

                world_cols = [str(c["name"]) for c in src.execute("PRAGMA table_info(worlds);").fetchall()]
                child_tables = self._discover_world_child_tables(src)

                with dst:
                    placeholders = ", ".join("?" for _ in world_cols)
                    col_list = ", ".join(world_cols)
                    dst.execute(
                        f"INSERT INTO worlds ({col_list}) VALUES ({placeholders});",
                        tuple(world_row[c] for c in world_cols),
                    )
                    table_counts["worlds"] = 1

                    for tname, cols in child_tables:
                        rows = src.execute(
                            f"SELECT {', '.join(cols)} FROM {tname} WHERE world_id = ?;",
                            (world_id,),
                        ).fetchall()
                        table_counts[tname] = len(rows)
                        if not rows:
                            continue
                        ph = ", ".join("?" for _ in cols)
                        dst.executemany(
                            f"INSERT INTO {tname} ({', '.join(cols)}) VALUES ({ph});",
                            [tuple(r[c] for c in cols) for r in rows],
                        )

                fk_errs = dst.execute("PRAGMA foreign_key_check;").fetchall()
                if fk_errs:
                    raise RuntimeError(f"Exported world DB failed foreign_key_check ({len(fk_errs)} violations).")
                # Switch journal to DELETE & VACUUM so the standalone file is completely self-contained (no -wal/-shm)
                dst.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                dst.execute("PRAGMA journal_mode = DELETE;")
                dst.execute("VACUUM;")
                world_dict = {c: world_row[c] for c in world_cols}
            finally:
                dst.close()
                src.close()

        if not Database.verify_integrity(dest_path):
            raise RuntimeError(f"Standalone world snapshot failed PRAGMA integrity_check: {dest_path}")
        return world_dict, table_counts

    def _copy_world_from_conn(
        self,
        src: sqlite3.Connection,
        dst: sqlite3.Connection,
        source_world_id: str,
        target_world_id: str,
        target_name: Optional[str] = None,
        replace_existing: bool = False,
        refresh_timestamps: bool = False,
    ) -> None:
        """
        Copy a complete world from `src` to `dst` under `target_world_id` inside caller's transaction.
        Preserves all internal entity IDs, ancestry, relationships, provenance, and histories.
        """
        src_world = src.execute("SELECT * FROM worlds WHERE id = ?;", (source_world_id,)).fetchone()
        if src_world is None:
            raise KeyError(f"Source world '{source_world_id}' not found.")

        dst_world_cols = [str(c["name"]) for c in dst.execute("PRAGMA table_info(worlds);").fetchall()]
        src_world_cols = {str(c["name"]) for c in src.execute("PRAGMA table_info(worlds);").fetchall()}
        shared_world_cols = [c for c in dst_world_cols if c in src_world_cols]
        now = utc_now_iso()

        if replace_existing:
            # Preserve world_checkpoints rows while replacing all world-scoped simulation tables
            saved_cps = dst.execute(
                "SELECT * FROM world_checkpoints WHERE world_id = ?;",
                (target_world_id,),
            ).fetchall()
            cp_cols = [str(c["name"]) for c in dst.execute("PRAGMA table_info(world_checkpoints);").fetchall()]
            dst.execute("DELETE FROM worlds WHERE id = ?;", (target_world_id,))
        else:
            saved_cps = []
            cp_cols = []

        w_values = []
        for c in shared_world_cols:
            if c == "id":
                w_values.append(target_world_id)
            elif c == "name" and target_name is not None:
                w_values.append(target_name)
            elif c == "created_at" and refresh_timestamps:
                w_values.append(now)
            elif c == "updated_at" and refresh_timestamps:
                w_values.append(now)
            else:
                w_values.append(src_world[c])

        dst.execute(
            f"INSERT INTO worlds ({', '.join(shared_world_cols)}) VALUES ({', '.join('?' for _ in shared_world_cols)});",
            tuple(w_values),
        )

        dst_child_tables = self._discover_world_child_tables(dst)
        src_tables = self._allowed_schema_tables(src)

        for tname, dst_cols in dst_child_tables:
            if tname not in src_tables:
                continue
            src_cols = {str(c["name"]) for c in src.execute(f"PRAGMA table_info({tname});").fetchall()}
            copy_cols = [
                c
                for c in dst_cols
                if c in src_cols and not (tname in _AUTOINC_ID_TABLES and c == "id")
            ]
            if not copy_cols or "world_id" not in copy_cols:
                continue
            rows = src.execute(
                f"SELECT {', '.join(copy_cols)} FROM {tname} WHERE world_id = ?;",
                (source_world_id,),
            ).fetchall()
            if not rows:
                continue
            wid_idx = copy_cols.index("world_id")
            batch = []
            for r in rows:
                vals = [r[c] for c in copy_cols]
                vals[wid_idx] = target_world_id
                batch.append(tuple(vals))
            dst.executemany(
                f"INSERT INTO {tname} ({', '.join(copy_cols)}) VALUES ({', '.join('?' for _ in copy_cols)});",
                batch,
            )

        if replace_existing and saved_cps and cp_cols:
            dst.executemany(
                f"INSERT INTO world_checkpoints ({', '.join(cp_cols)}) VALUES ({', '.join('?' for _ in cp_cols)});",
                [tuple(r[c] for c in cp_cols) for r in saved_cps],
            )

    # ------------------------------------------------------------------
    # Public World Management Operations
    # ------------------------------------------------------------------

    def rename_world(self, world_id: str, new_name: str) -> WorldMetadata:
        clean = new_name.strip()
        if not clean or len(clean) > 64:
            raise ValueError("World name must be 1 to 64 non-empty characters.")
        with self._db.lock:
            conn = self._db.connect()
            try:
                row = conn.execute("SELECT name, current_tick FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                if row is None:
                    raise KeyError(f"World '{world_id}' not found.")
                old_name = str(row["name"])
                tick = int(row["current_tick"])
                now = utc_now_iso()
                with conn:
                    conn.execute(
                        "UPDATE worlds SET name = ?, updated_at = ? WHERE id = ?;",
                        (clean, now, world_id),
                    )
                    conn.execute(
                        """
                        INSERT INTO world_events (world_id, tick, category, message, created_at, source_kind)
                        VALUES (?, ?, 'RENAME', ?, ?, 'organic');
                        """,
                        (world_id, tick, f"World renamed from '{old_name}' to '{clean}'.", now),
                    )
            finally:
                conn.close()
        loaded = self._repo.get_world(world_id)
        if loaded is None:
            raise KeyError(f"World '{world_id}' not found after rename.")
        return loaded[0]

    def clone_world(self, source_world_id: str, new_name: str) -> WorldMetadata:
        clean = new_name.strip()
        if not clean or len(clean) > 64:
            raise ValueError("Cloned world name must be 1 to 64 non-empty characters.")
        new_world_id = str(uuid.uuid4())

        with self._db.lock:
            conn = self._db.connect()
            try:
                src_row = conn.execute("SELECT name, current_tick FROM worlds WHERE id = ?;", (source_world_id,)).fetchone()
                if src_row is None:
                    raise KeyError(f"Source world '{source_world_id}' not found.")
                src_name = str(src_row["name"])
                src_tick = int(src_row["current_tick"])
                with conn:
                    self._copy_world_from_conn(
                        src=conn,
                        dst=conn,
                        source_world_id=source_world_id,
                        target_world_id=new_world_id,
                        target_name=clean,
                        replace_existing=False,
                        refresh_timestamps=True,
                    )
                    conn.execute(
                        """
                        INSERT INTO world_events (world_id, tick, category, message, created_at, source_kind)
                        VALUES (?, ?, 'CLONE', ?, ?, 'organic');
                        """,
                        (
                            new_world_id,
                            src_tick,
                            f"World cloned from '{src_name}' ({source_world_id[:8]}) at tick {src_tick}.",
                            utc_now_iso(),
                        ),
                    )
                fk_errs = conn.execute("PRAGMA foreign_key_check;").fetchall()
                if fk_errs:
                    raise RuntimeError(f"World clone failed foreign_key_check ({len(fk_errs)} violations).")
            finally:
                conn.close()

        loaded = self._repo.get_world(new_world_id)
        if loaded is None:
            raise RuntimeError("Cloned world could not be read back from SQLite.")
        return loaded[0]

    def list_checkpoints(self, world_id: str) -> List[WorldCheckpointData]:
        with self._db.lock:
            conn = self._db.connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM world_checkpoints WHERE world_id = ? ORDER BY tick DESC, created_at DESC;",
                    (world_id,),
                ).fetchall()
            finally:
                conn.close()
        out: List[WorldCheckpointData] = []
        for r in rows:
            try:
                summary = json.loads(r["summary_json"] or "{}")
            except Exception:
                summary = {}
            out.append(
                WorldCheckpointData(
                    id=str(r["id"]),
                    world_id=str(r["world_id"]),
                    label=str(r["label"]),
                    tick=int(r["tick"]),
                    year=int(r["year"]),
                    notes=str(r["notes"] or ""),
                    snapshot_path=str(r["snapshot_path"]),
                    size_bytes=int(r["size_bytes"] or 0),
                    world_hash=str(r["world_hash"] or ""),
                    simulation_hash=str(r["simulation_hash"] or ""),
                    summary=summary,
                    created_at=str(r["created_at"]),
                )
            )
        return out

    def count_all_checkpoints(self) -> int:
        with self._db.lock:
            conn = self._db.connect()
            try:
                row = conn.execute("SELECT COUNT(*) FROM world_checkpoints;").fetchone()
                return int(row[0]) if row else 0
            finally:
                conn.close()

    def create_checkpoint(self, world_id: str, label: str, notes: str = "") -> WorldCheckpointData:
        clean_label = label.strip()
        if not clean_label or len(clean_label) > 80:
            raise ValueError("Checkpoint label must be 1 to 80 characters.")
        cp_id = f"cp-{uuid.uuid4().hex[:12]}"

        with self._db.lock:
            conn = self._db.connect()
            try:
                snap_metrics = self._compute_world_snapshot_metrics(
                    conn, world_id, kind="checkpoint", label_override=clean_label, ref_id=cp_id
                )
                wrow = conn.execute("SELECT world_hash, simulation_hash FROM worlds WHERE id = ?;", (world_id,)).fetchone()
                if wrow is None:
                    raise KeyError(f"World '{world_id}' not found.")
                world_hash = str(wrow["world_hash"] or "")
                sim_hash = str(wrow["simulation_hash"] or "")
            finally:
                conn.close()

        snap_file = self._checkpoints_dir / f"{world_id[:8]}_t{snap_metrics.tick}_{cp_id}.db"
        self._export_single_world_db(world_id, snap_file)
        size_bytes = snap_file.stat().st_size
        now = utc_now_iso()
        summary_dict = snap_metrics.model_dump()

        with self._db.lock:
            conn = self._db.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO world_checkpoints (
                            id, world_id, label, tick, year, notes, snapshot_path,
                            size_bytes, world_hash, simulation_hash, summary_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            cp_id,
                            world_id,
                            clean_label,
                            snap_metrics.tick,
                            snap_metrics.year,
                            notes.strip(),
                            str(snap_file),
                            size_bytes,
                            world_hash,
                            sim_hash,
                            json.dumps(summary_dict),
                            now,
                        ),
                    )
                    conn.execute(
                        """
                        INSERT INTO world_events (world_id, tick, category, message, created_at, source_kind)
                        VALUES (?, ?, 'CHECKPOINT', ?, ?, 'organic');
                        """,
                        (world_id, snap_metrics.tick, f"Manual checkpoint '{clean_label}' recorded at tick {snap_metrics.tick}.", now),
                    )
            finally:
                conn.close()

        return WorldCheckpointData(
            id=cp_id,
            world_id=world_id,
            label=clean_label,
            tick=snap_metrics.tick,
            year=snap_metrics.year,
            notes=notes.strip(),
            snapshot_path=str(snap_file),
            size_bytes=size_bytes,
            world_hash=world_hash,
            simulation_hash=sim_hash,
            summary=summary_dict,
            created_at=now,
        )

    def rollback_checkpoint(
        self, world_id: str, checkpoint_id: str, confirmed: bool = False
    ) -> Tuple[str, Path]:
        """
        Restore `world_id` to a named manual checkpoint.
        Requires `confirmed=True` and ALWAYS creates an integrity-verified pre-rollback backup first.
        """
        if not confirmed:
            raise ValueError("Explicit observer confirmation is required before rolling back a world checkpoint.")

        with self._db.lock:
            conn = self._db.connect()
            try:
                cp = conn.execute(
                    "SELECT * FROM world_checkpoints WHERE id = ? AND world_id = ?;",
                    (checkpoint_id, world_id),
                ).fetchone()
                if cp is None:
                    raise KeyError(f"Checkpoint '{checkpoint_id}' not found for world '{world_id}'.")
                snap_path = Path(str(cp["snapshot_path"]))
                cp_label = str(cp["label"])
                cp_tick = int(cp["tick"])
            finally:
                conn.close()

        if not snap_path.exists():
            raise FileNotFoundError(f"Checkpoint snapshot file is missing on disk: {snap_path}")
        if not Database.verify_integrity(snap_path):
            raise RuntimeError(f"Checkpoint snapshot failed SQLite integrity_check: {snap_path}")

        # Mandatory pre-rollback verified backup so the observer can always undo a rollback
        pre_backup = self._db.create_consistent_backup(label=f"pre_rollback_{world_id[:8]}")

        with self._db.lock:
            src = sqlite3.connect(str(snap_path), timeout=15.0)
            src.row_factory = sqlite3.Row
            dst = self._db.connect()
            try:
                with dst:
                    self._copy_world_from_conn(
                        src=src,
                        dst=dst,
                        source_world_id=world_id,
                        target_world_id=world_id,
                        target_name=None,
                        replace_existing=True,
                        refresh_timestamps=False,
                    )
                    dst.execute(
                        """
                        INSERT INTO world_events (world_id, tick, category, message, created_at, source_kind)
                        VALUES (?, ?, 'ROLLBACK', ?, ?, 'organic');
                        """,
                        (
                            world_id,
                            cp_tick,
                            f"World rolled back to checkpoint '{cp_label}' (tick {cp_tick}). Pre-rollback backup: {pre_backup.name}.",
                            utc_now_iso(),
                        ),
                    )
                fk_errs = dst.execute("PRAGMA foreign_key_check;").fetchall()
                if fk_errs:
                    raise RuntimeError(f"Checkpoint rollback failed foreign_key_check ({len(fk_errs)} violations).")
            finally:
                dst.close()
                src.close()

        return world_id, pre_backup

    # ------------------------------------------------------------------
    # Backups Manager
    # ------------------------------------------------------------------

    def list_backups(self, verify_all: bool = False) -> List[BackupInfoData]:
        self._backups_dir.mkdir(parents=True, exist_ok=True)
        files = sorted(
            [p for p in self._backups_dir.glob("*.db") if p.is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        out: List[BackupInfoData] = []
        for p in files:
            st = p.stat()
            created = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat()
            ok = Database.verify_integrity(p) if verify_all else None
            out.append(
                BackupInfoData(
                    filename=p.name,
                    path=str(p),
                    size_bytes=st.st_size,
                    created_at=created,
                    integrity_ok=ok,
                )
            )
        return out

    def create_manual_backup(self, label: str = "manual") -> BackupInfoData:
        safe_label = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in label.strip())[:32] or "manual"
        bpath = self._db.create_consistent_backup(label=safe_label)
        st = bpath.stat()
        return BackupInfoData(
            filename=bpath.name,
            path=str(bpath),
            size_bytes=st.st_size,
            created_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            integrity_ok=True,
        )

    def verify_backup(self, filename: str) -> BackupInfoData:
        if "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".db"):
            raise ValueError("Invalid backup filename.")
        target = (self._backups_dir / filename).resolve()
        if target.parent != self._backups_dir.resolve() or not target.exists():
            raise FileNotFoundError(f"Backup '{filename}' not found.")
        ok = Database.verify_integrity(target)
        st = target.stat()
        return BackupInfoData(
            filename=target.name,
            path=str(target),
            size_bytes=st.st_size,
            created_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            integrity_ok=ok,
        )

    # ------------------------------------------------------------------
    # Timeline Comparison
    # ------------------------------------------------------------------

    def _load_comparison_snapshot(self, kind: str, ref_id: str) -> TimelineComparisonSnapshot:
        with self._db.lock:
            conn = self._db.connect()
            try:
                if kind == "world":
                    return self._compute_world_snapshot_metrics(conn, ref_id, kind="world")
                if kind == "checkpoint":
                    cp = conn.execute("SELECT * FROM world_checkpoints WHERE id = ?;", (ref_id,)).fetchone()
                    if cp is None:
                        raise KeyError(f"Checkpoint '{ref_id}' not found.")
                    try:
                        summary = json.loads(cp["summary_json"] or "{}")
                        if summary and "tick" in summary:
                            return TimelineComparisonSnapshot.model_validate(summary)
                    except Exception:
                        pass
                    snap_path = Path(str(cp["snapshot_path"]))
                    if snap_path.exists():
                        sc = sqlite3.connect(str(snap_path), timeout=10.0)
                        sc.row_factory = sqlite3.Row
                        try:
                            return self._compute_world_snapshot_metrics(
                                sc,
                                str(cp["world_id"]),
                                kind="checkpoint",
                                label_override=str(cp["label"]),
                                ref_id=ref_id,
                            )
                        finally:
                            sc.close()
                    raise FileNotFoundError(f"Checkpoint snapshot missing for '{ref_id}'.")
                raise ValueError("Comparison kind must be 'world' or 'checkpoint'.")
            finally:
                conn.close()

    def compare_timelines(
        self, left_kind: str, left_id: str, right_kind: str, right_id: str
    ) -> TimelineComparisonResponse:
        left = self._load_comparison_snapshot(left_kind, left_id)
        right = self._load_comparison_snapshot(right_kind, right_id)
        metric_keys = (
            "tick",
            "year",
            "living",
            "deceased",
            "families",
            "max_generation",
            "settlements_active",
            "buildings_complete",
            "polities",
            "guilds",
            "awakened_mages",
            "otherworlders_total",
            "completed_quests",
            "total_currency_copper",
            "hall_entries",
            "interventions",
        )
        deltas = {k: int(getattr(right, k)) - int(getattr(left, k)) for k in metric_keys}
        return TimelineComparisonResponse(left=left, right=right, deltas=deltas)

    # ------------------------------------------------------------------
    # Portable .promworld.zip World Snapshot Archive Export & Import
    # ------------------------------------------------------------------

    def export_world_archive(self, world_id: str) -> Tuple[str, bytes, WorldArchiveManifest]:
        """Export a single world as a portable, checksum-verified `.promworld.zip` snapshot archive."""
        with tempfile.TemporaryDirectory(prefix="prom_export_") as td:
            tmp_db_path = Path(td) / "world.db"
            world_dict, table_counts = self._export_single_world_db(world_id, tmp_db_path)
            db_bytes = tmp_db_path.read_bytes()
            db_sha256 = hashlib.sha256(db_bytes).hexdigest()

            manifest = WorldArchiveManifest(
                archive_format_version=ARCHIVE_FORMAT_VERSION,
                archive_type="world_snapshot",
                app_version=APP_VERSION,
                schema_version=SCHEMA_VERSION,
                source_world_id=str(world_dict["id"]),
                world_name=str(world_dict["name"]),
                seed=str(world_dict["seed"]),
                width=int(world_dict["width"]),
                height=int(world_dict["height"]),
                world_theme=str(world_dict.get("world_theme", "high_fantasy_isekai")),
                current_tick=int(world_dict["current_tick"]),
                world_hash=str(world_dict["world_hash"]),
                simulation_hash=str(world_dict.get("simulation_hash", "")),
                exported_at=utc_now_iso(),
                db_sha256=db_sha256,
                db_size_bytes=len(db_bytes),
                table_counts=table_counts,
            )

            buf = io.BytesIO()
            with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                zf.writestr("manifest.json", manifest.model_dump_json(indent=2))
                zf.writestr("world.db", db_bytes)

            safe_name = "".join(
                ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in manifest.world_name
            ).strip("_")[:40] or "world"
            filename = f"{safe_name}_t{manifest.current_tick}.promworld.zip"
            return filename, buf.getvalue(), manifest

    def import_world_archive(
        self,
        zip_bytes: bytes,
        new_name: Optional[str] = None,
        replace_world_id: Optional[str] = None,
        confirmed_replace: bool = False,
    ) -> ImportArchiveResponse:
        """
        Validate and import a `.promworld.zip` archive with strict security checks:
        - Compressed & uncompressed size caps (zip-bomb defense)
        - Zip-slip & member allowlist (`manifest.json` + `world.db` only)
        - Schema & format version compatibility check
        - SHA-256 & byte-length verification
        - SQLite header magic, PRAGMA integrity_check, PRAGMA foreign_key_check, untrusted table guard
        - Fresh unique world_id by default (never silently overwrites existing worlds)
        """
        if not zip_bytes:
            raise ValueError("Archive payload is empty.")
        if len(zip_bytes) > ARCHIVE_MAX_BYTES:
            raise ValueError(
                f"Archive exceeds maximum allowed size ({ARCHIVE_MAX_BYTES // (1024 * 1024)} MB)."
            )

        if replace_world_id is not None and not confirmed_replace:
            raise ValueError(
                "Replacing an existing world from an archive requires explicit observer confirmation."
            )

        try:
            zf = zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r")
        except zipfile.BadZipFile as exc:
            raise ValueError("Uploaded file is not a valid .promworld.zip archive.") from exc

        with zf:
            infos = zf.infolist()
            names: Set[str] = set()
            total_uncompressed = 0
            for info in infos:
                raw_name = info.filename
                if (
                    ".." in raw_name
                    or raw_name.startswith("/")
                    or raw_name.startswith("\\")
                    or ":" in raw_name
                    or "\\" in raw_name
                    or "/" in raw_name
                ):
                    raise ValueError(f"Unsafe archive entry path rejected: '{raw_name}'.")
                if raw_name not in ("manifest.json", "world.db"):
                    raise ValueError(f"Unexpected archive entry rejected: '{raw_name}'.")
                if info.file_size < 0:
                    raise ValueError("Invalid negative file size in archive.")
                total_uncompressed += info.file_size
                names.add(raw_name)

            if total_uncompressed > ARCHIVE_MAX_BYTES * 2:
                raise ValueError("Uncompressed archive contents exceed safe size limits.")
            if names != {"manifest.json", "world.db"}:
                raise ValueError("Archive must contain both 'manifest.json' and 'world.db'.")

            manifest_raw = zf.read("manifest.json")
            db_bytes = zf.read("world.db")

        try:
            manifest = WorldArchiveManifest.model_validate_json(manifest_raw)
        except Exception as exc:
            raise ValueError(f"Malformed archive manifest.json: {exc}") from exc

        if manifest.archive_format_version != ARCHIVE_FORMAT_VERSION:
            raise ValueError(
                f"Unsupported archive format version '{manifest.archive_format_version}' "
                f"(expected '{ARCHIVE_FORMAT_VERSION}')."
            )
        if manifest.schema_version < 1 or manifest.schema_version > SCHEMA_VERSION:
            raise ValueError(
                f"Incompatible archive schema version {manifest.schema_version} "
                f"(supported: 1..{SCHEMA_VERSION})."
            )
        if manifest.width != manifest.height or manifest.width not in ALLOWED_WORLD_SIZES:
            raise ValueError(
                f"Unsupported archived world dimensions {manifest.width}x{manifest.height}."
            )
        if len(db_bytes) != manifest.db_size_bytes:
            raise ValueError("Archive world.db byte size does not match manifest.")
        actual_sha = hashlib.sha256(db_bytes).hexdigest()
        if actual_sha != manifest.db_sha256:
            raise ValueError("Archive world.db SHA-256 checksum verification failed.")
        if not db_bytes.startswith(b"SQLite format 3\x00"):
            raise ValueError("Archive world.db is not a valid SQLite 3 database.")

        with tempfile.TemporaryDirectory(prefix="prom_import_") as td:
            tmp_db = Path(td) / "world.db"
            tmp_db.write_bytes(db_bytes)

            if not Database.verify_integrity(tmp_db):
                raise ValueError("Archive world.db failed SQLite PRAGMA integrity_check.")

            # Validate untrusted table names BEFORE running any migration or copy
            with self._db.lock:
                main_conn = self._db.connect()
                try:
                    allowed_tables = self._allowed_schema_tables(main_conn) | {"sqlite_sequence"}
                finally:
                    main_conn.close()

            chk = sqlite3.connect(str(tmp_db), timeout=15.0)
            chk.row_factory = sqlite3.Row
            try:
                chk.execute("PRAGMA foreign_keys = ON;")
                arch_tables = {
                    str(r["name"])
                    for r in chk.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
                }
                untrusted = arch_tables - allowed_tables
                if untrusted:
                    raise ValueError(f"Archive contains unexpected untrusted tables: {sorted(untrusted)}.")
                fk_errs = chk.execute("PRAGMA foreign_key_check;").fetchall()
                if fk_errs:
                    raise ValueError(f"Archive world.db failed PRAGMA foreign_key_check ({len(fk_errs)} violations).")
                wrows = chk.execute("SELECT id, name, world_hash, width, height FROM worlds;").fetchall()
                if len(wrows) != 1:
                    raise ValueError(f"Archive world.db must contain exactly 1 world (found {len(wrows)}).")
                arow = wrows[0]
                if str(arow["id"]) != manifest.source_world_id or str(arow["world_hash"]) != manifest.world_hash:
                    raise ValueError("Archive world metadata does not match manifest identity/hash.")
            finally:
                chk.close()

            # Non-destructively upgrade temp archive DB in isolation if it came from an older schema version
            if manifest.schema_version < SCHEMA_VERSION:
                Database(tmp_db)

            pre_import_backup_name: Optional[str] = None
            imported_as_new_id = replace_world_id is None
            if replace_world_id is not None:
                if self._repo.get_world(replace_world_id) is None:
                    raise KeyError(f"Target world '{replace_world_id}' to replace was not found.")
                pre_b = self._db.create_consistent_backup(label=f"pre_import_replace_{replace_world_id[:8]}")
                pre_import_backup_name = pre_b.name
                target_world_id = replace_world_id
            else:
                target_world_id = str(uuid.uuid4())

            final_name = (new_name or "").strip() or manifest.world_name
            if len(final_name) > 64:
                final_name = final_name[:64]

            with self._db.lock:
                src = sqlite3.connect(str(tmp_db), timeout=15.0)
                src.row_factory = sqlite3.Row
                dst = self._db.connect()
                try:
                    with dst:
                        self._copy_world_from_conn(
                            src=src,
                            dst=dst,
                            source_world_id=manifest.source_world_id,
                            target_world_id=target_world_id,
                            target_name=final_name,
                            replace_existing=(replace_world_id is not None),
                            refresh_timestamps=imported_as_new_id,
                        )
                        dst.execute(
                            """
                            INSERT INTO world_events (world_id, tick, category, message, created_at, source_kind)
                            VALUES (?, ?, 'IMPORT', ?, ?, 'organic');
                            """,
                            (
                                target_world_id,
                                manifest.current_tick,
                                f"Imported portable snapshot archive '{manifest.world_name}' (source {manifest.source_world_id[:8]}, tick {manifest.current_tick}).",
                                utc_now_iso(),
                            ),
                        )
                    fk_errs = dst.execute("PRAGMA foreign_key_check;").fetchall()
                    if fk_errs:
                        raise RuntimeError(f"Post-import foreign_key_check failed ({len(fk_errs)} violations).")
                finally:
                    dst.close()
                    src.close()

        loaded = self._repo.get_world(target_world_id)
        if loaded is None:
            raise RuntimeError("Imported world could not be read back from SQLite.")
        return ImportArchiveResponse(
            world=loaded[0],
            manifest=manifest,
            imported_as_new_id=imported_as_new_id,
            pre_import_backup=pre_import_backup_name,
        )
