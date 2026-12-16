"""Tests for the recorder's handling of audio, with no microphone involved."""

from __future__ import annotations

import array
import time
import wave

import pytest
from PySide6.QtMultimedia import QtAudio

from voiceCloningWorkBench.services.recording.audioRecorder import AudioRecorder, stallSeconds


class FakeSource:
    def __init__(self) -> None:
        self.errorValue = QtAudio.Error.NoError

    def error(self) -> QtAudio.Error:
        return self.errorValue

    def stop(self) -> None:
        pass

    def deleteLater(self) -> None:
        pass


def recorderMidTake(tmp_path, seconds: float, rate: int = 1000) -> AudioRecorder:
    """A recorder in the state start() leaves it in, minus the device."""
    recorder = AudioRecorder()
    recorder.source = FakeSource()
    recorder.sampleRate = rate
    recorder.channels = 1
    recorder.bytesPerSecond = rate * 2
    recorder.targetBytes = int(seconds * rate) * 2
    recorder.outputPath = tmp_path / "take.wav"
    recorder.lastDataAt = time.monotonic()
    return recorder


def testTheTakeStopsItselfAtTheChosenLengthAndIsSaved(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=1.0)
    states: list[bool] = []
    recorder.recordingChanged.connect(states.append)
    loud = array.array("h", [8000] * 600).tobytes()

    with qtbot.waitSignal(recorder.recordingSaved, timeout=5000) as saved:
        recorder.consume(loud)
        assert recorder.isRecording()
        recorder.consume(loud)  # crosses the 1 s mark

    recording = saved.args[0]
    assert states == [False]
    assert recording.path == tmp_path / "take.wav"
    # Exactly the length asked for, not whatever the last chunk overshot to.
    assert recording.durationSeconds == pytest.approx(1.0)


def testStoppingEarlyKeepsWhatWasSaid(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    recorder.consume(array.array("h", [8000] * 500).tobytes())

    with qtbot.waitSignal(recorder.recordingSaved, timeout=5000) as saved:
        recorder.stop()

    assert saved.args[0].durationSeconds == pytest.approx(0.5)


def testStoppingBeforeAnySoundSaysNothingWasRecorded(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)

    with qtbot.waitSignal(recorder.recordingFailed, timeout=5000) as failed:
        recorder.stop()

    assert "Nothing was recorded" in failed.args[0]
    assert not (tmp_path / "take.wav").exists()


def testADeviceErrorEndsTheTakeAndKeepsWhatWasSaid(qtbot, tmp_path) -> None:
    """Regression: this used to rely on stateChanged, which PySide 6.12 cannot deliver."""
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    recorder.consume(array.array("h", [8000] * 500).tobytes())
    recorder.source.errorValue = QtAudio.Error.IOError
    failures: list[str] = []
    recorder.recordingFailed.connect(failures.append)

    with qtbot.waitSignal(recorder.recordingSaved, timeout=5000) as saved:
        recorder.checkSource()

    assert not recorder.isRecording()
    assert "IOError" in failures[0] and "has been kept" in failures[0]
    assert saved.args[0].durationSeconds == pytest.approx(0.5)


def testAMicrophoneThatGoesQuietIsNoticed(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    recorder.consume(array.array("h", [8000] * 500).tobytes())
    failures: list[str] = []
    recorder.recordingFailed.connect(failures.append)

    recorder.checkSource()
    assert recorder.isRecording()

    recorder.lastDataAt -= stallSeconds + 1
    with qtbot.waitSignal(recorder.recordingSaved, timeout=5000):
        recorder.checkSource()
    assert "stopped sending sound" in failures[0]


def recorderListening() -> AudioRecorder:
    """A recorder in the state startMonitoring() leaves it in, minus the device."""
    recorder = AudioRecorder()
    recorder.source = FakeSource()
    recorder.monitoring = True
    recorder.lastDataAt = time.monotonic()
    return recorder


def samplesOf(pcm: bytes) -> list[int]:
    return list(array.array("h", pcm))


def testTheVolumeIsAppliedToTheTake(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    recorder.setVolumeDb(6.0206)  # twice as loud
    recorder.consume(array.array("h", [8000] * 500).tobytes())

    with qtbot.waitSignal(recorder.recordingSaved, timeout=5000) as saved:
        recorder.stop()

    with wave.open(str(saved.args[0].path), "rb") as wav:
        samples = array.array("h", wav.readframes(wav.getnframes()))
    assert set(samples) == {16000}


def testTheMeterShowsTheVolumeToo(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    recorder.setVolumeDb(-6.0206)  # half as loud
    levels: list[float] = []
    recorder.levelChanged.connect(levels.append)

    recorder.consume(array.array("h", [16384]).tobytes())

    assert levels == [pytest.approx(0.25, abs=0.001)]


def testTheMeterReportsTheLoudestSinceItsLastReport(qtbot, tmp_path) -> None:
    """Not only the chunk that happens to arrive when a report is due."""
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    levels: list[float] = []
    recorder.levelChanged.connect(levels.append)
    recorder.lastUpdate = time.monotonic()  # a report has just gone out

    recorder.consume(array.array("h", [16384]).tobytes())
    recorder.lastUpdate = 0.0  # and now the next is due
    recorder.consume(array.array("h", [100]).tobytes())

    assert levels == [pytest.approx(0.5)]


def testASampleSplitBetweenTwoChunksIsKeptWhole(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    pcm = array.array("h", [1000, 16384]).tobytes()

    recorder.consume(pcm[:3])
    recorder.consume(pcm[3:])

    assert samplesOf(bytes(recorder.buffer)) == [1000, 16384]


def testCheckingTheLevelShowsItAndKeepsNothing(qtbot) -> None:
    recorder = recorderListening()
    levels: list[float] = []
    recorder.levelChanged.connect(levels.append)
    recorder.recordingSaved.connect(lambda recording: pytest.fail("nothing to save"))

    recorder.consume(array.array("h", [16384] * 500).tobytes())
    recorder.stop()  # Stop is for takes; it leaves a level check alone

    assert levels == [pytest.approx(0.5)]
    assert recorder.isMonitoring()
    assert not recorder.isRecording()
    assert recorder.buffer == bytearray()


def testStoppingTheCheckLetsTheMicrophoneGo(qtbot) -> None:
    recorder = recorderListening()

    with qtbot.waitSignal(recorder.monitoringChanged) as changed:
        recorder.stopMonitoring()

    assert changed.args == [False]
    assert recorder.source is None
    assert not recorder.isMonitoring()


def testAMicrophoneThatGoesQuietDuringACheckIsNoticed(qtbot) -> None:
    recorder = recorderListening()
    failures: list[str] = []
    recorder.recordingFailed.connect(failures.append)
    recorder.lastDataAt -= stallSeconds + 1

    with qtbot.waitSignal(recorder.monitoringChanged):
        recorder.checkSource()

    assert "press Check Level again" in failures[0]
    assert not recorder.isMonitoring()


def testTheMeterFollowsTheLoudestSample(qtbot, tmp_path) -> None:
    recorder = recorderMidTake(tmp_path, seconds=10.0)
    levels: list[float] = []
    recorder.levelChanged.connect(levels.append)

    recorder.consume(array.array("h", [0, 16384, -100]).tobytes())

    assert levels == [pytest.approx(0.5)]
