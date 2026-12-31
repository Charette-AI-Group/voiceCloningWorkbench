"""The user manual on this disk: which copy to open, and its pages and sections.

A page is a Markdown file. A section is named the way GitHub names a heading's
anchor, "Setting the volume" being setting-the-volume, so the manual's links
work on GitHub and in the app alike.
"""

from __future__ import annotations

import re
from pathlib import Path

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services.translationService import frenchCode


def manualFor(language: str) -> Path:
    """The manual's first page in the interface language."""
    return appConfig.frenchManualPath if language == frenchCode else appConfig.manualPath


def readPage(page: Path) -> str:
    """A page's Markdown; raises OSError if it cannot be read."""
    return page.read_text(encoding="utf-8")


def sectionOf(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
