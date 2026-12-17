"""Application entry point — wiring only."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import restartService, themeService, translationService
from voiceCloningWorkBench.ui.dialogs.folderMoveDialog import prepareFolders
from voiceCloningWorkBench.ui.mainWindow import MainWindow


def configureLogging() -> None:
    """A log file always; the console too when there is one.

    Under pythonw (runApp.cmd) there is no console and sys.stdout is None.
    The model libraries print download progress regardless, and some of them
    fail outright writing to None, so their output goes to a file instead.
    """
    appConfig.appDataDir.mkdir(parents=True, exist_ok=True)
    hasConsole = sys.stderr is not None
    if sys.stdout is None or sys.stderr is None:
        console = open(appConfig.consoleLogFile, "w", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = sys.stdout or console
        sys.stderr = sys.stderr or console
    handlers: list[logging.Handler] = [
        logging.handlers.RotatingFileHandler(
            appConfig.logFile, maxBytes=2_000_000, backupCount=2, encoding="utf-8"
        )
    ]
    if hasConsole:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def setAppIdentity(app: QApplication) -> None:
    """The app's icon on every window, and a taskbar button under its own name.

    Call before the first window appears: Windows files a window under the
    ID its process had when the window was created.
    """
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                appConfig.appUserModelId
            )
        except (AttributeError, OSError):
            pass  # the taskbar files it under Python instead - nothing worse
    if appConfig.iconFile.is_file():
        app.setWindowIcon(QIcon(str(appConfig.iconFile)))


def main() -> int:
    if "--selftest" in sys.argv:
        # Before logging or anything else that writes to the user's folders.
        from voiceCloningWorkBench.selftest import runSelfTest

        index = sys.argv.index("--selftest")
        reportPath = sys.argv[index + 1] if index + 1 < len(sys.argv) else None
        return runSelfTest(reportPath)
    configureLogging()
    app = QApplication(sys.argv)
    app.setApplicationName(appConfig.appName)
    app.setApplicationVersion(appConfig.appVersion)
    app.setOrganizationName(appConfig.organizationName)
    setAppIdentity(app)
    # Follows Windows unless the user picked an override under Help > Theme.
    themeService.applyTheme(themeService.loadTheme())
    # Before any window exists: every label is created in this language.
    translationService.setLanguage(translationService.loadLanguage())
    # Before anything imports a model library: Hugging Face reads its download
    # folder once, at import. Moves the user chose happen here, with no file open.
    prepareFolders()

    mainWindow = MainWindow()
    mainWindow.show()

    exitCode = app.exec()
    if mainWindow.restartRequested:
        # The language changed under Options > Language.
        restartService.relaunch()
    if mainWindow.jobStillRunning:
        # A model was still downloading or loading and cannot be interrupted.
        # Letting Python tear down a running QThread aborts with a crash
        # dialog; ending the process here is the clean way out.
        logging.shutdown()
        os._exit(exitCode)
    return exitCode


if __name__ == "__main__":
    raise SystemExit(main())
