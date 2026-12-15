"""The language the interface is shown in: English or French.

The English text written in the code is the key. tr("Record") returns the
French for it when French is active, and the English itself otherwise, so
text with no translation yet still says something rather than nothing. The
translations are one JSON file per language in resources/translations, and
the tests check that it covers every tr() and trNoop() call in the source.

The language is set once at startup, before any window is built, so every
label is created in it. Switching means starting the app again.
"""

from __future__ import annotations

import json
import logging

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import settingsService

logger = logging.getLogger(__name__)

englishCode = "en"
frenchCode = "fr"
languageChoices = (englishCode, frenchCode)
# Each in its own language, so someone stuck in the wrong one can find theirs.
languageNames = {englishCode: "English", frenchCode: "Français"}
languageKey = "interface/language"

activeLanguage = englishCode
catalogue: dict[str, str] = {}
qtTranslator: QTranslator | None = None


def tr(text: str) -> str:
    """The active language's version of text, which is the English original."""
    return catalogue.get(text, text)


def trNoop(text: str) -> str:
    """Marks text for translation where it is shown rather than where it is written.

    For module-level constants: they are created on import, before the
    language is chosen. Pass them through tr() when they are displayed.
    """
    return text


def formatDecimal(value: float, places: int = 1) -> str:
    """12.5 in English, 12,5 in French."""
    text = f"{value:.{places}f}"
    return text.replace(".", ",") if activeLanguage == frenchCode else text


def systemLanguage() -> str:
    """French on a French Windows, English otherwise."""
    if QLocale.system().language() == QLocale.Language.French:
        return frenchCode
    return englishCode


def loadLanguage() -> str:
    """The language chosen under Options > Language; the Windows one before that."""
    value = settingsService.openSettings().value(languageKey)
    return value if value in languageChoices else systemLanguage()


def saveLanguage(code: str) -> None:
    settingsService.writeValue(languageKey, code)


def loadCatalogue(code: str) -> dict[str, str]:
    if code == englishCode:
        return {}
    path = appConfig.translationsDir / f"{code}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        # The interface still works, in English, which beats not starting.
        logger.warning("Could not read the %s translations at %s: %s", code, path, exc)
        return {}
    return {str(english): str(text) for english, text in data.items() if text}


def setLanguage(code: str) -> None:
    """Make code the language of this app's text and of Qt's own (dialog buttons and so on)."""
    global activeLanguage, catalogue
    activeLanguage = code if code in languageChoices else englishCode
    catalogue = loadCatalogue(activeLanguage)
    installQtTranslations(activeLanguage)


def installQtTranslations(code: str) -> None:
    """Qt's own text: Yes and No on message boxes, the Copy and Paste menu, and so on."""
    global qtTranslator
    if qtTranslator is not None:
        QCoreApplication.removeTranslator(qtTranslator)
        qtTranslator = None
    application = QCoreApplication.instance()
    if code == englishCode or application is None:
        return
    translator = QTranslator(application)
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(f"qtbase_{code}", folder):
        QCoreApplication.installTranslator(translator)
        qtTranslator = translator
    else:
        logger.warning("Qt has no %s translations in %s", code, folder)
