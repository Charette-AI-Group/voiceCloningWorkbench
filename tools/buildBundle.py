r"""Build the packaged app - a folder holding its own Python - and check what shipped.

Not PyInstaller, as Active Control Beam & Plate is built: this app installs
PyTorch and its voice models while it runs, by running pip through its own
Python (Install PyTorch and Install Model on the Choose Model tab). A frozen app
has no Python to run pip with, so it could record but never train or speak.
The bundle is a private copy of CPython instead, with PySide6 and the app
installed into it:

    dist\VoiceCloningWorkbench\
        VoiceCloningWorkbench.exe   the launcher: icon, version, starts python\pythonw.exe
        python\                     CPython, pip, PySide6 and the app
        docs\manual\                Help > User Manual, offline, in English and French

Installed per user, under LOCALAPPDATA\Programs, the folder belongs to the user,
so pip can install PyTorch and the models into it without administrator rights.

The build copies the Python that runs it, so run it with Python 3.14. Then it
takes an inventory of what landed, reads the launcher's version stamp back, and
runs the app's own --selftest through the launcher: the only proof that a
windowed app starts, since it has no console to complain through.

    .venv\Scripts\python.exe tools\buildBundle.py
    .venv\Scripts\python.exe tools\buildBundle.py --no-selftest
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import shutil
import subprocess
import sys
from pathlib import Path

projectRoot = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(projectRoot / "src"))

from windowsVersionInfo import readFileVersion, versionTuple  # noqa: E402

from voiceCloningWorkBench import appConfig  # noqa: E402

name = appConfig.executableName
outputRoot = projectRoot / "dist"
distDir = outputRoot / name
pythonDir = distDir / "python"
sitePackages = pythonDir / "Lib" / "site-packages"
launcher = distDir / f"{name}.exe"
workDir = projectRoot / "build" / "launcher"
reportFile = outputRoot / "selftest.txt"
installTimeoutSeconds = 1800.0
selfTestTimeoutSeconds = 300.0
compilerFile = (
    Path(os.environ.get("WINDIR", r"C:\Windows"))
    / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
)

# From the Python that runs the build: what it needs at its top level, and in
# Lib what it does not. The rest of its top level - documentation, headers,
# Tcl/Tk, and its own Scripts and site-packages - stays behind.
topLevelKept = {"DLLs", "Lib", "python.exe", "pythonw.exe", "LICENSE.txt"}
libLeftOut = {"site-packages", "test", "idlelib", "tkinter", "turtledemo"}
dllsLeftOut = ("_tkinter", "tcl", "tk", "_test")

# PySide6 brings all of Qt, and this app draws widgets, records and plays
# sound: Core, Gui, Widgets and Multimedia, with FFmpeg behind it. The rest is
# most of the download - Qt WebEngine alone is 300 MB - and is left out. The
# self-test builds the window and a media player, so a library taken away that
# the app does use fails the build rather than a user's first recording.
qtModulesLeftOut = (
    "WebEngine", "Pdf", "3D", "Quick", "Qml", "Labs", "Designer", "Charts", "Graphs",
    "DataVisualization", "Location", "Positioning", "Sensors", "SerialPort", "SerialBus",
    "Bluetooth", "Nfc", "TextToSpeech", "Scxml", "StateMachine", "RemoteObjects",
    "WebChannel", "WebSockets", "WebView", "HttpServer", "VirtualKeyboard", "SpatialAudio",
    "Help", "ShaderTools", "UiTools", "Test", "Sql",
)
qtFilesLeftOut = (
    # Qt's developer tools, and the software OpenGL that only Qt Quick falls back on.
    "*.exe", "opengl32sw.dll",
    *(f"Qt6{module}*.dll" for module in qtModulesLeftOut),
    *(f"Qt{module}*.pyd" for module in qtModulesLeftOut),
    *(f"Qt{module}*.pyi" for module in qtModulesLeftOut),
)
# WebEngine's resources, QML, and what only building against Qt needs.
qtFoldersLeftOut = ("resources", "qml", "metatypes", "typesystems", "include", "glue", "doc")
qtPluginsKept = {
    "platforms", "styles", "imageformats", "iconengines", "multimedia",
    "networkinformation", "tls", "platforminputcontexts", "generic",
}
# Qt's own text in French (Yes, No, Cancel): the app loads qtbase_fr.
qtTranslationsKept = ("qtbase_*.qm", "qtmultimedia_*.qm")

# Everything the app reaches for at runtime, relative to the bundle.
expectedPayload = [
    Path(f"{name}.exe"),
    Path("python/python.exe"),
    Path("python/pythonw.exe"),
    Path(f"python/python{sys.version_info.major}{sys.version_info.minor}.dll"),
    Path("python/Lib/os.py"),
    Path("python/Lib/ensurepip"),
    Path("python/Lib/site-packages/pip"),
    Path("python/Lib/site-packages/voiceCloningWorkBench/resources/voiceCloningWorkBench.ico"),
    Path("python/Lib/site-packages/voiceCloningWorkBench/resources/translations/fr.json"),
    Path("python/Lib/site-packages/voiceCloningWorkBench/resources/readingScript.txt"),
    Path("python/Lib/site-packages/voiceCloningWorkBench/resources/readingScript.fr.txt"),
    # Recording and playback are Qt Multimedia, with FFmpeg behind it as a plugin.
    Path("python/Lib/site-packages/PySide6/Qt6Multimedia.dll"),
    Path("python/Lib/site-packages/PySide6/plugins/multimedia"),
    Path("python/Lib/site-packages/PySide6/plugins/platforms/qwindows.dll"),
    Path("python/Lib/site-packages/PySide6/translations/qtbase_fr.qm"),
    Path("docs/manual/README.md"),
    Path("docs/manual/fr/README.md"),
    Path("LICENSE.txt"),
]
# Nothing here belongs to a user, and nothing from development should ride
# along - least of all PyTorch, which Install PyTorch picks for each computer.
refusedPayload = [
    Path("settings.ini"),
    Path("tests"),
    Path("python/Scripts"),
    Path("python/Lib/site-packages/torch"),
    Path("python/Lib/site-packages/pytest"),
]


def run(command: list[str], timeout: float = installTimeoutSeconds) -> None:
    print(f"$ {subprocess.list2cmdline(command)}", flush=True)
    subprocess.run(command, cwd=projectRoot, timeout=timeout, check=True)


def copyPython() -> None:
    """The Python running this build, less what an app never uses."""
    source = Path(sys.base_prefix)
    print(f"Python {sys.version.split()[0]} from {source}")

    def leftOut(folder: str, names: list[str]) -> set[str]:
        here = Path(folder)
        if here == source:
            return {n for n in names if n not in topLevelKept and not n.lower().endswith(".dll")}
        if here == source / "Lib":
            return libLeftOut & set(names)
        if here == source / "DLLs":
            return {n for n in names if n.lower().startswith(dllsLeftOut)}
        return set()

    shutil.copytree(source, pythonDir, ignore=leftOut)
    sitePackages.mkdir()


def installPackages() -> None:
    """pip from Python's own copy, then the app and PySide6 from this checkout."""
    python = str(pythonDir / "python.exe")
    # As the launcher runs it: none of this machine's own Python setup.
    os.environ["PYTHONNOUSERSITE"] = "1"
    for variable in ("PYTHONHOME", "PYTHONPATH"):
        os.environ.pop(variable, None)
    run([python, "-m", "ensurepip", "--default-pip"])
    run([python, "-m", "pip", "install", "--no-warn-script-location", str(projectRoot)])
    # pip's .exe wrappers hold this machine's paths, so they would start the
    # wrong Python, or none. The app runs "python -m pip", and pip makes new
    # wrappers in the right place the first time a model installs.
    shutil.rmtree(pythonDir / "Scripts", ignore_errors=True)


