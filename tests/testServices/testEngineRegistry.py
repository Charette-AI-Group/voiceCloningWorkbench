"""The order the models install in."""

from __future__ import annotations

import pytest

from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine


def installedOnly(monkeypatch, *engineIds: str, torch: bool = True) -> None:
    """These models are installed here and the others are not, whatever this machine has."""

    def missingModules(self) -> list[str]:
        missing = [] if self.info.engineId in engineIds else ["someModule"]
        return missing if torch else ["torch", *missing]

    monkeypatch.setattr(VoiceEngine, "missingModules", missingModules)


def firstFor(engineId: str) -> str | None:
    first = engineRegistry.installFirst(engineRegistry.engineById(engineId))
    return first.info.engineId if first else None


def testTheModelsAreListedInTheOrderTheyWereTestedInstalling() -> None:
    ids = [engine.info.engineId for engine in engineRegistry.allEngines()]

    assert ids == ["chatterbox-multilingual", "xtts-v2", "f5-tts", "f5-tts-quebec"]
    assert engineRegistry.defaultEngineId == ids[0]


@pytest.mark.parametrize(
    ("installed", "expected"),
    [
        ((), {"chatterbox-multilingual": None, "xtts-v2": "chatterbox-multilingual",
              "f5-tts": "chatterbox-multilingual", "f5-tts-quebec": "chatterbox-multilingual"}),
        (("chatterbox-multilingual",), {"xtts-v2": None, "f5-tts": "xtts-v2",
                                        "f5-tts-quebec": "xtts-v2"}),
        (("chatterbox-multilingual", "xtts-v2"), {"f5-tts": None, "f5-tts-quebec": None}),
    ],
)
def testEachModelWaitsForTheOnesAboveIt(monkeypatch, installed, expected) -> None:
    installedOnly(monkeypatch, *installed)

    assert {engineId: firstFor(engineId) for engineId in expected} == expected


def testF5TtsV1AndQuebecAreOneInstall(monkeypatch) -> None:
    """Québec does not wait for F5-TTS v1: installing either installs both."""
    installedOnly(monkeypatch, "chatterbox-multilingual", "xtts-v2")

    assert firstFor("f5-tts-quebec") is None


def testAnEnvironmentInstalledInAnotherOrderStillOffersWhatIsMissing(monkeypatch) -> None:
    """Models installed before the order existed: the first one missing is next."""
    installedOnly(monkeypatch, "xtts-v2", "f5-tts", "f5-tts-quebec")

    assert firstFor("chatterbox-multilingual") is None


def testPyTorchIsNotAModelToWaitFor(monkeypatch) -> None:
    """Without PyTorch every model reports torch missing; that is installed by hand."""
    installedOnly(monkeypatch, "chatterbox-multilingual", torch=False)

    assert firstFor("xtts-v2") is None
