"""Whether a model's downloads are already in the Models folder.

Every model library the app uses downloads through Hugging Face's hub cache,
which folderService points at the Models folder (HF_HUB_CACHE). A finished
file appears under models--{owner}--{name}/snapshots/{commit}/; one still
downloading stays in blobs/ until it is complete, so it does not count. This
only looks at the disk: it is cheap enough for the GUI thread and works offline.
"""

from __future__ import annotations

from pathlib import Path

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.engineInfo import EngineInfo, ModelFile


def repoFolder(modelsDir: Path, repoId: str) -> Path:
    return modelsDir / ("models--" + repoId.replace("/", "--"))


def isCached(file: ModelFile, modelsDir: Path) -> bool:
    snapshots = repoFolder(modelsDir, file.repoId) / "snapshots"
    if file.revision:
        return (snapshots / file.revision / file.filename).is_file()
    return any((snapshot / file.filename).is_file() for snapshot in snapshots.glob("*"))


def isDownloaded(info: EngineInfo, modelsDir: Path | None = None) -> bool:
    """True when everything the model downloads is there, so loading it downloads nothing.

    A model that does not list its downloads counts as not downloaded: better to
    warn of a download that does not come than to leave one unannounced.
    """
    if not info.downloads:
        return False
    folder = appConfig.modelsDir if modelsDir is None else modelsDir
    try:
        return all(isCached(file, folder) for file in info.downloads)
    except OSError:
        return False
