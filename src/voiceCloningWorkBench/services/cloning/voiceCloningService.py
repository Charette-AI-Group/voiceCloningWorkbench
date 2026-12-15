"""Turning recordings into a voice, and a voice into speech.

Runs on the voice job thread. Plain Python: the thread, the progress bar and
the Cancel button are all reached through the JobContext.
"""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.models.voiceProfile import (
    SynthesisRequest,
    TrainingRequest,
    VoiceProfile,
)
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.cloning.voiceLibraryService import VoiceLibrary
from voiceCloningWorkBench.services.engines import engineRegistry
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.recording.recordingService import formatDuration
from voiceCloningWorkBench.services.recording.wavFile import joinTakes

logger = logging.getLogger(__name__)

referenceFileName = "reference.wav"


class EngineNotReadyError(Exception):
    """The chosen model cannot run yet; the message says what to do about it."""


def trainingProblem(request: TrainingRequest, info: EngineInfo) -> str | None:
    """What stops this request from being trained, worded for the user."""
    if not request.voiceName.strip():
        return "Give the voice a name first."
    if not request.recordings:
        return "Select at least one recording to learn from."
    if request.totalSeconds < info.minSeconds:
        return (
            f"{info.displayName} needs at least {info.minSeconds:g} seconds of speech, and "
            f"the selected recordings add up to {request.totalSeconds:.1f} seconds. Record "
            "another take, or select more."
        )
    if request.language not in dict(info.languages):
        return f"{info.displayName} does not speak the chosen language. Choose another."
    return None


def readinessProblem(engine: VoiceEngine, licenseAccepted: bool) -> str | None:
    """Why the engine cannot run on this machine yet, if it cannot."""
    info = engine.info
    missing = engine.missingModules()
    if "torch" in missing:
        return (
            "PyTorch is not installed, and every voice model needs it. In a terminal, "
            "in the project folder with the environment activated, run:\n\n"
            f"{appConfig.torchCudaInstallCommand}\n\n"
            f"(or, with no NVIDIA GPU: {appConfig.torchCpuInstallCommand})\n\n"
            f"then install the model with: {info.installCommand}\n\nThen restart the app."
        )
    if missing:
        return (
            f"{info.displayName} is not installed. In a terminal, in the project folder "
            f"with the environment activated, run:\n\n{info.installCommand}\n\n"
            "Then restart the app."
        )
    setupProblem = engine.setupProblem()
    if setupProblem:
        return setupProblem
    if info.requiresLicenseAgreement and not licenseAccepted:
        return (
            f"{info.displayName} is licensed under the {info.licenseName}. Read it at "
            f"{info.licenseUrl}, then tick the agreement on the Choose Model tab."
        )
    return None


class VoiceCloningService:
    def __init__(
        self,
        library: VoiceLibrary,
        engineLookup: Callable[[str], VoiceEngine] = engineRegistry.engineById,
        silenceThreshold: float | None = None,
    ) -> None:
        self.library = library
        self.engineLookup = engineLookup
        self.silenceThreshold = (
            appConfig.silenceThreshold if silenceThreshold is None else silenceThreshold
        )
        self.activeEngine: VoiceEngine | None = None

    def train(self, request: TrainingRequest, context: JobContext) -> VoiceProfile:
        engine = self.engineLookup(request.engineId)
        problem = trainingProblem(request, engine.info)
        if problem:
            raise ValueError(problem)
        self.ensureReady(engine, request.licenseAccepted)

        context.report("Preparing your recordings...", 5)
        folder = self.library.createVoiceFolder(request.voiceName)
        try:
            profile = self.trainInto(folder, engine, request, context)
        except BaseException:
            # Half a voice is worse than none: it would be listed and then fail.
            shutil.rmtree(folder, ignore_errors=True)
            raise
        context.report(f'The voice "{profile.name}" is ready. Try it on the Test Voice tab.', 100)
        return profile

    def trainInto(
        self,
        folder: Path,
        engine: VoiceEngine,
        request: TrainingRequest,
        context: JobContext,
    ) -> VoiceProfile:
        info = engine.info
        takes = [recording.path for recording in request.recordings]
        reference = folder / referenceFileName
        seconds = joinTakes(takes, reference, self.silenceThreshold)
        if seconds < info.minSeconds:
            raise ValueError(
                f"After trimming the silence, {seconds:.1f} seconds of speech are left and "
                f"{info.displayName} needs at least {info.minSeconds:g}. Record a longer take."
            )
        context.report(f"{formatDuration(seconds)} of speech after trimming silence.", 10)
        context.checkCancelled()

        self.activate(engine, request.device, context)
        context.checkCancelled()

        engineData = engine.buildVoice(takes, reference, folder, request.language, context)
        context.checkCancelled()

        profile = VoiceProfile(
            name=request.voiceName.strip(),
            engineId=info.engineId,
            folder=folder,
            language=request.language,
            device=request.device,
            createdAt=datetime.now().isoformat(timespec="seconds"),
            referenceSeconds=round(seconds, 2),
            sourceRecordings=[recording.name for recording in request.recordings],
            engineData=engineData,
        )
        self.library.saveProfile(profile)
        return profile

    def synthesize(self, request: SynthesisRequest, context: JobContext) -> Path:
        text = request.text.strip()
        if not text:
            raise ValueError("Type something for the voice to say first.")
        engine = self.engineLookup(request.profile.engineId)
        self.ensureReady(engine, request.licenseAccepted)
        self.activate(engine, request.device, context)
        context.checkCancelled()

        request.outputPath.parent.mkdir(parents=True, exist_ok=True)
        engine.synthesize(request.profile, text, request.language, request.outputPath, context)
        if not request.outputPath.exists():
            raise RuntimeError("The model finished without writing any audio.")
        context.report(f"Spoken into {request.outputPath.name}.", 100)
        return request.outputPath

    def ensureReady(self, engine: VoiceEngine, licenseAccepted: bool) -> None:
        problem = readinessProblem(engine, licenseAccepted)
        if problem:
            raise EngineNotReadyError(problem)

    def activate(self, engine: VoiceEngine, device: str, context: JobContext) -> None:
        """Load engine on device, first freeing whichever model was loaded before."""
        if self.activeEngine is not None and self.activeEngine is not engine:
            self.activeEngine.unload()
        self.activeEngine = engine
        if not engine.isLoadedOn(device):
            engine.load(device, context)
            context.report(f"{engine.info.displayName} is loaded.")

    def shutdown(self) -> None:
        if self.activeEngine is not None:
            self.activeEngine.unload()
            self.activeEngine = None
