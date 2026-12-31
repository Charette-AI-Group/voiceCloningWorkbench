"""Application configuration — paths, defaults, and metadata."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths

appName = "Voice Cloning Workbench"
appVersion = "0.9.1"
organizationName = "Charette-AI-Group"

# Help > About contents
editorName = "Francois Charette, PhD"
aiAgentName = "Claude - Opus 5"
copyrightHolder = "Charette AI Group, LLC"
# The repo's own spelling, with a small b: the package is voiceCloningWorkBench.
repoUrl = "https://github.com/Charette-AI-Group/voiceCloningWorkbench"

# Set this environment variable to 1 to start with no splash screen.
noSplashEnvVar = "VOICE_CLONING_WORKBENCH_NO_SPLASH"

# Donate button, shared across the Charette AI Group applications so they look
# like they come from the same place.
donateUrl = "https://www.paypal.com/donate/?hosted_button_id=FEM4WLD7LHY36"
donateColour = "#f0b232"
donateTextColour = "#1f1e1b"
donatePressedColour = "#d9991f"



def findAppRoot(packageRoot: Path, prefix: Path) -> Path:
    """The folder the manuals are in: the checkout, or the packaged app's own.

    The packaged app (tools/buildBundle.py) is a folder holding its private
    Python in python\\ and the manuals in docs\\. There the package sits in
    that Python's site-packages, with no pyproject.toml above it.
    """
    return packageRoot if (packageRoot / "pyproject.toml").is_file() else prefix.parent


projectRoot = Path(__file__).resolve().parents[2]
appRoot = findAppRoot(projectRoot, Path(sys.prefix))
isPackaged = appRoot != projectRoot
# The packaged app's launcher, and the folder it installs to. No spaces, so a
# script that forgets to quote a path still finds it.
executableName = "VoiceCloningWorkbench"
resourcesDir = Path(__file__).resolve().parent / "resources"
# Drawn by tools/makeIcons.py. The app runs without one if it is missing.
iconFile = resourcesDir / "voiceCloningWorkBench.ico"
# Windows files a window's taskbar button under this. Without its own, a window
# started by pythonw.exe (as runApp.cmd does) is filed under Python and shows
# Python's icon, not this app's.
appUserModelId = f"{organizationName}.VoiceCloningWorkbench"

# The product website, docs/index.html, published by GitHub Pages (README, Website).
siteUrl = "https://charette-ai-group.github.io/voiceCloningWorkbench/"

# Help > User Manual: the first page in each language, shown by the app itself
# (ui/dialogs/manualViewer.py), so it needs no internet.
manualPath = appRoot / "docs" / "manual" / "README.md"
frenchManualPath = appRoot / "docs" / "manual" / "fr" / "README.md"
# The website's manual, in English only: the address given if the copy above cannot be read.
manualUrl = f"{siteUrl}#manual"
# The manual's text size in points, and the smallest and largest the reader can
# choose. The app's own labels are 9 pt: fine to glance at, small to read pages in.
manualTextSize = 13
manualTextSizeRange = (9, 28)

appDataDir = Path(os.environ.get("APPDATA", str(Path.home()))) / appName
settingsFile = appDataDir / "settings.ini"
# Where pythonw's missing console output goes, so a failure deep inside a model
# library still leaves something to read.
logFile = appDataDir / "voiceCloningWorkbench.log"
# Raw console output from the model libraries (download progress, warnings).
consoleLogFile = appDataDir / "console.log"
windowTitle = appName
defaultWindowWidth = 1100
defaultWindowHeight = 760

# What the workbench makes, and the AI models it downloads, live in a folder
# of its own under Documents, where the user can see them. These are the
# defaults; folderService replaces them at startup with the folders chosen
# under Options > File Locations. Settings and logs stay in appDataDir.
documentsDir = Path(
    QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    or Path.home() / "Documents"
)
dataRootDir = documentsDir / appName
# The takes of the user's own voice, which the cloned voices are trained from.
recordingsDir = dataRootDir / "Original Voices"
voicesDir = dataRootDir / "Cloned Voices"
# Every sample the Test Voice tab speaks goes here by itself.
samplesDir = dataRootDir / "Generated Samples"
# The user's own, for samples worth keeping; Save As on the Test Voice tab starts here.
favoritesDir = dataRootDir / "Favorite Samples"
# Where the model libraries download to: Hugging Face's hub cache, by HF_HUB_CACHE.
modelsDir = dataRootDir / "Models"
# Where recordings, voices and samples were kept before they moved to Documents.
legacyWorkspaceDir = appDataDir / "workspace"

# Text shown on the Record tab for the user to read aloud.
readingScriptPath = resourcesDir / "readingScript.txt"
# The text to read aloud, per interface language; English when one is missing.
readingScriptPaths = {"en": readingScriptPath, "fr": resourcesDir / "readingScript.fr.txt"}
# One JSON file of translations per interface language other than English.
translationsDir = resourcesDir / "translations"

# Recording format. 24 kHz mono 16-bit is what the cloning models resample to
# anyway, so recording at it wastes nothing and keeps files small.
recordingSampleRate = 24000
recordingChannels = 1
defaultRecordAmount = 60
defaultRecordUnit = "seconds"
maxRecordSeconds = 600
maxRecordMinutes = 30
# Leading and trailing quiet below this (0..1 of full scale) is trimmed from
# each take before it is given to a model.
silenceThreshold = 0.02

# PyTorch is installed separately because the right wheel depends on the GPU.
# torchcodec is part of it since PyTorch 2.9: coqui-tts refuses to import
# without it, and getting it from the same index keeps the builds matched.
torchCudaInstallCommand = (
    "pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132"
)
torchCpuInstallCommand = "pip install torch torchaudio torchcodec"
# Replaces a PyTorch built without CUDA once an NVIDIA GPU is there: the plain
# command leaves it, since "torch" is already installed. --no-deps keeps what
# the models brought; on Windows the CUDA build carries its own CUDA libraries.
torchCudaReplaceCommand = (
    "pip install --force-reinstall --no-deps torch torchaudio torchcodec "
    "--index-url https://download.pytorch.org/whl/cu132"
)

# How long closing the window waits for a running voice job before giving up.
jobShutdownWaitMs = 3000
