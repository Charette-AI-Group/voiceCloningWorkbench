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
from voiceCloningWorkBench.services import themeService, windowStateService
from voiceCloningWorkBench.services.cloning.voiceCloningService import VoiceCloningService
from voiceCloningWorkBench.services.cloning.voiceJobWorker import VoiceJobController
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.manualWorker import ManualWorker
from voiceCloningWorkBench.services.recording.audioPlayer import AudioPlayer
from voiceCloningWorkBench.services.recording.audioRecorder import AudioRecorder
from voiceCloningWorkBench.services.recording.recordingService import RecordingService
from voiceCloningWorkBench.ui.dialogs.aboutDialog import showAbout
from voiceCloningWorkBench.ui.dialogs.errorDialog import showError
from voiceCloningWorkBench.ui.widgets.fullWidthTabWidget import FullWidthTabWidget
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView
from voiceCloningWorkBench.ui.workbench.modelView import ModelView
from voiceCloningWorkBench.ui.workbench.recordView import RecordView
from voiceCloningWorkBench.ui.workbench.speakView import SpeakView
from voiceCloningWorkBench.ui.workbench.trainView import TrainView


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(appConfig.windowTitle)
        self.resize(appConfig.defaultWindowWidth, appConfig.defaultWindowHeight)
        self.restoreWindowGeometry()
        self.manualWorker: ManualWorker | None = None
        # Set when closing could not stop a voice job; main() then exits hard.
        self.jobStillRunning = False

        self.buildMenuBar()
        self.buildWorkbench()
        self.modelView.startDetection()
        self.showStatus("Ready")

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
        self.trainView = TrainView(recordingService, self.jobController)
        voiceLibrary = VoiceLibrary(appConfig.voicesDir)
        self.speakView = SpeakView(voiceLibrary, self.jobController, self.player)

        self.tabs = FullWidthTabWidget()
        self.tabs.setObjectName("workbenchTabs")
        for view, title in (
            (self.recordView, "1. Record Voice"),
            (self.modelView, "2. Choose Model"),
            (self.trainView, "3. Train Voice"),
            (self.speakView, "4. Test Voice"),
        ):
            self.tabs.addTab(view, title)
            self.connectView(view)
        self.setCentralWidget(self.tabs)

        self.recordView.recordingsChanged.connect(self.trainView.refreshRecordings)
        self.modelView.selectionChanged.connect(self.onModelSelectionChanged)
        self.trainView.voiceTrained.connect(self.speakView.onVoiceTrained)
        self.player.playbackFailed.connect(lambda message: self.showError("Playback", message))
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
        fileMenu = self.fileMenu = self.menuBar().addMenu("&File")

        self.newAction = QAction("&New", self)
        self.newAction.setShortcut(QKeySequence.StandardKey.New)
        self.newAction.triggered.connect(self.onFileNew)
        fileMenu.addAction(self.newAction)

        self.openAction = QAction("&Open...", self)
        self.openAction.setShortcut(QKeySequence.StandardKey.Open)
        self.openAction.triggered.connect(self.onFileOpen)
        fileMenu.addAction(self.openAction)

        self.saveAction = QAction("&Save", self)
        self.saveAction.setShortcut(QKeySequence.StandardKey.Save)
        self.saveAction.triggered.connect(self.onFileSave)
        fileMenu.addAction(self.saveAction)

        fileMenu.addSeparator()

        self.exitAction = QAction("E&xit", self)
        self.exitAction.setShortcut(QKeySequence("Ctrl+Q"))
        self.exitAction.triggered.connect(self.close)
        fileMenu.addAction(self.exitAction)

        helpMenu = self.helpMenu = self.menuBar().addMenu("&Help")

        self.themeMenu = helpMenu.addMenu("&Theme")
        self.themeGroup = QActionGroup(self)
        self.themeGroup.setExclusive(True)
        self.themeActions: dict[str, QAction] = {}
        activeTheme = themeService.loadTheme()
        for theme in themeService.themeChoices:
            action = QAction(themeService.themeLabels[theme], self)
            action.setCheckable(True)
            action.setChecked(theme == activeTheme)
            action.triggered.connect(partial(self.onThemeChosen, theme))
            self.themeGroup.addAction(action)
            self.themeMenu.addAction(action)
            self.themeActions[theme] = action

        helpMenu.addSeparator()

        self.manualAction = QAction("User &Manual...", self)
        self.manualAction.setShortcut(QKeySequence.StandardKey.HelpContents)  # F1
        self.manualAction.triggered.connect(self.onHelpManual)
        helpMenu.addAction(self.manualAction)

        self.aboutAction = QAction("&About", self)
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
        if theme == themeService.systemTheme:
            self.showStatus("Theme follows the Windows setting.")
        else:
            self.showStatus(f"{theme.capitalize()} theme applied.")

    # Placeholder slots — replace the bodies with your app's file handling.
    def onFileNew(self) -> None:
        self.showStatus("File > New selected")

    def onFileOpen(self) -> None:
        self.showStatus("File > Open selected")

    def onFileSave(self) -> None:
        self.showStatus("File > Save selected")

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
        self.showStatus("Looking for the manual...")
        worker = ManualWorker(parent=self)
        worker.resolved.connect(self.openManual)
        worker.finished.connect(self.onManualCheckFinished)
        self.manualWorker = worker
        worker.start()

    def openManual(self, publishedIsReachable: bool) -> None:
        if publishedIsReachable and QDesktopServices.openUrl(
            QUrl(appConfig.manualUrl)
        ):
            self.showStatus("The manual is opening in your browser.")
            return
        local = appConfig.manualPath
        if local.exists() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(local))):
            self.showStatus(f"Opening the local copy, {local}")
            return
        # Leaving the reader with nothing is worse than making them copy a path.
        QMessageBox.information(
            self,
            "User Manual",
            "Could not open the manual. It is at:\n\n"
            f"{appConfig.manualUrl or '(nothing published)'}\n\n{local}",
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
            "Quit",
            "A voice is still being trained or spoken. Quit anyway? The job will be "
            "stopped and its work lost.",
        )
        return answer == QMessageBox.StandardButton.Yes

    def onHelpAbout(self) -> None:
        if showAbout(self):
            self.showStatus(
                "Thank you - the donation page is opening in your browser."
            )
