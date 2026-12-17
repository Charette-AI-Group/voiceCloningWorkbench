"""Smoke tests for the main window."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QByteArray, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import (
    themeService,
    translationService,
    windowStateService,
)
from voiceCloningWorkBench.services.engines import installService
from voiceCloningWorkBench.ui.mainWindow import MainWindow


def testMainWindowOpens(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()

    assert mainWindow.isVisible()
    assert mainWindow.windowTitle() == "Voice Cloning Workbench"
    assert mainWindow.statusBar().currentMessage() == "Ready"


def testTheFourStepsAreTabsInOrder(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    titles = [mainWindow.tabs.tabText(i) for i in range(mainWindow.tabs.count())]

    assert titles == ["1. Record Voice", "2. Choose Model", "3. Train Voice", "4. Test Voice"]
    assert mainWindow.tabs.currentWidget() is mainWindow.recordView


def testTheModelTabFeedsTheTrainTab(qtbot) -> None:
    """The fake hardware in conftest has a GPU, which is chosen by default."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    qtbot.waitUntil(lambda: mainWindow.modelView.hardware is not None, timeout=5000)

    assert mainWindow.trainView.deviceId == "cuda:0"
    assert mainWindow.speakView.deviceId == "cuda:0"
    assert "Chatterbox Multilingual" in mainWindow.trainView.summaryLabel.text()
    assert "Test GPU" in mainWindow.trainView.summaryLabel.text()


def testANewRecordingAppearsOnTheTrainTab(qtbot, makeTake) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    assert mainWindow.trainView.recordingsList.count() == 0

    recording = makeTake("take-1", 3.0)
    mainWindow.recordView.onRecordingSaved(recording)

    assert mainWindow.trainView.recordingsList.count() == 1
    assert "take-1" in mainWindow.statusBar().currentMessage()


