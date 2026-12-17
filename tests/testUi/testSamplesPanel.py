"""The list of spoken samples on the Test Voice tab."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import sinePcm
from PySide6.QtCore import Qt

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.spokenSample import SampleDetails
from voiceCloningWorkBench.services.recording.wavFile import writeWav
from voiceCloningWorkBench.services.samples import sampleLibraryService
from voiceCloningWorkBench.services.samples.sampleFile import readDetails, writeDetails
from voiceCloningWorkBench.ui.workbench.samplesPanel import (
    SamplesPanel,
    descriptionColumn,
    favoriteColumn,
    lengthColumn,
)


class Player:
    def __init__(self) -> None:
        self.played: list[Path] = []
        self.stops = 0
        self.currentPath: Path | None = None

    def play(self, path: Path) -> None:
        self.played.append(path)
        self.currentPath = path

    def stop(self) -> None:
        self.stops += 1


def makeSample(
    name: str,
    time: str,
    text: str = "Bonjour.",
    description: str = "",
    folder: Path | None = None,
    seconds: float = 0.5,
) -> Path:
    path = writeWav((folder or appConfig.samplesDir) / name, sinePcm(seconds), 24000, 1)
    details = SampleDetails(
        text=text,
        description=description,
        voiceName="Ma voix",
        voiceId="ma-voix",
        engineId="xtts-v2",
        language="fr",
        createdAt=f"2026-12-16T{time}",
    )
    writeDetails(path, details)
    return path


@pytest.fixture
def player() -> Player:
    return Player()


@pytest.fixture
def makePanel(qtbot, player):
    def make() -> SamplesPanel:
        panel = SamplesPanel(player)
        qtbot.addWidget(panel)
        panel.errors = []
        panel.errorMessage.connect(lambda title, message: panel.errors.append((title, message)))
        return panel

    return make


def rows(panel: SamplesPanel, column: int) -> list[str]:
    tree = panel.sampleTree
    return [tree.topLevelItem(index).text(column) for index in range(tree.topLevelItemCount())]


def select(panel: SamplesPanel, path: Path) -> None:
    panel.sampleTree.setCurrentItem(panel.itemFor(path))


def testWithNoSamplesTheListSaysWhatWillAppearThere(makePanel) -> None:
    panel = makePanel()

    assert panel.sampleTree.topLevelItemCount() == 0
    assert "listed here" in panel.textLabel.text()
    assert not panel.playButton.isEnabled()
    assert not panel.saveButton.isEnabled()
    assert not panel.descriptionEdit.isEnabled()


def testSamplesAndFavoritesAreListedNewestFirstWithTheirDetails(makePanel) -> None:
    makeSample("a.wav", "09:00:00", "Hello!", "Accent anglais")
    makeSample("b.wav", "11:00:00", "Hallo!", seconds=1.5)
    makeSample("Kept.wav", "10:00:00", folder=appConfig.favoritesDir)

    panel = makePanel()

    assert rows(panel, descriptionColumn) == ["", "", "Accent anglais"]
    assert rows(panel, favoriteColumn) == ["", "★", ""]
    assert panel.sampleTree.topLevelItem(0).text(4) == "French"
    assert panel.selectedSample().path.name == "b.wav"  # the newest is ready to play
    assert panel.textLabel.text() == "Hallo!"


def testLengthsSortAsTimesNotAsText(makePanel) -> None:
    makeSample("long.wav", "09:00:00", seconds=10.0)
    makeSample("short.wav", "10:00:00", seconds=2.0)
    panel = makePanel()

    panel.sampleTree.sortByColumn(lengthColumn, Qt.SortOrder.AscendingOrder)

    assert rows(panel, lengthColumn) == ["0:02", "0:10"]  # as text, "0:10" < "0:02"


def testOneSampleAfterAnotherCanBePlayedToCompareThem(makePanel, player) -> None:
    first = makeSample("a.wav", "09:00:00", "Hello!")
    second = makeSample("b.wav", "10:00:00", "Hallo!")
    panel = makePanel()

    panel.playButton.click()
    select(panel, first)
    panel.sampleTree.itemActivated.emit(panel.sampleTree.currentItem(), 0)  # double-click

    assert player.played == [second, first]
    assert panel.textLabel.text() == "Hello!"


def testUseThisTextOffersTheSamplesTextToSpeakAgain(makePanel) -> None:
    makeSample("a.wav", "09:00:00", "Bonjour ! Voilà l'été.")
    panel = makePanel()
    chosen: list[str] = []
    panel.textChosen.connect(chosen.append)

    panel.useTextButton.click()

    assert chosen == ["Bonjour ! Voilà l'été."]


def testADescriptionIsWrittenIntoTheSampleItself(qtbot, makePanel, player) -> None:
    path = makeSample("a.wav", "09:00:00")
    panel = makePanel()
    panel.playButton.click()
    stopsBefore = player.stops

    panel.descriptionEdit.setText("Accent anglais")
    panel.descriptionEdit.editingFinished.emit()

    qtbot.waitUntil(lambda: readDetails(path)[0].description == "Accent anglais")
    assert rows(panel, descriptionColumn) == ["Accent anglais"]
    assert player.stops > stopsBefore  # let go of the file first, or Windows refuses
    qtbot.waitUntil(lambda: not panel.pendingDescriptions)


def testMovingToAnotherSampleKeepsTheDescriptionTyped(qtbot, makePanel) -> None:
    first = makeSample("a.wav", "09:00:00")
    second = makeSample("b.wav", "10:00:00")
    panel = makePanel()

    panel.descriptionEdit.setText("Le meilleur")
    select(panel, first)

    qtbot.waitUntil(lambda: readDetails(second)[0].description == "Le meilleur")
    assert readDetails(first)[0].description == ""
    assert panel.descriptionEdit.text() == ""  # now the first one's
    qtbot.waitUntil(lambda: not panel.pendingDescriptions)


def testADescriptionThatCannotBeSavedIsReported(qtbot, makePanel, monkeypatch) -> None:
    makeSample("a.wav", "09:00:00")
    panel = makePanel()

    def refuse(sample, description):
        raise PermissionError(32, "being used by another process")

    monkeypatch.setattr(sampleLibraryService, "describeSample", refuse)
    panel.descriptionEdit.setText("Accent anglais")
    panel.descriptionEdit.editingFinished.emit()

    qtbot.waitUntil(lambda: bool(panel.errors))
    assert panel.errors[0][0] == "Sample Description"
    assert "being used by another process" in panel.errors[0][1]
    assert rows(panel, descriptionColumn) == [""]  # back to what the file holds


def testSaveAsStartsInFavoriteSamplesUnderTheDescription(qtbot, makePanel) -> None:
    makeSample("ma-voix-20261216-090000.wav", "09:00:00", description="Accent anglais")
    panel = makePanel()
    suggested: list[Path] = []

    def answer(path: Path) -> Path:
        suggested.append(path)
        return path

    panel.askSavePath = answer
    panel.saveButton.click()

    kept = appConfig.favoritesDir / "Accent anglais.wav"
    assert suggested == [kept]
    qtbot.waitUntil(lambda: panel.selectedSample() is not None and panel.selectedSample().favorite)
    assert panel.selectedSample().path == kept
    assert readDetails(kept)[0].description == "Accent anglais"  # the details went too


def testCancellingSaveAsCopiesNothing(makePanel) -> None:
    makeSample("a.wav", "09:00:00")
    panel = makePanel()
    panel.askSavePath = lambda path: None

    panel.saveButton.click()

    assert list(appConfig.favoritesDir.glob("*.wav")) == []


@pytest.mark.parametrize("confirmed", [True, False])
def testDeletingASampleAsksFirst(makePanel, confirmed: bool) -> None:
    path = makeSample("a.wav", "09:00:00")
    panel = makePanel()
    panel.confirmDelete = lambda sample: confirmed

    panel.deleteButton.click()

    assert path.exists() is not confirmed
    assert panel.sampleTree.topLevelItemCount() == (0 if confirmed else 1)
