"""Grab the pictures on the website (docs/) from the real app.

    .venv\\Scripts\\python.exe tools\\makeSiteImages.py

Writes docs/img/: the icon, one still of each tab, the Choose Model tab on a
fresh install, and workflow.gif, the four tabs in turn. Every picture is the
real MainWindow, so the site cannot drift from the app.

It never touches your own things. selftest.isolate() points the settings and
every Documents folder at a scratch folder before any window exists; the demo
takes, voices and samples are written there. The microphone and the graphics
card are stand-ins, so the pictures show no one's hardware, and nothing is
recorded, trained, spoken or played: the views are driven with the same calls
the recorder and the voice jobs make.

Run it where PyTorch and the voice models are installed, so Choose Model
shows them installed, as a reader who has set the app up sees it. The GIF
needs Pillow, which the voice models bring (or pip install pillow).
"""

from __future__ import annotations

import importlib.metadata
import shutil
import sys
import time
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication, QWidget

from voiceCloningWorkBench import appConfig, selftest

scratch = selftest.isolate()

from voiceCloningWorkBench.main import setAppIdentity  # noqa: E402
from voiceCloningWorkBench.models.hardware import (  # noqa: E402
    ComputeDevice,
    DeviceKind,
    HardwareInfo,
    cpuDeviceId,
)
from voiceCloningWorkBench.models.recording import AudioInputInfo, DurationUnit  # noqa: E402
from voiceCloningWorkBench.models.spokenSample import SampleDetails  # noqa: E402
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile  # noqa: E402
from voiceCloningWorkBench.services import themeService, translationService  # noqa: E402
from voiceCloningWorkBench.services.cloning import workbenchSettings  # noqa: E402
from voiceCloningWorkBench.services.cloning.voiceJobWorker import (  # noqa: E402
    synthesisJob,
    trainingJob,
)
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary  # noqa: E402
from voiceCloningWorkBench.services.engines import engineRegistry  # noqa: E402
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine  # noqa: E402
from voiceCloningWorkBench.services.hardware import hardwareService  # noqa: E402
from voiceCloningWorkBench.services.recording.recordingService import (  # noqa: E402
    formatDuration,
)
from voiceCloningWorkBench.services.recording.wavFile import writeWav  # noqa: E402
from voiceCloningWorkBench.services.samples.sampleFile import writeDetails  # noqa: E402
from voiceCloningWorkBench.services.translationService import tr  # noqa: E402
from voiceCloningWorkBench.ui.mainWindow import MainWindow  # noqa: E402
from voiceCloningWorkBench.ui.workbench import recordView  # noqa: E402

projectRoot = Path(__file__).resolve().parents[1]
imageDir = projectRoot / "docs" / "img"

windowSize = (1180, 800)
gifWidth = 900
sampleRate = 24000

demoMicrophone = AudioInputInfo(b"demo", "Microphone (USB Audio Device)", True)
demoGpu = ComputeDevice("cuda:0", DeviceKind.cuda, "NVIDIA GeForce RTX 4070", 12.0)
demoCpu = ComputeDevice(cpuDeviceId, DeviceKind.cpu, "Intel Core i7-13700K")
try:
    torchVersion = importlib.metadata.version("torch").split("+")[0]
except importlib.metadata.PackageNotFoundError:
    torchVersion = "2.15.0"
demoHardware = HardwareInfo(
    cpuName="Intel Core i7-13700K",
    cpuCores=24,
    torchVersion=torchVersion,
    cudaVersion="13.2",
    devices=(demoGpu, demoCpu),
)
# A fresh install: the card is there, PyTorch is not.
freshHardware = HardwareInfo(
    cpuName=demoHardware.cpuName,
    cpuCores=demoHardware.cpuCores,
    torchVersion=None,
    cudaVersion=None,
    devices=(demoGpu, demoCpu),
)

