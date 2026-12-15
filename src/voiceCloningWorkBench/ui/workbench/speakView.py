"""Step 4: type some text and hear it in the cloned voice."""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.models.voiceProfile import SynthesisRequest, VoiceProfile
from voiceCloningWorkBench.services.backgroundTask import runInBackground
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.cloning.voiceJobWorker import (
    VoiceJobController,
    synthesisJob,
)
from voiceCloningWorkBench.services.cloning.voiceLibraryService import (
    VoiceLibrary,
    newSamplePath,
)
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.recording.audioPlayer import AudioPlayer
from voiceCloningWorkBench.services.recording.recordingService import formatDuration
from voiceCloningWorkBench.services.translationService import tr, trNoop
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView

sampleText = trNoop(
    "Hello! This is my cloned voice. I wonder whether anyone will notice the "
    "difference when I read the news tomorrow morning."
)


speakShortcut = QKeySequence("Ctrl+Return")


def engineInfoFor(engineId: str) -> EngineInfo | None:
    try:
        return engineRegistry.engineById(engineId).info
    except KeyError:
        return None


class SpeakView(ReportingView):
    def __init__(
        self,
        library: VoiceLibrary,
        controller: VoiceJobController,
        player: AudioPlayer,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.library = library
        self.controller = controller
        self.player = player
        self.deviceId = "cpu"
        self.lastSample: Path | None = None
        self.currentJobIsOurs = False

        layout = QVBoxLayout(self)
        layout.addWidget(self.buildVoiceGroup())
        layout.addWidget(self.buildTextGroup(), 1)
        self.connectSignals()
        self.refreshVoices()

    # Building ------------------------------------------------------------

    def buildVoiceGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Voice"))
        layout = QVBoxLayout(group)
        row = QHBoxLayout()
        self.voiceCombo = QComboBox()
        self.voiceCombo.setObjectName("voiceCombo")
        row.addWidget(self.voiceCombo, 1)
        self.refreshVoicesButton = QPushButton(tr("Refresh"))
        self.deleteVoiceButton = QPushButton(tr("Delete Voice"))
        self.deleteVoiceButton.setObjectName("deleteVoiceButton")
        row.addWidget(self.refreshVoicesButton)
        row.addWidget(self.deleteVoiceButton)
        layout.addLayout(row)
        self.voiceDetails = QLabel()
        self.voiceDetails.setObjectName("voiceDetails")
        self.voiceDetails.setWordWrap(True)
        layout.addWidget(self.voiceDetails)
        form = QFormLayout()
        self.languageCombo = QComboBox()
        self.languageCombo.setObjectName("testLanguageCombo")
        form.addRow(tr("Speak In"), self.languageCombo)
        layout.addLayout(form)
        return group

    def buildTextGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Text To Speak"))
        layout = QVBoxLayout(group)
        self.textEdit = QPlainTextEdit(tr(sampleText))
        self.textEdit.setObjectName("textEdit")
        self.textEdit.setPlaceholderText(tr("Type something for your voice to say..."))
        layout.addWidget(self.textEdit, 1)

        buttonRow = QHBoxLayout()
        self.speakButton = QPushButton(tr("Speak"))
        self.speakButton.setObjectName("speakButton")
        # Qt names the keys in the interface language ("Entrée" in French).
        self.speakButton.setToolTip(
            speakShortcut.toString(QKeySequence.SequenceFormat.NativeText)
        )
        self.cancelButton = QPushButton(tr("Cancel"))
        self.cancelButton.setObjectName("cancelSpeakButton")
        self.playButton = QPushButton(tr("Play Again"))
        self.playButton.setObjectName("playAgainButton")
        self.stopButton = QPushButton(tr("Stop"))
        self.saveButton = QPushButton(tr("Save As..."))
        self.saveButton.setObjectName("saveSampleButton")
        for button in (
            self.speakButton,
            self.cancelButton,
            self.playButton,
            self.stopButton,
            self.saveButton,
        ):
            buttonRow.addWidget(button)
        buttonRow.addStretch()
        layout.addLayout(buttonRow)

        self.progressBar = QProgressBar()
        self.progressBar.setObjectName("speakProgressBar")
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(0)
        layout.addWidget(self.progressBar)
        self.outputLabel = QLabel()
        self.outputLabel.setObjectName("outputLabel")
        self.outputLabel.setWordWrap(True)
        layout.addWidget(self.outputLabel)
        return group

    def connectSignals(self) -> None:
        self.voiceCombo.currentIndexChanged.connect(self.onVoiceChanged)
        self.refreshVoicesButton.clicked.connect(lambda: self.refreshVoices())
        self.deleteVoiceButton.clicked.connect(self.onDeleteVoiceClicked)
        self.speakButton.clicked.connect(self.onSpeakClicked)
        QShortcut(speakShortcut, self.textEdit, self.onSpeakClicked)
        self.cancelButton.clicked.connect(self.controller.cancel)
        self.playButton.clicked.connect(self.onPlayClicked)
        self.stopButton.clicked.connect(self.player.stop)
        self.saveButton.clicked.connect(self.onSaveClicked)
        self.textEdit.textChanged.connect(self.updateButtons)
        self.controller.progressed.connect(self.onProgressed)
        self.controller.synthesisFinished.connect(self.onSynthesisFinished)
        self.controller.jobFailed.connect(self.onJobFailed)
        self.controller.jobCancelled.connect(self.onJobCancelled)
        self.controller.busyChanged.connect(lambda _busy: self.updateButtons())

    # Voices --------------------------------------------------------------

    def setDevice(self, deviceId: str) -> None:
        self.deviceId = deviceId

    def refreshVoices(self, select: str | None = None) -> None:
        current = select or (self.selectedVoice().voiceId if self.selectedVoice() else None)
        self.voiceCombo.blockSignals(True)
        self.voiceCombo.clear()
        for profile in self.library.listVoices():
            info = engineInfoFor(profile.engineId)
            engineName = info.displayName if info else profile.engineId
            self.voiceCombo.addItem(f"{profile.name}  ({engineName})", profile)
            if profile.voiceId == current:
                self.voiceCombo.setCurrentIndex(self.voiceCombo.count() - 1)
        self.voiceCombo.blockSignals(False)
        self.onVoiceChanged()

    def onVoiceTrained(self, profile: VoiceProfile) -> None:
        self.refreshVoices(select=profile.voiceId)

    def selectedVoice(self) -> VoiceProfile | None:
        return self.voiceCombo.currentData()

    def onVoiceChanged(self) -> None:
        profile = self.selectedVoice()
        self.languageCombo.clear()
        if profile is None:
            self.voiceDetails.setText(
                tr("No voices yet. Record your voice, then train one on the Train Voice tab.")
            )
            self.updateButtons()
            return
        info = engineInfoFor(profile.engineId)
        engineName = info.displayName if info else profile.engineId
        date, _separator, time = profile.createdAt.partition("T")
        self.voiceDetails.setText(
            tr("{model}, learnt from {duration} of speech on {date} at {time}.").format(
                model=engineName,
                duration=formatDuration(profile.referenceSeconds),
                date=date,
                time=time,
            )
        )
        languages = info.languages if info else ((profile.language, profile.language),)
        for code, name in languages:
            self.languageCombo.addItem(tr(name), code)
        index = self.languageCombo.findData(profile.language)
        self.languageCombo.setCurrentIndex(max(0, index))
        self.updateButtons()

    def onDeleteVoiceClicked(self) -> None:
        profile = self.selectedVoice()
        if profile is None:
            return
        answer = QMessageBox.question(
            self,
            tr("Delete Voice"),
            tr(
                'Delete the voice "{name}"? Your recordings are kept, but the voice '
                "would have to be trained again."
            ).format(name=profile.name),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.library.deleteVoice(profile)
        except (OSError, ValueError) as exc:
            self.reportError(
                tr("Delete Voice"),
                tr("Could not delete {path}.\n\n{reason}").format(path=profile.folder, reason=exc),
            )
            return
        self.refreshVoices()
        self.reportStatus(tr('Deleted the voice "{name}".').format(name=profile.name))

    # Speaking ------------------------------------------------------------

    def onSpeakClicked(self) -> None:
        profile = self.selectedVoice()
        if profile is None:
            self.reportStatus(tr("Train a voice first, on the Train Voice tab."))
            return
        text = self.textEdit.toPlainText().strip()
        if not text:
            self.reportStatus(tr("Type something for the voice to say."))
            return
        if self.controller.isBusy():
            self.reportStatus(tr("Another job is running; wait for it to finish."))
            return
        request = SynthesisRequest(
            profile=profile,
            text=text,
            language=self.languageCombo.currentData() or profile.language,
            device=self.deviceId,
            outputPath=newSamplePath(appConfig.samplesDir, profile),
            licenseAccepted=workbenchSettings.isLicenseAccepted(profile.engineId),
        )
        self.player.stop()
        self.currentJobIsOurs = True
        self.controller.startSynthesis(request)
        self.reportStatus(tr('Speaking as "{name}"...').format(name=profile.name))

    def onProgressed(self, kind: str, percent: int, message: str) -> None:
        if kind != synthesisJob:
            return
        if percent < 0:
            self.progressBar.setRange(0, 0)
        else:
            self.progressBar.setRange(0, 100)
            self.progressBar.setValue(percent)
        self.reportStatus(message)

    def onSynthesisFinished(self, path: str) -> None:
        self.finishJob(100)
        self.lastSample = Path(path)
        self.outputLabel.setText(tr("Last sample: {path}").format(path=self.lastSample))
        self.player.play(self.lastSample)
        self.reportStatus(tr("Playing the sample."))
        self.updateButtons()

    def onJobFailed(self, kind: str, title: str, message: str) -> None:
        if kind != synthesisJob:
            return
        self.finishJob(0)
        self.reportError(title, message)

    def onJobCancelled(self, kind: str) -> None:
        if kind != synthesisJob:
            return
        self.finishJob(0)
        self.reportStatus(tr("Speaking cancelled."))

    def finishJob(self, percent: int) -> None:
        self.currentJobIsOurs = False
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(percent)
        self.updateButtons()

    def onPlayClicked(self) -> None:
        if self.lastSample is not None:
            self.player.play(self.lastSample)

    def onSaveClicked(self) -> None:
        if self.lastSample is None:
            return
        target, _filter = QFileDialog.getSaveFileName(
            self,
            tr("Save Sample As"),
            str(Path.home() / self.lastSample.name),
            tr("WAV Audio (*.wav)"),
        )
        if not target:
            return
        runInBackground(
            shutil.copyfile,
            self.lastSample,
            Path(target),
            onSuccess=lambda _result: self.reportStatus(tr("Saved {path}.").format(path=target)),
            onFailure=lambda message: self.reportError(
                tr("Save Sample"),
                tr("Could not save the sample to {path}.\n\n{reason}").format(
                    path=target, reason=message
                ),
            ),
        )

    def updateButtons(self) -> None:
        busy = self.controller.isBusy()
        hasVoice = self.selectedVoice() is not None
        hasText = bool(self.textEdit.toPlainText().strip())
        self.speakButton.setEnabled(not busy and hasVoice and hasText)
        self.cancelButton.setEnabled(busy and self.currentJobIsOurs)
        self.playButton.setEnabled(self.lastSample is not None)
        self.saveButton.setEnabled(self.lastSample is not None and not busy)
        self.deleteVoiceButton.setEnabled(hasVoice and not busy)
        self.voiceCombo.setEnabled(not busy)
