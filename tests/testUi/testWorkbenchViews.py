"""Smoke tests for the four workbench tabs."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPalette
from PySide6.QtMultimedia import QtAudio
from PySide6.QtWidgets import QApplication, QMessageBox

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.hardware import (
    ComputeDevice,
    DeviceKind,
    HardwareInfo,
    cpuDeviceId,
)
from voiceCloningWorkBench.models.recording import AudioInputInfo, DurationUnit
from voiceCloningWorkBench.models.voiceProfile import TrainingRequest, VoiceProfile
from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.cloning.voiceCloningService import VoiceCloningService
from voiceCloningWorkBench.services.cloning.voiceJobWorker import VoiceJobController
from voiceCloningWorkBench.services.cloning.voiceLibraryService import (
    VoiceLibrary,
    renameProblem,
)
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.engines.modelCache import repoFolder
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.hardware import hardwareService
from voiceCloningWorkBench.services.recording.audioRecorder import AudioRecorder
from voiceCloningWorkBench.services.recording.recordingService import RecordingService
from voiceCloningWorkBench.ui.dialogs.renameVoiceDialog import RenameVoiceDialog
from voiceCloningWorkBench.ui.workbench.modelView import ModelView
from voiceCloningWorkBench.ui.workbench.recordView import RecordView
from voiceCloningWorkBench.ui.workbench.speakView import SpeakView, describeVoice
from voiceCloningWorkBench.ui.workbench.torchBanner import TorchBanner
from voiceCloningWorkBench.ui.workbench.trainView import TrainView

testMicrophone = AudioInputInfo(b"mic-1", "Test Microphone", True)


class StubPlayer:
    def __init__(self) -> None:
        self.played: list = []

    def play(self, path) -> None:
        self.played.append(path)

    def stop(self) -> None:
        pass


@pytest.fixture
def microphones(monkeypatch) -> list[AudioInputInfo]:
    devices = [testMicrophone]
    monkeypatch.setattr(
        "voiceCloningWorkBench.ui.workbench.recordView.listInputDevices", lambda: list(devices)
    )
    return devices


@pytest.fixture
def jobController(fakeEngine):
    service = VoiceCloningService(VoiceLibrary(appConfig.voicesDir), lambda _id: fakeEngine)
    controller = VoiceJobController(service)
    yield controller
    assert controller.shutdown(5000)


def makeRecordView(qtbot) -> RecordView:
    view = RecordView(RecordingService(appConfig.recordingsDir), AudioRecorder(), StubPlayer())
    qtbot.addWidget(view)
    return view


# Record ------------------------------------------------------------------


def testRecordViewOffersTheMicrophoneAndALength(qtbot, microphones) -> None:
    view = makeRecordView(qtbot)

    assert view.inputCombo.currentText() == "Test Microphone (Default)"
    assert view.durationSeconds() == appConfig.defaultRecordAmount
    assert view.recordButton.isEnabled()
    assert not view.stopButton.isEnabled()
    assert "lighthouse keeper" in view.scriptView.toPlainText()
    assert "No recordings yet" in view.totalLabel.text()


def testTheReadingInstructionSitsAboveThePassageNotInIt(qtbot, microphones) -> None:
    """Read aloud, an instruction ends up in the take and so in the cloned voice."""
    view = makeRecordView(qtbot)

    assert view.readingHintLabel.text().startswith("Read at your normal pace")
    assert view.readingHintLabel.font().italic()
    assert view.scriptView.toPlainText().startswith("The old lighthouse keeper")
    assert "normal pace" not in view.scriptView.toPlainText()
    assert view.scriptView.isReadOnly()


def testSwitchingToMinutesConvertsAndIsRemembered(qtbot, microphones) -> None:
    view = makeRecordView(qtbot)

    view.unitCombo.setCurrentIndex(view.unitCombo.findData(DurationUnit.minutes))

    assert view.durationSpin.value() == 1
    assert view.durationSeconds() == 60
    view.durationSpin.setValue(3)
    assert workbenchSettings.loadRecordDuration() == (3, DurationUnit.minutes)
    assert makeRecordView(qtbot).durationSeconds() == 180


def testWithoutAMicrophoneRecordIsDisabled(qtbot, microphones) -> None:
    microphones.clear()

    view = makeRecordView(qtbot)

    assert not view.recordButton.isEnabled()


def testTakesAreListedAndCanBeDeleted(qtbot, microphones, makeTake, monkeypatch) -> None:
    makeTake("take-1", 2.0)
    recording = makeTake("take-2", 3.0)
    view = makeRecordView(qtbot)
    assert view.takesList.count() == 2
    assert view.totalLabel.text() == "0:05 in 2 takes"
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)

    view.takesList.setCurrentRow(1)
    with qtbot.waitSignal(view.recordingsChanged):
        view.deleteButton.click()

    assert not recording.path.exists()
    assert view.takesList.count() == 1


class ListeningSource:
    def error(self) -> QtAudio.Error:
        return QtAudio.Error.NoError

    def stop(self) -> None:
        pass

    def deleteLater(self) -> None:
        pass


def listenedTo(monkeypatch, view: RecordView) -> list:
    """Check Level as if a microphone answered, without one."""
    opened: list = []
    recorder = view.recorder

    def startMonitoring(microphoneId) -> None:
        opened.append(microphoneId)
        recorder.source = ListeningSource()
        recorder.monitoring = True
        recorder.monitoringChanged.emit(True)

    monkeypatch.setattr(recorder, "startMonitoring", startMonitoring)
    return opened


def testTheRecordTabHasAVolumeAndAMeter(qtbot, microphones) -> None:
    panel = makeRecordView(qtbot).levelPanel

    assert (panel.volumeSlider.minimum(), panel.volumeSlider.maximum()) == (-20, 20)
    assert panel.volumeDb() == 0
    assert panel.volumeLabel.text() == "0 dB"
    assert panel.checkLevelButton.text() == "Check Level"
    assert panel.checkLevelButton.isEnabled()
    assert panel.verdictLabel.text() == "Press Check Level and Speak to See Your Level"
    assert panel.levelMeter.reading is None


def testTheVolumeAppliesAtOnceAndEachMicrophoneKeepsItsOwn(qtbot, microphones) -> None:
    microphones.append(AudioInputInfo(b"mic-2", "Headset", False))
    view = makeRecordView(qtbot)

    view.levelPanel.volumeSlider.setValue(6)

    assert view.levelPanel.volumeLabel.text() == "+6 dB"
    assert view.recorder.gain == pytest.approx(1.995, abs=0.001)
    view.inputCombo.setCurrentIndex(1)
    assert view.levelPanel.volumeDb() == 0
    assert view.recorder.gain == 1.0
    view.inputCombo.setCurrentIndex(0)
    assert view.levelPanel.volumeDb() == 6
    assert makeRecordView(qtbot).levelPanel.volumeDb() == 6


def testCheckLevelListensAndShowsAdvice(qtbot, microphones, monkeypatch) -> None:
    view = makeRecordView(qtbot)
    opened = listenedTo(monkeypatch, view)
    panel = view.levelPanel

    panel.checkLevelButton.click()

    assert opened == [b"mic-1"]
    assert panel.checkLevelButton.text() == "Stop Checking"
    view.recorder.levelChanged.emit(1.0)
    assert panel.verdictLabel.text() == "Too Loud - Lower the Volume"
    assert panel.levelMeter.reading.levelDb == 0.0

    panel.checkLevelButton.click()

    assert not view.recorder.isMonitoring()
    assert panel.checkLevelButton.text() == "Check Level"
    assert panel.levelMeter.reading is None


@pytest.mark.parametrize(
    ("peak", "advice"),
    [
        (0.2, "Good Level"),
        (0.02, "Too Quiet - Raise the Volume"),
        (0.001, "Waiting for Your Voice"),
    ],
)
def testTheAdviceFollowsTheLevel(qtbot, microphones, monkeypatch, peak, advice) -> None:
    view = makeRecordView(qtbot)
    listenedTo(monkeypatch, view)
    view.levelPanel.checkLevelButton.click()

    view.recorder.levelChanged.emit(0.0)  # a pause, then a word: speech, not a steady hum
    view.recorder.levelChanged.emit(peak)

    assert view.levelPanel.verdictLabel.text() == advice


def testAfterATakeTheCheckCarriesOn(qtbot, microphones, monkeypatch) -> None:
    view = makeRecordView(qtbot)
    view.show()
    opened = listenedTo(monkeypatch, view)
    view.levelPanel.checkLevelButton.click()
    view.recorder.closeSource()  # as a take starting does

    view.recorder.recordingChanged.emit(False)

    qtbot.waitUntil(lambda: len(opened) == 2)
    assert view.levelPanel.isChecking()


def testLeavingTheTabStopsListening(qtbot, microphones, monkeypatch) -> None:
    view = makeRecordView(qtbot)
    view.show()
    listenedTo(monkeypatch, view)
    view.levelPanel.checkLevelButton.click()

    view.hide()

    assert not view.recorder.isMonitoring()
    assert not view.levelPanel.isChecking()


def testNoCheckWithoutAMicrophone(qtbot, microphones) -> None:
    microphones.clear()

    view = makeRecordView(qtbot)

    assert not view.levelPanel.checkLevelButton.isEnabled()


# Choose Model --------------------------------------------------------------


def makeModelView(qtbot) -> ModelView:
    view = ModelView(engineRegistry.allEngines())
    qtbot.addWidget(view)
    return view


def installedAs(monkeypatch, missing: list[str], problem: str | None = None) -> None:
    """Every model reports these modules missing, whatever this machine has."""
    monkeypatch.setattr(VoiceEngine, "missingModules", lambda self: list(missing))
    # On each model's own class: XTTS-v2 has a setupProblem of its own.
    for engine in engineRegistry.allEngines():
        monkeypatch.setattr(type(engine), "setupProblem", lambda self: problem)


def testEveryModelIsListedWithHowToInstallIt(qtbot, monkeypatch) -> None:
    installedAs(monkeypatch, ["TTS"])
    view = makeModelView(qtbot)

    assert view.engineList.count() == len(engineRegistry.allEngines())
    assert view.selectedEngine().info.engineId == engineRegistry.defaultEngineId
    assert view.statusLabel.text() == "Not installed yet."
    assert not view.installPanel.isHidden()
    assert view.installButton.isEnabled()
    explanation = view.installExplanationLabel.text()
    # The command as run, and what pressing the button will do.
    assert "<code>pip install chatterbox-tts==0.1.7; pip install " in explanation
    assert "terminal window" in explanation
    assert "starts again" in explanation
    # XTTS-v2 cannot download until its licence is agreed to.
    view.engineList.setCurrentRow(1)
    xtts = view.installExplanationLabel.text()
    assert '<code>pip install "coqui-tts[codec]==0.28.0" six ' in xtts
    assert not view.licenseCheck.isHidden()


def testAnInstalledModelHasNothingToInstall(qtbot, monkeypatch) -> None:
    installedAs(monkeypatch, [])
    view = makeModelView(qtbot)

    assert view.statusLabel.text().startswith("Installed.")
    assert view.installPanel.isHidden()


def downloadAll(engine: VoiceEngine) -> None:
    """Put the model's files where Hugging Face's hub cache keeps finished downloads."""
    for file in engine.info.downloads:
        snapshot = file.revision or "0123456789abcdef0123456789abcdef01234567"
        path = repoFolder(appConfig.modelsDir, file.repoId) / "snapshots" / snapshot / file.filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"weights")


def testAnInstalledModelWhoseFilesAreDownloadedSaysSo(qtbot, monkeypatch) -> None:
    """Regression: the status said the model downloads on first use, long after it had."""
    installedAs(monkeypatch, [])
    view = makeModelView(qtbot)
    assert "downloads on first use" in view.statusLabel.text()

    downloadAll(view.selectedEngine())
    view.show()  # back on the tab after the model was first used

    assert view.statusLabel.text() == "Installed and downloaded."
    assert view.installPanel.isHidden()


def testABrokenInstallOffersInstallModelToRepairIt(qtbot, monkeypatch) -> None:
    """The model's command pins what it needs, so running it again is the fix."""
    installedAs(monkeypatch, [], problem="transformers is too new.")
    view = makeModelView(qtbot)

    assert "not usable yet" in view.statusLabel.text()
    assert not view.installPanel.isHidden()
    assert view.installButton.isEnabled()


