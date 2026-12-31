"""SQLite storage layer setup, WAL-safe integrity-checked backups, and versioned migrations (v1-v12)."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Set

from app.core.config import (
    DEFAULT_AUTOSAVE_INTERVAL,
    DEFAULT_DB_PATH,
    LEGACY_MIGRATED_WORLD_THEME,
)

SCHEMA_VERSION = 15


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Manages local SQLite connectivity, WAL mode, integrity-verified backups, and idempotent migrations."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.last_backup_path: Optional[Path] = None
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=20.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -16000;")
        return conn

    @staticmethod
    def verify_integrity(db_file: Path) -> bool:
        """Run PRAGMA integrity_check on the specified SQLite database file."""
        conn = sqlite3.connect(str(db_file), timeout=15.0)
        try:
            row = conn.execute("PRAGMA integrity_check;").fetchone()
            return bool(row and row[0] == "ok")
        finally:
            conn.close()

    def create_consistent_backup(self, label: str = "manual") -> Path:
        """
        Create a consistent SQLite backup using SQLite's online backup API
        and verify it immediately with PRAGMA integrity_check.
        """
        backups_dir = self.db_path.parent / "backups"
        backups_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = backups_dir / f"{self.db_path.stem}_{label}_{stamp}.db"
        counter = 1
        while backup_path.exists():
            backup_path = backups_dir / f"{self.db_path.stem}_{label}_{stamp}_{counter}.db"
            counter += 1

        with self._lock:
            source = self.connect()
            dest = sqlite3.connect(str(backup_path), timeout=15.0)
            try:
                source.backup(dest)
                dest.commit()
            finally:
                dest.close()
                source.close()

            if not self.verify_integrity(backup_path):
                raise RuntimeError(f"SQLite backup integrity_check failed for {backup_path}")

        self.last_backup_path = backup_path
        return backup_path

    @staticmethod
    def _table_columns(conn: sqlite3.Connection, table_name: str) -> Set[str]:
        rows = conn.execute(f"PRAGMA table_info({table_name});").fetchall()
        return {row["name"] for row in rows}

    def _initialize(self) -> None:
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS schema_migrations (
                            version INTEGER PRIMARY KEY,
                            applied_at TEXT NOT NULL
                        );
                        """
                    )
                    applied = {
                        row["version"]
                        for row in conn.execute("SELECT version FROM schema_migrations;").fetchall()
                    }

                is_existing_upgrade = bool(applied) and (SCHEMA_VERSION not in applied)
                if is_existing_upgrade:
                    from_ver = max(applied)
                    conn.close()
                    self.create_consistent_backup(label=f"pre_v{SCHEMA_VERSION}_from_v{from_ver}")
                    conn = self.connect()

                with conn:
                    if 1 not in applied:
                        self._apply_v1(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (1, utc_now_iso()),
                        )
                    if 2 not in applied:
                        self._apply_v2(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (2, utc_now_iso()),
                        )
                    if 3 not in applied:
                        self._apply_v3(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (3, utc_now_iso()),
                        )
                    if 4 not in applied:
                        self._apply_v4(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (4, utc_now_iso()),
                        )
                    if 5 not in applied:
                        self._apply_v5(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (5, utc_now_iso()),
                        )
                    if 6 not in applied:
                        self._apply_v6(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (6, utc_now_iso()),
                        )
                    if 7 not in applied:
                        self._apply_v7(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (7, utc_now_iso()),
                        )
                    if 8 not in applied:
                        self._apply_v8(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (8, utc_now_iso()),
                        )
                    # Idempotent v8 column safeguard: preserve expedition materials/provisions in unclaimed estates
                    ue_cols = self._table_columns(conn, "unclaimed_estates")
                    if "materials_json" not in ue_cols:
                        conn.execute(
                            "ALTER TABLE unclaimed_estates ADD COLUMN materials_json TEXT NOT NULL DEFAULT '{}';"
                        )
                    if 9 not in applied:
                        self._apply_v9(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (9, utc_now_iso()),
                        )
                    if 10 not in applied:
                        self._apply_v10(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (10, utc_now_iso()),
                        )
                    if 11 not in applied:
                        self._apply_v11(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (11, utc_now_iso()),
                        )
                    if 12 not in applied:
                        self._apply_v12(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (12, utc_now_iso()),
                        )
                    if 13 not in applied:
                        self._apply_v13(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (13, utc_now_iso()),
                        )
                    if 14 not in applied:
                        self._apply_v14(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (14, utc_now_iso()),
                        )
                    if 15 not in applied:
                        self._apply_v15(conn)
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                            (15, utc_now_iso()),
                        )
            finally:
                conn.close()

    @staticmethod
    def _apply_v1(conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS worlds (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                seed TEXT NOT NULL,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                current_tick INTEGER NOT NULL DEFAULT 0,
                world_hash TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tiles (
                world_id TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                biome TEXT NOT NULL,
                elevation REAL NOT NULL,
                moisture REAL NOT NULL,
                temperature REAL NOT NULL,
                resource_type TEXT NOT NULL,
                resource_amount INTEGER NOT NULL,
                PRIMARY KEY (world_id, x, y),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS world_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                world_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_world_events_world ON world_events(world_id, id DESC);"
        )

    def _apply_v2(self, conn: sqlite3.Connection) -> None:
        """Non-destructive Schema v2 migration for Climate, Seasons & Ecological Dynamics."""
        world_cols = self._table_columns(conn, "worlds")
        if "autosave_interval" not in world_cols:
            conn.execute(
                f"ALTER TABLE worlds ADD COLUMN autosave_interval INTEGER NOT NULL DEFAULT {DEFAULT_AUTOSAVE_INTERVAL};"
            )
        if "last_autosave_tick" not in world_cols:
            conn.execute(
                "ALTER TABLE worlds ADD COLUMN last_autosave_tick INTEGER NOT NULL DEFAULT 0;"
            )
            conn.execute("UPDATE worlds SET last_autosave_tick = current_tick;")

        tile_cols = self._table_columns(conn, "tiles")
        added_base_m = False
        added_base_t = False
        added_max_res = False

        if "base_moisture" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN base_moisture REAL;")
            added_base_m = True
        if "base_temperature" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN base_temperature REAL;")
            added_base_t = True
        if "aridity" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN aridity REAL NOT NULL DEFAULT 0.0;")
        if "fertility" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN fertility REAL NOT NULL DEFAULT 0.5;")
        if "seasonal_condition" not in tile_cols:
            conn.execute(
                "ALTER TABLE tiles ADD COLUMN seasonal_condition TEXT NOT NULL DEFAULT 'temperate';"
            )
        if "max_resource_amount" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN max_resource_amount INTEGER;")
            added_max_res = True

        if added_base_m:
            conn.execute("UPDATE tiles SET base_moisture = moisture WHERE base_moisture IS NULL;")
        if added_base_t:
            conn.execute(
                "UPDATE tiles SET base_temperature = temperature WHERE base_temperature IS NULL;"
            )
        if added_max_res:
            conn.execute(
                "UPDATE tiles SET max_resource_amount = resource_amount WHERE max_resource_amount IS NULL;"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS climate_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                world_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                year INTEGER NOT NULL,
                north_season TEXT NOT NULL,
                south_season TEXT NOT NULL,
                mean_temperature REAL NOT NULL,
                north_temperature REAL NOT NULL,
                equator_temperature REAL NOT NULL,
                south_temperature REAL NOT NULL,
                mean_moisture REAL NOT NULL,
                mean_aridity REAL NOT NULL,
                mean_fertility REAL NOT NULL,
                renewable_total INTEGER NOT NULL,
                nonrenewable_total INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_climate_history_world ON climate_history(world_id, tick ASC);"
        )

    def _apply_v3(self, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v3 migration for Awakening (World Themes, Mana, Freshwater, Citizens).
        Existing worlds remain 'natural_civilization' and uninhabited (awakened = 0) until user confirmation.
        """
        world_cols = self._table_columns(conn, "worlds")
        if "world_theme" not in world_cols:
            conn.execute(
                f"ALTER TABLE worlds ADD COLUMN world_theme TEXT NOT NULL DEFAULT '{LEGACY_MIGRATED_WORLD_THEME}';"
            )
        if "awakened" not in world_cols:
            conn.execute("ALTER TABLE worlds ADD COLUMN awakened INTEGER NOT NULL DEFAULT 0;")
        if "simulation_hash" not in world_cols:
            conn.execute("ALTER TABLE worlds ADD COLUMN simulation_hash TEXT NOT NULL DEFAULT '';")
        if "awakening_tick" not in world_cols:
            conn.execute("ALTER TABLE worlds ADD COLUMN awakening_tick INTEGER;")

        tile_cols = self._table_columns(conn, "tiles")
        if "mana_concentration" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN mana_concentration REAL NOT NULL DEFAULT 0.0;")
        if "water_kind" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN water_kind TEXT NOT NULL DEFAULT 'land';")
        if "freshwater_amount" not in tile_cols:
            conn.execute("ALTER TABLE tiles ADD COLUMN freshwater_amount INTEGER NOT NULL DEFAULT 0;")
        if "max_freshwater_amount" not in tile_cols:
            conn.execute(
                "ALTER TABLE tiles ADD COLUMN max_freshwater_amount INTEGER NOT NULL DEFAULT 0;"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citizens (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                species_id TEXT NOT NULL,
                biological_sex TEXT NOT NULL,
                age_days INTEGER NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                health REAL NOT NULL,
                max_health REAL NOT NULL,
                mana REAL NOT NULL,
                max_mana REAL NOT NULL,
                stamina REAL NOT NULL,
                max_stamina REAL NOT NULL,
                level INTEGER NOT NULL DEFAULT 1,
                experience INTEGER NOT NULL DEFAULT 0,
                experience_to_next INTEGER NOT NULL DEFAULT 100,
                class_designation TEXT NOT NULL DEFAULT 'Unawakened',
                occupation TEXT NOT NULL DEFAULT 'Wanderer',
                life_status TEXT NOT NULL DEFAULT 'alive',
                cause_of_death TEXT,
                death_tick INTEGER,
                current_action TEXT NOT NULL DEFAULT 'idle',
                decision_reason TEXT NOT NULL DEFAULT '',
                attributes_json TEXT NOT NULL,
                aptitudes_json TEXT NOT NULL,
                traits_json TEXT NOT NULL,
                needs_json TEXT NOT NULL,
                inventory_json TEXT NOT NULL,
                memory_json TEXT NOT NULL,
                recent_positions_json TEXT NOT NULL,
                stuck_ticks INTEGER NOT NULL DEFAULT 0,
                progression_json TEXT NOT NULL,
                recent_events_json TEXT NOT NULL,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizens_world_status ON citizens(world_id, life_status);"
        )

    def _apply_v4(self, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v4 migration for Bloodlines:
        - Adds life stages, family links, pregnancy, visited sectors, class history & milestones to citizens.
        - Adds families, relationships, citizen_skills, citizen_titles, mentorships, notifications,
          and population_history tables.
        - Preserves every existing citizen's exact identity, stats, inventory, memories & history,
          and awards the permanent 'First Generation' title to existing Gen 1 founders.
        """
        cit_cols = self._table_columns(conn, "citizens")
        add_cols = [
            ("life_stage", "TEXT NOT NULL DEFAULT 'adulthood'"),
            ("family_id", "TEXT"),
            ("mother_id", "TEXT"),
            ("father_id", "TEXT"),
            ("partner_id", "TEXT"),
            ("pregnancy_ticks_remaining", "INTEGER NOT NULL DEFAULT 0"),
            ("pregnancy_partner_id", "TEXT"),
            ("reproduction_cooldown", "INTEGER NOT NULL DEFAULT 0"),
            ("visited_sectors_count", "INTEGER NOT NULL DEFAULT 1"),
            ("class_history_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("milestones_json", "TEXT NOT NULL DEFAULT '[]'"),
        ]
        for col_name, col_def in add_cols:
            if col_name not in cit_cols:
                conn.execute(f"ALTER TABLE citizens ADD COLUMN {col_name} {col_def};")

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizens_world_species ON citizens(world_id, species_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizens_world_family ON citizens(world_id, family_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS families (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                surname TEXT NOT NULL,
                species_id TEXT NOT NULL,
                founded_tick INTEGER NOT NULL,
                founder_a_id TEXT NOT NULL,
                founder_b_id TEXT,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS relationships (
                world_id TEXT NOT NULL,
                citizen_a_id TEXT NOT NULL,
                citizen_b_id TEXT NOT NULL,
                familiarity REAL NOT NULL DEFAULT 0.0,
                trust REAL NOT NULL DEFAULT 0.0,
                friendship REAL NOT NULL DEFAULT 0.0,
                respect REAL NOT NULL DEFAULT 0.0,
                affection REAL NOT NULL DEFAULT 0.0,
                rivalry REAL NOT NULL DEFAULT 0.0,
                family_bond TEXT NOT NULL DEFAULT 'none',
                last_interaction_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, citizen_a_id, citizen_b_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_relationships_world_a ON relationships(world_id, citizen_a_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_relationships_world_b ON relationships(world_id, citizen_b_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citizen_skills (
                world_id TEXT NOT NULL,
                citizen_id TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                xp REAL NOT NULL DEFAULT 0.0,
                rank TEXT NOT NULL DEFAULT 'F',
                acquired_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, citizen_id, skill_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizen_skills_world ON citizen_skills(world_id, citizen_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citizen_titles (
                world_id TEXT NOT NULL,
                citizen_id TEXT NOT NULL,
                title_id TEXT NOT NULL,
                title_name TEXT NOT NULL,
                reason TEXT NOT NULL,
                earned_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, citizen_id, title_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizen_titles_world ON citizen_titles(world_id, citizen_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mentorships (
                world_id TEXT NOT NULL,
                mentor_id TEXT NOT NULL,
                student_id TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                sessions_count INTEGER NOT NULL DEFAULT 1,
                started_tick INTEGER NOT NULL DEFAULT 0,
                last_session_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, mentor_id, student_id, skill_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                world_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                citizen_id TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_world ON notifications(world_id, id DESC);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS population_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                world_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                year INTEGER NOT NULL,
                living INTEGER NOT NULL,
                deceased INTEGER NOT NULL,
                births INTEGER NOT NULL,
                families INTEGER NOT NULL,
                max_generation INTEGER NOT NULL,
                average_level REAL NOT NULL,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_population_history_world ON population_history(world_id, tick ASC);"
        )

        # Grant the permanent 'First Generation' historical title to all existing v0.3 Gen 1 founders
        # without altering their attributes, ages, inventories, memories, or locations.
        existing_rows = conn.execute(
            """
            SELECT c.world_id, c.id, c.progression_json, w.awakening_tick
            FROM citizens c
            JOIN worlds w ON w.id = c.world_id;
            """
        ).fetchall()
        title_inserts = []
        prog_updates = []
        for row in existing_rows:
            try:
                prog = json.loads(row["progression_json"])
            except Exception:
                prog = {}
            gen = int(prog.get("generation", 1))
            if gen == 1:
                aw_tick = row["awakening_tick"] if row["awakening_tick"] is not None else 0
                title_inserts.append(
                    (
                        row["world_id"],
                        row["id"],
                        "first_generation",
                        "First Generation",
                        "Awakened among the founding generation of the world.",
                        aw_tick,
                    )
                )
                titles_list = prog.get("titles", [])
                if "First Generation" not in titles_list:
                    titles_list.append("First Generation")
                    prog["titles"] = titles_list
                    prog_updates.append((json.dumps(prog), row["world_id"], row["id"]))

        if title_inserts:
            conn.executemany(
                """
                INSERT OR IGNORE INTO citizen_titles (
                    world_id, citizen_id, title_id, title_name, reason, earned_tick
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                title_inserts,
            )
        if prog_updates:
            conn.executemany(
                "UPDATE citizens SET progression_json = ? WHERE world_id = ? AND id = ?;",
                prog_updates,
            )

    def _apply_v5(self, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v5 migration for Kingdoms:
        - Preserves all existing worlds, citizens, families, relationships, skills, titles, and history.
        - Preserves historical highest achieved skill rank before applying revised S/SS/SSS thresholds.
        - Never auto-spawns settlements, buildings, farms, polities, or guilds on existing worlds.
        """
        cit_cols = self._table_columns(conn, "citizens")
        for col_name, col_def in (
            ("home_settlement_id", "TEXT"),
            ("home_x", "INTEGER"),
            ("home_y", "INTEGER"),
            ("nomadic_preference", "REAL NOT NULL DEFAULT 0.35"),
            ("guild_id", "TEXT"),
        ):
            if col_name not in cit_cols:
                conn.execute(f"ALTER TABLE citizens ADD COLUMN {col_name} {col_def};")

        # Backfill nomadic_preference deterministically from existing traits_json without touching stats
        existing_cits = conn.execute("SELECT world_id, id, traits_json FROM citizens;").fetchall()
        nomad_updates = []
        for row in existing_cits:
            try:
                tr = json.loads(row["traits_json"])
                cur = float(tr.get("curiosity", 0.5))
                cau = float(tr.get("caution", 0.5))
                amb = float(tr.get("ambition", 0.5))
                nom = round(max(0.0, min(1.0, 0.55 * cur + 0.30 * (1.0 - cau) + 0.15 * amb)), 3)
                nomad_updates.append((nom, row["world_id"], row["id"]))
            except Exception:
                pass
        if nomad_updates:
            conn.executemany(
                "UPDATE citizens SET nomadic_preference = ? WHERE world_id = ? AND id = ?;",
                nomad_updates,
            )

        # Preserve historical highest achieved skill rank on citizen_skills (never erase v0.4 ranks)
        sk_cols = self._table_columns(conn, "citizen_skills")
        if "historical_highest_rank" not in sk_cols:
            conn.execute("ALTER TABLE citizen_skills ADD COLUMN historical_highest_rank TEXT;")
            conn.execute(
                "UPDATE citizen_skills SET historical_highest_rank = rank WHERE historical_highest_rank IS NULL;"
            )

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizens_world_settlement ON citizens(world_id, home_settlement_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settlements (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                tier TEXT NOT NULL DEFAULT 'encampment',
                status TEXT NOT NULL DEFAULT 'active',
                is_capital INTEGER NOT NULL DEFAULT 0,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                founded_tick INTEGER NOT NULL,
                abandoned_tick INTEGER,
                zero_pop_ticks INTEGER NOT NULL DEFAULT 0,
                founder_ids_json TEXT NOT NULL DEFAULT '[]',
                polity_id TEXT,
                polity_name TEXT,
                governance_type TEXT NOT NULL DEFAULT 'informal_leadership',
                leader_id TEXT,
                leader_name TEXT,
                council_ids_json TEXT NOT NULL DEFAULT '[]',
                legitimacy REAL NOT NULL DEFAULT 0.72,
                reserves_json TEXT NOT NULL,
                housing_capacity INTEGER NOT NULL DEFAULT 0,
                total_harvested INTEGER NOT NULL DEFAULT 0,
                total_spoiled INTEGER NOT NULL DEFAULT 0,
                shortage_ticks INTEGER NOT NULL DEFAULT 0,
                leadership_history_json TEXT NOT NULL DEFAULT '[]',
                knowledge_archive_json TEXT NOT NULL DEFAULT '[]',
                recent_history_json TEXT NOT NULL DEFAULT '[]',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS buildings (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                settlement_id TEXT NOT NULL,
                building_type TEXT NOT NULL,
                name TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'under_construction',
                work_progress REAL NOT NULL DEFAULT 0.0,
                work_required REAL NOT NULL DEFAULT 10.0,
                condition REAL NOT NULL DEFAULT 1.0,
                built_tick INTEGER,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_buildings_world_settlement ON buildings(world_id, settlement_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS farm_plots (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                settlement_id TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                crop_state TEXT NOT NULL DEFAULT 'fallow',
                growth_progress REAL NOT NULL DEFAULT 0.0,
                watered_level REAL NOT NULL DEFAULT 0.5,
                tended_ticks INTEGER NOT NULL DEFAULT 0,
                last_harvest_yield INTEGER NOT NULL DEFAULT 0,
                total_harvested INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_farms_world_settlement ON farm_plots(world_id, settlement_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS polities (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                polity_type TEXT NOT NULL DEFAULT 'independent_settlement',
                capital_settlement_id TEXT NOT NULL,
                leader_id TEXT,
                leader_name TEXT,
                founded_tick INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                color TEXT NOT NULL DEFAULT '#22D3EE',
                member_settlement_ids_json TEXT NOT NULL DEFAULT '[]',
                total_population INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS guilds (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                guild_type TEXT NOT NULL,
                guild_type_name TEXT NOT NULL,
                purpose TEXT NOT NULL,
                home_settlement_id TEXT,
                home_settlement_name TEXT,
                leader_id TEXT,
                leader_name TEXT,
                founded_tick INTEGER NOT NULL,
                guild_rank TEXT NOT NULL DEFAULT 'F',
                reputation REAL NOT NULL DEFAULT 0.1,
                member_count INTEGER NOT NULL DEFAULT 0,
                members_json TEXT NOT NULL DEFAULT '[]',
                activity_log_json TEXT NOT NULL DEFAULT '[]',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

    def _apply_v6(self, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v6 migration for Version 0.6 — Prosperity:
        - Adds integer copper wallets, equipped slots, inheritance lock, earnings/spending & tx log to citizens.
        - Adds household treasuries to families, treasuries/currency/prices/trade fields to settlements,
          owner_citizen_id to buildings, and guild treasuries/shared reserves to guilds.
        - Creates items, trade_routes, caravans, market_transactions, and unclaimed_estates tables.
        - Zero auto-granting of currency, equipment, markets, or trade routes to existing saved worlds.
        """
        cit_cols = self._table_columns(conn, "citizens")
        for col_name, col_def in (
            ("copper_balance", "INTEGER NOT NULL DEFAULT 0"),
            ("equipped_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("inheritance_settled", "INTEGER NOT NULL DEFAULT 0"),
            ("lifetime_earnings", "INTEGER NOT NULL DEFAULT 0"),
            ("lifetime_spent", "INTEGER NOT NULL DEFAULT 0"),
            ("last_salve_tick", "INTEGER NOT NULL DEFAULT -100"),
            ("recent_transactions_json", "TEXT NOT NULL DEFAULT '[]'"),
        ):
            if col_name not in cit_cols:
                conn.execute(f"ALTER TABLE citizens ADD COLUMN {col_name} {col_def};")

        fam_cols = self._table_columns(conn, "families")
        for col_name, col_def in (
            ("treasury_copper", "INTEGER NOT NULL DEFAULT 0"),
            ("household_reserves_json", "TEXT NOT NULL DEFAULT '{}'"),
        ):
            if col_name not in fam_cols:
                conn.execute(f"ALTER TABLE families ADD COLUMN {col_name} {col_def};")

        sett_cols = self._table_columns(conn, "settlements")
        for col_name, col_def in (
            ("treasury_copper", "INTEGER NOT NULL DEFAULT 0"),
            ("currency_issuing", "INTEGER NOT NULL DEFAULT 0"),
            ("currency_accepted", "INTEGER NOT NULL DEFAULT 0"),
            ("currency_name", "TEXT"),
            ("minted_this_season", "INTEGER NOT NULL DEFAULT 0"),
            ("market_prices_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("trade_partner_ids_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("production_counts_json", "TEXT NOT NULL DEFAULT '{}'"),
        ):
            if col_name not in sett_cols:
                conn.execute(f"ALTER TABLE settlements ADD COLUMN {col_name} {col_def};")

        bld_cols = self._table_columns(conn, "buildings")
        if "owner_citizen_id" not in bld_cols:
            conn.execute("ALTER TABLE buildings ADD COLUMN owner_citizen_id TEXT;")

        gld_cols = self._table_columns(conn, "guilds")
        for col_name, col_def in (
            ("treasury_copper", "INTEGER NOT NULL DEFAULT 0"),
            ("shared_reserves_json", "TEXT NOT NULL DEFAULT '{}'"),
        ):
            if col_name not in gld_cols:
                conn.execute(f"ALTER TABLE guilds ADD COLUMN {col_name} {col_def};")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                template_id TEXT NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                equip_slot TEXT NOT NULL,
                icon TEXT NOT NULL,
                materials_json TEXT NOT NULL DEFAULT '[]',
                creator_id TEXT,
                creator_name TEXT NOT NULL DEFAULT 'Unknown',
                created_settlement_id TEXT,
                created_settlement_name TEXT,
                created_tick INTEGER NOT NULL DEFAULT 0,
                quality INTEGER NOT NULL DEFAULT 40,
                original_quality INTEGER NOT NULL DEFAULT 40,
                rarity TEXT NOT NULL DEFAULT 'common',
                durability INTEGER NOT NULL DEFAULT 50,
                max_durability INTEGER NOT NULL DEFAULT 50,
                repairs_count INTEGER NOT NULL DEFAULT 0,
                owner_type TEXT NOT NULL DEFAULT 'citizen',
                owner_id TEXT NOT NULL DEFAULT '',
                location_x INTEGER NOT NULL DEFAULT 0,
                location_y INTEGER NOT NULL DEFAULT 0,
                value_copper INTEGER NOT NULL DEFAULT 25,
                functional_bonuses_json TEXT NOT NULL DEFAULT '{}',
                reserved_combat_stats_json TEXT NOT NULL DEFAULT '{}',
                artifact_title TEXT,
                is_heirloom INTEGER NOT NULL DEFAULT 0,
                provenance_json TEXT NOT NULL DEFAULT '[]',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_items_world_owner ON items(world_id, owner_type, owner_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS trade_routes (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                settlement_a_id TEXT NOT NULL,
                settlement_a_name TEXT NOT NULL,
                settlement_b_id TEXT NOT NULL,
                settlement_b_name TEXT NOT NULL,
                ax INTEGER NOT NULL,
                ay INTEGER NOT NULL,
                bx INTEGER NOT NULL,
                by INTEGER NOT NULL,
                distance INTEGER NOT NULL,
                trips_completed INTEGER NOT NULL DEFAULT 0,
                total_goods_moved INTEGER NOT NULL DEFAULT 0,
                total_copper_volume INTEGER NOT NULL DEFAULT 0,
                primary_goods_json TEXT NOT NULL DEFAULT '[]',
                agreement_active INTEGER NOT NULL DEFAULT 0,
                established_tick INTEGER NOT NULL DEFAULT 0,
                last_trip_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS caravans (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                merchant_id TEXT NOT NULL,
                merchant_name TEXT NOT NULL,
                origin_settlement_id TEXT NOT NULL,
                origin_name TEXT NOT NULL,
                destination_settlement_id TEXT NOT NULL,
                destination_name TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                dest_x INTEGER NOT NULL,
                dest_y INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'outbound',
                cargo_json TEXT NOT NULL DEFAULT '{}',
                purse_copper INTEGER NOT NULL DEFAULT 0,
                departed_tick INTEGER NOT NULL DEFAULT 0,
                expected_profit_copper INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS market_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                world_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                settlement_id TEXT NOT NULL,
                settlement_name TEXT NOT NULL,
                kind TEXT NOT NULL,
                actor_id TEXT,
                actor_name TEXT NOT NULL DEFAULT '',
                commodity_or_item TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                copper_amount INTEGER NOT NULL DEFAULT 0,
                summary TEXT NOT NULL,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_market_tx_world ON market_transactions(world_id, id DESC);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS unclaimed_estates (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                deceased_citizen_id TEXT NOT NULL,
                deceased_name TEXT NOT NULL,
                death_tick INTEGER NOT NULL,
                copper_balance INTEGER NOT NULL DEFAULT 0,
                item_ids_json TEXT NOT NULL DEFAULT '[]',
                x INTEGER NOT NULL DEFAULT 0,
                y INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'unclaimed',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

    def _apply_v7(self, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v7 migration for Version 0.7 — Arcana:
        - Adds consumable tile mana reserves (initialized from existing mana_concentration).
        - Adds citizen magical awakening, fatigue, buffs, spells, and unique skill storage.
        - Adds item enchantment provenance & cultural significance fields.
        - Adds settlement crystal reserves, spell archives, technologies, research projects,
          Magitech devices, and permanent historical discovery logs.
        - NEVER auto-grants awakenings, spells, enchantments, technologies, or Magitech to
          existing worlds; preserves Prometheus Prime, Aethelgard Prime, and Aethelgard Bloodlines.
        """
        tile_cols = self._table_columns(conn, "tiles")
        for col_name, col_def in (
            ("mana_reserve", "REAL"),
            ("max_mana_reserve", "REAL"),
        ):
            if col_name not in tile_cols:
                conn.execute(f"ALTER TABLE tiles ADD COLUMN {col_name} {col_def};")
        conn.execute(
            """
            UPDATE tiles
            SET max_mana_reserve = ROUND(20.0 + MAX(0.0, COALESCE(mana_concentration, 0.0)) * 80.0, 1)
            WHERE max_mana_reserve IS NULL;
            """
        )
        conn.execute(
            """
            UPDATE tiles
            SET mana_reserve = max_mana_reserve
            WHERE mana_reserve IS NULL;
            """
        )

        cit_cols = self._table_columns(conn, "citizens")
        for col_name, col_def in (
            ("magical_awakened", "INTEGER NOT NULL DEFAULT 0"),
            ("awakening_tick", "INTEGER"),
            ("primary_discipline", "TEXT"),
            ("awakening_reason", "TEXT"),
            ("mana_fatigue", "REAL NOT NULL DEFAULT 0.0"),
            ("spells_cast_count", "INTEGER NOT NULL DEFAULT 0"),
            ("healing_acts_count", "INTEGER NOT NULL DEFAULT 0"),
            ("harvests_count", "INTEGER NOT NULL DEFAULT 0"),
            ("tech_breakthroughs_count", "INTEGER NOT NULL DEFAULT 0"),
            ("spell_cooldowns_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("active_buffs_json", "TEXT NOT NULL DEFAULT '[]'"),
        ):
            if col_name not in cit_cols:
                conn.execute(f"ALTER TABLE citizens ADD COLUMN {col_name} {col_def};")

        item_cols = self._table_columns(conn, "items")
        for col_name, col_def in (
            ("enchantment_id", "TEXT"),
            ("enchantment_name", "TEXT"),
            ("enchantment_bonuses_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("cultural_significance", "TEXT NOT NULL DEFAULT 'ordinary'"),
            ("generations_held", "INTEGER NOT NULL DEFAULT 1"),
        ):
            if col_name not in item_cols:
                conn.execute(f"ALTER TABLE items ADD COLUMN {col_name} {col_def};")

        sett_cols = self._table_columns(conn, "settlements")
        for col_name, col_def in (
            ("mana_crystal_charge", "REAL NOT NULL DEFAULT 0.0"),
            ("mana_crystal_capacity", "REAL NOT NULL DEFAULT 200.0"),
            ("spell_archive_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("discovered_tech_ids_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("active_rime_until_tick", "INTEGER NOT NULL DEFAULT 0"),
            ("active_kiln_until_tick", "INTEGER NOT NULL DEFAULT 0"),
            ("active_irrigation_until_tick", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in sett_cols:
                conn.execute(f"ALTER TABLE settlements ADD COLUMN {col_name} {col_def};")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citizen_spells (
                world_id TEXT NOT NULL,
                citizen_id TEXT NOT NULL,
                spell_id TEXT NOT NULL,
                name TEXT NOT NULL,
                discipline TEXT NOT NULL,
                complexity_tier INTEGER NOT NULL DEFAULT 1,
                mastery_xp REAL NOT NULL DEFAULT 0.0,
                mastery_rank TEXT NOT NULL DEFAULT 'F',
                times_cast INTEGER NOT NULL DEFAULT 0,
                learned_tick INTEGER NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'discovery',
                PRIMARY KEY (world_id, citizen_id, spell_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizen_spells_world ON citizen_spells(world_id, citizen_id);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citizen_unique_skills (
                world_id TEXT NOT NULL,
                citizen_id TEXT NOT NULL,
                skill_id TEXT NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                bonus_key TEXT NOT NULL,
                bonus_value REAL NOT NULL DEFAULT 0.0,
                earned_tick INTEGER NOT NULL DEFAULT 0,
                reason TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, citizen_id, skill_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settlement_technologies (
                world_id TEXT NOT NULL,
                settlement_id TEXT NOT NULL,
                tech_id TEXT NOT NULL,
                name TEXT NOT NULL,
                track TEXT NOT NULL,
                discovered_tick INTEGER NOT NULL DEFAULT 0,
                discovered_by_id TEXT,
                discovered_by_name TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'research',
                PRIMARY KEY (world_id, settlement_id, tech_id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS research_projects (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                settlement_id TEXT NOT NULL,
                settlement_name TEXT NOT NULL DEFAULT '',
                target_kind TEXT NOT NULL DEFAULT 'technology',
                target_id TEXT NOT NULL,
                target_name TEXT NOT NULL,
                track TEXT NOT NULL DEFAULT 'scientific',
                progress REAL NOT NULL DEFAULT 0.0,
                required_progress REAL NOT NULL DEFAULT 50.0,
                lead_citizen_id TEXT,
                lead_citizen_name TEXT,
                contributors_count INTEGER NOT NULL DEFAULT 0,
                started_tick INTEGER NOT NULL DEFAULT 0,
                completed_tick INTEGER,
                status TEXT NOT NULL DEFAULT 'active',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS magitech_devices (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                settlement_id TEXT NOT NULL,
                settlement_name TEXT NOT NULL DEFAULT '',
                device_type TEXT NOT NULL,
                name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                mana_upkeep_season REAL NOT NULL DEFAULT 2.0,
                installed_tick INTEGER NOT NULL DEFAULT 0,
                cycles_operated INTEGER NOT NULL DEFAULT 0,
                last_powered_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS historical_discoveries (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                kind TEXT NOT NULL,
                ref_id TEXT NOT NULL,
                name TEXT NOT NULL,
                discoverer_id TEXT,
                discoverer_name TEXT NOT NULL DEFAULT '',
                settlement_id TEXT,
                settlement_name TEXT,
                tick INTEGER NOT NULL DEFAULT 0,
                currently_preserved INTEGER NOT NULL DEFAULT 1,
                details TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

    def _apply_v8(self, conn: sqlite3.Connection) -> None:
        """Non-destructive migration to v0.8 Legends (wildlife, monsters, combat, adventurers, labyrinth, diplomacy, disasters)."""
        world_cols = self._table_columns(conn, "worlds")
        for col_name, col_def in (
            ("ecosystems_initialized", "INTEGER NOT NULL DEFAULT 0"),
            ("labyrinth_discovered", "INTEGER NOT NULL DEFAULT 0"),
            ("labyrinth_x", "INTEGER"),
            ("labyrinth_y", "INTEGER"),
        ):
            if col_name not in world_cols:
                conn.execute(f"ALTER TABLE worlds ADD COLUMN {col_name} {col_def};")

        cit_cols = self._table_columns(conn, "citizens")
        for col_name, col_def in (
            ("adventurer_rank", "TEXT"),
            ("adventurer_reputation", "REAL NOT NULL DEFAULT 0.0"),
            ("adventurer_retired", "INTEGER NOT NULL DEFAULT 0"),
            ("party_id", "TEXT"),
            ("injury_severity", "REAL NOT NULL DEFAULT 0.0"),
            ("injury_ticks", "INTEGER NOT NULL DEFAULT 0"),
            ("combat_victories", "INTEGER NOT NULL DEFAULT 0"),
            ("combat_retreats", "INTEGER NOT NULL DEFAULT 0"),
            ("monsters_defeated", "INTEGER NOT NULL DEFAULT 0"),
            ("quests_completed", "INTEGER NOT NULL DEFAULT 0"),
            ("dungeons_explored", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in cit_cols:
                conn.execute(f"ALTER TABLE citizens ADD COLUMN {col_name} {col_def};")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wildlife_entities (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                species_id TEXT NOT NULL,
                name TEXT NOT NULL,
                diet TEXT NOT NULL DEFAULT 'herbivore',
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                home_x INTEGER NOT NULL,
                home_y INTEGER NOT NULL,
                group_size INTEGER NOT NULL DEFAULT 4,
                max_group_size INTEGER NOT NULL DEFAULT 8,
                health REAL NOT NULL DEFAULT 35.0,
                max_health REAL NOT NULL DEFAULT 35.0,
                level INTEGER NOT NULL DEFAULT 1,
                threat_rank TEXT NOT NULL DEFAULT 'F',
                hunger REAL NOT NULL DEFAULT 1.0,
                age_days INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'alive',
                last_repro_tick INTEGER NOT NULL DEFAULT 0,
                color TEXT NOT NULL DEFAULT '#a3e635',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS monsters (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                species_id TEXT NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'magical_beast',
                threat_rank TEXT NOT NULL DEFAULT 'D',
                level INTEGER NOT NULL DEFAULT 5,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                home_x INTEGER NOT NULL,
                home_y INTEGER NOT NULL,
                health REAL NOT NULL DEFAULT 100.0,
                max_health REAL NOT NULL DEFAULT 100.0,
                mana REAL NOT NULL DEFAULT 30.0,
                max_mana REAL NOT NULL DEFAULT 30.0,
                attack REAL NOT NULL DEFAULT 16.0,
                defense REAL NOT NULL DEFAULT 12.0,
                magic_power REAL NOT NULL DEFAULT 12.0,
                agility REAL NOT NULL DEFAULT 12.0,
                elemental_affinity TEXT NOT NULL DEFAULT 'nature',
                abilities_json TEXT NOT NULL DEFAULT '[]',
                territory_radius INTEGER NOT NULL DEFAULT 5,
                aggression REAL NOT NULL DEFAULT 0.45,
                status TEXT NOT NULL DEFAULT 'alive',
                is_unique_guardian INTEGER NOT NULL DEFAULT 0,
                dungeon_id TEXT,
                floor_number INTEGER,
                age_days INTEGER NOT NULL DEFAULT 0,
                kills_count INTEGER NOT NULL DEFAULT 0,
                defeated_tick INTEGER,
                defeated_by_json TEXT NOT NULL DEFAULT '[]',
                color TEXT NOT NULL DEFAULT '#f43f5e',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS adventurer_parties (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                guild_id TEXT,
                guild_name TEXT,
                leader_id TEXT NOT NULL,
                leader_name TEXT NOT NULL DEFAULT '',
                member_ids_json TEXT NOT NULL DEFAULT '[]',
                member_names_json TEXT NOT NULL DEFAULT '[]',
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                home_settlement_id TEXT,
                target_x INTEGER,
                target_y INTEGER,
                active_quest_id TEXT,
                dungeon_id TEXT,
                current_floor INTEGER,
                status TEXT NOT NULL DEFAULT 'forming',
                provisions_food INTEGER NOT NULL DEFAULT 0,
                provisions_water INTEGER NOT NULL DEFAULT 0,
                provisions_salve INTEGER NOT NULL DEFAULT 0,
                loot_copper INTEGER NOT NULL DEFAULT 0,
                loot_materials_json TEXT NOT NULL DEFAULT '{}',
                party_rank TEXT NOT NULL DEFAULT 'F',
                formed_tick INTEGER NOT NULL DEFAULT 0,
                expeditions_completed INTEGER NOT NULL DEFAULT 0,
                retreat_reason TEXT,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS quests (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                quest_type TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                rank TEXT NOT NULL DEFAULT 'F',
                issuer_type TEXT NOT NULL DEFAULT 'settlement',
                issuer_id TEXT NOT NULL,
                issuer_name TEXT NOT NULL DEFAULT '',
                guild_id TEXT,
                target_x INTEGER NOT NULL DEFAULT 0,
                target_y INTEGER NOT NULL DEFAULT 0,
                target_entity_id TEXT,
                target_resource TEXT,
                target_amount INTEGER NOT NULL DEFAULT 0,
                target_floor INTEGER,
                escrow_copper INTEGER NOT NULL DEFAULT 0,
                escrow_item_ids_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'open',
                assigned_party_id TEXT,
                assigned_citizen_ids_json TEXT NOT NULL DEFAULT '[]',
                created_tick INTEGER NOT NULL DEFAULT 0,
                expires_tick INTEGER NOT NULL DEFAULT 0,
                completed_tick INTEGER,
                outcome_summary TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dungeons (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                discovered INTEGER NOT NULL DEFAULT 0,
                discovered_tick INTEGER,
                discovered_by_id TEXT,
                discovered_by_name TEXT NOT NULL DEFAULT '',
                deepest_floor_reached INTEGER NOT NULL DEFAULT 0,
                deepest_floor_cleared INTEGER NOT NULL DEFAULT 0,
                total_expeditions INTEGER NOT NULL DEFAULT 0,
                total_casualties INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dungeon_floors (
                world_id TEXT NOT NULL,
                dungeon_id TEXT NOT NULL,
                floor_number INTEGER NOT NULL,
                name TEXT NOT NULL,
                theme_elements_json TEXT NOT NULL DEFAULT '[]',
                threat_rank TEXT NOT NULL DEFAULT 'D',
                environmental_effect TEXT NOT NULL DEFAULT '',
                rooms_json TEXT NOT NULL DEFAULT '[]',
                explored_rooms INTEGER NOT NULL DEFAULT 0,
                total_rooms INTEGER NOT NULL DEFAULT 7,
                exploration_pct REAL NOT NULL DEFAULT 0.0,
                guardian_id TEXT,
                guardian_name TEXT NOT NULL DEFAULT '',
                guardian_rank TEXT NOT NULL DEFAULT 'D',
                guardian_defeated INTEGER NOT NULL DEFAULT 0,
                guardian_defeated_tick INTEGER,
                guardian_victors_json TEXT NOT NULL DEFAULT '[]',
                minor_creatures_remaining INTEGER NOT NULL DEFAULT 3,
                last_visited_tick INTEGER NOT NULL DEFAULT 0,
                unlocked INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (world_id, dungeon_id, floor_number),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expeditions (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                dungeon_id TEXT NOT NULL,
                dungeon_name TEXT NOT NULL DEFAULT '',
                party_id TEXT NOT NULL,
                party_name TEXT NOT NULL DEFAULT '',
                leader_name TEXT NOT NULL DEFAULT '',
                member_names_json TEXT NOT NULL DEFAULT '[]',
                floor_number INTEGER NOT NULL DEFAULT 1,
                floor_name TEXT NOT NULL DEFAULT '',
                started_tick INTEGER NOT NULL DEFAULT 0,
                ended_tick INTEGER,
                outcome TEXT NOT NULL DEFAULT 'active',
                rooms_mapped INTEGER NOT NULL DEFAULT 0,
                casualties INTEGER NOT NULL DEFAULT 0,
                loot_summary TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS combat_records (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                location_label TEXT NOT NULL DEFAULT 'Wilderness',
                encounter_kind TEXT NOT NULL DEFAULT 'monster',
                attacker_ids_json TEXT NOT NULL DEFAULT '[]',
                attacker_names_json TEXT NOT NULL DEFAULT '[]',
                defender_id TEXT NOT NULL DEFAULT '',
                defender_name TEXT NOT NULL DEFAULT '',
                defender_rank TEXT NOT NULL DEFAULT 'F',
                rounds INTEGER NOT NULL DEFAULT 1,
                outcome TEXT NOT NULL DEFAULT 'victory',
                damage_dealt REAL NOT NULL DEFAULT 0.0,
                damage_taken REAL NOT NULL DEFAULT 0.0,
                casualties_json TEXT NOT NULL DEFAULT '[]',
                notable_spells_json TEXT NOT NULL DEFAULT '[]',
                notable_items_json TEXT NOT NULL DEFAULT '[]',
                loot_summary TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_combat_records_world_tick ON combat_records(world_id, tick DESC);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS diplomatic_relations (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                polity_a_id TEXT NOT NULL,
                polity_a_name TEXT NOT NULL DEFAULT '',
                polity_b_id TEXT NOT NULL,
                polity_b_name TEXT NOT NULL DEFAULT '',
                state TEXT NOT NULL DEFAULT 'neutral',
                trust REAL NOT NULL DEFAULT 0.5,
                border_friction REAL NOT NULL DEFAULT 0.0,
                trade_volume INTEGER NOT NULL DEFAULT 0,
                last_change_tick INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS world_disasters (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                disaster_type TEXT NOT NULL,
                name TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                radius INTEGER NOT NULL DEFAULT 4,
                severity REAL NOT NULL DEFAULT 0.5,
                started_tick INTEGER NOT NULL DEFAULT 0,
                duration_ticks INTEGER NOT NULL DEFAULT 25,
                ends_tick INTEGER NOT NULL DEFAULT 25,
                status TEXT NOT NULL DEFAULT 'active',
                trigger_reason TEXT NOT NULL DEFAULT '',
                impact_summary TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

        ue_cols = self._table_columns(conn, "unclaimed_estates")
        if "materials_json" not in ue_cols:
            conn.execute(
                "ALTER TABLE unclaimed_estates ADD COLUMN materials_json TEXT NOT NULL DEFAULT '{}';"
            )

    def _apply_v9(self, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v9 migration for v0.9 Otherworld: Beyond the Veil.
        - All existing worlds strictly preserve otherworld_enabled=0, observer_mode='observe_only',
          ecosystems_initialized unchanged, and zero automatic Otherworlder arrivals.
        - Adds citizen origin/memory/trait/observer_influenced columns, event source_kind,
          and composite-keyed tables for observer_interventions, chronicle_entries,
          hall_of_legends_entries, and sanctuary_wards.
        """
        world_cols = self._table_columns(conn, "worlds")
        for col_name, col_def in (
            ("otherworld_enabled", "INTEGER NOT NULL DEFAULT 0"),
            ("observer_mode", "TEXT NOT NULL DEFAULT 'observe_only'"),
            ("intervention_count", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in world_cols:
                conn.execute(f"ALTER TABLE worlds ADD COLUMN {col_name} {col_def};")

        cit_cols = self._table_columns(conn, "citizens")
        for col_name, col_def in (
            ("origin_kind", "TEXT NOT NULL DEFAULT 'native'"),
            ("otherworld_background_id", "TEXT"),
            ("otherworld_arrival_tick", "INTEGER"),
            ("otherworld_memories_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("otherworld_trait_id", "TEXT"),
            ("observer_influenced", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in cit_cols:
                conn.execute(f"ALTER TABLE citizens ADD COLUMN {col_name} {col_def};")

        ev_cols = self._table_columns(conn, "world_events")
        if "source_kind" not in ev_cols:
            conn.execute("ALTER TABLE world_events ADD COLUMN source_kind TEXT NOT NULL DEFAULT 'organic';")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS observer_interventions (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                intervention_type TEXT NOT NULL,
                target_type TEXT NOT NULL DEFAULT 'world',
                target_id TEXT,
                x INTEGER,
                y INTEGER,
                parameters_json TEXT NOT NULL DEFAULT '{}',
                effect_summary TEXT NOT NULL DEFAULT '',
                ledger_delta_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_interventions_world_tick ON observer_interventions(world_id, tick DESC);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chronicle_entries (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                scope TEXT NOT NULL DEFAULT 'era',
                style TEXT NOT NULL DEFAULT 'chronicler_annals',
                narrator_mode TEXT NOT NULL DEFAULT 'deterministic',
                model_name TEXT,
                title TEXT NOT NULL,
                start_tick INTEGER NOT NULL DEFAULT 0,
                end_tick INTEGER NOT NULL DEFAULT 0,
                subject_id TEXT,
                subject_name TEXT,
                source_fact_hash TEXT NOT NULL DEFAULT '',
                deterministic_text TEXT NOT NULL DEFAULT '',
                narrative_text TEXT NOT NULL DEFAULT '',
                contains_interventions INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_chronicles_world_created ON chronicle_entries(world_id, end_tick DESC, id DESC);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS hall_of_legends_entries (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                category TEXT NOT NULL,
                entity_type TEXT NOT NULL DEFAULT 'citizen',
                entity_id TEXT NOT NULL,
                name TEXT NOT NULL,
                subtitle TEXT NOT NULL DEFAULT '',
                score REAL NOT NULL DEFAULT 0.0,
                achieved_tick INTEGER NOT NULL DEFAULT 0,
                origin_purity TEXT NOT NULL DEFAULT 'organic',
                life_status TEXT,
                summary TEXT NOT NULL DEFAULT '',
                details_json TEXT NOT NULL DEFAULT '{}',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_hall_world_cat ON hall_of_legends_entries(world_id, category, score DESC);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sanctuary_wards (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                radius INTEGER NOT NULL DEFAULT 4,
                started_tick INTEGER NOT NULL DEFAULT 0,
                expires_tick INTEGER NOT NULL DEFAULT 60,
                label TEXT NOT NULL DEFAULT 'Sanctuary Ward',
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )

    @staticmethod
    def _apply_v10(conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v10 upgrade for v1.0: Worlds Without End.
        Adds manual named world checkpoints and composite historical/analytics query indexes.
        Leaves all existing worlds, sizes, terrain hashes, and histories completely untouched.
        """
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS world_checkpoints (
                id TEXT PRIMARY KEY,
                world_id TEXT NOT NULL,
                label TEXT NOT NULL,
                tick INTEGER NOT NULL DEFAULT 0,
                year INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                snapshot_path TEXT NOT NULL,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                world_hash TEXT NOT NULL DEFAULT '',
                simulation_hash TEXT NOT NULL DEFAULT '',
                summary_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_checkpoints_world_tick ON world_checkpoints(world_id, tick DESC);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_world_events_world_tick_cat ON world_events(world_id, tick DESC, category);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_citizens_world_status_family ON citizens(world_id, life_status, family_id);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_market_tx_world_tick ON market_transactions(world_id, tick DESC);"
        )

    @staticmethod
    def _apply_v11(conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v11 upgrade for v1.1: Sovereign Worlds (Phase E).
        Adds physical road_segments and abstract faction_conflicts tables.
        Leaves all existing worlds, terrain hashes, citizens, and histories untouched.
        """
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS road_segments (
                id TEXT PRIMARY KEY,
                world_id TEXT NOT NULL,
                settlement_a_id TEXT NOT NULL,
                settlement_b_id TEXT NOT NULL,
                settlement_a_name TEXT NOT NULL,
                settlement_b_name TEXT NOT NULL,
                road_type TEXT NOT NULL DEFAULT 'dirt_road',
                status TEXT NOT NULL DEFAULT 'under_construction',
                tiles_json TEXT NOT NULL DEFAULT '[]',
                work_progress REAL NOT NULL DEFAULT 0.0,
                work_required REAL NOT NULL DEFAULT 12.0,
                condition REAL NOT NULL DEFAULT 1.0,
                built_tick INTEGER,
                observer_built INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_roads_world ON road_segments(world_id);"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS faction_conflicts (
                id TEXT PRIMARY KEY,
                world_id TEXT NOT NULL,
                polity_a_id TEXT NOT NULL,
                polity_a_name TEXT NOT NULL,
                polity_b_id TEXT NOT NULL,
                polity_b_name TEXT NOT NULL,
                ally_a_ids_json TEXT NOT NULL DEFAULT '[]',
                ally_b_ids_json TEXT NOT NULL DEFAULT '[]',
                cause TEXT NOT NULL DEFAULT 'territory',
                cause_detail TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                started_tick INTEGER NOT NULL DEFAULT 0,
                ended_tick INTEGER,
                intensity REAL NOT NULL DEFAULT 0.4,
                casualties_a INTEGER NOT NULL DEFAULT 0,
                casualties_b INTEGER NOT NULL DEFAULT 0,
                displaced_count INTEGER NOT NULL DEFAULT 0,
                settlements_changed_json TEXT NOT NULL DEFAULT '[]',
                outcome_summary TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conflicts_world_tick ON faction_conflicts(world_id, started_tick DESC);"
        )

    @classmethod
    def _apply_v12(cls, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v12 upgrade: player-directed city building.
        Adds city orders to settlements and order/payment records to buildings; existing rows keep the defaults.
        """
        if "management_json" not in cls._table_columns(conn, "settlements"):
            conn.execute("ALTER TABLE settlements ADD COLUMN management_json TEXT NOT NULL DEFAULT '{}';")
        cols = cls._table_columns(conn, "buildings")
        if "player_ordered" not in cols:
            conn.execute("ALTER TABLE buildings ADD COLUMN player_ordered INTEGER NOT NULL DEFAULT 0;")
        if "materials_paid_json" not in cols:
            conn.execute("ALTER TABLE buildings ADD COLUMN materials_paid_json TEXT;")

    @classmethod
    def _apply_v13(cls, conn: sqlite3.Connection) -> None:
        """
        Non-destructive Schema v13 upgrade: walls, towers and armies.
        Adds the armies table, and keys roads and wars by world as well as id: ids restart in every world, so two
        worlds in one file used to overwrite each other's wars, and worlds with wars could not be cloned.
        """
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS armies (
                world_id TEXT NOT NULL,
                id TEXT NOT NULL,
                data_json TEXT NOT NULL,
                PRIMARY KEY (world_id, id),
                FOREIGN KEY (world_id) REFERENCES worlds(id) ON DELETE CASCADE
            );
            """
        )
        for table in ("road_segments", "faction_conflicts"):
            row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?;", (table,)).fetchone()
            sql = row[0]
            if "id TEXT PRIMARY KEY" not in sql:
                continue
            sql = sql.replace("id TEXT PRIMARY KEY", "id TEXT NOT NULL", 1).replace(
                "FOREIGN KEY (world_id)", "PRIMARY KEY (world_id, id),\n                FOREIGN KEY (world_id)", 1
            )
            cols = ", ".join(r[1] for r in conn.execute(f"PRAGMA table_info({table});"))
            conn.execute(f"ALTER TABLE {table} RENAME TO {table}_v12;")
            conn.execute(sql)
            conn.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM {table}_v12;")
            conn.execute(f"DROP TABLE {table}_v12;")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_roads_world ON road_segments(world_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_conflicts_world_tick ON faction_conflicts(world_id, started_tick DESC);")

    @classmethod
    def _apply_v14(cls, conn: sqlite3.Connection) -> None:
        """Non-destructive Schema v14 upgrade: rival kingdoms, off in every existing world."""
        if "rivalry_json" not in cls._table_columns(conn, "worlds"):
            conn.execute("ALTER TABLE worlds ADD COLUMN rivalry_json TEXT NOT NULL DEFAULT '{}';")

    @classmethod
    def _apply_v15(cls, conn: sqlite3.Connection) -> None:
        """Non-destructive Schema v15 upgrade: goals, none chosen in any existing world."""
        if "goal_json" not in cls._table_columns(conn, "worlds"):
            conn.execute("ALTER TABLE worlds ADD COLUMN goal_json TEXT NOT NULL DEFAULT '{}';")

    @property
    def lock(self) -> threading.RLock:
        return self._lock
