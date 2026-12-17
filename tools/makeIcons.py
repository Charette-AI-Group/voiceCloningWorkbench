"""Draw Voice Cloning Workbench's application icon, the way Image Search Workbench draws its own.

The icon is drawn with QPainter *at each size* rather than scaled down from
one large rendering, because a 16 px icon shrunk from 256 px is mush - its
strokes fall below a pixel and the shape stops reading. Each size thickens
its strokes and drops detail as it shrinks.

The artwork is the app in one picture: a studio microphone - the voice you
record - beside a waveform, played once in white and then again, the same
shape, in gold: the copy the model learns to speak. On a raspberry tile, so
it is not taken for one of the group's indigo or violet apps, the orange
Image Search Workbench or the teal File Rename Processing Workbench. Small
sizes keep the microphone and one bar of each colour, on whole pixels.

    python tools/makeIcons.py

Writes ``src/voiceCloningWorkBench/resources/voiceCloningWorkBench.ico``
(16 to 256 px) and a 1024 px PNG of the same drawing. The app finds them
through ``appConfig``, never by path.
"""

from __future__ import annotations

import math
import os
import struct
import sys
from pathlib import Path

# Before any QApplication exists: draw on the real platform, not offscreen.
os.environ.pop("QT_QPA_PLATFORM", None)

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / "src"))
outputDir = repo / "src" / "voiceCloningWorkBench" / "resources"
stem = "voiceCloningWorkBench"

from PySide6.QtCore import QBuffer, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

# What a .ico carries: 16 is the title bar and taskbar, 256 the extra-large
# view in Explorer; the sizes between are what Windows picks at other DPIs.
iconSizes = (16, 24, 32, 48, 64, 128, 256)

tileTop = QColor("#F0508E")
tileBottom = QColor("#8E1449")
micColour = QColor("#FFFFFF")
grilleColour = QColor("#A61D58")  # the tile's own colour, showing through the grille
shadowColour = QColor(60, 0, 25, 60)
voiceColour = QColor("#FFFFFF")  # the voice as recorded
cloneColour = QColor("#FFD447")  # the same voice, spoken by the model

# One phrase of the waveform: each bar's height, as a share of the tallest.
# The copy repeats it exactly, so the two halves read as the same voice.
phrase = (0.48, 1.0, 0.68)
# The space between the voice and its copy, beyond the usual space between
# two bars, as a share of the distance from one bar to the next.
phraseGap = 0.7


def roundPen(colour: QColor, width: float) -> QPen:
    pen = QPen(QBrush(colour), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def isSmall(size: int) -> bool:
    return size < 32


def isCrisp(size: int) -> bool:
    """Sizes where a line between two pixels comes out as a grey blur: lines go on whole pixels."""
    return size <= 64


def onPixels(position: float, width: float) -> float:
    """`position` moved so that a line `width` wide centred on it covers whole pixels."""
    if round(width) % 2:
        return math.floor(position) + 0.5
    return float(round(position))


def stroke(size: int) -> float:
    """The width of the microphone's holder, stem and base."""
    width = size * (0.085 if isSmall(size) else 0.05)
    return float(max(1, round(width))) if isCrisp(size) else width


def micCentreX(size: int) -> float:
    centre = size * (0.3 if isSmall(size) else 0.28)
    return onPixels(centre, stroke(size)) if isCrisp(size) else centre


def capsuleRect(size: int) -> QRectF:
    """The microphone's head: a pill, larger on the tile when small."""
    if isSmall(size):
        width, top, height = size * 0.22, size * 0.12, size * 0.42
    else:
        width, top, height = size * 0.22, size * 0.16, size * 0.38
    if isCrisp(size):  # as wide as an odd or even number of pixels, as the stem is
        parity = round(stroke(size)) % 2
        width = 2 * math.floor(width / 2) + parity if parity else 2 * round(width / 2)
        top, height = round(top), round(height)
    return QRectF(micCentreX(size) - width / 2, top, width, height)


def holder(size: int) -> tuple[QPointF, float]:
    """The centre and radius of the U that cradles the capsule."""
    capsule = capsuleRect(size)
    gap = size * (0.045 if isSmall(size) else 0.065) + stroke(size) / 2
    radius = capsule.width() / 2 + gap
    bottom = capsule.bottom() + gap
    if isCrisp(size):
        radius = float(round(radius))
        bottom = onPixels(bottom, stroke(size))
    return QPointF(capsule.center().x(), bottom - radius), radius


def baseY(size: int) -> float:
    base = size * (0.86 if isSmall(size) else 0.8)
    return onPixels(base, stroke(size)) if isCrisp(size) else base


def drawTile(painter: QPainter, size: int) -> None:
    # Tighter corners when small, or the rounding eats the artwork.
    radius = size * (0.18 if isSmall(size) else 0.22)
    tile = QLinearGradient(QPointF(0, 0), QPointF(0, size))
    tile.setColorAt(0.0, tileTop)
    tile.setColorAt(1.0, tileBottom)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(tile)
    painter.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)


def drawMicShape(painter: QPainter, size: int, colour: QColor) -> None:
    """The capsule, the U holding it, the stem and the base, all in `colour`."""
    capsule = capsuleRect(size)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(colour)
    corner = capsule.width() / 2
    painter.drawRoundedRect(capsule, corner, corner)

    centre, radius = holder(size)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(roundPen(colour, stroke(size)))
    painter.drawPath(holderPath(size))
    bottom = centre.y() + radius
    painter.drawLine(QPointF(centre.x(), bottom), QPointF(centre.x(), baseY(size)))
    half = round(capsule.width() * (0.62 if isSmall(size) else 0.75))
    painter.drawLine(QPointF(centre.x() - half, baseY(size)),
                     QPointF(centre.x() + half, baseY(size)))


