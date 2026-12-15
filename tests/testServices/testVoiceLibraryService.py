"""Tests for the folder of trained voices."""

from __future__ import annotations

from datetime import datetime

import pytest

from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.voiceLibraryService import (
    VoiceLibrary,
    newSamplePath,
    slugify,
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
