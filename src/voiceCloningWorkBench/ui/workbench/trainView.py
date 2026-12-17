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
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.models.recording import Recording
from voiceCloningWorkBench.models.voiceProfile import TrainingRequest, VoiceProfile
from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.cloning.voiceCloningService import (
    readinessProblem,
    trainingProblem,
)
from voiceCloningWorkBench.services.cloning.voiceJobWorker import (
    VoiceJobController,
    trainingJob,
)
from voiceCloningWorkBench.services.cloning.voiceLibraryService import (
    VoiceLibrary,
    nameKey,
    uniqueVoiceName,
)
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.recording.recordingService import (
    RecordingService,
    formatDuration,
    totalSeconds,
)
from voiceCloningWorkBench.services.translationService import tr, trNoop
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView

defaultVoiceName = trNoop("My Voice")


def preferredLanguage(info: EngineInfo) -> str:
    """The interface language when the model speaks it, else the model's default."""
    active = translationService.activeLanguage
    return active if active in dict(info.languages) else info.defaultLanguage


class TrainView(ReportingView):
    # A VoiceProfile, once training has saved it.
    voiceTrained = Signal(object)

    def __init__(
        self,
        recordingService: RecordingService,
        controller: VoiceJobController,
        library: VoiceLibrary,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.recordingService = recordingService
        self.controller = controller
        # Only to see which names are taken; training itself writes the voice.
        self.library = library
        self.engine: VoiceEngine | None = None
        self.deviceId = "cpu"
        self.deviceLabel = tr("CPU")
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
        summaryGroup = QGroupBox(tr("Model And Hardware"))
        summaryLayout = QVBoxLayout(summaryGroup)
        self.summaryLabel = QLabel()
        self.summaryLabel.setObjectName("trainSummaryLabel")
        self.summaryLabel.setWordWrap(True)
        summaryLayout.addWidget(self.summaryLabel)
        changeHint = QLabel(tr("Change these on the Choose Model tab."))
        changeHint.setWordWrap(True)
        summaryLayout.addWidget(changeHint)
        column.addWidget(summaryGroup)

        voiceGroup = QGroupBox(tr("New Voice"))
        form = QFormLayout(voiceGroup)
        self.voiceNameEdit = QLineEdit(tr(defaultVoiceName))
        self.voiceNameEdit.setObjectName("voiceNameEdit")
        self.languageCombo = QComboBox()
        self.languageCombo.setObjectName("trainLanguageCombo")
        form.addRow(tr("Voice Name"), self.voiceNameEdit)
        form.addRow(tr("Language You Spoke"), self.languageCombo)
        column.addWidget(voiceGroup)

        recordingsGroup = QGroupBox(tr("Recordings To Learn From"))
        recordingsLayout = QVBoxLayout(recordingsGroup)
        self.recordingsList = QListWidget()
        self.recordingsList.setObjectName("trainRecordingsList")
        recordingsLayout.addWidget(self.recordingsList, 1)
        selectRow = QHBoxLayout()
        self.selectAllButton = QPushButton(tr("Select All"))
        self.selectNoneButton = QPushButton(tr("Select None"))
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
        group = QGroupBox(tr("Training"))
        layout = QVBoxLayout(group)
        buttonRow = QHBoxLayout()
        self.trainButton = QPushButton(tr("Train Voice"))
        self.trainButton.setObjectName("trainButton")
        self.cancelButton = QPushButton(tr("Cancel"))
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
        note = QLabel(tr("Only clone your own voice, or a voice whose owner has agreed to it."))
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
        self.summaryLabel.setText(
            tr("{model}, running on the {device}.").format(
                model=engine.info.displayName, device=deviceLabel
            )
        )
        if engineChanged:
            self.fillLanguages(engine)
        self.updateReadiness()

    def fillLanguages(self, engine: VoiceEngine) -> None:
        info = engine.info
        saved = workbenchSettings.loadLanguage(info.engineId, preferredLanguage(info))
        self.languageCombo.blockSignals(True)
        self.languageCombo.clear()
        for code, name in info.languages:
            self.languageCombo.addItem(tr(name), code)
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
                tr(
                    "Selected: {selected}. {model} needs at least {minimum} and works best "
                    "with {recommended} or more."
                ).format(
                    selected=formatDuration(totalSeconds(selected)),
                    model=info.displayName,
                    minimum=formatDuration(info.minSeconds),
                    recommended=formatDuration(info.recommendedSeconds),
                )
            )
        problem = None
        if request is not None and self.engine is not None:
            problem = trainingProblem(request, self.engine.info) or self.shortReadiness()
        self.readinessLabel.setText(problem or tr("Ready to train."))
        self.updateButtons()

    def shortReadiness(self) -> str | None:
        """A one-line version of what stops the model running, for the label."""
        if self.engine is None:
            return None
        accepted = workbenchSettings.isLicenseAccepted(self.engine.info.engineId)
        if readinessProblem(self.engine, accepted) is None:
            return None
        return tr("The model is not ready yet; see the Choose Model tab, or press Train Voice.")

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
            self.reportError(tr("Model Not Ready"), notReady)
            return
        request = self.withNameOfItsOwn(request)
        if request is None:
            return
        self.logView.clear()
        self.appendLog(
            tr(
                'Training "{name}" with {model} on the {device}, from {duration} of recordings.'
            ).format(
                name=request.voiceName.strip(),
                model=self.engine.info.displayName,
                device=self.deviceLabel,
                duration=formatDuration(request.totalSeconds),
            )
        )
        self.currentJobIsOurs = True
        if not self.controller.startTraining(request):
            self.currentJobIsOurs = False
            self.reportStatus(tr("Another job is running; wait for it to finish."))
            return
        self.reportStatus(tr("Training..."))

    def withNameOfItsOwn(self, request: TrainingRequest) -> TrainingRequest | None:
        """Voices sharing a name cannot be told apart, so offer the next free one.

        None if the person would rather choose a name themselves.
        """
        name = request.voiceName.strip()
        free = uniqueVoiceName(name, self.library.voiceNames())
        if nameKey(free) == nameKey(name):
            return request
        if not self.acceptsNewName(name, free):
            self.voiceNameEdit.setFocus()
            self.voiceNameEdit.selectAll()
            self.reportStatus(tr("Choose a name of its own for the new voice."))
            return None
        self.voiceNameEdit.setText(free)
        return self.buildRequest()

    def acceptsNewName(self, name: str, free: str) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(tr("Voice Name"))
        box.setText(
            tr('You already have a voice called "{name}". Train this one as "{newName}"?').format(
                name=name, newName=free
            )
        )
        box.setInformativeText(
            tr(
                "Each voice needs a name of its own, so you can tell them apart on the Test "
                "Voice tab. To choose another name, press Cancel and change Voice Name."
            )
        )
        useButton = box.addButton(tr("Use the New Name"), QMessageBox.ButtonRole.AcceptRole)
        cancelButton = box.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(useButton)
        box.setEscapeButton(cancelButton)
        box.exec()
        return box.clickedButton() is useButton

    def onCancelClicked(self) -> None:
        self.controller.cancel()
        self.appendLog(tr("Cancelling after the current step..."))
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
        self.reportStatus(
            tr('"{name}" is ready. Try it on the Test Voice tab.').format(name=profile.name)
        )
        self.voiceTrained.emit(profile)

    def onJobFailed(self, kind: str, title: str, message: str) -> None:
        if kind != trainingJob:
            return
        self.finishJob(0)
        self.appendLog(tr("Failed: {reason}").format(reason=message))
        self.reportError(title, message)

    def onJobCancelled(self, kind: str) -> None:
        if kind != trainingJob:
            return
        self.finishJob(0)
        self.appendLog(tr("Cancelled. Nothing was saved."))
        self.reportStatus(tr("Training cancelled."))

    def finishJob(self, percent: int) -> None:
        self.currentJobIsOurs = False
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(percent)
        self.updateButtons()

    def appendLog(self, message: str) -> None:
        self.logView.appendPlainText(message)
