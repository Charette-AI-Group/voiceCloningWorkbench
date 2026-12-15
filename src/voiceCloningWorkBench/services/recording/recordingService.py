"""The folder of recorded takes."""

from __future__ import annotations

import logging
import wave
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from voiceCloningWorkBench.models.recording import Recording
from voiceCloningWorkBench.services.recording.wavFile import readRecording

logger = logging.getLogger(__name__)


class RecordingService:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def listRecordings(self) -> list[Recording]:
        """Takes in the order they were recorded. Unreadable files are skipped."""
        if not self.folder.exists():
            return []
        recordings: list[Recording] = []
        for path in sorted(self.folder.glob("*.wav")):
            try:
                recordings.append(readRecording(path))
            except (OSError, EOFError, wave.Error) as exc:
                logger.warning("Skipping unreadable recording %s: %s", path, exc)
        return recordings

    def newTakePath(self, now: datetime | None = None) -> Path:
        stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
        path = self.folder / f"take-{stamp}.wav"
        counter = 2
        while path.exists():
            path = self.folder / f"take-{stamp}-{counter}.wav"
            counter += 1
        return path

    def deleteRecording(self, recording: Recording) -> None:
        recording.path.unlink(missing_ok=True)


def totalSeconds(recordings: Iterable[Recording]) -> float:
    return sum(recording.durationSeconds for recording in recordings)


def formatDuration(seconds: float) -> str:
    """0:07, 2:35, 1:02:03 - what a person reads on a stopwatch."""
    whole = max(0, round(seconds))
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
