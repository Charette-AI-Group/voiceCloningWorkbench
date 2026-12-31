"""Tests for finding the manual on this disk, and its sections."""

from __future__ import annotations

import pytest

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services.manualService import manualFor, readPage, sectionOf


def testEachInterfaceLanguageHasItsOwnManual() -> None:
    assert manualFor("en") == appConfig.manualPath
    assert manualFor("fr") == appConfig.frenchManualPath
    for language in ("en", "fr"):
        assert readPage(manualFor(language)).startswith("# Voice Cloning Workbench")


@pytest.mark.parametrize(
    "heading, section",
    [
        ("Setting the volume", "setting-the-volume"),
        ("Régler le volume", "régler-le-volume"),
        ("3. A voice model", "3-a-voice-model"),
        ("Where's the file?", "wheres-the-file"),
    ],
)
def testSectionsAreNamedAsGitHubNamesThem(heading: str, section: str) -> None:
    """So a link works the same on GitHub and in the app."""
    assert sectionOf(heading) == section