takeSeconds = (31, 44, 30, 29)
# (name, model, language, days ago)
demoVoices = (
    ("My Voice", "xtts-v2", "en", 0),
    ("Morning Voice", "chatterbox-multilingual", "en", 1),
    ("Ma voix", "f5-tts-quebec", "fr", 2),
)
# (voice, text, description, language, seconds, minutes ago)
demoSamples = (
    (
        "My Voice",
        "Hello! This is my cloned voice, saying whatever I type.",
        "First try",
        "en",
        4,
        3,
    ),
    ("My Voice", "Bonjour! Je parle aussi français, avec ma propre voix.", "French", "fr", 4, 9),
    (
        "Ma voix",
        "Il fait frette à matin, mais on va quand même aller patiner sur le canal.",
        "Québec accent",
        "fr",
        6,
        60 * 24 * 2,
    ),
    (
        "Morning Voice",
        "Good morning! Today will be sunny, with a high of twelve degrees.",
        "Brighter",
        "en",
        5,
        60 * 24 + 30,
    ),
)
favoriteSample = (
    "My Voice",
    "The quick brown fox jumps over the lazy dog.",
    "Best so far",
    "en",
    3,
    60 * 5,
)
newSampleText = "Thank you for listening. Every word of this was typed, not spoken."


def silence(seconds: float) -> bytes:
    """Audio of the right length. Nothing plays it: the lists read only its header."""
    return bytes(2 * round(seconds * sampleRate))


def writeTakes(now: datetime) -> None:
    for index, seconds in enumerate(takeSeconds):
        stamp = (now - timedelta(minutes=40 - 3 * index)).strftime("%Y%m%d-%H%M%S")
        writeWav(appConfig.recordingsDir / f"take-{stamp}.wav", silence(seconds), sampleRate, 1)


def writeVoices(now: datetime) -> dict[str, VoiceProfile]:
    library = VoiceLibrary(appConfig.voicesDir)
    voices = {}
    for name, engineId, language, daysAgo in demoVoices:
        profile = VoiceProfile(
            name=name,
            engineId=engineId,
            folder=library.createVoiceFolder(name),
            language=language,
            device=demoGpu.deviceId,
            createdAt=(now - timedelta(days=daysAgo, minutes=20)).isoformat(timespec="seconds"),
            referenceSeconds=float(sum(takeSeconds) - 4),
        )
        library.saveProfile(profile)
        voices[name] = profile
    return voices


def writeSample(folder: Path, voice: VoiceProfile, spec: tuple, now: datetime) -> Path:
    _name, text, description, language, seconds, minutesAgo = spec
    made = now - timedelta(minutes=minutesAgo)
    path = folder / f"{voice.voiceId}-{made.strftime('%Y%m%d-%H%M%S')}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    writeWav(path, silence(seconds), sampleRate, 1)
    details = SampleDetails(
        text=text,
        description=description,
        voiceName=voice.name,
        voiceId=voice.voiceId,
        engineId=voice.engineId,
        language=language,
        createdAt=made.isoformat(timespec="seconds"),
    )
    writeDetails(path, details)
    return path


def writeDemoData() -> dict[str, VoiceProfile]:
    now = datetime.now().replace(microsecond=0)
    appConfig.recordingsDir.mkdir(parents=True, exist_ok=True)
    writeTakes(now)
    voices = writeVoices(now)
    for spec in demoSamples:
        writeSample(appConfig.samplesDir, voices[spec[0]], spec, now)
    writeSample(appConfig.favoritesDir, voices[favoriteSample[0]], favoriteSample, now)
    return voices


# Driving the window --------------------------------------------------------

reported: list[str] = []


def reportInstead(window: MainWindow, title: str, message: str) -> None:
    """A failure would open a message box off the screen, where nobody can close it."""
    reported.append(f"{title}: {message}")
    print(f"The app reported a failure - {title}: {message}", flush=True)


def pump(seconds: float) -> None:
    """Let Qt run for real time, so workers report back and timers fire."""
    app = QApplication.instance()
    deadline = time.time() + seconds
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.02)


def saveWidget(widget: QWidget, name: str) -> None:
    widget.grab().save(str(imageDir / name), "PNG")
    print(f"wrote docs/img/{name}", flush=True)


