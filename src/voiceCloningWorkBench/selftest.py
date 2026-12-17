"""Check that a packaged copy of the app has everything it needs, and say so.

Worth having because what packaging loses, it loses quietly. A missing icon
gives a blank tile, a missing translation an English window in French, a
missing manual a Help item that opens nothing, and a private Python without pip
an Install Model button that opens a terminal only to fail in it. None of them
shows until someone presses the wrong thing.

So the build runs this on the bundle it made and refuses to publish one that
fails:

    python\\python.exe -m voiceCloningWorkBench.main --selftest report.txt

Everything here is read-only. The window is built offscreen against throwaway
settings and folders, so it never reads or writes the user's own. It makes no
network request, and it neither imports PyTorch nor needs it.
"""

from __future__ import annotations

import importlib.util
import os
import site
import sys
import tempfile
from pathlib import Path

from voiceCloningWorkBench import appConfig

expectedTabs = 4


def resourceChecks() -> list[tuple[str, bool, str]]:
    """Every bundled file the app reaches for, and whether it is there."""
    files = [
        ("applicationIcon", appConfig.iconFile),
        ("frenchTranslation", appConfig.translationsDir / "fr.json"),
        ("readingScript", appConfig.readingScriptPaths["en"]),
        ("frenchReadingScript", appConfig.readingScriptPaths["fr"]),
        ("manual", appConfig.manualPath),
        ("frenchManual", appConfig.frenchManualPath),
    ]
    return [(name, path.is_file(), str(path)) for name, path in files]


def pythonCheck() -> tuple[bool, str]:
    """The interpreter can install into itself: Install Model and Install PyTorch need it.

    Packaged, it must also be the app's own Python, cut off from a user site
    folder, whose packages would otherwise be imported ahead of the app's.
    """
    from voiceCloningWorkBench.services.engines.installService import consolePython

    console = consolePython()
    if importlib.util.find_spec("pip") is None:
        return False, f"pip is missing from {sys.prefix}"
    if not console.is_file():
        return False, f"no console Python at {console}"
    if appConfig.isPackaged:
        if Path(sys.prefix).parent != appConfig.appRoot:
            return False, f"{sys.prefix} is not the app's own Python"
        if site.ENABLE_USER_SITE:
            return False, "the user site folder is on the path"
    return True, f"{sys.version.split()[0]} at {sys.prefix}, pip installs with {console}"


def isolate() -> Path:
    """Point every folder and the settings at a scratch folder, before any window exists."""
    scratch = Path(tempfile.mkdtemp(prefix="voiceCloningWorkbenchSelftest"))
    appConfig.appDataDir = scratch / "appData"
    appConfig.settingsFile = scratch / "appData" / "settings.ini"
    appConfig.documentsDir = scratch / "documents"
    appConfig.dataRootDir = scratch / "documents" / appConfig.appName
    for name, folder in (
        ("recordingsDir", "Original Voices"),
        ("voicesDir", "Cloned Voices"),
        ("samplesDir", "Generated Samples"),
        ("favoritesDir", "Favorite Samples"),
        ("modelsDir", "Models"),
    ):
        setattr(appConfig, name, appConfig.dataRootDir / folder)
    appConfig.legacyWorkspaceDir = scratch / "appData" / "workspace"
    return scratch


def windowCheck() -> tuple[bool, str]:
    """Build the window offscreen: proof that Qt, its multimedia and every import came up."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    isolate()
    try:
        from PySide6.QtMultimedia import QMediaDevices, QMediaPlayer
        from PySide6.QtWidgets import QApplication

        from voiceCloningWorkBench.main import setAppIdentity
        from voiceCloningWorkBench.services import translationService
        from voiceCloningWorkBench.ui.mainWindow import MainWindow

        application = QApplication.instance() or QApplication([])
        setAppIdentity(application)
        translationService.setLanguage("fr")
        french = translationService.tr("Install Model")
        translationService.setLanguage("en")
        microphones = len(QMediaDevices.audioInputs())
        # False when Qt found no media backend: FFmpeg's plugin, or a library it needs.
        canPlay = QMediaPlayer().isAvailable()
        window = MainWindow()
        title = window.windowTitle()
        wornIcon = not window.windowIcon().isNull()
        tabs = window.tabs.count()
        window.close()
    except Exception as exc:  # a build that cannot start must say why
        return False, f"{type(exc).__name__}: {exc}"
    if not wornIcon:
        return False, "the window is not wearing its icon"
    if tabs != expectedTabs:
        return False, f"expected {expectedTabs} tabs, found {tabs}"
    if french == "Install Model":
        return False, "the French translation did not load"
    if not canPlay:
        return False, "Qt Multimedia has no backend to play sound with"
    return True, f"{title}, {tabs} tabs, {microphones} microphone(s) seen"


def report() -> tuple[str, bool]:
    """The whole report, and whether the build is shippable."""
    lines = [
        f"app={appConfig.appName} {appConfig.appVersion}",
        f"platform={sys.platform}",
        f"packaged={appConfig.isPackaged}",
        f"appRoot={appConfig.appRoot}",
        f"python={sys.executable}",
    ]
    passed = True
    for name, found, detail in resourceChecks():
        lines.append(f"{name}={'ok' if found else 'MISSING'}  {detail}")
        passed = passed and found
    for name, check in (("python", pythonCheck), ("window", windowCheck)):
        ok, detail = check()
        lines.append(f"{name}={'ok' if ok else 'FAILED'}  {detail}")
        passed = passed and ok
    lines.append(f"result={'ok' if passed else 'FAILED'}")
    return "\n".join(lines), passed


def runSelfTest(reportPath: str | None = None) -> int:
    text, passed = report()
    if reportPath:
        Path(reportPath).write_text(text + "\n", encoding="utf-8")
    if sys.stdout is not None:
        print(text)
    return 0 if passed else 1
