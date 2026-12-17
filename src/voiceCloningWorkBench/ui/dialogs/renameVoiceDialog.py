"""Asks for a voice's new name, saying as it is typed why a name will not do."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench.services.translationService import tr


class RenameVoiceDialog(QDialog):
    def __init__(
        self,
        currentName: str,
        problemFor: Callable[[str], str | None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.currentName = currentName
        self.problemFor = problemFor
        self.setWindowTitle(tr("Rename Voice"))
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr('New name for "{name}":').format(name=currentName)))
        self.nameEdit = QLineEdit(currentName)
        self.nameEdit.setObjectName("newVoiceNameEdit")
        self.nameEdit.selectAll()
        layout.addWidget(self.nameEdit)
        self.problemLabel = QLabel()
        self.problemLabel.setObjectName("renameProblemLabel")
        self.problemLabel.setWordWrap(True)
        # Room kept for it, so the box does not jump as it comes and goes.
        self.problemLabel.setMinimumHeight(self.problemLabel.fontMetrics().height())
        layout.addWidget(self.problemLabel)
        buttons = QDialogButtonBox()
        self.renameButton = QPushButton(tr("Rename"))
        self.renameButton.setObjectName("renameButton")
        self.renameButton.setDefault(True)
        buttons.addButton(self.renameButton, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QPushButton(tr("Cancel")), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.nameEdit.textChanged.connect(self.checkName)
        self.checkName()

    def newName(self) -> str:
        return " ".join(self.nameEdit.text().split())

    def checkName(self) -> None:
        unchanged = self.newName() == self.currentName
        problem = None if unchanged else self.problemFor(self.nameEdit.text())
        self.problemLabel.setText(problem or "")
        self.renameButton.setEnabled(not unchanged and problem is None)


def askNewName(
    parent: QWidget, currentName: str, problemFor: Callable[[str], str | None]
) -> str | None:
    """The new name, or None if the person cancelled."""
    dialog = RenameVoiceDialog(currentName, problemFor, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.newName()
