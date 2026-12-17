"""Tests for the app's folders: defaults, choices, moves and the models download folder."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import shippedPaths
from PySide6.QtCore import QStandardPaths

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import folderService, settingsService
from voiceCloningWorkBench.services.folderService import FolderMove, folderKinds


def fill(folder: Path, *names: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_text(name, encoding="utf-8")
    return folder


def testEachFolderDefaultsToItsOwnSubfolderOfTheAppsDocumentsFolder() -> None:
    names = [folderService.defaultFolder(kind).name for kind in folderKinds]

    assert names == [
        "Original Voices",
        "Cloned Voices",
        "Generated Samples",
        "Favorite Samples",
        "Models",
    ]
    for kind in folderKinds:
        assert folderService.defaultFolder(kind).parent == appConfig.dataRootDir


def testTheRealDefaultIsTheAppsFolderInDocuments() -> None:
    """As shipped: the test isolation points these at a test folder everywhere else."""
    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    shipped = shippedPaths

    assert shipped["documentsDir"] == Path(documents)
    assert shipped["dataRootDir"] == shipped["documentsDir"] / "Voice Cloning Workbench"
    assert shipped["modelsDir"] == shipped["dataRootDir"] / "Models"
    assert shipped["settingsFile"].parent == shipped["appDataDir"]  # settings stay in AppData


def testStartingUpCreatesThePinsAndUsesTheFolders(tmp_path) -> None:
    environ: dict[str, str] = {}

    assert folderService.applyFolders(environ) == []

    for kind in folderKinds:
        folder = folderService.defaultFolder(kind)
        assert folder.is_dir()
        assert folderService.folderInUse(kind) == folder
        # Pinned, so a Documents folder that moves later does not take them along.
        assert folderService.savedFolder(kind) == folder
    assert environ["HF_HUB_CACHE"] == str(folderService.defaultFolder("models"))


def testAChosenFolderWinsOverTheDefault(tmp_path) -> None:
    chosen = tmp_path / "D" / "My Takes"
    settingsService.writeValue("folders/recordings", str(chosen))

    folderService.applyFolders({})

    assert appConfig.recordingsDir == chosen
    assert chosen.is_dir()


@pytest.mark.parametrize("value", ["", "relative/folder"])
def testAHandEditedFolderThatIsNotAPathIsIgnored(value: str) -> None:
    settingsService.writeValue("folders/voices", value)

    assert folderService.loadFolder("voices") == folderService.defaultFolder("voices")


def testAFolderThatCannotBeCreatedFallsBackToTheDefaultForTheSession(tmp_path) -> None:
    """Such as one on a drive that is not connected; the choice is kept for later."""
    blocked = fill(tmp_path, "aFile.txt") / "aFile.txt" / "Models"
    settingsService.writeValue("folders/models", str(blocked))
    environ: dict[str, str] = {}

    unavailable = folderService.applyFolders(environ)

    assert [(kind, folder) for kind, folder, _reason in unavailable] == [("models", blocked)]
    assert appConfig.modelsDir == folderService.defaultFolder("models")
    assert environ["HF_HUB_CACHE"] == str(appConfig.modelsDir)
    assert folderService.savedFolder("models") == blocked


def testTheAppFolderIsCreatedToBeOpened() -> None:
    assert not appConfig.dataRootDir.exists()

    assert folderService.appFolder() == appConfig.dataRootDir
    assert appConfig.dataRootDir.is_dir()


def testAnAppFolderThatCannotBeCreatedSaysWhy(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(appConfig, "dataRootDir", fill(tmp_path, "aFile.txt") / "aFile.txt" / "App")

    with pytest.raises(OSError):
        folderService.appFolder()


def testTheFirstStartMovesTheOldWorkspaceIntoDocuments() -> None:
    fill(appConfig.legacyWorkspaceDir / "recordings", "take-1.wav")

    moves = folderService.startupMoves()

    assert moves == [
        FolderMove(
            "recordings",
            appConfig.legacyWorkspaceDir / "recordings",
            folderService.defaultFolder("recordings"),
        )
    ]


def testTheOldWorkspaceIsLeftAloneOnceFoldersHaveBeenChosen() -> None:
    fill(appConfig.legacyWorkspaceDir / "recordings", "take-1.wav")
    folderService.applyFolders({})

    assert folderService.startupMoves() == []


def testAChosenMoveIsCarriedOutAtTheNextStartThenForgotten(tmp_path) -> None:
    old = fill(tmp_path / "old", "take-1.wav")
    new = tmp_path / "new"
    folderService.chooseFolder("recordings", new, moveFrom=old)

    moves = folderService.startupMoves()
    assert moves == [FolderMove("recordings", old, new)]
    result = folderService.moveContents(moves[0])
    folderService.applyFolders({})

    assert result.moved == 1
    assert (new / "take-1.wav").exists()
    assert not old.exists()  # emptied, so tidied away
    assert folderService.startupMoves() == []


def testChoosingNotToMoveLeavesTheOldContentsWhereTheyAre(tmp_path) -> None:
    old = fill(tmp_path / "old", "take-1.wav")
    folderService.chooseFolder("recordings", tmp_path / "new", moveFrom=old)
    folderService.chooseFolder("recordings", tmp_path / "newer", moveFrom=None)

    assert folderService.startupMoves() == []
    assert folderService.loadFolder("recordings") == tmp_path / "newer"


def testAMoveNeverOverwritesWhatIsAlreadyThere(tmp_path) -> None:
    old = fill(tmp_path / "old", "same.wav", "only-old.wav")
    new = fill(tmp_path / "new", "same.wav")
    (new / "same.wav").write_text("keep me", encoding="utf-8")

    result = folderService.moveContents(FolderMove("recordings", old, new))

    assert result.moved == 1
    assert result.leftBehind == ["same.wav"]
    assert (new / "same.wav").read_text(encoding="utf-8") == "keep me"
    assert (old / "same.wav").exists()


def testAMoveIntoAFolderThatCannotBeCreatedMovesNothing(tmp_path) -> None:
    old = fill(tmp_path / "old", "take.wav")
    blocked = fill(tmp_path, "aFile.txt") / "aFile.txt" / "new"

    result = folderService.moveContents(FolderMove("recordings", old, blocked))

    assert result.error
    assert result.moved == 0
    assert (old / "take.wav").exists()


def testWholeModelFoldersMove(tmp_path) -> None:
    """A Hugging Face download is a folder of folders; it moves as one piece."""
    old = tmp_path / "hub"
    fill(old / "models--tts-hub--XTTS-v2" / "snapshots" / "abc", "model.pth")

    result = folderService.moveContents(FolderMove("models", old, tmp_path / "Models"))

    assert result.moved == 1
    moved = tmp_path / "Models" / "models--tts-hub--XTTS-v2" / "snapshots" / "abc"
    assert (moved / "model.pth").exists()


# Default folders renamed since: kind, old name, and something that was in it.
renamedFolders = [
    pytest.param("recordings", "Recordings", "take-1.wav", id="Recordings to Original"),
    pytest.param("voices", "Voices", "ma-voix", id="Voices to Cloned Voices"),
    pytest.param("samples", "Samples", "ma-voix-20261216-105322.wav", id="Samples to Generated"),
]


def oldFolder(oldName: str, *names: str) -> Path:
    """A default folder under the name it had before it was renamed."""
    old = appConfig.dataRootDir / oldName
    old.mkdir(parents=True)
    for name in names:
        (old / name).write_bytes(b"RIFF")
    return old


@pytest.mark.parametrize("pinned", [True, False], ids=["pinned", "not pinned"])
@pytest.mark.parametrize(("kind", "oldName", "item"), renamedFolders)
def testWhatIsInARenamedDefaultFolderMovesToTheNewName(
    kind: str, oldName: str, item: str, pinned: bool
) -> None:
    """Pinned: the default saved by an earlier start. Not pinned: settings started afresh."""
    old = oldFolder(oldName, item)
    if pinned:
        settingsService.writeValue(f"folders/{kind}", str(old))
    new = folderService.defaultFolder(kind)

    folderService.followRenamedDefaults()
    moves = folderService.startupMoves()

    assert folderService.loadFolder(kind) == new
    assert moves == [FolderMove(kind, old, new)]
    folderService.moveContents(moves[0])
    assert (new / item).exists()
    assert not old.exists()


@pytest.mark.parametrize("pinned", [True, False], ids=["pinned", "not pinned"])
@pytest.mark.parametrize(("kind", "oldName", "item"), renamedFolders)
def testAnEmptyRenamedDefaultFolderIsTidiedAway(
    kind: str, oldName: str, item: str, pinned: bool
) -> None:
    old = oldFolder(oldName)
    if pinned:
        settingsService.writeValue(f"folders/{kind}", str(old))

    folderService.followRenamedDefaults()

    assert not old.exists()
    assert folderService.startupMoves() == []
    assert folderService.loadFolder(kind) == folderService.defaultFolder(kind)


@pytest.mark.parametrize(("kind", "oldName", "item"), renamedFolders)
def testAFolderTheUserChoseIsLeftAloneWhateverItIsCalled(
    tmp_path, kind: str, oldName: str, item: str
) -> None:
    oldFolder(oldName, item)
    chosen = tmp_path / "D" / oldName
    settingsService.writeValue(f"folders/{kind}", str(chosen))

    folderService.followRenamedDefaults()

    assert folderService.loadFolder(kind) == chosen
    assert folderService.startupMoves() == []
    assert (appConfig.dataRootDir / oldName / item).exists()


def checkChange(kind: str, chosen: Path) -> folderService.FolderChange:
    folderService.applyFolders({})
    return folderService.planFolderChange(kind, chosen)


def testAFolderAlreadyUsedForSomethingElseIsRefused() -> None:
    change = checkChange("recordings", folderService.defaultFolder("voices"))

    assert "overlaps the folder for cloned voices" in change.problem


@pytest.mark.parametrize("relation", ["inside", "around"])
def testAFolderInsideOrAroundAnotherKindsIsRefused(relation: str) -> None:
    voices = folderService.defaultFolder("voices")
    chosen = voices / "sub" if relation == "inside" else voices.parent

    assert checkChange("recordings", chosen).problem


def testAFolderInsideTheOneInUseIsRefused() -> None:
    change = checkChange("samples", folderService.defaultFolder("samples") / "older")

    assert "is inside the folder for generated samples now" in change.problem


def testChoosingTheFolderAlreadyChosenChangesNothing() -> None:
    assert checkChange("models", folderService.defaultFolder("models")).unchanged


def testANewFolderCountsWhatCouldBeMovedThere(tmp_path) -> None:
    folderService.applyFolders({})
    fill(appConfig.recordingsDir, "a.wav", "b.wav")

    change = folderService.planFolderChange("recordings", tmp_path / "elsewhere")

    assert change.problem is None
    assert not change.unchanged
    assert change.movableItems == 2
    assert change.inUse == appConfig.recordingsDir