def trimQt() -> int:
    """Take out the parts of Qt the app never loads; the bytes it saved."""
    qt = sitePackages / "PySide6"
    doomed = [path for path in qt.iterdir() if path.is_file() and any(
        fnmatch.fnmatch(path.name.lower(), pattern.lower()) for pattern in qtFilesLeftOut)]
    doomed += [qt / folder for folder in qtFoldersLeftOut if (qt / folder).exists()]
    doomed += [p for p in (qt / "plugins").iterdir() if p.name not in qtPluginsKept]
    doomed += [p for p in (qt / "translations").iterdir() if not any(
        fnmatch.fnmatch(p.name, pattern) for pattern in qtTranslationsKept)]
    saved = 0
    for path in doomed:
        if path.is_dir():
            saved += folderSize(path)
            shutil.rmtree(path)
        else:
            saved += path.stat().st_size
            path.unlink()
    return saved


def copyDocs() -> None:
    shutil.copytree(projectRoot / "docs" / "manual", distDir / "docs" / "manual")
    # MIT asks for the notice in every copy, and .txt opens with a double-click.
    shutil.copyfile(projectRoot / "LICENSE", distDir / "LICENSE.txt")


def assemblyInfo() -> str:
    """The launcher's version stamp and Properties > Details, from appConfig."""
    numbers = ".".join(str(part) for part in versionTuple(appConfig.appVersion))
    attributes = {
        "AssemblyTitle": appConfig.appName,
        "AssemblyProduct": appConfig.appName,
        "AssemblyCompany": appConfig.copyrightHolder,
        "AssemblyCopyright": f"Copyright (c) 2026 {appConfig.copyrightHolder}",
        "AssemblyVersion": numbers,
        "AssemblyFileVersion": numbers,
        "AssemblyInformationalVersion": appConfig.appVersion,
    }
    lines = ["using System.Reflection;"]
    lines += [f'[assembly: {key}("{value}")]' for key, value in attributes.items()]
    return "\n".join(lines) + "\n"


