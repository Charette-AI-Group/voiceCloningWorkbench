"""Keeps the French manual in step with the English one and with the app.

Help > User Manual opens the French copy when the interface is French, so a
French page that lags its English page, or names a button the app no longer
shows, is believed just as the English would be.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from voiceCloningWorkBench import appConfig

englishDir = appConfig.manualPath.parent
frenchDir = appConfig.frenchManualPath.parent
englishPages = sorted(path.name for path in englishDir.glob("*.md"))

# Listed in their own language in the Language menu, so the same in both manuals.
sameInEveryLanguage = {"English", "Français"}


def readPage(folder: Path, name: str) -> str:
    return (folder / name).read_text(encoding="utf-8")


def frenchLabels() -> dict[str, str]:
    """English label to French label, without the menu shortcut markers."""
    catalogue = json.loads(
        (appConfig.translationsDir / "fr.json").read_text(encoding="utf-8")
    )
    return {
        english.replace("&", ""): french.replace("&", "")
        for english, french in catalogue.items()
    }


def boldTerms(text: str) -> set[str]:
    return set(re.findall(r"\*\*(.+?)\*\*", text))


def outline(text: str) -> dict[str, int]:
    """How many headings, table rows, numbered steps, bullets and code blocks."""
    lines = text.splitlines()
    return {
        "headings": sum(line.startswith("#") for line in lines),
        "table rows": sum(line.startswith("|") for line in lines),
        "numbered steps": sum(bool(re.match(r"\d+\. ", line)) for line in lines),
        "bullets": sum(line.startswith("- ") for line in lines),
        "code blocks": sum(line.startswith("```") for line in lines),
    }


def headingAnchor(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation gone, hyphens."""
    kept = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return kept.replace(" ", "-")


def anchorsIn(text: str) -> set[str]:
    return {
        headingAnchor(line.lstrip("#"))
        for line in text.splitlines()
        if line.startswith("#")
    }


def testTheFrenchManualHasEveryEnglishPageAndNoOthers() -> None:
    assert englishPages
    assert sorted(path.name for path in frenchDir.glob("*.md")) == englishPages


def testEachManualLinksToTheOther() -> None:
    assert "](fr/README.md)" in readPage(englishDir, "README.md")
    assert "](../README.md)" in readPage(frenchDir, "README.md")


@pytest.mark.parametrize("name", englishPages)
def testEachFrenchPageHasTheSameShapeAsItsEnglishPage(name: str) -> None:
    """A section, step or table row added in English and not in French shows here."""
    assert outline(readPage(frenchDir, name)) == outline(readPage(englishDir, name))


@pytest.mark.parametrize("name", englishPages)
def testTheFrenchPageNamesButtonsAsTheFrenchAppShowsThem(name: str) -> None:
    """Every label the English page names in bold, the French page names in French."""
    labels = frenchLabels()
    frenchBold = boldTerms(readPage(frenchDir, name))
    named = sorted(boldTerms(readPage(englishDir, name)) & labels.keys())
    assert named, "no labels found; is the page still written with bold labels?"

    missing = [
        f"{term} -> {labels[term]}"
        for term in named
        if term not in sameInEveryLanguage and labels[term] not in frenchBold
    ]

    assert missing == []


@pytest.mark.parametrize(
    "folder, name",
    [(folder, name) for folder in (englishDir, frenchDir) for name in englishPages],
)
def testEveryLinkInTheManualLeadsSomewhere(folder: Path, name: str) -> None:
    broken = []
    for target in re.findall(r"\]\(([^)\s]+)\)", readPage(folder, name)):
        if target.startswith(("http://", "https://")):
            continue
        fileName, _, anchor = target.partition("#")
        page = (folder / fileName) if fileName else (folder / name)
        if not page.exists():
            broken.append(target)
        elif anchor and anchor not in anchorsIn(page.read_text(encoding="utf-8")):
            broken.append(target)

    assert broken == []
