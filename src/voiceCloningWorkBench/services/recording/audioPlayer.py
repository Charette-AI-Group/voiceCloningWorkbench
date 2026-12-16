"""Playing back a recording or a synthesised sample.

QMediaPlayer keeps the last file it played open, stopped or finished, until
it is given another. On Windows an open file cannot be deleted or moved, so
a take that had been listened to could not be deleted until the app was
restarted. The player lets go of its file whenever playback stops.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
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
        # Counts play() calls, so a stop that is noticed late can tell whether
        # the player has since started something else, even the same file again.
        self.plays = 0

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
        self.plays += 1
        self.currentPath = path
        player.setSource(QUrl.fromLocalFile(str(path)))
        player.play()

    def stop(self) -> None:
        """Stop, and let go of the file, so it can be deleted straight after."""
        if self.player is not None:
            self.player.stop()
            self.releaseFile()

    def releaseFile(self) -> None:
        if self.player is not None and not self.player.source().isEmpty():
            self.player.setSource(QUrl())

    def isPlaying(self) -> bool:
        return (
            self.player is not None
            and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )

    def onPlaybackStateChanged(self, state: QMediaPlayer.PlaybackState) -> None:
        self.playingChanged.emit(state == QMediaPlayer.PlaybackState.PlayingState)
        if state == QMediaPlayer.PlaybackState.StoppedState and self.player is not None:
            # Played to the end. Not from inside the player's own signal; and not
            # if, meanwhile, play() has started again.
            stoppedPlay = self.plays
            QTimer.singleShot(0, lambda: self.releaseIfStill(stoppedPlay))

    def releaseIfStill(self, stoppedPlay: int) -> None:
        if self.plays == stoppedPlay and not self.isPlaying():
            self.releaseFile()

    def onError(self, error: QMediaPlayer.Error, message: str) -> None:
        if error == QMediaPlayer.Error.NoError:
            return
        name = self.currentPath.name if self.currentPath else tr("the file")
        if error == QMediaPlayer.Error.ResourceError:
            text = tr("Could not play {name}: {reason}. It may have been moved or deleted.")
        else:
            text = tr("Could not play {name}: {reason}.")
        self.playbackFailed.emit(text.format(name=name, reason=message or error.name))
