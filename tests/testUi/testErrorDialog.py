r"""Tests for splitting a failure between the status bar and a dialog."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench.ui.dialogs.errorDialog import (
    detailOf,
    dialogPartsOf,
    headlineOf,
    showError,
    statusHeadlineLimit,
)

# A real one: this is the shape of message that gets cut mid-word by a bar.
longFailure = (
    "The device did not answer. The usual cause is another application holding "
    "it open, so close anything else using it and try again."
)


def testAShortMessageIsItsOwnHeadline() -> None:
    assert headlineOf("No device found.") == "No device found."


def testTheFirstLineIsTheHeadlineWhenThereAreSeveral() -> None:
    message = "Save failed:\nThe folder is read-only\nPath: C:\\Somewhere"

    assert headlineOf(message) == "Save failed:"


def testALongSingleLineIsCutAtASentenceNotMidWord() -> None:
    """Cut mid-word, a headline reads as the whole message and misleads."""
    headline = headlineOf(longFailure)

    assert headline == "The device did not answer."
    assert len(headline) <= statusHeadlineLimit


def testAHeadlineThatCannotBeCutCleanlyIsMarkedAsTruncated() -> None:
    message = "x" * (statusHeadlineLimit * 2)

    headline = headlineOf(message)

    assert len(headline) <= statusHeadlineLimit
    assert headline.endswith("…")


def testTheDetailIsWhateverTheHeadlineDidNotSay() -> None:
    message = "Save failed:\nThe folder is read-only\nPath: C:\\Somewhere"

    detail = detailOf(message, headlineOf(message))

    assert detail.startswith("The folder is read-only")
    assert "Path:" in detail


def testNothingIsLostWhenTheHeadlineIsCutAtASentence() -> None:
    """Headline plus detail is the message, with no word dropped between them."""
    headline = headlineOf(longFailure)

    assert f"{headline} {detailOf(longFailure, headline)}" == longFailure


def testAnEllipsisedHeadlineLeavesTheWholeMessageInTheDialog() -> None:
    """It said only part of a word, so all of it still needs saying."""
    message = "x" * (statusHeadlineLimit * 2)

    assert detailOf(message, headlineOf(message)) == message


def testAMessageWithNoDetailLeavesTheDialogWithNothingExtra() -> None:
    assert detailOf("No device found.", "No device found.") == ""


def testBlankLinesDoNotBecomeTheHeadline() -> None:
    assert headlineOf("\n\nSave failed\nbecause of a thing") == "Save failed"


# The shape of the one that prompted this: a path too long for the bar.
lockedTake = (
    "Could not delete C:\\Users\\someone\\Documents\\Voice Cloning Workbench\\Recordings"
    "\\take-20261216-075312.wav.\n\n[WinError 32] The process cannot access the file "
    "because it is being used by another process"
)


def testTheDialogShowsALongFirstLineOnceAndWhole() -> None:
    """Regression: it showed the bar's cut-off copy, then the whole line again under it."""
    text, detail = dialogPartsOf(lockedTake)

    assert text == lockedTake.split("\n")[0]
    assert detail.startswith("[WinError 32]")
    assert "…" not in text


def testTheDialogKeepsAHeadlineCutAtASentence() -> None:
    """Nothing repeats there, so the short headline still leads."""
    headline = headlineOf(longFailure)

    assert dialogPartsOf(longFailure) == (headline, detailOf(longFailure, headline))


def testAShortFailureIsUnchanged() -> None:
    assert dialogPartsOf("Save failed:\nthe disk is full") == ("Save failed:", "the disk is full")


def testTheBoxSaysEachThingOnce(qtbot) -> None:
    shown: list[tuple[str, str]] = []

    def readAndClose() -> None:
        box = QApplication.activeModalWidget()
        shown.append((box.text(), box.informativeText()))
        box.accept()

    QTimer.singleShot(0, readAndClose)
    showError(None, "Delete Recording", lockedTake)

    text, detail = shown[0]
    assert text.endswith("take-20261216-075312.wav.")
    assert lockedTake.split("\n")[0] not in detail
