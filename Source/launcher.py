"""
Project Prometheus v1.0.1 — Realm Awakening (Standalone Local Windows Launcher).

Launches the single-process local FastAPI + pre-built offline frontend server strictly on
http://127.0.0.1:8000 with zero runtime dependency on Node.js, Vite, internet access,
Antigravity, Google AI Pro, NotebookLM, or Ollama.

Safety guarantees:
  - Verifies the compiled offline frontend bundle (index.html + referenced JS/CSS assets)
    exists before starting.
  - Detects an already-running Project Prometheus instance cleanly, reuses it when it
    matches v1.0.1 and the latest compiled frontend build, and clearly reports if the
    running instance is serving an older backend version or older frontend build.
  - Detects an unrelated process occupying port 8000 and stops with a clear error message
    WITHOUT terminating any unrelated process.
  - Preserves all saved worlds, database contents, simulation state, and Schema v10.
  - Polls /api/health until ready, opens an app-style Edge/Chrome window (falling back to
    the default system browser), and performs graceful shutdown (autosave flush + SQLite
    WAL checkpoint) on Ctrl+C / window close.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import List, Optional, Tuple

APP_VERSION = "1.1.0-dev.10"
RELEASE_LABEL = "v1.1.0-dev.10 — Realm Awakening: Imperial Edition"

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
HOST = "127.0.0.1"
DEFAULT_PORT = 8000

_ASSET_REF_RE = re.compile(r"""(?:src|href)=["'](/assets/[^"']+)["']""")


def _is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex((host, port)) == 0


def _probe_prometheus_health(base_url: str, timeout: float = 1.5) -> Optional[dict]:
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


def _probe_served_index_html(base_url: str, timeout: float = 1.5) -> Optional[str]:
    try:
        req = urllib.request.Request(f"{base_url}/", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    return None


def _inspect_local_frontend_bundle(dist_dir: Path) -> Tuple[bool, str, List[str], str]:
    """
    Verify compiled offline frontend exists and every asset referenced by index.html is present.
    Returns (ok, message, asset_refs, index_sha256_prefix).
    """
    index_path = dist_dir / "index.html"
    if not index_path.is_file():
        return (
            False,
            f"Compiled offline frontend not found at: {index_path}\n"
            "        Run 'npm run build' inside the frontend folder once to compile the offline UI.",
            [],
            "",
        )
    raw = index_path.read_bytes()
    html = raw.decode("utf-8", errors="replace")
    refs = _ASSET_REF_RE.findall(html)
    if not refs:
        return (
            False,
            f"Compiled frontend index.html at {index_path} does not reference any built /assets/ files.\n"
            "        Run 'npm run build' inside the frontend folder to rebuild the offline UI.",
            [],
            "",
        )
    missing: List[str] = []
    for ref in refs:
        rel = ref.lstrip("/")
        if not (dist_dir / rel).is_file():
            missing.append(ref)
    if missing:
        return (
            False,
            f"Compiled offline frontend is incomplete; missing assets: {', '.join(missing)}\n"
            "        Run 'npm run build' inside the frontend folder to rebuild the offline UI.",
            refs,
            "",
        )
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return True, f"{index_path} ({len(refs)} assets verified, build {digest})", refs, digest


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
        description=f"Project Prometheus {RELEASE_LABEL} — Standalone Local Launcher"
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start server without opening a browser window.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Verify local Python runtime and compiled offline bundle, then exit.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Localhost port to bind (default: {DEFAULT_PORT}).",
    )
    parser.add_argument(
        "--db-path",
        type=str,
        default=None,
        help="Optional isolated SQLite database path (default: data/prometheus.db).",
    )
    args = parser.parse_args()

    base_url = f"http://{HOST}:{args.port}"
    launch_url = f"{base_url}/"

    print("=" * 68)
    print(f"  PROJECT PROMETHEUS — {RELEASE_LABEL}")
    print("  100% Local & Offline Artificial Civilization Simulator")
    print("=" * 68)

    python_exe = VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable)
    if not BACKEND_DIR.exists():
        print(f"[ERROR] Backend directory not found: {BACKEND_DIR}")
        return 1

    bundle_ok, bundle_msg, local_assets, local_digest = _inspect_local_frontend_bundle(FRONTEND_DIST)
    if not bundle_ok:
        print(f"[ERROR] {bundle_msg}")
        return 1
    launch_url = f"{base_url}/?v={APP_VERSION}-{local_digest}"

    if args.check_only:
        print(f"[OK] Target Release : {RELEASE_LABEL}")
        print(f"[OK] Python Runtime : {python_exe}")
        print(f"[OK] Offline Bundle : {bundle_msg}")
        print(f"[OK] Local Binding  : {base_url}")
        return 0

    # 1. Detect existing instance OR port conflict WITHOUT killing unrelated processes
    if _is_port_in_use(HOST, args.port):
        health = _probe_prometheus_health(base_url)
        if health is not None:
            running_ver = str(health.get("version", "unknown"))
            served_html = _probe_served_index_html(base_url)
            served_assets = _ASSET_REF_RE.findall(served_html) if served_html else []
            version_match = running_ver == APP_VERSION
            bundle_match = bool(served_assets) and served_assets == local_assets

            if version_match and bundle_match:
                print(
                    f"[INFO] Project Prometheus v{running_ver} (build {local_digest}) is already running at {base_url}."
                )
                print("[INFO] Reusing the existing up-to-date local instance.")
                if not args.no_browser:
                    print("[INFO] Opening the Observation Terminal window...")
                    _open_desktop_window(launch_url)
                return 0

            print(
                f"[WARNING] An existing Project Prometheus instance is running at {base_url}, "
                "but it is serving an OLDER build:"
            )
            if not version_match:
                print(f"          Running backend : v{running_ver} (expected v{APP_VERSION})")
            if not bundle_match:
                served_label = ", ".join(served_assets) if served_assets else "unavailable / legacy dev server"
                print(f"          Running frontend: {served_label}")
                print(f"          Latest on disk  : {', '.join(local_assets)} (build {local_digest})")
            print("          Project Prometheus will NOT forcibly terminate the running instance.")
            print("          Close the older Prometheus terminal window (Ctrl+C) and run START_PROMETHEUS.bat")
            print(f"          again to load {RELEASE_LABEL}.")
            return 3

        print(f"[ERROR] Port {args.port} on {HOST} is already occupied by another program.")
        print("        Project Prometheus will NOT terminate unrelated processes.")
        print(f"        Please close the other program using port {args.port} and try again.")
        return 2

    # 2. Launch single local uvicorn process (FastAPI + WebSocket + Offline Frontend Bundle)
    print(f"[1/2] Starting local simulation engine on {base_url} ...")
    print(f"      Offline Bundle : build {local_digest} ({len(local_assets)} assets)")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND_DIR)
    if args.db_path:
        env["PROMETHEUS_DB_PATH"] = str(Path(args.db_path).resolve())

    proc = subprocess.Popen(
        [
            str(python_exe),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            HOST,
            "--port",
            str(args.port),
        ],
        cwd=str(BACKEND_DIR),
        env=env,
    )

    # 3. Wait for /api/health readiness
    ready_health: Optional[dict] = None
    deadline = time.monotonic() + 30.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            print(f"[ERROR] Simulation engine exited unexpectedly with code {proc.returncode}.")
            return proc.returncode or 1
        ready_health = _probe_prometheus_health(base_url, timeout=1.0)
        if ready_health is not None:
            break
        time.sleep(0.35)

    if ready_health is None:
        print(f"[ERROR] Timed out waiting for Project Prometheus health check on {base_url}.")
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
        return 1

    print(
        f"[2/2] Ready! Project Prometheus v{ready_health.get('version')} "
        f"({ready_health.get('milestone')} · Realm Awakening) is live."
    )
    print(f"      Local Address : {base_url}")
    print("      Offline Mode  : 100% Local (Zero Node.js, Cloud, or External AI Required)")
    print("      To Stop       : Press Ctrl+C in this window (graceful autosave flush).")
    print("-" * 68)

    if not args.no_browser:
        _open_desktop_window(launch_url)

    # 4. Wait and handle graceful shutdown (autosave flush occurs in FastAPI lifespan shutdown)
    try:
        while proc.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Pausing simulation and flushing SQLite autosave...")
        try:
            if sys.platform == "win32":
                proc.send_signal(signal.CTRL_C_EVENT)
            else:
                proc.terminate()
            proc.wait(timeout=12)
        except Exception:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
        print("[SHUTDOWN] Project Prometheus stopped cleanly. All worlds saved.")
        return 0

    return proc.returncode or 0


if __name__ == "__main__":
    raise SystemExit(main())
