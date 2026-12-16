"""Tests that the player lets go of what it played, so a take can be deleted at once.

These play real (silent) files through Qt's media player, which is what held
them open: a stand-in would not show it. Skipped where there is no sound output.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtMultimedia import QMediaDevices

from voiceCloningWorkBench.services.recording.audioPlayer import AudioPlayer
from voiceCloningWorkBench.services.recording.wavFile import writeWav

pytestmark = pytest.mark.skipif(
    not QMediaDevices.audioOutputs(), reason="no sound output to play through"
)


def silentTake(folder: Path, seconds: float) -> Path:
    rate = 24000
    return writeWav(folder / "take.wav", bytes(2 * int(rate * seconds)), rate, 1)


def mutedPlayer() -> AudioPlayer:
    player = AudioPlayer()
    player.ensurePlayer()
    player.output.setVolume(0.0)
    return player


def testATakeCanBeDeletedRightAfterStoppingIt(qtbot, tmp_path) -> None:
    """Regression: Windows refused (WinError 32) until the app was restarted."""
    take = silentTake(tmp_path, seconds=2.0)
    player = mutedPlayer()
    player.play(take)
    qtbot.waitUntil(player.isPlaying, timeout=5000)

    player.stop()

    take.unlink()  # raised PermissionError before the fix


def testATakePlayedToTheEndCanBeDeleted(qtbot, tmp_path) -> None:
    take = silentTake(tmp_path, seconds=0.3)
    player = mutedPlayer()
    player.play(take)
    qtbot.waitUntil(player.isPlaying, timeout=5000)

    qtbot.waitUntil(lambda: player.player.source().isEmpty(), timeout=5000)

    take.unlink()


def testPlayingAgainIsNotCutShortByTheStopBeforeIt(qtbot, tmp_path) -> None:
    take = silentTake(tmp_path, seconds=2.0)
    player = mutedPlayer()
    player.play(take)
    qtbot.waitUntil(player.isPlaying, timeout=5000)

    player.play(take)  # Play again, mid-way: the player stops, then starts over
    qtbot.wait(300)

    assert player.isPlaying()
    assert not player.player.source().isEmpty()
    player.stop()