def testXttsAfterChatterboxOffersInstallModelToRepairIt(qtbot, monkeypatch) -> None:
    """The real XTTS-v2 check: Chatterbox pins transformers 5.2.0, and pip allows it."""
    monkeypatch.setattr(VoiceEngine, "missingModules", lambda self: [])
    monkeypatch.setattr("importlib.metadata.version", lambda name: "5.2.0")
    view = makeModelView(qtbot)
    view.engineList.setCurrentRow(1)

    assert view.selectedEngine().info.engineId == "xtts-v2"
    assert view.statusLabel.text().startswith("Installed, but not usable yet.")
    assert "this environment has 5.2.0" in view.statusLabel.text()
    assert not view.installPanel.isHidden()
    assert view.installButton.isEnabled()


def testInstallModelWaitsForPyTorch(qtbot, monkeypatch) -> None:
    """Installed first, a model pulls in a PyTorch that cannot use the GPU."""
    installedAs(monkeypatch, ["torch", "TTS"])
    view = makeModelView(qtbot)

    assert "PyTorch" in view.statusLabel.text()
    assert not view.installPanel.isHidden()
    assert not view.installButton.isEnabled()


def testAModelMissingOnlyPyTorchHasNothingToInstall(qtbot, monkeypatch) -> None:
    installedAs(monkeypatch, ["torch"])
    view = makeModelView(qtbot)

    assert "PyTorch is missing" in view.statusLabel.text()
    assert view.installPanel.isHidden()


