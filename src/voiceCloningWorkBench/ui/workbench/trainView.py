"""Step 3: learn the voice from the chosen recordings, on the chosen hardware."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench.models.recording import Recording
from voiceCloningWorkBench.models.voiceProfile import TrainingRequest, VoiceProfile
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.cloning.voiceCloningService import (
    readinessProblem,
    trainingProblem,
)
from voiceCloningWorkBench.services.cloning.voiceJobWorker import (
    VoiceJobController,
    trainingJob,
)
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.recording.recordingService import (
    RecordingService,
    formatDuration,
    totalSeconds,
)
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView

defaultVoiceName = "My Voice"


class TrainView(ReportingView):
    # A VoiceProfile, once training has saved it.
    voiceTrained = Signal(object)

    def __init__(
        self,
        recordingService: RecordingService,
        controller: VoiceJobController,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.recordingService = recordingService
        self.controller = controller
        self.engine: VoiceEngine | None = None
        self.deviceId = "cpu"
        self.deviceLabel = "CPU"
        # The job thread is shared with the Test tab; only our own job's
        # progress and Cancel button belong here.
        self.currentJobIsOurs = False

        layout = QHBoxLayout(self)
        layout.addLayout(self.buildSetupColumn(), 1)
        layout.addWidget(self.buildProgressGroup(), 1)
        self.connectSignals()
        self.refreshRecordings()

    # Building ------------------------------------------------------------

    def buildSetupColumn(self) -> QVBoxLayout:
        column = QVBoxLayout()
        summaryGroup = QGroupBox("Model And Hardware")
        summaryLayout = QVBoxLayout(summaryGroup)
        self.summaryLabel = QLabel()
        self.summaryLabel.setObjectName("trainSummaryLabel")
        self.summaryLabel.setWordWrap(True)
        summaryLayout.addWidget(self.summaryLabel)
        summaryLayout.addWidget(QLabel("Change these on the Choose Model tab."))
        column.addWidget(summaryGroup)

        voiceGroup = QGroupBox("New Voice")
        form = QFormLayout(voiceGroup)
        self.voiceNameEdit = QLineEdit(defaultVoiceName)
        self.voiceNameEdit.setObjectName("voiceNameEdit")
        self.languageCombo = QComboBox()
        self.languageCombo.setObjectName("trainLanguageCombo")
        form.addRow("Voice Name", self.voiceNameEdit)
        form.addRow("Language You Spoke", self.languageCombo)
        column.addWidget(voiceGroup)

        recordingsGroup = QGroupBox("Recordings To Learn From")
        recordingsLayout = QVBoxLayout(recordingsGroup)
        self.recordingsList = QListWidget()
        self.recordingsList.setObjectName("trainRecordingsList")
        recordingsLayout.addWidget(self.recordingsList, 1)
        selectRow = QHBoxLayout()
        self.selectAllButton = QPushButton("Select All")
        self.selectNoneButton = QPushButton("Select None")
        selectRow.addWidget(self.selectAllButton)
        selectRow.addWidget(self.selectNoneButton)
        selectRow.addStretch()
        recordingsLayout.addLayout(selectRow)
        self.selectionLabel = QLabel()
        self.selectionLabel.setObjectName("selectionLabel")
        self.selectionLabel.setWordWrap(True)
        recordingsLayout.addWidget(self.selectionLabel)
        column.addWidget(recordingsGroup, 1)
        return column

    def buildProgressGroup(self) -> QGroupBox:
        group = QGroupBox("Training")
        layout = QVBoxLayout(group)
        buttonRow = QHBoxLayout()
        self.trainButton = QPushButton("Train Voice")
        self.trainButton.setObjectName("trainButton")
        self.cancelButton = QPushButton("Cancel")
        self.cancelButton.setObjectName("cancelTrainButton")
        buttonRow.addWidget(self.trainButton)
        buttonRow.addWidget(self.cancelButton)
        buttonRow.addStretch()
        layout.addLayout(buttonRow)
        self.readinessLabel = QLabel()
        self.readinessLabel.setObjectName("readinessLabel")
        self.readinessLabel.setWordWrap(True)
        layout.addWidget(self.readinessLabel)
        self.progressBar = QProgressBar()
        self.progressBar.setObjectName("trainProgressBar")
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(0)
        layout.addWidget(self.progressBar)
        self.logView = QPlainTextEdit()
        self.logView.setObjectName("trainLogView")
        self.logView.setReadOnly(True)
        layout.addWidget(self.logView, 1)
        note = QLabel("Only clone your own voice, or a voice whose owner has agreed to it.")
        note.setWordWrap(True)
        layout.addWidget(note)
        return group

    def connectSignals(self) -> None:
        self.trainButton.clicked.connect(self.onTrainClicked)
        self.cancelButton.clicked.connect(self.onCancelClicked)
        self.selectAllButton.clicked.connect(lambda: self.setAllChecked(True))
        self.selectNoneButton.clicked.connect(lambda: self.setAllChecked(False))
        self.recordingsList.itemChanged.connect(lambda _item: self.updateReadiness())
        self.voiceNameEdit.textChanged.connect(lambda _text: self.updateReadiness())
        self.languageCombo.currentIndexChanged.connect(self.onLanguageChanged)
        self.controller.progressed.connect(self.onProgressed)
        self.controller.trainingFinished.connect(self.onTrainingFinished)
        self.controller.jobFailed.connect(self.onJobFailed)
        self.controller.jobCancelled.connect(self.onJobCancelled)
        self.controller.busyChanged.connect(lambda _busy: self.updateButtons())

    # Selection from the other tabs ---------------------------------------

    def setModelSelection(self, engine: VoiceEngine, deviceId: str, deviceLabel: str) -> None:
        engineChanged = engine is not self.engine
        self.engine = engine
        self.deviceId = deviceId
        self.deviceLabel = deviceLabel
        self.summaryLabel.setText(f"{engine.info.displayName}, running on the {deviceLabel}.")
        if engineChanged:
            self.fillLanguages(engine)
        self.updateReadiness()

    def fillLanguages(self, engine: VoiceEngine) -> None:
        info = engine.info
        saved = workbenchSettings.loadLanguage(info.engineId, info.defaultLanguage)
        self.languageCombo.blockSignals(True)
        self.languageCombo.clear()
        for code, name in info.languages:
            self.languageCombo.addItem(name, code)
        index = self.languageCombo.findData(saved)
        self.languageCombo.setCurrentIndex(index if index >= 0 else 0)
        self.languageCombo.blockSignals(False)

    def onLanguageChanged(self) -> None:
        language = self.languageCombo.currentData()
        if self.engine is not None and language:
            workbenchSettings.saveLanguage(self.engine.info.engineId, language)
        self.updateReadiness()

    def refreshRecordings(self) -> None:
        """Keeps the ticks on takes that were already listed; new takes start ticked."""
        unticked = {
            item.data(Qt.ItemDataRole.UserRole).path
            for item in self.listItems()
            if item.checkState() != Qt.CheckState.Checked
        }
        self.recordingsList.blockSignals(True)
        self.recordingsList.clear()
        for recording in self.recordingService.listRecordings():
            item = QListWidgetItem(
                f"{recording.name}    {formatDuration(recording.durationSeconds)}"
            )
            item.setData(Qt.ItemDataRole.UserRole, recording)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = recording.path not in unticked
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.recordingsList.addItem(item)
        self.recordingsList.blockSignals(False)
        self.updateReadiness()

    def listItems(self) -> list[QListWidgetItem]:
        return [self.recordingsList.item(row) for row in range(self.recordingsList.count())]

    def setAllChecked(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        self.recordingsList.blockSignals(True)
        for item in self.listItems():
            item.setCheckState(state)
        self.recordingsList.blockSignals(False)
        self.updateReadiness()

    def selectedRecordings(self) -> tuple[Recording, ...]:
        return tuple(
            item.data(Qt.ItemDataRole.UserRole)
            for item in self.listItems()
            if item.checkState() == Qt.CheckState.Checked
        )

    # Training ------------------------------------------------------------

    def buildRequest(self) -> TrainingRequest | None:
        if self.engine is None:
            return None
        return TrainingRequest(
            voiceName=self.voiceNameEdit.text(),
            engineId=self.engine.info.engineId,
            device=self.deviceId,
            language=self.languageCombo.currentData() or self.engine.info.defaultLanguage,
            recordings=self.selectedRecordings(),
            licenseAccepted=workbenchSettings.isLicenseAccepted(self.engine.info.engineId),
        )

    def updateReadiness(self) -> None:
        request = self.buildRequest()
        selected = self.selectedRecordings()
        if self.engine is not None:
            info = self.engine.info
            self.selectionLabel.setText(
                f"Selected: {formatDuration(totalSeconds(selected))}. {info.displayName} needs "
                f"at least {formatDuration(info.minSeconds)} and works best with "
                f"{formatDuration(info.recommendedSeconds)} or more."
            )
        problem = None
        if request is not None and self.engine is not None:
            problem = trainingProblem(request, self.engine.info) or self.shortReadiness()
        self.readinessLabel.setText(problem or "Ready to train.")
        self.updateButtons()

    def shortReadiness(self) -> str | None:
        """A one-line version of what stops the model running, for the label."""
        if self.engine is None:
            return None
        accepted = workbenchSettings.isLicenseAccepted(self.engine.info.engineId)
        if readinessProblem(self.engine, accepted) is None:
            return None
        return "The model is not ready yet; see the Choose Model tab, or press Train Voice."

    def updateButtons(self) -> None:
        busy = self.controller.isBusy()
        self.trainButton.setEnabled(not busy and self.engine is not None)
        self.cancelButton.setEnabled(busy and self.currentJobIsOurs)
        for widget in (self.voiceNameEdit, self.languageCombo, self.recordingsList):
            widget.setEnabled(not busy)

    def onTrainClicked(self) -> None:
        request = self.buildRequest()
        if request is None or self.engine is None:
            return
        problem = trainingProblem(request, self.engine.info)
        if problem:
            self.reportStatus(problem)
            return
        notReady = readinessProblem(self.engine, request.licenseAccepted)
        if notReady:
            self.reportError("Model Not Ready", notReady)
            return
        self.logView.clear()
        self.appendLog(
            f'Training "{request.voiceName.strip()}" with {self.engine.info.displayName} on the '
            f"{self.deviceLabel}, from {formatDuration(request.totalSeconds)} of recordings."
        )
        self.currentJobIsOurs = True
        if not self.controller.startTraining(request):
            self.currentJobIsOurs = False
            self.reportStatus("Another job is running; wait for it to finish.")
            return
        self.reportStatus("Training...")

    def onCancelClicked(self) -> None:
        self.controller.cancel()
        self.appendLog("Cancelling after the current step...")
        self.cancelButton.setEnabled(False)

    def onProgressed(self, kind: str, percent: int, message: str) -> None:
        if kind != trainingJob:
            return
        self.appendLog(message)
        if percent < 0:
            self.progressBar.setRange(0, 0)
        else:
            self.progressBar.setRange(0, 100)
            self.progressBar.setValue(percent)
        self.reportStatus(message)

    def onTrainingFinished(self, profile: VoiceProfile) -> None:
        self.finishJob(100)
        self.reportStatus(f'"{profile.name}" is ready. Try it on the Test Voice tab.')
        self.voiceTrained.emit(profile)

    def onJobFailed(self, kind: str, title: str, message: str) -> None:
        if kind != trainingJob:
            return
        self.finishJob(0)
        self.appendLog(f"Failed: {message}")
        self.reportError(title, message)

    def onJobCancelled(self, kind: str) -> None:
        if kind != trainingJob:
            return
        self.finishJob(0)
        self.appendLog("Cancelled. Nothing was saved.")
        self.reportStatus("Training cancelled.")

    def finishJob(self, percent: int) -> None:
        self.currentJobIsOurs = False
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(percent)
        self.updateButtons()

    def appendLog(self, message: str) -> None:
        self.logView.appendPlainText(message)
