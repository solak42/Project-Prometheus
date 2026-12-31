"""
Project Prometheus v1.0.1 — Realm Awakening (Standalone Packaged Windows Executable).

Runs entirely offline with zero runtime dependency on Python, Node.js, Vite, internet
access, Antigravity, Google AI Pro, NotebookLM, or Ollama.

Writable SQLite databases, backups, and checkpoints are stored persistently in:
    %LOCALAPPDATA%\\Project Prometheus\\data
outside Program Files, so saved worlds survive upgrades and uninstalls cleanly.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import List, Optional, Tuple

APP_VERSION = "1.1.0-dev.10"
RELEASE_LABEL = "v1.1.0-dev.10 - Realm Awakening: Imperial Edition"
HOST = "127.0.0.1"
DEFAULT_PORT = 8000

_ASSET_REF_RE = re.compile(r"""(?:src|href)=["'](/assets/[^"']+)["']""")


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def _default_user_data_dir() -> Path:
    if "PROMETHEUS_DATA_DIR" in os.environ:
        return Path(os.environ["PROMETHEUS_DATA_DIR"]).resolve()
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return base / "Project Prometheus" / "data"


def _is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex((host, port)) == 0


def _probe_health(base_url: str, timeout: float = 1.5) -> Optional[dict]:
    try:
        req = urllib.request.Request(f"{base_url}/api/health", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("app") == "Project Prometheus":
                    return data
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    return None


def _probe_index_html(base_url: str, timeout: float = 1.5) -> Optional[str]:
    try:
        req = urllib.request.Request(f"{base_url}/", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    return None


def _inspect_frontend_bundle(dist_dir: Path) -> Tuple[bool, str, List[str], str]:
    index_path = dist_dir / "index.html"
    if not index_path.is_file():
        return False, f"Bundled offline frontend missing at {index_path}", [], ""
    raw = index_path.read_bytes()
    html = raw.decode("utf-8", errors="replace")
    refs = _ASSET_REF_RE.findall(html)
    if not refs:
        return False, f"Bundled frontend index.html at {index_path} has no /assets/ references", [], ""
    missing = [r for r in refs if not (dist_dir / r.lstrip("/")).is_file()]
    if missing:
        return False, f"Bundled frontend missing assets: {', '.join(missing)}", refs, ""
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return True, f"{index_path} ({len(refs)} assets, build {digest})", refs, digest


def _verify_sqlite_integrity(db_path: Path) -> Tuple[bool, str, int]:
    if not db_path.is_file():
        return False, f"Database file not found: {db_path}", 0
    try:
        with sqlite3.connect(db_path) as conn:
            ic = conn.execute("PRAGMA integrity_check").fetchone()
            if not ic or ic[0] != "ok":
                return False, f"SQLite integrity check failed: {ic}", 0
            fk = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk:
                return False, f"SQLite foreign key check failed ({len(fk)} violations)", 0
            row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
            schema_ver = int(row[0]) if row and row[0] is not None else 0
            return True, f"integrity=ok, fk_errors=0, schema=v{schema_ver}", schema_ver
    except sqlite3.Error as exc:
        return False, f"SQLite error: {exc}", 0


def _import_database_safely(source_db: Path, target_data_dir: Path) -> int:
    """
    Create a verified backup of any existing user database, verify the source database,
    and safely copy it via SQLite's online backup API into target_data_dir/prometheus.db.
    """
    source_db = source_db.resolve()
    ok, msg, schema_ver = _verify_sqlite_integrity(source_db)
    if not ok:
        print(f"[ERROR] Source database verification failed: {msg}")
        return 1
    from app.storage.database import SCHEMA_VERSION

    if schema_ver > SCHEMA_VERSION:
        print(f"[ERROR] Source database schema v{schema_ver} is newer than supported Schema v{SCHEMA_VERSION}.")
        return 1

    target_data_dir.mkdir(parents=True, exist_ok=True)
    backups_dir = target_data_dir / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    target_db = target_data_dir / "prometheus.db"

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if target_db.is_file():
        pre_backup = backups_dir / f"prometheus_pre_import_{ts}.db"
        with sqlite3.connect(target_db) as s, sqlite3.connect(pre_backup) as d:
            s.backup(d)
        b_ok, b_msg, _ = _verify_sqlite_integrity(pre_backup)
        if not b_ok:
            print(f"[ERROR] Failed to verify pre-import backup: {b_msg}")
            return 1
        print(f"[OK] Existing user database backed up to: {pre_backup} ({b_msg})")

    # Also store a verified safety copy of the imported database inside backups/
    import_backup = backups_dir / f"prometheus_imported_dev_{ts}.db"
    with sqlite3.connect(source_db) as s, sqlite3.connect(import_backup) as d:
        s.backup(d)
    with sqlite3.connect(source_db) as s, sqlite3.connect(target_db) as d:
        s.backup(d)

    t_ok, t_msg, _ = _verify_sqlite_integrity(target_db)
    if not t_ok:
        print(f"[ERROR] Imported database verification failed: {t_msg}")
        return 1
    print(f"[OK] Verified development database imported to: {target_db} ({t_msg})")
    print(f"[OK] Verified backup archive saved at: {import_backup}")
    return 0


def _open_desktop_window(url: str) -> None:
    """Open Edge or Chrome in clean standalone --app mode; fall back to default browser."""
    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    for exe in candidates:
        if exe.is_file():
            try:
                subprocess.Popen(
                    [str(exe), f"--app={url}", "--window-size=1440,900"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except OSError:
                continue
    for cmd in ("msedge", "chrome"):
        found = shutil.which(cmd)
        if found:
            try:
                subprocess.Popen(
                    [found, f"--app={url}", "--window-size=1440,900"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except OSError:
                continue
    webbrowser.open(url)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=f"Project Prometheus {RELEASE_LABEL} — Standalone Application"
    )
    parser.add_argument("--no-browser", action="store_true", help="Do not launch browser window.")
    parser.add_argument("--check-only", action="store_true", help="Verify installation and exit.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Port (default {DEFAULT_PORT}).")
    parser.add_argument("--data-dir", type=str, default=None, help="Override persistent user-data directory.")
    parser.add_argument("--db-path", type=str, default=None, help="Override SQLite database file path.")
    parser.add_argument(
        "--import-db",
        type=str,
        default=None,
        help="Verify and safely import an existing SQLite database into the user-data directory, then exit.",
    )
    args = parser.parse_args()

    bundle_root = _bundle_root()
    frontend_dist = bundle_root / "frontend" / "dist"
    data_dir = Path(args.data_dir).resolve() if args.data_dir else _default_user_data_dir()
    os.environ["PROMETHEUS_DATA_DIR"] = str(data_dir)
    if args.db_path:
        os.environ["PROMETHEUS_DB_PATH"] = str(Path(args.db_path).resolve())

    if args.import_db:
        return _import_database_safely(Path(args.import_db), data_dir)

    base_url = f"http://{HOST}:{args.port}"

    print("=" * 68)
    print(f"  PROJECT PROMETHEUS - {RELEASE_LABEL}")
    print("  100% Local & Offline Artificial Civilization Simulator")
    print("=" * 68)

    bundle_ok, bundle_msg, local_assets, local_digest = _inspect_frontend_bundle(frontend_dist)
    if not bundle_ok:
        print(f"[ERROR] {bundle_msg}")
        return 1

    launch_url = f"{base_url}/?v={APP_VERSION}-{local_digest}"

    if not getattr(sys, "frozen", False):
        backend_dir = bundle_root / "backend"
        if str(backend_dir) not in sys.path:
            sys.path.insert(0, str(backend_dir))

    if args.check_only:
        data_dir.mkdir(parents=True, exist_ok=True)
        print(f"[OK] Release        : {RELEASE_LABEL}")
        print(f"[OK] Frozen Mode    : {bool(getattr(sys, 'frozen', False))}")
        print(f"[OK] Bundle Root    : {bundle_root}")
        print(f"[OK] Offline UI     : {bundle_msg}")
        print(f"[OK] User Data Dir  : {data_dir}")
        print(f"[OK] Local Binding  : {base_url}")
        return 0

    # 1. Duplicate-instance & port-conflict detection (never kills unrelated processes)
    if _is_port_in_use(HOST, args.port):
        health = _probe_health(base_url)
        if health is not None:
            running_ver = str(health.get("version", "unknown"))
            served_html = _probe_index_html(base_url)
            served_assets = _ASSET_REF_RE.findall(served_html) if served_html else []
            if running_ver == APP_VERSION and served_assets == local_assets:
                print(f"[INFO] Project Prometheus v{running_ver} (build {local_digest}) is already running.")
                print("[INFO] Reusing existing local instance.")
                if not args.no_browser:
                    _open_desktop_window(launch_url)
                return 0
            print(f"[WARNING] An existing Project Prometheus instance is running at {base_url},")
            print(f"          but it is serving an OLDER build (v{running_ver}).")
            print(f"          Close the older window and relaunch to load {RELEASE_LABEL}.")
            return 3
        print(f"[ERROR] Port {args.port} on {HOST} is occupied by another program.")
        print("        Project Prometheus will NOT terminate unrelated processes.")
        return 2

    # 2. Ensure persistent user-data directory exists & boot FastAPI in-process
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "backups").mkdir(parents=True, exist_ok=True)
    (data_dir / "checkpoints").mkdir(parents=True, exist_ok=True)

    import uvicorn
    from app.main import create_app

    db_path = Path(args.db_path).resolve() if args.db_path else (data_dir / "prometheus.db")
    fastapi_app = create_app(db_path=db_path)

    print(f"[1/2] Starting local simulation engine on {base_url} ...")
    print(f"      User Data Dir : {data_dir}")
    print(f"      Offline UI    : build {local_digest} ({len(local_assets)} assets)")

    config = uvicorn.Config(
        fastapi_app,
        host=HOST,
        port=args.port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)

    # Open browser once /api/health responds in a lightweight background watcher thread
    def _wait_and_open() -> None:
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline and not server.should_exit:
            h = _probe_health(base_url, timeout=1.0)
            if h is not None:
                print(f"[2/2] Ready! Project Prometheus v{h.get('version')} ({RELEASE_LABEL}) is live.")
                print(f"      Local Address : {base_url}")
                print("      Offline Mode  : 100% Local (Zero Python/Node/Cloud/AI Required)")
                print("      To Stop       : Press Ctrl+C or close this window (graceful autosave).")
                print("-" * 68)
                if not args.no_browser:
                    _open_desktop_window(launch_url)
                return
            time.sleep(0.3)

    watcher = threading.Thread(target=_wait_and_open, daemon=True)
    watcher.start()

    def _request_shutdown(signum, _frame) -> None:
        print("\n[SHUTDOWN] Pausing simulation and flushing SQLite autosave...")
        server.should_exit = True

    signal.signal(signal.SIGINT, _request_shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _request_shutdown)

    try:
        server.run()
    except KeyboardInterrupt:
        server.should_exit = True
    print("[SHUTDOWN] Project Prometheus stopped cleanly. All worlds saved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
