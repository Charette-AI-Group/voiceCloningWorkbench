"""Smoke tests for the four workbench tabs."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.recording import AudioInputInfo, DurationUnit
from voiceCloningWorkBench.models.voiceProfile import TrainingRequest
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.cloning.voiceCloningService import VoiceCloningService
from voiceCloningWorkBench.services.cloning.voiceJobWorker import VoiceJobController
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.recording.audioRecorder import AudioRecorder
from voiceCloningWorkBench.services.recording.recordingService import RecordingService
from voiceCloningWorkBench.ui.workbench.modelView import ModelView
from voiceCloningWorkBench.ui.workbench.recordView import RecordView, meterPercent
from voiceCloningWorkBench.ui.workbench.speakView import SpeakView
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
    assert "Read" in view.scriptView.toPlainText()
    assert "No recordings yet" in view.totalLabel.text()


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


def testTheMeterSpansSixtyDecibels() -> None:
    assert meterPercent(0.0) == 0
    assert meterPercent(0.001) == 0
    assert meterPercent(0.0316) == 50
    assert meterPercent(1.0) == 100


# Choose Model --------------------------------------------------------------


def makeModelView(qtbot) -> ModelView:
    view = ModelView(engineRegistry.allEngines())
    qtbot.addWidget(view)
    return view


def testEveryModelIsListedWithHowToInstallIt(qtbot) -> None:
    view = makeModelView(qtbot)

    assert view.engineList.count() == len(engineRegistry.allEngines())
    assert view.selectedEngine().info.engineId == engineRegistry.defaultEngineId
    assert view.installCommandEdit.text().startswith('pip install "coqui-tts[codec]" six')
    # XTTS-v2 cannot download until its licence is agreed to.
    assert not view.licenseCheck.isHidden()


def testChoosingAModelIsRememberedAndAnnounced(qtbot) -> None:
    view = makeModelView(qtbot)

    with qtbot.waitSignal(view.selectionChanged):
        view.engineList.setCurrentRow(1)

    assert workbenchSettings.loadEngineId() == "chatterbox-multilingual"
    assert view.licenseCheck.isHidden()
    assert makeModelView(qtbot).selectedEngine().info.engineId == "chatterbox-multilingual"


def testTheLicenseAgreementIsKeptPerModel(qtbot) -> None:
    view = makeModelView(qtbot)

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
    view = TrainView(RecordingService(appConfig.recordingsDir), jobController)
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


# Test --------------------------------------------------------------------


def trainedVoice(fakeEngine, makeTake):
    service = VoiceCloningService(VoiceLibrary(appConfig.voicesDir), lambda _id: fakeEngine)
    request = TrainingRequest("Francois", "fake", "cpu", "en", (makeTake("take-1", 2.0),))
    return service.train(request, JobContext())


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
    assert player.played == [view.lastSample]
    assert view.lastSample.parent == appConfig.samplesDir
    assert view.playButton.isEnabled()
    assert view.saveButton.isEnabled()


def testANewlyTrainedVoiceIsSelected(qtbot, jobController, fakeEngine, makeTake) -> None:
    view = SpeakView(VoiceLibrary(appConfig.voicesDir), jobController, StubPlayer())
    qtbot.addWidget(view)

    profile = trainedVoice(fakeEngine, makeTake)
    view.onVoiceTrained(profile)

    assert view.selectedVoice() == profile
    assert view.speakButton.isEnabled()