def frameOf(widget: QWidget) -> Image.Image:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    widget.grab().save(buffer, "PNG")
    image = Image.open(BytesIO(bytes(buffer.data()))).convert("RGB")
    height = round(image.height * gifWidth / image.width)
    return image.resize((gifWidth, height), Image.Resampling.LANCZOS)


def openWindow() -> MainWindow:
    window = MainWindow()
    window.resize(*windowSize)
    # Off the screen: the pictures come from grab(), which does not need it seen.
    window.move(-4000, 40)
    window.show()
    deadline = time.time() + 20
    while window.modelView.hardware is None and time.time() < deadline:
        pump(0.1)
    pump(0.3)
    return window


def chooseEngine(window: MainWindow, engineId: str) -> None:
    ids = [engine.info.engineId for engine in window.modelView.engines]
    window.modelView.engineList.setCurrentRow(ids.index(engineId))
    pump(0.2)


def showRecording(window: MainWindow, elapsed: float, peaks: list[float]) -> None:
    """The Record Voice tab mid-take, through the calls the recorder makes."""
    view = window.recordView
    view.recordingSeconds = 120
    view.onElapsedChanged(elapsed)
    for peak in peaks:
        view.levelPanel.showLevel(peak)
        pump(0.05)


def startRecording(window: MainWindow) -> None:
    window.tabs.setCurrentWidget(window.recordView)
    view = window.recordView
    view.unitCombo.setCurrentIndex(view.unitCombo.findData(DurationUnit.minutes))
    view.durationSpin.setValue(2)
    window.recorder.isRecording = lambda: True
    view.onRecordingChanged(True)
    pump(0.2)


def stopRecording(window: MainWindow) -> None:
    """Back to idle without the recorder's own stop, which would report an empty take."""
    del window.recorder.isRecording
    window.recordView.levelPanel.showIdle()
    window.recordView.updateControls()


def speechPeaks(count: int, offset: int = 0) -> list[float]:
    """Peaks that land in the green band, rising and falling like speech."""
    shape = (0.22, 0.35, 0.48, 0.41, 0.3, 0.52, 0.44, 0.26, 0.38, 0.47)
    return [shape[(offset + index) % len(shape)] for index in range(count)]


def trainingSteps() -> list[tuple[int, str]]:
    """What the training job reports, in order, as VoiceCloningService words it."""
    engine = engineRegistry.engineById("xtts-v2")
    seconds = sum(takeSeconds) - 4
    return [
        (5, tr("Preparing your recordings...")),
        (
            10,
            tr("{duration} of speech after trimming silence.").format(
                duration=formatDuration(seconds)
            ),
        ),
        (-1, engine.loadingMessage(demoGpu.deviceId)),
        (40, tr("{model} is loaded.").format(model=engine.info.displayName)),
        (60, tr("Learning your voice from each take...")),
        (
            100,
            tr('The voice "{name}" is ready. Try it on the Test Voice tab.').format(
                name="My Voice 2"
            ),
        ),
    ]


def prepareTraining(window: MainWindow) -> None:
    chooseEngine(window, "xtts-v2")
    window.tabs.setCurrentWidget(window.trainView)
    view = window.trainView
    view.voiceNameEdit.setText("My Voice 2")
    view.logView.clear()
    pump(0.2)


def showTrainingStep(window: MainWindow, percent: int, message: str) -> None:
    window.trainView.onProgressed(trainingJob, percent, message)
    if percent == 100:
        window.trainView.finishJob(100)
    else:
        window.trainView.trainButton.setEnabled(False)
        window.trainView.cancelButton.setEnabled(True)
    pump(0.15)


def prepareSpeaking(window: MainWindow, voices: dict[str, VoiceProfile]) -> None:
    window.tabs.setCurrentWidget(window.speakView)
    view = window.speakView
    view.refreshVoices(select=voices["My Voice"].voiceId)
    view.samplesPanel.refresh()
    window.showStatus(tr("Ready"))
    pump(0.3)


# The pictures -------------------------------------------------------------


