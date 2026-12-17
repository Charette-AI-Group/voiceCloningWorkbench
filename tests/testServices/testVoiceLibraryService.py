"""Tests for the folder of trained voices."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.voiceLibraryService import (
    VoiceLibrary,
    newSamplePath,
    renameProblem,
    slugify,
    uniqueVoiceName,
)


def makeProfile(library: VoiceLibrary, name: str, createdAt: str) -> VoiceProfile:
    profile = VoiceProfile(
        name=name,
        engineId="fake",
        folder=library.createVoiceFolder(name),
        language="en",
        device="cpu",
        createdAt=createdAt,
        referenceSeconds=12.5,
        sourceRecordings=["take-1"],
        engineData={"voiceFile": "fake.bin"},
    )
    library.saveProfile(profile)
    return profile


def testAFreeNameIsKeptAsItIs() -> None:
    assert uniqueVoiceName("Ma voix", ["Other"]) == "Ma voix"
    assert uniqueVoiceName("  Ma   voix ", []) == "Ma voix"


def testATakenNameGetsTheNextFreeNumber() -> None:
    """Capitals and spacing aside, the same name is the same name to a person."""
    assert uniqueVoiceName("Ma voix", ["ma  VOIX"]) == "Ma voix 2"
    assert uniqueVoiceName("Ma voix", ["Ma voix", "Ma voix 2"]) == "Ma voix 3"


def testANumberedNameCountsOnFromItsNumber() -> None:
    assert uniqueVoiceName("Ma voix 2", ["Ma voix", "Ma voix 2"]) == "Ma voix 3"


def testTheLibraryListsTheNamesInUse(tmp_path) -> None:
    library = VoiceLibrary(tmp_path / "voices")
    makeProfile(library, "Ma voix", "2026-12-16T09:00:00")
    makeProfile(library, "Ma voix", "2026-12-16T10:00:00")

    assert library.voiceNames() == ["Ma voix", "Ma voix"]


def testRenamingChangesTheNameAndTheFolderToMatch(tmp_path) -> None:
    library = VoiceLibrary(tmp_path / "voices")
    profile = makeProfile(library, "Ma voix", "2026-12-16T09:00:00")

    renamed = library.renameVoice(profile, "  Voix   anglaise ")

    assert renamed.name == "Voix anglaise"
    assert renamed.folder == tmp_path / "voices" / "voix-anglaise"
    assert not profile.folder.exists()
    assert renamed.engineData == profile.engineData  # everything else is kept
    assert library.listVoices() == [renamed]


def testAFolderThatAlreadyMatchesIsLeftWhereItIs(tmp_path) -> None:
    """Only the capitals change, or the folder is one of the name's numbered ones."""
    library = VoiceLibrary(tmp_path / "voices")
    makeProfile(library, "Ma voix", "2026-12-16T09:00:00")
    second = makeProfile(library, "Ma voix", "2026-12-16T10:00:00")  # in ma-voix-2

    renamed = library.renameVoice(second, "MA VOIX")

    assert renamed.folder == second.folder
    assert renamed.name == "MA VOIX"


def testAFolderThatCannotMoveKeepsItsNameAndTheVoiceStillTakesTheNewOne(
    tmp_path, monkeypatch
) -> None:
    """Something else has the folder open: Windows refuses, the name still changes."""
    library = VoiceLibrary(tmp_path / "voices")
    profile = makeProfile(library, "Ma voix", "2026-12-16T09:00:00")

    def refuse(self, target):
        raise PermissionError(32, "being used by another process")

    monkeypatch.setattr(Path, "rename", refuse)

    renamed = library.renameVoice(profile, "Voix anglaise")

    assert renamed.folder == profile.folder
    assert library.listVoices()[0].name == "Voix anglaise"


@pytest.mark.parametrize(
    ("newName", "problem"),
    [
        ("   ", "Type a name for the voice."),
        ("ma  VOIX 2", 'Another voice is already called "ma VOIX 2".'),
        ("Voix anglaise", None),
    ],
)
def testANewNameMustBeANameOfItsOwn(newName: str, problem: str | None) -> None:
    assert renameProblem(newName, ["Ma voix 2", "Ma voix 3"]) == problem


def testNamesBecomeSafeFolderNames() -> None:
    assert slugify("My Voice") == "my-voice"
    assert slugify("  Élodie's  voice #2 ") == "elodie-s-voice-2"
    assert slugify("???") == "voice"


def testSavedProfilesListNewestFirstAndRoundTrip(tmp_path) -> None:
    library = VoiceLibrary(tmp_path)
    older = makeProfile(library, "Older", "2026-12-01T10:00:00")
    newer = makeProfile(library, "Newer", "2026-12-15T10:00:00")

    voices = library.listVoices()

    assert [v.name for v in voices] == ["Newer", "Older"]
    assert voices[0] == newer
    assert voices[1].engineData == older.engineData


def testTheSameNameTwiceGetsItsOwnFolder(tmp_path) -> None:
    library = VoiceLibrary(tmp_path)

    first = library.createVoiceFolder("Me")
    second = library.createVoiceFolder("Me")

    assert first.name == "me"
    assert second.name == "me-2"


def testAnUnreadableProfileIsSkipped(tmp_path) -> None:
    library = VoiceLibrary(tmp_path)
    makeProfile(library, "Good", "2026-12-15T10:00:00")
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "profile.json").write_text("{not json", encoding="utf-8")

    assert [v.name for v in library.listVoices()] == ["Good"]


def testDeletingRemovesTheVoiceFolderOnly(tmp_path) -> None:
    library = VoiceLibrary(tmp_path / "voices")
    profile = makeProfile(library, "Gone", "2026-12-15T10:00:00")

    library.deleteVoice(profile)

    assert not profile.folder.exists()
    assert (tmp_path / "voices").exists()


def testDeletingRefusesAFolderOutsideTheLibrary(tmp_path) -> None:
    library = VoiceLibrary(tmp_path / "voices")
    outsider = makeProfile(VoiceLibrary(tmp_path / "elsewhere"), "Other", "2026-12-15")

    with pytest.raises(ValueError):
        library.deleteVoice(outsider)
    assert outsider.folder.exists()


def testSamplePathsAreNamedAfterTheVoice(tmp_path) -> None:
    library = VoiceLibrary(tmp_path / "voices")
    profile = makeProfile(library, "My Voice", "2026-12-15")

    path = newSamplePath(tmp_path / "samples", profile, datetime(2026, 12, 15, 8, 0, 0))

    assert path.name == "my-voice-20261215-080000.wav"
