"""Shared pytest configuration."""

from __future__ import annotations

import array
import math
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.models.hardware import (
    ComputeDevice,
    DeviceKind,
    HardwareInfo,
    cpuDeviceId,
)
from voiceCloningWorkBench.services import translationService
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.hardware import hardwareService
from voiceCloningWorkBench.services.recording.wavFile import readRecording, writeWav

# As the app ships them, read before any fixture points them at a test folder.
# Tests that check them use these, never monkeypatch.undo(): undoing puts the
# real settings file and Documents folder back under whatever runs next.
shippedPaths = {
    name: getattr(appConfig, name)
    for name in ("appDataDir", "settingsFile", "documentsDir", "dataRootDir", "modelsDir")
}


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture(autouse=True)
def isolatedSettings(tmp_path, monkeypatch):
    """Keep tests out of the real %APPDATA% settings file."""
    monkeypatch.setattr(appConfig, "settingsFile", tmp_path / "settings.ini")


@pytest.fixture(autouse=True)
def englishInterface(qapp, monkeypatch):
    """Tests read English text, whatever language this Windows is in.

    The active language is module state, so a test that switches to French
    must not leave the next one in it.
    """
    monkeypatch.setattr(translationService, "systemLanguage", lambda: "en")
    translationService.setLanguage("en")
    yield
    translationService.setLanguage("en")


@pytest.fixture(autouse=True)
def isolatedWorkspace(tmp_path, monkeypatch) -> Path:
    """Keep tests out of the real Documents folder, the old workspace and the models."""
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(appConfig, "dataRootDir", workspace)
    monkeypatch.setattr(appConfig, "recordingsDir", workspace / "Original Voices")
    monkeypatch.setattr(appConfig, "voicesDir", workspace / "Cloned Voices")
    monkeypatch.setattr(appConfig, "samplesDir", workspace / "Generated Samples")
    monkeypatch.setattr(appConfig, "favoritesDir", workspace / "Favorite Samples")
    monkeypatch.setattr(appConfig, "modelsDir", workspace / "Models")
    monkeypatch.setattr(appConfig, "legacyWorkspaceDir", tmp_path / "legacyWorkspace")
    return workspace


testHardware = HardwareInfo(
    cpuName="Test CPU",
    cpuCores=8,
    torchVersion="2.15.0",
    cudaVersion="13.2",
    devices=(
        ComputeDevice("cuda:0", DeviceKind.cuda, "Test GPU", 24.0),
        ComputeDevice(cpuDeviceId, DeviceKind.cpu, "Test CPU"),
    ),
)


@pytest.fixture(autouse=True)
def fakeHardware(monkeypatch) -> HardwareInfo:
    """Instant and the same everywhere: no torch import, no nvidia-smi."""
    monkeypatch.setattr(hardwareService, "detectHardware", lambda: testHardware)
    return testHardware


def sinePcm(seconds: float, rate: int = 24000, amplitude: float = 0.5) -> bytes:
    """A 220 Hz tone: loud enough to survive silence trimming."""
    count = int(seconds * rate)
    samples = array.array(
        "h", (int(amplitude * 32767 * math.sin(2 * math.pi * 220 * i / rate)) for i in range(count))
    )
    return samples.tobytes()


@pytest.fixture
def makeTake(tmp_path):
    """Write a take of the given length into a recordings folder; returns the Recording."""

    def make(name: str, seconds: float, folder: Path | None = None, rate: int = 24000):
        target = (folder or appConfig.recordingsDir) / f"{name}.wav"
        writeWav(target, sinePcm(seconds, rate), rate, 1)
        return readRecording(target)

    return make


class FakeEngine(VoiceEngine):
    """Records what it was asked to do and writes tiny files instead of running a model."""

    info = EngineInfo(
        engineId="fake",
        displayName="Fake Engine",
        summary="For tests.",
        languages=(("en", "English"), ("fr", "French")),
        defaultLanguage="en",
        minSeconds=1,
        recommendedSeconds=5,
        referenceNote="Uses everything.",
        licenseName="Test License",
        licenseUrl="https://example.invalid/license",
        requiresLicenseAgreement=False,
        modules=(),
        installCommand="pip install fake-engine",
        downloadNote="Nothing to download.",
    )

    def __init__(self) -> None:
        super().__init__()
        self.loads: list[str] = []
        self.releases = 0
        self.builtFrom: list[Path] = []
        self.spoken: list[tuple[str, str]] = []
        self.failWith: BaseException | None = None
        # Called during buildVoice, so a test can act mid-job (e.g. cancel).
        self.duringBuild: Callable[[], None] | None = None

    def loadModel(self, device: str, context) -> None:
        self.loads.append(device)

    def releaseModel(self) -> None:
        self.releases += 1

    def buildVoice(self, takes, reference, profileDir, language, context) -> dict[str, str]:
        if self.duringBuild is not None:
            self.duringBuild()
        if self.failWith is not None:
            raise self.failWith
        self.builtFrom = list(takes)
        (profileDir / "fake.bin").write_bytes(b"voice")
        return {"voiceFile": "fake.bin"}

    def synthesize(self, profile, text, language, outputPath, context) -> None:
        if self.failWith is not None:
            raise self.failWith
        self.spoken.append((text, language))
        writeWav(outputPath, sinePcm(0.2), 24000, 1)


@pytest.fixture
def fakeEngine() -> FakeEngine:
    return FakeEngine()


@pytest.fixture(autouse=True)
def restoreColorScheme(qapp):
    """A forced colour scheme is global; put it back after every test."""
    yield
    qapp.styleHints().unsetColorScheme()


@pytest.fixture
def observableColorScheme(qapp) -> bool:
    """Whether this platform plugin reports a forced colour scheme back.

    The offscreen plugin accepts setColorScheme and then still answers
    Unknown, and createNewApp runs the suite that way - so asserting on what
    Qt ended up painting with would fail a brand new app over something that
    works. Tests that want to observe the result skip when this is False; what
    the service actually does is covered separately, with no platform involved.
    """
    hints = qapp.styleHints()
    hints.setColorScheme(Qt.ColorScheme.Dark)
    supported = hints.colorScheme() == Qt.ColorScheme.Dark
    hints.unsetColorScheme()
    return supported
