"""Tests for the folder of recorded takes."""

from __future__ import annotations

from datetime import datetime

from voiceCloningWorkBench.services.recording.recordingService import (
    RecordingService,
    formatDuration,
    totalSeconds,
)


def testAnEmptyOrMissingFolderHasNoRecordings(tmp_path) -> None:
    assert RecordingService(tmp_path / "missing").listRecordings() == []


def testRecordingsAreListedInOrderWithTheirLengths(tmp_path, makeTake) -> None:
    makeTake("take-2", 2.0, folder=tmp_path)
    makeTake("take-1", 1.0, folder=tmp_path)
    (tmp_path / "broken.wav").write_bytes(b"not audio")

    recordings = RecordingService(tmp_path).listRecordings()

    assert [r.name for r in recordings] == ["take-1", "take-2"]
    assert totalSeconds(recordings) == 3.0


def testNewTakePathsNeverOverwrite(tmp_path, makeTake) -> None:
    service = RecordingService(tmp_path)
    moment = datetime(2026, 12, 15, 7, 30, 0)

    first = service.newTakePath(moment)
    first.write_bytes(b"x")
    second = service.newTakePath(moment)

    assert first.name == "take-20261215-073000.wav"
    assert second.name == "take-20261215-073000-2.wav"


def testDeletingRemovesTheFile(tmp_path, makeTake) -> None:
    recording = makeTake("take", 1.0, folder=tmp_path)

    RecordingService(tmp_path).deleteRecording(recording)

    assert not recording.path.exists()


def testDurationsReadLikeAStopwatch() -> None:
    assert formatDuration(0) == "0:00"
    assert formatDuration(6) == "0:06"
    assert formatDuration(59.6) == "1:00"
    assert formatDuration(155) == "2:35"
    assert formatDuration(3723) == "1:02:03"
