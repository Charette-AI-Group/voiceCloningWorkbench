"""The folders the app keeps its files in, and moving them when the user picks new ones.

There are five: the user's original voices (the takes they record), the
voices cloned from them, the samples the app speaks, the favourites the user
keeps of them, and the AI models the libraries download.
Each defaults to a subfolder of Documents\\Voice Cloning Workbench and can be
changed under Options > File Locations.

A change applies at the next start, and so does moving the old folder's
contents. By then nothing is holding a file open. A loaded model in
particular keeps its files locked on Windows, and Hugging Face reads its
download folder only once, when it is first imported.
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import MutableMapping
from dataclasses import dataclass, field
from pathlib import Path

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import settingsService
from voiceCloningWorkBench.services.translationService import tr, trNoop

logger = logging.getLogger(__name__)

recordingsKind = "recordings"
voicesKind = "voices"
samplesKind = "samples"
favoritesKind = "favorites"
modelsKind = "models"
folderKinds = (recordingsKind, voicesKind, samplesKind, favoritesKind, modelsKind)
# The subfolder of appConfig.dataRootDir each kind defaults to. Not translated:
# switching the interface language must not move anyone's files.
folderNames = {
    recordingsKind: "Original Voices",
    voicesKind: "Cloned Voices",
    samplesKind: "Generated Samples",
    favoritesKind: "Favorite Samples",
    modelsKind: "Models",
}
# Default subfolders that have since been renamed, under their old names.
formerFolderNames = {
    recordingsKind: ("Recordings",),
    voicesKind: ("Voices",),
    samplesKind: ("Samples",),
}
# The appConfig attribute each kind is read from by the rest of the app.
configNames = {
    recordingsKind: "recordingsDir",
    voicesKind: "voicesDir",
    samplesKind: "samplesDir",
    favoritesKind: "favoritesDir",
    modelsKind: "modelsDir",
}
# What each folder holds, as it reads inside a sentence.
kindNames = {
    recordingsKind: trNoop("original voices"),
    voicesKind: trNoop("cloned voices"),
    samplesKind: trNoop("generated samples"),
    favoritesKind: trNoop("favorite samples"),
    modelsKind: trNoop("models"),
}
# Kinds that used to live in appConfig.legacyWorkspaceDir, under these names.
legacyKinds = (recordingsKind, voicesKind, samplesKind)
# Hugging Face downloads here; every model library this app uses goes through it.
modelsVariable = "HF_HUB_CACHE"


@dataclass(frozen=True)
class FolderMove:
    kind: str
    source: Path
    target: Path


@dataclass
class MoveResult:
    move: FolderMove
    moved: int = 0
    # Names that were not moved: the target already had something by that name.
    leftBehind: list[str] = field(default_factory=list)
    # Set when the target could not be created, so nothing moved at all.
    error: str | None = None


@dataclass(frozen=True)
class FolderChange:
    """What choosing `chosen` for `kind` would do, worked out before asking anything."""

    kind: str
    chosen: Path
    inUse: Path
    # Why it cannot be used, in words for the status bar.
    problem: str | None = None
    # Already the folder chosen for next time: nothing to do.
    unchanged: bool = False
    # Things in the folder in use, which the user may want moved.
    movableItems: int = 0


def settingKey(kind: str) -> str:
    return f"folders/{kind}"


def pendingKey(kind: str) -> str:
    return f"folderMoves/{kind}"


def defaultFolder(kind: str) -> Path:
    return appConfig.dataRootDir / folderNames[kind]


def savedPath(key: str) -> Path | None:
    value = settingsService.openSettings().value(key)
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    # Hand-edited to something relative would land wherever the app was started.
    return path if path.is_absolute() else None


def savedFolder(kind: str) -> Path | None:
    return savedPath(settingKey(kind))


def loadFolder(kind: str) -> Path:
    """The folder chosen for this kind: the one the app uses from its next start."""
    return savedFolder(kind) or defaultFolder(kind)


def folderInUse(kind: str) -> Path:
    """The folder the app is using this session."""
    return getattr(appConfig, configNames[kind])


def describeKind(kind: str) -> str:
    return tr(kindNames[kind])


def normalized(path: Path) -> Path:
    return Path(os.path.normcase(os.path.abspath(path)))


def sameOrInside(path: Path, folder: Path) -> bool:
    path, folder = normalized(path), normalized(folder)
    return path == folder or folder in path.parents


def itemCount(folder: Path) -> int:
    try:
        return sum(1 for _entry in folder.iterdir())
    except OSError:
        return 0


def planFolderChange(kind: str, chosen: Path) -> FolderChange:
    """Check a folder the user picked; nothing is saved here."""
    inUse = folderInUse(kind)
    for other in folderKinds:
        if other == kind:
            continue
        for otherFolder in {folderInUse(other), loadFolder(other)}:
            if sameOrInside(chosen, otherFolder) or sameOrInside(otherFolder, chosen):
                problem = tr(
                    "{folder} overlaps the folder for {other}, {otherFolder}. Choose a folder "
                    "of its own for {kind}."
                ).format(
                    folder=chosen,
                    other=describeKind(other),
                    otherFolder=otherFolder,
                    kind=describeKind(kind),
                )
                return FolderChange(kind, chosen, inUse, problem=problem)
    if sameOrInside(chosen, inUse) and normalized(chosen) != normalized(inUse):
        problem = tr(
            "{folder} is inside the folder for {kind} now, {current}. Choose a folder outside it."
        ).format(folder=chosen, kind=describeKind(kind), current=inUse)
        return FolderChange(kind, chosen, inUse, problem=problem)
    if normalized(chosen) == normalized(loadFolder(kind)):
        return FolderChange(kind, chosen, inUse, unchanged=True)
    movable = 0 if normalized(chosen) == normalized(inUse) else itemCount(inUse)
    return FolderChange(kind, chosen, inUse, movableItems=movable)


def chooseFolder(kind: str, folder: Path, moveFrom: Path | None) -> None:
    """Use `folder` from the next start, and move `moveFrom`'s contents there first."""
    settingsService.writeValue(settingKey(kind), str(folder))
    if moveFrom is None or normalized(moveFrom) == normalized(folder):
        settingsService.removeValue(pendingKey(kind))
    else:
        settingsService.writeValue(pendingKey(kind), str(moveFrom))


