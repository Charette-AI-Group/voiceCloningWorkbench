"""How loud the microphone is: decibels, the meter's movement, and what the level means.

Plain arithmetic, so the meter's behaviour is tested without a microphone.
Levels are peaks in decibels below full scale (dBFS): 0 is the loudest a
recording can hold, and anything louder is cut off, which sounds harsh.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

# The meter shows the last 60 dB below full scale, which is where speech sits.
floorDb = -60.0
# Loudest recent peaks between these make a good take: well above the room's
# hiss, with room to spare before the sound is cut off.
goodFromDb = -24.0
loudFromDb = -3.0
# Below this, nobody is speaking.
voiceFromDb = -45.0
# Speech rises and falls by 20 dB and more between syllables and pauses; a
# room's hum or hiss barely moves. Steadier than this is not a voice, however
# far the volume has raised it.
voiceSpreadDb = 12.0

# The recording volume: how much the app raises or lowers the microphone.
minVolumeDb = -20
maxVolumeDb = 20

# The bar rises at once and falls back this fast, so it can be followed by eye.
fallDbPerSecond = 24.0
# The marker shows the loudest peak for this long.
markerSeconds = 1.5
# The advice under the meter goes by the peaks of this long, so it does not
# flicker between words.
adviceSeconds = 3.0


class LevelVerdict(Enum):
    silent = "silent"
    quiet = "quiet"
    good = "good"
    loud = "loud"


@dataclass(frozen=True)
class MeterReading:
    levelDb: float
    markerDb: float
    verdict: LevelVerdict


def decibels(peak: float) -> float:
    """A peak from 0 to 1 in dB, held between the meter's floor and 0."""
    if peak <= 0:
        return floorDb
    return max(floorDb, min(0.0, 20 * math.log10(peak)))


def gainOf(volumeDb: float) -> float:
    """What to multiply the samples by for a volume in dB."""
    return 10 ** (volumeDb / 20)


def clampVolume(volumeDb: float) -> int:
    return max(minVolumeDb, min(maxVolumeDb, round(volumeDb)))


def verdictFor(peakDb: float) -> LevelVerdict:
    if peakDb >= loudFromDb:
        return LevelVerdict.loud
    if peakDb >= goodFromDb:
        return LevelVerdict.good
    if peakDb >= voiceFromDb:
        return LevelVerdict.quiet
    return LevelVerdict.silent


def adviceFor(recentDb: Sequence[float]) -> LevelVerdict:
    """What to tell the speaker, from the peaks of the last few seconds."""
    loudest = max(recentDb, default=floorDb)
    if loudest >= loudFromDb:
        return LevelVerdict.loud
    steady = loudest - min(recentDb, default=floorDb) < voiceSpreadDb
    if loudest < goodFromDb and steady:
        return LevelVerdict.silent  # background noise, not speech
    return verdictFor(loudest)


def meterFraction(levelDb: float) -> float:
    """Where a level sits along the meter, 0 at the floor and 1 at full scale."""
    return max(0.0, min(1.0, (levelDb - floorDb) / -floorDb))


class PeakHold:
    """The loudest level of the last few seconds."""

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.reset()

    def reset(self) -> None:
        self.levelDb = floorDb
        self.heldAt = -math.inf

    def update(self, levelDb: float, now: float) -> float:
        if levelDb >= self.levelDb or now - self.heldAt > self.seconds:
            self.levelDb = levelDb
            self.heldAt = now
        return self.levelDb


class MeterBallistics:
    """Turns the peaks the microphone reports into what the meter shows."""

    def __init__(self) -> None:
        self.marker = PeakHold(markerSeconds)
        # (when, peak in dB) for the last adviceSeconds.
        self.recent: deque[tuple[float, float]] = deque()
        self.reset()

    def reset(self) -> None:
        self.levelDb = floorDb
        self.lastAt: float | None = None
        self.marker.reset()
        self.recent.clear()

    def update(self, peak: float, now: float) -> MeterReading:
        peakDb = decibels(peak)
        fallen = floorDb
        if self.lastAt is not None:
            fallen = self.levelDb - fallDbPerSecond * max(0.0, now - self.lastAt)
        self.levelDb = max(peakDb, fallen, floorDb)
        self.lastAt = now
        self.recent.append((now, peakDb))
        while now - self.recent[0][0] > adviceSeconds:
            self.recent.popleft()
        return MeterReading(
            levelDb=self.levelDb,
            markerDb=self.marker.update(peakDb, now),
            verdict=adviceFor([levelDb for _when, levelDb in self.recent]),
        )
