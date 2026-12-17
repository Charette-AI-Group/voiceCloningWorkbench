"""What the workbench needs to know about a voice-cloning model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelFile:
    """A file a model downloads from Hugging Face into the Models folder, on first use."""

    repoId: str
    filename: str
    # A pinned commit, or None for whichever version the model library fetches.
    revision: str | None = None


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
    # What it downloads on first use. Empty means not known, so the app goes on
    # warning that a download may come.
    downloads: tuple[ModelFile, ...] = ()

    def languageName(self, code: str) -> str:
        return dict(self.languages).get(code, code)
