"""The models the workbench offers, in the order they are listed.

To add one: write a VoiceEngine subclass beside the others and add it here.
"""

from __future__ import annotations

from functools import cache

from voiceCloningWorkBench.models.engineInfo import EngineInfo
from voiceCloningWorkBench.services.engines.chatterboxEngine import ChatterboxEngine
from voiceCloningWorkBench.services.engines.f5TtsEngine import F5TtsEngine
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.engines.xttsEngine import XttsEngine

defaultEngineId = "xtts-v2"


@cache
def allEngines() -> tuple[VoiceEngine, ...]:
    # One instance each, so a loaded model is shared rather than loaded twice.
    return (XttsEngine(), ChatterboxEngine(), F5TtsEngine())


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
