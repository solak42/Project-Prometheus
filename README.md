# Project-Prometheus
======================================================================
  PROJECT PROMETHEUS v1.1.0-dev.10 — SOVEREIGN WORLDS (TESTER GUIDE)
  100% Local & Offline Artificial Civilization Simulator
======================================================================

Thank you for testing Project Prometheus! This is a standalone Windows
installer for the v1.1.0-dev.10 development build featuring the Realm
Awakening — Imperial Edition interface, illustrated character portraits,
and bundled offline fantasy soundtracks.


1. WHAT YOU DO NOT NEED
----------------------------------------------------------------------
Once installed, Project Prometheus runs 100% locally on your computer:
  - NO Antigravity required
  - NO Python installation required
  - NO Node.js installation required
  - NO internet connection required
  - NO accounts, API keys, cloud services, or subscriptions required


2. HOW TO INSTALL
----------------------------------------------------------------------
  1. Double-click:  Project_Prometheus_Setup_1.1.0-dev.10.exe
  2. If Windows SmartScreen asks for confirmation (normal for unsigned
     private test builds), click "More info" -> "Run anyway".
  3. Follow the installer prompts. You can optionally create a Desktop
     shortcut during setup.
  4. When setup finishes, leave "Launch Project Prometheus" checked to
     start immediately, or click Finish and launch later.


3. HOW TO LAUNCH
----------------------------------------------------------------------
  - Double-click the "Project Prometheus" shortcut on your Desktop or
    in the Windows Start Menu.
  - A small local status window opens and starts the offline simulation
    server strictly on your computer (http://127.0.0.1:8000).
  - The application opens automatically in a clean Microsoft Edge or
    Google Chrome app window (or your default web browser).
  - Tip: Optional offline fantasy music ("Bard's Sanctuary" and
    "Isekai Fantasy") is OFF by default. Click "Audio Off" in the bottom
    telemetry bar whenever you want to enable it.


4. HOW TO STOP SAFELY
----------------------------------------------------------------------
  - Pause or click "Save" inside the interface if desired (the app also
    autosaves automatically).
  - Close the Project Prometheus console window (or press Ctrl+C inside
    it). The engine will automatically pause, flush the SQLite database,
    and shut down cleanly.


5. YOUR SAVED WORLDS (PRIVATE TO EACH TESTER)
----------------------------------------------------------------------
  - Every tester starts with their own fresh, local database—no personal
    worlds from other computers are included in this installer.
  - Your worlds, chronicles, and automatic SQLite backups are stored in:
        %LOCALAPPDATA%\Project Prometheus\data
  - You can open this folder anytime from the Start Menu shortcut:
        Start Menu -> Project Prometheus -> Saved Worlds Folder


6. HOW TO UNINSTALL (YOUR SAVED WORLDS ARE PRESERVED BY DEFAULT)
----------------------------------------------------------------------
  - Open Windows "Installed apps" / "Add or remove programs" (or use
    Start Menu -> Project Prometheus -> Uninstall Project Prometheus).
  - At the end of uninstallation, the uninstaller asks whether you want
    to permanently delete your saved worlds and backups in
    %LOCALAPPDATA%\Project Prometheus\data.
  - Click "NO" (the default, recommended option) to keep all of your
    saved worlds safely for future updates or reinstallation.
  - Only click "YES" if you genuinely want to erase your saved worlds.
