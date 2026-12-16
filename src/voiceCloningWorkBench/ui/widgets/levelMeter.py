"""A level meter: a bar from -60 dB to 0 dB, with the band a good take's peaks fall in.

The bar rises with each peak and falls back smoothly; a thin marker stays a
moment on the loudest recent peak. The shading shows where to aim: green for
a good level, red where the sound starts to be cut off.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPalette, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from voiceCloningWorkBench.services.recording.inputLevel import (
    MeterReading,
    floorDb,
    goodFromDb,
    loudFromDb,
    meterFraction,
)

# Readable on the light theme and the dark one alike.
goodColour = QColor(46, 160, 80)
loudColour = QColor(214, 69, 69)
barHeight = 16
tickStepDb = 10
tickLength = 4


class LevelMeter(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.reading: MeterReading | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setReading(self, reading: MeterReading | None) -> None:
        """None when the microphone is not being listened to."""
        self.reading = reading
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(320, barHeight + tickLength + self.fontMetrics().height() + 2)

    def minimumSizeHint(self) -> QSize:
        return QSize(160, self.sizeHint().height())

    def barRect(self) -> QRectF:
        margin = self.fontMetrics().horizontalAdvance("-60") / 2
        return QRectF(margin, 0.5, self.width() - 2 * margin - 1, barHeight)

    def xOf(self, levelDb: float) -> float:
        bar = self.barRect()
        return bar.left() + meterFraction(levelDb) * bar.width()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bar = self.barRect()
        palette = self.palette()
        painter.fillRect(bar, palette.color(QPalette.ColorRole.Base))
        self.paintZones(painter, bar)
        if self.reading is not None:
            self.paintLevel(painter, bar, self.reading)
        painter.setPen(QPen(palette.color(QPalette.ColorRole.Mid), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(bar)
        self.paintScale(painter, bar)

    def paintZones(self, painter: QPainter, bar: QRectF) -> None:
        """Where a good take's peaks belong, and where the sound is cut off."""
        zones = ((goodFromDb, loudFromDb, goodColour), (loudFromDb, 0.0, loudColour))
        for fromDb, toDb, colour in zones:
            shade = QColor(colour)
            shade.setAlpha(45)
            left, right = self.xOf(fromDb), self.xOf(toDb)
            painter.fillRect(QRectF(left, bar.top(), right - left, bar.height()), shade)

    def paintLevel(self, painter: QPainter, bar: QRectF, reading: MeterReading) -> None:
        quiet = QColor(goodColour)
        quiet.setAlpha(140)
        # Fixed to the scale, so the colour at the bar's tip tells the zone.
        gradient = QLinearGradient(bar.left(), 0, bar.right(), 0)
        good, loud = meterFraction(goodFromDb), meterFraction(loudFromDb)
        gradient.setColorAt(0.0, quiet)
        gradient.setColorAt(good - 0.001, quiet)
        gradient.setColorAt(good, goodColour)
        gradient.setColorAt(loud - 0.001, goodColour)
        gradient.setColorAt(loud, loudColour)
        gradient.setColorAt(1.0, loudColour)
        width = self.xOf(reading.levelDb) - bar.left()
        if width > 0:
            painter.fillRect(QRectF(bar.left(), bar.top(), width, bar.height()), gradient)
        if reading.markerDb > floorDb:
            x = self.xOf(reading.markerDb)
            colour = self.palette().color(QPalette.ColorRole.WindowText)
            if reading.markerDb >= loudFromDb:
                colour = loudColour
            painter.setPen(QPen(colour, 2))
            painter.drawLine(QPointF(x, bar.top() + 1), QPointF(x, bar.bottom() - 1))

    def paintScale(self, painter: QPainter, bar: QRectF) -> None:
        metrics = self.fontMetrics()
        textColour = self.palette().color(QPalette.ColorRole.PlaceholderText)
        painter.setPen(QPen(textColour, 1))
        top = bar.bottom()
        for levelDb in range(int(floorDb), 1, tickStepDb):
            x = self.xOf(levelDb)
            painter.drawLine(QPointF(x, top), QPointF(x, top + tickLength))
            label = str(levelDb)
            width = metrics.horizontalAdvance(label)
            baseline = top + tickLength + metrics.ascent()
            painter.drawText(QPointF(x - width / 2, baseline), label)
