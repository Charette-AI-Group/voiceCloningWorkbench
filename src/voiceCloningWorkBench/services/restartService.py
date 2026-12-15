"""Starting the app again, after the user changes the interface language."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtCore import QProcess

logger = logging.getLogger(__name__)


def relaunchCommand(executable: str | None = None) -> tuple[str, list[str]]:
    """The program and arguments that start a fresh copy of the app.

    Always through the module, not sys.argv: started from the console script,
    argv[0] is an .exe wrapper the interpreter cannot run. pythonw is preferred
    when it is there, so the new copy does not open a console window.
    """
    program = Path(executable or sys.executable)
    windowless = program.with_name("pythonw.exe")
    if program.name.lower() == "python.exe" and windowless.exists():
        program = windowless
    return str(program), ["-m", "voiceCloningWorkBench.main"]


def relaunch() -> bool:
    program, arguments = relaunchCommand()
    started, _pid = QProcess.startDetached(program, arguments)
    if not started:
        logger.error("Could not restart the app with %s %s", program, " ".join(arguments))
    return started