def holderPath(size: int) -> QPainterPath:
    """The U under the capsule: half a circle, or at 16 px nearly a square.

    A circle a pixel wide and a few across is a ring of grey there; straight
    sides on whole pixels, with the corners just taken off, still read as a U.
    """
    centre, radius = holder(size)
    left, right, bottom = centre.x() - radius, centre.x() + radius, centre.y() + radius
    path = QPainterPath(QPointF(left, centre.y()))
    if size >= 24:
        arc = QRectF(left, centre.y() - radius, 2 * radius, 2 * radius)
        path.arcTo(arc, 180, 180)  # the lower half, left to right
        return path
    corner = radius / 2
    path.lineTo(left, bottom - corner)
    path.quadTo(left, bottom, left + corner, bottom)
    path.lineTo(right - corner, bottom)
    path.quadTo(right, bottom, right, bottom - corner)
    path.lineTo(right, centre.y())
    return path


def drawGrille(painter: QPainter, size: int) -> None:
    """Slots across the top of the capsule; only where there are pixels for them."""
    capsule = capsuleRect(size)
    width = size * 0.026
    if isCrisp(size):
        width = float(max(1, round(width)))
    painter.setPen(roundPen(grilleColour, width))
    inset = capsule.width() * 0.27
    for share in (0.28, 0.43, 0.58):
        y = capsule.top() + capsule.height() * share
        if isCrisp(size):
            y = onPixels(y, width)
        painter.drawLine(QPointF(capsule.left() + inset, y), QPointF(capsule.right() - inset, y))


def drawMicrophone(painter: QPainter, size: int) -> None:
    if size >= 48:  # a soft shadow lifts it off the tile
        painter.save()
        painter.translate(size * 0.012, size * 0.02)
        drawMicShape(painter, size, shadowColour)
        painter.restore()
    drawMicShape(painter, size, micColour)
    if size >= 48:
        drawGrille(painter, size)


def phraseFor(size: int) -> tuple[float, ...]:
    """As much of the phrase as the size has pixels for.

    Small sizes keep only its tallest bar: six bars of a pixel each are noise,
    two of two pixels each are still a shape - one white, one gold, the same.
    """
    if size >= 128:
        return phrase
    if size >= 48:
        return phrase[1:3]
    return phrase[1:2]


def waveLeft(size: int) -> float:
    return size * (0.62 if isSmall(size) else 0.54)


def wavePitch(size: int) -> float:
    """The distance from one bar to the next."""
    return (size * 0.9 - waveLeft(size)) / (2 * len(phraseFor(size)) + phraseGap)


def barWidth(size: int) -> float:
    width = wavePitch(size) * 0.6
    return float(max(2, round(width))) if isCrisp(size) else width


def waveBars(size: int) -> list[tuple[float, float, QColor]]:
    """Each bar of the waveform: its x, its half-height and its colour.

    The phrase, then the same phrase again in gold, with a wider gap between
    them so the two read as two.
    """
    bars = phraseFor(size)
    tallest = size * (0.3 if isSmall(size) else 0.25)
    result = []
    for copy, colour in enumerate((voiceColour, cloneColour)):
        for index, height in enumerate(bars):
            slot = copy * (len(bars) + phraseGap) + index + 0.5
            x = waveLeft(size) + slot * wavePitch(size)
            if isCrisp(size):
                x = onPixels(x, barWidth(size))
            result.append((x, tallest * height, colour))
    return result


def drawWaveform(painter: QPainter, size: int) -> None:
    width = barWidth(size)
    centreY = size * (0.46 if isSmall(size) else 0.45)
    for x, half, colour in waveBars(size):
        if isCrisp(size):  # square ends on whole pixels: a round end this small is a smudge
            top, bottom = round(centreY - half), round(centreY + half)
            painter.fillRect(QRectF(x - width / 2, top, width, bottom - top), colour)
            continue
        painter.setPen(roundPen(colour, width))
        # Round caps add half the width at each end: take it back off.
        reach = max(0.0, half - width / 2)
        painter.drawLine(QPointF(x, centreY - reach), QPointF(x, centreY + reach))


def render(size: int) -> QPixmap:
    """The icon at one size, drawn rather than scaled."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    drawTile(painter, size)
    drawMicrophone(painter, size)
    drawWaveform(painter, size)
    painter.end()
    return pixmap


def pngBytes(pixmap: QPixmap) -> bytes:
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(buffer.data())


def packIco(images: list[tuple[int, bytes]]) -> bytes:
    """A multi-size .ico holding PNG entries.

    Written by hand rather than through Qt's writer, so every size is the one
    drawn at that size. Windows since Vista reads PNG inside an ICO, which
    keeps the 256 px entry small.
    """
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries, payload = [], []
    for size, data in images:
        side = 0 if size >= 256 else size  # 0 means 256 in an ICO
        entries.append(struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(data), offset))
        payload.append(data)
        offset += len(data)
    return header + b"".join(entries) + b"".join(payload)


def main() -> int:
    application = QApplication.instance() or QApplication([])  # noqa: F841 - kept alive
    outputDir.mkdir(parents=True, exist_ok=True)
    ico = outputDir / f"{stem}.ico"
    ico.write_bytes(packIco([(size, pngBytes(render(size))) for size in iconSizes]))
    png = outputDir / f"{stem}.png"
    render(1024).save(str(png), "PNG")
    sizes = "/".join(str(size) for size in iconSizes)
    print(f"{ico.relative_to(repo)}  {ico.stat().st_size / 1024:.1f} kB  ({sizes} px)")
    print(f"{png.relative_to(repo)}  1024 px")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