def testMenuBarStructure(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    menuTitles = [action.text() for action in mainWindow.menuBar().actions()]
    assert menuTitles == ["&Options", "&Help"]

    optionsItems = [a.text() for a in mainWindow.optionsMenu.actions() if not a.isSeparator()]
    assert optionsItems == ["&File Locations", "&Language", "E&xit"]
    assert any(a.isSeparator() for a in mainWindow.optionsMenu.actions())

    helpItems = [a.text() for a in mainWindow.helpMenu.actions() if not a.isSeparator()]
    assert helpItems == ["&Theme", "User &Manual...", "&About"]


def testLanguageMenuOffersEnglishAndFrenchEachInItsOwnLanguage(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    labels = [a.text() for a in mainWindow.languageMenu.actions()]
    assert labels == ["English", "Français"]
    assert all(a.isCheckable() for a in mainWindow.languageMenu.actions())
    assert mainWindow.languageGroup.isExclusive()
    assert mainWindow.languageActions["en"].isChecked()


def testThemeMenuOffersSystemLightDark(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    labels = [a.text() for a in mainWindow.themeMenu.actions()]
    assert labels == ["Use &System Theme", "&Light", "&Dark"]
    assert all(a.isCheckable() for a in mainWindow.themeMenu.actions())
    assert mainWindow.themeGroup.isExclusive()
    # Following Windows is the default.
    assert mainWindow.themeActions[themeService.systemTheme].isChecked()


def testChoosingDarkAppliesAndRemembersIt(qtbot, observableColorScheme) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    mainWindow.themeActions[themeService.darkTheme].trigger()

    # The window's own job: remember the choice and say so.
    assert themeService.loadTheme() == themeService.darkTheme
    assert "Dark theme applied" in mainWindow.statusBar().currentMessage()
    # Whether Qt then paints dark is only observable on some platforms.
    if observableColorScheme:
        assert themeService.currentColorScheme() == Qt.ColorScheme.Dark


def testSavedThemeIsRestoredOnNextLaunch(qtbot) -> None:
    first = MainWindow()
    qtbot.addWidget(first)
    first.themeActions[themeService.lightTheme].trigger()

    reopened = MainWindow()
    qtbot.addWidget(reopened)

    assert reopened.themeActions[themeService.lightTheme].isChecked()


def testChoosingFrenchForLaterIsRememberedWithoutRestarting(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    monkeypatch.setattr(mainWindow, "confirmRestart", lambda code: False)

    mainWindow.languageActions["fr"].trigger()

    assert translationService.loadLanguage() == "fr"
    assert not mainWindow.restartRequested
    assert mainWindow.isVisible()
    assert "French the next time" in mainWindow.statusBar().currentMessage()


def testRestartingForFrenchClosesTheWindowForMainToRelaunch(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    monkeypatch.setattr(mainWindow, "confirmRestart", lambda code: True)

    mainWindow.languageActions["fr"].trigger()

    assert translationService.loadLanguage() == "fr"
    assert mainWindow.restartRequested
    assert not mainWindow.isVisible()


def testARunningJobCanCallOffTheRestart(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    monkeypatch.setattr(mainWindow, "confirmRestart", lambda code: True)
    monkeypatch.setattr(mainWindow.jobController, "isBusy", lambda: True)
    monkeypatch.setattr(mainWindow, "confirmQuitDuringJob", lambda: False)

    mainWindow.languageActions["fr"].trigger()

    assert not mainWindow.restartRequested
    assert mainWindow.isVisible()
    # Still chosen: it applies the next time the app starts.
    assert translationService.loadLanguage() == "fr"
    # The job is over, so the window can close when the test ends. Not
    # monkeypatch.undo(): that also undoes the isolation in conftest, and the
    # closing window then saves its position to the real settings file.
    monkeypatch.setattr(mainWindow.jobController, "isBusy", lambda: False)


def launchesRecorded(monkeypatch, failure: OSError | None = None) -> list:
    launched: list = []

    def launchInstall(model, command):
        if failure is not None:
            raise failure
        launched.append((model, command))

    monkeypatch.setattr(installService, "launchInstall", launchInstall)
    return launched


def testInstallingAModelClosesTheAppAndOpensTheTerminal(qtbot, monkeypatch) -> None:
    """The terminal waits for the app to exit, installs, and starts it again."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    launched = launchesRecorded(monkeypatch)

    mainWindow.modelView.installRequested.emit("Coqui XTTS-v2", "pip install coqui-tts")

    assert launched == [("Coqui XTTS-v2", "pip install coqui-tts")]
    assert not mainWindow.isVisible()
    assert not mainWindow.restartRequested  # the terminal restarts it, not main()


def testARunningJobCanCallOffTheInstall(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    launched = launchesRecorded(monkeypatch)
    monkeypatch.setattr(mainWindow.jobController, "isBusy", lambda: True)
    monkeypatch.setattr(mainWindow, "confirmQuitDuringJob", lambda: False)

    mainWindow.modelView.installRequested.emit("Coqui XTTS-v2", "pip install coqui-tts")

    assert launched == []  # no terminal left waiting for an app that stays open
    assert mainWindow.isVisible()
    assert mainWindow.pendingInstall is None
    assert "not installed" in mainWindow.statusBar().currentMessage()
    # The job is over, so the window can close when the test ends. Not
    # monkeypatch.undo(): that also undoes the isolation in conftest, and the
    # closing window then saves its position to the real settings file.
    monkeypatch.setattr(mainWindow.jobController, "isBusy", lambda: False)


def testATerminalThatWillNotOpenKeepsTheAppOpenAndSaysWhy(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    launchesRecorded(monkeypatch, FileNotFoundError("powershell.exe not found"))
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(mainWindow, "showError", lambda title, text: shown.append((title, text)))

    mainWindow.modelView.installRequested.emit("Coqui XTTS-v2", "pip install coqui-tts")

    assert mainWindow.isVisible()
    title, text = shown[0]
    assert title == "Install Model"
    assert "powershell.exe not found" in text
    assert "pip install coqui-tts" in text  # so it can still be done by hand


def testChoosingTheLanguageAlreadyInUseAsksNothing(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    def refuse(code):
        raise AssertionError("no restart question for the language in use")

    monkeypatch.setattr(mainWindow, "confirmRestart", refuse)

    mainWindow.languageActions["en"].trigger()

    assert not mainWindow.restartRequested


def testTheRestartQuestionOffersRestartNowAndLater(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    seen = []

    def answer() -> None:
        box = QApplication.activeModalWidget()
        seen.extend(button.text() for button in box.buttons())
        next(b for b in box.buttons() if b.text() == "Restart Now").click()

    QTimer.singleShot(0, answer)

    assert mainWindow.confirmRestart("fr")
    assert sorted(seen) == ["Later", "Restart Now"]


def testTheInterfaceIsInFrenchWhenFrenchIsActive(qtbot) -> None:
    translationService.setLanguage("fr")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    titles = [mainWindow.tabs.tabText(i) for i in range(mainWindow.tabs.count())]
    menuTitles = [action.text() for action in mainWindow.menuBar().actions()]

    assert titles == [
        "1. Enregistrer la voix",
        "2. Choisir le modèle",
        "3. Entraîner la voix",
        "4. Tester la voix",
    ]
    assert menuTitles == ["&Options", "&Aide"]
    assert mainWindow.statusBar().currentMessage() == "Prêt"
    # Still offered in its own language, for someone who cannot read French.
    assert mainWindow.languageActions["en"].text() == "English"


def testAboutOpensTheDialogAndReportsADonation(qtbot, monkeypatch) -> None:
    """The About text itself is covered in testAboutDialog."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    monkeypatch.setattr(
        "voiceCloningWorkBench.ui.mainWindow.showAbout", lambda parent: True
    )

    mainWindow.onHelpAbout()

    assert "donation page" in mainWindow.statusBar().currentMessage()


def openedUrls(monkeypatch) -> list[str]:
    """Collect what the app asked the desktop to open, and say it worked."""
    opened: list[str] = []
    monkeypatch.setattr(
        "voiceCloningWorkBench.ui.mainWindow.QDesktopServices.openUrl",
        lambda url: opened.append(url.toString()) or True,
    )
    return opened


def testManualHasTheStandardHelpShortcut(qtbot) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    assert mainWindow.manualAction.shortcut() == QKeySequence.StandardKey.HelpContents


def testTheStubManualShipsWithTheTemplate() -> None:
    """Without it the menu item would fail the first time anybody clicked it."""
    assert appConfig.manualPath.exists()
    assert appConfig.manualPath.read_text(encoding="utf-8").strip()


def testNothingIsPublishedUntilTheAuthorSaysSo() -> None:
    """A new app has no manual online, so the default must not pretend it has."""
    assert appConfig.manualUrl == ""


def testTheLocalCopyIsOpenedWhenNothingIsPublished(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    opened = openedUrls(monkeypatch)

    mainWindow.openManual(publishedIsReachable=False)

    assert len(opened) == 1
    assert opened[0].startswith("file:")
    assert opened[0].endswith("README.md")
    assert "local copy" in mainWindow.statusBar().currentMessage()


def testAFrenchWindowOpensTheFrenchManual(qtbot, monkeypatch) -> None:
    translationService.setLanguage("fr")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    opened = openedUrls(monkeypatch)

    mainWindow.openManual(publishedIsReachable=False)

    assert len(opened) == 1
    assert opened[0].endswith("docs/manual/fr/README.md")


def testThePublishedCopyWinsWhenItAnswers(qtbot, monkeypatch) -> None:
    """Set manualUrl and the behaviour switches, with no other change."""
    monkeypatch.setattr(appConfig, "manualUrl", "https://example.invalid/manual")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    opened = openedUrls(monkeypatch)

    mainWindow.openManual(publishedIsReachable=True)

    assert opened == ["https://example.invalid/manual"]
    assert "browser" in mainWindow.statusBar().currentMessage()


def testAMissingManualLeavesTheReaderAnAddress(qtbot, monkeypatch, tmp_path) -> None:
    """Nothing opened, so the path has to be readable somewhere."""
    monkeypatch.setattr(appConfig, "manualPath", tmp_path / "gone.md")
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    openedUrls(monkeypatch)
    shown: list[str] = []
    monkeypatch.setattr(
        "voiceCloningWorkBench.ui.mainWindow.QMessageBox.information",
        lambda parent, title, text: shown.append(text),
    )

    mainWindow.openManual(publishedIsReachable=False)

    assert shown and "gone.md" in shown[0]
    assert "nothing published" in shown[0]


def testTheCheckRunsOffTheInterfaceThread(qtbot, monkeypatch) -> None:
    """A network probe can hang until its timeout; the window must not."""
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    openedUrls(monkeypatch)

    with qtbot.waitSignal(mainWindow.manualAction.changed, timeout=5000):
        mainWindow.onHelpManual()
    # Disabled while the probe is in flight, so it cannot be started twice.
    assert not mainWindow.manualAction.isEnabled()

    assert mainWindow.manualWorker is not None
    mainWindow.manualWorker.wait(5000)
    qtbot.waitUntil(lambda: mainWindow.manualWorker is None, timeout=5000)
    assert mainWindow.manualAction.isEnabled()


def testTheWindowReopensWhereItWasClosed(qtbot) -> None:
    first = MainWindow()
    qtbot.addWidget(first)
    first.show()
    qtbot.waitExposed(first)
    # Above the window's minimum, which grows with what the tabs show: a model's
    # repair instructions on Choose Model made it taller than 640 here once.
    size = first.minimumSizeHint().expandedTo(QSize(900, 640)) + QSize(20, 20)
    # Inside the screen, with room for the frame and title bar: Qt moves and
    # shrinks a restored window that would not fit, which is the business of the
    # missing-monitor test below. Qt's offscreen screen is 800 wide unless told
    # otherwise, narrower than this window; the workflow tells it otherwise.
    available = first.screen().availableGeometry()
    room = available.size() - size - QSize(80, 80)
    if room.width() < 0 or room.height() < 0:
        pytest.skip(
            f"a {available.width()}x{available.height()} screen cannot hold a "
            f"{size.width()}x{size.height()} window without Qt moving it"
        )
    offset = QPoint(40 + min(120, room.width()), 40 + min(100, room.height()))
    first.setGeometry(QRect(available.topLeft() + offset, size))
    qtbot.waitUntil(lambda: first.geometry().size() == size)
    expected = first.geometry()
    first.close()

    second = MainWindow()
    qtbot.addWidget(second)
    second.show()
    qtbot.waitExposed(second)

    assert second.geometry() == expected


def testAMaximizedWindowReopensMaximized(qtbot) -> None:
    first = MainWindow()
    qtbot.addWidget(first)
    first.showMaximized()
    qtbot.waitUntil(first.isMaximized)
    first.close()

    second = MainWindow()
    qtbot.addWidget(second)

    # Before show(), so it opens maximized instead of flashing at normal size.
    assert second.windowState() & Qt.WindowState.WindowMaximized


def testAWindowLeftOnAMissingMonitorComesBackOnScreen(qtbot) -> None:
    """Closing on a second monitor and unplugging it must not lose the window."""
    lost = MainWindow()
    qtbot.addWidget(lost)
    lost.setGeometry(QRect(-30000, -30000, 900, 640))
    windowStateService.saveWindowGeometry(lost.saveGeometry())

    second = MainWindow()
    qtbot.addWidget(second)
    second.show()
    qtbot.waitExposed(second)

    screens = [screen.availableGeometry() for screen in QGuiApplication.screens()]
    assert any(area.contains(second.geometry().topLeft()) for area in screens)


def testUnreadableGeometryFallsBackToTheDefaultSize(qtbot) -> None:
    windowStateService.saveWindowGeometry(QByteArray(b"not a window geometry"))

    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)

    assert mainWindow.size() == QSize(appConfig.defaultWindowWidth, appConfig.defaultWindowHeight)


def testACancelledQuitDoesNotSaveThePosition(qtbot, monkeypatch) -> None:
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    monkeypatch.setattr(mainWindow.jobController, "isBusy", lambda: True)
    monkeypatch.setattr(mainWindow, "confirmQuitDuringJob", lambda: False)

    mainWindow.close()

    assert mainWindow.isVisible()
    assert windowStateService.loadWindowGeometry() is None
    # The job is over, so the window can close when the test ends. Not
    # monkeypatch.undo(): that also undoes the isolation in conftest, and the
    # closing window then saves its position to the real settings file.
    monkeypatch.setattr(mainWindow.jobController, "isBusy", lambda: False)
