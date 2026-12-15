"""The French catalogue must cover every piece of text the interface can show.

These read the source rather than run it: a message that only appears when a
microphone fails would otherwise go untranslated until someone's microphone
failed.
"""

from __future__ import annotations

import ast
import json
import re
import string
from pathlib import Path

import pytest

from voiceCloningWorkBench import appConfig

sourceRoot = Path(appConfig.__file__).parent
markers = ("tr", "trNoop")
# Calls that put text in front of the user. Their text must come through tr().
displayCalls = {
    # Widgets and menus
    "QLabel", "QPushButton", "QGroupBox", "QCheckBox", "QRadioButton", "QAction",
    "setText", "setTitle", "setWindowTitle", "setToolTip", "setPlaceholderText",
    "setInformativeText", "addTab", "addRow", "addItem", "addMenu", "addButton",
    "showMessage", "information", "question", "warning", "critical",
    # Views and services
    "reportStatus", "reportError", "report", "emit", "appendLog",
    "ValueError", "RuntimeError", "EngineNotReadyError",
}  # fmt: skip
# Names that are the same in every language.
properNouns = ("PyTorch", "CUDA")


def sourceFiles() -> list[Path]:
    return sorted(sourceRoot.rglob("*.py"))


def callName(node: ast.Call) -> str | None:
    """The function's own name: QLabel, setText. None for logging, which stays English."""
    if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
        if node.func.value.id in ("logger", "logging"):
            return None
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def markedStrings() -> dict[str, str]:
    """Every literal passed to tr() or trNoop(), with where it is."""
    found: dict[str, str] = {}
    for path in sourceFiles():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and callName(node) in markers and node.args:
                argument = node.args[0]
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    found.setdefault(argument.value, f"{path.name}:{node.lineno}")
    return found


def frenchCatalogue() -> dict[str, str]:
    path = appConfig.translationsDir / "fr.json"
    return json.loads(path.read_text(encoding="utf-8"))


def fieldsOf(text: str) -> list[str]:
    return sorted(field for _, field, _, _ in string.Formatter().parse(text) if field)


def readsAsWords(text: str) -> bool:
    """Has letters outside HTML tags and placeholders, so a person would read it."""
    text = re.sub(r"<[^>]*>|\{[^}]*\}", "", text)
    for noun in properNouns:
        text = text.replace(noun, "")
    return bool(re.search(r"[A-Za-z]{2,}", text))


def testEveryMarkedStringHasAFrenchTranslation() -> None:
    catalogue = frenchCatalogue()
    missing = {text: where for text, where in markedStrings().items() if text not in catalogue}
    assert not missing, f"Add these to fr.json: {missing}"


def testTheCatalogueHoldsNothingTheCodeNoLongerSays() -> None:
    stale = set(frenchCatalogue()) - set(markedStrings())
    assert not stale, f"Remove these from fr.json: {sorted(stale)}"


@pytest.mark.parametrize("english", sorted(frenchCatalogue()))
def testEachTranslationKeepsThePlaceholders(english: str) -> None:
    """A dropped {name} loses information; a renamed one raises KeyError on screen."""
    french = frenchCatalogue()[english]
    assert french.strip(), "empty translation"
    assert fieldsOf(french) == fieldsOf(english)
    assert french.format(**{field: "x" for field in fieldsOf(english)})


def testMenuShortcutLettersAreKept() -> None:
    """&Help marks Alt+H; the French needs a letter marked too ("&Aide")."""
    shortcut = re.compile(r"&\w")
    for english, french in frenchCatalogue().items():
        assert bool(shortcut.search(english)) == bool(shortcut.search(french)), english


def testTextIsNeverBuiltBeforeItIsTranslated() -> None:
    """tr(f"...") can never be found in the catalogue: the lookup is the finished text."""
    wrong = []
    for path in sourceFiles():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and callName(node) in markers:
                argument = node.args[0] if node.args else None
                if isinstance(argument, ast.JoinedStr) or (
                    callName(node) == "trNoop" and not isinstance(argument, ast.Constant)
                ):
                    wrong.append(f"{path.name}:{node.lineno}")
    assert not wrong


def testShownTextGoesThroughTranslation() -> None:
    """Catches the next QLabel("Something") written without tr()."""
    untranslated = []
    for path in sourceFiles():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and callName(node) in displayCalls):
                continue
            for argument in node.args:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    text = argument.value
                elif isinstance(argument, ast.JoinedStr):
                    text = "".join(
                        part.value for part in argument.values if isinstance(part, ast.Constant)
                    )
                else:
                    continue
                if readsAsWords(text):
                    untranslated.append(f"{path.name}:{node.lineno} {text!r}")
    assert not untranslated, "Wrap these in tr(): " + "\n".join(untranslated)


def testTheFrenchReadingScriptIsThere() -> None:
    script = appConfig.readingScriptPaths["fr"].read_text(encoding="utf-8")
    assert len(script.split()) > 200
