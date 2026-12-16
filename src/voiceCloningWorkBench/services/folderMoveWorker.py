"""Moves folders off the interface thread, so the progress box keeps drawing."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from voiceCloningWorkBench.services import folderService
from voiceCloningWorkBench.services.folderService import FolderMove


class FolderMoveWorker(QThread):
    # list[MoveResult], one per move, in order.
    moved = Signal(list)

    def __init__(self, moves: list[FolderMove], parent: object | None = None) -> None:
        super().__init__(parent)
        self.moves = list(moves)
        self.results: list[folderService.MoveResult] = []

    def run(self) -> None:
        self.results = [folderService.moveContents(move) for move in self.moves]
        self.moved.emit(self.results)