def testInstallModelAsksBeforeClosingTheApp(qtbot, monkeypatch) -> None:
    installedAs(monkeypatch, ["TTS"])
    view = makeModelView(qtbot)
    requested: list[tuple[str, str]] = []
    view.installRequested.connect(lambda model, command: requested.append((model, command)))
    info = view.selectedEngine().info

    monkeypatch.setattr(view, "confirmInstall", lambda model: False)
    view.installButton.click()
    assert requested == []

    monkeypatch.setattr(view, "confirmInstall", lambda model: True)
    view.installButton.click()
    assert requested == [(info.displayName, info.installCommand)]


def testTheInstallQuestionOffersInstallAndCancel(qtbot) -> None:
    view = makeModelView(qtbot)
    seen: list[str] = []

    def answer() -> None:
        box = QApplication.activeModalWidget()
        seen.append(box.text())
        seen.extend(button.text() for button in box.buttons())
        next(b for b in box.buttons() if b.text() == "Cancel").click()

    QTimer.singleShot(0, answer)

    assert not view.confirmInstall("Coqui XTTS-v2")
    assert seen[0].startswith("Install Coqui XTTS-v2? The app closes")
    assert sorted(seen[1:]) == ["Cancel", "Install"]


def detected(view: ModelView, qtbot, monkeypatch, torch: bool, cuda: bool) -> None:
    """Run detection as if this computer had, or had not, PyTorch and a usable GPU."""
    gpu = ComputeDevice("cuda:0", DeviceKind.cuda, "Test GPU", 24.0, usable=torch and cuda)
    info = HardwareInfo(
        cpuName="Test CPU",
        cpuCores=8,
        torchVersion="2.15.0" if torch else None,
        devices=(gpu, ComputeDevice(cpuDeviceId, DeviceKind.cpu, "Test CPU")),
    )
    monkeypatch.setattr(hardwareService, "detectHardware", lambda: info)
    with qtbot.waitSignal(view.selectionChanged, timeout=5000):
        view.startDetection()
    qtbot.waitUntil(lambda: view.hardwareWorker is None, timeout=5000)


