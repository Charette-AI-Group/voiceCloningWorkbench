"""What every voice-cloning model adapter provides.

An engine wraps one third-party model. It is only ever used from the voice job
thread, which is what makes caching the loaded model safe. Heavy packages
(torch and the model library) are imported inside the methods, so the app
starts, and the other tabs work, without them.
"""

from __future__ import annotations

import gc
import importlib.metadata
import importlib.util
import logging
import re
import sys
from abc import ABC, abstractmethod
from pathlib import Path

from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.models.voiceProfile import VoiceProfile
from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines import modelCache
from voiceCloningWorkBench.services.translationService import tr

logger = logging.getLogger(__name__)


class VoiceEngine(ABC):
    info: EngineInfo

    def __init__(self) -> None:
        self.device: str | None = None

    def missingModules(self) -> list[str]:
        """Cheap: asks whether the packages exist without importing them."""
        missing: list[str] = []
        for name in self.info.modules:
            try:
                found = importlib.util.find_spec(name) is not None
            except (ImportError, ValueError):
                found = False
            if not found:
                missing.append(name)
        return missing

    def isInstalled(self) -> bool:
        return not self.missingModules()

    def setupProblem(self) -> str | None:
        """Something installed but wrong, such as an incompatible library version.

        Worded for the user, with the command that fixes it. Must stay cheap:
        it is asked whenever the Train tab updates.
        """
        return None

    def isLoadedOn(self, device: str) -> bool:
        return self.device == device

    def load(self, device: str, context: JobContext) -> None:
        """Load the model onto device, unless it is already there."""
        if self.isLoadedOn(device):
            return
        self.unload()
        context.report(self.loadingMessage(device))
        self.loadModel(device, context)
        self.device = device

    def unload(self) -> None:
        if self.device is None:
            return
        self.releaseModel()
        self.device = None
        releaseGpuMemory()

    def loadingMessage(self, device: str) -> str:
        """Mentions the download only while there is one to come."""
        if modelCache.isDownloaded(self.info):
            return tr("Loading {model} on {device}...").format(
                model=self.info.displayName, device=device
            )
        return tr(
            "Loading {model} on {device}. {note} This can take a few minutes the first time."
        ).format(model=self.info.displayName, device=device, note=tr(self.info.downloadNote))

    @abstractmethod
    def loadModel(self, device: str, context: JobContext) -> None: ...

    @abstractmethod
    def releaseModel(self) -> None: ...

    @abstractmethod
    def buildVoice(
        self,
        takes: list[Path],
        reference: Path,
        profileDir: Path,
        language: str,
        context: JobContext,
    ) -> dict[str, str]:
        """Learn the voice and save what was learnt into profileDir.

        takes are the selected recordings as recorded; reference is the same
        audio joined into one file with the silence trimmed. Returns the
        values the engine needs again at synthesis time.
        """

    @abstractmethod
    def synthesize(
        self,
        profile: VoiceProfile,
        text: str,
        language: str,
        outputPath: Path,
        context: JobContext,
    ) -> None:
        """Speak text in the profile's voice into a WAV file at outputPath."""


def releaseGpuMemory() -> None:
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is None:
        return
    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception as exc:  # noqa: BLE001 - freeing memory is best effort
        logger.debug("Could not empty the CUDA cache: %s", exc)


def installedVersion(distribution: str) -> tuple[int, ...] | None:
    """A package's version as numbers, without importing it; None if absent."""
    try:
        text = importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None
    numbers: list[int] = []
    for part in text.split("+")[0].split("."):
        digits = re.match(r"\d+", part)
        if digits is None:
            break
        numbers.append(int(digits.group()))
    return tuple(numbers)


sentenceEnd = re.compile(r"(?<=[.!?。！？])\s+")


def splitIntoChunks(text: str, maxChars: int = 250) -> list[str]:
    """Whole sentences, packed into chunks a model can say in one breath."""
    chunks: list[str] = []
    current = ""
    for sentence in sentenceEnd.split(text.strip()):
        sentence = sentence.strip()
        if not sentence:
            continue
        if current and len(current) + 1 + len(sentence) > maxChars:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks
