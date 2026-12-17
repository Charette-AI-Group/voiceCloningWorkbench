"""Tests for choosing and applying the interface language."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QDialogButtonBox

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.hardware import ComputeDevice, DeviceKind
from voiceCloningWorkBench.services import restartService, settingsService, translationService
from voiceCloningWorkBench.services.engines.f5TtsEngine import f5TtsInfo
from voiceCloningWorkBench.services.engines.f5TtsQuebecEngine import f5TtsQuebecInfo
from voiceCloningWorkBench.services.engines.xttsEngine import xttsInfo
from voiceCloningWorkBench.services.hardware.hardwareService import describeDevice
from voiceCloningWorkBench.services.translationService import formatDecimal, tr, trNoop
from voiceCloningWorkBench.ui.workbench.recordView import loadReadingScript
from voiceCloningWorkBench.ui.workbench.trainView import preferredLanguage


def yesButtonText() -> str:
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Yes)
    return box.button(QDialogButtonBox.StandardButton.Yes).text()


def testEnglishIsTheTextAsWritten() -> None:
    assert tr("Ready") == "Ready"


def testFrenchComesFromTheCatalogue() -> None:
    translationService.setLanguage("fr")

    assert tr("Ready") == "Prêt"
    assert tr("Saved {name} ({duration}).").format(name="a.wav", duration="0:05") == (
        "a.wav sauvegardé (0:05)."
    )


def testTextWithNoTranslationStaysInEnglish() -> None:
    """Something on screen beats nothing on screen."""
    translationService.setLanguage("fr")

    assert tr("A sentence nobody has translated") == "A sentence nobody has translated"


def testTrNoopLeavesTextForLater() -> None:
    translationService.setLanguage("fr")

    assert trNoop("Ready") == "Ready"


def testQtsOwnButtonsFollowTheLanguage(qapp) -> None:
    translationService.setLanguage("fr")
    assert yesButtonText() == "&Oui"

    translationService.setLanguage("en")
    assert yesButtonText() == "&Yes"


def testAnUnknownLanguageFallsBackToEnglish() -> None:
    translationService.setLanguage("xx")

    assert translationService.activeLanguage == "en"
    assert tr("Ready") == "Ready"


def testAMissingCatalogueLeavesTheInterfaceInEnglish(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(appConfig, "translationsDir", tmp_path)

    translationService.setLanguage("fr")

    assert tr("Ready") == "Ready"


def testTheFirstLaunchFollowsWindows(monkeypatch) -> None:
    monkeypatch.setattr(translationService, "systemLanguage", lambda: "fr")

    assert translationService.loadLanguage() == "fr"


def testTheChosenLanguageIsRemembered() -> None:
    translationService.saveLanguage("fr")

    assert translationService.loadLanguage() == "fr"


def testAHandEditedLanguageIsIgnored() -> None:
    settingsService.writeValue(translationService.languageKey, "klingon")

    assert translationService.loadLanguage() == "en"


@pytest.mark.parametrize(("language", "expected"), [("en", "12.5"), ("fr", "12,5")])
def testDecimalsUseTheLanguagesSeparator(language, expected) -> None:
    translationService.setLanguage(language)

    assert formatDecimal(12.46) == expected


def testDevicesAreNamedInTheInterfaceLanguage() -> None:
    gpu = ComputeDevice("cuda:0", DeviceKind.cuda, "NVIDIA TITAN RTX", 24.0)
    cpu = ComputeDevice("cpu", DeviceKind.cpu, "AMD Ryzen 9 3950X")

    assert describeDevice(gpu) == "GPU - NVIDIA TITAN RTX, 24 GB"
    assert describeDevice(cpu) == "CPU - AMD Ryzen 9 3950X"
    translationService.setLanguage("fr")
    assert describeDevice(gpu) == "GPU - NVIDIA TITAN RTX, 24 Go"


def testTheReadingScriptIsInTheInterfaceLanguage() -> None:
    assert "lighthouse keeper" in loadReadingScript()

    translationService.setLanguage("fr")

    assert "gardien du phare" in loadReadingScript()


@pytest.mark.parametrize("language", ["en", "fr"])
def testThePassageIsOnlyWhatToReadAloud(language: str) -> None:
    """How to read is a label of its own; the passage starts with the story."""
    translationService.setLanguage(language)

    firstWords = " ".join(loadReadingScript().split()[:3])

    assert firstWords in ("The old lighthouse", "Chaque soir, au")


def testAFrenchInterfaceStartsModelsInFrenchWhenTheySpeakIt() -> None:
    assert preferredLanguage(xttsInfo) == "en"
    # F5-TTS Québec speaks only French, whatever the interface language.
    assert preferredLanguage(f5TtsQuebecInfo) == "fr"

    translationService.setLanguage("fr")

    assert preferredLanguage(xttsInfo) == "fr"
    # F5-TTS speaks only English and Chinese.
    assert preferredLanguage(f5TtsInfo) == "en"


def testTheRestartUsesWindowlessPythonWhenThereIsOne(tmp_path) -> None:
    python = tmp_path / "python.exe"
    python.touch()
    (tmp_path / "pythonw.exe").touch()

    program, arguments = restartService.relaunchCommand(str(python))

    assert program == str(tmp_path / "pythonw.exe")
    # Through the module: a console-script launcher is not something Python can run.
    assert arguments == ["-m", "voiceCloningWorkBench.main"]


def testTheRestartKeepsTheInterpreterItHas(tmp_path) -> None:
    python = tmp_path / "python.exe"
    python.touch()

    program, _arguments = restartService.relaunchCommand(str(python))

    assert program == str(python)