def testInstallPyTorchAppearsOnlyWhenThereIsSomethingToInstall(qtbot, monkeypatch) -> None:
    view = makeModelView(qtbot)
    # Nothing known before detection.
    assert view.torchBanner.isHidden() and view.installTorchButton.isHidden()

    detected(view, qtbot, monkeypatch, torch=True, cuda=True)
    assert view.torchBanner.isHidden() and view.installTorchButton.isHidden()

    # Missing: the banner across the top says so, for every model, and installs it.
    detected(view, qtbot, monkeypatch, torch=False, cuda=False)
    assert not view.torchBanner.isHidden()
    assert view.installTorchButton.isHidden()
    assert view.torchCommand == appConfig.torchCudaInstallCommand

    # There, but blind to the GPU: models still work, so only the hardware says so.
    detected(view, qtbot, monkeypatch, torch=True, cuda=False)
    assert view.torchBanner.isHidden()
    assert not view.installTorchButton.isHidden()
    assert view.torchCommand == appConfig.torchCudaReplaceCommand


def testInstallPyTorchAsksThenHandsTheCommandToTheWindow(qtbot, monkeypatch) -> None:
    view = makeModelView(qtbot)
    detected(view, qtbot, monkeypatch, torch=False, cuda=False)
    requested: list[tuple[str, str]] = []
    view.installRequested.connect(lambda name, command: requested.append((name, command)))
    asked: list[tuple[str, str | None]] = []

    def answer(name: str, title: str | None = None) -> bool:
        asked.append((name, title))
        return len(asked) > 1  # Cancel the first time, Install the second

    monkeypatch.setattr(view, "confirmInstall", answer)
    view.torchBanner.installButton.click()
    assert requested == []
    view.installTorchFirstButton.click()

    assert asked == [("PyTorch", "Install PyTorch")] * 2
    assert requested == [("PyTorch", appConfig.torchCudaInstallCommand)]


