"""The models the workbench offers, in the order they are listed and installed.

They share one Python environment, and each install changes libraries the others
use. Installed in this order, from a fresh environment, all four work (README), so
Choose Model offers to install a model only once the ones above it are installed.
Models with the same install command, F5-TTS v1 and Québec, are one install.

To add one: write a VoiceEngine subclass beside the others and add it here, last,
after trying the whole order again.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache

from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.services.engines.chatterboxEngine import ChatterboxEngine
from voiceCloningWorkBench.services.engines.f5TtsEngine import F5TtsEngine
from voiceCloningWorkBench.services.engines.f5TtsQuebecEngine import F5TtsQuebecEngine
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.engines.xttsEngine import XttsEngine

# The first to install, so the one a fresh install shows.
defaultEngineId = "chatterbox-multilingual"


@cache
def allEngines() -> tuple[VoiceEngine, ...]:
    # One instance each, so a loaded model is shared rather than loaded twice.
    return (ChatterboxEngine(), XttsEngine(), F5TtsEngine(), F5TtsQuebecEngine())


def installFirst(
    engine: VoiceEngine, engines: Sequence[VoiceEngine] | None = None
) -> VoiceEngine | None:
    """The model to install before this one can be, or None when its turn has come.

    PyTorch is left out: it is installed by hand, before any model.
    """
    engines = allEngines() if engines is None else engines
    for earlier in engines[: list(engines).index(engine)]:
        sameInstall = earlier.info.installCommand == engine.info.installCommand
        if not sameInstall and [m for m in earlier.missingModules() if m != "torch"]:
            return earlier
    return None


def engineById(engineId: str) -> VoiceEngine:
    for engine in allEngines():
        if engine.info.engineId == engineId:
            return engine
    raise KeyError(f"No voice model called {engineId!r} is available.")


def infoFor(engineId: str) -> EngineInfo | None:
    """The model's description, or None for one this version does not offer."""
    try:
        return engineById(engineId).info
    except KeyError:
        return None
