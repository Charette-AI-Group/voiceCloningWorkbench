"""Tests that the tests stay out of the real settings file and Documents folder."""

from __future__ import annotations

from pathlib import Path

from conftest import shippedPaths

from voiceCloningWorkBench import appConfig

testsDir = Path(__file__).parent


def testNoTestUndoesTheIsolation() -> None:
    """Regression: three tests called monkeypatch.undo() so a window could close.

    That also undid conftest's isolation, and the closing window saved its
    position to the real settings file, on every run of the tests.
    """
    offenders = [
        f"{path.relative_to(testsDir)}:{number}"
        for path in testsDir.rglob("test*.py")
        if path.name != Path(__file__).name
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "monkeypatch.undo()" in line and not line.lstrip().startswith("#")
    ]

    assert not offenders, "Patch back only what the test changed: " + ", ".join(offenders)


def testTheAppIsPointedAwayFromTheRealFiles(tmp_path) -> None:
    assert appConfig.settingsFile != shippedPaths["settingsFile"]
    assert appConfig.dataRootDir != shippedPaths["dataRootDir"]
    assert appConfig.settingsFile.is_relative_to(tmp_path)
    assert appConfig.dataRootDir.is_relative_to(tmp_path)