def testWithoutPyTorchInstallPyTorchStandsBesideTheGreyedInstallModel(
    qtbot, monkeypatch
) -> None:
    installedAs(monkeypatch, ["torch", "TTS"])
    view = makeModelView(qtbot)
    assert "press Install PyTorch, then Install Model" in view.statusLabel.text()
    # Not before detection has said which PyTorch this computer should have.
    assert view.installTorchFirstButton.isHidden()

    detected(view, qtbot, monkeypatch, torch=False, cuda=False)

    assert not view.installTorchFirstButton.isHidden()
    assert not view.installButton.isHidden()
    assert not view.installButton.isEnabled()
    assert not view.installExplanationLabel.isHidden()


def testAModelMissingOnlyPyTorchOffersOnlyPyTorch(qtbot, monkeypatch) -> None:
    installedAs(monkeypatch, ["torch"])
    view = makeModelView(qtbot)
    detected(view, qtbot, monkeypatch, torch=False, cuda=False)

    assert view.statusLabel.text().endswith("press Install PyTorch.")
    assert not view.installTorchFirstButton.isHidden()
    assert view.installButton.isHidden()
    assert view.installExplanationLabel.isHidden()


def testWithPyTorchThereIsNoInstallPyTorchBesideInstallModel(qtbot, monkeypatch) -> None:
    installedAs(monkeypatch, ["TTS"])
    view = makeModelView(qtbot)
    detected(view, qtbot, monkeypatch, torch=True, cuda=True)

    assert view.installTorchFirstButton.isHidden()
    assert view.torchBanner.isHidden()


def testTheBannerTakesItsColourFromTheTheme(qtbot) -> None:
    banner = TorchBanner()
    qtbot.addWidget(banner)
    accent = QApplication.palette().color(QPalette.ColorRole.Highlight).name()

    assert accent in banner.styleSheet()
    assert banner.installButton.text() == "Install PyTorch"


def testChoosingAModelIsRememberedAndAnnounced(qtbot) -> None:
    view = makeModelView(qtbot)

    with qtbot.waitSignal(view.selectionChanged):
        view.engineList.setCurrentRow(1)

    assert workbenchSettings.loadEngineId() == "xtts-v2"
    assert not view.licenseCheck.isHidden()
    assert makeModelView(qtbot).selectedEngine().info.engineId == "xtts-v2"


def testTheLicenseAgreementIsKeptPerModel(qtbot) -> None:
    view = makeModelView(qtbot)
    view.engineList.setCurrentRow(1)

    view.licenseCheck.setChecked(True)

    assert workbenchSettings.isLicenseAccepted("xtts-v2")
    assert not workbenchSettings.isLicenseAccepted("f5-tts")


