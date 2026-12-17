"""Main application window."""

from __future__ import annotations

from functools import partial

from PySide6.QtCore import QUrl
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QDesktopServices,
    QKeySequence,
)
from PySide6.QtWidgets import QMainWindow, QMessageBox

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import (
    themeService,
    translationService,
    windowStateService,
)
from voiceCloningWorkBench.services.cloning.voiceCloningService import VoiceCloningService
from voiceCloningWorkBench.services.cloning.voiceJobWorker import VoiceJobController
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.services.engines import engineRegistry, installService
from voiceCloningWorkBench.services.manualService import ManualCopies, manualFor
from voiceCloningWorkBench.services.manualWorker import ManualWorker
from voiceCloningWorkBench.services.recording.audioPlayer import AudioPlayer
from voiceCloningWorkBench.services.recording.audioRecorder import AudioRecorder
from voiceCloningWorkBench.services.recording.recordingService import RecordingService
from voiceCloningWorkBench.services.translationService import tr, trNoop
from voiceCloningWorkBench.ui.dialogs.aboutDialog import showAbout
from voiceCloningWorkBench.ui.dialogs.errorDialog import showError
from voiceCloningWorkBench.ui.foldersMenu import FoldersMenu
from voiceCloningWorkBench.ui.widgets.fullWidthTabWidget import FullWidthTabWidget
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView
from voiceCloningWorkBench.ui.workbench.modelView import ModelView
from voiceCloningWorkBench.ui.workbench.recordView import RecordView
from voiceCloningWorkBench.ui.workbench.speakView import SpeakView
from voiceCloningWorkBench.ui.workbench.trainView import TrainView

