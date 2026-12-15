"""Recorded takes and the choices made before recording one."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class DurationUnit(StrEnum):
    seconds = "seconds"
    minutes = "minutes"

    def toSeconds(self, amount: int) -> int:
        return amount * 60 if self is DurationUnit.minutes else amount


@dataclass(frozen=True)
class Recording:
    """One take on disk."""

    path: Path
    durationSeconds: float
    sampleRate: int
    channels: int

    @property
    def name(self) -> str:
        return self.path.stem


@dataclass(frozen=True)
class AudioInputInfo:
    """A microphone the user can pick, without the UI needing QtMultimedia."""

    deviceId: bytes
    description: str
    isDefault: bool