def buildLauncher() -> None:
    if not compilerFile.is_file():
        raise FileNotFoundError(f"No C# compiler at {compilerFile}")
    workDir.mkdir(parents=True, exist_ok=True)
    info = workDir / "assemblyInfo.cs"
    info.write_text(assemblyInfo(), encoding="utf-8")
    run([
        str(compilerFile), "/nologo", "/target:winexe", "/optimize+",
        "/reference:System.Windows.Forms.dll",
        f"/win32icon:{appConfig.iconFile}",
        f"/out:{launcher}",
        str(projectRoot / "tools" / "launcher" / "launcher.cs"),
        str(info),
    ])


def checkPayload() -> list[str]:
    problems = [f"missing from the bundle: {p}" for p in expectedPayload
                if not (distDir / p).exists()]
    problems += [f"should not have shipped: {p}" for p in refusedPayload
                 if (distDir / p).exists()]
    return problems + checkVersionStamp()


def checkVersionStamp() -> list[str]:
    """Ask Windows what version the launcher says it is."""
    expected = ".".join(str(part) for part in versionTuple(appConfig.appVersion))
    stamped = readFileVersion(launcher)
    if stamped is None:
        return [f"{launcher.name} carries no version stamp"]
    if stamped != expected:
        return [f"{launcher.name} is stamped {stamped}, the app is {expected}"]
    print(f"Version stamp: {stamped}")
    return []


def runSelfTest() -> list[str]:
    """Start the app through its launcher and ask it whether it is intact."""
    print(f"$ {launcher} --selftest {reportFile}", flush=True)
    try:
        completed = subprocess.run(
            [str(launcher), "--selftest", str(reportFile)],
            cwd=outputRoot,
            timeout=selfTestTimeoutSeconds,
        )
    except subprocess.TimeoutExpired:
        return [f"--selftest did not finish within {selfTestTimeoutSeconds:.0f} s"]
    if reportFile.exists():
        print("\nWhat it reported:")
        for line in reportFile.read_text(encoding="utf-8").splitlines():
            print(f"  {line}")
    if completed.returncode != 0:
        return [f"--selftest failed with code {completed.returncode}"]
    if not reportFile.exists():
        return [f"--selftest wrote no report to {reportFile}"]
    return []


def folderSize(folder: Path) -> int:
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def build() -> None:
    if distDir.exists():
        shutil.rmtree(distDir)
    copyPython()
    installPackages()
    print(f"Left out {trimQt() / 1_000_000:.0f} MB of Qt the app does not use.")
    copyDocs()
    buildLauncher()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--no-selftest",
        action="store_true",
        help="skip starting the built app (payload inventory only)",
    )
    arguments = parser.parse_args()
    if sys.platform != "win32":
        print("The packaged app is built on Windows only.")
        return 1

    if reportFile.exists():
        reportFile.unlink()  # a stale report must never pass for this build's
    try:
        build()
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"\nThe build failed: {exc}")
        return 1

    problems = checkPayload()
    if not problems and not arguments.no_selftest:
        problems += runSelfTest()

    print()
    print(f"Bundle : {distDir}")
    print(f"Python : {folderSize(pythonDir) / 1_000_000:.0f} MB")
    print(f"Total  : {folderSize(distDir) / 1_000_000:.0f} MB")
    if problems:
        print("\nNOT SHIPPABLE:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("\nPayload is complete and the packaged app reports itself intact.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