def testTheGpuIsChosenOnceDetectedAndTheCpuCanBeChosenInstead(qtbot) -> None:
    view = makeModelView(qtbot)

    with qtbot.waitSignal(view.selectionChanged, timeout=5000):
        view.startDetection()

    assert view.selectedDeviceId() == "cuda:0"
    assert "Test GPU" in view.selectedDeviceLabel()
    view.deviceButtons["cpu"].setChecked(True)
    assert view.selectedDeviceId() == "cpu"
    assert workbenchSettings.loadDeviceId() == "cpu"
    qtbot.waitUntil(lambda: view.hardwareWorker is None, timeout=5000)


# Train -------------------------------------------------------------------


def makeTrainView(qtbot, jobController, fakeEngine) -> TrainView:
    view = TrainView(
        RecordingService(appConfig.recordingsDir), jobController, VoiceLibrary(appConfig.voicesDir)
    )
    qtbot.addWidget(view)
    view.setModelSelection(fakeEngine, "cpu", "CPU - Test CPU")
    return view


def testTrainViewTicksEveryTakeAndSaysWhenItIsReady(qtbot, jobController, fakeEngine, makeTake):
    makeTake("take-1", 2.0)
    view = makeTrainView(qtbot, jobController, fakeEngine)

    assert view.recordingsList.item(0).checkState() == Qt.CheckState.Checked
    assert view.languageCombo.count() == 2
    assert view.readinessLabel.text() == "Ready to train."

    view.selectNoneButton.click()
    assert "Select at least one" in view.readinessLabel.text()


def testUntickedTakesStayUntickedWhenANewOneArrives(qtbot, jobController, fakeEngine, makeTake):
    makeTake("take-1", 2.0)
    view = makeTrainView(qtbot, jobController, fakeEngine)
    view.recordingsList.item(0).setCheckState(Qt.CheckState.Unchecked)

    makeTake("take-2", 2.0)
    view.refreshRecordings()

    states = [view.recordingsList.item(i).checkState() for i in range(2)]
    assert states == [Qt.CheckState.Unchecked, Qt.CheckState.Checked]


def testTrainingProducesAVoice(qtbot, jobController, fakeEngine, makeTake) -> None:
    makeTake("take-1", 2.0)
    view = makeTrainView(qtbot, jobController, fakeEngine)
    view.voiceNameEdit.setText("Francois")

    with qtbot.waitSignal(view.voiceTrained, timeout=10000) as trained:
        view.trainButton.click()
        assert view.cancelButton.isEnabled()

    assert trained.args[0].name == "Francois"
    assert "ready" in view.logView.toPlainText()
    assert view.trainButton.isEnabled()
    assert not view.cancelButton.isEnabled()


def testTrainingUnderATakenNameOffersTheNextFreeOne(
    qtbot, jobController, fakeEngine, makeTake, monkeypatch
) -> None:
    """Regression: three voices called "Ma voix" could not be told apart on the Test tab."""
    trainedVoice(fakeEngine, makeTake)  # "Francois"
    view = makeTrainView(qtbot, jobController, fakeEngine)
    view.voiceNameEdit.setText("francois")
    offered: list[tuple[str, str]] = []

    def accept(name: str, free: str) -> bool:
        offered.append((name, free))
        return True

    monkeypatch.setattr(view, "acceptsNewName", accept)

    with qtbot.waitSignal(view.voiceTrained, timeout=10000) as trained:
        view.trainButton.click()

    assert offered == [("francois", "francois 2")]
    assert trained.args[0].name == "francois 2"
    assert view.voiceNameEdit.text() == "francois 2"


def testDecliningTheNewNameTrainsNothing(
    qtbot, jobController, fakeEngine, makeTake, monkeypatch
) -> None:
    trainedVoice(fakeEngine, makeTake)
    view = makeTrainView(qtbot, jobController, fakeEngine)
    view.voiceNameEdit.setText("Francois")
    monkeypatch.setattr(view, "acceptsNewName", lambda name, free: False)
    statuses: list[str] = []
    view.statusMessage.connect(statuses.append)

    view.trainButton.click()

    assert not jobController.isBusy()
    assert view.voiceNameEdit.text() == "Francois"
    assert statuses == ["Choose a name of its own for the new voice."]


