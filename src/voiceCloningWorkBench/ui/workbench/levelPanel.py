"""The recording volume, the level meter, and advice on the level, on the Record tab.

Check Level listens to the microphone without recording, so the volume can
be set while speaking and watching the meter. The meter also runs during a
take, and the volume can still be changed then.
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QSlider, QWidget

from voiceCloningWorkBench.services.recording.inputLevel import (
    LevelVerdict,
    MeterBallistics,
    maxVolumeDb,
    minVolumeDb,
)
from voiceCloningWorkBench.services.translationService import tr, trNoop
from voiceCloningWorkBench.ui.widgets.levelMeter import LevelMeter, goodColour, loudColour

verdictTexts = {
    LevelVerdict.silent: trNoop("Waiting for Your Voice"),
    LevelVerdict.quiet: trNoop("Too Quiet - Raise the Volume"),
    LevelVerdict.good: trNoop("Good Level"),
    LevelVerdict.loud: trNoop("Too Loud - Lower the Volume"),
}
verdictColours = {LevelVerdict.good: goodColour, LevelVerdict.loud: loudColour}


def volumeText(volumeDb: int) -> str:
    signed = f"{volumeDb:+d}" if volumeDb else "0"
    return tr("{volume} dB").format(volume=signed)


class LevelPanel(QWidget):
    # Every step of the slider, to apply at once.
    volumeChanged = Signal(int)
    # Once the slider is let go, to remember.
    volumeChosen = Signal(int)
    checkToggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ballistics = MeterBallistics()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel(tr("Volume")), 0, 0)
        self.volumeSlider = QSlider(Qt.Orientation.Horizontal)
        self.volumeSlider.setObjectName("volumeSlider")
        self.volumeSlider.setRange(minVolumeDb, maxVolumeDb)
        self.volumeSlider.setPageStep(3)
        self.volumeSlider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.volumeSlider.setTickInterval(10)
        self.volumeSlider.setToolTip(
            tr(
                "How much this app raises or lowers your microphone. Windows' own "
                "microphone level, in Settings > System > Sound, comes first: if the "
                "meter stays low at the top of this slider, raise that one."
            )
        )
        layout.addWidget(self.volumeSlider, 0, 1)
        self.volumeLabel = QLabel(volumeText(0))
        self.volumeLabel.setObjectName("volumeLabel")
        widest = max(volumeText(minVolumeDb), volumeText(maxVolumeDb), key=len)
        self.volumeLabel.setMinimumWidth(self.volumeLabel.fontMetrics().horizontalAdvance(widest))
        self.volumeLabel.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.volumeLabel, 0, 2)
        self.checkLevelButton = QPushButton(tr("Check Level"))
        self.checkLevelButton.setObjectName("checkLevelButton")
        self.checkLevelButton.setCheckable(True)
        self.checkLevelButton.setToolTip(
            tr("Listen to the microphone without recording, to set the volume before a take.")
        )
        self.fitCheckLevelButton()
        layout.addWidget(self.checkLevelButton, 0, 3)

        # Level with the bar, not with the bar and its scale together. Wraps
        # rather than widen the window, which is what "Niveau d'entrée" did.
        inputLevelLabel = QLabel(tr("Input Level"))
        inputLevelLabel.setWordWrap(True)
        layout.addWidget(inputLevelLabel, 1, 0, Qt.AlignmentFlag.AlignTop)
        self.levelMeter = LevelMeter()
        self.levelMeter.setObjectName("levelMeter")
        self.levelMeter.setAccessibleName(tr("Input Level"))
        layout.addWidget(self.levelMeter, 1, 1, 1, 3)
        self.verdictLabel = QLabel()
        self.verdictLabel.setObjectName("verdictLabel")
        # On one line it set the whole window's minimum width.
        self.verdictLabel.setWordWrap(True)
        layout.addWidget(self.verdictLabel, 2, 1, 1, 3)
        layout.setColumnStretch(1, 1)

        self.volumeSlider.valueChanged.connect(self.onSliderMoved)
        self.volumeSlider.sliderReleased.connect(
            lambda: self.volumeChosen.emit(self.volumeSlider.value())
        )
        self.checkLevelButton.toggled.connect(self.onCheckToggled)
        self.showIdle()

    def fitCheckLevelButton(self) -> None:
        """As wide as its wider label, so pressing it neither moves the row nor
        widens the window's minimum: "Stop Checking" is the longer one in French.
        """
        button = self.checkLevelButton
        widths = []
        for text in (tr("Stop Checking"), tr("Check Level")):
            button.setText(text)
            widths.append(button.sizeHint().width())
        button.setMinimumWidth(max(widths))

    def volumeDb(self) -> int:
        return self.volumeSlider.value()

    def setVolume(self, volumeDb: int) -> None:
        """Show a remembered volume without announcing it as a new choice."""
        self.volumeSlider.blockSignals(True)
        self.volumeSlider.setValue(volumeDb)
        self.volumeSlider.blockSignals(False)
        self.volumeLabel.setText(volumeText(self.volumeSlider.value()))

    def onSliderMoved(self, volumeDb: int) -> None:
        self.volumeLabel.setText(volumeText(volumeDb))
        self.volumeChanged.emit(volumeDb)
        if not self.volumeSlider.isSliderDown():  # the keyboard or a click on the groove
            self.volumeChosen.emit(volumeDb)

    def isChecking(self) -> bool:
        return self.checkLevelButton.isChecked()

    def setChecking(self, checking: bool) -> None:
        """Show whether the level is being checked, without asking for it again."""
        self.checkLevelButton.blockSignals(True)
        self.checkLevelButton.setChecked(checking)
        self.checkLevelButton.blockSignals(False)
        self.showCheckText(checking)

    def onCheckToggled(self, checking: bool) -> None:
        self.showCheckText(checking)
        self.checkToggled.emit(checking)

    def showCheckText(self, checking: bool) -> None:
        self.checkLevelButton.setText(tr("Stop Checking") if checking else tr("Check Level"))

    def showLevel(self, peak: float) -> None:
        reading = self.ballistics.update(peak, time.monotonic())
        self.levelMeter.setReading(reading)
        self.showVerdict(tr(verdictTexts[reading.verdict]), verdictColours.get(reading.verdict))

    def showIdle(self) -> None:
        self.ballistics.reset()
        self.levelMeter.setReading(None)
        self.showVerdict(tr("Press Check Level and Speak to See Your Level"), None)

    def showVerdict(self, text: str, colour) -> None:
        self.verdictLabel.setText(text)
        self.verdictLabel.setStyleSheet(f"color: {colour.name()};" if colour is not None else "")
