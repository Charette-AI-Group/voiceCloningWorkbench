"""The samples spoken so far, to play one after another, describe, keep and delete.

Both Generated Samples and the user's Favorite Samples are listed, so a
new sample can be held up against one kept from before.
"""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.spokenSample import SpokenSample
from voiceCloningWorkBench.services.backgroundTask import runInBackground
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.recording.audioPlayer import AudioPlayer
from voiceCloningWorkBench.services.recording.recordingService import formatDuration
from voiceCloningWorkBench.services.samples import sampleLibraryService
from voiceCloningWorkBench.services.translationService import tr, trNoop
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView

favoriteMark = "★"  # a black star
(
    favoriteColumn,
    madeColumn,
    voiceColumn,
    modelColumn,
    languageColumn,
    lengthColumn,
    descriptionColumn,
    textColumn,
) = range(8)
columnTitles = (
    favoriteMark,
    trNoop("Made"),
    trNoop("Voice"),
    trNoop("Model"),
    trNoop("Language"),
    trNoop("Length"),
    trNoop("Description"),
    trNoop("Text"),
)
columnWidths = {voiceColumn: 120, modelColumn: 130, languageColumn: 90, descriptionColumn: 200}


def sampleRow(sample: SpokenSample) -> list[str]:
    details = sample.details
    info = engineRegistry.infoFor(details.engineId)
    model = info.displayName if info else details.engineId
    language = tr(info.languageName(details.language)) if info else details.language
    date, _separator, time = details.createdAt.partition("T")
    return [
        favoriteMark if sample.favorite else "",
        f"{date} {time[:5]}".strip(),
        details.voiceName,
        model,
        language,
        formatDuration(sample.durationSeconds),
        details.description,
        " ".join(details.text.split()),
    ]


class SampleItem(QTreeWidgetItem):
    """A row that sorts by time and length as such, not as text."""

    def __init__(self, sample: SpokenSample) -> None:
        super().__init__(sampleRow(sample))
        self.sample = sample
        self.setToolTip(textColumn, sample.details.text)
        self.setToolTip(madeColumn, str(sample.path))
        self.setToolTip(favoriteColumn, tr("In Favorite Samples") if sample.favorite else "")

    def setSample(self, sample: SpokenSample) -> None:
        self.sample = sample
        for column, text in enumerate(sampleRow(sample)):
            self.setText(column, text)

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        if not isinstance(other, SampleItem):
            return super().__lt__(other)
        column = self.treeWidget().sortColumn() if self.treeWidget() else madeColumn
        if column == madeColumn:
            return self.sample.details.createdAt < other.sample.details.createdAt
        if column == lengthColumn:
            return self.sample.durationSeconds < other.sample.durationSeconds
        return self.text(column).casefold() < other.text(column).casefold()


