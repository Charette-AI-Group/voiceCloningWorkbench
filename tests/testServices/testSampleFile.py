"""Details kept inside a sample's WAV file."""

from __future__ import annotations

import struct
import wave
from pathlib import Path

import pytest
from conftest import sinePcm

from voiceCloningWorkBench.models.spokenSample import SampleDetails
from voiceCloningWorkBench.services.recording.wavFile import writeWav
from voiceCloningWorkBench.services.samples import sampleFile
from voiceCloningWorkBench.services.samples.sampleFile import (
    NotAWavFile,
    readDetails,
    splitChunks,
    writeDetails,
)

details = SampleDetails(
    text="Bonjour ! Voilà l'été, déjà.",
    description="Accent d'ici",
    voiceName="Ma voix",
    voiceId="ma-voix",
    engineId="xtts-v2",
    language="fr",
    createdAt="2026-12-16T10:02:11",
)


@pytest.fixture(autouse=True)
def westernWindows(monkeypatch) -> None:
    """File Explorer's code page on a French or English Windows, whatever runs the tests."""
    monkeypatch.setattr(sampleFile, "windowsEncoding", lambda: "cp1252")


def makeSample(tmp_path: Path, seconds: float = 0.5) -> Path:
    return writeWav(tmp_path / "sample.wav", sinePcm(seconds), 24000, 1)


def frames(path: Path) -> bytes:
    with wave.open(str(path), "rb") as wav:
        return wav.readframes(wav.getnframes())


def infoTags(path: Path) -> dict[bytes, bytes]:
    tags: dict[bytes, bytes] = {}
    for chunkId, data in splitChunks(path.read_bytes()):
        if chunkId == b"LIST" and data[:4] == b"INFO":
            position = 4
            while position < len(data):
                (size,) = struct.unpack("<I", data[position + 4 : position + 8])
                tags[data[position : position + 4]] = data[position + 8 : position + 8 + size]
                position += 8 + size + size % 2
    return tags


def testTheDetailsComeBackExactlyAndTheAudioIsUntouched(tmp_path) -> None:
    path = makeSample(tmp_path, seconds=1.5)
    audio = frames(path)

    writeDetails(path, details)

    assert readDetails(path) == (details, 1.5)
    assert frames(path) == audio  # what the wave module reads, as the app does


def testTheModelsAudioLibraryStillReadsATaggedSample(tmp_path) -> None:
    soundfile = pytest.importorskip("soundfile")  # installed with the models
    path = makeSample(tmp_path, seconds=1.5)

    writeDetails(path, details)

    data, rate = soundfile.read(str(path), dtype="int16")
    assert (rate, len(data)) == (24000, 36000)


def testFileExplorerFindsTheDescriptionVoiceAndTextAsTags(tmp_path) -> None:
    path = makeSample(tmp_path)

    writeDetails(path, details)

    tags = infoTags(path)
    assert tags[b"INAM"] == "Accent d'ici".encode("cp1252") + b"\0"  # Title
    assert tags[b"IART"] == b"Ma voix\0"  # Contributing Artists
    assert tags[b"ICMT"] == "Bonjour ! Voilà l'été, déjà.".encode("cp1252") + b"\0"  # Comments
    assert tags[b"ISFT"] == b"Voice Cloning Workbench\0"


def testTextTheTagsCannotHoldIsStillKeptExactly(tmp_path) -> None:
    """Explorer's code page has no Cyrillic; the app's own copy is UTF-8."""
    path = makeSample(tmp_path)
    russian = SampleDetails(text="Привет, мир", language="ru")

    writeDetails(path, russian)

    assert infoTags(path)[b"ICMT"] == b"??????, ???\0"
    assert readDetails(path)[0] == russian


def testWritingAgainReplacesTheDetailsRatherThanAddingMore(tmp_path) -> None:
    path = makeSample(tmp_path)
    writeDetails(path, details)

    writeDetails(path, SampleDetails(text="Encore", description="Deuxième"))

    chunkIds = [chunkId for chunkId, _data in splitChunks(path.read_bytes())]
    assert chunkIds == [b"fmt ", b"data", b"vcwb", b"LIST"]
    assert readDetails(path)[0].description == "Deuxième"
    assert len(path.read_bytes()) == struct.unpack("<I", path.read_bytes()[4:8])[0] + 8


def testChunksFromOtherProgramsAreKept(tmp_path) -> None:
    """An odd-sized chunk is padded to an even length; losing the pad would shift the rest."""
    path = makeSample(tmp_path)
    raw = path.read_bytes()
    extra = b"junk" + struct.pack("<I", 3) + b"abc\0"
    raw = raw[:12] + extra + raw[12:]
    path.write_bytes(raw[:4] + struct.pack("<I", len(raw) - 8) + raw[8:])
    audio = frames(path)

    writeDetails(path, details)

    assert (b"junk", b"abc") in splitChunks(path.read_bytes())
    assert frames(path) == audio


def testAWavFromElsewhereShowsItsOwnTags(tmp_path) -> None:
    path = makeSample(tmp_path)
    tags = b"INFO" + b"INAM" + struct.pack("<I", 8) + "Été 1\0\0\0".encode("cp1252")
    raw = path.read_bytes() + b"LIST" + struct.pack("<I", len(tags)) + tags
    path.write_bytes(raw[:4] + struct.pack("<I", len(raw) - 8) + raw[8:])

    found, _seconds = readDetails(path)

    assert found == SampleDetails(description="Été 1")


def testAWavWithoutDetailsHasEmptyOnes(tmp_path) -> None:
    assert readDetails(makeSample(tmp_path, seconds=0.25)) == (SampleDetails(), 0.25)


def testSomethingElseCalledWavIsRefused(tmp_path) -> None:
    path = tmp_path / "notes.wav"
    path.write_text("not audio", encoding="utf-8")

    with pytest.raises(NotAWavFile):
        readDetails(path)
    with pytest.raises(NotAWavFile):
        writeDetails(path, details)
    assert path.read_text(encoding="utf-8") == "not audio"


def testACutShortFileIsLeftAsItIs(tmp_path) -> None:
    """Rewriting it would make its header promise audio that is not there."""
    path = makeSample(tmp_path)
    cut = path.read_bytes()[:-100]
    path.write_bytes(cut)

    with pytest.raises(NotAWavFile):
        writeDetails(path, details)

    assert path.read_bytes() == cut


def testAFileThatCannotBeReplacedStaysAsItWasWithNothingLeftOver(tmp_path, monkeypatch) -> None:
    """On Windows: a player still has it open."""
    path = makeSample(tmp_path)
    before = path.read_bytes()

    def refuse(source, target):
        raise PermissionError(32, "being used by another process")

    monkeypatch.setattr(sampleFile.os, "replace", refuse)

    with pytest.raises(PermissionError):
        writeDetails(path, details)

    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]
