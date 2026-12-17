"""Installing a voice model: in a terminal window, with the app closed.

The app loads PyTorch at startup to find the GPU, and Windows will not let pip
replace a DLL that a running program has loaded. With the app open, an install
that upgrades PyTorch or NumPy would fail halfway. So the terminal waits for the
app to exit, runs pip, and then starts the app again. A newly installed package
also needs that restart before the app can import it.

pip runs through the app's own interpreter, so the packages go into the
environment the app runs in, whether or not it is activated. Its output stays in
the window, so if the install fails, the user can read why.
"""

from __future__ import annotations

import base64
import logging
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import restartService
from voiceCloningWorkBench.services.translationService import tr

logger = logging.getLogger(__name__)

terminalProgram = "powershell.exe"
pipPrefix = "pip "
# Between the pip commands of an install that takes more than one. It is also
# how PowerShell separates commands, so the text shown can be run as it is.
stepSeparator = "; "
# PowerShell accepts each of these as a single quote; doubling one escapes it.
singleQuotes = "'‘’‚‛"

Launcher = Callable[..., subprocess.Popen]


def consolePython(executable: str | None = None) -> Path:
    """python.exe beside the running interpreter.

    The app usually runs under pythonw, which prints nothing, and pip's output
    is what the user needs to see in the terminal.
    """
    program = Path(executable or sys.executable)
    console = program.with_name("python.exe")
    if program.name.lower() == "pythonw.exe" and console.exists():
        return console
    return program


def quoted(text: str) -> str:
    """`text` as a PowerShell single-quoted string, which expands nothing inside it."""
    for mark in singleQuotes:
        text = text.replace(mark, mark * 2)
    return f"'{text}'"


def pipInvocation(installCommand: str, python: Path) -> str:
    """The install command as shown to the user, run with the app's interpreter.

    Every model's command starts with "pip " (testVoiceCloningService checks it).
    """
    return f"& {quoted(str(python))} -m pip {installCommand.removeprefix(pipPrefix)}"


def installSteps(installCommand: str) -> list[str]:
    """The pip commands an install runs, in order."""
    return installCommand.split(stepSeparator)


def stepLines(installCommand: str, python: Path) -> list[str]:
    """Each pip command in turn, shown before it runs; the first that fails stops the rest."""
    lines = ["$installExit = 0"]
    for step in installSteps(installCommand):
        lines += [
            "if ($installExit -eq 0) {",
            f"    Write-Host {quoted('> ' + step)}",
            "    Write-Host ''",
            f"    {pipInvocation(step, python)}",
            "    $installExit = $LASTEXITCODE",
            "    Write-Host ''",
            "}",
        ]
    return lines


def terminalScript(
    model: str,
    installCommand: str,
    appProcessId: int,
    python: Path,
    relaunch: tuple[str, Sequence[str]],
) -> str:
    """The PowerShell the terminal runs: wait for the app, install, start it again."""
    app = appConfig.appName
    program, arguments = relaunch
    argumentList = ", ".join(quoted(argument) for argument in arguments)
    title = tr("Installing {model}").format(model=model)
    waiting = tr("Waiting for {app} to close...").format(app=app)
    installed = tr(
        "{model} is installed. {app} is starting again; you can close this window."
    ).format(model=model, app=app)
    failed = tr(
        "The install did not finish; the messages above say why. {app} is starting again "
        "without it."
    ).format(app=app)
    closePrompt = tr("Press Enter to close this window")
    return "\n".join([
        f"$Host.UI.RawUI.WindowTitle = {quoted(title)}",
        f"Write-Host {quoted(waiting)}",
        f"Wait-Process -Id {int(appProcessId)} -ErrorAction SilentlyContinue",
        "Write-Host ''",
        *stepLines(installCommand, python),
        "if ($installExit -eq 0) {",
        f"    Write-Host {quoted(installed)} -ForegroundColor Green",
        "} else {",
        f"    Write-Host {quoted(failed)} -ForegroundColor Red",
        "}",
        f"Start-Process -FilePath {quoted(program)} -ArgumentList {argumentList}",
        f"Read-Host {quoted(closePrompt)} | Out-Null",
        "exit $installExit",
    ])


def terminalArguments(script: str) -> list[str]:
    """Passed encoded: no quoting rule of the command line can mangle it."""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return [terminalProgram, "-NoLogo", "-NoProfile", "-EncodedCommand", encoded]


def launchInstall(
    model: str, installCommand: str, launcher: Launcher = subprocess.Popen
) -> subprocess.Popen:
    """Open the terminal window. It waits for this process to exit before installing.

    Raises OSError when no terminal can be started.
    """
    script = terminalScript(
        model,
        installCommand,
        os.getpid(),
        consolePython(),
        restartService.relaunchCommand(),
    )
    logger.info("Opening a terminal to install %s: %s", model, installCommand)
    # A window of its own, which outlives the app: it has to, to restart it.
    newConsole = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    return launcher(terminalArguments(script), creationflags=newConsole)