def testTheNameQuestionSaysWhatItWillDo(qtbot, jobController, fakeEngine) -> None:
    view = makeTrainView(qtbot, jobController, fakeEngine)
    seen: list[str] = []

    def readAndCancel() -> None:
        box = QApplication.activeModalWidget()
        seen.extend([box.text(), *(button.text() for button in box.buttons())])
        next(b for b in box.buttons() if b.text() == "Cancel").click()

    QTimer.singleShot(0, readAndCancel)

    assert not view.acceptsNewName("Ma voix", "Ma voix 2")
    assert seen[0] == 'You already have a voice called "Ma voix". Train this one as "Ma voix 2"?'
    assert sorted(seen[1:]) == ["Cancel", "Use the New Name"]


# Test --------------------------------------------------------------------


def trainedVoice(fakeEngine, makeTake, language: str = "en"):
    service = VoiceCloningService(VoiceLibrary(appConfig.voicesDir), lambda _id: fakeEngine)
    request = TrainingRequest("Francois", "fake", "cpu", language, (makeTake("take-1", 2.0),))
    return service.train(request, JobContext())


def testEachVoiceInTheListSaysItsModelLanguageAndWhenItWasTrained(tmp_path) -> None:
    profile = VoiceProfile(
        name="Ma voix",
        engineId="xtts-v2",
        folder=tmp_path / "ma-voix",
        language="fr",
        device="cuda",
        createdAt="2026-12-16T09:42:08",
        referenceSeconds=60.0,
    )

    assert describeVoice(profile) == "Ma voix  (Coqui XTTS-v2, French, 2026-12-16 09:42)"
    translationService.setLanguage("fr")
    assert describeVoice(profile) == "Ma voix  (Coqui XTTS-v2, Français, 2026-12-16 09:42)"


def makeSpeakView(qtbot, jobController) -> SpeakView:
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, StubPlayer())
    qtbot.addWidget(view)
    return view


def testRenamingAVoiceKeepsItSelectedUnderItsNewName(
    qtbot, jobController, fakeEngine, makeTake, monkeypatch
) -> None:
    trainedVoice(fakeEngine, makeTake, "en")
    view = makeSpeakView(qtbot, jobController)
    asked: list[str] = []

    def answer(currentName, problemFor):
        asked.append(currentName)
        return "Voix anglaise"

    monkeypatch.setattr(view, "askNewName", answer)
    statuses: list[str] = []
    view.statusMessage.connect(statuses.append)

    view.renameVoiceButton.click()

    assert asked == ["Francois"]
    assert view.selectedVoice().name == "Voix anglaise"
    assert view.selectedVoice().folder.name == "voix-anglaise"
    assert view.voiceCombo.currentText().startswith("Voix anglaise  (")
    assert statuses == ['Renamed the voice "Francois" to "Voix anglaise".']


def testCancellingTheRenameChangesNothing(
    qtbot, jobController, fakeEngine, makeTake, monkeypatch
) -> None:
    profile = trainedVoice(fakeEngine, makeTake)
    view = makeSpeakView(qtbot, jobController)
    monkeypatch.setattr(view, "askNewName", lambda currentName, problemFor: None)

    view.renameVoiceButton.click()

    assert view.selectedVoice() == profile


def testTheRenameDialogSaysWhyANameWillNotDo(qtbot) -> None:
    dialog = RenameVoiceDialog("Ma voix", lambda name: renameProblem(name, ["Ma voix 2"]))
    qtbot.addWidget(dialog)

    assert not dialog.renameButton.isEnabled()  # nothing has changed yet
    dialog.nameEdit.setText("ma voix 2")
    assert dialog.problemLabel.text() == 'Another voice is already called "ma voix 2".'
    assert not dialog.renameButton.isEnabled()
    dialog.nameEdit.setText(" Voix  anglaise ")
    assert dialog.problemLabel.text() == ""
    assert dialog.renameButton.isEnabled()
    assert dialog.newName() == "Voix anglaise"


def testRenamingWaitsWhileAJobRuns(qtbot, jobController, fakeEngine, makeTake, monkeypatch):
    trainedVoice(fakeEngine, makeTake)
    view = makeSpeakView(qtbot, jobController)
    assert view.renameVoiceButton.isEnabled()

    monkeypatch.setattr(jobController, "isBusy", lambda: True)
    view.updateButtons()

    assert not view.renameVoiceButton.isEnabled()


