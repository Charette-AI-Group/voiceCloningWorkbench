"""What the workbench needs to know about a voice-cloning model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EngineInfo:
    engineId: str
    displayName: str
    summary: str
    # (code, name) pairs, in the order they should be offered.
    languages: tuple[tuple[str, str], ...]
    defaultLanguage: str
    # Below this much clean speech the model has too little to go on.
    minSeconds: float
    recommendedSeconds: float
    # How the model uses the recording, in words the user can act on.
    referenceNote: str
    licenseName: str
    licenseUrl: str
    # True when the weights' licence must be accepted before they download.
    requiresLicenseAgreement: bool
    # Importable modules that must be present for the engine to run.
    modules: tuple[str, ...]
    installCommand: str
    downloadNote: str
    # Anything else worth knowing before installing it.
    installNote: str = ""

    def languageName(self, code: str) -> str:
        return dict(self.languages).get(code, code)
