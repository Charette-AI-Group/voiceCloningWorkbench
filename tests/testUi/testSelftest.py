"""Tests for --selftest, the check the build runs on the packaged app."""

from __future__ import annotations

from pathlib import Path

from voiceCloningWorkBench import appConfig, selftest

# What selftest.isolate() points elsewhere, put back after each test.
isolatedNames = (
    "appDataDir",
    "settingsFile",
    "documentsDir",
    "dataRootDir",
    "recordingsDir",
    "voicesDir",
    "samplesDir",
    "favoritesDir",
    "modelsDir",
    "legacyWorkspaceDir",
)


def keepAppConfig(monkeypatch) -> None:
    for name in isolatedNames:
        monkeypatch.setattr(appConfig, name, getattr(appConfig, name))


def testTheCheckoutPassesItsOwnSelfTest(qapp, monkeypatch, tmp_path) -> None:
    keepAppConfig(monkeypatch)
    reportFile = tmp_path / "report.txt"

    assert selftest.runSelfTest(str(reportFile)) == 0

    lines = reportFile.read_text(encoding="utf-8").splitlines()
    assert lines[-1] == "result=ok"
    assert "packaged=False" in lines
    assert any(line.startswith("window=ok  Voice Cloning Workbench, 4 tabs") for line in lines)


def testTheSelfTestNeverTouchesTheUsersFolders(qapp, monkeypatch) -> None:
    keepAppConfig(monkeypatch)
    before = {name: getattr(appConfig, name) for name in isolatedNames}

    scratch = selftest.isolate()

    for name in isolatedNames:
        moved = getattr(appConfig, name)
        assert moved != before[name]
        assert scratch in moved.parents, name


def testAMissingFileFailsTheSelfTest(qapp, monkeypatch, tmp_path) -> None:
    keepAppConfig(monkeypatch)
    monkeypatch.setattr(appConfig, "frenchManualPath", tmp_path / "missing.md")

    text, passed = selftest.report()

    assert not passed
    assert "frenchManual=MISSING" in text
    assert text.splitlines()[-1] == "result=FAILED"


def testTheManualsAreFoundInTheCheckoutOrBesideThePackagedPython(tmp_path) -> None:
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "pyproject.toml").write_text("", encoding="utf-8")
    packaged = tmp_path / "VoiceCloningWorkbench" / "python" / "Lib"

    assert appConfig.findAppRoot(checkout, Path("C:/Python314")) == checkout
    assert appConfig.findAppRoot(packaged, packaged.parent) == packaged.parents[1]
    assert appConfig.appRoot == appConfig.projectRoot  # these tests run from the checkout
