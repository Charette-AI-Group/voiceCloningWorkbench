"""Tests for telling whether a model's downloads are already in the Models folder."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from conftest import FakeEngine

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.engineInfo import EngineInfo, ModelFile
from voiceCloningWorkBench.services.engines import engineRegistry, modelCache
from voiceCloningWorkBench.services.engines.f5TtsQuebecEngine import quebecRepo, quebecRevision

commit = "0123456789abcdef0123456789abcdef01234567"


def cache(file: ModelFile, modelsDir: Path, snapshot: str = commit) -> Path:
    """Put a file where Hugging Face's hub cache keeps a finished download."""
    path = modelCache.repoFolder(modelsDir, file.repoId) / "snapshots" / snapshot / file.filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"weights")
    return path


def withDownloads(*files: ModelFile) -> EngineInfo:
    return replace(FakeEngine.info, downloads=files)


weights = ModelFile("owner/model", "weights/model.safetensors")
config = ModelFile("owner/model", "config.json")


def testAModelWhoseFilesAreAllThereIsDownloaded(tmp_path) -> None:
    cache(weights, tmp_path)
    cache(config, tmp_path, snapshot="fedcba9876543210fedcba9876543210fedcba98")

    assert modelCache.isDownloaded(withDownloads(weights, config), tmp_path)


def testOneMissingFileMeansADownloadIsStillToCome(tmp_path) -> None:
    cache(weights, tmp_path)

    assert not modelCache.isDownloaded(withDownloads(weights, config), tmp_path)


def testAFileStillDownloadingDoesNotCount(tmp_path) -> None:
    blobs = modelCache.repoFolder(tmp_path, weights.repoId) / "blobs"
    blobs.mkdir(parents=True)
    (blobs / "9f86d081884c7d65.incomplete").write_bytes(b"wei")

    assert not modelCache.isDownloaded(withDownloads(weights), tmp_path)


def testAPinnedFileCountsOnlyAtItsOwnCommit(tmp_path) -> None:
    pinned = ModelFile("owner/model", "model.safetensors", revision=commit)
    cache(pinned, tmp_path, snapshot="fedcba9876543210fedcba9876543210fedcba98")

    assert not modelCache.isDownloaded(withDownloads(pinned), tmp_path)
    cache(pinned, tmp_path)
    assert modelCache.isDownloaded(withDownloads(pinned), tmp_path)


def testAModelThatListsNoDownloadsIsNeverCountedAsDownloaded(tmp_path) -> None:
    assert not modelCache.isDownloaded(withDownloads(), tmp_path)


def testEveryRealModelListsWhatItDownloads() -> None:
    for engine in engineRegistry.allEngines():
        assert engine.info.downloads, engine.info.engineId
    quebec = engineRegistry.engineById("f5-tts-quebec").info.downloads
    assert {file.revision for file in quebec if file.repoId == quebecRepo} == {quebecRevision}


def testTheLoadingMessageMentionsTheDownloadOnlyWhileOneIsToCome() -> None:
    """Regression: it said the model downloads on first use every time it loaded."""
    engine = FakeEngine()
    engine.info = withDownloads(weights)

    assert "Nothing to download." in engine.loadingMessage("cuda:0")
    cache(weights, appConfig.modelsDir)
    assert engine.loadingMessage("cuda:0") == "Loading Fake Engine on cuda:0..."
