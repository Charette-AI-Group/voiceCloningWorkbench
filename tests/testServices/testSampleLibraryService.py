"""The samples listed on the Test Voice tab."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest
from conftest import sinePcm

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.spokenSample import SampleDetails, SpokenSample
from voiceCloningWorkBench.models.voiceProfile import (
    SynthesisRequest,
    TrainingRequest,
    VoiceProfile,
)
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.cloning.voiceCloningService import VoiceCloningService
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.services.recording.wavFile import writeWav
from voiceCloningWorkBench.services.samples.sampleFile import readDetails, writeDetails
from voiceCloningWorkBench.services.samples.sampleLibraryService import (
    describeSample,
    favoriteFileName,
    labelSample,
    listSamples,
)


def makeSample(folder: Path, name: str, createdAt: str = "", description: str = "") -> Path:
    path = writeWav(folder / name, sinePcm(0.5), 24000, 1)
    if createdAt:
        details = SampleDetails(text="Bonjour.", description=description, createdAt=createdAt)
        writeDetails(path, details)
    return path


def testASpokenSampleSaysWhatItSaysAndWhoSaidIt(fakeEngine, makeTake) -> None:
    service = VoiceCloningService(VoiceLibrary(appConfig.voicesDir), lambda _id: fakeEngine)
    profile = service.train(
        TrainingRequest("Ma voix", "fake", "cpu", "fr", (makeTake("take-1", 2.0),)), JobContext()
    )
    request = SynthesisRequest(
        profile, "  Hello, summer!  ", "en", "cpu", appConfig.samplesDir / "sample.wav"
    )
    before = datetime.now().isoformat(timespec="seconds")

    service.synthesize(request, JobContext())

    details, seconds = readDetails(request.outputPath)
    assert details.text == "Hello, summer!"
    assert (details.voiceName, details.voiceId) == ("Ma voix", profile.voiceId)
    assert (details.engineId, details.language) == ("fake", "en")
    assert details.description == ""
    assert details.createdAt >= before
    assert seconds == pytest.approx(0.2)


def testASampleThatCannotBeLabelledIsStillASample(tmp_path, caplog) -> None:
    """Labelling is a nicety: it never fails the job that spoke the sample."""
    profile = VoiceProfile("Ma voix", "fake", tmp_path / "ma-voix", "fr", "cpu", "", 2.0)
    request = SynthesisRequest(profile, "Bonjour.", "fr", "cpu", tmp_path / "gone.wav")

    labelSample(request)  # no exception

    assert "Could not store the details" in caplog.text


def testBothFoldersAreListedNewestFirstWithTheFavoritesMarked(tmp_path) -> None:
    samples, favorites = tmp_path / "Samples", tmp_path / "Favorite Samples"
    oldest = makeSample(samples, "a.wav", "2026-12-16T09:00:00")
    newest = makeSample(samples, "b.wav", "2026-12-16T11:00:00")
    kept = makeSample(favorites, "Accent d'ici.wav", "2026-12-16T10:00:00", "Accent d'ici")
    (samples / "notes.txt").write_text("not a sample", encoding="utf-8")
    (samples / "broken.wav").write_text("not audio either", encoding="utf-8")

    listed = listSamples(samples, favorites)

    assert [sample.path for sample in listed] == [newest, kept, oldest]
    assert [sample.favorite for sample in listed] == [False, True, False]
    assert listed[1].details.description == "Accent d'ici"
    assert listed[0].durationSeconds == pytest.approx(0.5)


def testASampleWithoutDetailsIsDatedByTheFile(tmp_path) -> None:
    """Spoken before samples carried their details, or copied in from elsewhere."""
    path = makeSample(tmp_path, "old.wav")
    stamp = datetime(2026, 12, 15, 17, 0, 0).timestamp()
    os.utime(path, (stamp, stamp))

    (sample,) = listSamples(tmp_path, tmp_path / "missing")

    assert sample.details.createdAt == "2026-12-15T17:00:00"
    assert sample.details.text == ""


def testADescriptionIsStoredInTheFile(tmp_path) -> None:
    path = makeSample(tmp_path, "a.wav", "2026-12-16T09:00:00")
    (sample,) = listSamples(tmp_path, tmp_path / "missing")

    described = describeSample(sample, "  Accent   anglais ")

    assert described.details.description == "Accent anglais"
    assert described.details.text == "Bonjour."  # the rest is kept
    assert readDetails(path)[0] == described.details


@pytest.mark.parametrize(
    ("description", "fileName"),
    [
        ("Accent anglais", "Accent anglais.wav"),
        ('Lent: "très" lent?', "Lent très lent.wav"),
        ("Fin.", "Fin.wav"),
        ("", "ma-voix-20261216-100211.wav"),
    ],
)
def testSaveAsSuggestsTheDescriptionAsTheName(description: str, fileName: str) -> None:
    sample = SpokenSample(
        Path("ma-voix-20261216-100211.wav"), SampleDetails(description=description)
    )

    assert favoriteFileName(sample) == fileName
