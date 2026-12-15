# Voice Cloning Workbench

Voice Cloning Workbench desktop app (PySide6)

## One-time setup

```powershell
cd W:\projects\26VCWB
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Daily workflow

```powershell
cd W:\projects\26VCWB
.\.venv\Scripts\Activate.ps1
voice-cloning-work-bench
```

Or without the script entry point:

```powershell
python -m voiceCloningWorkBench.main
```

Or just double-click **`runApp.cmd`** in the project folder (needs the one-time setup done first).

## Tests and lint

```powershell
pytest
ruff check src tests
```

## Structure

| Layer | Folder | Purpose |
|-------|--------|---------|
| Entry | `src/voiceCloningWorkBench/main.py` | Start `QApplication`, show main window |
| Config | `src/voiceCloningWorkBench/appConfig.py` | Paths, defaults, app metadata |
| UI | `src/voiceCloningWorkBench/ui/` | Widgets and dialogs only |
| Services | `src/voiceCloningWorkBench/services/` | Business logic (no Qt widgets) |
| Models | `src/voiceCloningWorkBench/models/` | Plain Python data types |

See `AGENTS.md` for architecture and naming conventions (for you and AI agents).

---
*Created from the Qt App Template.*
