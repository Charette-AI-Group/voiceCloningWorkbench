"""At startup, before the window: move folders the user chose to move, then use them.

Moving waits for a fresh start because then nothing has a file open. A move
across drives can take minutes for model files, so it runs on a thread behind
a progress box, and anything that could not move is reported, not dropped.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QProgressDialog, QWidget

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import folderService
from voiceCloningWorkBench.services.folderMoveWorker import FolderMoveWorker
from voiceCloningWorkBench.services.folderService import FolderMove, MoveResult
from voiceCloningWorkBench.services.translationService import tr
from voiceCloningWorkBench.ui.dialogs.errorDialog import showError


def prepareFolders(
    parent: QWidget | None = None, beforeBox: Callable[[], None] = lambda: None
) -> None:
    """Carry out pending moves, then point the app at its folders for this session.

    beforeBox is called before anything opens, so the splash can step aside.
    """
    folderService.followRenamedDefaults()
    moves = folderService.startupMoves()
    if moves:
        beforeBox()
        for result in runFolderMoves(moves, parent):
            reportMove(result, parent)
    for kind, folder, reason in folderService.applyFolders():
        beforeBox()
        showError(
            parent,
            tr("File Locations"),
            tr(
                "The folder for {kind}, {folder}, cannot be used: {reason}\n\nThe app uses "
                "{fallback} until it is available again. To choose another folder, use "
                "Options > File Locations."
            ).format(
                kind=folderService.describeKind(kind),
                folder=folder,
                reason=reason,
                fallback=folderService.folderInUse(kind),
            ),
        )


def runFolderMoves(moves: list[FolderMove], parent: QWidget | None = None) -> list[MoveResult]:
    dialog = QProgressDialog(tr("Moving your files to the new folders..."), "", 0, 0, parent)
    dialog.setWindowTitle(appConfig.appName)
    dialog.setCancelButton(None)  # a move cut short would split a folder in two
    dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    dialog.setMinimumDuration(0)
    worker = FolderMoveWorker(moves)
    worker.moved.connect(dialog.accept)
    worker.start()
    dialog.exec()
    # Escape closes the box early; the move itself still has to finish.
    worker.wait()
    return worker.results


def reportMove(result: MoveResult, parent: QWidget | None) -> None:
    move = result.move
    kind = folderService.describeKind(move.kind)
    if result.error is not None:
        # Nothing moved: keep using the folder the files are still in.
        folderService.keepFolder(move.kind, move.source)
        showError(
            parent,
            tr("File Locations"),
            tr(
                "Could not move the {kind} to {target}: {reason}\n\nThey are still in "
                "{source}, and the app goes on using that folder."
            ).format(kind=kind, target=move.target, reason=result.error, source=move.source),
        )
    elif result.leftBehind:
        showError(
            parent,
            tr("File Locations"),
            tr(
                "Some {kind} were not moved, because {target} already has something with the "
                "same name. They are still in {source}:\n\n{names}"
            ).format(
                kind=kind,
                target=move.target,
                source=move.source,
                names="\n".join(result.leftBehind),
            ),
        )
