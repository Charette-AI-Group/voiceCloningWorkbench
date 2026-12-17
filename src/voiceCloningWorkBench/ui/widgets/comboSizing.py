"""Combo boxes whose longest entry does not set the window's minimum width.

By default a combo box will not shrink below its longest entry. Microphone
names on laptops ("Microphone Array (Intel® Smart Sound Technology for
Digital Microphones)") and the voice list's entries are long enough to make
the window wider than a small screen. Shrunk, the box elides its current
entry; its list still opens wide enough to show every entry whole.
"""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox

# Enough to tell entries apart, elided, when the window is at its narrowest.
shortestEntryShown = 16  # characters


def shrinkToFit(combo: QComboBox) -> None:
    """Let the combo box shrink below its longest entry, down to a few words of it."""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(shortestEntryShown)
