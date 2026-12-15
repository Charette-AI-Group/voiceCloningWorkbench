"""Tests for the job thread, end to end with a fake engine."""

from __future__ import annotations

import threading

import pytest

from voiceCloningWorkBench.models.voiceProfile import SynthesisRequest, TrainingRequest
from voiceCloningWorkBench.services.cloning.voiceCloningService import VoiceCloningService
from voiceCloningWorkBench.services.cloning.voiceJobWorker import (
    VoiceJobController,
    describeFailure,
    synthesisJob,
    trainingJob,
)
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary


@pytest.fixture
def controller(tmp_path, fakeEngine):
    service = VoiceCloningService(VoiceLibrary(tmp_path / "voices"), lambda _id: fakeEngine)
    jobs = VoiceJobController(service)
    yield jobs
    assert jobs.shutdown(5000)


def trainingRequest(recordings) -> TrainingRequest:
    return TrainingRequest("My Voice", "fake", "cpu", "en", tuple(recordings))


def testTrainingRunsOnItsOwnThreadAndReportsBack(qtbot, controller, makeTake, fakeEngine):
    threads: list[threading.Thread] = []
    fakeEngine.duringBuild = lambda: threads.append(threading.current_thread())
    progress: list[tuple[str, int, str]] = []
    controller.progressed.connect(lambda *args: progress.append(args))

    with qtbot.waitSignal(controller.trainingFinished, timeout=10000) as finished:
        assert controller.startTraining(trainingRequest([makeTake("one", 2.0)]))
        # One job at a time.
        assert not controller.startTraining(trainingRequest([]))

    profile = finished.args[0]
    assert profile.name == "My Voice"
    assert threads and threads[0] is not threading.main_thread()
    assert not controller.isBusy()
    assert all(kind == trainingJob for kind, _percent, _message in progress)


def testAFailureArrivesAsTitleAndWholeMessage(qtbot, controller, makeTake, fakeEngine):
    with qtbot.waitSignal(controller.jobFailed, timeout=10000) as failed:
        controller.startTraining(trainingRequest([]))

    kind, title, message = failed.args
    assert (kind, title) == (trainingJob, "Training Failed")
    assert "Select at least one recording" in message
    assert not controller.isBusy()


def testCancelStopsTheJobAndSaysSo(qtbot, controller, makeTake, fakeEngine):
    fakeEngine.duringBuild = controller.cancel

    with qtbot.waitSignal(controller.jobCancelled, timeout=10000) as cancelled:
        controller.startTraining(trainingRequest([makeTake("one", 2.0)]))

    assert cancelled.args == [trainingJob]


def testSpeakingReturnsThePathOfTheSample(qtbot, controller, makeTake, tmp_path):
    with qtbot.waitSignal(controller.trainingFinished, timeout=10000) as finished:
        controller.startTraining(trainingRequest([makeTake("one", 2.0)]))
    output = tmp_path / "out.wav"

    with qtbot.waitSignal(controller.synthesisFinished, timeout=10000) as spoken:
        controller.startSynthesis(
            SynthesisRequest(finished.args[0], "Hello", "en", "cpu", output)
        )

    assert spoken.args == [str(output)]
    assert output.exists()


def testAMissingPackageIsNamedWithTheCommandThatInstallsIt():
    message = describeFailure(ModuleNotFoundError("No module named 'pypinyin'", name="pypinyin"))

    assert "pip install pypinyin" in message


def testOutOfMemoryGetsAdviceInsteadOfATraceback():
    assert "choose the CPU" in describeFailure(RuntimeError("CUDA out of memory. Tried..."))
    assert "log file" in describeFailure(RuntimeError("something else"))
    assert synthesisJob != trainingJob
