"""Options > File Locations: where recordings, cloned voices, samples and models are kept."""

from __future__ import annotations

from functools import partial
from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QFileDialog, QMenu, QMessageBox, QWidget

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import folderService
from voiceCloningWorkBench.services.folderService import FolderChange
from voiceCloningWorkBench.services.translationService import tr, trNoop

menuLabels = {
    folderService.recordingsKind: trNoop("O&riginal Voices..."),
    folderService.voicesKind: trNoop("&Cloned Voices..."),
    folderService.samplesKind: trNoop("&Generated Samples..."),
    folderService.favoritesKind: trNoop("&Favorite Samples..."),
    folderService.modelsKind: trNoop("&Models..."),
}
dialogTitles = {
    folderService.recordingsKind: trNoop("Original Voices Folder"),
    folderService.voicesKind: trNoop("Cloned Voices Folder"),
    folderService.samplesKind: trNoop("Generated Samples Folder"),
    folderService.favoritesKind: trNoop("Favorite Samples Folder"),
    folderService.modelsKind: trNoop("Models Folder"),
}

restartNow = "restartNow"
later = "later"


class FoldersMenu(QMenu):
    # Guidance and outcomes for the status bar.
    statusMessage = Signal(str)
    # The user chose to restart now so a new folder takes effect.
    restartRequested = Signal()
    # A failure, for a dialog: title and message.
    errorMessage = Signal(str, str)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(tr("&File Locations"), parent)
        self.setToolTipsVisible(True)
        self.folderActions = {}
        for kind in folderService.folderKinds:
            action = self.addAction(tr(menuLabels[kind]))
            action.triggered.connect(partial(self.onChooseFolder, kind))
            self.folderActions[kind] = action
        self.addSeparator()
        self.openAction = self.addAction(tr("&Open App Folder"))
        self.openAction.setObjectName("openAppFolderAction")
        self.openAction.triggered.connect(self.onOpenAppFolder)
        self.aboutToShow.connect(self.refreshToolTips)
        self.refreshToolTips()

    def refreshToolTips(self) -> None:
        """Each item shows the folder in use, and the one coming at the next start."""
        self.openAction.setToolTip(str(appConfig.dataRootDir))
        for kind, action in self.folderActions.items():
            inUse = folderService.folderInUse(kind)
            chosen = folderService.loadFolder(kind)
            if folderService.normalized(chosen) == folderService.normalized(inUse):
                action.setToolTip(str(inUse))
            else:
                action.setToolTip(
                    tr("{inUse}\nFrom the next start: {chosen}").format(inUse=inUse, chosen=chosen)
                )

    def onOpenAppFolder(self) -> None:
        """Show Documents\\Voice Cloning Workbench in File Explorer."""
        try:
            folder = folderService.appFolder()
        except OSError as exc:
            self.errorMessage.emit(
                tr("File Locations"),
                tr("Could not open {folder}: {reason}").format(
                    folder=appConfig.dataRootDir, reason=exc
                ),
            )
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            self.errorMessage.emit(
                tr("File Locations"),
                tr("Could not open {folder} in File Explorer.").format(folder=folder),
            )

    def onChooseFolder(self, kind: str) -> None:
        chosen = self.askForFolder(kind)
        if chosen is not None:
            self.useFolder(kind, chosen)

    def askForFolder(self, kind: str) -> Path | None:
        folder = QFileDialog.getExistingDirectory(
            self.parentWidget(), tr(dialogTitles[kind]), str(folderService.loadFolder(kind))
        )
        return Path(folder) if folder else None

    def useFolder(self, kind: str, chosen: Path) -> None:
        change = folderService.planFolderChange(kind, chosen)
        if change.problem:
            self.statusMessage.emit(change.problem)
            return
        if change.unchanged:
            self.statusMessage.emit(
                tr("{folder} is already the folder for {kind}.").format(
                    folder=chosen, kind=folderService.describeKind(kind)
                )
            )
            return
        if folderService.normalized(chosen) == folderService.normalized(change.inUse):
            # Changed their mind before restarting: back to the folder in use.
            folderService.chooseFolder(kind, chosen, moveFrom=None)
            self.statusMessage.emit(
                tr("The app keeps using {folder} for {kind}.").format(
                    folder=chosen, kind=folderService.describeKind(kind)
                )
            )
            return
        answer, move = self.confirmChange(change)
        if answer is None:
            return
        folderService.chooseFolder(kind, chosen, change.inUse if move else None)
        self.refreshToolTips()
        if answer == restartNow:
            self.restartRequested.emit()
        else:
            self.statusMessage.emit(nextStartMessage(kind, chosen))

    def confirmChange(self, change: FolderChange) -> tuple[str | None, bool]:
        """(restartNow, later or None for cancel, and whether to move the old contents)."""
        kind = folderService.describeKind(change.kind)
        box = QMessageBox(self.parentWidget())
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(tr("File Locations"))
        # Paths on lines of their own: they cannot wrap, and a tick box never does.
        box.setText(
            tr("Keep {kind} in this folder from now on?\n\n{folder}").format(
                kind=kind, folder=change.chosen
            )
        )
        box.setInformativeText(
            tr("The folder used now is:\n{current}\n\nThe app restarts to switch folders.").format(
                current=change.inUse
            )
        )
        moveCheck = None
        if change.movableItems:
            if change.movableItems == 1:
                text = tr("Move the item in the folder used now there too")
            else:
                text = tr("Move the {count} items in the folder used now there too")
            moveCheck = QCheckBox(text.format(count=change.movableItems))
            moveCheck.setChecked(True)
            box.setCheckBox(moveCheck)
        restartButton = box.addButton(tr("Restart Now"), QMessageBox.ButtonRole.AcceptRole)
        laterButton = box.addButton(tr("Later"), QMessageBox.ButtonRole.ActionRole)
        cancelButton = box.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(restartButton)
        box.setEscapeButton(cancelButton)
        box.exec()
        move = moveCheck is not None and moveCheck.isChecked()
        clicked = box.clickedButton()
        if clicked is restartButton:
            return restartNow, move
        if clicked is laterButton:
            return later, move
        return None, False


def nextStartMessage(kind: str, folder: Path) -> str:
    return tr("The folder for {kind} becomes {folder} when the app next starts.").format(
        kind=folderService.describeKind(kind), folder=folder
    )
