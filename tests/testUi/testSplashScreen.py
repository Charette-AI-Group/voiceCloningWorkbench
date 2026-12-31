"""Tests for the splash screen shown while the app starts."""

from __future__ import annotations

import subprocess
import sys

import pytest
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import QWidget

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.translationService import tr
from voiceCloningWorkBench.ui import splashScreen


@pytest.fixture(autouse=True)
def splashOn(monkeypatch) -> None:
    """Whatever the machine running the tests has set."""
    monkeypatch.delenv(appConfig.noSplashEnvVar, raising=False)


@pytest.fixture
def splash(qtbot) -> splashScreen.SplashWindow:
    made = splashScreen.makeSplash()
    assert made is not None
    qtbot.addWidget(made)
    return made


def testTheSplashIsOnScreenAsSoonAsItIsMade(splash) -> None:
    assert splash.isVisible()
    assert not splash.icon.isNull()


def testTheSplashIsDrawn(splash) -> None:
    """Raspberry where nothing is written, clear at the rounded corners."""
    picture = splash.grab().toImage()
    scale = picture.devicePixelRatio()
    right = round((splashScreen.splashWidth - 10) * scale)
    middle = picture.pixelColor(right, round(splashScreen.splashHeight / 2 * scale))

    assert middle.red() > 2 * middle.green()
    assert picture.pixelColor(0, 0) != middle


def testItCanBeSwitchedOff(qapp, monkeypatch) -> None:
    monkeypatch.setenv(appConfig.noSplashEnvVar, "1")

    assert splashScreen.makeSplash() is None


def testWithoutASplashTheHelpersDoNothing(qtbot) -> None:
    """main() calls these whether or not there is a splash to call them on."""
    window = QWidget()
    qtbot.addWidget(window)

    splashScreen.report(None, "Loading...")
    splashScreen.stepAside(None)
    splashScreen.finish(None, window)


def testItStepsAsideForABoxAndComesBack(splash) -> None:
    """It stays on top, so it would cover a message box opened at start."""
    splashScreen.stepAside(splash)
    assert not splash.isVisible()

    splashScreen.report(splash, "Building the window...")
    assert splash.isVisible()
    assert splash.message == "Building the window..."


def testItIsTakenDownAsTheWindowAppears(splash, qtbot) -> None:
    window = QWidget()
    qtbot.addWidget(window)
    window.show()

    splashScreen.finish(splash, window)

    assert not splash.isVisible()
    assert window.isVisible()


def testStartingImportsTheWindowOnlyAfterTheSplash() -> None:
    """The point of the splash: the wait it covers must come after it.

    Asked of a fresh Python, since the tests have imported the window already.
    """
    heavy = ("voiceCloningWorkBench.ui.mainWindow", "PySide6.QtMultimedia")
    code = (
        "import sys, voiceCloningWorkBench.main\n"
        f"print([name for name in {heavy!r} if name in sys.modules])"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True
    )
    assert result.stdout.strip() == "[]"


@pytest.mark.parametrize("language", ["en", "fr"])
def testTheTextFitsBesideTheIcon(qapp, language) -> None:
    """Measured in the font Windows draws it in, which the offscreen platform lacks."""
    if qapp.platformName() == "offscreen":
        pytest.skip("the offscreen platform does not measure text as Windows does")
    translationService.setLanguage(language)
    room = splashScreen.splashWidth - splashScreen.textLeft - 20

    title = QFontMetrics(splashScreen.titleFont()).horizontalAdvance(appConfig.appName)
    tagline = QFontMetrics(splashScreen.taglineFont()).horizontalAdvance(tr(splashScreen.tagline))
    assert max(title, tagline) <= room


def testTheIconAndTheTextShareTheirMiddleAboveTheProgressLine(qapp) -> None:
    baselines, middle = splashScreen.textBaselines()
    room = splashScreen.splashHeight - splashScreen.messageRoom

    assert baselines == sorted(baselines)
    assert abs(middle - room / 2) < 1
    assert baselines[-1] < room


def luminance(colour: QColor) -> float:
    channels = (colour.redF(), colour.greenF(), colour.blueF())
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def backgroundAt(y: float) -> float:
    """How light the background is at this height: it darkens from top to bottom."""
    share = y / splashScreen.splashHeight
    top, bottom = splashScreen.backgroundTop, splashScreen.backgroundBottom
    return luminance(
        QColor.fromRgbF(
            top.redF() + share * (bottom.redF() - top.redF()),
            top.greenF() + share * (bottom.greenF() - top.greenF()),
            top.blueF() + share * (bottom.blueF() - top.blueF()),
        )
    )


def testTheTextReadsAgainstTheBackgroundBehindIt(qapp) -> None:
    """4.5 to 1, the usual minimum, at the top of each line, where it is lightest."""
    baselines, _middle = splashScreen.textBaselines()
    ascent = QFontMetrics(splashScreen.smallFont()).ascent()

    title = (luminance(splashScreen.titleColour) + 0.05) / (backgroundAt(0) + 0.05)
    small = (luminance(splashScreen.subtleColour) + 0.05) / (
        backgroundAt(baselines[2] - ascent) + 0.05
    )
    assert min(title, small) >= 4.5
