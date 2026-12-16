"""Recording a take from a microphone for a set length of time.

QAudioSource delivers audio asynchronously on the interface thread's event
loop in small chunks, so collecting it never blocks. The one slow step,
writing the file, runs in the background when the take ends.

The recorder can also just listen, keeping nothing, so the level can be
checked and the volume set before a take. Either way the volume is applied
to the sound as it arrives, so the meter shows what will be recorded.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from PySide6.QtCore import QIODevice, QObject, QTimer, Signal
from PySide6.QtMultimedia import (
    QAudioDevice,
    QAudioFormat,
    QAudioSource,
    QMediaDevices,
    QtAudio,
)

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.recording import AudioInputInfo, Recording
from voiceCloningWorkBench.services.backgroundTask import runInBackground
from voiceCloningWorkBench.services.recording.inputLevel import gainOf
from voiceCloningWorkBench.services.recording.wavFile import (
    applyGain,
    floatToInt16,
    floatWidth,
    int16Width,
    peakLevel,
    readRecording,
    writeWav,
)
from voiceCloningWorkBench.services.translationService import tr

logger = logging.getLogger(__name__)

# The meter and clock need no more than this; the audio arrives far more often.
updateIntervalSeconds = 0.05
watchdogIntervalMs = 250
# Audio arrives every few tens of milliseconds; this long without any means
# the device has gone.
stallSeconds = 3.0


def saveTake(path: Path, pcm: bytes, sampleRate: int, channels: int) -> Recording:
    writeWav(path, pcm, sampleRate, channels)
    return readRecording(path)


def listInputDevices() -> list[AudioInputInfo]:
    default = QMediaDevices.defaultAudioInput()
    return [
        AudioInputInfo(
            deviceId=device.id().data(),
            description=device.description(),
            isDefault=device.id() == default.id(),
        )
        for device in QMediaDevices.audioInputs()
    ]


def findInputDevice(deviceId: bytes | None) -> QAudioDevice | None:
    devices = QMediaDevices.audioInputs()
    for device in devices:
        if deviceId is not None and device.id().data() == deviceId:
            return device
    default = QMediaDevices.defaultAudioInput()
    return None if default.isNull() else default


def chooseFormat(device: QAudioDevice) -> tuple[QAudioFormat, bool] | None:
    """The format to record in, and whether it arrives as float.

    24 kHz mono 16-bit when the device offers it, which most do. Otherwise
    the device's own rate in 16-bit, and failing that its float format,
    converted as it arrives.
    """
    wanted = QAudioFormat()
    wanted.setSampleRate(appConfig.recordingSampleRate)
    wanted.setChannelCount(appConfig.recordingChannels)
    wanted.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    if device.isFormatSupported(wanted):
        return wanted, False
    preferred = device.preferredFormat()
    asInt16 = QAudioFormat(preferred)
    asInt16.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    if device.isFormatSupported(asInt16):
        return asInt16, False
    if preferred.sampleFormat() == QAudioFormat.SampleFormat.Float:
        return preferred, True
    return None


class AudioRecorder(QObject):
    """Records one take at a time and saves it as a WAV file."""

    # The loudest sample since the last report, 0 to 1, after the volume.
    levelChanged = Signal(float)
    elapsedChanged = Signal(float)
    recordingChanged = Signal(bool)
    # Listening without recording, to check the level.
    monitoringChanged = Signal(bool)
    # A Recording, once the file is written.
    recordingSaved = Signal(object)
    recordingFailed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.source: QAudioSource | None = None
        self.stream: QIODevice | None = None
        self.buffer = bytearray()
        self.targetBytes = 0
        self.bytesPerSecond = 1
        self.sampleRate = appConfig.recordingSampleRate
        self.channels = appConfig.recordingChannels
        self.arrivesAsFloat = False
        # Listening only: nothing is kept.
        self.monitoring = False
        self.gain = 1.0
        # The end of a sample split between two chunks.
        self.carry = b""
        self.peakSinceUpdate = 0.0
        self.outputPath: Path | None = None
        self.lastUpdate = 0.0
        self.lastDataAt = 0.0
        self.watchdog = QTimer(self)
        self.watchdog.setInterval(watchdogIntervalMs)
        self.watchdog.timeout.connect(self.checkSource)

    def isRecording(self) -> bool:
        return self.source is not None and not self.monitoring

    def isMonitoring(self) -> bool:
        return self.source is not None and self.monitoring

    def setVolumeDb(self, volumeDb: float) -> None:
        """Takes effect at once, mid-take too."""
        self.gain = gainOf(volumeDb)

    def start(self, deviceId: bytes | None, durationSeconds: float, outputPath: Path) -> None:
        if self.isRecording():
            return
        # One microphone stream at a time; the caller resumes listening after.
        self.closeSource()
        self.buffer = bytearray()
        self.outputPath = outputPath
        description = self.openSource(deviceId)
        if description is None:
            return
        self.targetBytes = int(durationSeconds * self.sampleRate) * self.channels * int16Width
        logger.info("Recording %.1f s from %s", durationSeconds, description)
        self.recordingChanged.emit(True)
        self.elapsedChanged.emit(0.0)

    def startMonitoring(self, deviceId: bytes | None) -> None:
        """Listen to the microphone, keeping nothing, so the level shows on the meter."""
        if self.isRecording():
            return
        self.closeSource()
        self.monitoring = True
        if self.openSource(deviceId) is None:
            self.monitoring = False
            self.monitoringChanged.emit(False)
            return
        self.monitoringChanged.emit(True)

    def stopMonitoring(self) -> None:
        if not self.isMonitoring():
            return
        self.closeSource()
        self.levelChanged.emit(0.0)
        self.monitoringChanged.emit(False)

    def openSource(self, deviceId: bytes | None) -> str | None:
        """Start the microphone; its name, or None once the failure is reported."""
        device = findInputDevice(deviceId)
        if device is None:
            self.recordingFailed.emit(
                tr(
                    "No microphone was found. Plug one in, then press Refresh next to the "
                    "microphone list."
                )
            )
            return None
        chosen = chooseFormat(device)
        if chosen is None:
            self.recordingFailed.emit(
                tr(
                    "{microphone} does not offer a format this app can record. "
                    "Choose another microphone."
                ).format(microphone=device.description())
            )
            return None
        audioFormat, self.arrivesAsFloat = chosen
        self.sampleRate = audioFormat.sampleRate()
        self.channels = audioFormat.channelCount()
        self.bytesPerSecond = self.sampleRate * self.channels * int16Width

        source = QAudioSource(device, audioFormat, self)
        stream = source.start()
        if stream is None or source.error() != QtAudio.Error.NoError:
            source.deleteLater()
            self.recordingFailed.emit(
                tr(
                    "Could not open {microphone} ({error}). Another application may be "
                    "using it, or Windows may be blocking microphone access: check "
                    "Settings > Privacy & security > Microphone."
                ).format(microphone=device.description(), error=source.error().name)
            )
            return None
        self.source = source
        self.stream = stream
        self.carry = b""
        self.peakSinceUpdate = 0.0
        stream.readyRead.connect(self.onReadyRead)
        self.lastDataAt = time.monotonic()
        self.watchdog.start()
        return device.description()

    def closeSource(self) -> None:
        source = self.source
        self.source = None
        self.stream = None
        self.monitoring = False
        self.watchdog.stop()
        if source is not None:
            source.stop()
            source.deleteLater()

    def elapsedSeconds(self) -> float:
        return len(self.buffer) / self.bytesPerSecond

    def onReadyRead(self) -> None:
        if self.stream is None:
            return
        self.consume(self.stream.readAll().data())

    def consume(self, data: bytes) -> None:
        """Take a chunk of audio; a take stops by itself once its length is reached."""
        data = self.wholeSamples(data)
        if self.arrivesAsFloat:
            data = floatToInt16(data)
        data = applyGain(data, self.gain)
        recording = self.isRecording()
        if recording:
            remaining = self.targetBytes - len(self.buffer)
            self.buffer.extend(data[: max(0, remaining)])
        now = time.monotonic()
        if data:
            self.lastDataAt = now
        # The loudest of every chunk since the last report, not just the last chunk.
        self.peakSinceUpdate = max(self.peakSinceUpdate, peakLevel(data))
        if now - self.lastUpdate >= updateIntervalSeconds:
            self.lastUpdate = now
            self.levelChanged.emit(self.peakSinceUpdate)
            self.peakSinceUpdate = 0.0
            if recording:
                self.elapsedChanged.emit(self.elapsedSeconds())
        if recording and len(self.buffer) >= self.targetBytes:
            self.stop()

    def wholeSamples(self, data: bytes) -> bytes:
        """Keep back a sample cut in two by the chunking until the rest arrives."""
        width = floatWidth if self.arrivesAsFloat else int16Width
        data = self.carry + data
        usable = len(data) - len(data) % width
        self.carry = data[usable:]
        return data[:usable]

    def checkSource(self) -> None:
        """Notice a microphone that failed or went quiet mid-take.

        Polled, because QAudioSource.stateChanged carries a QtAudio.State that
        PySide 6.12 cannot hand to Python: connected, it raises instead of
        calling anything.
        """
        source = self.source
        if source is None:
            return
        error = source.error()
        if error != QtAudio.Error.NoError:
            logger.warning("Microphone stopped with %s", error.name)
            if self.monitoring:
                self.stopListening(
                    tr(
                        "The microphone stopped unexpectedly ({error}). Check it is still "
                        "connected, then press Check Level again."
                    ).format(error=error.name)
                )
                return
            self.finish(
                tr(
                    "The microphone stopped unexpectedly ({error}). Check it is still "
                    "connected and record again."
                ).format(error=error.name)
            )
        elif time.monotonic() - self.lastDataAt > stallSeconds:
            logger.warning("No audio for %.0f s", stallSeconds)
            if self.monitoring:
                self.stopListening(
                    tr(
                        "The microphone stopped sending sound. Check it is still connected, "
                        "or choose another one, then press Check Level again."
                    )
                )
                return
            self.finish(
                tr(
                    "The microphone stopped sending sound. Check it is still connected, "
                    "or choose another one, and record again."
                )
            )

    def stopListening(self, failure: str) -> None:
        self.stopMonitoring()
        self.recordingFailed.emit(failure)

    def stop(self) -> None:
        """End the take early, or on time; either way what was heard is saved."""
        self.finish(failure=None)

    def finish(self, failure: str | None) -> None:
        if not self.isRecording():
            return
        self.closeSource()
        self.recordingChanged.emit(False)
        self.levelChanged.emit(0.0)
        self.elapsedChanged.emit(self.elapsedSeconds())
        pcm = bytes(self.buffer)
        self.buffer = bytearray()
        if not pcm or self.outputPath is None:
            self.recordingFailed.emit(
                failure
                or tr(
                    "Nothing was recorded. Check that the right microphone is chosen and "
                    "that it is not muted."
                )
            )
            return
        if failure:
            self.recordingFailed.emit(
                tr("{reason}\n\nWhat was recorded before that has been kept.").format(
                    reason=failure
                )
            )
        runInBackground(
            saveTake,
            self.outputPath,
            pcm,
            self.sampleRate,
            self.channels,
            onSuccess=self.recordingSaved.emit,
            onFailure=self.onSaveFailed,
        )

    def onSaveFailed(self, message: str) -> None:
        self.recordingFailed.emit(
            tr("The recording could not be saved to {path}.\n\n{reason}").format(
                path=self.outputPath, reason=message
            )
        )
