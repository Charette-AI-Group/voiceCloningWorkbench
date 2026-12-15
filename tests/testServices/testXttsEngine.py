"""Tests for the XTTS-v2 adapter that need no model download."""

from __future__ import annotations

import importlib.metadata

import pytest

from voiceCloningWorkBench.services.cloning.voiceCloningService import readinessProblem
from voiceCloningWorkBench.services.engines.voiceEngine import installedVersion
from voiceCloningWorkBench.services.engines.xttsEngine import (
    XttsEngine,
    conditioningSampleRate,
    loadTake,
    xttsInfo,
)


def testTorchcodecCountsAsPartOfTheInstall() -> None:
    """Regression: coqui-tts refuses to import without torchcodec on PyTorch 2.9+.

    It was missing from the list, so the Train tab said "Ready to train" and the
    job then failed inside the model library instead.
    """
    assert "torchcodec" in xttsInfo.modules
    assert "[codec]" in xttsInfo.installCommand


def testSixCountsAsPartOfTheInstall() -> None:
    """Regression: coqui-tts 0.28 imports six without declaring it."""
    assert "six" in xttsInfo.modules
    assert " six " in xttsInfo.installCommand


@pytest.mark.parametrize(
    ("version", "broken"),
    [("5.20.2", False), ("5.18.0", False), ("5.21.0", True), ("5.27.1", True), ("6.0.0rc1", True)],
)
def testTransformersTooNewIsCaughtBeforeTraining(monkeypatch, version, broken) -> None:
    """Regression: transformers 5.27 made speaking crash on 'get_seq_length'."""
    monkeypatch.setattr("importlib.metadata.version", lambda name: version)

    problem = XttsEngine().setupProblem()

    if broken:
        assert f"transformers {version.split('rc')[0]}" in problem
        assert 'pip install "transformers>=5.18,<5.21"' in problem
        assert "Install Model" in problem
    else:
        assert problem is None


@pytest.mark.parametrize("version", ["5.2.0", "5.17.9", "4.57.1"])
def testTransformersTooOldIsCaughtToo(monkeypatch, version) -> None:
    """Installing Chatterbox brings 5.2.0, and pip only warns about it."""
    monkeypatch.setattr("importlib.metadata.version", lambda name: version)

    problem = XttsEngine().setupProblem()

    assert f"set up for transformers 5.18 to 5.20, but this environment has {version}" in (
        problem
    )
    assert "Press Install Model on the Choose Model tab" in problem
    assert 'pip install "transformers>=5.18,<5.21"' in problem


def testNoTransformersAtAllIsLeftToTheMissingModuleCheck(monkeypatch) -> None:
    def absent(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr("importlib.metadata.version", absent)

    assert XttsEngine().setupProblem() is None


def testAnIncompatibleLibraryKeepsTheModelFromRunning(monkeypatch) -> None:
    engine = XttsEngine()
    monkeypatch.setattr(engine, "missingModules", lambda: [])
    monkeypatch.setattr(engine, "setupProblem", lambda: "Fix transformers.")

    assert readinessProblem(engine, licenseAccepted=True) == "Fix transformers."


def testVersionsAreReadAsNumbers(monkeypatch) -> None:
    monkeypatch.setattr("importlib.metadata.version", lambda name: "2.15.0+cu132")
    assert installedVersion("torch") == (2, 15, 0)


def testTakesAreReadWithoutTorchaudioLoad(makeTake, monkeypatch) -> None:
    """Regression: torchaudio.load needs torchcodec plus FFmpeg's DLLs to read a WAV."""
    torchaudio = pytest.importorskip("torchaudio")

    def refuse(*args, **kwargs):
        raise AssertionError("torchaudio.load must not be used")

    monkeypatch.setattr(torchaudio, "load", refuse)
    take = makeTake("take", 2.0, rate=24000)

    audio = loadTake(take.path)

    assert tuple(audio.shape) == (1, 2 * conditioningSampleRate)
    assert float(audio.abs().max()) == pytest.approx(0.5, abs=0.01)
