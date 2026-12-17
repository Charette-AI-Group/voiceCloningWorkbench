"""Tests for the application icon."""

from __future__ import annotations

import importlib.util
import struct

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.main import setAppIdentity

pngSignature = b"\x89PNG\r\n\x1a\n"
# How far a channel may differ, of 255. Qt anti-aliases by a different
# processor-specific path on different machines, and edge pixels then come out
# a level or two apart. A changed drawing moves some pixel by far more than
# this; an icon scaled from a bigger size does too.
renderingTolerance = 8


def iconEntries() -> list[tuple[int, bytes]]:
    """Each image in the .ico: its size and its bytes."""
    data = appConfig.iconFile.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data, 0)
    assert (reserved, kind) == (0, 1)  # an icon, not a cursor
    entries = []
    for index in range(count):
        width, height, _, _, _, _, length, offset = struct.unpack_from(
            "<BBBBHHII", data, 6 + 16 * index
        )
        assert width == height
        assert offset + length <= len(data)
        entries.append((width or 256, data[offset:offset + length]))  # 0 means 256
    return entries


def channelBytes(image: QImage) -> bytes:
    """Every pixel's four channels, row after row, without the rows' padding."""
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    data = bytes(image.constBits())
    width, stride = 4 * image.width(), image.bytesPerLine()
    return b"".join(data[row * stride:row * stride + width] for row in range(image.height()))


def largestDifference(first: QImage, second: QImage) -> int:
    """The most any channel of any pixel differs between two images of one size."""
    return max(abs(a - b) for a, b in zip(channelBytes(first), channelBytes(second), strict=True))


def loadMakeIcons():
    spec = importlib.util.spec_from_file_location(
        "makeIcons", appConfig.projectRoot / "tools" / "makeIcons.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def testTheIconShipsWithEveryWindowsSize() -> None:
    entries = iconEntries()

    assert [size for size, _data in entries] == [16, 24, 32, 48, 64, 128, 256]
    assert all(data[:8] == pngSignature for _size, data in entries)


def testEachSizeIsDrawnRatherThanScaled(qapp) -> None:
    """The script draws every size itself; the file must be what it draws now.

    Fails if the drawing in tools/makeIcons.py was changed and the icon was
    not regenerated - run `python tools/makeIcons.py`. Not to the pixel: see
    renderingTolerance.
    """
    makeIcons = loadMakeIcons()

    for size, data in iconEntries():
        shipped = QImage.fromData(data).convertToFormat(QImage.Format.Format_ARGB32)
        drawn = makeIcons.render(size).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        assert shipped.size() == QSize(size, size)
        difference = largestDifference(shipped, drawn)
        assert difference <= renderingTolerance, (
            f"the {size} px icon is not what makeIcons draws now: a channel is "
            f"{difference} of 255 off")


def testTheToleranceStillCatchesAScaledIcon(qapp) -> None:
    """What the test above guards against: a size scaled down rather than drawn."""
    entries = dict(iconEntries())
    drawn = QImage.fromData(entries[64])
    scaled = QImage.fromData(entries[128]).scaled(
        64, 64, mode=Qt.TransformationMode.SmoothTransformation)

    assert largestDifference(drawn, scaled) > 4 * renderingTolerance


def testTheAppWearsTheIcon(qapp) -> None:
    try:
        setAppIdentity(qapp)

        icon = qapp.windowIcon()
        assert not icon.isNull()
        assert {QSize(16, 16), QSize(256, 256)} <= set(icon.availableSizes())
    finally:
        qapp.setWindowIcon(QIcon())


def testAMissingIconIsNotAFailure(qapp, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(appConfig, "iconFile", tmp_path / "missing.ico")
    qapp.setWindowIcon(QIcon())

    setAppIdentity(qapp)

    assert qapp.windowIcon().isNull()


def testTheTaskbarIdIsTheAppsOwn() -> None:
    """Not Python's, and not another Charette AI Group app's."""
    assert appConfig.appUserModelId == "Charette-AI-Group.VoiceCloningWorkbench"
