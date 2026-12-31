"""Tests for the size of the manual's text, as the reader last chose it."""

from __future__ import annotations

import pytest

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import manualTextSize, settingsService


def testItStartsAtTheUsualSize() -> None:
    assert manualTextSize.loadTextSize() == appConfig.manualTextSize


def testTheSizeChosenIsRemembered() -> None:
    manualTextSize.saveTextSize(17)

    assert manualTextSize.loadTextSize() == 17


@pytest.mark.parametrize("stored, end", [(400, 1), (1, 0)])
def testASavedSizeOutOfRangeIsBroughtBackIntoIt(stored: int, end: int) -> None:
    """Text nobody can read, from an edited settings file, would hide the way back."""
    settingsService.writeValue(manualTextSize.settingsKey, stored)

    assert manualTextSize.loadTextSize() == appConfig.manualTextSizeRange[end]


def testAnUnreadableSavedSizeFallsBackToTheUsualOne() -> None:
    settingsService.writeValue(manualTextSize.settingsKey, "huge")

    assert manualTextSize.loadTextSize() == appConfig.manualTextSize