themeStatus = {
    themeService.systemTheme: trNoop("Theme follows the Windows setting."),
    themeService.lightTheme: trNoop("Light theme applied."),
    themeService.darkTheme: trNoop("Dark theme applied."),
}
# Worded per language rather than built from its name, which French would
# need to inflect ("en français", "le français").
restartQuestions = {
    translationService.englishCode: trNoop(
        "The interface will be in English once the app restarts. Restart now?"
    ),
    translationService.frenchCode: trNoop(
        "The interface will be in French once the app restarts. Restart now?"
    ),
}
nextStartMessages = {
    translationService.englishCode: trNoop(
        "The interface will be in English the next time the app starts."
    ),
    translationService.frenchCode: trNoop(
        "The interface will be in French the next time the app starts."
    ),
}


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(appConfig.windowTitle)
        self.resize(appConfig.defaultWindowWidth, appConfig.defaultWindowHeight)
        self.restoreWindowGeometry()
        self.manualWorker: ManualWorker | None = None
        # Set when closing could not stop a voice job; main() then exits hard.
        self.jobStillRunning = False
        # Set when the user restarts to change language; main() starts the app again.
        self.restartRequested = False
        # (model, pip command) while closing to install a model; the terminal
        # opens once the close is certain, and starts the app again itself.
        self.pendingInstall: tuple[str, str] | None = None

        self.buildMenuBar()
        self.buildWorkbench()
        self.modelView.startDetection()
        self.showStatus(tr("Ready"))

    def restoreWindowGeometry(self) -> None:
        """Reopen where the window was last closed; the default size the first time.

        Must run before show(), so a maximized window opens maximized rather
        than flashing at its normal size first. Data Qt cannot read leaves the
        default size in place.
        """
        geometry = windowStateService.loadWindowGeometry()
        if geometry is not None:
            self.restoreGeometry(geometry)

    def buildWorkbench(self) -> None:
        """The four steps, one tab each, in the order they are done."""
        recordingService = RecordingService(appConfig.recordingsDir)
        self.player = AudioPlayer(self)
        self.recorder = AudioRecorder(self)
        self.jobController = VoiceJobController(
            VoiceCloningService(VoiceLibrary(appConfig.voicesDir)), self
        )

        self.recordView = RecordView(recordingService, self.recorder, self.player)
        self.modelView = ModelView(engineRegistry.allEngines())
        voiceLibrary = VoiceLibrary(appConfig.voicesDir)
        self.trainView = TrainView(recordingService, self.jobController, voiceLibrary)
        self.speakView = SpeakView(voiceLibrary, self.jobController, self.player)

        self.tabs = FullWidthTabWidget()
        self.tabs.setObjectName("workbenchTabs")
        for view, title in (
            (self.recordView, tr("1. Record Voice")),
            (self.modelView, tr("2. Choose Model")),
            (self.trainView, tr("3. Train Voice")),
            (self.speakView, tr("4. Test Voice")),
        ):
            self.tabs.addTab(view, title)
            self.connectView(view)
        self.setCentralWidget(self.tabs)

        self.recordView.recordingsChanged.connect(self.trainView.refreshRecordings)
        self.modelView.selectionChanged.connect(self.onModelSelectionChanged)
        self.modelView.installRequested.connect(self.onInstallRequested)
        self.trainView.voiceTrained.connect(self.speakView.onVoiceTrained)
        self.player.playbackFailed.connect(
            lambda message: self.showError(tr("Playback"), message)
        )
        self.onModelSelectionChanged()

    def onModelSelectionChanged(self) -> None:
        deviceId = self.modelView.selectedDeviceId()
        self.trainView.setModelSelection(
            self.modelView.selectedEngine(), deviceId, self.modelView.selectedDeviceLabel()
        )
        self.speakView.setDevice(deviceId)

    def buildMenuBar(self) -> None:
        # Menus are kept as attributes: features can extend them later, and it
        # prevents the Python wrappers from being garbage-collected.
        self.buildOptionsMenu()
        self.buildHelpMenu()

    def buildOptionsMenu(self) -> None:
        optionsMenu = self.optionsMenu = self.menuBar().addMenu(tr("&Options"))

        self.foldersMenu = FoldersMenu(self)
        self.foldersMenu.statusMessage.connect(self.showStatus)
        self.foldersMenu.restartRequested.connect(self.onFoldersRestartRequested)
        self.foldersMenu.errorMessage.connect(self.showError)
        optionsMenu.addMenu(self.foldersMenu)

        self.languageMenu = optionsMenu.addMenu(tr("&Language"))
        self.languageGroup = QActionGroup(self)
        self.languageGroup.setExclusive(True)
        self.languageActions: dict[str, QAction] = {}
        chosenLanguage = translationService.loadLanguage()
        for code in translationService.languageChoices:
            # Not translated: each name is in its own language.
            action = QAction(translationService.languageNames[code], self)
            action.setCheckable(True)
            action.setChecked(code == chosenLanguage)
            action.triggered.connect(partial(self.onLanguageChosen, code))
            self.languageGroup.addAction(action)
            self.languageMenu.addAction(action)
            self.languageActions[code] = action

        optionsMenu.addSeparator()

        self.exitAction = QAction(tr("E&xit"), self)
        self.exitAction.setShortcut(QKeySequence("Ctrl+Q"))
        self.exitAction.triggered.connect(self.close)
        optionsMenu.addAction(self.exitAction)

    def buildHelpMenu(self) -> None:
        helpMenu = self.helpMenu = self.menuBar().addMenu(tr("&Help"))

        self.themeMenu = helpMenu.addMenu(tr("&Theme"))
        self.themeGroup = QActionGroup(self)
        self.themeGroup.setExclusive(True)
        self.themeActions: dict[str, QAction] = {}
        activeTheme = themeService.loadTheme()
        for theme in themeService.themeChoices:
            action = QAction(tr(themeService.themeLabels[theme]), self)
            action.setCheckable(True)
            action.setChecked(theme == activeTheme)
            action.triggered.connect(partial(self.onThemeChosen, theme))
            self.themeGroup.addAction(action)
            self.themeMenu.addAction(action)
            self.themeActions[theme] = action

        helpMenu.addSeparator()

        self.manualAction = QAction(tr("User &Manual..."), self)
        self.manualAction.setShortcut(QKeySequence.StandardKey.HelpContents)  # F1
        self.manualAction.triggered.connect(self.onHelpManual)
        helpMenu.addAction(self.manualAction)

        self.aboutAction = QAction(tr("&About"), self)
        self.aboutAction.triggered.connect(self.onHelpAbout)
        helpMenu.addAction(self.aboutAction)

    def connectView(self, view: ReportingView) -> None:
        """Wire a view's status and failures into this window.

        Call this for every view you add. Status goes to the bar, failures go
        to a dialog, and the view is spared knowing which is which.
        """
        view.statusMessage.connect(self.showStatus)
        view.errorMessage.connect(self.showError)

    def showStatus(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def showError(self, title: str, message: str) -> None:
        """Kept a method so tests can watch for it without a dialog opening."""
        showError(self, title, message)

    def onThemeChosen(self, theme: str) -> None:
        themeService.saveTheme(theme)
        themeService.applyTheme(theme)
        self.showStatus(tr(themeStatus[theme]))

    def onLanguageChosen(self, code: str) -> None:
        """Every label is built in the language chosen at startup, so a switch restarts."""
        if code == translationService.loadLanguage():
            return
        translationService.saveLanguage(code)
        if code == translationService.activeLanguage:
            # Chose another language, then changed their mind before restarting.
            self.showStatus(tr(nextStartMessages[code]))
            return
        if not self.confirmRestart(code):
            self.showStatus(tr(nextStartMessages[code]))
            return
        if not self.restartApp():
            self.showStatus(tr(nextStartMessages[code]))

    def onFoldersRestartRequested(self) -> None:
        if not self.restartApp():
            self.showStatus(tr("The new folders apply when the app next starts."))

    def restartApp(self) -> bool:
        """Close for main() to start the app again; False if the user kept it open."""
        self.restartRequested = True
        if not self.close():
            # They chose to let a running voice job finish first.
            self.restartRequested = False
            return False
        return True

    def confirmRestart(self, code: str) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(tr("Language"))
        box.setText(tr(restartQuestions[code]))
        restartButton = box.addButton(tr("Restart Now"), QMessageBox.ButtonRole.AcceptRole)
        laterButton = box.addButton(tr("Later"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(restartButton)
        box.setEscapeButton(laterButton)
        box.exec()
        return box.clickedButton() is restartButton

    def onInstallRequested(self, model: str, command: str) -> None:
        """Close the app so the terminal can install the model; see installService."""
        self.pendingInstall = (model, command)
        if not self.close():
            # A running voice job was kept, or the terminal would not open.
            self.pendingInstall = None
            self.showStatus(tr("{model} was not installed.").format(model=model))

    def openInstallTerminal(self) -> bool:
        """Open the terminal for the pending install; False, after saying why, if it fails."""
        model, command = self.pendingInstall
        try:
            installService.launchInstall(model, command)
        except OSError as exc:
            self.showError(
                tr("Install Model"),
                tr(
                    "Could not open a terminal window to install {model}: {error}\n\n"
                    "To install it by hand, run this in a terminal, in the project folder "
                    "with its environment activated, then restart the app:\n\n{command}"
                ).format(model=model, error=exc, command=command),
            )
            return False
        return True

    def onHelpManual(self) -> None:
        """Open the manual, preferring the published copy when there is one.

        Whether it is reachable has to be asked separately: openUrl reports
        that a browser launched, not that the page loaded. The ask can hang
        until its timeout, so it happens off this thread. With manualUrl empty
        - which is how a new app starts - the service answers no immediately
        and the local copy is used without touching the network.
        """
        if self.manualWorker is not None:
            return
        self.manualAction.setEnabled(False)
        self.showStatus(tr("Looking for the manual..."))
        worker = ManualWorker(parent=self, url=self.currentManual().url)
        worker.resolved.connect(self.openManual)
        worker.finished.connect(self.onManualCheckFinished)
        self.manualWorker = worker
        worker.start()

    def currentManual(self) -> ManualCopies:
        """The manual in the language the interface is showing."""
        return manualFor(translationService.activeLanguage)

    def openManual(self, publishedIsReachable: bool) -> None:
        manual = self.currentManual()
        if publishedIsReachable and QDesktopServices.openUrl(QUrl(manual.url)):
            self.showStatus(tr("The manual is opening in your browser."))
            return
        local = manual.path
        if local.exists() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(local))):
            self.showStatus(tr("Opening the local copy, {path}").format(path=local))
            return
        # Leaving the reader with nothing is worse than making them copy a path.
        QMessageBox.information(
            self,
            tr("User Manual"),
            tr("Could not open the manual. It is at:\n\n{url}\n\n{path}").format(
                url=manual.url or tr("(nothing published)"), path=local
            ),
        )

    def onManualCheckFinished(self) -> None:
        if self.manualWorker is not None:
            self.manualWorker.deleteLater()
            self.manualWorker = None
        self.manualAction.setEnabled(True)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.jobController.isBusy() and not self.confirmQuitDuringJob():
            event.ignore()
            return
        if self.pendingInstall is not None and not self.openInstallTerminal():
            event.ignore()
            return
        # Only once the close is certain: a cancelled quit is not a last position.
        windowStateService.saveWindowGeometry(self.saveGeometry())
        if self.recorder.isRecording():
            # Keeps what was said so far rather than dropping it.
            self.recorder.stop()
        self.player.stop()
        if self.manualWorker is not None:
            # Short, but a thread running into interpreter shutdown turns a
            # clean exit into a crash.
            self.manualWorker.wait(int(appConfig.manualTimeoutSeconds * 1000) + 1000)
        self.modelView.waitForDetection()
        # A model download cannot be interrupted; main() ends the process
        # rather than let Qt abort on a thread that is still running.
        self.jobStillRunning = not self.jobController.shutdown(appConfig.jobShutdownWaitMs)
        super().closeEvent(event)

    def confirmQuitDuringJob(self) -> bool:
        answer = QMessageBox.question(
            self,
            tr("Quit"),
            tr(
                "A voice is still being trained or spoken. Quit anyway? The job will be "
                "stopped and its work lost."
            ),
        )
        return answer == QMessageBox.StandardButton.Yes

    def onHelpAbout(self) -> None:
        if showAbout(self):
            self.showStatus(tr("Thank you - the donation page is opening in your browser."))
