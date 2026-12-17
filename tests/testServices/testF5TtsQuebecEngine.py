"""Tests for the Québec French F5-TTS model that need no download."""

from __future__ import annotations

import re
import sys
import types
from pathlib import Path

from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.engines.f5TtsEngine import f5TtsInfo
from voiceCloningWorkBench.services.engines.f5TtsQuebecEngine import (
    F5TtsQuebecEngine,
    f5TtsQuebecInfo,
    quebecRepo,
    quebecRevision,
)


def fakeLibraries(monkeypatch, tmp_path: Path) -> tuple[list[tuple], list[dict]]:
    """Stand-ins for f5_tts and huggingface_hub that record what they are asked for."""
    downloads: list[tuple] = []
    models: list[dict] = []

    def hfHubDownload(repoId: str, filename: str, revision: str | None = None) -> str:
        downloads.append((repoId, filename, revision))
        return str(tmp_path / filename)

    class F5TTS:
        def __init__(self, **kwargs) -> None:
            models.append(kwargs)

    hub = types.ModuleType("huggingface_hub")
    hub.hf_hub_download = hfHubDownload
    api = types.ModuleType("f5_tts.api")
    api.F5TTS = F5TTS
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    monkeypatch.setitem(sys.modules, "f5_tts", types.ModuleType("f5_tts"))
    monkeypatch.setitem(sys.modules, "f5_tts.api", api)
    return downloads, models


def testOnlyTheTwoFilesSpeakingNeedsAreDownloaded(monkeypatch, tmp_path) -> None:
    """The repository also holds over 16 GB of training checkpoints and data."""
    downloads, models = fakeLibraries(monkeypatch, tmp_path)

    F5TtsQuebecEngine().loadModel("cuda:0", JobContext())

    assert downloads == [
        (quebecRepo, "model_quebec_v1.safetensors", quebecRevision),
        (quebecRepo, "vocab.txt", quebecRevision),
    ]
    assert models == [
        {
            "model": "F5TTS_Base",
            "ckpt_file": str(tmp_path / "model_quebec_v1.safetensors"),
            "vocab_file": str(tmp_path / "vocab.txt"),
            "device": "cuda:0",
        }
    ]


def testTheDownloadIsPinnedToOneCommit() -> None:
    """A branch name would load whatever the repository holds that day."""
    assert re.fullmatch(r"[0-9a-f]{40}", quebecRevision)


def testItSpeaksFrenchOnly() -> None:
    assert dict(f5TtsQuebecInfo.languages) == {"fr": "French"}
    assert f5TtsQuebecInfo.defaultLanguage == "fr"


def testItIsInstalledAndRecordedForLikeF5Tts() -> None:
    """Same library, same clip: installing either model installs both."""
    for field in ("modules", "installCommand", "minSeconds", "recommendedSeconds"):
        assert getattr(f5TtsQuebecInfo, field) == getattr(f5TtsInfo, field)
    assert f5TtsQuebecInfo.engineId != f5TtsInfo.engineId


def testItIsListedAfterF5Tts() -> None:
    ids = [engine.info.engineId for engine in engineRegistry.allEngines()]

    assert ids.index("f5-tts-quebec") == ids.index("f5-tts") + 1
    assert engineRegistry.infoFor("f5-tts-quebec") is f5TtsQuebecInfo
