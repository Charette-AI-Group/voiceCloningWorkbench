"""Tests for training and speaking, with a fake engine standing in for the model."""

from __future__ import annotations

from dataclasses import replace

import pytest

from voiceCloningWorkBench.models.voiceProfile import SynthesisRequest, TrainingRequest
from voiceCloningWorkBench.services.cloning.jobContext import JobCancelledError, JobContext
from voiceCloningWorkBench.services.cloning.voiceCloningService import (
    EngineNotReadyError,
    VoiceCloningService,
    readinessProblem,
    referenceFileName,
    trainingProblem,
)
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.services.engines import engineRegistry, installService
from voiceCloningWorkBench.services.engines.xttsEngine import xttsInfo


def makeService(tmp_path, *engines):
    byId = {engine.info.engineId: engine for engine in engines}
    return VoiceCloningService(VoiceLibrary(tmp_path / "voices"), byId.__getitem__)


def makeRequest(recordings, engineId="fake", **changes) -> TrainingRequest:
    values = {
        "voiceName": "My Voice",
        "engineId": engineId,
        "device": "cuda:0",
        "language": "en",
        "recordings": tuple(recordings),
    }
    values.update(changes)
    return TrainingRequest(**values)


def testTrainingProblemsAreWordedForTheUser(fakeEngine, makeTake) -> None:
    take = makeTake("take", 0.5)
    info = fakeEngine.info

    assert "name" in trainingProblem(makeRequest([take], voiceName="  "), info)
    assert "Select at least one" in trainingProblem(makeRequest([]), info)
    assert "at least 1 seconds" in trainingProblem(makeRequest([take]), info)
    assert "language" in trainingProblem(makeRequest([makeTake("b", 2)], language="xx"), info)
    assert trainingProblem(makeRequest([makeTake("c", 2)]), info) is None


def testTrainingSavesAVoiceTheLibraryCanList(tmp_path, fakeEngine, makeTake) -> None:
    takes = [makeTake("one", 1.0), makeTake("two", 1.5)]
    service = makeService(tmp_path, fakeEngine)
    messages: list[tuple[str, int]] = []

    profile = service.train(
        makeRequest(takes), JobContext(lambda m, p: messages.append((m, p)))
    )

    assert fakeEngine.loads == ["cuda:0"]
    assert fakeEngine.builtFrom == [take.path for take in takes]
    assert (profile.folder / referenceFileName).exists()
    assert (profile.folder / "fake.bin").exists()
    assert profile.referenceSeconds == pytest.approx(2.8, abs=0.1)
    assert profile.sourceRecordings == ["one", "two"]
    assert service.library.listVoices() == [profile]
    assert messages[-1][1] == 100


def testAFailedTrainingLeavesNoHalfVoiceBehind(tmp_path, fakeEngine, makeTake) -> None:
    fakeEngine.failWith = RuntimeError("model exploded")
    service = makeService(tmp_path, fakeEngine)

    with pytest.raises(RuntimeError):
        service.train(makeRequest([makeTake("one", 2.0)]), JobContext())

    assert service.library.listVoices() == []
    assert list((tmp_path / "voices").iterdir()) == []


def testCancellingStopsAtTheNextCheckpoint(tmp_path, fakeEngine, makeTake) -> None:
    service = makeService(tmp_path, fakeEngine)
    context = JobContext()
    fakeEngine.duringBuild = context.cancelEvent.set

    with pytest.raises(JobCancelledError):
        service.train(makeRequest([makeTake("one", 2.0)]), context)

    assert service.library.listVoices() == []


def testSpeakingWritesTheSampleWithTheLoadedModel(tmp_path, fakeEngine, makeTake) -> None:
    service = makeService(tmp_path, fakeEngine)
    profile = service.train(makeRequest([makeTake("one", 2.0)]), JobContext())
    output = tmp_path / "samples" / "out.wav"

    result = service.synthesize(
        SynthesisRequest(profile, "  Bonjour  ", "fr", "cuda:0", output), JobContext()
    )

    assert result == output and output.exists()
    assert fakeEngine.spoken == [("Bonjour", "fr")]
    # Loaded once for training and reused for speaking.
    assert fakeEngine.loads == ["cuda:0"]


def testEmptyTextIsRefused(tmp_path, fakeEngine, makeTake) -> None:
    service = makeService(tmp_path, fakeEngine)
    profile = service.train(makeRequest([makeTake("one", 2.0)]), JobContext())

    with pytest.raises(ValueError, match="Type something"):
        service.synthesize(
            SynthesisRequest(profile, "   ", "en", "cpu", tmp_path / "o.wav"), JobContext()
        )


def testSwitchingModelsFreesTheOneBefore(tmp_path, fakeEngine, makeTake) -> None:
    other = type(fakeEngine)()
    other.info = replace(fakeEngine.info, engineId="other")
    service = makeService(tmp_path, fakeEngine, other)
    take = makeTake("one", 2.0)

    service.train(makeRequest([take]), JobContext())
    service.train(makeRequest([take], engineId="other"), JobContext())

    assert fakeEngine.releases == 1
    assert service.activeEngine is other


def testAModelThatIsNotInstalledSaysHowToInstallIt(tmp_path, fakeEngine, makeTake) -> None:
    fakeEngine.info = replace(fakeEngine.info, modules=("noSuchModuleAnywhere",))
    service = makeService(tmp_path, fakeEngine)

    with pytest.raises(EngineNotReadyError, match="pip install fake-engine"):
        service.train(makeRequest([makeTake("one", 2.0)]), JobContext())


def testALicensedModelWaitsForTheAgreement(fakeEngine) -> None:
    fakeEngine.info = replace(fakeEngine.info, requiresLicenseAgreement=True)

    assert "tick the agreement" in readinessProblem(fakeEngine, licenseAccepted=False)
    assert readinessProblem(fakeEngine, licenseAccepted=True) is None


def testEveryRealModelNeedsTorchAndAgreesWithItself() -> None:
    engines = engineRegistry.allEngines()
    ids = [engine.info.engineId for engine in engines]

    assert len(set(ids)) == len(ids)
    assert engineRegistry.defaultEngineId in ids
    assert engineRegistry.engineById("xtts-v2").info is xttsInfo
    for engine in engines:
        info = engine.info
        assert "torch" in info.modules
        assert info.defaultLanguage in dict(info.languages)
        assert info.minSeconds <= info.recommendedSeconds
        steps = installService.installSteps(info.installCommand)
        assert all(step.startswith("pip install ") for step in steps)
        # Exact versions: a range would bring whatever is newest on the day of the
        # install, untested with the other models.
        assert "==" in steps[0], info.engineId
