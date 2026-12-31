"""The splash screen, shown while the main window is imported and built.

Qt is ready quickly. Most of the wait at start is importing the main window
(the four tabs, and Qt's multimedia) and building it, and that is several
times longer from a cold disk, the first time after Windows starts. So main.py
puts the splash up first and imports the window afterwards: importing it at
module scope would spend the wait before `main` runs, with nothing to show.

A frameless window of our own rather than Qt's QSplashScreen, as in Image
Search Workbench and NetScope, where QSplashScreen was slow to appear.

Set the environment variable named by `appConfig.noSplashEnvVar` to 1 to
start without it.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPaintEvent,
)
from PySide6.QtWidgets import QApplication, QWidget

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services.translationService import tr, trNoop

tagline = trNoop("Hear Your Own Voice Say Anything You Type")

# The icon's raspberry tile (tools/makeIcons.py), darker, so white text reads on it.
backgroundTop = QColor("#C2306B")
backgroundBottom = QColor("#6E0F38")
titleColour = QColor("#FFFFFF")
subtleColour = QColor("#FFE1EC")

splashWidth, splashHeight = 680, 240
iconSize = 112
iconLeft = 28
cornerRadius = 16
textLeft = iconLeft + iconSize + 24
messageRoom = 40  # along the bottom, for the progress line
taglineGap, versionGap, copyrightGap = 30, 32, 18  # baseline to baseline


def splashDisabled() -> bool:
    return os.environ.get(appConfig.noSplashEnvVar, "") == "1"


def fontOf(pointSize: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setPointSize(pointSize)
    font.setWeight(weight)
    return font


def titleFont() -> QFont:
    return fontOf(20, QFont.Weight.Bold)


def taglineFont() -> QFont:
    return fontOf(13, QFont.Weight.DemiBold)


def smallFont() -> QFont:
    return fontOf(9)


def textBaselines() -> tuple[list[int], float]:
    """Where the four lines of text sit, and the middle of them all.

    The text and the icon are centred on one line, in the room above the
    progress message, measured in the fonts they are drawn in.
    """
    ascent = QFontMetrics(titleFont()).ascent()
    gaps = (taglineGap, versionGap, copyrightGap)
    height = ascent + sum(gaps) + QFontMetrics(smallFont()).descent()
    top = (splashHeight - messageRoom - height) / 2
    baselines = [round(top + ascent)]
    for gap in gaps:
        baselines.append(baselines[-1] + gap)
    return baselines, top + height / 2


class SplashWindow(QWidget):
    """The app's icon and name, with a line of progress along the bottom."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            # Cheap to put up, and kept off the taskbar.
            | Qt.WindowType.SplashScreen,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("splashWindow")
        self.icon = QIcon(str(appConfig.iconFile))
        self.message = ""
        self.resize(splashWidth, splashHeight)
        self.centreOnScreen()

    def centreOnScreen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def showMessage(self, message: str) -> None:
        self.message = message
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        """Straight onto the window, not through a picture of it.

        A picture made at one size is stretched on a display scaled to 150 %,
        and its text goes soft.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        background = QLinearGradient(0, 0, 0, splashHeight)
        background.setColorAt(0.0, backgroundTop)
        background.setColorAt(1.0, backgroundBottom)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(self.rect(), cornerRadius, cornerRadius)

        baselines, middle = textBaselines()
        iconTop = round(middle - iconSize / 2)
        # Paints nothing if the icon file is missing.
        self.icon.paint(painter, QRect(iconLeft, iconTop, iconSize, iconSize))
        self.paintText(painter, baselines)
        painter.end()

    def paintText(self, painter: QPainter, baselines: list[int]) -> None:
        version = tr("Version {version}").format(version=appConfig.appVersion)
        lines = (
            (appConfig.appName, titleFont(), titleColour),
            (tr(tagline), taglineFont(), titleColour),
            (version, smallFont(), subtleColour),
            (appConfig.copyrightHolder, smallFont(), subtleColour),
        )
        for baseline, (text, font, colour) in zip(baselines, lines, strict=True):
            painter.setFont(font)
            painter.setPen(colour)
            painter.drawText(textLeft, baseline, text)
        # Still in the last line's font and colour.
        painter.drawText(iconLeft, splashHeight - 22, self.message)


def makeSplash() -> SplashWindow | None:
    """The splash, already on screen, or None if it is switched off."""
    if splashDisabled():
        return None
    splash = SplashWindow()
    splash.show()
    QApplication.processEvents()  # painted now, not after the imports that follow
    return splash


def report(splash: SplashWindow | None, message: str) -> None:
    """Say what is happening, and let Qt paint it. Brings back a splash that stepped aside."""
    if splash is None:
        return
    splash.showMessage(message)
    splash.show()
    QApplication.processEvents()


def stepAside(splash: SplashWindow | None) -> None:
    """Out of the way of a message box, which the splash would otherwise cover."""
    if splash is not None:
        splash.hide()


def finish(splash: SplashWindow | None, window: QWidget) -> None:
    """Take the splash down once the window is drawn, not a moment before."""
    if splash is None:
        return
    QApplication.processEvents()
    splash.close()
    splash.deleteLater()
    window.raise_()
    window.activateWindow()