def testVoicesSharingANameCanBeToldApart(qtbot, jobController, fakeEngine, makeTake) -> None:
    for language in ("fr", "en"):
        trainedVoice(fakeEngine, makeTake, language)
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, StubPlayer())
    qtbot.addWidget(view)

    entries = [view.voiceCombo.itemText(index) for index in range(view.voiceCombo.count())]

    assert len(entries) == 2
    assert len(set(entries)) == 2


def testWithNoVoicesTheTestTabSaysWhatToDoFirst(qtbot, jobController) -> None:
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, StubPlayer())
    qtbot.addWidget(view)

    assert view.voiceCombo.count() == 0
    assert "No voices yet" in view.voiceDetails.text()
    assert not view.speakButton.isEnabled()


def testSpeakingPlaysTheSampleInTheClonedVoice(qtbot, jobController, fakeEngine, makeTake):
    profile = trainedVoice(fakeEngine, makeTake)
    player = StubPlayer()
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, player)
    qtbot.addWidget(view)
    assert view.voiceCombo.currentData() == profile
    view.textEdit.setPlainText("Bonjour tout le monde.")

    with qtbot.waitSignal(jobController.synthesisFinished, timeout=10000):
        view.speakButton.click()

    assert fakeEngine.spoken == [("Bonjour tout le monde.", "en")]
    sample = view.samplesPanel.selectedSample()  # the new sample, first in the list
    assert player.played == [sample.path]
    assert sample.path.parent == appConfig.samplesDir
    assert sample.details.text == "Bonjour tout le monde."
    assert view.samplesPanel.playButton.isEnabled()
    assert view.samplesPanel.saveButton.isEnabled()


def testUseThisTextPutsASamplesTextBackToSpeakAgain(
    qtbot, jobController, fakeEngine, makeTake
) -> None:
    trainedVoice(fakeEngine, makeTake)
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, StubPlayer())
    qtbot.addWidget(view)
    view.textEdit.setPlainText("Bonjour tout le monde.")
    with qtbot.waitSignal(jobController.synthesisFinished, timeout=10000):
        view.speakButton.click()
    view.textEdit.setPlainText("Something else")

    view.samplesPanel.useTextButton.click()

    assert view.textEdit.toPlainText() == "Bonjour tout le monde."


def testANewlyTrainedVoiceIsSelected(qtbot, jobController, fakeEngine, makeTake) -> None:
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, StubPlayer())
    qtbot.addWidget(view)

    profile = trainedVoice(fakeEngine, makeTake)
    view.onVoiceTrained(profile)

    assert view.selectedVoice() == profile
    assert view.speakButton.isEnabled()


def testOnAFreshInstallOnlyTheFirstModelCanBeInstalled(qtbot, monkeypatch) -> None:
    """The models install in the order they were tested in together; the others wait, grey."""
    installedAs(monkeypatch, ["TTS"])
    view = makeModelView(qtbot)
    grey = view.palette().brush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text).color()

    shades = [view.engineList.item(row).foreground().color() for row in range(len(view.engines))]
    assert shades[0] != grey
    assert shades[1:] == [grey] * (len(view.engines) - 1)
    assert view.selectedEngine().info.engineId == "chatterbox-multilingual"
    assert view.installButton.isEnabled()

    view.engineList.setCurrentRow(1)
    assert "Install Chatterbox Multilingual (Resemble AI) first" in view.statusLabel.text()
    assert not view.installPanel.isHidden()
    assert not view.installButton.isEnabled()


def testInstallingAModelUngreysTheNext(qtbot, monkeypatch) -> None:
    installed = {"chatterbox-multilingual"}
    monkeypatch.setattr(
        VoiceEngine,
        "missingModules",
        lambda self: [] if self.info.engineId in installed else ["someModule"],
    )
    for engine in engineRegistry.allEngines():
        monkeypatch.setattr(type(engine), "setupProblem", lambda self: None)
    view = makeModelView(qtbot)
    grey = view.palette().brush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text).color()

    greyed = [view.engineList.item(row).foreground().color() == grey for row in range(4)]
    assert greyed == [False, False, True, True]
    view.engineList.setCurrentRow(1)
    assert view.installButton.isEnabled()
    view.engineList.setCurrentRow(3)
    assert "Install Coqui XTTS-v2 first" in view.statusLabel.text()
