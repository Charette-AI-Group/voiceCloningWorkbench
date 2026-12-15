"""Step 1: record the user's voice for a chosen length of time."""

from __future__ import annotations

import logging
import math

from PySide6.QtCore import Qt, Signal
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
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView

logger = logging.getLogger(__name__)

unitLabels = {DurationUnit.seconds: "Seconds", DurationUnit.minutes: "Minutes"}
# The meter shows the last 60 dB, which is roughly how loud speech sits.
meterFloorDb = -60.0
clippingLevel = 0.99


def meterPercent(peak: float) -> int:
    if peak <= 0:
        return 0
    decibels = 20 * math.log10(peak)
    return max(0, min(100, round((decibels - meterFloorDb) / -meterFloorDb * 100)))


def loadReadingScript() -> str:
    try:
        return appConfig.readingScriptPath.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("Reading script not found: %s", exc)
        return "Read any text aloud at your normal pace: a book, an article, an email."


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
        scriptGroup = QGroupBox("Read This Aloud")
        scriptLayout = QVBoxLayout(scriptGroup)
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
        group = QGroupBox("Microphone And Length")
        layout = QVBoxLayout(group)

        inputRow = QHBoxLayout()
        inputRow.addWidget(QLabel("Microphone"))
        self.inputCombo = QComboBox()
        self.inputCombo.setObjectName("inputCombo")
        inputRow.addWidget(self.inputCombo, 1)
        self.refreshInputsButton = QPushButton("Refresh")
        inputRow.addWidget(self.refreshInputsButton)
        layout.addLayout(inputRow)

        durationRow = QHBoxLayout()
        durationRow.addWidget(QLabel("Record For"))
        self.durationSpin = QSpinBox()
        self.durationSpin.setObjectName("durationSpin")
        durationRow.addWidget(self.durationSpin)
        self.unitCombo = QComboBox()
        self.unitCombo.setObjectName("unitCombo")
        for unit, label in unitLabels.items():
            self.unitCombo.addItem(label, unit)
        durationRow.addWidget(self.unitCombo)
        durationRow.addStretch()
        layout.addLayout(durationRow)

        hint = QLabel(
            "Aim for one to three minutes of natural speech in a quiet room. You can "
            "record several takes; the Train Voice tab lets you choose which to use."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return group

    def buildTransportGroup(self) -> QGroupBox:
        group = QGroupBox("Recording")
        layout = QVBoxLayout(group)

        buttonRow = QHBoxLayout()
        self.recordButton = QPushButton("Record")
        self.recordButton.setObjectName("recordButton")
        self.stopButton = QPushButton("Stop")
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

        meterRow = QHBoxLayout()
        self.levelLabel = QLabel("Input Level")
        meterRow.addWidget(self.levelLabel)
        self.levelMeter = QProgressBar()
        self.levelMeter.setObjectName("levelMeter")
        self.levelMeter.setRange(0, 100)
        self.levelMeter.setTextVisible(False)
        meterRow.addWidget(self.levelMeter, 1)
        layout.addLayout(meterRow)
        return group

    def buildTakesGroup(self) -> QGroupBox:
        group = QGroupBox("Your Recordings")
        layout = QVBoxLayout(group)
        self.takesList = QListWidget()
        self.takesList.setObjectName("takesList")
        layout.addWidget(self.takesList, 1)
        self.totalLabel = QLabel()
        self.totalLabel.setObjectName("totalLabel")
        layout.addWidget(self.totalLabel)

        buttonRow = QHBoxLayout()
        self.playButton = QPushButton("Play")
        self.playButton.setObjectName("playButton")
        self.stopPlaybackButton = QPushButton("Stop Playback")
        self.deleteButton = QPushButton("Delete")
        self.deleteButton.setObjectName("deleteButton")
        for button in (self.playButton, self.stopPlaybackButton, self.deleteButton):
            buttonRow.addWidget(button)
        layout.addLayout(buttonRow)
        return group

    def connectSignals(self) -> None:
        self.refreshInputsButton.clicked.connect(self.refreshInputs)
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
            lambda message: self.reportError("Recording", message)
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
        self.inputCombo.clear()
        for device in listInputDevices():
            label = f"{device.description} (Default)" if device.isDefault else device.description
            self.inputCombo.addItem(label, device.deviceId)
            if (current is None and device.isDefault) or device.deviceId == current:
                self.inputCombo.setCurrentIndex(self.inputCombo.count() - 1)
        if self.inputCombo.count() == 0:
            self.reportStatus("No microphone found. Plug one in and press Refresh.")
        self.updateControls()

    def onRecordClicked(self) -> None:
        if self.inputCombo.count() == 0:
            self.reportStatus("No microphone found. Plug one in and press Refresh.")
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
            self.reportStatus("Recording - read the text aloud.")
        else:
            self.reportStatus("Saving the recording...")
        self.updateControls()

    def onElapsedChanged(self, seconds: float) -> None:
        total = self.recordingSeconds if self.recorder.isRecording() else self.durationSeconds()
        self.elapsedLabel.setText(f"{formatDuration(seconds)} / {formatDuration(total)}")
        self.progressBar.setValue(round(1000 * min(1.0, seconds / total)) if total else 0)

    def onLevelChanged(self, peak: float) -> None:
        self.levelMeter.setValue(meterPercent(peak))
        self.levelLabel.setText("Too Loud - Move Back" if peak >= clippingLevel else "Input Level")

    def onRecordingSaved(self, recording: Recording) -> None:
        self.refreshRecordings(select=recording.path.name)
        self.reportStatus(
            f"Saved {recording.name} ({formatDuration(recording.durationSeconds)})."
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
        count = len(recordings)
        self.totalLabel.setText(
            f"{formatDuration(totalSeconds(recordings))} in {count} take{'s' if count != 1 else ''}"
            if count
            else "No recordings yet. Press Record to make one."
        )
        self.updateControls()

    def selectedRecording(self) -> Recording | None:
        item = self.takesList.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def onPlayClicked(self) -> None:
        recording = self.selectedRecording()
        if recording is None:
            self.reportStatus("Choose a recording to play.")
            return
        self.player.play(recording.path)
        self.reportStatus(f"Playing {recording.name}.")

    def onDeleteClicked(self) -> None:
        recording = self.selectedRecording()
        if recording is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete Recording",
            f"Delete {recording.name}? This cannot be undone.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.player.stop()
        try:
            self.recordingService.deleteRecording(recording)
        except OSError as exc:
            self.reportError("Delete Recording", f"Could not delete {recording.path}.\n\n{exc}")
            return
        self.refreshRecordings()
        self.reportStatus(f"Deleted {recording.name}.")
        self.recordingsChanged.emit()

    def updateControls(self) -> None:
        recording = self.recorder.isRecording()
        hasInput = self.inputCombo.count() > 0
        hasSelection = self.takesList.currentItem() is not None
        self.recordButton.setEnabled(not recording and hasInput)
        self.stopButton.setEnabled(recording)
        for widget in (self.inputCombo, self.refreshInputsButton):
            widget.setEnabled(not recording)
        for widget in (self.durationSpin, self.unitCombo):
            widget.setEnabled(not recording)
        self.playButton.setEnabled(hasSelection and not recording)
        self.deleteButton.setEnabled(hasSelection and not recording)
