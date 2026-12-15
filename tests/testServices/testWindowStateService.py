"""Tests for remembering where the main window was."""

from __future__ import annotations

from PySide6.QtCore import QByteArray

from voiceCloningWorkBench.services import settingsService, windowStateService


def testNothingIsRestoredBeforeTheFirstClose() -> None:
    assert windowStateService.loadWindowGeometry() is None


def testTheGeometryComesBackAsItWasSaved() -> None:
    geometry = QByteArray(b"\x01\xd9\xd0\xcb\x00\x03\x00\x00 some geometry")

    windowStateService.saveWindowGeometry(geometry)

    assert windowStateService.loadWindowGeometry() == geometry


def testAHandEditedValueIsIgnored() -> None:
    """Someone editing settings.ini by hand must not stop the app opening."""
    settingsService.writeValue(windowStateService.geometryKey, "800x600")

    assert windowStateService.loadWindowGeometry() is None


def testAnEmptyValueIsIgnored() -> None:
    windowStateService.saveWindowGeometry(QByteArray())

    assert windowStateService.loadWindowGeometry() is None
