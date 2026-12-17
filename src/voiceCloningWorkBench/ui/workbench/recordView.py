"""Step 1: record the user's voice for a chosen length of time."""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.recording import DurationUnit, Recording
from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.recording.audioPlayer import AudioPlayer
from voiceCloningWorkBench.services.recording.audioRecorder import (
    AudioRecorder,
    listInputDevices,
)
from voiceCloningWorkBench.services.recording.recordingService import (
    RecordingService,
    formatDuration,
    totalSeconds,
)
from voiceCloningWorkBench.services.translationService import tr, trNoop
from voiceCloningWorkBench.ui.widgets.comboSizing import shrinkToFit
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView
from voiceCloningWorkBench.ui.workbench.levelPanel import LevelPanel

logger = logging.getLogger(__name__)

unitLabels = {DurationUnit.seconds: trNoop("Seconds"), DurationUnit.minutes: trNoop("Minutes")}


def loadReadingScript() -> str:
    """The passage to read aloud, in the interface language."""
    path = appConfig.readingScriptPaths.get(
        translationService.activeLanguage, appConfig.readingScriptPath
    )
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("Reading script not found: %s", exc)
        return tr("Read any text aloud at your normal pace: a book, an article, an email.")


def takesSummary(recordings: list[Recording]) -> str:
    if not recordings:
        return tr("No recordings yet. Press Record to make one.")
    duration = formatDuration(totalSeconds(recordings))
    if len(recordings) == 1:
        return tr("{duration} in 1 take").format(duration=duration)
    return tr("{duration} in {count} takes").format(duration=duration, count=len(recordings))


