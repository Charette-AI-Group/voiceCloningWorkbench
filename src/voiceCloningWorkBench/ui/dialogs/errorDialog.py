r"""One place failures are shown, because the status bar is not that place.

The bar holds a single line and elides whatever will not fit. The part of a
failure that says *why* - the path, the setting, the thing to check next -
sits at the end, so the bar drops exactly the half worth reading and leaves
something that looks like the whole message. In the app this came from, that
hid a diagnosis three times before it was fixed here.

So a failure opens a dialog carrying the whole text, selectable so it can be
copied into a message to somebody else, and the bar gets a short honest
headline. The bar is for status; this is for failures.

The dialog says each thing once. A headline shortened with an ellipsis is
for the bar alone: the box has room for the whole first line, so it shows
that instead of a cut-off copy above the full text.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QWidget

logger = logging.getLogger(__name__)

# Roughly what fits before the bar starts eliding at the default window width.
statusHeadlineLimit = 100


def headlineOf(message: str) -> str:
    """The most the status bar can hold without lying by omission.

    The first line if it is short enough, else its first sentence, else a
    plainly truncated version - anything rather than a line that stops
    mid-word and reads as the whole message.
    """
    first = next((line.strip() for line in message.splitlines() if line.strip()), "")
    if len(first) <= statusHeadlineLimit:
        return first
    sentence, separator, _ = first.partition(". ")
    if separator and len(sentence) < statusHeadlineLimit:
        return f"{sentence}."
    return f"{first[: statusHeadlineLimit - 1].rstrip()}…"


def detailOf(message: str, headline: str) -> str:
    """Everything the headline did not already say."""
    text = message.strip()
    if headline and text.startswith(headline):
        return text[len(headline) :].strip()
    # The headline was shortened rather than taken whole, so nothing has been
    # said in full yet and all of it still needs somewhere to go.
    return text


def dialogPartsOf(message: str) -> tuple[str, str]:
    """The box's main text and the rest, with nothing said twice."""
    headline = headlineOf(message)
    detail = detailOf(message, headline)
    if detail != message.strip():
        return headline, detail
    # The headline is a shortened copy, made for the bar. A long path in the
    # first line was shown cut off, then again in full just below it.
    first, _, rest = message.strip().partition("\n")
    return first.strip(), rest.strip()


def showError(parent: QWidget | None, title: str, message: str) -> None:
    """A modal box with the whole failure in it, and one button to dismiss it."""
    logger.warning("%s: %s", title, message)
    text, detail = dialogPartsOf(message)
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(text)
    if detail:
        box.setInformativeText(detail)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    # Paths and command output: worth copying, not retyping.
    box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    box.exec()