def makeStills(window: MainWindow, voices: dict[str, VoiceProfile]) -> None:
    startRecording(window)
    showRecording(window, 72, speechPeaks(40))
    saveWidget(window, "recordTab.png")
    stopRecording(window)

    window.tabs.setCurrentWidget(window.modelView)
    chooseEngine(window, "f5-tts-quebec")
    saveWidget(window, "modelTab.png")

    prepareTraining(window)
    for percent, message in trainingSteps():
        showTrainingStep(window, percent, message)
    saveWidget(window, "trainTab.png")

    prepareSpeaking(window, voices)
    saveWidget(window, "testTab.png")


def makeGif(window: MainWindow, voices: dict[str, VoiceProfile]) -> None:
    frames: list[Image.Image] = []
    durations: list[int] = []

    def capture(hold: int) -> None:
        frames.append(frameOf(window))
        durations.append(hold)

    startRecording(window)
    for step in range(8):
        showRecording(window, 64 + step, speechPeaks(6, step))
        capture(250)
    capture(900)
    stopRecording(window)

    window.tabs.setCurrentWidget(window.modelView)
    chooseEngine(window, "chatterbox-multilingual")
    capture(900)
    chooseEngine(window, "xtts-v2")
    capture(1600)

    prepareTraining(window)
    capture(900)
    for percent, message in trainingSteps():
        showTrainingStep(window, percent, message)
        capture(1600 if percent == 100 else 650)

    prepareSpeaking(window, voices)
    window.speakView.textEdit.setPlainText(newSampleText)
    capture(1200)
    window.speakView.onProgressed(
        synthesisJob, 0, tr("Speaking part {index} of {count}...").format(index=1, count=1)
    )
    window.speakView.speakButton.setEnabled(False)
    capture(900)
    spec = ("My Voice", newSampleText, "", "en", 5, 0)
    path = writeSample(appConfig.samplesDir, voices["My Voice"], spec, datetime.now())
    window.speakView.finishJob(100)
    window.speakView.samplesPanel.refresh(select=path)
    window.speakView.reportStatus(tr("Playing the sample."))
    pump(0.2)
    capture(3000)

    saveGif(frames, durations)


def saveGif(frames: list[Image.Image], durations: list[int]) -> None:
    palette = frames[0].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    quantized = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    target = imageDir / "workflow.gif"
    quantized[0].save(
        target,
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=1,
    )
    print(f"wrote docs/img/workflow.gif ({len(frames)} frames, {target.stat().st_size // 1024} KB)")


def makeFreshInstall() -> None:
    """Choose Model before PyTorch: the banner, and every model waiting for it."""
    original = VoiceEngine.missingModules
    VoiceEngine.missingModules = lambda engine: list(engine.info.modules)
    hardwareService.detectHardware = lambda: freshHardware
    try:
        window = openWindow()
        window.tabs.setCurrentWidget(window.modelView)
        chooseEngine(window, "chatterbox-multilingual")
        saveWidget(window, "freshInstall.png")
        window.close()
    finally:
        VoiceEngine.missingModules = original


def main() -> int:
    imageDir.mkdir(parents=True, exist_ok=True)
    icon = Image.open(appConfig.resourcesDir / "voiceCloningWorkBench.png")
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(imageDir / "icon.png", optimize=True)
    print("wrote docs/img/icon.png")

    MainWindow.showError = reportInstead
    hardwareService.detectHardware = lambda: demoHardware
    recordView.listInputDevices = lambda: [demoMicrophone]
    voices = writeDemoData()
    app = QApplication(sys.argv)
    setAppIdentity(app)
    translationService.setLanguage("en")
    # Light throughout: the site's own pictures should not change with the reader's theme.
    themeService.applyTheme(themeService.lightTheme)
    workbenchSettings.setLicenseAccepted("xtts-v2", True)

    window = openWindow()
    makeStills(window, voices)
    makeGif(window, voices)
    window.close()
    makeFreshInstall()
    shutil.rmtree(scratch, ignore_errors=True)
    print(f"Scratch folder {scratch} removed; nothing of yours was read or written.")
    return 1 if reported else 0


if __name__ == "__main__":
    raise SystemExit(main())
