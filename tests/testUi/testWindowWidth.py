"""The main window fits the laptop screens the app ships to.

Qt will not open a window narrower than its minimum, so a minimum wider than
the screen puts part of the window off it. One long label on one line, or a
combo box as wide as its longest entry, was enough to do that.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.recording import AudioInputInfo
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.ui.mainWindow import MainWindow

# 1366x768 at 125% scaling, the narrowest screen in common use, offers 1092
# logical pixels; the window's frame takes about 16 of them. A 1920x1080
# screen at 150% offers 1280.
narrowestScreenWidth = 1366 * 100 // 125
frameWidth = 16
widestMinimum = narrowestScreenWidth - frameWidth

# How Windows names a laptop's built-in microphone.
laptopMicrophone = AudioInputInfo(
    b"mic-array",
    "Microphone Array (Intel® Smart Sound Technology for Digital Microphones)",
    True,
)


@pytest.fixture
def longEntries(monkeypatch) -> None:
    """A long microphone name and a long voice name, both shown in combo boxes."""
    monkeypatch.setattr(
        "voiceCloningWorkBench.ui.workbench.recordView.listInputDevices",
        lambda: [laptopMicrophone],
    )
    library = VoiceLibrary(appConfig.voicesDir)
    name = "Grand-papa Jean-François au chalet du lac"
    library.saveProfile(
        VoiceProfile(
            name=name,
            engineId="chatterbox-multilingual",
            folder=library.createVoiceFolder(name),
            language="fr",
            device="cuda:0",
            createdAt="2026-12-16T09:42:08",
            referenceSeconds=60.0,
        )
    )


def minimumWidth(window: MainWindow) -> int:
    """Once the layouts have caught up with what just changed."""
    QApplication.processEvents()
    return window.minimumSizeHint().width()


@pytest.mark.parametrize("language", translationService.languageChoices)
def testTheWindowFitsTheNarrowestLaptopScreen(qtbot, longEntries, language) -> None:
    """In French too, whose labels are the longer; with each model, and while checking the level.

    Measured under Qt's offscreen platform, as CI runs it, the text is wider
    than Segoe UI's, so this holds with room to spare on Windows itself.
    """
    translationService.setLanguage(language)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    qtbot.waitUntil(lambda: window.modelView.hardware is not None, timeout=5000)

    widths = []
    for row in range(window.modelView.engineList.count()):
        window.modelView.engineList.setCurrentRow(row)
        widths.append(minimumWidth(window))
    window.recordView.levelPanel.setChecking(True)
    widths.append(minimumWidth(window))

    assert max(widths) <= widestMinimum, f"minimum widths {widths}, limit {widestMinimum}"


def testCheckingTheLevelDoesNotWidenTheRecordTab(qtbot) -> None:
    """Its button reads "Stop Checking" meanwhile, the longer label in French."""
    translationService.setLanguage(translationService.frenchCode)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    panel = window.recordView.levelPanel
    before = panel.minimumSizeHint().width()

    panel.setChecking(True)
    QApplication.processEvents()

    assert panel.checkLevelButton.text() == "Arrêter la vérification"
    assert panel.minimumSizeHint().width() == before
