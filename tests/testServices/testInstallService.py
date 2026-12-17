"""Tests for installing a model in a terminal window while the app is closed."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.engines import engineRegistry, installService

python = Path(r"C:\env\Scripts\python.exe")
relaunch = (r"C:\env\Scripts\pythonw.exe", ["-m", "voiceCloningWorkBench.main"])
xttsCommand = 'pip install "coqui-tts[codec]==0.28.0" six "transformers>=5.18,<5.21"'


def script(command: str = xttsCommand, model: str = "Coqui XTTS-v2") -> str:
    return installService.terminalScript(model, command, 4242, python, relaunch)


def decoded(arguments: list[str]) -> str:
    return base64.b64decode(arguments[-1]).decode("utf-16-le")


def testPipRunsWithTheConsoleInterpreterBesideTheWindowlessOne(tmp_path) -> None:
    """The app runs under pythonw, which prints nothing; pip's output is the point."""
    (tmp_path / "python.exe").touch()
    (tmp_path / "pythonw.exe").touch()

    assert installService.consolePython(str(tmp_path / "pythonw.exe")) == tmp_path / "python.exe"
    assert installService.consolePython(str(tmp_path / "python.exe")) == tmp_path / "python.exe"


def testWithoutAConsoleInterpreterTheRunningOneIsUsed(tmp_path) -> None:
    (tmp_path / "pythonw.exe").touch()

    assert installService.consolePython(str(tmp_path / "pythonw.exe")) == tmp_path / "pythonw.exe"


def testQuotingDoublesEveryMarkPowerShellReadsAsAQuote() -> None:
    assert installService.quoted("l'app") == "'l''app'"
    assert installService.quoted("l\u2019app") == "'l\u2019\u2019app'"
    assert installService.quoted("$env:PATH") == "'$env:PATH'"  # single quotes expand nothing


def testTheCommandShownIsTheOneRunWithTheAppsOwnPython() -> None:
    """Into the app's environment, whether or not anything is activated."""
    assert installService.pipInvocation(xttsCommand, python) == (
        r"& 'C:\env\Scripts\python.exe' -m pip install "
        '"coqui-tts[codec]==0.28.0" six "transformers>=5.18,<5.21"'
    )


def testTheTerminalWaitsForTheAppInstallsThenStartsItAgain() -> None:
    """pip cannot replace a DLL the app has loaded, so the app must be gone first."""
    lines = script().splitlines()
    position = {
        step: next(i for i, line in enumerate(lines) if line.startswith(step))
        for step in ("Wait-Process -Id 4242", "    & ", "Start-Process", "Read-Host", "exit")
    }

    assert list(position.values()) == sorted(position.values())
    assert r"Start-Process -FilePath 'C:\env\Scripts\pythonw.exe'" in script()
    assert "-ArgumentList '-m', 'voiceCloningWorkBench.main'" in script()
    assert "    $installExit = $LASTEXITCODE" in lines
    assert "    Write-Host '> " + xttsCommand + "'" in lines


def testAnInstallOfSeveralStepsRunsThemInTurnAndStopsAtAFailure() -> None:
    command = 'pip install chatterbox-tts; pip install "transformers>=5.18,<5.21"'
    lines = script(command, "Chatterbox").splitlines()
    first = lines.index("    & 'C:\\env\\Scripts\\python.exe' -m pip install chatterbox-tts")
    second = lines.index(
        "    & 'C:\\env\\Scripts\\python.exe' -m pip install \"transformers>=5.18,<5.21\""
    )

    assert first < second
    assert lines[first - 3 : first] == [
        "if ($installExit -eq 0) {",
        "    Write-Host '> pip install chatterbox-tts'",
        "    Write-Host ''",
    ]
    assert lines[second - 3] == "if ($installExit -eq 0) {"
    assert lines.count("    $installExit = $LASTEXITCODE") == 2


def testTheTerminalSpeaksTheInterfaceLanguage() -> None:
    translationService.setLanguage("fr")

    text = script()

    assert "Installation de Coqui XTTS-v2" in text
    assert "L''installation n''a pas abouti" in text  # apostrophes escaped


def testTheScriptTravelsEncodedSoNoQuotingRuleCanMangleIt() -> None:
    arguments = installService.terminalArguments("Write-Host 'é « »'")

    assert arguments[:4] == ["powershell.exe", "-NoLogo", "-NoProfile", "-EncodedCommand"]
    assert decoded(arguments) == "Write-Host 'é « »'"


def testLaunchingOpensANewWindowThatWaitsForThisProcess() -> None:
    seen: list = []

    def launcher(arguments, creationflags=0):
        seen.append((arguments, creationflags))
        return "process"

    assert installService.launchInstall("Chatterbox", "pip install chatterbox-tts", launcher)

    arguments, flags = seen[0]
    assert flags == getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    text = decoded(arguments)
    assert f"Wait-Process -Id {os.getpid()} " in text
    assert "-m pip install chatterbox-tts" in text


def testATerminalThatCannotStartIsAnError() -> None:
    def launcher(arguments, creationflags=0):
        raise FileNotFoundError("powershell.exe")

    with pytest.raises(OSError):
        installService.launchInstall("Chatterbox", "pip install chatterbox-tts", launcher)


@pytest.mark.skipif(
    sys.platform != "win32" or shutil.which("powershell.exe") is None,
    reason="needs Windows PowerShell",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def testPowerShellParsesTheScriptForEveryModel(language: str, tmp_path) -> None:
    """Parsed, not run: a syntax error would only show in the user's terminal."""
    translationService.setLanguage(language)
    paths = []
    for engine in engineRegistry.allEngines():
        path = tmp_path / f"{language}-{engine.info.engineId}.ps1"
        path.write_text(script(engine.info.installCommand, engine.info.displayName),
                        encoding="utf-8-sig")
        paths.append(str(path))
    check = (
        "$bad = 0; foreach ($p in $args) { $e = $null; "
        "[void][System.Management.Automation.Language.Parser]::ParseFile($p, [ref]$null, [ref]$e);"
        " $bad += $e.Count }; $bad"
    )

    run = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", f"& {{ {check} }}", *paths],
        capture_output=True, text=True, timeout=60,
    )

    assert run.stdout.strip() == "0", run.stdout + run.stderr
