"""Where the main window was, so the next launch opens it there again.

Qt's own saveGeometry data is stored rather than separate numbers: as well as
the position and size it records which screen the window was on and whether
it was maximized, and restoreGeometry pulls a window back onto the visible
screens when the monitor it was on has gone.
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray

from voiceCloningWorkBench.services import settingsService

geometryKey = "window/geometry"


def loadWindowGeometry() -> QByteArray | None:
    """What saveWindowGeometry stored last, or None before the first close."""
    value = settingsService.openSettings().value(geometryKey)
    if isinstance(value, (bytes, bytearray)):
        value = QByteArray(value)
    if isinstance(value, QByteArray) and not value.isEmpty():
        return value
    return None


def saveWindowGeometry(geometry: QByteArray) -> None:
    settingsService.writeValue(geometryKey, geometry)