class RecordView(ReportingView):
    recordingsChanged = Signal()

    def __init__(
        self,
        recordingService: RecordingService,
        recorder: AudioRecorder,
        player: AudioPlayer,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.recordingService = recordingService
        self.recorder = recorder
        self.player = player
        # Length of the take in progress; the spin box may change meanwhile.
        self.recordingSeconds = 0

        layout = QHBoxLayout(self)
        layout.addLayout(self.buildRecorderColumn(), 3)
        layout.addWidget(self.buildTakesGroup(), 2)
        self.connectSignals()

        self.refreshInputs()
        self.restoreDuration()
        self.refreshRecordings()
        self.updateControls()

    # Building ------------------------------------------------------------

    def buildRecorderColumn(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.addWidget(self.buildSetupGroup())
        column.addWidget(self.buildTransportGroup())
        scriptGroup = QGroupBox(tr("Read This Aloud"))
        scriptLayout = QVBoxLayout(scriptGroup)
        # How to read, apart from what to read: an instruction read aloud
        # would end up in the take, and in the cloned voice.
        self.readingHintLabel = QLabel(
            tr(
                "Read at your normal pace, in your normal voice, as if talking to a friend "
                "across the table. Pauses are fine; you do not have to finish."
            )
        )
        self.readingHintLabel.setObjectName("readingHintLabel")
        self.readingHintLabel.setWordWrap(True)
        hintFont = self.readingHintLabel.font()
        hintFont.setItalic(True)
        self.readingHintLabel.setFont(hintFont)
        scriptLayout.addWidget(self.readingHintLabel)
        self.scriptView = QPlainTextEdit(loadReadingScript())
        self.scriptView.setObjectName("scriptView")
        self.scriptView.setReadOnly(True)
        font = self.scriptView.font()
        font.setPointSizeF(font.pointSizeF() * 1.25)
        self.scriptView.setFont(font)
        scriptLayout.addWidget(self.scriptView)
        column.addWidget(scriptGroup, 1)
        return column

    def buildSetupGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Microphone And Length"))
        layout = QVBoxLayout(group)

        inputRow = QHBoxLayout()
        inputRow.addWidget(QLabel(tr("Microphone")))
        self.inputCombo = QComboBox()
        self.inputCombo.setObjectName("inputCombo")
        shrinkToFit(self.inputCombo)
        inputRow.addWidget(self.inputCombo, 1)
        self.refreshInputsButton = QPushButton(tr("Refresh"))
        inputRow.addWidget(self.refreshInputsButton)
        layout.addLayout(inputRow)
        self.levelPanel = LevelPanel()
        layout.addWidget(self.levelPanel)

        durationRow = QHBoxLayout()
        durationRow.addWidget(QLabel(tr("Record For")))
        self.durationSpin = QSpinBox()
        self.durationSpin.setObjectName("durationSpin")
        durationRow.addWidget(self.durationSpin)
        self.unitCombo = QComboBox()
        self.unitCombo.setObjectName("unitCombo")
        for unit, label in unitLabels.items():
            self.unitCombo.addItem(tr(label), unit)
        durationRow.addWidget(self.unitCombo)
        durationRow.addStretch()
        layout.addLayout(durationRow)

        hint = QLabel(
            tr(
                "Aim for one to three minutes of natural speech in a quiet room. You can "
                "record several takes; the Train Voice tab lets you choose which to use."
            )
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return group

    def buildTransportGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Recording"))
        layout = QVBoxLayout(group)

        buttonRow = QHBoxLayout()
        self.recordButton = QPushButton(tr("Record"))
        self.recordButton.setObjectName("recordButton")
        self.stopButton = QPushButton(tr("Stop"))
        self.stopButton.setObjectName("stopButton")
        buttonRow.addWidget(self.recordButton)
        buttonRow.addWidget(self.stopButton)
        self.elapsedLabel = QLabel()
        self.elapsedLabel.setObjectName("elapsedLabel")
        buttonRow.addStretch()
        buttonRow.addWidget(self.elapsedLabel)
        layout.addLayout(buttonRow)

        self.progressBar = QProgressBar()
        self.progressBar.setObjectName("recordProgressBar")
        self.progressBar.setRange(0, 1000)
        self.progressBar.setTextVisible(False)
        layout.addWidget(self.progressBar)
        return group

    def buildTakesGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Your Recordings"))
        layout = QVBoxLayout(group)
        self.takesList = QListWidget()
        self.takesList.setObjectName("takesList")
        layout.addWidget(self.takesList, 1)
        self.totalLabel = QLabel()
        self.totalLabel.setObjectName("totalLabel")
        self.totalLabel.setWordWrap(True)
        layout.addWidget(self.totalLabel)

        buttonRow = QHBoxLayout()
        self.playButton = QPushButton(tr("Play"))
        self.playButton.setObjectName("playButton")
        self.stopPlaybackButton = QPushButton(tr("Stop Playback"))
        self.deleteButton = QPushButton(tr("Delete"))
        self.deleteButton.setObjectName("deleteButton")
        for button in (self.playButton, self.stopPlaybackButton, self.deleteButton):
            buttonRow.addWidget(button)
        layout.addLayout(buttonRow)
        return group

    def connectSignals(self) -> None:
        self.refreshInputsButton.clicked.connect(self.refreshInputs)
        self.inputCombo.currentIndexChanged.connect(self.onInputChanged)
        self.levelPanel.volumeChanged.connect(self.recorder.setVolumeDb)
        self.levelPanel.volumeChosen.connect(
            lambda volumeDb: workbenchSettings.saveRecordVolume(
                self.inputCombo.currentData(), volumeDb
            )
        )
        self.levelPanel.checkToggled.connect(self.onCheckToggled)
        self.recorder.monitoringChanged.connect(self.onMonitoringChanged)
        self.unitCombo.currentIndexChanged.connect(self.onUnitChanged)
        self.durationSpin.valueChanged.connect(self.onDurationChanged)
        self.recordButton.clicked.connect(self.onRecordClicked)
        self.stopButton.clicked.connect(self.recorder.stop)
        self.playButton.clicked.connect(self.onPlayClicked)
        self.stopPlaybackButton.clicked.connect(self.player.stop)
        self.deleteButton.clicked.connect(self.onDeleteClicked)
        self.takesList.itemDoubleClicked.connect(lambda _item: self.onPlayClicked())
        self.takesList.currentItemChanged.connect(lambda *_: self.updateControls())
        self.recorder.recordingChanged.connect(self.onRecordingChanged)
        self.recorder.elapsedChanged.connect(self.onElapsedChanged)
        self.recorder.levelChanged.connect(self.onLevelChanged)
        self.recorder.recordingSaved.connect(self.onRecordingSaved)
        self.recorder.recordingFailed.connect(
            lambda message: self.reportError(tr("Recording"), message)
        )

    # Duration ------------------------------------------------------------

    def currentUnit(self) -> DurationUnit:
        return DurationUnit(self.unitCombo.currentData())

    def durationSeconds(self) -> int:
        return self.currentUnit().toSeconds(self.durationSpin.value())

    def setSpinRange(self, unit: DurationUnit) -> None:
        if unit is DurationUnit.minutes:
            self.durationSpin.setRange(1, appConfig.maxRecordMinutes)
        else:
            self.durationSpin.setRange(5, appConfig.maxRecordSeconds)

    def restoreDuration(self) -> None:
        amount, unit = workbenchSettings.loadRecordDuration()
        self.unitCombo.blockSignals(True)
        self.unitCombo.setCurrentIndex(self.unitCombo.findData(unit))
        self.unitCombo.blockSignals(False)
        self.setSpinRange(unit)
        self.durationSpin.setValue(amount)
        self.onElapsedChanged(0.0)

    def onUnitChanged(self) -> None:
        unit = self.currentUnit()
        previous = self.durationSpin.value()
        self.setSpinRange(unit)
        if unit is DurationUnit.minutes:
            self.durationSpin.setValue(max(1, round(previous / 60)))
        else:
            self.durationSpin.setValue(previous * 60)
        self.onDurationChanged()

    def onDurationChanged(self) -> None:
        workbenchSettings.saveRecordDuration(self.durationSpin.value(), self.currentUnit())
        if not self.recorder.isRecording():
            self.onElapsedChanged(0.0)

    # Recording -----------------------------------------------------------

    def refreshInputs(self) -> None:
        current = self.inputCombo.currentData()
        self.inputCombo.blockSignals(True)
        self.inputCombo.clear()
        for device in listInputDevices():
            label = (
                tr("{name} (Default)").format(name=device.description)
                if device.isDefault
                else device.description
            )
            self.inputCombo.addItem(label, device.deviceId)
            if (current is None and device.isDefault) or device.deviceId == current:
                self.inputCombo.setCurrentIndex(self.inputCombo.count() - 1)
        self.inputCombo.blockSignals(False)
        if self.inputCombo.count() == 0:
            self.reportStatus(tr("No microphone found. Plug one in and press Refresh."))
            self.recorder.stopMonitoring()
        self.onInputChanged()
        self.updateControls()

    def onInputChanged(self) -> None:
        """Each microphone keeps its own volume; a level check follows the choice."""
        microphoneId = self.inputCombo.currentData()
        volumeDb = workbenchSettings.loadRecordVolume(microphoneId)
        self.levelPanel.setVolume(volumeDb)
        self.recorder.setVolumeDb(volumeDb)
        if self.recorder.isMonitoring() and microphoneId is not None:
            self.recorder.startMonitoring(microphoneId)

    # Level ---------------------------------------------------------------

    def onCheckToggled(self, checking: bool) -> None:
        if not checking:
            self.recorder.stopMonitoring()
        elif self.inputCombo.count() == 0:
            self.levelPanel.setChecking(False)
            self.reportStatus(tr("No microphone found. Plug one in and press Refresh."))
        else:
            self.recorder.startMonitoring(self.inputCombo.currentData())

    def onMonitoringChanged(self, monitoring: bool) -> None:
        self.levelPanel.setChecking(monitoring)
        if not monitoring:
            self.levelPanel.showIdle()

    def resumeChecking(self) -> None:
        """After a take, go back to showing the level if it was being checked."""
        if self.recorder.isRecording() or self.recorder.isMonitoring():
            return
        if self.levelPanel.isChecking() and self.isVisible() and self.inputCombo.count():
            self.recorder.startMonitoring(self.inputCombo.currentData())
        else:
            self.levelPanel.setChecking(False)
            self.levelPanel.showIdle()

    def hideEvent(self, event) -> None:
        """No listening to the microphone on the other tabs."""
        self.recorder.stopMonitoring()
        super().hideEvent(event)

    def onRecordClicked(self) -> None:
        if self.inputCombo.count() == 0:
            self.reportStatus(tr("No microphone found. Plug one in and press Refresh."))
            return
        self.player.stop()
        self.recordingSeconds = self.durationSeconds()
        self.recorder.start(
            self.inputCombo.currentData(),
            self.recordingSeconds,
            self.recordingService.newTakePath(),
        )

    def onRecordingChanged(self, recording: bool) -> None:
        if recording:
            self.reportStatus(tr("Recording - read the text aloud."))
        else:
            self.reportStatus(tr("Saving the recording..."))
            # Once the recorder has finished with this take.
            QTimer.singleShot(0, self.resumeChecking)
        self.updateControls()

    def onElapsedChanged(self, seconds: float) -> None:
        total = self.recordingSeconds if self.recorder.isRecording() else self.durationSeconds()
        self.elapsedLabel.setText(f"{formatDuration(seconds)} / {formatDuration(total)}")
        self.progressBar.setValue(round(1000 * min(1.0, seconds / total)) if total else 0)

    def onLevelChanged(self, peak: float) -> None:
        if self.recorder.isRecording() or self.recorder.isMonitoring():
            self.levelPanel.showLevel(peak)

    def onRecordingSaved(self, recording: Recording) -> None:
        self.refreshRecordings(select=recording.path.name)
        self.reportStatus(
            tr("Saved {name} ({duration}).").format(
                name=recording.name, duration=formatDuration(recording.durationSeconds)
            )
        )
        self.recordingsChanged.emit()

    # Takes ---------------------------------------------------------------

    def refreshRecordings(self, select: str | None = None) -> None:
        recordings = self.recordingService.listRecordings()
        self.takesList.clear()
        for recording in recordings:
            item = QListWidgetItem(
                f"{recording.name}    {formatDuration(recording.durationSeconds)}"
            )
            item.setData(Qt.ItemDataRole.UserRole, recording)
            self.takesList.addItem(item)
            if recording.path.name == select:
                self.takesList.setCurrentItem(item)
        self.totalLabel.setText(takesSummary(recordings))
        self.updateControls()

    def selectedRecording(self) -> Recording | None:
        item = self.takesList.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def onPlayClicked(self) -> None:
        recording = self.selectedRecording()
        if recording is None:
            self.reportStatus(tr("Choose a recording to play."))
            return
        self.player.play(recording.path)
        self.reportStatus(tr("Playing {name}.").format(name=recording.name))

    def onDeleteClicked(self) -> None:
        recording = self.selectedRecording()
        if recording is None:
            return
        answer = QMessageBox.question(
            self,
            tr("Delete Recording"),
            tr("Delete {name}? This cannot be undone.").format(name=recording.name),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.player.stop()
        try:
            self.recordingService.deleteRecording(recording)
        except OSError as exc:
            self.reportError(
                tr("Delete Recording"),
                tr("Could not delete {path}.\n\n{reason}").format(path=recording.path, reason=exc),
            )
            return
        self.refreshRecordings()
        self.reportStatus(tr("Deleted {name}.").format(name=recording.name))
        self.recordingsChanged.emit()

    def updateControls(self) -> None:
        recording = self.recorder.isRecording()
        hasInput = self.inputCombo.count() > 0
        hasSelection = self.takesList.currentItem() is not None
        self.recordButton.setEnabled(not recording and hasInput)
        self.stopButton.setEnabled(recording)
        self.levelPanel.checkLevelButton.setEnabled(not recording and hasInput)
        for widget in (self.inputCombo, self.refreshInputsButton):
            widget.setEnabled(not recording)
        for widget in (self.durationSpin, self.unitCombo):
            widget.setEnabled(not recording)
        self.playButton.setEnabled(hasSelection and not recording)
        self.deleteButton.setEnabled(hasSelection and not recording)
