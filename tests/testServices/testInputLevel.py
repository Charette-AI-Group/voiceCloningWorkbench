"""Tests for the level arithmetic behind the Record tab's meter, and the remembered volume."""

from __future__ import annotations

import pytest

from voiceCloningWorkBench.services import settingsService
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.recording import inputLevel
from voiceCloningWorkBench.services.recording.inputLevel import (
    LevelVerdict,
    MeterBallistics,
    decibels,
    fallDbPerSecond,
    floorDb,
    gainOf,
    verdictFor,
)


def testPeaksAreMeasuredInDecibelsBelowFullScale() -> None:
    assert decibels(1.0) == 0.0
    assert decibels(0.5) == pytest.approx(-6.02, abs=0.01)
    assert decibels(0.0) == floorDb
    assert decibels(0.0001) == floorDb  # below the meter, not off it


def testTheVolumeIsAGainInDecibels() -> None:
    assert gainOf(0) == 1.0
    assert gainOf(6.0206) == pytest.approx(2.0, rel=1e-3)
    assert gainOf(-20) == pytest.approx(0.1)


@pytest.mark.parametrize(("value", "expected"), [(25, 20), (-30, -20), (3.4, 3), (-0.4, 0)])
def testTheVolumeStaysWithinTheSlider(value: float, expected: int) -> None:
    assert inputLevel.clampVolume(value) == expected


@pytest.mark.parametrize(
    ("peakDb", "verdict"),
    [
        (-60.0, LevelVerdict.silent),
        (-45.1, LevelVerdict.silent),
        (-45.0, LevelVerdict.quiet),
        (-24.1, LevelVerdict.quiet),
        (-24.0, LevelVerdict.good),
        (-6.0, LevelVerdict.good),
        (-3.0, LevelVerdict.loud),
        (0.0, LevelVerdict.loud),
    ],
)
def testEachLevelGetsItsAdvice(peakDb: float, verdict: LevelVerdict) -> None:
    assert verdictFor(peakDb) is verdict


def testTheMeterSpansSixtyDecibels() -> None:
    assert inputLevel.meterFraction(-60.0) == 0.0
    assert inputLevel.meterFraction(-30.0) == 0.5
    assert inputLevel.meterFraction(0.0) == 1.0
    assert inputLevel.meterFraction(-80.0) == 0.0


def testTheBarRisesAtOnceAndFallsBackSmoothly() -> None:
    meter = MeterBallistics()

    assert meter.update(1.0, now=10.0).levelDb == 0.0
    # Silence half a second later: the bar falls, not drops.
    assert meter.update(0.0, now=10.5).levelDb == pytest.approx(-fallDbPerSecond / 2)
    assert meter.update(0.0, now=20.0).levelDb == floorDb


def testTheMarkerStaysOnTheLoudestPeakThenLetsGo() -> None:
    meter = MeterBallistics()
    meter.update(0.5, now=10.0)

    assert meter.update(0.1, now=11.0).markerDb == pytest.approx(decibels(0.5))
    assert meter.update(0.1, now=12.0).markerDb == pytest.approx(decibels(0.1))


def testTheAdviceDoesNotFlickerBetweenWords() -> None:
    meter = MeterBallistics()
    assert meter.update(0.2, now=10.0).verdict is LevelVerdict.good

    # A pause for breath is not "waiting for your voice".
    assert meter.update(0.0, now=11.0).verdict is LevelVerdict.good
    assert meter.update(0.0, now=14.0).verdict is LevelVerdict.silent


def feed(meter: MeterBallistics, levelsDb: list[float], start: float = 10.0) -> LevelVerdict:
    """Peaks every 50 ms, as the recorder reports them."""
    reading = None
    for index, levelDb in enumerate(levelsDb):
        reading = meter.update(10 ** (levelDb / 20), now=start + index * 0.05)
    return reading.verdict


def testSteadyBackgroundNoiseIsNotTakenForAQuietVoice() -> None:
    """Measured on a webcam microphone: a quiet room's hiss varies by 6 to 8 dB."""
    hiss = [-38.0, -42.0, -40.0, -44.0, -39.0, -41.0] * 10

    assert feed(MeterBallistics(), hiss) is LevelVerdict.silent


def testAQuietVoiceRisesAboveTheHiss() -> None:
    speech = [-55.0, -34.0, -40.0, -55.0, -30.0, -52.0] * 10

    assert feed(MeterBallistics(), speech) is LevelVerdict.quiet


def testLoudNoiseIsStillTooLoud() -> None:
    assert feed(MeterBallistics(), [-1.0] * 20) is LevelVerdict.loud


def testResettingForgetsEverything() -> None:
    meter = MeterBallistics()
    meter.update(1.0, now=10.0)

    meter.reset()
    reading = meter.update(0.0, now=10.1)

    assert (reading.levelDb, reading.markerDb, reading.verdict) == (
        floorDb,
        floorDb,
        LevelVerdict.silent,
    )


def testEachMicrophoneRemembersItsOwnVolume() -> None:
    workbenchSettings.saveRecordVolume(b"{0.0.1.00000000}.{headset}", 6)
    workbenchSettings.saveRecordVolume(b"{0.0.1.00000000}.{webcam}", -4)

    assert workbenchSettings.loadRecordVolume(b"{0.0.1.00000000}.{headset}") == 6
    assert workbenchSettings.loadRecordVolume(b"{0.0.1.00000000}.{webcam}") == -4
    assert workbenchSettings.loadRecordVolume(b"never-used") == 0
    assert workbenchSettings.loadRecordVolume(None) == 0


@pytest.mark.parametrize(("stored", "expected"), [("99", 20), ("loud", 0), ("-7", -7)])
def testAHandEditedVolumeIsKeptWithinTheSlider(stored: str, expected: int) -> None:
    settingsService.writeValue(workbenchSettings.volumeKey(b"mic-1"), stored)

    assert workbenchSettings.loadRecordVolume(b"mic-1") == expected