def followRenamedDefaults() -> None:
    """Carry a default folder the app has since renamed over to its new name.

    Only where it is still the one in use: a folder the user chose stays
    theirs. Whatever is in it moves with the other startup moves; an empty
    one, which the app made, is tidied away.
    """
    for kind, oldNames in formerFolderNames.items():
        for oldName in oldNames:
            old = appConfig.dataRootDir / oldName
            saved = savedFolder(kind)
            if saved is not None and normalized(saved) != normalized(old):
                continue
            if itemCount(old):
                chooseFolder(kind, defaultFolder(kind), moveFrom=old)
                continue
            if saved is not None:
                chooseFolder(kind, defaultFolder(kind), moveFrom=None)
            try:
                old.rmdir()
            except OSError:
                pass  # Not there, which is usual, or not empty after all.


def startupMoves() -> list[FolderMove]:
    """What to move before the window opens: chosen moves, and the pre-Documents workspace."""
    moves: list[FolderMove] = []
    for kind in folderKinds:
        source = savedPath(pendingKey(kind))
        target = loadFolder(kind)
        if source is None and savedFolder(kind) is None and kind in legacyKinds:
            # The first start since the folders moved to Documents.
            legacy = appConfig.legacyWorkspaceDir / kind
            if itemCount(legacy) and not itemCount(target):
                source = legacy
        if source is not None and normalized(source) != normalized(target) and itemCount(source):
            moves.append(FolderMove(kind, source, target))
    return moves


def moveContents(move: FolderMove) -> MoveResult:
    """Move everything in move.source into move.target, never over something already there."""
    result = MoveResult(move)
    try:
        move.target.mkdir(parents=True, exist_ok=True)
        entries = sorted(move.source.iterdir())
    except OSError as exc:
        logger.error("Could not move %s to %s: %s", move.source, move.target, exc)
        result.error = str(exc)
        return result
    for entry in entries:
        destination = move.target / entry.name
        if destination.exists():
            result.leftBehind.append(entry.name)
            continue
        try:
            # A rename when both are on one drive, however large the files.
            shutil.move(str(entry), str(destination))
            result.moved += 1
        except OSError as exc:
            logger.error("Could not move %s to %s: %s", entry, destination, exc)
            result.leftBehind.append(entry.name)
    if not result.leftBehind:
        try:
            move.source.rmdir()
        except OSError:
            pass  # Not empty after all, or in use; an empty folder left behind is harmless.
    logger.info("Moved %d items from %s to %s", result.moved, move.source, move.target)
    return result


def appFolder() -> Path:
    """Documents\\Voice Cloning Workbench, created if need be. Raises OSError if it cannot be."""
    folder = appConfig.dataRootDir
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def keepFolder(kind: str, folder: Path) -> None:
    """Go on using `folder`, after a move into the chosen one failed outright."""
    settingsService.writeValue(settingKey(kind), str(folder))


def applyFolders(environ: MutableMapping[str, str] = os.environ) -> list[tuple[str, Path, str]]:
    """Point the app at the chosen folders for this session, creating them.

    Returns (kind, folder, reason) for each folder that could not be used, such
    as one on a drive that is no longer connected. The default is used for
    that kind this session, and the choice is kept for when the drive is back.
    """
    unavailable: list[tuple[str, Path, str]] = []
    for kind in folderKinds:
        settingsService.removeValue(pendingKey(kind))
        folder = loadFolder(kind)
        if savedFolder(kind) is None:
            # Pinned, so a Documents folder moved later (to OneDrive, say) does
            # not quietly leave everything behind.
            settingsService.writeValue(settingKey(kind), str(folder))
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.error("Cannot use the %s folder %s: %s", kind, folder, exc)
            unavailable.append((kind, folder, str(exc)))
            folder = defaultFolder(kind)
            folder.mkdir(parents=True, exist_ok=True)
        setattr(appConfig, configNames[kind], folder)
    environ[modelsVariable] = str(appConfig.modelsDir)
    return unavailable