class SamplesPanel(ReportingView):
    # The text of a sample, to speak again with another voice or language.
    textChosen = Signal(str)

    def __init__(self, player: AudioPlayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.player = player
        # The sample the description box belongs to.
        self.shownSample: SpokenSample | None = None
        # Descriptions still being written, so a refresh meanwhile does not undo them.
        self.pendingDescriptions: dict[Path, str] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.buildGroup())
        self.connectSignals()
        self.refresh()

    def buildGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Spoken Samples"))
        layout = QVBoxLayout(group)
        self.sampleTree = QTreeWidget()
        self.sampleTree.setObjectName("sampleTree")
        self.sampleTree.setHeaderLabels([tr(title) for title in columnTitles])
        self.sampleTree.headerItem().setToolTip(favoriteColumn, tr("In Favorite Samples"))
        self.sampleTree.setRootIsDecorated(False)
        self.sampleTree.setUniformRowHeights(True)
        self.sampleTree.setAllColumnsShowFocus(True)
        self.sampleTree.setSortingEnabled(True)
        self.sampleTree.sortByColumn(madeColumn, Qt.SortOrder.DescendingOrder)
        header = self.sampleTree.header()
        for column in (favoriteColumn, madeColumn, lengthColumn):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        for column, width in columnWidths.items():
            self.sampleTree.setColumnWidth(column, width)
        layout.addWidget(self.sampleTree, 1)

        form = QFormLayout()
        self.descriptionEdit = QLineEdit()
        self.descriptionEdit.setObjectName("sampleDescriptionEdit")
        self.descriptionEdit.setPlaceholderText(
            tr('A note to tell this sample apart, such as "British accent"')
        )
        form.addRow(tr("Description"), self.descriptionEdit)
        self.textLabel = QLabel()
        self.textLabel.setObjectName("sampleTextLabel")
        self.textLabel.setWordWrap(True)
        self.textLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(tr("Text"), self.textLabel)
        layout.addLayout(form)
        layout.addLayout(self.buildButtonRow())
        return group

    def buildButtonRow(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.playButton = QPushButton(tr("Play"))
        self.playButton.setObjectName("playSampleButton")
        self.stopButton = QPushButton(tr("Stop"))
        self.stopButton.setObjectName("stopSampleButton")
        self.useTextButton = QPushButton(tr("Use This Text"))
        self.useTextButton.setObjectName("useSampleTextButton")
        self.useTextButton.setToolTip(tr("Put this sample's text back in the box above"))
        self.saveButton = QPushButton(tr("Save As..."))
        self.saveButton.setObjectName("saveSampleButton")
        self.saveButton.setToolTip(tr("Keep a copy in Favorite Samples, or in a folder you choose"))
        self.deleteButton = QPushButton(tr("Delete"))
        self.deleteButton.setObjectName("deleteSampleButton")
        for button in (
            self.playButton,
            self.stopButton,
            self.useTextButton,
            self.saveButton,
            self.deleteButton,
        ):
            row.addWidget(button)
        row.addStretch()
        return row

    def connectSignals(self) -> None:
        self.sampleTree.currentItemChanged.connect(lambda *_: self.onSampleChanged())
        self.sampleTree.itemActivated.connect(lambda *_: self.onPlayClicked())
        self.descriptionEdit.editingFinished.connect(self.commitDescription)
        self.playButton.clicked.connect(self.onPlayClicked)
        self.stopButton.clicked.connect(self.player.stop)
        self.useTextButton.clicked.connect(self.onUseTextClicked)
        self.saveButton.clicked.connect(self.onSaveClicked)
        self.deleteButton.clicked.connect(self.onDeleteClicked)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt's name
        super().showEvent(event)
        self.refresh()  # samples copied in or deleted in File Explorer meanwhile

    # Listing -------------------------------------------------------------

    def refresh(self, select: Path | None = None) -> None:
        current = self.selectedSample()
        select = select or (current.path if current else None)
        self.commitDescription()
        samples = sampleLibraryService.listSamples(appConfig.samplesDir, appConfig.favoritesDir)
        self.sampleTree.blockSignals(True)
        self.sampleTree.clear()
        chosen: SampleItem | None = None
        for sample in samples:
            pending = self.pendingDescriptions.get(sample.path)
            if pending is not None:
                sample = replace(sample, details=replace(sample.details, description=pending))
            item = SampleItem(sample)
            self.sampleTree.addTopLevelItem(item)
            if select is not None and sample.path == select:
                chosen = item
        self.sampleTree.setCurrentItem(chosen or self.sampleTree.topLevelItem(0))
        self.sampleTree.blockSignals(False)
        self.onSampleChanged()

    def selectedSample(self) -> SpokenSample | None:
        item = self.sampleTree.currentItem()
        return item.sample if isinstance(item, SampleItem) else None

    def itemFor(self, path: Path) -> SampleItem | None:
        for index in range(self.sampleTree.topLevelItemCount()):
            item = self.sampleTree.topLevelItem(index)
            if isinstance(item, SampleItem) and item.sample.path == path:
                return item
        return None

    def onSampleChanged(self) -> None:
        self.commitDescription()
        sample = self.selectedSample()
        self.shownSample = sample
        self.descriptionEdit.setText(sample.details.description if sample else "")
        if sample is None:
            empty = self.sampleTree.topLevelItemCount() == 0
            self.textLabel.setText(
                tr("Each sample you speak is listed here, newest first.") if empty else ""
            )
        else:
            self.textLabel.setText(
                sample.details.text or tr("This file does not say what text it speaks.")
            )
        self.updateButtons()

    def updateButtons(self) -> None:
        sample = self.selectedSample()
        for widget in (self.playButton, self.saveButton, self.deleteButton, self.descriptionEdit):
            widget.setEnabled(sample is not None)
        self.useTextButton.setEnabled(sample is not None and bool(sample.details.text))

    # Actions -------------------------------------------------------------

    def playNew(self, path: Path) -> None:
        """Select a sample just spoken, and play it."""
        self.refresh(select=path)
        self.player.play(path)

    def onPlayClicked(self) -> None:
        sample = self.selectedSample()
        if sample is None:
            self.reportStatus(tr("Choose a sample to play."))
            return
        self.player.play(sample.path)
        self.reportStatus(tr("Playing {name}.").format(name=sample.name))

    def onUseTextClicked(self) -> None:
        sample = self.selectedSample()
        if sample is not None and sample.details.text:
            self.textChosen.emit(sample.details.text)

    def commitDescription(self) -> None:
        """Write the description box into the sample it belongs to, if it changed."""
        sample = self.shownSample
        if sample is None:
            return
        description = " ".join(self.descriptionEdit.text().split())
        if description == sample.details.description:
            return
        if getattr(self.player, "currentPath", None) == sample.path:
            self.player.stop()  # Windows will not replace a file a player has open
        described = replace(sample, details=replace(sample.details, description=description))
        self.shownSample = described
        self.pendingDescriptions[sample.path] = description
        item = self.itemFor(sample.path)
        if item is not None:
            item.setSample(described)
        runInBackground(
            sampleLibraryService.describeSample,
            sample,
            description,
            onSuccess=lambda _sample: self.onDescribed(sample.path, None),
            onFailure=lambda reason: self.onDescribed(sample.path, reason),
        )

    def onDescribed(self, path: Path, failure: str | None) -> None:
        self.pendingDescriptions.pop(path, None)
        if failure is None:
            self.reportStatus(tr("Saved the description of {name}.").format(name=path.name))
            return
        self.refresh()  # back to what the file holds
        message = tr("Could not save the description in {path}.\n\n{reason}")
        self.reportError(tr("Sample Description"), message.format(path=path, reason=failure))

    def onSaveClicked(self) -> None:
        sample = self.selectedSample()
        if sample is None:
            return
        try:
            # Made at startup, but it may have been deleted since.
            appConfig.favoritesDir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass  # the dialog opens somewhere else, and the person chooses
        target = self.askSavePath(
            appConfig.favoritesDir / sampleLibraryService.favoriteFileName(sample)
        )
        if target is None:
            return
        runInBackground(
            shutil.copyfile,
            sample.path,
            target,
            onSuccess=lambda _result: self.onSaved(target),
            onFailure=lambda reason: self.reportError(
                tr("Save Sample"),
                tr("Could not save the sample to {path}.\n\n{reason}").format(
                    path=target, reason=reason
                ),
            ),
        )

    def askSavePath(self, suggested: Path) -> Path | None:
        """Kept a method so tests can answer for the person."""
        target, _filter = QFileDialog.getSaveFileName(
            self, tr("Save Sample As"), str(suggested), tr("WAV Audio (*.wav)")
        )
        return Path(target) if target else None

    def onSaved(self, target: Path) -> None:
        self.refresh(select=target)
        self.reportStatus(tr("Saved {path}.").format(path=target))

    def onDeleteClicked(self) -> None:
        sample = self.selectedSample()
        if sample is None or not self.confirmDelete(sample):
            return
        self.player.stop()
        try:
            sampleLibraryService.deleteSample(sample)
        except OSError as exc:
            self.reportError(
                tr("Delete Sample"),
                tr("Could not delete {path}.\n\n{reason}").format(path=sample.path, reason=exc),
            )
            return
        self.shownSample = None  # nothing left to write a description into
        self.refresh()
        self.reportStatus(tr("Deleted {name}.").format(name=sample.name))

    def confirmDelete(self, sample: SpokenSample) -> bool:
        answer = QMessageBox.question(
            self,
            tr("Delete Sample"),
            tr("Delete {name}? This cannot be undone.").format(name=sample.name),
        )
        return answer == QMessageBox.StandardButton.Yes
