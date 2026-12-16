"""Tests for the standard-library WAV helpers."""

from __future__ import annotations

import array
import wave

import pytest

from voiceCloningWorkBench.services.recording.wavFile import (
    applyGain,
    floatToInt16,
    joinTakes,
    peakLevel,
    readRecording,
    trimSilence,
    writeWav,
)


def pcmOf(values: list[int]) -> bytes:
    return array.array("h", values).tobytes()


def testWrittenFileReadsBackWithItsLength(tmp_path) -> None:
    path = writeWav(tmp_path / "a" / "take.wav", bytes(48000), 24000, 1)

    recording = readRecording(path)

    assert recording.durationSeconds == pytest.approx(1.0)
    assert recording.sampleRate == 24000
    assert recording.channels == 1
    assert recording.name == "take"


def testPeakLevelIsAFractionOfFullScale() -> None:
    assert peakLevel(b"") == 0.0
    assert peakLevel(pcmOf([0, 0, 0])) == 0.0
    assert peakLevel(pcmOf([100, -16384, 50])) == pytest.approx(0.5)
    assert peakLevel(pcmOf([-32768])) == 1.0


def valuesOf(pcm: bytes) -> list[int]:
    samples = array.array("h")
    samples.frombytes(pcm)
    return list(samples)


def testTheVolumeScalesEverySample() -> None:
    assert valuesOf(applyGain(pcmOf([100, -200, 0]), 2.0)) == [200, -400, 0]
    assert valuesOf(applyGain(pcmOf([100, -200, 0]), 0.5)) == [50, -100, 0]


def testTooMuchVolumeIsCutOffAtFullScale() -> None:
    assert valuesOf(applyGain(pcmOf([20000, -20000]), 2.0)) == [32767, -32768]


def testNoVolumeChangeLeavesTheSoundAlone() -> None:
    pcm = pcmOf([1, 2, 3])

    assert applyGain(pcm, 1.0) is pcm


def testFloatSamplesBecomeSixteenBit() -> None:
    floats = array.array("f", [0.0, 0.5, -1.0, 2.0]).tobytes()

    ints = array.array("h")
    ints.frombytes(floatToInt16(floats))

    assert list(ints) == [0, 16383, -32767, 32767]


def testSilenceIsTrimmedFromBothEndsWithAMargin() -> None:
    rate = 100
    quiet = [0] * 100
    speech = [20000] * 50
    pcm = pcmOf(quiet + speech + quiet)

    trimmed = array.array("h")
    trimmed.frombytes(trimSilence(pcm, 1, rate, threshold=0.02, marginSeconds=0.1))

    # 10 samples of margin either side of the 50 loud ones.
    assert len(trimmed) == 70
    assert trimmed[10] == 20000


def testAllSilenceTrimsToNothing() -> None:
    assert trimSilence(pcmOf([0] * 500), 1, 100, threshold=0.02) == b""


def testTakesAreJoinedWithTheQuietRemoved(tmp_path, makeTake) -> None:
    first = makeTake("one", 1.0, folder=tmp_path)
    second = makeTake("two", 2.0, folder=tmp_path)

    seconds = joinTakes([first.path, second.path], tmp_path / "joined.wav", 0.02, gapSeconds=0.5)

    assert seconds == pytest.approx(3.5, abs=0.05)
    with wave.open(str(tmp_path / "joined.wav"), "rb") as joined:
        assert joined.getnframes() / joined.getframerate() == pytest.approx(seconds)


def testTakesInDifferentFormatsAreRefusedWithAReason(tmp_path, makeTake) -> None:
    first = makeTake("one", 1.0, folder=tmp_path)
    second = makeTake("two", 1.0, folder=tmp_path, rate=48000)

    with pytest.raises(ValueError, match="different format"):
        joinTakes([first.path, second.path], tmp_path / "joined.wav", 0.02)


def testSilentTakesAreRefused(tmp_path) -> None:
    silent = writeWav(tmp_path / "silent.wav", bytes(48000), 24000, 1)

    with pytest.raises(ValueError, match="silent"):
        joinTakes([silent], tmp_path / "joined.wav", 0.02)
