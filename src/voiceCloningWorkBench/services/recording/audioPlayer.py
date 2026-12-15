"""Playing back a recording or a synthesised sample."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from voiceCloningWorkBench.services.translationService import tr


class AudioPlayer(QObject):
    """One player shared by the whole window, so only one sound plays at once."""

    playingChanged = Signal(bool)
    playbackFailed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        # Created on first use: starting the media backend is not free, and
        # most windows open without anyone pressing Play.
        self.player: QMediaPlayer | None = None
        self.output: QAudioOutput | None = None
        self.currentPath: Path | None = None

    def ensurePlayer(self) -> QMediaPlayer:
        if self.player is None:
            self.output = QAudioOutput(self)
            self.player = QMediaPlayer(self)
            self.player.setAudioOutput(self.output)
            self.player.playbackStateChanged.connect(self.onPlaybackStateChanged)
            self.player.errorOccurred.connect(self.onError)
        return self.player

    def play(self, path: Path) -> None:
        player = self.ensurePlayer()
        player.stop()
        self.currentPath = path
        player.setSource(QUrl.fromLocalFile(str(path)))
        player.play()

    def stop(self) -> None:
        if self.player is not None:
            self.player.stop()

    def isPlaying(self) -> bool:
        return (
            self.player is not None
            and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )

    def onPlaybackStateChanged(self, state: QMediaPlayer.PlaybackState) -> None:
        self.playingChanged.emit(state == QMediaPlayer.PlaybackState.PlayingState)

    def onError(self, error: QMediaPlayer.Error, message: str) -> None:
        if error == QMediaPlayer.Error.NoError:
            return
        name = self.currentPath.name if self.currentPath else tr("the file")
        if error == QMediaPlayer.Error.ResourceError:
            text = tr("Could not play {name}: {reason}. It may have been moved or deleted.")
        else:
            text = tr("Could not play {name}: {reason}.")
        self.playbackFailed.emit(text.format(name=name, reason=message or error.name))
